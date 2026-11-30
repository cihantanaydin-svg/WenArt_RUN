"""Elevations as data (30 Nov 2026, audit rule R11, round 5c-B, B4; lesson UL592).

What:

- ``marks(region, zmap)``: the level marks an elevation prints (``units_check.mark_records`` with their mark symbol,
  ``mark_point``), each in building z (``exterior.elevation_z``) with what it marks, read from the word written with it
  or beside it on its line (``MARK_WORDS``: parapet, eaves, ridge, roof, plinth, floor) and else from the storeys
  (a mark within ``FLOOR_TOL_M`` of a storey's floor is that floor: ``floor_marks``), with its evidence (file, region,
  text entity, vector);
- ``with_evidence(seen, region)``: every opening ``exterior.facade_of`` saw on the elevation (``positions_m``: its x
  from the facade's left end, width, sill and head in building z) carries its evidence (file, region, the frame's
  stroke entity, vector);
- ``copy_check(b, levels, elevations, copies)``: R22 (3), a copied storey's facade openings against the elevation of
  that side: the copy's openings on the walls facing the side (``to_building.plan_check``'s walls), along the facade,
  matched to the elevation's openings in the copy's z band after the offset the drawn storey's own openings give
  (their median, trusted when ``CALIBRATE_SHARE`` of them match); an opening of the copy the elevation does not draw
  there, and one the elevation draws that the copy lacks, are listed (the trust order: the elevation draws that storey,
  the copy is an inference; nothing is changed);
- ``attic_eaves(b, elevations)``: the key ``roof.eaves_from_elevation`` for the build stage: when the section's eaves
  stand at the top storey's floor (an attic: the eaves within ``ATTIC_EAVES_M`` of its floor) and an elevation prints a
  parapet or eaves mark over that floor and under the ridge, ``{"value", "mark", "kind", "region_id", "section_value",
  "level_id", "reason", "evidence"}`` (real17: section eaves 12.30, elevations 'PARAPET +13.00' = z 12.80). The build
  (``wenart.blender.roof``, round 5c-A or the next round) can take it as the attic's eaves; the reading changes no roof.
  Conflicts (section against elevation) are listed.

Why: the elevations drew level marks and openings the reading kept only as counts (``plan_check``); real17's attic
eaves stood at the attic floor (the section's knee wall 0.20 m) while every elevation prints the parapet at +13.00, and
real10's copied ground floor carried the typical plan's facade windows whatever the elevation drew there.

How: pure geometry on the sheets reader's regions and the building JSON; no AI.
"""
from __future__ import annotations

import math
import re
from statistics import median
from typing import Optional

MARK_WORDS = (
    ("parapet", r"\bPARAPET\b|\bKORKULUK\s+DUVARI\b|\bATTIKA\b|\bACROTERE\b"),
    ("eaves", r"\bSACAK\b|\bSAÇAK\b|\bEAVES\b|\bTRAUFE\b|\bGOUTTIERE\b"),
    ("ridge", r"\bMAHYA\b|\bRIDGE\b|\bFIRST\b|\bFAITAGE\b|\bCOLMO\b"),
    ("roof", r"\bCATI\b|\bÇATI\b|\bROOF\b|\bDACH\b|\bTOIT\b|\bTERAS\b"),
    ("plinth", r"\bSUBASMAN\b|\bPLINTH\b|\bSOCKEL\b"),
    ("ground", r"\bTABII\s+ZEMIN\b|\bTABİİ\s+ZEMİN\b|\bTZ\b|\bT\.Z\.|\bGROUND\b|\bGELANDE\b|\bTERRAIN\b"),
    ("floor", r"\bKAT\b|\bZEMIN\b|\bZEMİN\b|\bBODRUM\b|\bFLOOR\b|\bGESCHOSS\b|\bETAGE\b|\bNIVEAU\b"),
)
_WORD_RE = [(k, re.compile(rx)) for k, rx in MARK_WORDS]
WORD_REACH_H = 12.0          # a word on the mark's line within this many text heights belongs to it
WORD_LINE_H = 0.8            # ... on the same line: its baseline within this many text heights
FLOOR_TOL_M = 0.15           # a mark this close to a storey's floor marks that floor
MATCH_M = 0.35               # an opening of the plan and one of the elevation this close along the facade are one
CALIBRATE_SHARE = 0.6        # the drawn storey's openings that must match before the copy is judged
ATTIC_EAVES_M = 0.30         # the section's eaves this close to the top storey's floor: an attic's eaves
SPAN_TOL_M = 0.03            # a horizontal line this close to a mark's point is drawn at its height
ABS_MARK_M = 30.0            # a printed value up to this is relative to the project's zero (else absolute)
CALIBRATE_TOL_M = 0.03       # a relative mark this close to a storey's floor after the offset sits on it ...
CALIBRATE_MIN = 3            # ... and at least this many must, for the printed values to give the z
SPAN_WALL_TOP = 0.4          # an unnamed mark over the attic floor with a line across this share: the wall's top
RULE_COPY = "elevation_vs_copy"
RULE_ATTIC = "attic_eaves_from_elevation"


def _fold(text: str) -> str:
    from wenart.sheets import titles as T
    return T.fold(str(text or ""))


def mark_kind(texts: list) -> Optional[tuple[str, str]]:
    """``(kind, word)`` of the first text naming what a mark marks (``MARK_WORDS``), or None (pure)."""
    for t in texts:
        folded = _fold(t)
        for k, rx in _WORD_RE:
            m = rx.search(folded)
            if m:
                return k, m.group(0)
    return None


def _ev(region, entity, rule: str, text: Optional[str] = None) -> dict:
    sheet = getattr(region, "sheet", None)
    out = {"file": getattr(region, "file", None) or "", "page": getattr(sheet, "page", 1) if sheet is not None else 1,
           "layer": None, "entity": entity, "method": "vector", "confidence": 1.0, "rule": rule,
           "region_id": getattr(region, "id", None)}
    if text is not None:
        out["text"] = text
    return out


def marks(region, zmap: Optional[dict]) -> list[dict]:
    """The level marks the elevation ``region`` prints (module docstring), in building z when ``zmap`` is known."""
    from wenart.sheets import units_check as UC
    mpu = getattr(region, "metres_per_unit", None)
    texts = list(getattr(region, "texts", []) or [])
    segs = UC.segments([st for e in region.ents for st in e.strokes])
    out = []
    for t, rec in UC.mark_records(texts):
        mp = UC.mark_point(t, segs)
        if mp is None:
            continue
        h = max(float(getattr(t, "height", 0.0) or 0.0), 1e-9)
        px, py = t.point
        beside = [o for o in texts if o is not t and abs(o.point[1] - py) <= WORD_LINE_H * h
                  and abs(o.point[0] - px) <= WORD_REACH_H * h]
        beside.sort(key=lambda o: abs(o.point[0] - px))
        named = mark_kind([t.text] + [o.text for o in beside])
        z = round((mp[1] - zmap["y_ref"]) * mpu + zmap["z_ref"], 3) + 0.0 if zmap is not None and mpu else None
        word_ent = None
        if named is not None and named[1] not in _fold(t.text):
            word_ent = next((o.id for o in beside if named[1] in _fold(o.text)), None)
        ev = [_ev(region, t.id, "elevation_level_mark", t.text)]
        if word_ent:
            ev.append(_ev(region, word_ent, "elevation_mark_word", named[1]))
        # the longest horizontal line the elevation draws at the mark's height, as a share of its width (a wall's
        # top, an eaves line or a floor line runs across the facade; a window head does not)
        gb = region.geometry_box
        width = max(gb[2] - gb[0], 1e-9)
        tol = (SPAN_TOL_M / mpu) if mpu else 0.0
        span = max((abs(b_[0] - a_[0]) for a_, b_, _st in segs
                    if abs(a_[1] - mp[1]) <= tol and abs(b_[1] - mp[1]) <= tol), default=0.0)
        out.append({"text": t.text, "value": rec.get("value"), "z": z, "kind": named[0] if named else None,
                    "word": named[1] if named else None, "how": mp[2], "span_share": round(span / width, 3),
                    "evidence": ev})
    return out


def floor_marks(mks: list, levels: list) -> list:
    """The marks that name no part get the storey whose floor they stand at (``FLOOR_TOL_M``): kind ``floor`` with its
    ``level_id`` (in place; returns ``mks``). The printed values of the relative marks (at most ``ABS_MARK_M``) are
    calibrated to the storeys first: the offset that puts the most of them on a storey's floor (``CALIBRATE_TOL_M``, at
    least ``CALIBRATE_MIN`` marks) gives every relative mark its z from its printed value (``z_method``; the drawn
    position's z is kept as ``z_drawn``): a drawing's own mapping can be off by its plinth or by an absolute mark."""
    rel = [m for m in mks if isinstance(m.get("value"), (int, float)) and abs(float(m["value"])) <= ABS_MARK_M]
    best = None
    for lv in levels or []:
        for m in rel:
            d = round(float(lv.get("elevation") or 0.0) - float(m["value"]), 3)
            hits = sum(1 for q in rel if any(abs(float(q["value"]) + d - float(x.get("elevation") or 0.0))
                                              <= CALIBRATE_TOL_M for x in levels))
            if best is None or hits > best[0] or (hits == best[0] and abs(d) < abs(best[1])):
                best = (hits, d)
    if best is not None and best[0] >= CALIBRATE_MIN:
        for m in rel:
            m["z_drawn"] = m.get("z")
            m["z"] = round(float(m["value"]) + best[1], 3) + 0.0
            m["z_method"] = f"printed value {best[1]:+.2f} m (the offset that puts {best[0]} marks on storey floors)"
    for m in mks:
        if m.get("z") is None:
            continue
        lv = min(levels or [], key=lambda x: abs(float(x.get("elevation") or 0.0) - m["z"]), default=None)
        near = lv is not None and abs(float(lv.get("elevation") or 0.0) - m["z"]) <= FLOOR_TOL_M
        if m.get("kind") in (None, "floor") and near:
            m.update(kind="floor", level_id=lv["id"])
        elif m.get("kind") is None:
            m["kind"] = "other"
    return mks


def with_evidence(seen: dict, region) -> dict:
    """Every opening position of ``seen`` (``exterior.facade_of``) with its evidence (in place; returns ``seen``)."""
    for p in seen.get("positions_m") or []:
        p.setdefault("evidence", [_ev(region, p.get("entity"), "elevation_opening")])
    return seen


# --- R22 (3): a copied storey's facade openings against the elevation -------------------------------------------
def _along_axis(normal_deg: float) -> tuple[float, float]:
    """The unit vector along a facade towards the viewer's right (the viewer looks against the outward normal)."""
    a = math.radians(normal_deg)
    nx, ny = math.cos(a), math.sin(a)
    return ny, -nx                                       # left-to-right as seen from outside


def _plan_xs(b: dict, level_id: str, wall_ids: set, u: tuple) -> list:
    """``[(x along the facade, opening)]`` of the level's windows and doors on the walls ``wall_ids``."""
    out = []
    for o in b.get("openings") or []:
        if o.get("level_id") != level_id or o.get("wall_id") not in wall_ids or o.get("type") not in ("window", "door") \
                or o.get("center") is None:
            continue
        out.append((o["center"][0] * u[0] + o["center"][1] * u[1], o))
    return out


def _band(seen: dict, lv: dict, nxt: Optional[dict]) -> list:
    lo = float(lv.get("elevation") or 0.0)
    hi = float(nxt.get("elevation")) if nxt is not None else lo + float(lv.get("ceiling_height") or 3.0) + 0.3
    return [p for p in seen.get("positions_m") or [] if p.get("sill") is not None and p.get("head") is not None
            and lo - 0.1 <= (float(p["sill"]) + float(p["head"])) / 2.0 <= hi]


def _match(xs: list, ps: list, offset: float) -> tuple[list, list, list]:
    pairs, used = [], set()
    for x, o in sorted(xs, key=lambda q: q[0]):
        best = None
        for k, p in enumerate(ps):
            if k in used:
                continue
            d = abs((x + offset) - float(p["x"]))
            if d <= MATCH_M and (best is None or d < best[0]):
                best = (d, k)
        if best is not None:
            used.add(best[1])
            pairs.append((o, ps[best[1]]))
    missed = [o for _x, o in xs if all(o is not a for a, _p in pairs)]
    extra = [p for k, p in enumerate(ps) if k not in used]
    return pairs, missed, extra


def copy_check(b: dict, copies: dict, north_deg: Optional[float], normal_of) -> list[dict]:
    """R22 (3) (module docstring): ``[{"level_id", "drawn_level_id", "region_id", "side", "offset_m", "calibrated",
    "matched", "not_drawn" (the copy's openings the elevation does not draw there), "missing" (the elevation's openings
    the copy lacks), "note"}]`` (pure). ``copies``: ``{copied level id: drawn level id}``; ``normal_of(side,
    north_deg)``: the side's outward normal in the building frame."""
    levels = sorted(b.get("levels") or [], key=lambda lv: float(lv.get("elevation") or 0.0))
    nxt = {lv["id"]: (levels[k + 1] if k + 1 < len(levels) else None) for k, lv in enumerate(levels)}
    by_id = {lv["id"]: lv for lv in levels}
    out = []
    for e in (b.get("facade") or {}).get("elevations") or []:
        check = e.get("plan_check") or {}
        walls = set(check.get("walls") or [])
        normal = normal_of(e.get("side"), north_deg)
        if not walls or normal is None:
            continue
        u = _along_axis(normal)
        for cid, rid in sorted(copies.items()):
            c, r = by_id.get(cid), by_id.get(rid)
            if c is None or r is None:
                continue
            # the walls of each storey facing the side (``plan_check``'s walls of every base level)
            rx, cx = _plan_xs(b, rid, walls, u), _plan_xs(b, cid, walls, u)
            rp, cp = _band(e, r, nxt.get(rid)), _band(e, c, nxt.get(cid))
            item = {"level_id": cid, "drawn_level_id": rid, "region_id": e.get("region_id"), "side": e.get("side"),
                    "rule": RULE_COPY}
            if not rx or not rp:
                item.update(calibrated=False, note="the drawn storey has no opening on this side or the elevation "
                                                   "draws none in its band: not judged")
                out.append(item)
                continue
            # the offset between the plan's along-coordinate and the elevation's x: the one that pairs the most of the
            # drawn storey's openings (then the median of their differences)
            best = None
            for d in sorted({round(float(p["x"]) - x, 3) for x, _o in rx for p in rp}):
                n = len(_match(rx, rp, d)[0])
                if best is None or n > best[0]:
                    best = (n, d)
            offset = best[1] if best else 0.0
            pairs, _m, _x = _match(rx, rp, offset)
            if pairs:
                offset = median([float(p["x"]) - (o["center"][0] * u[0] + o["center"][1] * u[1]) for o, p in pairs])
                pairs, _m, _x = _match(rx, rp, offset)
            share = len(pairs) / max(len(rx), 1)
            item.update(offset_m=round(offset, 3), calibrated=share >= CALIBRATE_SHARE, drawn_matched=len(pairs),
                        drawn_openings=len(rx))
            if share < CALIBRATE_SHARE:
                item["note"] = (f"the drawn storey {rid}'s openings match the elevation by {share:.0%} only: the copy "
                                f"is not judged on this side")
                out.append(item)
                continue
            cpairs, missed, extra = _match(cx, cp, offset)
            item.update(matched=len(cpairs), not_drawn=sorted(o["id"] for o in missed),
                        missing=[{"x": p.get("x"), "width": p.get("width"), "kind": p.get("kind"),
                                  "sill": p.get("sill"), "head": p.get("head"), "evidence": p.get("evidence")}
                                 for p in extra])
            out.append(item)
    return out


# --- the attic's eaves from the elevations --------------------------------------------------------------------------
def attic_eaves(b: dict) -> Optional[dict]:
    """``roof.eaves_from_elevation`` (module docstring), or None (pure)."""
    roof = b.get("roof") or {}
    eaves = (roof.get("eaves_height") or {}).get("value")
    ridge = (roof.get("ridge_height") or {}).get("value")
    top = roof.get("over_level_id")
    levels = {lv["id"]: lv for lv in b.get("levels") or []}
    if eaves is None or top not in levels:
        return None
    floor = float(levels[top].get("elevation") or 0.0)
    if abs(float(eaves) - floor) > ATTIC_EAVES_M:
        return None
    found, unnamed = [], []
    for e in (b.get("facade") or {}).get("elevations") or []:
        for m in e.get("marks") or []:
            if m.get("z") is None:
                continue
            z = float(m["z"])
            if z <= floor + ATTIC_EAVES_M or (ridge is not None and z >= float(ridge) - 0.1):
                continue
            if m.get("kind") in ("parapet", "eaves"):
                found.append((e, m))
            elif m.get("kind") in (None, "other") and float(m.get("span_share") or 0.0) >= SPAN_WALL_TOP:
                unnamed.append((e, m))              # a mark at a line across the facade: the wall's top
    if not found and unnamed:
        # an unnamed wall-top mark counts when two elevations or more print it at one height (within 0.1 m)
        zs = sorted(float(m["z"]) for _e, m in unnamed)
        zmid = zs[len(zs) // 2]
        agree = [(e, m) for e, m in unnamed if abs(float(m["z"]) - zmid) <= 0.1]
        if len({e.get("region_id") for e, _m in agree}) >= 2:
            found = [(e, dict(m, kind="eaves_or_parapet")) for e, m in agree]
    if not found:
        return None
    zs = sorted(float(m["z"]) for _e, m in found)
    z = zs[len(zs) // 2]
    e, m = min(found, key=lambda em: abs(float(em[1]["z"]) - z))
    sides = sorted({str(x.get("side")) for x, _m in found})
    return {"value": round(z, 3), "mark": m.get("text"), "kind": m.get("kind"), "region_id": e.get("region_id"),
            "elevations": len({x.get("region_id") for x, _m in found}), "sides": sides,
            "section_value": round(float(eaves), 3), "level_id": top, "rule": RULE_ATTIC, "method": "vector",
            "reason": (f"the section's eaves ({float(eaves):.2f}) stand at the attic {top}'s floor ({floor:.2f}); "
                       f"{len(found)} {m.get('kind')} mark(s) of the elevations ({', '.join(sides)}) print "
                       f"'{m.get('text')}' (z {z:.2f}): the attic's eaves for the build"),
            "evidence": [ev for _e, mm in found[:4] for ev in mm.get("evidence") or []]}


def apply(build) -> dict:
    """The pipeline's step after the copied-storey check (R22): the copied storeys' facade openings against the
    elevations (``copy_check``: ``level_inference.elevation_copy_checks``, each difference a listed conflict) and the
    attic's eaves key (``attic_eaves``: ``roof.eaves_from_elevation``, a listed conflict with the section). Logged;
    the model is not changed."""
    from wenart.sheets import exterior as EX
    from wenart.sheets import typical_check as TCK
    b, sheets = build.building, build.sheets
    out: dict = {}
    if not sheets:
        return out
    try:
        north = ((sheets.get("exterior") or {}).get("north") or {}).get("value")
        checks = copy_check(b, TCK.copied_levels(sheets), north, EX.normal_deg)
    except Exception as exc:  # noqa: BLE001 - logged: nothing is changed
        build.warn(f"copied storeys not checked against the elevations ({type(exc).__name__}: {exc})")
        checks = []
    if checks:
        b.setdefault("level_inference", {})["elevation_copy_checks"] = checks
        out["copy_checks"] = checks
    for c in checks:
        if not c.get("calibrated"):
            continue
        if c.get("not_drawn") or c.get("missing"):
            what = []
            if c.get("not_drawn"):
                what.append(f"the copy's openings {', '.join(c['not_drawn'])} are not drawn there")
            if c.get("missing"):
                what.append(f"it draws {len(c['missing'])} opening(s) the copy lacks (x "
                            + ", ".join(f"{float(m['x']):.2f}" for m in c["missing"][:6]) + " m from its left end)")
            text = (f"{c['level_id']} copies the plan of {c['drawn_level_id']}; elevation {c['region_id']} "
                    f"({c['side']}) draws that storey: " + "; ".join(what))
            build.warn(f"copied storey {c['level_id']}: {text} (rule {RULE_COPY}, listed)")
            build.conflict("other", list(c.get("not_drawn") or []) or [c["level_id"]], text,
                           f"the elevation draws that storey (vector) and the copy is an inference: the elevation "
                           f"wins in the trust order; listed, the copy is not changed (rule {RULE_COPY})")
    try:
        eaves = attic_eaves(b)
    except Exception as exc:  # noqa: BLE001
        build.warn(f"attic eaves not read from the elevations ({type(exc).__name__}: {exc})")
        eaves = None
    if eaves is not None and isinstance(b.get("roof"), dict):
        b["roof"]["eaves_from_elevation"] = eaves
        out["attic_eaves"] = eaves
        build.warn(f"roof: {eaves['reason']} (roof.eaves_from_elevation)")
        build.conflict("other", [eaves["level_id"], eaves["region_id"]],
                       f"the section's eaves {eaves['section_value']:.2f} stand at the attic floor; the elevations "
                       f"print {eaves['kind']} '{eaves['mark']}' (z {eaves['value']:.2f})",
                       "listed: both are drawn (vector); the elevation names the part: the build may take it as the "
                       "attic's eaves (roof.eaves_from_elevation)")
    return out
