"""Windows console UTF-8 helper and shared timestamped Rich Console."""
from __future__ import annotations

import os
import sys
from datetime import datetime

from rich.console import Console


def configure_windows_utf8() -> None:
    """Ensure UTF-8 stdout/stderr on Windows terminals."""
    if sys.platform == "win32":
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass


class TimestampConsole(Console):
    """Rich `Console` subclass that prefixes non-empty string lines with `[HH:MM:SS]`.

    Leaves blank spacer calls (`console.print()`) and structured Rich renderables
    (`Table`, `Panel`, etc.) untouched so borders and widths never shift.
    Set `ANKI_NO_TIMESTAMPS=1` to disable timestamps.
    """

    def print(self, *objects, **kwargs) -> None:  # type: ignore[override]
        if (
            objects
            and isinstance(objects[0], str)
            and objects[0].strip()
            and os.environ.get("ANKI_NO_TIMESTAMPS") != "1"
        ):
            first = objects[0]
            # Keep any leading blank lines before the timestamp prefix
            stripped_leading = first.lstrip("\n")
            leading_newlines = first[: len(first) - len(stripped_leading)]
            ts = datetime.now().strftime("%H:%M:%S")
            objects = (f"{leading_newlines}[dim][{ts}][/dim] {stripped_leading}", *objects[1:])
        super().print(*objects, **kwargs)


def get_console(**kwargs) -> TimestampConsole:
    """Create a UTF-8-configured, timestamp-prefixed Rich console."""
    configure_windows_utf8()
    return TimestampConsole(**kwargs)
