"""Windows console UTF-8 helper."""
import os
import sys


def configure_windows_utf8() -> None:
    """Ensure UTF-8 stdout/stderr on Windows terminals."""
    if sys.platform == "win32":
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass
