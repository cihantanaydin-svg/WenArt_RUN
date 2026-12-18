"""The fit rules of ``finding_verdict`` for more finding kinds (round R3, item 3).

A verdict says a finding of the self-check or the loop is ``false`` or ``by_design`` and points at drawn or read things. Code
refutes the finding only when the thing FITS what the finding claims: a rule per finding kind says what is evidence against it
(``verify.v_finding_verdict`` runs it for every id the reader gave). A kind with no rule is recorded, it refutes nothing. The
rules of round R2 (``verify.fit_room_label``, ``fit_landing_door``, ``fit_elevation_mark``) stay in ``verify``; these are the ones
of round R3. The key of a rule is the loop's ``kind``, the self-check's ``check`` or ``check:claim`` (``claim`` or ``rule`` of
the finding: a check says what its finding claims in a field of its own, ``rule_key``).

A rule is a function ``(cx, row, thing) -> None | why``; a key may hold several (a tuple): the thing fits when one passes.
Nothing here names a project, a layer or a block: layers are read by their role (``layer_names.draws_walls``), rooms by their type
and their label's words, doors by their drawn size tags.
"""
from __future__ import annotations

import math
import re
from typing import Optional

LEVEL_FREE = frozenset()                                        # review of 10 Dec 2026 (M4): none: a finding of no level has no evidence (an RC6 label warning carries its level)
TEXT_OFF_PLAN = frozenset({"room_missing", "plan_not_read", "mirror_twin_missing", "RC7:label_in_no_face"})   # a schedule table lies outside every plan: its text has no level
SELF_MEASURED = frozenset({"RC14:core_continuity", "RC7:label_in_no_face"})   # the rule measures the evidence against the finding itself (level, overlap): no shortcut by element id, no reach test in the generic loop
PLACE_WAIVER = frozenset({"lift_missing", "stair_missing", "balcony_missing", "entrance_missing"})   # a loop point off the plan (``questions.place_check``) is no drawn thing


def rule_key(source: str, row: dict, rules: dict) -> str:
    """The key of the fit rule of a finding: a loop finding's ``kind``; a self-check finding's ``check:claim`` or ``check:rule`` when
    the rules have one, else its ``check``."""
    if source == "loop":
        return str(row.get("kind"))
    check = str(row.get("check"))
    for part in (row.get("claim"), row.get("rule")):
        if part and f"{check}:{part}" in rules:
            return f"{check}:{part}"
    return check


def evidence_level(row: dict, key: str) -> Optional[str]:
    """The level the evidence lies on: the other storey of a continuity finding, else the finding's own."""
    return row.get("other_level") or row.get("level")


def level_ok(row: dict, key: str, t) -> bool:
    lv = evidence_level(row, key)
    if lv is None:
        return key in LEVEL_FREE
    if t.level == lv or (row.get("to_level") and t.level == row.get("to_level")):      # a storey's height is measured on its two floors
        return True
    return t.level is None and t.kind == "text" and key in TEXT_OFF_PLAN


def thing_diag(t) -> float:
    """The diagonal (metres) of the box of a drawn thing's points in building metres: a room's outline, a stair's box; 0.0 for a thing of one point."""
    pts = list(getattr(t, "bpoints", None) or [])
    if len(pts) < 2:
        return 0.0
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return math.hypot(max(xs) - min(xs), max(ys) - min(ys))


def size_reach(p: dict, floor_m: float, diag_m: float) -> float:
    """Round R8 (cause 2): a reach that follows the size of the thing it is measured to: ``floor_m`` (the old constant: it never gets shorter) plus
    ``finding_reach_size_share`` of the thing's box diagonal, at most ``finding_reach_cap_m`` (a floor above the cap stays). A stair of 3 m or a room of 2
    m lies farther off a vision model's point than a door does, and the point is the model's, not the drawing's."""
    return min(max(float(p["finding_reach_cap_m"]), float(floor_m)), float(floor_m) + float(p["finding_reach_size_share"]) * float(diag_m))


def point_of(row: dict):
    """The point a finding stands at, building metres: its ``place`` when that is a pair (a number is a place's number), else ``at``."""
    for k in ("place", "at"):
        v = row.get(k)
        if isinstance(v, (list, tuple)) and len(v) == 2:
            return float(v[0]), float(v[1])
    return None


# ------------------------------------------------------------------------------------------------------ geometry of a thing
def _segments(cx, t) -> list:
    """The straight segments of a drawn line thing in building metres: a line set's line, a LINE or polyline entity's."""
    if t.kind == "line_set":
        pts = list(t.bpoints)
        return [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > 0]
    if t.kind == "entity" and t.handles:
        return cx.src.entity_segments(t)
    return []


def _neighbour_segments(cx, t, reach_m: float) -> list:
    """The segments of every drawn line within ``reach_m`` of the thing's box (any layer), building metres."""
    if t.box is None or not t.file or not t.level:
        return []
    pad = reach_m / (t.mpu or 1.0)
    box = (t.box[0] - pad, t.box[1] - pad, t.box[2] + pad, t.box[3] + pad)
    out = []
    for e in cx.src.entities_in(t.file, box):
        out += cx.src.segments_of(e, t.level)
    return out


def _site_edges(cx, level: str) -> list:
    """The edges (shapely lines, building metres) of the outdoor spaces and the other site items of a level."""
    from shapely.geometry import LineString

    out = []
    for pool in (cx.src.spaces, cx.src.site_items):
        for x in pool.values():
            if x.get("level_id") != level:
                continue
            poly = [tuple(q[:2]) for q in x.get("polygon") or [] if len(q) >= 2]
            if len(poly) >= 3:
                out.append(LineString(poly + [poly[0]]))
            elif x.get("start") and x.get("end"):
                out.append(LineString([tuple(x["start"][:2]), tuple(x["end"][:2])]))
    return out


# ------------------------------------------------------------------------------------------------------ RC4
def fit_edge_of_outdoor(cx, row: dict, t) -> Optional[str]:
    """``RC4`` (drawn wall face the model does not build): the evidence is a single drawn line, with no parallel partner a wall's two
    faces would be, on no wall layer, that lies along the edge of an outdoor space or a site item of the level and within
    ``finding_piece_reach_m`` of one of the finding's pieces: the edge of a balcony or a terrace is no wall."""
    from shapely.geometry import LineString, Point

    from wenart.ingest.generic import layer_names as LN
    from wenart.reading_check import paired

    p = cx.p
    if t.kind not in ("entity", "line_set"):
        return f"it is a {t.kind}, not a drawn line"
    layer = str((t.data or {}).get("layer") or "")
    if layer and LN.draws_walls(layer):
        return f"it lies on the layer {layer!r}, which draws walls"
    segs = _segments(cx, t)
    if not segs:
        return "it is no straight line"
    pieces = [LineString(pc) for pc in row.get("pieces") or [] if len(pc) == 2]
    if not pieces:
        return "the finding carries no pieces to compare it with"
    lines = [LineString(s) for s in segs]
    near = min(a.distance(b) for a in lines for b in pieces)
    if near > p["finding_piece_reach_m"]:
        return f"it lies {near:.2f} m from the finding's pieces (it must lie within {p['finding_piece_reach_m']:.2f} m)"
    mine = set(segs)
    others = [o for o in _neighbour_segments(cx, t, p["finding_neighbour_reach_m"]) if o not in mine]
    if others and mine & set(paired(list(segs) + others)):
        return "it has a parallel partner at wall-face distance: it is a wall's face, not a single line"
    edges = _site_edges(cx, row.get("level"))
    if not edges:
        return f"{row.get('level')} has no outdoor space or site item to lie at the edge of"
    reach = p["finding_edge_reach_m"]
    for e in edges:
        if all(e.distance(Point(c)) <= reach for ln in lines for c in ln.coords):
            return None
    return f"it lies at the edge of no outdoor space or site item of {row.get('level')} (within {reach:.2f} m)"


# ------------------------------------------------------------------------------------------------------ RC14
def _lift_polygon(cx, row: dict):
    """The outline of the lift the finding is about (its own element id, else the lift room that holds its place), building metres."""
    from shapely.geometry import Point, Polygon

    from wenart.ingest import completion as CP
    from wenart.reading_check import sense as SN

    def poly_of(rm):
        pts = (rm or {}).get("polygon") or []
        if len(pts) < 3:
            return None
        g = Polygon(pts)
        return g if g.is_valid else g.buffer(0)

    for eid in row.get("element_ids") or []:
        g = poly_of(cx.src.rooms.get(eid))
        if g is not None:
            return g
    pt = point_of(row)
    for rm in cx.src.rooms.values():
        if rm.get("level_id") == row.get("level") and (CP.is_lift(rm) or SN.sense_type(rm) == "lift"):
            g = poly_of(rm)
            if g is not None and pt is not None and g.distance(Point(pt)) <= cx.p["finding_core_reach_m"]:
                return g
    return None


def fit_core_continues(cx, row: dict, t) -> Optional[str]:
    """``RC14:core_continuity`` (a lift with no lift above or below it): the evidence is the lift or shaft room of the OTHER storey the
    finding names (``other_level``), never the finding's own lift, that overlaps the lift by ``sense.LIFT_IOU_MIN`` of the smaller one (the
    reading check's own measure) in the registration the file's verified stacking anchors pin (``pin_between``). A drawn text that names a
    lift on that storey fits when it lies within ``finding_core_reach_m`` of the lift's outline in the same registration (review of
    10 Dec 2026, B1)."""
    from shapely import affinity
    from shapely.geometry import Point, Polygon

    from wenart.ingest import completion as CP
    from wenart.reading_agent import verify as V
    from wenart.reading_check import sense as SN

    other = row.get("other_level")
    if not other:
        return "the finding names no other storey to look for the lift on"
    if t.level != other:
        return f"it is on {t.level}, the finding asks for a lift on {other} (the finding's own lift is not evidence against it)"
    if t.id in set(row.get("element_ids") or []):
        return f"{t.id} is the finding's own lift"
    own = _lift_polygon(cx, row)
    if own is None:
        return "the finding's lift has no outline to compare with"
    pinned = V.pin_text(cx, other, row.get("level")) or "no pin"        # the other storey's frame laid onto the finding's, as pinned (shift or mirror, for the notes)
    if t.kind == "room":
        rm = t.data or {}
        if not (CP.is_lift(rm) or SN.sense_type(rm) == "lift" or rm.get("room_type") == "shaft"):
            return f"the room {t.id} {t.text!r} is no lift or shaft room"
        poly = rm.get("polygon") or []
        if len(poly) < 3:
            return "the room has no outline"
        g = Polygon(poly)
        g = V.pin_geom(cx, g if g.is_valid else g.buffer(0), other, row.get("level"))      # review 1.2: a reflection too
        share = float(own.intersection(g).area) / max(min(own.area, g.area), 1e-9)
        if share < SN.LIFT_IOU_MIN:
            return (f"its outline overlaps the lift by {share:.0%} of the smaller one in the pinned registration "
                    f"({pinned}), a lift that continues overlaps by {SN.LIFT_IOU_MIN:.0%}")
        return None
    if t.kind == "text":
        if not CP.is_lift({"label": t.text}):
            return f"the text {t.text!r} names no lift"
        c = t.bcentre()
        if c is None:
            return "the text has no place on the level"
        px, py = V.pin_map(cx, other, row.get("level"))([c[0], c[1]])
        d = float(own.distance(Point(px, py)))
        if d > cx.p["finding_core_reach_m"]:
            return f"it lies {d:.1f} m from the lift's outline in the pinned registration (within {cx.p['finding_core_reach_m']:.1f} m)"
        return None
    return f"it is a {t.kind}, not a lift or shaft room or a text that names one"


# ------------------------------------------------------------------------------------------------------ RC6 and RC7
def fit_label_has_face(cx, row: dict, t) -> Optional[str]:
    """``RC6:label_outside`` and ``RC7:label_in_no_face`` (a room label that lies outside the building or in no closed face): the
    evidence is a room of the reading labelled with the same words, or a drawn text of the label that lies inside such a room, whose
    outline HOLDS the label's place (``at`` of the finding)."""
    from shapely.geometry import Point, Polygon

    from wenart.reading_agent import verify as V

    label, at = row.get("text"), row.get("at")
    if not label or not (isinstance(at, (list, tuple)) and len(at) == 2):
        return "the finding carries no label and place to compare with"
    want = V._label_words(label)
    if not want:
        return "the label has no word"
    if t.kind == "room":
        rooms = [t.data]
    elif t.kind == "text":
        if V._label_words(t.text) != want:
            return f"the text {t.text!r} is not the label {label!r}"
        lv = row.get("level")
        rooms = [rm for rm in cx.src.rooms.values() if (lv is None or rm.get("level_id") == lv) and V._label_words(rm.get("label")) == want]
    else:
        return f"it is a {t.kind}, not a room or the label's text"
    for rm in rooms:
        if V._label_words(rm.get("label")) != want or (row.get("level") and rm.get("level_id") != row.get("level")):
            continue
        poly = rm.get("polygon") or []
        if len(poly) >= 3:
            g = Polygon(poly)
            if (g if g.is_valid else g.buffer(0)).distance(Point(float(at[0]), float(at[1]))) <= 0.0:
                return None
    return f"no room labelled {label!r} has an outline that holds ({float(at[0]):.2f}, {float(at[1]):.2f})"


# ------------------------------------------------------------------------------------------------------ landing rooms
def door_width(o: dict) -> float:
    """A door's width: its drawn size tag's when it has one, else the opening's."""
    tag = {} if (o.get("size_from_tag") or {}).get("doubtful") else (o.get("size_tag") or {})        # a doubtful tag gave nothing
    return float(tag.get("w") or o.get("width") or 0.0)


def door_class(cx, level) -> Optional[float]:
    """The common interior door width of a level (m), measured from the widths and size tags of its doors (lift doors left out): the most
    frequent width in steps of ``finding_door_class_bin_m``; None when fewer than ``finding_door_class_min_n`` doors are drawn (nothing to compare an entrance
    with). Review of 10 Dec 2026 (B2)."""
    from collections import Counter

    ws = [door_width(o) for o in cx.src.openings.values()
          if o.get("level_id") == level and o.get("type") == "door" and not o.get("lift_door") and door_width(o) > 0]
    if len(ws) < cx.p["finding_door_class_min_n"]:
        return None
    step = cx.p["finding_door_class_bin_m"]
    steps = Counter(round(w / step) for w in ws)
    top = max(steps.values())
    return min(k for k, n in steps.items() if n == top) * step


def _room_graph(cx, level) -> tuple:
    """``(rooms, edges)``: the rooms of a level (id -> shapely outline) and the doors that join two of them (door id, room a, room b)."""
    from shapely.geometry import Point, Polygon

    rooms = {}
    for r in cx.src.rooms.values():
        pts = r.get("polygon") or []
        if r.get("level_id") == level and len(pts) >= 3:
            g = Polygon(pts)
            rooms[r["id"]] = g if g.is_valid else g.buffer(0)
    reach = cx.p["opening_wall_reach_m"]
    edges = []
    for o in cx.src.openings.values():
        if o.get("level_id") != level or o.get("type") != "door" or o.get("lift_door") or not o.get("center"):
            continue
        pt = Point(o["center"][:2])
        near = sorted((g.distance(pt), rid) for rid, g in rooms.items() if g.distance(pt) <= reach)
        if len(near) >= 2:
            edges.append((o["id"], near[0][1], near[1][1]))
    return rooms, edges


def flat_doors(cx, rm: dict) -> list:
    """The doors of a room's outline that are a flat's entrance (review of 10 Dec 2026, B2): drawn with a size tag, not a lift door, and
    either WIDER than the level's common interior door (``door_class`` plus ``finding_entrance_over_class_m``, at least
    ``finding_flat_door_min_m``) or leading into a different flat: the rooms behind it, reached without this room, make up at least
    ``finding_flat_area_min_m2`` (one such door per flat). A room with two ordinary interior doors is no landing."""
    from shapely.geometry import Point, Polygon

    poly = rm.get("polygon") or []
    if len(poly) < 3:
        return []
    g = Polygon(poly)
    g = g if g.is_valid else g.buffer(0)
    level = rm.get("level_id")
    cls = door_class(cx, level)
    floor = cx.p["finding_flat_door_min_m"] if cls is None else max(cx.p["finding_flat_door_min_m"], cls + cx.p["finding_entrance_over_class_m"])
    rooms, edges = _room_graph(cx, level)
    adj: dict = {}
    for _o, a_, b_ in edges:
        if rm.get("id") not in (a_, b_):
            adj.setdefault(a_, set()).add(b_)
            adj.setdefault(b_, set()).add(a_)

    def behind(start):
        seen, todo = {start}, [start]
        while todo:
            for n in adj.get(todo.pop(), ()):
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        return seen
    out, flats = [], set()
    for o in cx.src.openings.values():
        if o.get("level_id") != level or o.get("type") != "door" or o.get("lift_door") or not o.get("center"):
            continue
        if not (o.get("size_tag") or o.get("door_tags")) or g.distance(Point(o["center"][:2])) > cx.p["opening_wall_reach_m"]:
            continue
        if cls is not None and door_width(o) >= floor:
            out.append(o["id"])
            continue
        far = [r for oid, a_, b_ in edges if oid == o["id"] for r in (a_, b_) if r != rm.get("id")]
        if far:
            comp = frozenset(behind(far[0]))
            if comp not in flats and sum(rooms[r].area for r in comp if r in rooms) >= cx.p["finding_flat_area_min_m2"]:
                flats.add(comp)
                out.append(o["id"])
    return out


def lift_doors(cx, rm: dict) -> list:
    """The lift doors on a room's outline (the doors the reader's own rule built for a shaft, ``lift_door``)."""
    from shapely.geometry import Point, Polygon

    poly = rm.get("polygon") or []
    if len(poly) < 3:
        return []
    g = Polygon(poly)
    g = g if g.is_valid else g.buffer(0)
    return [o["id"] for o in cx.src.openings.values()
            if o.get("level_id") == rm.get("level_id") and o.get("type") == "door" and o.get("lift_door") and o.get("center")
            and g.distance(Point(o["center"][:2])) <= cx.p["opening_wall_reach_m"]]


def landing_reason(cx, rm: Optional[dict]) -> Optional[str]:
    """Why a room is a landing, the main floor of its storey where the stairs and the lift arrive (round R3, item 4), None when it is not:
    a stair hall (the project's own vocabulary), or the room that holds the lift door and ``finding_flat_doors_min`` or more entrance
    doors of flats (wide, with size tags). No interior door has to be drawn for it."""
    from wenart.reading_agent import verify as V

    if not rm:
        return None
    if V.is_stair_room(rm.get("room_type"), rm.get("label")):
        return "a stair hall"
    lifts, flats = lift_doors(cx, rm), flat_doors(cx, rm)
    if lifts and len(flats) >= cx.p["finding_flat_doors_min"]:
        return f"a landing: the lift door {lifts[0]} and {len(flats)} flat entrance doors ({', '.join(flats[:3])})"
    return None


def _subject_diag(cx, row: dict) -> float:
    """The size of what a landing finding stands at: the diagonal of the stair's footprint, the width of the lift door; 0.0 when it names neither."""
    for eid in row.get("element_ids") or []:
        o = cx.src.openings.get(eid)
        if o and o.get("center"):
            return float(o.get("width") or 0.0)
        f = cx.src.stairs.get(eid)
        if f and (f.get("footprint") or {}).get("size"):
            return math.hypot(*[float(v) for v in f["footprint"]["size"][:2]])
    return 0.0


def _subject_point(cx, row: dict):
    """Where a landing finding stands: the lift door's or the stair's centre (its own element), else its place."""
    for eid in row.get("element_ids") or []:
        o = cx.src.openings.get(eid)
        if o and o.get("center"):
            return tuple(o["center"][:2])
        f = cx.src.stairs.get(eid)
        if f and (f.get("footprint") or {}).get("center"):
            return tuple(f["footprint"]["center"][:2])
    return point_of(row)


def fit_landing_room(cx, row: dict, t) -> Optional[str]:
    """``lift_door_into_flat``, ``stair_no_landing_door`` (a landing that is a flat's room): the evidence is the room that holds the
    lift door or the stair and is a landing after all: it holds ``finding_flat_doors_min`` or more of a flat's entrance doors (wide, with
    size tags), or, for a lift door, the stair (a stair hall)."""
    from shapely.geometry import Point, Polygon

    if t.kind != "room":
        return f"it is a {t.kind}, not a room"
    rm = t.data or {}
    poly = rm.get("polygon") or []
    pt = _subject_point(cx, row)
    if len(poly) < 3 or pt is None or rm.get("level_id") != row.get("level"):
        return "the room has no outline on the finding's level"
    g = Polygon(poly)
    g = g if g.is_valid else g.buffer(0)
    reach = size_reach(cx.p, cx.p["opening_wall_reach_m"], _subject_diag(cx, row))      # round R8 (cause 2): a stair's centre may lie farther in than a door's
    if g.distance(Point(pt)) > reach:
        return (f"the room {t.id} does not hold the {'stair' if row.get('kind') == 'stair_no_landing_door' else 'lift door'} "
                f"(its centre lies {g.distance(Point(pt)):.2f} m off it, the reach is {reach:.2f} m)")
    doors = flat_doors(cx, rm)
    if len(doors) >= cx.p["finding_flat_doors_min"]:
        return None
    if row.get("kind") == "lift_door_into_flat":
        for f in cx.src.stairs.values():
            c = (f.get("footprint") or {}).get("center")
            if f.get("level_id") == row.get("level") and c and g.contains(Point(c[:2])):
                return None
    return (f"the room {t.id} holds {len(doors)} entrance door(s) of {cx.p['finding_flat_door_min_m']:.1f} m or more with size tags "
            f"(it needs {cx.p['finding_flat_doors_min']})" + (" and no stair" if row.get("kind") == "lift_door_into_flat" else ""))


# ------------------------------------------------------------------------------------------------------ schedule tables
_NUMBER = re.compile(r"^\W*\d+(?:[.,]\d+)?\s*(?:m2|m²|mt2)?\W*$", re.I)


def fit_label_in_table(cx, row: dict, t) -> Optional[str]:
    """``room_missing``, ``plan_not_read``, ``mirror_twin_missing``, ``RC7:label_in_no_face`` (a label no room was read for, or one that lies
    in no closed face): the evidence is the label's own drawn text when it stands in a schedule table, which is no plan: it lies outside every
    room and the plan hull of its level (review of 10 Dec 2026, M3: a table inside the plan would be a room's label), and
    ``finding_table_rows_min`` or more texts of letters stand in its column (aligned within ``finding_table_align_m``), each with a number
    in its own row to the right."""
    from shapely.geometry import Point, Polygon

    from wenart.reading_agent import verify as V

    label = row.get("text") or V._finding_label(row)
    if not label:
        return "the finding names no room label"
    if t.kind != "text" or V._label_words(t.text) != V._label_words(label):
        return f"it is a {t.kind}{' ' + repr(t.text) if t.text else ''}, not the text of the label {label!r}"
    if not t.points:
        return "the text has no place"
    pt = point_of(row)
    c = t.bcentre()
    lv = row.get("level") or t.level
    if pt is not None:
        # a finding that stands at a point (RC7 lies inside the plan by definition): only the finding's own label refutes it, the text
        # that stands at that point, and that point must lie off every room and the plan hull; a table elsewhere is another text
        if c is None:
            return f"the text has no place in building metres: it cannot be the label the finding names at {pt}"
        tol = cx.p["finding_label_box_tol_m"]
        gap = math.hypot(c[0] - pt[0], c[1] - pt[1])
        outline = cx.src.text_outline(t) if hasattr(cx.src, "text_outline") else None        # the drawn extent: height x letters x width, in building axes
        in_box = outline is not None and outline.buffer(tol).contains(Point(pt))
        if not in_box and gap > cx.p["finding_mark_tol_m"]:
            return (f"the finding's place lies outside the drawn extent of the text (grown by {tol:g} m) and {gap:.2f} m from its anchor: "
                    f"it is not the label the finding names")
        c = pt
    if c is not None and lv:                    # the text has a place on a plan's level: it must lie off the rooms and the plan's hull
        for rm in cx.src.rooms.values():
            pts = rm.get("polygon") or []
            if rm.get("level_id") == lv and len(pts) >= 3:
                g = Polygon(pts)
                if (g if g.is_valid else g.buffer(0)).contains(Point(c)):
                    return f"it lies inside the room {rm.get('id')}: a label in a room is no schedule table"
        hull = cx.src.plan_footprint(lv)[0]
        if hull is not None and hull.contains(Point(c)):
            return f"it lies inside the plan of {lv}: a schedule table stands outside the plan"
    mpu = t.mpu or cx.p["region_mpu_default"]
    cx0, cy0 = t.points[0]
    reach = cx.p["finding_table_reach_m"] / mpu
    tol = cx.p["finding_table_align_m"] / mpu
    texts = cx.src.texts_in(t.file, (cx0 - reach, cy0 - reach, cx0 + reach, cy0 + reach), limit=600)
    numbers = [x for x in texts if _NUMBER.match(x["text"] or "")]
    column = []
    for x in texts:
        if abs(x["at"][0] - cx0) > tol or not re.search(r"[^\W\d_]", x["text"] or ""):
            continue
        if any(abs(n["at"][1] - x["at"][1]) <= tol and n["at"][0] > x["at"][0] for n in numbers):
            column.append(x)
    ys = sorted({round(x["at"][1] / max(tol, 1e-9)) for x in column})
    if len(ys) < cx.p["finding_table_rows_min"]:
        finish = _finish_list(cx, t, texts, cx0, cy0, tol, mpu)
        if finish is None:
            return None
        return (f"{len(ys)} row(s) of letters with a number beside them stand in its column (a schedule table has "
                f"{cx.p['finding_table_rows_min']} or more); {finish}")
    return None


_LETTERS = re.compile(r"[^\W\d_]")
_DIGIT = re.compile(r"\d")


def _plain_letters(text) -> bool:
    """A text of letters with no digit in it (a name, a material): '12.50 m2', 'FLAT 3' and 'type 2' are not."""
    return bool(_LETTERS.search(text or "")) and not _DIGIT.search(text or "")


def _finish_list(cx, t, texts: list, cx0: float, cy0: float, tol: float, mpu: float) -> Optional[str]:
    """Round R4 (cause 6, review B5): a finish list (rooms and their materials, no numbers) is a table too: ``finding_finish_rows_min`` or
    more OTHER rows stand in the label's column (rows are texts of letters with no digit, one per line; the label itself is no row of its
    own list), every one under a title (letters, no digit) that stands above the column within ``finding_table_title_reach_m`` and is
    ``finding_table_title_ratio`` times as tall as the label. A room's label with its area text and a taller text near it is no list.
    None when it is one, else why not."""
    p = cx.p
    own = next((x for x in texts if x["id"] == t.id), None)
    h = float((own or {}).get("height") or 0.0)
    if h <= 0:
        return "the label has no drawn height to compare a title with"
    big = p["finding_table_title_ratio"] * h
    own_row = round(cy0 / max(tol, 1e-9))
    letters = [x for x in texts if abs(x["at"][0] - cx0) <= tol and _plain_letters(x["text"]) and float(x.get("height") or 0.0) < big]
    rows = sorted({round(x["at"][1] / max(tol, 1e-9)) for x in letters if x["id"] != t.id} - {own_row})
    if len(rows) < p["finding_finish_rows_min"]:
        return (f"{len(rows)} other row(s) of letters with no number stand in its column (a finish list has "
                f"{p['finding_finish_rows_min']} or more besides the label)")
    top = max(x["at"][1] for x in letters)
    reach = p["finding_table_title_reach_m"] / mpu
    title = [x for x in texts if _plain_letters(x["text"]) and x["at"][1] > top + tol / 2 and x["at"][1] - top <= reach
             and abs(x["at"][0] - cx0) <= reach and float(x.get("height") or 0.0) >= big]
    if not title:
        return (f"no title in letters {p['finding_table_title_ratio']:g} times as tall as the label's stands above its column "
                f"(within {p['finding_table_title_reach_m']:g} m)")
    return None


# ------------------------------------------------------------------------------------------------------ elements the reading holds
OUTDOOR_ROOM_TYPES = ("balcony", "terrace", "loggia", "outdoor", "roof", "garden")


def indoor_room_of_another_type(cx, row: dict, t, kind: str) -> Optional[str]:
    """Round R5 (cause 4a): ``lift_missing`` / ``balcony_missing`` at a point that lies inside a LABELLED indoor room of another type (a shower
    room, a WC: real19's lf_009, lf_010, lf_021 to lf_024) is false by the room: the drawing names the place something else. None when
    ``t`` is such a room (a room the reading holds, with a label a text gave it, not an outdoor space, not a lift or shaft room for a lift
    finding) whose outline holds the finding's place within ``finding_inside_tol_m``; else why not."""
    from shapely.geometry import Point, Polygon

    from wenart.ingest import completion as CP
    from wenart.reading_check import sense as SN

    if t.kind != "room":
        return f"it is a {t.kind}, not a room"
    rm = t.data or {}
    pt = point_of(row)
    poly = rm.get("polygon") or []
    if pt is None or len(poly) < 3:
        return "the finding has no place or the room no outline"
    g = Polygon(poly)
    g = g if g.is_valid else g.buffer(0)
    if float(g.distance(Point(pt))) > cx.p["finding_inside_tol_m"]:
        return f"the room {t.id} does not hold the finding's place (within {cx.p['finding_inside_tol_m']:g} m)"
    if not (rm.get("label_raw") or (rm.get("label") and not rm.get("label_role"))):
        return f"the room {t.id} carries no label a text gave it"
    rtype = str(rm.get("room_type") or "")
    if rtype in OUTDOOR_ROOM_TYPES:
        return f"the room {t.id} is an outdoor room ({rtype})"
    if kind == "lift_missing" and (CP.is_lift(rm) or SN.sense_type(rm) == "lift" or rtype in ("lift", "shaft")):
        return f"the room {t.id} is a lift or shaft room"
    return None


def fit_element_within_reach(cx, row: dict, t) -> Optional[str]:
    """``lift_missing``, ``stair_missing``, ``balcony_missing`` (the drawing has one here, the reading has none within reach): the
    evidence is the element itself, within ``finding_evidence_reach_m`` of the finding's place (the generic test): a lift or shaft
    room (or the text that names one), a stair, an outdoor space or a room of a balcony's type."""
    from wenart.ingest import completion as CP
    from wenart.reading_check import sense as SN

    kind = row.get("kind")
    rm = t.data or {}
    if kind in ("lift_missing", "balcony_missing") and not indoor_room_of_another_type(cx, row, t, kind):
        return None                    # round R5 (cause 4a): a labelled indoor room of another type holds the point: the finding is false
    if kind == "lift_missing":
        if t.kind == "room" and (CP.is_lift(rm) or SN.sense_type(rm) == "lift"):
            return None
        if t.kind == "text" and CP.is_lift({"label": t.text}):
            return None
        return f"it is a {t.kind}{' ' + repr(t.text) if t.text else ''}, not a lift room or the text of one"
    if kind == "stair_missing":
        if t.kind == "stair" or (t.kind == "room" and rm.get("room_type") == "stair"):
            return None
        return f"it is a {t.kind}, not a stair or a stair room"
    if kind == "balcony_missing":
        if t.kind == "outdoor_space" or (t.kind == "room" and rm.get("room_type") in ("balcony", "terrace", "loggia", "outdoor")):
            return None
        return f"it is a {t.kind}, not an outdoor space"
    return f"{kind} has no element rule"


# ------------------------------------------------------------------------------------------------------ round R4 (cause 6)
# finding kinds that had no fit rule: the verdict was recorded and refuted nothing, so the finding stayed open for ever. Each rule
# measures a thing the reader points at against what the finding claims; none takes the reader's word.
_QUOTED = re.compile(r"'([^']{1,60})'")


def fit_core_room_near(cx, row: dict, t) -> Optional[str]:
    """``RC17:core_space_unbuilt`` (the label of a lift, stair or shaft stands in no room): the evidence is a room of the finding's
    level whose outline lies within ``finding_core_reach_m`` of the label's place and that is of the KIND the label names (a lift room
    for a lift label by the completion's own test, a stair room for a stair label, a shaft room for a shaft label) or carries the label's
    words: the label's space was built, its label lies just off the outline."""
    from shapely.geometry import Point, Polygon

    from wenart.ingest import completion as CP
    from wenart.reading_agent import verify as V

    from wenart.ingest import room_names as RN

    label0 = (_QUOTED.findall(str(row.get("message") or "")) or [""])[0]
    if t.kind == "text" and label0 and RN.names_role(label0, "duct") and V._label_words(t.text) == V._label_words(label0):
        return None            # round R5 (cause 4c): the label names a duct (the room-name table's duct role), a thing under the ceiling, no room
    if t.kind != "room":
        return f"it is a {t.kind}, not a room"
    pt = point_of(row)
    if pt is None:
        return "the finding has no place"
    rm = t.data or {}
    poly = rm.get("polygon") or []
    if len(poly) < 3:
        return "the room has no outline"
    g = Polygon(poly)
    g = g if g.is_valid else g.buffer(0)
    d = float(g.distance(Point(pt)))
    if d > cx.p["finding_core_reach_m"]:
        return f"the room's outline lies {d:.2f} m from the label (within {cx.p['finding_core_reach_m']:.1f} m)"
    label = _QUOTED.findall(str(row.get("message") or ""))
    same = bool(label) and V._label_words(label[0]) in (V._label_words(rm.get("label")), V._label_words(rm.get("label_raw")))
    if same:
        return None
    # review S5: the room must be of the KIND the label names (a stair room is no lift's space): a lift label (the completion's own lift
    # test on the label) wants a lift room, a stair label (the room-name table's stair role) a stair room, a shaft label a shaft room
    from wenart.ingest import room_names as RN

    name = label[0] if label else ""
    if CP.is_lift({"label": name}):
        kind, ok = "lift", CP.is_lift(rm)
    elif RN.names_role(name, "stair"):
        kind, ok = "stair", rm.get("room_type") == "stair"
    elif RN.names_role(name, "shaft"):
        kind, ok = "shaft", rm.get("room_type") == "shaft"
    else:
        return f"the label {name!r} names no lift, stair or shaft the rule can tell, and the room {t.id} does not carry it"
    if ok:
        return None
    return f"the room {t.id} ({rm.get('room_type')}) is no {kind} room and does not carry the label"


def _door_of_hull(cx, level, t) -> Optional[str]:
    """None when ``t`` is a door (or a wall gap) that lies on the outline of the level's plan and, for a door, is a
    way in from outside (``completion.outer_doors``: one side a room, the other outside, no balcony): an entrance, else why not."""
    from shapely.geometry import Point

    if t.kind != "opening" or str(t.data.get("type") or "") not in ("door", "opening"):
        return f"it is a {t.kind}{' of type ' + str(t.data.get('type')) if t.kind == 'opening' else ''}, not a door"
    c = t.bcentre()
    hull = cx.src.plan_footprint(level)[0] if level else None
    if c is None or hull is None:
        return "the door or the plan has no place"
    d = float(hull.boundary.distance(Point(c)))
    reach = cx.p["opening_wall_reach_m"] + float(t.data.get("thickness") or 0.0) / 2
    if d > reach:
        return f"it lies {d:.1f} m inside the plan's outline: no door of the outer wall"
    b = cx.src.building
    if t.data.get("type") == "door":
        # review pass 2 (smaller 5): a door whose wall the reading does not hold cannot be shown to be a way in from outside (one side a room,
        # the other outside: ``completion.outer_doors`` needs the wall): it does not count; the first version skipped the test and accepted it
        if not any(w.get("id") == t.data.get("wall_id") for w in b.get("walls") or []):
            return "its wall is not in the reading: it cannot be shown to be a way in from outside"
        from wenart.ingest import completion as CP

        if t.id not in CP.outer_doors(b, level):
            return "it lies on the outline but opens from a room to no outside (a balcony or an inner court): no way in"
    return None


def entrance_reach_m() -> float:
    """The reach the loop's own ``entrance_missing`` check uses (``reading_check.critic_checks.ENTRANCE_REACH_M``): one named value, so a
    verdict never accepts a door the finding's own measurement had refused (round R4, review B3)."""
    from wenart.reading_check import critic_checks as CK

    return float(CK.ENTRANCE_REACH_M)


def fit_entrance_door(cx, row: dict, t) -> Optional[str]:
    """``entrance_missing`` (the drawing shows an entrance door, the reading has no exterior door within its reach): the evidence is a
    door of the finding's level that is a way in from outside (on the outline of its plan) within the loop's own entrance reach of the
    drawn entrance's place."""
    bad = _door_of_hull(cx, row.get("level"), t)
    if bad:
        return bad
    pt, c = point_of(row), t.bcentre()
    if pt is None or c is None:
        return "the finding or the door has no place"
    d = math.hypot(c[0] - pt[0], c[1] - pt[1])
    if d > entrance_reach_m():
        return f"it lies {d:.1f} m from the drawn entrance (the loop's own reach: {entrance_reach_m():g} m)"
    return None


def fit_label_at_entrance(cx, row: dict, t) -> Optional[str]:
    """``RC6:label_outside`` of a label that names an entrance: the label lies off the plan because it marks the door, not a room. The
    label must name an entrance (the room-name table's porch role, ``room_names.names_role``: a living room's label off the plan is no
    entrance whatever door stands near it), and the evidence is a way in from outside within the loop's own entrance reach of the label."""
    from wenart.ingest import room_names as RN

    if not RN.names_role(row.get("text"), "porch"):
        return f"the label {row.get('text')!r} names no entrance (the room-name table's porch role): a door near it says nothing of it"
    return fit_entrance_door(cx, row, t)


def label_rules() -> tuple:
    """``RC7:label_in_no_face``: a closed face holds the label (``fit_label_has_face``), or the label is a table's (``fit_label_in_table``)."""
    return (fit_label_has_face, fit_label_in_table)


def mark_gap_m(cx, mark: dict, level_id) -> Optional[float]:
    """How far a floor mark of a level lies from the level's elevation, both in the MODEL frame (round R4, review B2): the mark's ``z``,
    never its printed ``value`` (a relative zero, a plan frame shift or a ground datum puts the printed value off the model by a constant);
    ``None`` when the mark is no floor mark, has no ``z`` or its level has no elevation."""
    lv = cx.src.levels.get(level_id or "") or {}
    z = mark.get("z")
    if mark.get("kind") != "floor" or not isinstance(z, (int, float)) or isinstance(z, bool) or lv.get("elevation") is None:
        return None
    return abs(float(z) - float(lv["elevation"]))


def fit_mark_agrees(cx, row: dict, t) -> Optional[str]:
    """``RC9:section_unused`` (the section's heights were not used, the floor is assumed): the evidence is a floor mark of the finding's
    level whose ``z`` gives the level's elevation within ``finding_mark_tol_m``: the drawing itself fixes the floor the finding calls assumed."""
    if t.kind != "level_mark":
        return f"it is a {t.kind}, not a level mark"
    gap = mark_gap_m(cx, t.data, row.get("level"))
    if gap is None:
        return "it is no floor mark with a z, or the level has no elevation"
    if gap > cx.p["finding_mark_tol_m"]:
        return f"the mark's z is {gap:.2f} m from the model's elevation"
    return None


def storey_height_circular(cx, row: dict) -> Optional[str]:
    """Review pass 2 (smaller 4): the reason ``RC9:storey_height`` cannot be measured by a floor mark, or None. A level whose elevation IS a level
    mark (``elevation_source: level_mark``) agrees with that mark by construction: a misread mark would refute the finding about itself. The claim
    needs both floors to stand on another source (a section, a rule of the storey); else a verdict on it is recorded only."""
    for lid in (row.get("level"), row.get("to_level")):
        lv = cx.src.levels.get(lid or "") or {}
        if lv.get("elevation_source") == "level_mark":
            return (f"the elevation of {lid} is its own level mark (elevation_source level_mark): a mark agrees with it by construction, "
                    f"so a misread mark would refute the finding about itself")
    return None


def fit_storey_height(cx, row: dict, t) -> Optional[str]:
    """``RC9:storey_height`` (a storey from the finding's level to ``to_level`` is outside the range of a storey): the finding's claim is
    about the two floors, so the evidence is a floor mark of one of them whose ``z`` gives its level's elevation AND the reading holds
    such a mark on the other floor too (measured here): the drawing then fixes both floors, so the height is the drawing's."""
    bad = fit_mark_agrees(cx, dict(row, level=t.level), t)
    if bad:
        return bad
    other = row.get("to_level") if t.level == row.get("level") else row.get("level")
    if not other or not row.get("to_level"):
        return "the finding names no second floor to measure the storey by"
    tol = cx.p["finding_mark_tol_m"]
    for m in cx.src.marks.values():
        if m.get("level_id") == other and m.get("id") != t.id:
            gap = mark_gap_m(cx, m, other)
            if gap is not None and gap <= tol:
                return None
    return f"no floor mark of {other} gives its elevation: only one floor of the storey is measured"


def fit_canopy(cx, row: dict, t) -> Optional[str]:
    """Round R5 (cause 4b): ``balcony_no_door`` (an outdoor space no door reaches) on a CANOPY: the space is a roof over an entrance, not a
    place to stand on; the evidence is that space (or the room) itself whose label names the room-name table's canopy role, or a roof
    element. A balcony the reading holds that no door reaches is not refuted by this.

    Review 1.3: the canopy must BE the space the finding names: the finding's own element (``element_ids``), or a space whose outline holds the finding's
    place within ``finding_inside_tol_m``. A canopy drawn beside a real balcony (anywhere within the generic reach) refutes nothing about that balcony."""
    from shapely.geometry import Point, Polygon

    from wenart.ingest import room_names as RN

    d = t.data or {}
    if t.id not in set(row.get("element_ids") or []):
        pt = point_of(row)
        poly = d.get("polygon") or []
        if pt is None or len(poly) < 3:
            return f"{t.id} is not the space the finding names ({', '.join(map(str, row.get('element_ids') or [])) or 'no element'}) and cannot be placed on it"
        g = Polygon(poly)
        g = g if g.is_valid else g.buffer(0)
        if float(g.distance(Point(pt))) > cx.p["finding_inside_tol_m"]:
            return (f"{t.id} is not the space the finding names ({', '.join(map(str, row.get('element_ids') or [])) or 'no element'}) and does not hold "
                    f"its place (within {cx.p['finding_inside_tol_m']:g} m): a canopy beside a balcony is no evidence about the balcony")
    label = t.text or d.get("label") or d.get("label_raw")
    if t.kind in ("outdoor_space", "room", "text") and label and RN.names_role(label, "canopy"):
        return None
    if str(d.get("room_type") or d.get("type") or "") in ("canopy", "roof") and t.kind in ("outdoor_space", "room", "roof"):
        return None
    return f"it is a {t.kind}{' ' + repr(label) if label else ''}, whose label names no canopy and which is no roof element"


# ------------------------------------------------------------------------------------------------------ round R8, cause 1
# What a plan does not draw: the finding names a thing the reading lacks (a door to a balcony, a window of a room) on a plan whose drawing holds
# none of that kind at all. The reader points at the plan (the balcony or the room); code measures the whole level against the drawing's own records
# (openings the reading holds that are not inferred, the reader's stroke roles of the level, the sheets' record of the windows it saw) and refuses the
# verdict when the plan does draw some. An accepted verdict is a WAIVER: the finding stays what it was, the plan's convention explains it
# (``WAIVER_RULES``: ``effect.waived`` with the rule, the reason and the evidence ids; labelled ``inferred``).
def _stroke_roles(cx, level, roles: tuple) -> int:
    """How many of the reader's stroke-role decisions of the level (``reading_check/decisions_<level>.json``) have one of ``roles``."""
    return sum(1 for r in cx.src.decisions(level) if r.get("kind") == "stroke_role" and (r.get("final_answer") or r.get("role")) in roles)


def drawn_doors(cx, level) -> dict:
    """What the plan of ``level`` draws of doors: ``{"openings": [ids], "stroke_roles": n}`` (``openings``: ``complete.doors.draws_door_sign``, the one
    definition of a drawn door of the waivers: a door with drawn evidence, a gap, a size tag; or a door with drawn evidence by ``architect_actions``;
    a lift door and an inferred door are none)."""
    from wenart.blender import architect_actions as AA
    from wenart.blender.complete import doors as DO

    ids = [o["id"] for o in cx.src.openings.values() if o.get("level_id") == level
           and (DO.draws_door_sign(o) or (o.get("type") == "door" and AA.drawn_door_evidence(o)))]
    return {"openings": ids, "stroke_roles": _stroke_roles(cx, level, ("door",))}


def _nothing_drawn(what: str, drawn: dict, row: dict, t) -> Optional[str]:
    level = row.get("level")
    if not level:
        return f"the finding has no level to measure what the plan draws of {what}s on"
    if t.level not in (None, level):
        return f"{t.id} is on {t.level}, not on {level}, the plan the finding is about"
    got = [f"{len(drawn['openings'])} {what}(s) of the reading" if drawn["openings"] else "",
           f"{drawn['stroke_roles']} {what} stroke role(s)" if drawn["stroke_roles"] else "",
           "the sheets' record that it draws them" if drawn.get("sheets") else ""]
    got = [g for g in got if g]
    if got:
        return f"{level} draws {what}s ({'; '.join(got)}): a missing one is a reading miss, not the plan's convention"
    return None


def fit_no_door_drawn(cx, row: dict, t) -> Optional[str]:
    """``balcony_no_door`` (an outdoor space no door reaches): the evidence is the plan itself, the balcony or a drawn thing of its level, when the
    plan draws no door at all (no drawn door, gap or size tag, no door stroke role on the whole level): a door the drawing never shows cannot be
    read, so the finding names the drawing's convention, not a reading miss."""
    return _nothing_drawn("door", drawn_doors(cx, row.get("level")), row, t)


WINDOW_KINDS = frozenset({"habitable_no_window", "kitchen_no_window", "RC14:room_without_window"})
ROUTE_COMPLETION = WINDOW_KINDS      # a room without a window that no rule explains is a miss of the completion stage (``verify.v_finding_verdict``: ``route``)


def _exterior_face_m(cx, room: dict, level: str) -> float:
    """The length (metres) of the room's outline that no other room of the level lies against (within ``finding_face_gap_m``: a wall's thickness).
    A room of an open-air type (``finding_open_air_types``) is no neighbour: a window onto a light well or a balcony is what a room there lacks."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    g = Polygon(room["polygon"])
    g = g if g.is_valid else g.buffer(0)
    from wenart.reading_check import sense as SN

    air = set(cx.p["finding_open_air_types"])         # round R8 review (P2-2): a face onto a light well, a balcony or a courtyard read as a room is an OUTER face
    others = [Polygon(r["polygon"]) for r in cx.src.rooms.values() if r.get("level_id") == level and r.get("id") != room.get("id")
              and len(r.get("polygon") or []) >= 3 and r.get("room_type") not in air and SN.sense_type(r) not in air]
    others = [q if q.is_valid else q.buffer(0) for q in others]
    if not others:
        return float(g.length)
    return float(g.boundary.difference(unary_union(others).buffer(float(cx.p["finding_face_gap_m"]))).length)


def fit_window_not_needed(cx, row: dict, t) -> Optional[str]:
    """``habitable_no_window``, ``kitchen_no_window``, ``RC14:room_without_window`` (round R8 review, finding 2): the evidence is the room (or a text
    inside it) and code measures that it needs, or can take, no window: its type is one that needs none (``finding_no_window_types``), or no outer face of it is
    left (every face lies against a neighbouring room: ``finding_exterior_face_min_m``). Nothing else refutes the finding: when the plan draws no
    window the completion infers them, and a room left without one is a miss of that stage (``ROUTE_COMPLETION``), never the plan's convention."""
    from wenart.reading_check import sense as SN

    room = _twin_of_thing(cx, row, t)
    if room is None:
        return f"{t.id} is not the room the finding names (or a text inside it)"
    types = set(cx.p["finding_no_window_types"])
    kind = room.get("room_type")
    if kind in types or SN.sense_type(room) in types:
        return None
    if len(room.get("polygon") or []) < 3:
        return f"{room.get('id')} has no outline"
    face = _exterior_face_m(cx, room, room.get("level_id"))
    if face < float(cx.p["finding_exterior_face_min_m"]):
        return None            # the room can take no window (no outer face): the report lists it, a habitable room with none is a misread room or a planning fact
    from shapely.geometry import Point, Polygon

    g = Polygon(room["polygon"])
    g = g if g.is_valid else g.buffer(0)
    gaps = [o["id"] for o in cx.src.openings.values() if o.get("level_id") == room.get("level_id") and o.get("type") == "opening" and not o.get("inferred")
            and not o.get("virtual") and o.get("center") and g.distance(Point(o["center"][:2])) <= float(cx.p["opening_wall_reach_m"]) + 0.2]
    return (f"{room.get('id')} ({kind or 'untyped'}) is a room that needs a window (its type is none of {', '.join(sorted(types))}) and has "
            f"{face:.1f} m of outer face: no window drawn or inferred; the completion stage missed it"
            + (f" (the drawn opening(s) {', '.join(gaps[:3])} in its wall are window candidates the completion may type)" if gaps else ""))


def _twin_rooms(cx, row: dict) -> list:
    return [cx.src.rooms[i] for i in (row.get("element_ids") or []) if i in cx.src.rooms]


def _twin_of_thing(cx, row: dict, t) -> Optional[dict]:
    """The twin room of the finding the thing stands for: the room itself, or the room that holds the text (``Source`` building metres)."""
    from shapely.geometry import Point, Polygon

    rooms = _twin_rooms(cx, row)
    if t.kind == "room":
        return next((r for r in rooms if r.get("id") == t.id), None)
    c = t.bcentre() if t.kind == "text" else None
    for r in rooms:
        if c is not None and len(r.get("polygon") or []) >= 3:
            g = Polygon(r["polygon"])
            if (g if g.is_valid else g.buffer(0)).distance(Point(c)) <= cx.p["finding_inside_tol_m"]:
                return r
    return None


def _own_label(r: dict) -> frozenset:
    """The words of the label a text of the drawing gave the room: none for a label the reader inferred (mirrored from the twin, a role name)."""
    from wenart.reading_agent import verify as V

    if r.get("label_role") or (r.get("label_inferred") or {}).get("method") or r.get("twin_of"):
        return frozenset()
    return V._label_words(r.get("label_raw") or r.get("label"))


def fit_twins_named_apart(cx, row: dict, t) -> Optional[str]:
    """``RC14:mirror_twins`` (the two halves of a mirrored plan read differently): the evidence is one of the two rooms, or a drawn text inside one
    of them, when BOTH rooms carry a label the drawing itself wrote (not one mirrored from the twin) and the two labels share no word: the
    drawing names them differently, so they are no twins and the finding's pairing is the reading's own."""
    rooms = _twin_rooms(cx, row)
    if len(rooms) != 2:
        return f"the finding names {len(rooms)} twin room(s) of this reading, not a pair"
    if _twin_of_thing(cx, row, t) is None:
        return f"{t.id} is neither of the twin rooms ({', '.join(r['id'] for r in rooms)}) nor a text inside one"
    a, b = (_own_label(r) for r in rooms)
    if not a or not b:
        return "a label of the pair is not the drawing's own (mirrored from its twin, or none): the drawing does not name them apart"
    if a & b:
        return f"the drawn labels {sorted(a)} and {sorted(b)} share a word: the drawing names them alike"
    return None


def fit_twins_doors_not_drawn(cx, row: dict, t) -> Optional[str]:
    """``RC14:mirror_twins`` that says one twin cannot be entered (``ways_in`` [n, 0] or [0, n], the finding's own field): the evidence is one of the
    two rooms (or a text inside one) when the finding's level draws no interior door (``complete.doors.level_draws_interior_doors``, a size tag
    counts as a drawn door: ``draws_door_sign``, the definition of the other waiver): the plan's convention leaves its doors to the reader, so a twin
    without a way in is a gap of the drawing. Refused when the level draws an ENTRANCE door of one of the twins that the reading did not carry
    over to the other (``complete.doors.entrance_doors``: the plan draws that kind of door, the missing one is a reading miss), and when the level
    draws more entrance doors than flats (the plan draws interior doors: ``interior_doors``)."""
    from wenart.blender.complete import doors as DO

    rooms = _twin_rooms(cx, row)
    if len(rooms) != 2 or _twin_of_thing(cx, row, t) is None:
        return f"{t.id} is not one of the two twin rooms the finding names (or a text inside one)"
    ways = row.get("ways_in")
    if not (isinstance(ways, (list, tuple)) and len(ways) == 2 and (not ways[0]) != (not ways[1])):
        return "the finding is not about a way in (one twin entered, the other not)"
    level = row.get("level")
    b = cx.src.building
    n = DO.level_draws_interior_doors(b, level, DO.C.params(), signs=True)
    if n:
        return f"{level} draws {n} interior door(s) or gap(s) ({len(DO.entrance_doors(b, level, DO.C.params(), signs=True))} entrance door(s)): the drawing says where its doors are"
    ids = {r["id"] for r in rooms}
    named = [o["id"] for o, touched in DO.entrance_doors(b, level, DO.C.params(), signs=True) if ids & set(touched)]
    if named:
        return (f"{level} draws the entrance door(s) {', '.join(named[:3])} of a twin: the plan draws that kind of door, so the twin's missing "
                f"way in is a reading miss, not the plan's convention")
    return None


def drawn_entrance_door(cx, level, o: dict) -> Optional[str]:
    """None when the opening ``o`` is a drawn door of the outer wall of ``level`` that opens from a room to the outside: it has drawn evidence, lies
    on the outline of the plan (``opening_wall_reach_m`` plus half its wall), has a room on exactly one side and, on the other, no room and no
    balcony or terrace (``sense.OUTDOOR_REACH_M``); else why not. It is the door ``completion.outer_doors`` would count, measured without the
    reading's own refusal of it. Limit (review of R8, finding 11): the outline is the CONVEX hull of the plan (``Source.plan_footprint``), so a door in
    the inner corner of an L-shaped plan lies "inside the outline" and is refused, and so is a door onto a front terrace; both errors are on the safe side."""
    from shapely.geometry import Point

    from wenart.blender import architect_actions as AA
    from wenart.reading_check import sense as SN

    if o.get("type") != "door" or o.get("lift_door") or o.get("virtual") or not o.get("center"):
        return "it is no door of an outer wall"
    if not AA.drawn_door_evidence(o):
        return "it has no drawn door evidence (no swing arc, door block, leaves or size tag)"
    wall = cx.src.walls.get(o.get("wall_id"))
    hull = cx.src.plan_footprint(level)[0]
    if wall is None or hull is None:
        return "its wall or the plan's outline is not in the reading"
    c = Point(o["center"][:2])
    half = float(wall.get("thickness") or 0.1) / 2.0
    if float(hull.boundary.distance(c)) > cx.p["opening_wall_reach_m"] + half:
        return f"it lies {hull.boundary.distance(c):.1f} m inside the plan's outline"
    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    ln = math.hypot(x1 - x0, y1 - y0)
    if ln <= 0:
        return "its wall has no length"
    nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
    d = half + cx.p["finding_inside_tol_m"] + SN.OUTDOOR_REACH_M
    sides = [Point(c.x + k * nx * d, c.y + k * ny * d) for k in (1, -1)]
    polys = [SN._poly(r.get("polygon")) for r in cx.src.rooms.values() if r.get("level_id") == level]
    polys = [q for q in polys if q is not None]
    indoor = [any(q.contains(pt) for q in polys) for pt in sides]
    if sum(indoor) != 1:
        return "it has a room on both sides or on neither: it is no way in from the outside"
    far = sides[indoor.index(False)]
    if any(q.buffer(SN.OUTDOOR_REACH_M).contains(far) for _o, q in SN._outdoor_of(cx.src.building, level)):
        return "it opens onto a balcony or a terrace, not onto the outside"
    return None


def fit_entrance_door_drawn(cx, row: dict, t) -> Optional[str]:
    """``RC14:no_entrance`` (no door leads from the outside into the building): the evidence is a drawn door of the finding's level that opens
    from a room through the plan's outer wall to the outside (``drawn_entrance_door``): the drawing shows the way in the reading did not count."""
    if t.kind != "opening" or t.level != row.get("level"):
        return f"it is a {t.kind}{' of ' + str(t.level) if t.level else ''}, not a door of {row.get('level')}"
    return drawn_entrance_door(cx, row.get("level"), t.data or {})


def fit_entrance_label_door(cx, row: dict, t) -> Optional[str]:
    """``RC14:no_entrance``: the evidence is a drawn label that names an entrance (the room-name table's porch role) on the finding's level with a
    drawn entrance door (``drawn_entrance_door``) within the loop's own entrance reach of it: a label alone says nothing, a door alone is the
    other rule's."""
    from wenart.ingest import room_names as RN

    if t.kind != "text" or t.level != row.get("level"):
        return f"it is a {t.kind}, not a text of {row.get('level')}"
    if not RN.names_role(t.text, "porch"):
        return f"the text {t.text!r} names no entrance (the room-name table's porch role)"
    c, reach = t.bcentre(), entrance_reach_m()
    if c is None:
        return "the text has no place"
    for o in cx.src.openings.values():
        if o.get("level_id") == row.get("level") and o.get("center") and math.hypot(o["center"][0] - c[0], o["center"][1] - c[1]) <= reach \
                and drawn_entrance_door(cx, row.get("level"), o) is None:
            return None
    return f"no drawn entrance door of {row.get('level')} lies within {reach:g} m of the text {t.text!r}"


WAIVER_RULES = {fit_no_door_drawn: "the plan draws no door at all",
                fit_twins_doors_not_drawn: "the plan draws no interior door: its convention leaves them to the reader"}


def waiver_of(rule, cx, row: dict, things: list) -> Optional[dict]:
    """Round R8 (cause 1): ``{"rule", "reason", "evidence", "level"}`` when the rule that confirmed the verdict is a waiver (``WAIVER_RULES``: the
    plan's convention explains the finding, the finding is not refuted by a drawn thing), else None. ``things`` are the evidence that fit. Review
    of R8 (finding 6): when a rule that is no waiver fits one of them, the verdict is a refutation with that rule's reason, no waiver."""
    rules = rule if isinstance(rule, tuple) else (rule,)
    if any(r not in WAIVER_RULES and r(cx, row, t) is None for r in rules for t in things):
        return None
    for r in rules:
        if r in WAIVER_RULES:
            ids = [t.id for t in things if r(cx, row, t) is None]
            if ids:
                return {"rule": r.__name__, "reason": WAIVER_RULES[r], "evidence": ids, "level": row.get("level")}
    return None


def room_rules() -> tuple:
    from wenart.reading_agent import verify as V

    return (V.fit_room_label, fit_label_in_table)


def landing_rules() -> tuple:
    from wenart.reading_agent import verify as V

    return (V.fit_landing_door, fit_landing_room)


def rules() -> dict:
    """The rules of this module by key (``verify.FIT_RULES`` takes them over)."""
    r = room_rules()
    l = landing_rules()
    return {"RC9:section_unused": fit_mark_agrees, "RC9:storey_height": fit_storey_height, "RC4": fit_edge_of_outdoor, "RC14:core_continuity": fit_core_continues,
            "RC6:label_outside": (fit_label_has_face, fit_label_at_entrance), "RC7:label_in_no_face": label_rules(),
            "room_missing": r, "plan_not_read": r, "mirror_twin_missing": r,
            "lift_door_into_flat": l, "stair_no_landing_door": l,
            "lift_missing": fit_element_within_reach, "stair_missing": fit_element_within_reach,
            "balcony_missing": fit_element_within_reach, "balcony_no_door": (fit_canopy, fit_no_door_drawn),
            "habitable_no_window": fit_window_not_needed, "kitchen_no_window": fit_window_not_needed, "RC14:room_without_window": fit_window_not_needed,
            "RC14:mirror_twins": (fit_twins_named_apart, fit_twins_doors_not_drawn),
            "RC14:no_entrance": (fit_entrance_door_drawn, fit_entrance_label_door),
            "RC17:core_space_unbuilt": fit_core_room_near,
            "entrance_missing": fit_entrance_door}
