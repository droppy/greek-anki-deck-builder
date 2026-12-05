"""Shared JSON extraction for Claude API responses."""
import json
import re

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


def extract_json(text: str) -> object:
    """Extract JSON (array or object) from a Claude response string."""
    m = _JSON_FENCE_RE.search(text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    for open_ch, close_ch in [("[", "]"), ("{", "}")]:
        start = text.find(open_ch)
        if start != -1:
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
                        try:
                            return json.loads(text[start : i + 1])
                        except json.JSONDecodeError:
                            break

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
