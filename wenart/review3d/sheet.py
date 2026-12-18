"""``python -m wenart.review3d sheet``: the same view of two builds (before, after) side by side with the drawing.

Both ``views.json`` files (``<work>/<p>/review3d/``) are read; a view id found in both is one sheet: the model before, the
model after and the drawing (the views of one project are drawn at one scale and frame, so the three pictures line up);
a view without a drawing (bird's-eye) has two columns. The pictures are cut by a changed pixel count when the two builds
differ in size (a changed building box): each is scaled to the same height.
"""
from __future__ import annotations

import json
from pathlib import Path

from wenart.review3d import views as V

COLUMN_MAX = 760


def load(work, project) -> dict:
    path = Path(work) / project / "review3d" / "views.json"
    return {v["id"]: v for v in json.loads(path.read_text(encoding="utf-8")).get("views") or []}


def fit(img, height: int):
    from PIL import Image

    k = height / img.height
    return img.resize((max(1, int(img.width * k)), height), Image.LANCZOS)


def make_sheets(project: str, before, after, out) -> list:
    """The sheets of the views both runs hold; returns their paths."""
    from PIL import Image, ImageDraw

    a, b = load(before, project), load(after, project)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for vid in sorted(set(a) & set(b)):
        cols = [("before", a[vid]["images"].get("model")), ("after", b[vid]["images"].get("model")),
                ("drawing", b[vid]["images"].get("drawing") or a[vid]["images"].get("drawing"))]
        imgs = [(name, Image.open(p).convert("RGB")) for name, p in cols if p and Path(p).is_file()]
        if len(imgs) < 2 or imgs[0][0] != "before" or imgs[1][0] != "after":
            continue
        h = min(COLUMN_MAX * 2, max(im.height for _n, im in imgs))
        tiles = [(n, fit(im, h)) for n, im in imgs]
        strip = 34
        sheet = Image.new("RGB", (sum(t.width for _n, t in tiles) + 10 * (len(tiles) - 1), h + strip + 30), (255, 255, 255))
        dr = ImageDraw.Draw(sheet)
        dr.rectangle((0, 0, sheet.width, strip), fill=(30, 30, 30))
        dr.text((8, 7), f"{project}  {vid}", font=V.font(18, True), fill=(255, 255, 255))
        x = 0
        for name, t in tiles:
            sheet.paste(t, (x, strip + 30))
            dr.text((x + 8, strip + 6), {"before": "BEFORE: old model", "after": "AFTER: edited model",
                                         "drawing": "the drawing"}[name], font=V.font(16, True), fill=(0, 0, 0))
            x += t.width + 10
        made.append(V.save_jpg(sheet, out / f"{project}_{vid}_before_after.jpg"))
    return made
