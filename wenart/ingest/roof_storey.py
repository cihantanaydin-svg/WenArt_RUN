"""The roof storey a section names and no plan draws (round S17, 17 Dec 2026; diagnosis D21 row 26-2 / R2).

What: ``apply(build, rec, slab_default) -> list`` builds the level of ``rec["roof_storey"]`` (the storeys record of
``wenart/sheets/storeys.py``, status ``inferred``, written by ``wenart/sheets/roof_storey.py``) over the top storey it stands on:

- the level: kind ``attic``, the order above the top storey, its floor at the record's floor z (the section's floor mark less the
  ground floor's), its ceiling height the storey's rise less the slab, ``reading_confidence: low`` with its reasons, the record as
  its evidence (``roof_storey_inferred``);
- its outer walls: the outline of the top storey's walls (the typical outline of the storey below), cut to the roof's outline where
  the roof carries one that covers at least ``CUT_MIN_SHARE`` of it (a stepped roof), the walls' axis half the outer wall thickness
  inside; no window and no outside door (no drawing says where they are: the elevations' windows over this storey are listed in
  ``roof.roof_features``);
- its core: the top storey's common core (``basement.core_of``: lifts, stair rooms, the halls joined to them) with its walls and
  the doors between core rooms, repeated; the rest of the outline one attic space (room type ``other``, labelled with the record's
  label), reached by one of the core's doors; the stairs of the storey below are the stairs that rise into it (stairs belong to
  the level they start on), the slab under it gets their openings;
- the roof: a roof record that stands over the storey below stands over this level (``over_level_id``), listed in its ``assumed``.

Every element is ``inferred`` with the rule ``roof_storey_footprint``, the reason and the element of the storey below it repeats
(``roof_storey_of``). A plan of the storey replaces all of it (the record is then ``from_plan`` and nothing is built here).

Why: the sections and the elevations draw the storey; the reading built a flat slab with a parapet over the storey below.

How: pure geometry on the building (shapely), the pattern of ``wenart.ingest.basement``; no AI; rule key ``roof_storey``
(``rule_guards``).
"""
from __future__ import annotations

from statistics import median
from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

RULE = "roof_storey_footprint"
GUARD = "roof_storey"
MIN_ROOM_M2 = 4.0                # a piece of the outline smaller than this is no room
OUTER_T_M = 0.25                 # the outer wall's thickness when the storey below gives none
CUT_MIN_SHARE = 0.5              # the roof's outline cuts the storey's outline only when it covers at least this share of it


def _ev(text: str, file: str) -> dict:
    return {"file": file, "page": None, "layer": None, "entity": None, "method": "inferred", "confidence": 0.5,
            "rule": RULE, "text": text}


def _roof_outline(b: dict) -> Optional[Polygon]:
    roof = b.get("roof") if isinstance(b.get("roof"), dict) else {}
    pts = roof.get("outline")
    if not (isinstance(pts, list) and len(pts) >= 3):
        return None
    try:
        poly = Polygon([(float(p[0]), float(p[1])) for p in pts])
    except (TypeError, ValueError, IndexError):
        return None
    return poly if poly.is_valid and poly.area > 0 else None


def apply(build, rec: dict, slab_default: float = 0.20) -> list:
    """The module docstring. One record per level built (empty when nothing is built, with the reason in ``build.warn``)."""
    from wenart.ingest import basement as BS
    from wenart.ingest import completion as CP
    from wenart.ingest import core_rules as CR
    from wenart.ingest import rule_guards as RG

    b = build.building
    rs = (rec or {}).get("roof_storey")
    if not isinstance(rs, dict) or rs.get("status") != "inferred":
        return []
    levels = b.get("levels") or []
    if any(lv.get("id") == rs["level_id"] or lv.get("kind") == "attic" for lv in levels):
        return []                                    # a plan draws it (or an earlier pass built it): nothing is inferred
    below = next((lv for lv in levels if lv.get("id") == rs["below_level_id"]), None)
    if below is None:
        build.warn(f"roof storey {rs['level_id']}: the storey under it {rs['below_level_id']} is not in the building: not built")
        return []
    why = rs.get("reason") or "a roof storey no plan draws"
    if RG.blocked("roof_storey", b, {"level_id": rs["level_id"], "why": why}):
        return []
    lid = rs["level_id"]
    gl = CP.Level(b, below["id"])
    foot = BS._footprint(gl)
    if foot is None or foot.area < MIN_ROOM_M2:
        build.warn(f"roof storey {lid}: the outline of {below['id']} is not closed: not built")
        return []
    cut = None
    roof_poly = _roof_outline(b)
    if roof_poly is not None:
        inter = foot.intersection(roof_poly)
        if inter.geom_type == "Polygon" and inter.area >= CUT_MIN_SHARE * foot.area and inter.area < 0.999 * foot.area:
            foot, cut = inter, round(inter.area / roof_poly.area, 3)
    file = (below.get("evidence") or [{}])[0].get("file") if isinstance(below.get("evidence"), list) else ""
    outer = [float(w.get("thickness") or 0) for w in gl.walls.values() if w.get("exterior") and w.get("thickness")]
    t_out = round(median(outer), 3) if outer else OUTER_T_M
    floor = float(rs["floor_z"])
    ceiling = round(float(rs["rise_m"]) - slab_default, 3)
    ev_text = f"{why} (inferred: the typical outline of {below['id']}" + (", cut to the roof's outline" if cut else "") + ", no plan of its own)"
    label = rs.get("label") or "Attic"
    new_lv = {"id": lid, "label": label, "order": int(rs["order"]), "elevation": round(floor, 3), "ceiling_height": ceiling,
              "ceiling_height_source": "assumed_default", "kind": "attic", "elevation_source": "section", "floor_to_floor": None,
              "variant_group": below.get("variant_group"), "variant": "base", "variant_slug": "base", "base_level_id": None,
              "region_id": None,
              "evidence": [_ev(ev_text, file)] + [dict(e, file=file or e.get("file") or "") for e in rs.get("evidence") or []],
              "storey_inference": {"inferred": True, "rule": "roof_storey", "confidence": 0.5, "guess": False, "reason": why},
              "roof_storey_inferred": {"rule": RULE, "from_level": below["id"], "reason": ev_text,
                                       "floor_mark": rs.get("floor_mark"), "named_by": rs.get("named_by"),
                                       "ceiling_reason": (f"inferred: the rise of {below['id']} ({rs['rise_m']:.2f} m, the drawn marks) less the slab "
                                                          f"{slab_default:.2f} m; no section draws this storey's own ceiling, the roof sets its top")},
              "reading_confidence": "low",
              "reading_review": [f"roof storey inferred ({rs.get('named_by', {}).get('text')}): no plan draws it; built as the typical "
                                 f"outline of {below['id']} with its core and one attic space, no window"]}
    tag = {"inferred": True, "inference": {"rule": RULE, "reason": ev_text}}
    ring = foot.buffer(-t_out / 2.0, join_style=2)
    if ring.is_empty:
        return []
    if ring.geom_type != "Polygon":
        ring = max(ring.geoms, key=lambda g: g.area)
    walls, ops, new_rooms = [], [], []
    pts = list(ring.exterior.coords)[:-1]
    for n, (p, q) in enumerate(zip(pts, pts[1:] + pts[:1]), start=1):
        if LineString([p, q]).length < 0.05:
            continue
        walls.append(dict(tag, id=f"w_{lid}_r{n:03d}", level_id=lid, start=[round(p[0], 4), round(p[1], 4)],
                          end=[round(q[0], 4), round(q[1], 4)], thickness=t_out, height=ceiling, exterior=True,
                          status="unverified", evidence=[_ev(f"outer wall along {below['id']}'s outline (inferred)", file)]))
    core = BS.core_of(b, gl)
    rooms = {r["id"]: r for r in gl.rooms}
    core_polys = [gl.polys[i] for i in core]
    wall_map = {}
    for w in gl.walls.values():
        if w.get("exterior") or not BS._bounds_core(w, core_polys):
            continue
        nid = BS._moved(w["id"], below["id"], lid)
        wall_map[w["id"]] = nid
        walls.append(dict({k: v for k, v in w.items() if k not in ("id", "level_id", "evidence", "height")}, **tag, id=nid,
                          level_id=lid, height=ceiling, roof_storey_of=w["id"], status="unverified",
                          evidence=[_ev(f"{w['id']} of {below['id']} repeated: a wall of the core", file)]))
    room_map = {}
    for rid in sorted(core):
        r = rooms[rid]
        nid = BS._moved(rid, below["id"], lid)
        room_map[rid] = nid
        new_rooms.append(dict({k: v for k, v in r.items() if k not in ("id", "level_id", "evidence")}, **tag, id=nid, level_id=lid,
                              roof_storey_of=rid, status="unverified", has_documented_furniture=False,
                              evidence=[_ev(f"{rid} '{r.get('label')}' of {below['id']} repeated: the core", file)]))
    inner = foot.buffer(-t_out, join_style=2)
    rest = inner.difference(unary_union([p.buffer(0.08, join_style=2) for p in core_polys])) if core_polys else inner
    pieces = [g for g in getattr(rest, "geoms", [rest]) if g.geom_type == "Polygon" and g.area >= MIN_ROOM_M2]
    spaces = []
    for n, g in enumerate(sorted(pieces, key=lambda g: -g.area), start=1):
        sid = f"r_{lid}_attic_{n}"
        poly = [[round(x, 4), round(y, 4)] for x, y in list(g.simplify(0.02).exterior.coords)[:-1]]
        spaces.append((sid, g))
        new_rooms.append(dict(tag, id=sid, level_id=lid, label=label, label_raw=None,
                              label_inferred={"method": RULE, "reason": "the roof storey's space (no plan)"},
                              room_type="other", polygon=poly, area_computed=round(g.area, 3), area_label=None, floor_offset_m=0.0,
                              floor_source="level", floor_evidence=[], has_documented_furniture=False, style_override=None,
                              status="unverified",
                              evidence=[_ev(f"the typical outline of {below['id']} outside its core: the roof storey's space "
                                            f"(inferred)", file)]))
    reached = set()
    for o in sorted(gl.openings, key=lambda o: (o.get("type") != "door", o["id"])):
        if o.get("wall_id") not in wall_map or o.get("type") not in ("door", "opening"):
            continue
        sides = CR._sides(gl, o)
        ids = [s[1]["id"] if s[1] is not None else None for s in sides]
        if len(ids) != 2 or not any(i in core for i in ids):
            continue
        other = [i for i in ids if i not in core]
        if other:
            q = next((s[2] for s in sides if (s[1] or {}).get("id") not in core), None)
            space = next((sid for sid, g in spaces if q is not None and g.buffer(0.15).contains(Point(q))), None)
            if space is None or space in reached:
                continue
            reached.add(space)
        elif None in ids:
            continue
        nid = BS._moved(o["id"], below["id"], lid)
        ops.append(dict({k: v for k, v in o.items() if k not in ("id", "level_id", "wall_id", "evidence")}, **tag, id=nid,
                        level_id=lid, wall_id=wall_map[o["wall_id"]], roof_storey_of=o["id"], status="unverified",
                        evidence=[_ev(f"{o['id']} of {below['id']} repeated: "
                                      + ("a lift landing door" if o.get("lift_door") else "a door of the core"), file)]))
    for x in walls + new_rooms + ops:
        if x.get("roof_storey_of") is None:
            x.pop("roof_storey_of", None)
    b["levels"].append(new_lv)
    b["levels"].sort(key=lambda lv: (lv.get("order") or 0, str(lv.get("id"))))
    b.setdefault("walls", []).extend(walls)
    b.setdefault("rooms", []).extend(new_rooms)
    b.setdefault("openings", []).extend(ops)
    _slab(b, new_lv, below, slab_default, file)
    roof = b.get("roof")
    moved_roof = False
    if isinstance(roof, dict) and roof.get("over_level_id") in (None, below["id"]):
        roof["over_level_id"] = lid
        moved_roof = True
        if isinstance(roof.get("assumed"), list):
            roof["assumed"].append(f"the roof stands over {lid}, the roof storey the sections name (inferred)")
    out = {"level_id": lid, "elevation": new_lv["elevation"], "ceiling_height": ceiling, "walls": len(walls), "rooms": len(new_rooms),
           "openings": len(ops), "core": sorted(core), "spaces": [s for s, _g in spaces], "cut_to_roof": cut,
           "roof_over_level": lid if moved_roof else None, "reason": ev_text}
    build.warn(f"{lid}: roof storey inferred ({rs.get('named_by', {}).get('text')}): the typical outline of {below['id']} with its core "
               f"({', '.join(sorted(core)) or 'none'}), {len(ops)} door(s), no window (inferred)")
    return [out]


def _slab(b: dict, lv: dict, below: dict, slab_default: float, file: str) -> None:
    """The slab under the roof storey, with the openings of the stairs of the storey below (``to_building._slab``)."""
    from wenart.levels import model as LMO
    from wenart.sheets import to_building as TB

    def outline(lid):
        pts = LMO.level_outline(b, lid)
        return Polygon(pts) if pts and len(pts) >= 3 and Polygon(pts).is_valid else None

    fall = {x: p for x in (lv["id"], below["id"]) for p in [outline(x)] if p is not None}
    if lv["id"] not in fall:
        return
    slab = TB._slab(lv, below, fall, b.get("furniture") or [], None, slab_default, f"sl_{lv['id']}", b.get("rooms"), None)
    if slab is not None:
        slab.update(inferred=True, status="assumed",
                    evidence=[_ev(f"the slab under the roof storey {lv['id']}: its outer walls' outline (inferred)", file)])
        b.setdefault("slabs", []).append(slab)
