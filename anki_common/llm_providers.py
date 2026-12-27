"""Multi-provider LLM client abstraction (`anthropic`, `agy` CLI, and `gemini` API).

Supports three interchangeable prompt backends for Anki card generation:
1. `anthropic`: Official Anthropic Python SDK (`ANTHROPIC_API_KEY` / keyring).
2. `agy`: Headless Google Antigravity CLI (`agy -p ... --output-format json`)
   authenticated via the user's Google One (Google AI Pro / Ultra) OAuth session,
   supporting both frontier Gemini models (Carbon / Neon / Hydrogen) and
   Antigravity's included third-party partner models (Claude).
3. `gemini`: Google Gemini Developer API (`GEMINI_API_KEY` / keyring) via clean
   HTTPS REST (`generativelanguage.googleapis.com/v1beta`), requiring zero extra
   pip dependencies while handling thinking blocks, 429 backoff, and truncation.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import DEFAULT_AGY_MODEL, DEFAULT_GEMINI_MODEL, DEFAULT_OPUS_MODEL
from .auth import get_api_key, get_gemini_key
from .json_utils import (
    TruncatedResponseError,
    check_response_complete,
    extract_response_text,
)

PROVIDERS = ("anthropic", "agy", "gemini")

PROVIDER_DEFAULT_MODELS: Dict[str, str] = {
    "anthropic": DEFAULT_OPUS_MODEL,
    "agy": DEFAULT_AGY_MODEL,
    "gemini": DEFAULT_GEMINI_MODEL,
}

PROVIDER_DEFAULT_BATCH_SIZE: Dict[str, int] = {
    "anthropic": 1,
    "gemini": 4,
    "agy": 6,
}

_AGY_HEADLESS_PREFIX = (
    "IMPORTANT: Do NOT invoke any tools, shell commands, or file reads/writes. "
    "Using ONLY the specification and items below, respond ONLY with the requested raw JSON array.\n\n"
)

_AGY_FATAL_PATTERNS = (
    "not logged in",
    "not signed in",
    "sign in",
    "authentication",
    "unauthenticated",
    "unauthorized",
    "quota exceeded",
    "out of prepaid ai credits",
    "spending limit",
    "unknown model",
    "invalid model",
    "model not available",
    "no plan",
)


class ProviderFatalError(RuntimeError):
    """Raised when an account, auth, quota, model, or binary error prevents all further calls."""


class ProviderOutputBlockedError(RuntimeError):
    """Raised when content/safety/recitation filtering blocks a single item's output."""


def resolve_provider_model(
    provider: str,
    model: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Resolve `(provider, api_model, cache_fingerprint_model)`.

    - For `anthropic`: `("anthropic", "claude-opus-5-5", "claude-opus-5-5")` (preserves existing cache keys!)
    - For `gemini`: `("gemini", "gemini-pro-latest", "gemini:gemini-pro-latest")`
    - For `agy`: `("agy", "default" | <model>, "agy:default" | "agy:<model>")`
    """
    prov = (provider or "anthropic").strip().lower()
    if prov not in PROVIDERS:
        raise ValueError(f"Unknown provider {provider!r}; expected one of {PROVIDERS}")

    raw_model = (model or "").strip()
    if not raw_model:
        raw_model = PROVIDER_DEFAULT_MODELS[prov]

    # Guard against accidental cross-provider mismatch (e.g. default claude model on gemini REST)
    if prov == "gemini" and raw_model.startswith("claude-"):
        raise ProviderFatalError(
            f"Model {raw_model!r} is an Anthropic Claude model, which cannot be called via "
            f"`--provider gemini` (Google AI Studio REST). Use `--provider agy --model {raw_model}` "
            f"(Google One Antigravity CLI) or `--provider anthropic`, or omit `--model` to use "
            f"`{DEFAULT_GEMINI_MODEL}`."
        )
    if prov == "anthropic" and raw_model.startswith("gemini-"):
        raise ProviderFatalError(
            f"Model {raw_model!r} is a Gemini model. Pass `--provider agy --model {raw_model}` "
            f"or `--provider gemini --model {raw_model}` instead of `--provider anthropic`."
        )

    if prov == "anthropic":
        cache_model = raw_model
    else:
        cache_model = raw_model if raw_model.startswith(f"{prov}:") else f"{prov}:{raw_model}"
        if raw_model.startswith(f"{prov}:"):
            raw_model = raw_model.split(":", 1)[1]

    return prov, raw_model, cache_model


def find_agy_binary() -> Optional[str]:
    """Locate the `agy` CLI executable on PATH or standard Windows install paths."""
    env_bin = (os.environ.get("AGY_BIN") or "").strip()
    if env_bin and Path(env_bin).exists():
        return env_bin

    for candidate in ("agy.exe", "agy", "agy.cmd"):
        found = shutil.which(candidate)
        if found:
            return found

    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        roaming_app = os.environ.get("APPDATA", "")
        user_prof = os.environ.get("USERPROFILE", "")
        win_candidates = [
            Path(local_app) / "Microsoft" / "WinGet" / "Links" / "agy.exe",
            Path(local_app) / "agy" / "bin" / "agy.exe",
            Path(local_app) / "agy" / "bin" / "agy.cmd",
            Path(local_app) / "Programs" / "Antigravity" / "bin" / "agy.cmd",
            Path(local_app) / "Programs" / "Antigravity" / "bin" / "agy.exe",
            Path(local_app) / "Programs" / "antigravity-cli" / "agy.exe",
            Path(roaming_app) / "npm" / "agy.cmd",
            Path(user_prof) / ".antigravity" / "bin" / "agy.exe",
            Path(user_prof) / ".gemini" / "antigravity" / "bin" / "agy.exe",
        ]
        for p in win_candidates:
            if p.exists():
                return str(p)

        winget_pkgs = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
        if winget_pkgs.exists():
            for pkg_dir in sorted(winget_pkgs.glob("Google.AntigravityCLI*"), reverse=True):
                direct = pkg_dir / "agy.exe"
                if direct.exists():
                    return str(direct)
                for sub_exe in pkg_dir.rglob("agy.exe"):
                    return str(sub_exe)

    return None


def check_provider_ready(provider: str) -> Tuple[bool, str]:
    """Return `(is_ready, status_detail)` for diagnostics and pre-flight checks."""
    prov = provider.strip().lower()
    if prov == "anthropic":
        has_key = bool(get_api_key())
        return (
            has_key,
            "API key configured (keyring / ANTHROPIC_API_KEY)"
            if has_key
            else "Missing key — run `python -m thai_anki set-key`",
        )
    if prov == "gemini":
        has_key = bool(get_gemini_key())
        return (
            has_key,
            "API key configured (keyring / GEMINI_API_KEY)"
            if has_key
            else "Missing key — run `python -m thai_anki set-gemini-key` or set GEMINI_API_KEY",
        )
    if prov == "agy":
        agy_bin = find_agy_binary()
        return (
            bool(agy_bin),
            f"Found CLI at {agy_bin} (uses Google One sign-in)"
            if agy_bin
            else "CLI `agy` not found on PATH — install Antigravity CLI & sign in with `agy` (or set AGY_BIN)",
        )
    return False, f"Unknown provider {provider!r}"


# ── Backend 1: Anthropic SDK ──────────────────────────────────────────

def _is_anthropic_output_blocked(exc: BaseException) -> bool:
    return "content filtering" in str(exc).lower()


def _is_anthropic_fatal(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None)
    return status in (400, 401, 403, 404) and not _is_anthropic_output_blocked(exc)


def make_anthropic_client():
    import anthropic

    api_key = get_api_key()
    if not api_key:
        raise ProviderFatalError(
            "Anthropic API key not configured. Run `python -m thai_anki set-key` "
            "or use `--provider agy` (Google One) / `--provider gemini`."
        )
    return anthropic.Anthropic(api_key=api_key, max_retries=8)


def call_anthropic_text(
    prompt: str,
    model: str = DEFAULT_OPUS_MODEL,
    max_tokens: int = 4096,
    client=None,
) -> str:
    """Execute a single prompt against Anthropic Messages API and return response text."""
    if client is None:
        client = make_anthropic_client()
    try:
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        check_response_complete(response)
        return extract_response_text(response)
    except TruncatedResponseError:
        raise
    except Exception as exc:
        if _is_anthropic_fatal(exc):
            raise ProviderFatalError(str(exc)) from exc
        if _is_anthropic_output_blocked(exc):
            raise ProviderOutputBlockedError(str(exc)) from exc
        raise


# ── Backend 2: Google Antigravity CLI (`agy -p`) ──────────────────────

def _parse_agy_stdout(stdout: str, stderr: str = "") -> str:
    """Extract assistant response text from `agy -p --output-format json` stdout."""
    raw = (stdout or "").strip()
    if not raw:
        detail = (stderr or "").strip()[:300]
        if any(pat in detail.lower() for pat in _AGY_FATAL_PATTERNS):
            raise ProviderFatalError(f"agy CLI error: {detail}")
        raise ValueError(f"Empty stdout from agy CLI. stderr: {detail}")

    # Try parsing the `--output-format json` envelope first
    try:
        envelope = json.loads(raw)
    except json.JSONDecodeError:
        # Some CLI configurations or stream outputs may wrap or prefix lines; scan last JSON object
        envelope = None
        for line in reversed(raw.splitlines()):
            line_s = line.strip()
            if line_s.startswith("{") and line_s.endswith("}"):
                try:
                    cand = json.loads(line_s)
                    if isinstance(cand, dict) and ("response" in cand or "status" in cand or "error" in cand):
                        envelope = cand
                        break
                except json.JSONDecodeError:
                    continue

    if isinstance(envelope, dict) and any(k in envelope for k in ("response", "status", "error", "result")):
        status = str(envelope.get("status") or "").upper()
        err_val = envelope.get("error")
        if err_val or (status and status not in ("SUCCESS", "OK", "DONE", "COMPLETED")):
            err_msg = str(err_val or envelope)
            if any(pat in err_msg.lower() for pat in _AGY_FATAL_PATTERNS):
                raise ProviderFatalError(f"agy CLI error: {err_msg}")
            raise RuntimeError(f"agy CLI failed (status={status}): {err_msg}")

        resp = envelope.get("response")
        if resp is None:
            resp = envelope.get("result")
        if isinstance(resp, (list, dict)):
            return json.dumps(resp, ensure_ascii=False)
        if isinstance(resp, str) and resp.strip():
            return resp.strip()

    # If stdout itself was already a JSON array or plain markdown/fenced response
    return raw


def call_agy_text(
    prompt: str,
    model: str = DEFAULT_AGY_MODEL,
    timeout_sec: int = 300,
    agy_bin: Optional[str] = None,
) -> str:
    """Execute a prompt non-interactively via `agy -p` (Google One subscription OAuth)."""
    exe = agy_bin or find_agy_binary()
    if not exe:
        raise ProviderFatalError(
            "Antigravity CLI (`agy`) not found on PATH.\n"
            "Install `agy` from https://antigravity.google, run `agy` once to sign in with "
            "your Google One account ('Continue with Google'), or set AGY_BIN to its full path."
        )

    full_prompt = _AGY_HEADLESS_PREFIX + prompt
    cmd: List[str] = [
        exe,
        "--output-format",
        "json",
        "--disable-slash-commands",
    ]
    if model and model.lower() != "default":
        if "@" in model:
            base_model, effort = model.rsplit("@", 1)
            if base_model:
                cmd.extend(["--model", base_model])
            if effort:
                cmd.extend(["--effort", effort.lower()])
        else:
            cmd.extend(["--model", model])
    cmd.extend(["-p", full_prompt])

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    # Run in an isolated empty temp directory so `agy` does not scan workspace files
    with tempfile.TemporaryDirectory(prefix="agy_anki_") as empty_cwd:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=empty_cwd,
            env=env,
            timeout=timeout_sec,
        )

    combined_lower = f"{proc.stdout}\n{proc.stderr}".lower()
    if proc.returncode != 0:
        if any(pat in combined_lower for pat in _AGY_FATAL_PATTERNS):
            raise ProviderFatalError(
                f"agy CLI exited {proc.returncode}: {(proc.stderr or proc.stdout).strip()[:400]}"
            )
        # Check if stdout still carries a structured JSON error envelope
        if proc.stdout and proc.stdout.strip():
            return _parse_agy_stdout(proc.stdout, proc.stderr)
        raise RuntimeError(
            f"agy CLI exited {proc.returncode}: {(proc.stderr or '').strip()[:400]}"
        )

    return _parse_agy_stdout(proc.stdout, proc.stderr)


# ── Backend 3: Google Gemini Developer API (REST, zero extra deps) ────

_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def call_gemini_text(
    prompt: str,
    model: str = DEFAULT_GEMINI_MODEL,
    max_tokens: int = 8192,
    api_key: Optional[str] = None,
    max_retries: int = 6,
    timeout_sec: int = 180,
) -> str:
    """Call Gemini Developer API (`generateContent`) with JSON output & 429 retry backoff."""
    key = api_key or get_gemini_key()
    if not key:
        raise ProviderFatalError(
            "Gemini API key not configured. Run `python -m thai_anki set-gemini-key` "
            "or set the GEMINI_API_KEY environment variable (from https://aistudio.google.com)."
        )

    clean_model = model[len("models/") :] if model.startswith("models/") else model
    url = f"{_GEMINI_API_BASE}/{urllib.parse.quote(clean_model, safe='')}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }
    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "x-goog-api-key": key,
    }

    last_err: Optional[Exception] = None
    for attempt in range(1, max(1, max_retries) + 1):
        req = urllib.request.Request(url, data=body_bytes, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))
            return _extract_gemini_response_text(resp_data)
        except urllib.error.HTTPError as hexc:
            err_body = ""
            try:
                err_body = hexc.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            if hexc.code in (400, 401, 403, 404):
                raise ProviderFatalError(
                    f"Gemini API HTTP {hexc.code} ({clean_model}): {err_body or hexc.reason}"
                ) from hexc
            last_err = RuntimeError(f"Gemini API HTTP {hexc.code}: {err_body or hexc.reason}")
            if hexc.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                retry_after = hexc.headers.get("Retry-After") if hexc.headers else None
                wait_s = float(retry_after) if (retry_after and retry_after.isdigit()) else min(2 ** attempt, 32)
                time.sleep(wait_s)
                continue
            raise last_err from hexc
        except (urllib.error.URLError, TimeoutError) as nexc:
            last_err = nexc
            if attempt < max_retries:
                time.sleep(min(2 ** attempt, 16))
                continue
            raise RuntimeError(f"Gemini API network error: {nexc}") from nexc

    raise RuntimeError(f"Gemini API failed after {max_retries} attempts: {last_err}")


def _extract_gemini_response_text(resp_data: dict) -> str:
    """Validate `finishReason`, skip Gemini thinking blocks, and return text."""
    prompt_fb = resp_data.get("promptFeedback") or {}
    if prompt_fb.get("blockReason"):
        raise ProviderOutputBlockedError(
            f"Gemini prompt blocked: {prompt_fb.get('blockReason')}"
        )

    candidates = resp_data.get("candidates") or []
    if not candidates:
        raise ValueError(f"Gemini returned no candidates: {str(resp_data)[:400]}")

    cand = candidates[0]
    finish = str(cand.get("finishReason") or "").upper()
    if finish == "MAX_TOKENS":
        raise TruncatedResponseError("Gemini API response truncated at maxOutputTokens.")
    if finish in ("SAFETY", "RECITATION", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"):
        raise ProviderOutputBlockedError(f"Gemini output blocked (finishReason={finish}).")

    parts = ((cand.get("content") or {}).get("parts")) or []
    # Skip internal thinking blocks (`{"thought": True, "text": "..."}`) on Gemini 3/4 models
    text_parts = [
        p["text"]
        for p in parts
        if isinstance(p, dict) and not p.get("thought") and isinstance(p.get("text"), str)
    ]
    if not text_parts:
        text_parts = [
            p["text"]
            for p in parts
            if isinstance(p, dict) and isinstance(p.get("text"), str)
        ]
    out = "\n".join(text_parts).strip()
    if not out:
        raise ValueError(f"Gemini candidate contained no text (finishReason={finish}).")
    return out


def call_provider_text(
    prompt: str,
    provider: str = "anthropic",
    model: Optional[str] = None,
    max_tokens: int = 8192,
    anthropic_client=None,
) -> str:
    """Unified entry point dispatching `prompt` to `anthropic`, `agy`, or `gemini`."""
    prov, api_model, _ = resolve_provider_model(provider, model)
    if prov == "anthropic":
        return call_anthropic_text(
            prompt, model=api_model, max_tokens=max_tokens, client=anthropic_client
        )
    if prov == "agy":
        return call_agy_text(prompt, model=api_model)
    if prov == "gemini":
        return call_gemini_text(prompt, model=api_model, max_tokens=max_tokens)
    raise ValueError(f"Unsupported provider: {prov!r}")
