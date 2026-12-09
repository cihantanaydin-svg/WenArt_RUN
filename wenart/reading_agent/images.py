"""The packet's images: a window of a drawing with a banner, labels and marks, and the manifest that maps a pixel back to the drawing.

What: ``Imager`` draws a window of a DXF with ``wenart.read_bakeoff.render.DxfDoc`` (white paper, black linework, red marks,
the same figure as the bake-off's), puts a banner strip above it (the thing's id, class, level and title), draws blue labels and
boxes in the window's own coordinates, and records in ``images.json`` what ``Source.image_box`` needs to turn a pixel box on the
image into a box of the drawing: the file, the window in DXF units, the size and the banner height.

Why: the reader points at ids or at a pixel box on a named image; code resolves it. The same function makes every image, so a
pixel always maps back the same way. Blue is the labels' colour (red is only ever the mark of the question).

How: pure drawing; the long side of an image is ``crop_px`` (a sheet: ``sheet_px``); the banner is ``banner_px`` high and counts in
the pixel y of a box (the image's top-left corner is 0,0).
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

from wenart.read_bakeoff import render as RN

BLUE = "#0b4fd1"


def _font(px: int):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=px)
    except TypeError:                        # an older Pillow: the one fixed font
        return ImageFont.load_default()


def annotate(path: Path, window: Sequence[float], banner_px: int, text: str = "", label_px: int = 22,
             boxes: Sequence = (), labels: Sequence = ()) -> tuple:
    """Add a banner with ``text`` above the image at ``path`` and draw ``boxes`` (``(box, label)``, DXF boxes) and ``labels``
    (``(point, text)``, DXF points) on it, in place. Returns the new size (w, h) including the banner."""
    from PIL import Image, ImageDraw

    path = Path(path)
    with Image.open(path) as im0:
        im0 = im0.convert("RGB")
        w, h = im0.size
        im = Image.new("RGB", (w, h + banner_px), "white")
        im.paste(im0, (0, banner_px))
    draw = ImageDraw.Draw(im)
    wx0, wy0, wx1, wy1 = window

    def px(p):
        return ((p[0] - wx0) / (wx1 - wx0) * w, banner_px + (wy1 - p[1]) / (wy1 - wy0) * h)
    f = _font(label_px)
    for box, lab in boxes:
        a, b = px((box[0], box[3])), px((box[2], box[1]))
        draw.rectangle([a[0], a[1], b[0], b[1]], outline=BLUE, width=3)
        if lab:
            tw = draw.textlength(lab, font=f)
            draw.rectangle([a[0], a[1], a[0] + tw + 8, a[1] + label_px + 6], fill="white", outline=BLUE)
            draw.text((a[0] + 4, a[1] + 2), lab, fill=BLUE, font=f)
    for pt, lab in labels:
        a = px(pt)
        tw = draw.textlength(lab, font=f)
        draw.rectangle([a[0], a[1], a[0] + tw + 8, a[1] + label_px + 6], fill="white", outline=BLUE)
        draw.text((a[0] + 4, a[1] + 2), lab, fill=BLUE, font=f)
    if banner_px:
        draw.rectangle([0, 0, w, banner_px], fill="#eef3ff")
        draw.text((6, 4), text[:230], fill=BLUE, font=_font(max(12, banner_px - 14)))
    im.save(path, "JPEG", quality=RN.QUALITY)
    return im.size


class Imager:
    """Draws the packet's images into ``<packet>/images`` and keeps ``images.json``."""

    def __init__(self, src, packet: Path, p: dict):
        self.src = src
        self.packet = Path(packet)
        self.p = p
        self.manifest: dict = {}

    def path(self, name: str) -> Path:
        return self.packet / "images" / f"{name}.jpg"

    def draw(self, name: str, file: Optional[str], window: Sequence[float], *, text: str = "", region: Optional[str] = None,
             level: Optional[str] = None, handles: Sequence[str] = (), rings: Sequence = (), segments: Sequence = (),
             boxes: Sequence = (), labels: Sequence = (), long_side: Optional[int] = None) -> Optional[dict]:
        """One image (name = file stem); None when the drawing is missing or the window empty."""
        doc = self.src.doc(file)
        if doc is None or window is None:
            return None
        out = self.path(name)
        try:
            w, h = doc.render(window, out, handles=list(handles), rings=list(rings), segments=list(segments),
                              long_side=long_side or self.p["crop_px"])
            size = annotate(out, window, self.p["banner_px"], text, self.p["label_px"], boxes, labels)
        except Exception:  # noqa: BLE001 - a window that cannot be drawn is left out and said by the caller
            return None
        entry = {"name": name, "path": f"images/{name}.jpg", "file": file, "window": [float(v) for v in window],
                 "size": [int(size[0]), int(size[1])], "banner_px": self.p["banner_px"], "region": region, "level": level,
                 "text": text}
        self.manifest[name] = entry
        return entry

    def window_around(self, centre: Sequence[float], half_m: float, mpu: float) -> tuple:
        half = half_m / (mpu or 0.01)
        return (centre[0] - half, centre[1] - half, centre[0] + half, centre[1] + half)
