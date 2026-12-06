"""Shared JSON extraction for Claude API responses."""
import json
import re

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


class TruncatedResponseError(RuntimeError):
    """Raised when a Claude API response is truncated at max_tokens."""


def check_response_complete(response) -> None:
    """Raise TruncatedResponseError if the API response hit max_tokens."""
    if getattr(response, "stop_reason", None) == "max_tokens":
        usage = getattr(response, "usage", None)
        out_tokens = getattr(usage, "output_tokens", None)
        detail = f" ({out_tokens} output tokens)" if out_tokens is not None else ""
        raise TruncatedResponseError(
            f"Claude API response truncated at max_tokens{detail}."
        )


def _find_matching_close(text: str, start: int, open_ch: str, close_ch: str) -> int:
    """Return index of the matching close_ch for open_ch at start, or -1 if unclosed."""
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if escape:
            escape = False
            continue
        if ch == "\\" and in_str:
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i
    return -1


def extract_json(text: str) -> object:
    """Extract JSON (array or object) from a Claude response string."""
    m = _JSON_FENCE_RE.search(text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    pos = 0
    n = len(text)
    while pos < n:
        arr_pos = text.find("[", pos)
        obj_pos = text.find("{", pos)
        if arr_pos == -1 and obj_pos == -1:
            break
        if obj_pos == -1 or (arr_pos != -1 and arr_pos < obj_pos):
            start, open_ch, close_ch = arr_pos, "[", "]"
        else:
            start, open_ch, close_ch = obj_pos, "{", "}"

        end = _find_matching_close(text, start, open_ch, close_ch)
        if end == -1:
            # Unclosed JSON container (e.g., truncated at max_tokens) — do not
            # descend inside it and silently return only its first nested object.
            break

        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            # Skip past the entire malformed span so we never silently extract
            # a single inner object from a broken JSON array.
            pos = end + 1

    raise ValueError(f"Could not extract JSON from response:\n{text[:500]}")


def extract_response_text(response) -> str:
    """Extract concatenated text from a Claude API message response.

    Skips non-text blocks such as ``ThinkingBlock`` (emitted by default on
    adaptive-thinking models like Claude Sonnet 5.5 and Opus 4.7/5).
    """
    blocks = getattr(response, "content", None) or []
    parts = [
        block.text
        for block in blocks
        if getattr(block, "type", None) == "text" and isinstance(getattr(block, "text", None), str)
    ]
    if not parts:
        parts = [
            block.text
            for block in blocks
            if isinstance(getattr(block, "text", None), str)
        ]
    return "\n".join(parts).strip()


def ensure_list(parsed: object) -> list:
    """Normalize single-dict Claude responses into a 1-element list."""
    if isinstance(parsed, dict):
        return [parsed]
    if not isinstance(parsed, list):
        raise ValueError(f"Expected JSON array, got {type(parsed).__name__}")
    return parsed
