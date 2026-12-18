"""Sheets of the first look 1A (``python -m wenart.polish first_look_sheets``, CPU only).

One JPEG per view, ``<project>__<cam>_first_look.jpg``: the Cycles render first, then every rung that was made, three panels
to a row. Each panel is captioned with the strength, the control and the gate's share of kept lines (``edges`` global and,
when the gate compared the building shell of phase 3, the lowest region value with its name). The gate decided nothing
(``measured_only``); the caption is a measurement. The sheets read the preview JPEGs and ``first_look_manifest.json`` that the
pod job copies into its results folder (``first_look/``).
"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Optional

import numpy as np

PANEL_W = 640
COLS = 3
BAND = 44
LINE_PX = 18
TEXT_PX = 15
BG = (24, 24, 24)
FG = (235, 235, 235)
DIM = (170, 170, 170)
MANIFEST_NAME = "first_look_manifest.json"
MAX_BYTES = 1_200_000


def find_folder(results: Path) -> Optional[Path]:
    """The folder that holds ``first_look_manifest.json``: ``results`` itself, ``results/first_look`` or one below."""
    for cand in (results, results / "first_look", *sorted(results.glob("*/first_look")), *sorted(results.glob("first_look/*"))):
        if (cand / MANIFEST_NAME).is_file():
            return cand
    return None


def pct(value) -> str:
    return "-" if not isinstance(value, (int, float)) else f"{100 * float(value):.0f}%"


def caption(attempt: dict) -> list[str]:
    """The two caption lines of a rung: its settings and the kept lines."""
    kl = attempt.get("kept_lines") or {}
    line1 = f"a{attempt.get('k')}  strength {attempt.get('strength')}  {attempt.get('control')}"
    if attempt.get("size") not in (None, "native"):
        line1 += f"  {attempt['size']}"
    if attempt.get("error"):
        return [line1, f"FAILED: {attempt['error']}"[:90]]
    line2 = f"kept lines {pct(kl.get('edges_global'))}"
    if kl.get("edges_region_min") is not None:
        line2 += f", region {pct(kl['edges_region_min'])} ({str(kl.get('edges_region_min_id') or '').replace('struct:', '')})"
    if not attempt.get("gate"):
        line2 = "not measured" + (f" ({attempt['gate_error']})"[:60] if attempt.get("gate_error") else "")
    return [line1, line2]


def _font(size: int):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _panel(path: Path, height: int) -> np.ndarray:
    from PIL import Image
    if path.is_file():
        return np.asarray(Image.open(path).convert("RGB").resize((PANEL_W, height), Image.LANCZOS))
    return np.full((height, PANEL_W, 3), 60, dtype=np.uint8)


def sheet_for(folder: Path, view: dict) -> Optional[np.ndarray]:
    from PIL import Image, ImageDraw
    if not view.get("cycles_preview"):
        return None
    cycles = folder / view["cycles_preview"]
    if not cycles.is_file():
        return None
    from PIL import Image as _I
    with _I.open(cycles) as im:
        height = max(1, round(im.height * PANEL_W / im.width))
    panels = [(_panel(cycles, height), [f"Cycles ({view.get('controls_from')}, {view.get('render_source')})",
                                         f"{view.get('view_kind')} view, measured only: no rung is the final"])]
    for a in view.get("attempts") or []:
        panels.append((_panel(folder / a["preview"], height) if a.get("preview") else
                       np.full((height, PANEL_W, 3), 60, dtype=np.uint8), caption(a)))
    rows = (len(panels) + COLS - 1) // COLS
    prompt_lines = textwrap.wrap("prompt: " + (view.get("prompt") or "-"), width=int(COLS * PANEL_W / (TEXT_PX * 0.5)))[:4]
    top = 28
    canvas = Image.new("RGB", (COLS * PANEL_W, top + rows * (height + BAND) + LINE_PX * (len(prompt_lines) + 1)), BG)
    draw = ImageDraw.Draw(canvas)
    font = _font(TEXT_PX)
    draw.text((6, 5), f"{view['project']} | {view['camera']}", fill=FG, font=font)
    for i, (arr, lines) in enumerate(panels):
        x, y = (i % COLS) * PANEL_W, top + (i // COLS) * (height + BAND)
        canvas.paste(Image.fromarray(arr), (x, y))
        for j, text in enumerate(lines):
            draw.text((x + 6, y + height + 4 + j * LINE_PX), text, fill=FG if j == 0 else DIM, font=font)
    y = top + rows * (height + BAND) + 4
    for text in prompt_lines:
        draw.text((6, y), text, fill=DIM, font=font)
        y += LINE_PX
    return np.asarray(canvas)


def write_first_look_sheets(results, out_dir) -> list[Path]:
    """Write one sheet per view of the run found under ``results``; returns the paths (empty when there is no manifest)."""
    from wenart.polish.runner import write_preview
    folder = find_folder(Path(results))
    if folder is None:
        return []
    manifest = json.loads((folder / MANIFEST_NAME).read_text(encoding="utf-8"))
    out = Path(out_dir)
    written = []
    for view in manifest.get("views") or []:
        img = sheet_for(folder, view)
        if img is not None:
            written.append(write_preview(img, out / f"{view['project']}__{view['camera']}_first_look.jpg",
                                         max_bytes=MAX_BYTES))
    return written
