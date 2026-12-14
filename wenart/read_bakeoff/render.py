"""Images of the bake-off: a window of a DXF drawn like ``wenart.synthetic.raster.preview_from_dxf(window=...)``, with
highlights on top.

What: ``DxfDoc`` loads one DXF once (``ezdxf.recover``, as ``preview_from_dxf``), indexes the model space entities by
bounding box and draws only the entities that touch a window (a 60,000-entity file would cost 25 s per call otherwise);
the figure is the same (white paper, black linework whatever the CAD colours, the ezdxf matplotlib backend, axes off,
limits = the window). Highlights: DXF entities by handle, a ring around a point, a segment, all in red, drawn after the
drawing: red is only ever the mark. The long side of every image is
at most ``LONG_SIDE`` = 1568 px (the size the frontier models take without resizing) and the file is a JPEG of
quality ``QUALITY``: the same input gives the same bytes.

Why: a window's picture is what every arm of the bake-off sees; it must be made the same way for all of them and must
not carry the answer (no text added to the picture except the numbers of the thumbnails sheet).
"""
from __future__ import annotations

import math
import re
import tempfile
from pathlib import Path
from typing import Iterable, Optional, Sequence

LONG_SIDE = 1568
QUALITY = 82
DPI = 100
RED = "#e6194b"
HANDLE_RE = re.compile(r"^[0-9A-Fa-f]+$")
MAX_HIGHLIGHT_HANDLES = 80


def window_around(point: Sequence[float], half: float) -> tuple:
    """A square window of half-size ``half`` around ``point``."""
    return (point[0] - half, point[1] - half, point[0] + half, point[1] + half)


def pad_window(window: Sequence[float], share: float = 0.04) -> tuple:
    w, h = window[2] - window[0], window[3] - window[1]
    return (window[0] - w * share, window[1] - h * share, window[2] + w * share, window[3] + h * share)


def intersects(a: Sequence[float], b: Sequence[float]) -> bool:
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def parse_handles(text: str) -> list:
    """The DXF handles named by an evidence entity string of the reader: ``LINE:16A5E7,ARC:16A5E8``, ``LINE:A+LINE:B``,
    ``LINE:2574F5/F6/F7`` (the last digits replaced), ``LINE:182002-182003`` (a range), ``HATCH:16A9B8#0``. A nested
    block path (``INSERT:7C9C9/10/147``) names no plain handle and gives none."""
    out: list = []
    for tok in re.split(r"[,+]", text or ""):
        if ":" not in tok:
            continue
        kind, rest = tok.split(":", 1)
        rest = rest.split("#", 1)[0].strip()
        if "-" in rest:
            a, _, b = rest.partition("-")
            if HANDLE_RE.match(a) and HANDLE_RE.match(b):
                lo, hi = int(a, 16), int(b, 16)
                if 0 <= hi - lo <= 40:
                    out += [format(v, "X") for v in range(lo, hi + 1)]
            continue
        if "/" in rest:
            if kind.upper() == "INSERT":
                continue
            parts = rest.split("/")
            if not all(HANDLE_RE.match(p) for p in parts):
                continue
            first = parts[0]
            out.append(first.upper())
            for p in parts[1:]:
                if len(p) <= len(first):
                    out.append((first[:len(first) - len(p)] + p).upper())
            continue
        if HANDLE_RE.match(rest):
            out.append(rest.upper())
    seen: set = set()
    uniq = [h for h in out if not (h in seen or seen.add(h))]
    return uniq[:MAX_HIGHLIGHT_HANDLES]


def entity_ids(text: str) -> list:
    """The entity ids (``KIND:HANDLE``, as the strokes of a page and the packet name them) an evidence entity string names, the forms of
    ``parse_handles`` (``+`` or ``,`` between entities, the ``/F6`` and ``-182003`` shortcuts) expanded. One reader of the string for the
    verdicts, the evidence of a wall and the reading check (round R4, review fix B6)."""
    out: list = []
    for tok in re.split(r"[,+]", text or ""):
        if ":" not in tok:
            continue
        kind = tok.split(":", 1)[0].strip().upper()
        out += [f"{kind}:{h}" for h in parse_handles(tok)]
    return list(dict.fromkeys(out))


def _mtext_box(entity) -> Optional[tuple]:
    """(x0, y0, x1, y1) of a MTEXT from its insert, its character height (``char_height``: an MTEXT has no ``height``, asking for it raises, which
    left every MTEXT out of the index), its lines and its attachment point (1 to 9: top / middle / bottom by left / centre / right). Round R3
    (item 5): the width is the drawn column's (``width``) or the longest line at 0.6 of the height a letter."""
    ins = entity.dxf.insert
    h = float(entity.dxf.get("char_height", 0) or 0) or 1.0
    lines = [ln for ln in (entity.plain_text() or " ").split("\n")] or [" "]
    w = float(entity.dxf.get("width", 0) or 0) or max(len(ln) for ln in lines) * h * 0.6
    w = max(w, h * 0.6)
    hh = max(1, len(lines)) * h * 1.4
    ap = int(entity.dxf.get("attachment_point", 1) or 1)
    col, row = (ap - 1) % 3, (ap - 1) // 3                     # col 0 left, 1 centre, 2 right; row 0 top, 1 middle, 2 bottom
    x0 = ins[0] - w * col / 2.0
    y0 = ins[1] - hh * (1 - row / 2.0)
    return (x0, y0, x0 + w, y0 + hh)


def _bbox_of(entity, cache) -> Optional[tuple]:
    """(x0, y0, x1, y1) of one entity, cheap for the common types, ``ezdxf.bbox`` for the rest; None when unknown."""
    t = entity.dxftype()
    try:
        if t == "LINE":
            a, b = entity.dxf.start, entity.dxf.end
            return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
        if t == "LWPOLYLINE":
            pts = list(entity.get_points("xy"))
            if not pts:
                return None
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            return (min(xs), min(ys), max(xs), max(ys))
        if t in ("CIRCLE", "ARC"):
            c, r = entity.dxf.center, float(entity.dxf.radius)
            return (c[0] - r, c[1] - r, c[0] + r, c[1] + r)
        if t == "MTEXT":
            return _mtext_box(entity)
        if t in ("TEXT", "ATTDEF", "ATTRIB"):
            p = entity.dxf.insert
            h = float(entity.dxf.get("height", 0) or 1.0)         # round R3: a TEXT of height 0 asked for ``char_height`` too, which raises
            n = len(getattr(entity, "text", "") or getattr(entity.dxf, "text", "") or "") + 2
            m = h * n
            return (p[0] - m, p[1] - m, p[0] + m, p[1] + m)
        if t == "POINT":
            p = entity.dxf.location
            return (p[0], p[1], p[0], p[1])
        from ezdxf import bbox as B
        box = B.extents([entity], cache=cache)
        if not box.has_data:
            return None
        return (box.extmin[0], box.extmin[1], box.extmax[0], box.extmax[1])
    except Exception:
        return None


def _text_of(entity) -> str:
    t = entity.dxftype()
    try:
        if t == "MTEXT":
            return entity.plain_text().replace("\n", " ").strip()
        if t in ("TEXT", "ATTDEF", "ATTRIB"):
            return str(entity.dxf.text).strip()
    except Exception:
        return ""
    return ""


class DxfDoc:
    """One DXF, loaded once, with its model space indexed by bounding box."""

    def __init__(self, path):
        import logging

        import ezdxf
        import ezdxf.recover
        from ezdxf import bbox as B

        logging.getLogger("ezdxf").setLevel(logging.ERROR)       # a missing style is replaced, not worth a line per call
        self.path = Path(path)
        from wenart.cad_text import read_dxf as _read_dxf
        self.doc = _read_dxf(self.path)[0]
        self.msp = self.doc.modelspace()
        cache = B.Cache()
        self.index: list = []
        for e in self.msp:
            box = _bbox_of(e, cache)
            if box is not None and all(math.isfinite(v) for v in box):
                self.index.append((e, box))

    # -------------------------------------------------------------------------------------------------------- queries
    def entities_in(self, window: Sequence[float]) -> list:
        w = pad_window(window)
        return [e for e, box in self.index if intersects(box, w)]

    def texts_in(self, window: Sequence[float], limit: int = 800) -> list:
        """The distinct short texts (as written, upper-cased) of the entities inside the window (the anchors check of Q4)."""
        out: set = set()
        for e, box in self.index:
            if e.dxftype() in ("TEXT", "MTEXT", "ATTDEF", "ATTRIB") and window[0] <= (box[0] + box[2]) / 2 <= window[2] \
                    and window[1] <= (box[1] + box[3]) / 2 <= window[3]:
                s = _text_of(e)
                if s and len(s) <= 60:
                    out.add(s.upper())
        return sorted(out)[:limit]

    def blocks_in(self, window: Sequence[float], limit: int = 400) -> list:
        """The distinct block names (upper-cased) of the INSERTs whose centre lies inside the window (symbols: a stair or a
        lift block names itself)."""
        out: set = set()
        for e, box in self.index:
            if e.dxftype() == "INSERT" and window[0] <= (box[0] + box[2]) / 2 <= window[2] \
                    and window[1] <= (box[1] + box[3]) / 2 <= window[3]:
                try:
                    out.add(str(e.dxf.name).upper())
                except Exception:
                    continue
        return sorted(out)[:limit]

    def has_handle(self, handle: str) -> bool:
        return self.doc.entitydb.get(handle) is not None

    def entity_bbox(self, handles: Iterable[str]) -> Optional[tuple]:
        boxes = []
        for h in handles:
            e = self.doc.entitydb.get(h)
            if e is not None:
                b = _bbox_of(e, None)
                if b:
                    boxes.append(b)
        if not boxes:
            return None
        return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))

    # ------------------------------------------------------------------------------------------------------- drawing
    def render(self, window: Sequence[float], out: Path, *, handles: Sequence[str] = (), rings: Sequence = (),
               segments: Sequence = (), long_side: int = LONG_SIDE) -> tuple:
        """Draw ``window`` into ``out`` (JPEG). ``handles``: DXF entities in red; ``rings``: ``(x, y, radius)`` circles;
        ``segments``: ``((x0, y0), (x1, y1))`` thick lines. Returns the image size (w, h)."""
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle
        from ezdxf.addons.drawing import Frontend, RenderContext
        from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        from PIL import Image

        wx, wy = window[2] - window[0], window[3] - window[1]
        if wx <= 0 or wy <= 0:
            raise ValueError(f"empty window {window}")
        scale = long_side / DPI / max(wx, wy)
        fig = plt.figure(figsize=(wx * scale, wy * scale), dpi=DPI)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_axis_off()
        ctx = RenderContext(self.doc)
        ctx.set_current_layout(self.msp)
        # white paper and black linework whatever the CAD colours are: ACI 7 is white on a white background and a red CAD line
        # would clash with the red mark, so red is only ever the highlight
        config = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
        frontend = Frontend(ctx, MatplotlibBackend(ax, adjust_figure=False), config=config)
        frontend.draw_entities(self.entities_in(window))
        for h in handles:
            e = self.doc.entitydb.get(h)
            if e is None:
                continue
            for xs, ys in _polylines_of(e):
                ax.plot(xs, ys, color="white", linewidth=8.0, zorder=99, solid_capstyle="round")
                ax.plot(xs, ys, color=RED, linewidth=3.6, zorder=100, solid_capstyle="round")
        for x, y, r in rings:
            ax.add_patch(Circle((x, y), r, fill=False, edgecolor="white", linewidth=8.0, zorder=100))
            ax.add_patch(Circle((x, y), r, fill=False, edgecolor=RED, linewidth=3.6, zorder=101))
        for (x0, y0), (x1, y1) in segments:
            ax.plot([x0, x1], [y0, y1], color="white", linewidth=9.0, zorder=99, solid_capstyle="round")
            ax.plot([x0, x1], [y0, y1], color=RED, linewidth=4.0, zorder=100, solid_capstyle="round")
        ax.set_xlim(window[0], window[2])
        ax.set_ylim(window[1], window[3])
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "w.png"
            fig.savefig(png, dpi=DPI, facecolor="white")
            plt.close(fig)
            with Image.open(png) as im:
                im = im.convert("RGB")
                if max(im.size) > long_side:
                    k = long_side / max(im.size)
                    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                im.save(out, "JPEG", quality=QUALITY)
                return im.size


def _polylines_of(entity) -> list:
    """Flattened (xs, ys) polylines of a LINE, ARC, CIRCLE, polyline or spline entity (an INSERT gives its parts)."""
    t = entity.dxftype()
    out: list = []
    try:
        if t == "INSERT":
            for sub in entity.virtual_entities():
                out += _polylines_of(sub)
            return out
        from ezdxf import path as P
        pth = P.make_path(entity)
        for sub in pth.sub_paths():
            pts = list(sub.flattening(0.02))
            if len(pts) >= 2:
                out.append(([p.x for p in pts], [p.y for p in pts]))
    except Exception:
        return out
    return out


def contact_sheet(images: Sequence[Path], out: Path, tile: int = 360, cols: int = 3) -> Path:
    """The numbered thumbnails of Q2: the images in a grid, each with its number (1-based) in a box in its corner."""
    from PIL import Image, ImageDraw

    n = len(images)
    rows = max(1, math.ceil(n / cols))
    sheet = Image.new("RGB", (cols * tile, rows * tile), "white")
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(images):
        with Image.open(path) as im:
            im = im.convert("RGB")
            k = (tile - 8) / max(im.size)
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
            x, y = (i % cols) * tile + 4, (i // cols) * tile + 4
            sheet.paste(im, (x, y))
            draw.rectangle([x, y, x + 34, y + 30], fill=RED)
            draw.text((x + 8, y + 7), str(i + 1), fill="white")
            draw.rectangle([(i % cols) * tile + 1, (i // cols) * tile + 1, (i % cols + 1) * tile - 2,
                            (i // cols + 1) * tile - 2], outline="#999999")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, "JPEG", quality=QUALITY)
    return out
