"""The window census of a level's plan (5 Dec 2026, round C2b review fix 1; tightened 6 Dec 2026): is a window DRAWN where
the rule wants to infer one?

What: ``Census.of(building, lid, drawn, texts)`` learns, from the level's own read windows, which layers and which INSERT
names carry window glazing: a layer (or block name) qualifies when strokes of it lie in the boxes of at least half of
the read windows (``MIN_WINDOW_SHARE``) and in at least ``MIN_OPENING_SHARE`` of the read windows and doors it touches
together (a door layer, a wall layer or a block that stands in every opening is no window layer). A layer never qualifies
when
- the ingest's own role classification of its name (``layer_names.layer_roles``) says wall, plaster, structure (columns),
  hatch, dimension, axis, door, stair, text, furniture, finish, sanitary, section or site (``NOT_GLAZING_ROLES``);
- it is layer ``0`` (a block's contents take the layer of the INSERT): such strokes qualify only through their block name
  (a block name is judged by the same vocabulary: 'KOLONLAR 444' is columns);
- its strokes run along most of the level's plain wall length (``WALL_RUN_SHARE`` of the longest walls: a layer that
  draws the walls draws them wherever there are walls);
- the walls were read from it.
A block also never qualifies when it stands away from the read windows inside the level's rooms (``ROOM_INSET_M`` in from
the room's edge, ``AWAY_FROM_WINDOW_M`` from every read window): a window symbol stands in its wall, a sink or a cabinet
stands in a room (a block name with a sanitary or furniture word is refused by the role vocabulary first).
A level learns only from ``MIN_LEARN_WINDOWS`` or more read windows (one window can teach any layer: a gap read as a window
with a text layer beside it); with fewer it borrows from the building's other levels, and when nothing can be borrowed its
window size tags are the only census evidence.
``Census.check(wall_id, t0, t1)`` returns the hits in the band along a stretch of a wall: at least ``pattern`` parallel
along-wall strokes of those layers or blocks at one place (``pattern`` is the median number of such strokes in the read
windows' boxes, at least 1: a lone column edge is no window), no stroke longer than ``MAX_STROKE_M``; and window size tags
within ``TAG_REACH_M``. A hit means the drawing shows a window there that the reader did not read: a reading miss, never
covered by inference.

Why: CLAUDE.md, evidence rules: where the documents show something the reader missed, the finding stays; inference fills
only what the documents are silent on. No layer name is in the code: the layers come from the drawing itself (the pattern of
``generic/cut_lines.py``: the layers whose strokes stand on read openings, with a share) and the roles from the ingest's
vocabulary.

How: pure; shapely boxes in building metres; ``Drawn`` (``drawn_strokes``) for the page's strokes. A level whose page has no
strokes (a raster, an old extractor) is censused by its size tags alone and says so (``basis``).
"""
from __future__ import annotations

import math
import statistics
from typing import Optional

from shapely.geometry import LineString, Point, Polygon

MIN_WINDOW_SHARE = 0.50      # a layer or block must stand in this share of the read windows ...
MIN_OPENING_SHARE = 0.80     # ... and make up this share of the read openings (windows and doors) it stands in
BOX_PAD_M = 0.05             # a read window's box: its span plus this along the wall
ACROSS_PAD_M = 0.12          # ... and half the wall's thickness plus this across
MAX_STROKE_M = 4.0           # a stroke longer than this is a wall or a dimension line, not a window symbol
TAG_REACH_M = 1.0            # a window size tag this close to the stretch counts
ALONG_DEG = 10.0             # a stroke runs along the wall within this angle ...
ALONG_MIN_M = 0.25           # ... over at least this length
WALL_RUN_SHARE = 0.50        # a layer whose strokes cover this share of the sampled walls' length draws walls
WALL_SAMPLE = 40             # the longest walls of the level that the wall-run test samples
MIN_LEARN_WINDOWS = 3        # a level learns its glazing from this many read windows or more
ROOM_INSET_M = 0.30          # a block stands "inside a room" this far in from the room's edge ...
AWAY_FROM_WINDOW_M = 1.0     # ... and this far from every read window
NOT_GLAZING_ROLES = frozenset({"wall", "plaster", "structure", "hatch", "dimension", "axis", "door", "stair", "text",
                               "furniture", "finish", "sanitary", "section", "site"})


def _axis(wall: dict):
    (x0, y0), (x1, y1) = wall["start"], wall["end"]
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1e-9:
        return (x0, y0), (1.0, 0.0), 0.0
    return (x0, y0), ((x1 - x0) / length, (y1 - y0) / length), length


def band(wall: dict, t0: float, t1: float, pad: float = ACROSS_PAD_M) -> Polygon:
    """The rectangle along ``wall`` from ``t0`` to ``t1`` (metres from its start), across its thickness plus ``pad``."""
    a, u, _ = _axis(wall)
    n = (-u[1], u[0])
    h = float(wall.get("thickness") or 0.2) / 2.0 + pad
    pts = [(a[0] + u[0] * t + n[0] * s, a[1] + u[1] * t + n[1] * s) for t, s in ((t0, -h), (t1, -h), (t1, h), (t0, h))]
    return Polygon(pts)


def _names(block: Optional[str]) -> list:
    return [x for x in str(block or "").split("/") if x]


def _runs(hit: dict, wall: dict) -> list:
    """``[(a0, a1)]``: the along-wall intervals (metres from the wall's start) of the pieces of a stroke that run along
    the wall (``ALONG_DEG``, at least ``ALONG_MIN_M``)."""
    a, u, _ = _axis(wall)
    out = []
    pts = hit.get("pts") or []
    for p, q in zip(pts, pts[1:]):
        dx, dy = q[0] - p[0], q[1] - p[1]
        ln = math.hypot(dx, dy)
        if ln < ALONG_MIN_M:
            continue
        ang = math.degrees(math.acos(min(1.0, abs(dx * u[0] + dy * u[1]) / ln)))
        if ang <= ALONG_DEG:
            t0 = (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]
            t1 = (q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1]
            out.append((min(t0, t1), max(t0, t1)))
    return out


def _stacked(spans: list, need: int) -> bool:
    """True when ``need`` of the along-wall intervals (one per stroke) overlap at one place (pure)."""
    if need <= 1:
        return bool(spans)
    events = sorted([(a, 1) for a, _b in spans] + [(b, -1) for _a, b in spans], key=lambda e: (e[0], -e[1]))
    depth = 0
    for _t, d in events:
        depth += d
        if depth >= need:
            return True
    return False


class Census:
    def __init__(self, building: dict, lid: str, drawn, texts: Optional[list] = None):
        from wenart.sheets import storeys as ST

        self.lid = lid
        self.drawn = drawn
        self.walls = {w["id"]: w for w in building.get("walls") or []
                      if w.get("level_id") == lid and w.get("start") and w.get("end")}
        self.tags = []
        for t in texts or []:
            if ST.window_tag(t.get("text"), t.get("layer")):
                self.tags.append((float(t["x"]), float(t["y"]), str(t.get("text"))))
        self.basis = "strokes and window size tags" if drawn is not None else "window size tags only (no strokes)"
        self.layers: dict = {}
        self.blocks: dict = {}
        self.pattern = 1
        self.read_windows = self.read_doors = 0
        # a tag stands beside the window it sizes: one nearer to a read window than to the stretch is that window's
        self.window_centres = [tuple(o["center"]) for o in building.get("openings") or []
                               if o.get("level_id") == lid and o.get("type") == "window" and o.get("center")
                               and not o.get("inference")]
        self.refused_layers: dict = {}
        self.refused_blocks: dict = {}
        self.learned = False                    # the level had enough read windows to learn from
        self.rooms = []
        for r in building.get("rooms") or []:
            if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3:
                try:
                    self.rooms.append(Polygon(r["polygon"]).buffer(-ROOM_INSET_M))
                except Exception:
                    pass
        if drawn is not None:
            self._learn(building)

    # ------------------------------------------------------------------------------------------------ learning
    def _role_refusal(self, layer: str) -> Optional[str]:
        from wenart.ingest.generic import layer_names as LN

        base = LN.base_layer(layer) or layer
        if "§" in layer:                      # round A: the stroke-role pass named the role of these strokes itself
            bad = LN.layer_roles(layer) & NOT_GLAZING_ROLES
            return f"its strokes were read as {', '.join(sorted(bad))}" if bad else None
        if str(base).strip() == "0":
            return "layer 0 holds block contents: only the block name counts"
        bad = LN.layer_roles(base) & NOT_GLAZING_ROLES
        if bad:
            return f"its name says {', '.join(sorted(bad))}"
        return None

    def _stands_in_rooms(self, name: str) -> bool:
        """The INSERT ``name`` has strokes inside a room (``ROOM_INSET_M`` in from its edge) away from every read window."""
        for inner in self.rooms:
            if inner.is_empty:
                continue
            for h in self.drawn.strokes_in(inner):
                if name in _names(h["block"]) and h.get("pts") and \
                        all(math.dist(h["pts"][0], c) > AWAY_FROM_WINDOW_M for c in self.window_centres):
                    return True
        return False

    def _draws_walls(self, layer: str) -> bool:
        """Its strokes run along ``WALL_RUN_SHARE`` of the sampled walls' length (the level's longest walls)."""
        walls = sorted(self.walls.values(), key=lambda w: -_axis(w)[2])[:WALL_SAMPLE]
        total = covered = 0.0
        for w in walls:
            _a, _u, length = _axis(w)
            if length < 0.5:
                continue
            total += length
            spans = []
            for h in self.drawn.strokes_in(band(w, 0.0, length)):
                if h["layer"] == layer:
                    spans += _runs(h, w)
            spans.sort()
            end, cur = 0.0, None
            for a0, a1 in spans:
                a0, a1 = max(a0, 0.0), min(a1, length)
                if a1 <= a0:
                    continue
                if cur is None or a0 > cur[1]:
                    if cur is not None:
                        end += cur[1] - cur[0]
                    cur = [a0, a1]
                else:
                    cur[1] = max(cur[1], a1)
            if cur is not None:
                end += cur[1] - cur[0]
            covered += end
        return total > 0 and covered / total >= WALL_RUN_SHARE

    def _learn(self, building: dict) -> None:
        wall_layers = set()
        for w in self.walls.values():
            for ev in w.get("evidence") or []:
                for name in str(ev.get("layer") or "").split(","):
                    if name.strip():
                        wall_layers.add(name.strip())
        win_hit: dict = {}
        open_hit: dict = {}
        wblk: dict = {}
        oblk: dict = {}
        boxes = []                                  # (window?, wall, hits) of every read opening
        for o in building.get("openings") or []:
            if o.get("level_id") != self.lid or o.get("inference") or o.get("virtual") or not o.get("center"):
                continue
            if o.get("type") not in ("window", "door"):
                continue
            wall = self.walls.get(o.get("wall_id"))
            if wall is None:
                continue
            a, u, _ = _axis(wall)
            c = o["center"]
            t = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
            half = float(o.get("width") or 0.0) / 2.0 + BOX_PAD_M
            hits = [h for h in self.drawn.strokes_in(band(wall, t - half, t + half)) if h["extent"] <= MAX_STROKE_M]
            win = o["type"] == "window"
            self.read_windows += win
            self.read_doors += not win
            boxes.append((win, wall, hits))
            layers = {h["layer"] for h in hits if h["layer"]}
            blocks = {n for h in hits for n in _names(h["block"])}
            for names, w_cnt, any_cnt in ((layers, win_hit, open_hit), (blocks, wblk, oblk)):
                for n in names:
                    any_cnt[n] = any_cnt.get(n, 0) + 1
                    if win:
                        w_cnt[n] = w_cnt.get(n, 0) + 1
        if self.read_windows < MIN_LEARN_WINDOWS:
            self.basis += f" (only {self.read_windows} read window(s): nothing learned, fewer than {MIN_LEARN_WINDOWS})"
            return
        self.learned = True
        need = max(1, math.ceil(MIN_WINDOW_SHARE * self.read_windows))
        for table, w_cnt, any_cnt, skip in ((self.layers, win_hit, open_hit, wall_layers),
                                            (self.blocks, wblk, oblk, set())):
            for n, k in w_cnt.items():
                if n in skip or k < need or k / max(any_cnt.get(n, 0), 1) < MIN_OPENING_SHARE:
                    continue
                if table is self.layers:
                    why = self._role_refusal(n)
                    if why is None and self._draws_walls(n):
                        why = "its strokes run along most of the level's wall length"
                    if why:
                        from wenart.ingest.generic import layer_names as LN
                        self.refused_layers[LN.base_layer(n) or n] = why
                        continue
                else:                               # an INSERT name: the same vocabulary ('KOLONLAR 444' is columns)
                    from wenart.ingest.generic import layer_names as LN
                    bad = LN.layer_roles(n) & NOT_GLAZING_ROLES
                    if bad:
                        self.refused_blocks[n] = f"its name says {', '.join(sorted(bad))}"
                        continue
                    if self._stands_in_rooms(n):
                        self.refused_blocks[n] = "it also stands inside rooms, away from the read windows"
                        continue
                table[n] = {"windows": k, "openings": any_cnt[n]}
        self._pattern(boxes)

    def _pattern(self, boxes: list) -> None:
        """The median number of along-wall strokes of the qualifying layers and blocks in a read window's box."""
        counts = []
        for win, wall, hits in boxes:
            if not win:
                continue
            n = sum(1 for h in hits if self._qualifies(h) and _runs(h, wall))
            if n:
                counts.append(n)
        self.pattern = max(1, int(statistics.median(counts))) if counts else 1

    def _qualifies(self, h: dict) -> bool:
        return h["layer"] in self.layers or any(n in self.blocks for n in _names(h["block"]))

    def borrow(self, others: list) -> bool:
        """A level whose own read windows show no glazing (a gap read as a window, nothing drawn in it) takes the layers and
        block names of the building's other levels (one drafter, one set of layers) and their stroke pattern: the union of
        theirs, named in ``basis``. True when it borrowed something."""
        if self.layers or self.blocks or self.drawn is None:
            return False
        pats = []
        for o in others:
            for n, v in o.layers.items():
                self.layers.setdefault(n, dict(v, borrowed_from=o.lid))
            for n, v in o.blocks.items():
                self.blocks.setdefault(n, dict(v, borrowed_from=o.lid))
            if o.layers or o.blocks:
                pats.append(o.pattern)
        if self.layers or self.blocks:
            self.pattern = max(pats) if pats else 1
            self.basis += " (glazing layers and blocks borrowed from " + ", ".join(
                sorted({v["borrowed_from"] for t in (self.layers, self.blocks) for v in t.values()})) + ")"
            return True
        return False

    # -------------------------------------------------------------------------------------------------- checking
    def check(self, wall_id: str, t0: float, t1: float) -> list:
        """The hits in the band of the stretch ``t0``-``t1`` of a wall: ``[{kind: layer|block|tag, name, id}]`` (pure)."""
        wall = self.walls.get(wall_id)
        if wall is None or t1 <= t0:
            return []
        out = []
        if self.drawn is not None and (self.layers or self.blocks):
            found = []
            for h in self.drawn.strokes_in(band(wall, t0, t1)):
                if h["extent"] > MAX_STROKE_M or not self._qualifies(h):
                    continue
                for span in _runs(h, wall):
                    found.append((h, span))
                    break
            if _stacked([span for _h, span in found], self.pattern):
                for h, _span in found:
                    if h["layer"] in self.layers:
                        out.append({"kind": "layer", "name": h["layer"], "id": h["id"]})
                    else:
                        out.append({"kind": "block", "name": next(n for n in _names(h["block"]) if n in self.blocks),
                                    "id": h["id"]})
        if self.tags:
            a, u, _ = _axis(wall)
            p, q = (a[0] + u[0] * t0, a[1] + u[1] * t0), (a[0] + u[0] * t1, a[1] + u[1] * t1)
            seg = LineString([p, q])
            for x, y, text in self.tags:
                d = seg.distance(Point(x, y))
                if d <= TAG_REACH_M and not any(math.dist((x, y), c) < d for c in self.window_centres):
                    out.append({"kind": "tag", "name": text, "id": f"tag@{x:.2f},{y:.2f}"})
        return out

    def summary(self) -> dict:
        from wenart.ingest.generic import layer_names as LN

        return {"basis": self.basis, "read_windows": self.read_windows, "read_doors": self.read_doors,
                "learned": self.learned, "pattern": self.pattern,
                "layers": {(LN.base_layer(n) or n): v for n, v in sorted(self.layers.items())},
                "blocks": dict(sorted(self.blocks.items())), "tags": len(self.tags),
                "layers_refused": dict(sorted(self.refused_layers.items())),
                "blocks_refused": dict(sorted(self.refused_blocks.items()))}
