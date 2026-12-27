"""Render SVG strings to PNG files using Playwright (headless Chromium).

Includes content-hash caching (``.svg_hashes.json``) so unchanged SVGs are not
re-rendered on subsequent builds, plus viewBox aspect-ratio sizing and optional
transparent backgrounds so illustrations blend cleanly in both light & dark mode.
"""
import hashlib
import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

_VIEWBOX_RE = re.compile(
    r"""viewBox\s*=\s*['"]\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)\s*['"]""",
    re.IGNORECASE,
)

_MANIFEST_NAME = ".svg_hashes.json"


def _svg_hash(svg: str, width: int, height: int, transparent: bool) -> str:
    payload = f"{width}x{height}|t={int(transparent)}|{svg}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _viewport_for_svg(svg: str, max_width: int, max_height: int) -> Tuple[int, int]:
    """Derive a clean viewport preserving the SVG's viewBox aspect ratio."""
    m = _VIEWBOX_RE.search(svg)
    if not m:
        return max_width, max_height
    try:
        vb_w, vb_h = float(m.group(1)), float(m.group(2))
    except ValueError:
        return max_width, max_height
    if vb_w <= 0 or vb_h <= 0:
        return max_width, max_height
    scale = min(max_width / vb_w, max_height / vb_h)
    w = max(32, min(max_width, round(vb_w * scale)))
    h = max(32, min(max_height, round(vb_h * scale)))
    return w, h


def _load_manifest(output_dir: Path) -> Dict[str, str]:
    manifest_path = output_dir / _MANIFEST_NAME
    if not manifest_path.exists():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_manifest(output_dir: Path, manifest: Dict[str, str]) -> None:
    manifest_path = output_dir / _MANIFEST_NAME
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )


def _wrap_svg_html(svg: str, width: int, height: int, transparent: bool) -> str:
    bg = "transparent" if transparent else "white"
    return (
        f'<html><body style="margin:0;padding:0;display:flex;'
        f'align-items:center;justify-content:center;'
        f'width:{width}px;height:{height}px;background:{bg}">'
        f'{svg}</body></html>'
    )


def _launch_chromium(p):
    """Launch Playwright's bundled Chromium, falling back to installed Edge/Chrome."""
    try:
        return p.chromium.launch()
    except Exception:
        for channel in ("msedge", "chrome"):
            try:
                return p.chromium.launch(channel=channel)
            except Exception:
                continue
        raise


def render_svg_to_png(
    svg_content: str,
    output_path: str | Path,
    width: int = 400,
    height: int = 400,
    transparent: bool = True,
) -> Path:
    """Render a single SVG string to a PNG file using headless Chromium."""
    from playwright.sync_api import sync_playwright

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    vw, vh = _viewport_for_svg(svg_content, width, height)
    html_doc = _wrap_svg_html(svg_content, vw, vh, transparent)

    with sync_playwright() as p:
        browser = _launch_chromium(p)
        page = browser.new_page(viewport={"width": vw, "height": vh})
        page.set_content(html_doc)
        page.screenshot(path=str(output_path), omit_background=transparent)
        browser.close()

    return output_path


def render_svgs_batch(
    items: List[dict],
    output_dir: str | Path,
    width: int = 400,
    height: int = 400,
    transparent: bool = True,
    progress_callback=None,
) -> Dict[str, Path]:
    """Render multiple SVGs to PNGs with content-hash caching.

    Skips launching Chromium entirely if every requested PNG already exists and
    matches its recorded SVG content hash.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = _load_manifest(output_dir)
    results: Dict[str, Path] = {}
    to_render = []

    for item in items:
        key = item["key"]
        svg = item["svg"]
        filepath = output_dir / f"{key}.png"
        h = _svg_hash(svg, width, height, transparent)
        if filepath.exists() and manifest.get(key) == h:
            results[key] = filepath
        else:
            to_render.append((key, svg, filepath, h))

    if not to_render:
        if progress_callback and results:
            progress_callback(f"  All {len(results)} PNG illustrations already up to date.")
        return results

    if progress_callback and results:
        progress_callback(
            f"  Rendering {len(to_render)} changed/new illustrations "
            f"({len(results)} cached)..."
        )

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = _launch_chromium(p)
        page = browser.new_page(viewport={"width": width, "height": height})

        for i, (key, svg, filepath, h) in enumerate(to_render, start=1):
            vw, vh = _viewport_for_svg(svg, width, height)
            page.set_viewport_size({"width": vw, "height": vh})
            page.set_content(_wrap_svg_html(svg, vw, vh, transparent))
            page.screenshot(path=str(filepath), omit_background=transparent)
            results[key] = filepath
            manifest[key] = h

            if progress_callback and i % 5 == 0:
                progress_callback(f"  Rendered {i}/{len(to_render)} images...")

        browser.close()

    _save_manifest(output_dir, manifest)

    if progress_callback:
        progress_callback(f"  Rendered {len(to_render)}/{len(to_render)} images.")

    return results
