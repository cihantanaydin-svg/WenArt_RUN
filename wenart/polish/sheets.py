"""A/B sheets of a polish run (round P1, 14 Dec 2026): ``<cam>_ab_preview.jpg``, one per view.

Left to right: the Cycles render, the polished image, the gate overlay (the render darkened outside the building-shell
region, the region outlined in cyan; the gate's debug tile of the attempt when the view was decided by the whole-image gate).
Under the three panels: one line of what was shown, the gate verdict with the failed checks and the region share, one line
per attempt (rung, control, decision), and the prompt. With every rung made (``--all-rungs``) the polished panel is the first
accepted rung; a view with no accepted rung shows its first rung marked REJECTED, so the A/B always has a picture to judge.
The presumed-bad probe is never shown as the polish: a view it held is titled HELD and shows its first rung only when the A/B
made one; the probe is named in the attempt lines.

The sheets are plain previews (<= 300 KB, ``runner.write_preview``), so the pod job's copy rule takes them.
"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Optional

import numpy as np

from wenart import views as V
from wenart.polish.runner import accepted, write_preview

PANEL_W = 640
SHEET_W = 3 * PANEL_W
TEXT_PX = 15
LINE_PX = 19
BG = (24, 24, 24)
FG = (235, 235, 235)
BAD = (255, 120, 100)
GOOD = (130, 230, 140)


def _font(size: int):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:                       # Pillow < 10.1: the fixed bitmap font
        return ImageFont.load_default()


def _fit(rgb, width: int, height: Optional[int] = None) -> np.ndarray:
    from PIL import Image
    img = Image.fromarray(np.ascontiguousarray(np.asarray(rgb, dtype=np.uint8)[:, :, :3]))
    h = height if height is not None else max(1, round(img.height * width / img.width))
    return np.asarray(img.resize((width, h), Image.LANCZOS))


def probe_state(view: dict) -> Optional[str]:
    """``"accepted"`` when the presumed-bad probe of the view was accepted by the gate (the gate does not discriminate),
    ``"not judged"`` when it could not be judged, else None."""
    probe = view.get("phase3_probe")
    if not probe:
        return None
    if probe.get("discriminates") is False:
        return "accepted"
    return "not judged" if probe.get("discriminates") is None else None


def held(view: dict) -> bool:
    """True when the probe held the view: the probe was accepted or not judged and the view's final is Cycles. A view the probe
    did not judge can still be final ``polished`` (``--all-rungs``: the coordinator's rule); the sheet then says what is final."""
    return probe_state(view) is not None and view.get("final") != "polished"


def chosen_attempt(view: dict) -> tuple[Optional[dict], str]:
    """``(attempt, label)``: the final attempt of a polished view, else the first ladder attempt that has an image (REJECTED).

    The label follows the view's ``final``, not the probe alone (review of round P1, pass 3). The presumed-bad probe (role
    ``presumed_bad``) is never the polish: a view the probe held (final Cycles) is labelled "HELD: gate not discriminating
    (probe a<k> accepted)" and shows its first ladder rung when the A/B made one, else nothing (the polished panel then
    shows Cycles). A view the probe did not judge that is final ``polished`` (``--all-rungs``) says so in its label."""
    recs = [a for a in view.get("attempts") or [] if a.get("png") and a.get("role") != "presumed_bad"]
    by_k = {a["k"]: a for a in recs}
    state = probe_state(view)
    k = (view.get("phase3_probe") or {}).get("k")
    if view.get("final") == "polished" and view.get("final_attempt") in by_k:
        a = by_k[view["final_attempt"]]
        note = "" if state is None else f" (probe a{k} {state}: the gate is not validated on this view)"
        return a, f"polished a{a['k']}{note}"
    if state is not None:
        why = f"gate not discriminating (probe a{k} accepted)" if state == "accepted" else f"probe a{k} not judged"
        return (recs[0] if recs else None), f"HELD: {why}" + (f"; a{recs[0]['k']} shown, not final" if recs else "")
    if recs:
        a = recs[0]
        return a, f"REJECTED a{a['k']} (Cycles kept)" if not accepted(a) else f"a{a['k']} accepted, not final"
    return None, "no polished image"


def verdict_line(rec: Optional[dict]) -> str:
    if not rec:
        return "gate: -"
    gate = rec.get("gate") or {}
    if rec.get("error"):
        return f"error: {rec['error']}"[:150]
    out = f"gate: {gate.get('decision') or '-'}"
    reasons = gate.get("reasons") or []
    if reasons:
        out += " (" + "; ".join(f"{r.get('check')} {r.get('region')} {r.get('value'):.3g} {r.get('op')} {r.get('threshold')}"
                                if isinstance(r.get("value"), (int, float)) else f"{r.get('check')} {r.get('region')}"
                                for r in reasons[:3]) + ")"
    sr = (gate.get("metrics") or {}).get("structure_region")
    if sr:
        if sr.get("mode") == "walls_and_openings":
            out += f"; compared: the building's shell, {100 * float(sr.get('region_share') or 0):.1f}% of the view"
        else:
            out += f"; compared: whole image ({sr.get('reason')})"
    return out


def attempt_line(rec: dict) -> str:
    gate = (rec.get("gate") or {}).get("decision") or ("error" if rec.get("error") else "-")
    if rec.get("role") == "presumed_bad":
        return (f"a{rec['k']} PROBE (presumed bad: strength {rec.get('strength')}, no control): {gate}"
                + ("; the gate must reject it" if gate == "accept" else ""))
    return f"a{rec['k']} strength {rec.get('strength')} {rec.get('control') or 'no control'} x{rec.get('scale')}: {gate}"


def overlay_panel(folder: Path, rec: Optional[dict], source_rgb) -> tuple[np.ndarray, str]:
    for key, label in (("overlay_jpg", "gate region"), ("debug_jpg", "gate debug image")):
        name = (rec or {}).get(key)
        if name and (folder / name).is_file():
            return V.read_rgb(folder / name), label
    return source_rgb, "no gate overlay"


def sheet_for(folder: Path, view: dict) -> Optional[np.ndarray]:
    from PIL import Image, ImageDraw
    src = folder / view["source_png"] if not Path(view["source_png"]).is_absolute() else Path(view["source_png"])
    if not src.is_file():
        return None
    cycles = V.read_rgb(src)
    rec, label = chosen_attempt(view)
    polished = V.read_rgb(folder / rec["png"]) if rec and (folder / rec["png"]).is_file() else cycles
    overlay, overlay_label = overlay_panel(folder, rec, cycles)
    height = max(1, round(cycles.shape[0] * PANEL_W / cycles.shape[1]))
    panels = [_fit(cycles, PANEL_W, height), _fit(polished, PANEL_W, height), _fit(overlay, PANEL_W, height)]
    titles = ["Cycles", label, overlay_label]
    state = probe_state(view)
    if held(view):
        lines = [(f"HELD: the presumed-bad probe was {state}: the gate holds nothing on this view; Cycles kept", BAD)]
        if rec is not None:
            lines.append((f"{verdict_line(rec)} (shown for the A/B only)", BAD))
    else:
        lines = [(verdict_line(rec), BAD if rec is None or not accepted(rec) else GOOD)]
    lines += [(attempt_line(a), FG) for a in view.get("attempts") or []]
    wrapped = textwrap.wrap("prompt: " + (view.get("prompt") or "-"), width=int(SHEET_W / (TEXT_PX * 0.5)))
    lines += [(w, FG) for w in wrapped[:5]]
    band = 24
    canvas = Image.new("RGB", (SHEET_W, band + height + 8 + LINE_PX * (len(lines) + 1)), BG)
    draw = ImageDraw.Draw(canvas)
    font = _font(TEXT_PX)
    for i, (panel, title) in enumerate(zip(panels, titles)):
        canvas.paste(Image.fromarray(panel), (i * PANEL_W, band))
        draw.text((i * PANEL_W + 6, 4), f"{view['camera']} | {title}", fill=FG, font=font)
    y = band + height + 6
    for text, colour in lines:
        draw.text((6, y), text, fill=colour, font=font)
        y += LINE_PX
    return np.asarray(canvas)


def write_sheets(manifest_path, out_dir=None) -> list[Path]:
    """Write ``<cam>_ab_preview.jpg`` for every view of the manifest that has a Cycles render; returns the paths."""
    mpath = Path(manifest_path)
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    folder = mpath.parent
    out = Path(out_dir) if out_dir else folder
    written = []
    for view in manifest.get("views") or []:
        img = sheet_for(folder, view)
        if img is None:
            continue
        written.append(write_preview(img, out / f"{view['camera']}_ab_preview.jpg", width=SHEET_W))
    return written
