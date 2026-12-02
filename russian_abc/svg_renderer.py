"""Backward-compatible shim re-exporting anki_common.svg_renderer."""
from anki_common.svg_renderer import render_svg_to_png, render_svgs_batch

__all__ = ["render_svg_to_png", "render_svgs_batch"]
