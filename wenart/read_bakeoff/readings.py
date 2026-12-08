"""The stored readings as the rules arm and the item builders see them.

What: ``Reading`` holds one project's stored building JSON and sheets JSON (``results/readings/<p>.json.gz`` and
``<p>.sheets.json.gz``, or the ``building.json`` and ``sheets.json`` of a freshly read synthetic project), the frame of
each level (the region of the drawing it was read from and its transform to building metres), and the lookups that turn
"what the reader decided here" into the answer of one question kind (``rules_*``). The reading is only read here, never
changed.
"""
from __future__ import annotations

import gzip
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

from wenart.read_bakeoff import schemas as S

MARK_RE = re.compile(r"([+-]?\d+[.,]\d+)")
SIDE_NAMES = {(1, 0): "right", (-1, 0): "left", (0, 1): "top", (0, -1): "bottom"}


def load_json(path: Path):
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass
class Frame:
    """Where a level lives in its drawing: the region and file, the affine from DXF units to building metres."""
    level_id: str
    region_id: Optional[str]
    file: Optional[str]
    transform: list                     # [a, b, tx, c, d, ty]: xb = a X + b Y + tx; yb = c X + d Y + ty
    box: Optional[list] = None

    @property
    def metres_per_unit(self) -> float:
        a, _b, _tx, c, _d, _ty = self.transform
        return math.hypot(a, c) or 1.0

    def to_dxf(self, point: Sequence[float]) -> Optional[tuple]:
        a, b, tx, c, d, ty = self.transform
        det = a * d - b * c
        if abs(det) < 1e-12:
            return None
        x, y = point[0] - tx, point[1] - ty
        return ((d * x - b * y) / det, (-c * x + a * y) / det)

    def to_building(self, point: Sequence[float]) -> tuple:
        a, b, tx, c, d, ty = self.transform
        return (a * point[0] + b * point[1] + tx, c * point[0] + d * point[1] + ty)

    def window(self, point: Sequence[float], half_m: float) -> Optional[tuple]:
        p = self.to_dxf(point)
        if p is None:
            return None
        h = half_m / self.metres_per_unit
        return (p[0] - h, p[1] - h, p[0] + h, p[1] + h)


@dataclass
class Reading:
    project: str
    building: dict
    sheets: dict
    origin: str = "real"                # real | synthetic
    frames: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.frames = self._frames()

    # ---------------------------------------------------------------------------------------------------- frames
    def _frames(self) -> dict:
        """The frame of each level: the transform the BUILDING was made with (``documents[].pages[].transform_to_building``,
        after the registration of the levels on each other), and only where a level has no page the transform of its sheets
        region (``sheets.regions[].transform_to_building``, before that registration: on about half of the stored levels it
        differs by 1.5 to 5 m, and the doors of the building sit on door arcs of the drawing only under the page's)."""
        regions = {r["id"]: r for r in (self.sheets.get("regions") or [])}
        pages: dict = {}
        for doc in self.building.get("documents") or []:
            for pg in doc.get("pages") or []:
                if pg.get("level_id") and pg.get("transform_to_building"):
                    pages.setdefault(pg["level_id"], []).append(dict(pg, _file=doc.get("file")))
        out: dict = {}
        for lv in self.building.get("levels") or []:
            lid = lv["id"]
            reg = regions.get(lv.get("region_id") or "") or {}
            cands = pages.get(lid) or []
            pick = next((p for p in cands if p.get("region_id") == lv.get("region_id")), cands[0] if cands else None)
            if pick:
                out[lid] = Frame(lid, pick.get("region_id") or reg.get("id"), pick.get("_file") or reg.get("file"),
                                 list(pick["transform_to_building"]), pick.get("region_box") or reg.get("box"))
            elif reg and reg.get("transform_to_building"):
                out[lid] = Frame(lid, reg["id"], reg.get("file"), list(reg["transform_to_building"]), reg.get("box"))
        return out

    def frame(self, level_id: str) -> Optional[Frame]:
        return self.frames.get(level_id)

    # ---------------------------------------------------------------------------------------------------- lookups
    def levels(self) -> list:
        return sorted(self.building.get("levels") or [], key=lambda lv: lv.get("order", 0))

    def level_label(self, level_id: str) -> str:
        for lv in self.building.get("levels") or []:
            if lv["id"] == level_id:
                return str(lv.get("label") or level_id)
        return level_id

    def of_level(self, key: str, level_id: str) -> list:
        return [e for e in self.building.get(key) or [] if e.get("level_id") == level_id]


# ------------------------------------------------------------------------------------------------------- geometry
def dist(a: Sequence[float], b: Sequence[float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_in_polygon(pt: Sequence[float], poly: Sequence[Sequence[float]]) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / ((y2 - y1) or 1e-12) + x1:
            inside = not inside
    return inside


def dist_to_segment(p: Sequence[float], a: Sequence[float], b: Sequence[float]) -> float:
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def centroid(poly: Sequence[Sequence[float]]) -> tuple:
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def poly_in_circle(poly: Sequence[Sequence[float]], pt: Sequence[float], r: float) -> bool:
    """The room polygon touches the circle: its centroid or a corner is inside, or the point lies inside the polygon."""
    return (dist(centroid(poly), pt) <= r or any(dist(p, pt) <= r for p in poly) or point_in_polygon(pt, poly))


# ------------------------------------------------------------------------------------------------------ sheet answers
def mark_of(text: Optional[str]) -> Optional[float]:
    """The first elevation mark written in a title (``(+3.50) 1. KAT``), in metres, else None."""
    m = MARK_RE.search(text or "")
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return None


def region_title(region: dict) -> str:
    return str(((region.get("title") or {}).get("text")) or "")


# The reader's finer classes mapped to the nearest class of the question (a class it has no word for is "other").
CLASS_MAP = {"schedule": "table", "alternative_floor_plan": "floor_plan", "furniture_plan": "floor_plan",
             "roof_plan": "site_plan"}


def rules_region_class(region: dict) -> dict:
    cls = CLASS_MAP.get(region.get("class"), region.get("class"))
    return {"region_class": cls if cls in S.REGION_CLASSES else "other",
            "reason": f"reader: {region.get('class_method') or 'rule'}, confidence {region.get('class_confidence')}"}


def rules_storey(sheets: dict, region: dict, candidates: Sequence[str]) -> Optional[dict]:
    """What the sheets stage decided for a plan region: its level's label, the mark of its title, and the candidate
    (by number in ``candidates``) it was merged into as a copy. None when it decided nothing (no name, no mark, no copy):
    the item then carries the empty answer marked abstained."""
    lv = region.get("level") or {}
    title = region_title(region)
    name = str(lv.get("label") or title or "")
    mark = lv.get("mark")
    if mark is None:
        mark = mark_of(title)
    repeat = None
    for L in sheets.get("levels") or []:
        for cp in L.get("copies") or []:
            if cp.get("region") == region["id"] and cp.get("base") in candidates:
                repeat = candidates.index(cp["base"]) + 1
    if not name and mark is None and repeat is None:
        return None
    return {"storey_name": name, "elevation_m": None if mark is None else float(mark), "repeat_of": repeat,
            "reason": f"reader: level {lv.get('id')} by {lv.get('method')}"}


def rules_same_or_two(sheets: dict, a: str, b: str) -> dict:
    """The reader's relation of two plan regions: two storeys when their levels differ, else the verdict of the copy
    comparison (identical = drawn twice, revision) between them."""
    regions = {r["id"]: r for r in sheets.get("regions") or []}
    la = ((regions.get(a) or {}).get("level") or {}).get("id")
    lb = ((regions.get(b) or {}).get("level") or {}).get("id")
    if la and lb and la != lb:
        return {"relation": "two_storeys", "reason": f"reader: levels {la} and {lb}"}
    for L in sheets.get("levels") or []:
        for cp in L.get("copies") or []:
            if {cp.get("region"), cp.get("base")} == {a, b}:
                rel = "same_storey_drawn_twice" if cp.get("verdict") == "identical" else "revision_of_one_storey"
                return {"relation": rel, "reason": f"reader: copy verdict {cp.get('verdict')}"}
    return {"relation": "two_storeys", "reason": "reader: no copy relation"}


def rules_stacking(sheets: dict, upper: dict, lower: dict) -> dict:
    """The reader's registration of the upper plan on the lower one: the method that placed it and its shift."""
    reg = upper.get("registration") or {}
    method = str(reg.get("method") or "none")
    shift = reg.get("shift_m") or [0.0, 0.0]
    moved = math.hypot(shift[0], shift[1]) > 0.3
    rot = abs(float(reg.get("rotation_deg") or 0.0)) > 1.0
    placement = "unclear" if method in ("none", "") else ("rotated" if rot else ("shifted" if moved else "same_place"))
    anchors = []
    if reg.get("stairs_aligned"):
        anchors.append({"kind": "stair", "name": "stair"})
    if method not in ("none", "", "reference") and not anchors:
        anchors.append({"kind": "other", "name": method})
    return {"shared_anchors": anchors, "upper_plan_placement": placement, "reason": f"reader: registration {method}"}


# ------------------------------------------------------------------------------------------- the item answers (loop)
OPENING_MAP = {"door": "door", "window": "window", "opening": "opening", "open": "opening", "closed": "closed_wall",
               "dropped": "closed_wall", "wall": "closed_wall", "lift_door": "lift_door"}


def rules_opening(r: Reading, level_id: str, place: Sequence[float], radius: float = 1.2) -> Optional[dict]:
    best = None
    for o in r.of_level("openings", level_id):
        c = o.get("center")
        if c and dist(c, place) <= radius and (best is None or dist(c, place) < dist(best["center"], place)):
            best = o
    if best is None:
        return None
    t = OPENING_MAP.get(str(best.get("type")), "opening")
    return {"opening_type": t, "reason": f"reader: {best.get('id')} {best.get('type')}"}


def stair_kind_of(piece: dict) -> str:
    st = piece.get("stair") or {}
    turn = str(st.get("turn") or "").upper()
    if piece.get("type") == "ramp":
        return "ramp"
    if st.get("turn_winders"):
        return "winder"
    if turn in ("U", "L"):
        return turn
    if "spiral" in json.dumps(st.get("reason") or "").lower():
        return "spiral"
    return "straight"


def side_of(direction: Optional[Sequence[float]]) -> str:
    if not direction:
        return ""
    x, y = direction[0], direction[1]
    if abs(x) >= abs(y):
        return "right" if x > 0 else "left"
    return "top" if y > 0 else "bottom"


def rules_stair(r: Reading, level_id: str, place: Sequence[float], radius: float = 4.0) -> Optional[dict]:
    best = None
    for f in r.of_level("furniture", level_id):
        if f.get("type") not in ("stair", "ramp"):
            continue
        c = (f.get("footprint") or {}).get("center")
        if c and dist(c, place) <= radius and (best is None or dist(c, place) < dist((best["footprint"])["center"], place)):
            best = f
    if best is None:
        return None
    levels = r.levels()
    ids = [lv["id"] for lv in levels]
    i = ids.index(level_id) if level_id in ids else None
    connects = [r.level_label(level_id)]
    if i is not None and i + 1 < len(ids):
        connects.append(r.level_label(ids[i + 1]))
    return {"stair_kind": stair_kind_of(best), "climbs_toward": side_of((best.get("stair") or {}).get("direction")),
            "connects": connects, "reason": f"reader: {best.get('id')} {(best.get('stair') or {}).get('turn')}"}


def rules_completion(r: Reading, level_id: str, place: Sequence[float]) -> dict:
    under = "nothing_drawn"
    for sl in r.building.get("slabs") or []:
        if sl.get("above_level_id") == level_id and sl.get("outline") and point_in_polygon(place, sl["outline"]):
            under = "slab"
            if any(len(op.get("polygon") or []) >= 3 and point_in_polygon(place, op["polygon"])
                   for op in (sl.get("openings") or []) if isinstance(op, dict)):
                under = "void"
    if under == "nothing_drawn":
        for os_ in (r.building.get("site") or {}).get("outdoor_spaces") or []:
            if os_.get("level_id") == level_id and os_.get("polygon") and point_in_polygon(place, os_["polygon"]):
                under = "terrace_open_to_sky"
    door = any(o.get("type") == "door" and o.get("center") and dist(o["center"], place) <= 2.5
               for o in r.of_level("openings", level_id))
    return {"under": under, "door_steps_onto": "yes" if door else "no_door", "reason": "reader: slab outline and doors"}


def rules_rooms(r: Reading, level_id: str, place: Sequence[float], radius: float) -> dict:
    names = []
    for room in r.of_level("rooms", level_id):
        poly = room.get("polygon")
        if poly and len(poly) >= 3 and poly_in_circle(poly, place, radius):
            names.append(str(room.get("label") or room.get("room_type") or ""))
    return {"room_count": len(names), "room_names": sorted(names), "reason": "reader: rooms touching the ring"}


def rules_line(r: Reading, level_id: str, place: Sequence[float], decision_answer: Optional[str]) -> dict:
    if decision_answer in ("wall", "notation"):
        return {"line_class": decision_answer, "reason": "reader: the decision logged for this line set"}
    near = any(dist_to_segment(place, w["start"], w["end"]) <= 0.3 for w in r.of_level("walls", level_id)
               if w.get("start") and w.get("end"))
    return {"line_class": "wall" if near else "notation", "reason": "reader: a built wall at the place" if near
            else "reader: no built wall at the place"}
