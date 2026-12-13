"""Level marks read from the drawings into the building JSON (docs/milestone12.md §3.1-§3.2; owner: track L).

What (pure; ``wenart.ingest.generic.levels.apply_levels`` gives the texts of every page in building metres):

- ``read_marks(texts, building, params, section=None) -> {"marks", "datum", "conflicts", "warnings"}``: every text
  that is a level mark (``wenart.levels.marks.read_mark``: a sign, a keyword, or an attribute tag of
  ``MARK_ATTRIBUTE_TAGS``; a bare number in the same block reference as another mark is its companion, e.g. the
  ``93.20`` under ``+0.00``), the section's level marks (``sheets.json`` heights: slab tops and the datum), one record
  per mark (``building["level_marks"]``, schema §13.3) with its evidence;
- the **datum** (``±0.00`` in absolute metres): a mark that is a pair (``±0.00 = 93.20``, ``TESVİYE 0.00 KOTU :
  93.20``), a relative and an absolute mark in one block reference (``+0.00`` / ``93.20``), and the section's datum
  (``project.datum`` of an absolute value); the most frequent value wins (ties: the section), others that differ by
  more than ``mark_tol`` are a ``level_mark_mismatch`` conflict; absolute marks are converted with it (``value`` then
  relative, ``absolute`` kept); without a datum they stay absolute, ``z`` null, listed and not used;
- ``classify(marks, building, params)``: the **kind by position** (§3.1 table): a keyword or tag kind first
  (``T.Z.`` ground, ``SB.`` plinth, ``GİRİŞ`` entrance ...); else inside a room of its level -> that room's
  ``floor``; outside the outline within ``door_mark_reach`` of an outside door -> ``threshold`` (its landing);
  outside within ``ground_reach`` -> ``ground_finished``; farther -> ``unknown`` (another drawing on the sheet); a
  site note (``... KOTU : 93.20``) keeps its keyword kind and is position-free (``note``);
- ``mark_symbols(building, marks)``: drawn pieces that are level-mark symbols (a block reference holding a mark
  text: real03 ``f_L0_142``, INSERT 7C9C9/48), or a small untyped piece around a mark text: moved from
  ``furniture`` to ``symbols`` (kind ``level_mark``, ``former_piece_id``, reason, evidence; bug B11);
- ``drawn_ramps(texts, building, params)``: a ``RAMPA`` / ``RAMP`` text outside near an outside door: a drawn ramp.

Why: CLAUDE.md (Milestone 12): level marks are source data for floor levels, door thresholds and the ground, with
the trust order of geometry; a mark is never furniture.
"""
from __future__ import annotations

import re
from typing import Optional, Sequence

from wenart import building as B
from wenart import geometry as G
from wenart.levels import marks as LM
from wenart.ingest import structure_type as ST  # G3 fix round (F3): structure reads its type here

SYMBOL_MAX_SIDE_M = 1.2           # a piece around a mark text this small (or smaller) is the mark's symbol
SYMBOL_MAX_AREA_M2 = 0.6
SYMBOL_TYPES = ("unknown", "floor_lamp", "plant", "potted_plant", "plant_large", "side_table", "stool")
DEDUPE_M = 0.30
RAMP_RE = re.compile(r"\bRAMPA?\b")
# 12 Nov 2026 (round-2 review, A2-FC9: real07's garage drive was inferred 4.16 x 4.01 m in front of a 2.8 x 3.7 m ramp
# drawn as the usual symbol, with no RAMPA text): a drawn ramp symbol is an outline with two lines from its far corners
# meeting at the middle of its near edge (``ramp_outlines``); these are its tolerances and sizes
RAMP_END_TOL_M = 0.03             # two line ends this close meet
RAMP_SIDE_TOL = 0.05              # the two diagonals of equal length, the apex over the far edge's middle (share)
RAMP_LEN_M = (1.0, 15.0)          # the outline's length (near edge to far edge)
RAMP_WIDTH_M = (1.0, 15.0)        # the outline's width (the far edge)
RAMP_SIDE_MIN = 0.8               # each side line covers at least this share of the length
RAMP_APEX_REACH_M = 0.30          # the apex lies this close to the building's outline (and later to the door face)
RAMP_APEX_MAX_ENDS = 16           # more line ends at one point is a hatch or a star of lines, no ramp's apex


def insert_path(entity: Optional[str]) -> Optional[str]:
    """``INSERT:7C9C9/48`` of a text or stroke id inside a block reference (``INSERT:7C9C9/48/attrib1``,
    ``INSERT:7C9C9/48/3``), None for a model-space entity."""
    e = str(entity or "").split(",")[0].strip()
    if not e.startswith("INSERT:") or "/" not in e:
        return None
    return e.rsplit("/", 1)[0]


def _status(ev: dict) -> str:
    return "verified" if (ev or {}).get("method") == "vector" else "unverified"


# --------------------------------------------------------------------------
# Marks and datum
# --------------------------------------------------------------------------

def read_marks(texts: Sequence[dict], building: dict, params: dict, section: Optional[dict] = None) -> dict:
    """Texts -> mark records (module docstring). ``texts``: ``[{"text", "point": (x, y) building metres,
    "level_id", "entity", "evidence": {...}, "attrib_tag"}]``; ``section``: ``sheets.json`` ``heights`` (or None)."""
    parsed: list[tuple[dict, dict]] = []
    groups: dict[str, list[int]] = {}
    pending = []
    for t in texts:
        tag = t.get("attrib_tag") or (t.get("evidence") or {}).get("attrib_tag")
        rec = LM.read_mark(t.get("text") or "", bare=LM.is_mark_tag(tag))
        grp = insert_path(t.get("entity"))
        if rec is None:
            if grp:
                pending.append((t, grp, tag))
            continue
        if tag and rec.get("kind_hint") is None and LM.tag_kind(tag):
            rec["kind_hint"] = LM.tag_kind(tag)
        if grp:
            groups.setdefault(grp, []).append(len(parsed))
        parsed.append((t, dict(rec, group=grp, tag=tag)))
    for t, grp, tag in pending:                  # a bare value in a block reference that holds a mark
        if grp in groups:
            rec = LM.read_mark(t.get("text") or "", bare=True)
            if rec is not None:
                groups[grp].append(len(parsed))
                parsed.append((t, dict(rec, group=grp, tag=tag)))
    warnings: list[str] = []
    conflicts: list[dict] = []
    marks: list[dict] = []
    for t, rec in parsed:
        ev = dict(t.get("evidence") or {"file": "", "method": "vector", "confidence": 1.0})
        ev.setdefault("text", t.get("text"))
        dup = next((m for m in marks if m["level_id"] == t.get("level_id") and abs(m["value"] - rec["value"]) < 0.005
                    and m["relative"] == rec["relative"] and m.get("point") is not None and t.get("point") is not None
                    and G.distance(m["point"], t["point"]) <= DEDUPE_M), None)
        if dup is not None:
            dup["evidence"].append(ev)
            continue
        marks.append({"id": f"lm_{len(marks) + 1:03d}", "value": rec["value"], "relative": rec["relative"],
                      "absolute": rec["absolute"], "kind": None, "kind_hint": rec["kind_hint"],
                      "point": [round(float(t["point"][0]), 4), round(float(t["point"][1]), 4)]
                      if t.get("point") is not None else None,
                      "level_id": t.get("level_id"), "room_id": None, "side": None, "raw": t.get("text") or "",
                      "used_for": [], "status": _status(ev), "evidence": [ev], "note": rec["note"],
                      "bare": rec["bare"], "group": rec["group"], "placement": "note" if rec["note"] else "spot",
                      "z": None, **({"site_plan": True} if t.get("site_ground") else {})})
    # The section's level marks: slab tops of the levels (building z), the datum.
    for h in (section or {}).get("levels") or []:
        lm = h.get("level_mark") or {}
        if lm.get("value") is None:
            continue
        ev = [dict(e) for e in lm.get("evidence") or []] or [{"file": "", "method": "vector", "confidence": 1.0}]
        marks.append({"id": f"lm_{len(marks) + 1:03d}", "value": round(float(lm["value"]), 4), "relative": True,
                      "absolute": None, "kind": "slab_top", "kind_hint": "slab_top", "point": None,
                      "level_id": h.get("level_id"), "room_id": None, "side": None,
                      "raw": (ev[0].get("text") or "") if ev else "", "used_for": ["section"], "status": "verified",
                      "evidence": ev, "note": False, "bare": False, "group": None, "placement": "section",
                      "z": round(float(lm["value"]), 4)})
    datum = resolve_datum(marks, (building.get("project") or {}).get("datum"), params, conflicts, warnings)
    zero = relative_zero((building.get("project") or {}).get("datum"))
    if zero:
        warnings.append(f"the ground floor (building z 0) is printed {zero:+.2f} in the section: every relative mark "
                        f"of the plans is read {zero:+.2f} m lower (one height frame)")
    for m in marks:
        if m["placement"] == "section":
            continue
        if m["relative"]:
            m["z"] = round(m["value"] - zero, 4) + 0.0
            if zero:
                m["frame_offset"] = -zero
        elif datum is not None:
            m["absolute"] = m["value"]
            m["value"] = round(m["value"] - datum["value"], 4) + 0.0
            m["relative"] = True
            m["z"] = m["value"]
        else:
            warnings.append(f"{m['id']}: absolute level {m['raw']!r} and no datum (±0.00 = ?): not used")
    # 20 Nov 2026 (pre-pod review R03-05: real03's '+0.00 / 93.20' re-read on its copies L1/L2 set their windbreak's
    # floor at z 0): a typical floor's copy re-reads its plan's marks; they are the copy's own floor marks, moved by the
    # copy's rise over the floor it copies (``copy_of``; never the ground's or the datum's)
    levels = {lv["id"]: lv for lv in building.get("levels") or []}
    for m in marks:
        lv = levels.get(m.get("level_id"))
        base = levels.get((lv or {}).get("typical_of"))
        if base is None or m.get("z") is None or m["placement"] == "section":
            continue
        d = float(lv.get("elevation") or 0.0) - float(base.get("elevation") or 0.0)
        if abs(d) > 0.005:
            m["z"] = round(m["z"] + d, 4) + 0.0
            m["copy_of"] = {"level_id": base["id"], "shift_m": round(d, 3)}
    return {"marks": marks, "datum": datum, "conflicts": conflicts, "warnings": warnings}


def relative_zero(project_datum: Optional[dict]) -> float:
    """The printed relative value of building z 0 (26 Oct 2026): the section's ground-floor mark ``+0,50`` (real06:
    the ground floor 0.50 m over the project's ±0.00, the street) is building z 0, so a plan mark ``+0,50`` is z 0,
    ``±0,00`` z -0.50 and ``+3,50`` z +3.00. The section's datum carries it as ``relative`` (``sheets.heights``), or
    is itself a relative value (under ``ABSOLUTE_FROM_M``); 0.0 without one. Why: real06's section put the ground
    floor at z 0 while its plan's ``+0,50`` floor marks raised the kitchen 0.5 m, with its doors."""
    if not isinstance(project_datum, dict):
        return 0.0
    rel = project_datum.get("relative")
    if isinstance(rel, (int, float)) and not isinstance(rel, bool):
        return float(rel)
    v = project_datum.get("value")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and project_datum.get("method") == "vector" \
            and abs(float(v)) < LM.ABSOLUTE_FROM_M:
        return float(v)
    return 0.0


def resolve_datum(marks: list[dict], project_datum: Optional[dict], params: dict, conflicts: list,
                  warnings: list) -> Optional[dict]:
    """The absolute level of ±0.00: ``{"value", "sources": [mark ids / "section"], "evidence"}`` or None."""
    cands: list[tuple[float, str, list]] = []
    for m in marks:
        if m["relative"] and m.get("absolute") is not None:
            cands.append((round(m["absolute"] - m["value"], 3), m["id"], m["evidence"]))
            m["used_for"].append("datum")
    by_group: dict[str, list[dict]] = {}
    for m in marks:
        if m.get("group"):
            by_group.setdefault(m["group"], []).append(m)
    for grp, ms in sorted(by_group.items()):
        rel = [m for m in ms if m["relative"] and m.get("absolute") is None]
        ab = [m for m in ms if not m["relative"]]
        # 19 Nov 2026 (merge with the building-sense branch: real03's typical floor counted three storeys, each copy
        # reading the plan's '+0.00' / '93.20' block again, and the pair was lost): one block read on several copies of
        # one plan is still one pair (every relative mark of the group one value, every absolute one value)
        if len(rel) > 1 and len({m["value"] for m in rel}) == 1 and len(ab) >= 1 and len({m["value"] for m in ab}) == 1:
            rel, ab = rel[:1], ab[:1]
        if len(rel) == 1 and len(ab) == 1:
            cands.append((round(ab[0]["value"] - rel[0]["value"], 3), f"{rel[0]['id']}+{ab[0]['id']}",
                          rel[0]["evidence"] + ab[0]["evidence"]))
            rel[0]["absolute"] = ab[0]["value"]
            for m in (rel[0], ab[0]):
                m["used_for"].append("datum")
            ab[0]["pair_of"] = rel[0]["id"]
    sec = None
    if isinstance(project_datum, dict) and project_datum.get("value") is not None \
            and float(project_datum["value"]) >= LM.ABSOLUTE_FROM_M:
        sec = (round(float(project_datum["value"]), 3), "section", list(project_datum.get("evidence") or []))
        cands.append(sec)
    if not cands:
        return None
    counts: dict[float, int] = {}
    for v, _src, _ev in cands:
        counts[v] = counts.get(v, 0) + 1
    best = max(counts, key=lambda v: (counts[v], sec is not None and abs(v - sec[0]) < 1e-9, -v))
    tol = float(params.get("mark_tol", 0.02))
    others = [c for c in cands if abs(c[0] - best) > tol]
    if others:
        conflicts.append({"kind": "level_mark_mismatch", "element_ids": [c[1] for c in cands],
                          "description": "the datum (±0.00 in absolute metres) reads "
                                         + ", ".join(f"{v:.2f} ({src})" for v, src, _ in cands),
                          "resolution": f"{best:.2f} used: the most frequent (DWG > vector PDF > scan; the section "
                                        f"on a tie)"})
    used = [c for c in cands if abs(c[0] - best) <= tol]
    return {"value": best, "sources": [c[1] for c in used], "evidence": [e for c in used for e in c[2]][:4]}


# --------------------------------------------------------------------------
# Kind by position
# --------------------------------------------------------------------------

def _outside_doors(building: dict, level_id: str, rooms: list, outline) -> list[dict]:
    from wenart.levels import model as LMOD

    out = []
    for o in building.get("openings") or []:
        if o.get("level_id") != level_id or o.get("type") != "door":
            continue
        s = LMOD.opening_sides(building, o, rooms, outline)
        if s is None or sum(s["outside"]) != 1:
            continue
        k = 0 if s["outside"][0] else 1
        n = s["normal"]
        out_n = (n[0], n[1]) if k == 0 else (-n[0], -n[1])
        face = (s["centre"][0] + out_n[0] * s["half_t"], s["centre"][1] + out_n[1] * s["half_t"])
        out.append({"id": o["id"], "face": face, "outward": out_n, "width": float(o.get("width") or 0.9)})
    return out


TITLE_MARK_RE = re.compile(r"\d\s*KOTU?\b", re.IGNORECASE)   # '+ 3,50 kotu': a plan's or a table's floor heading
OUTDOOR_LABEL_REACH_M = 1.0       # R01 d: a mark this close to an outdoor space's label is that space's floor ...
RAISED_SPACE_KINDS = ("terrace", "balcony", "loggia", "deck", "veranda")   # ... of these kinds (``outdoor.space_kind``)
RAISED_FLOOR_TOL_M = 0.20         # 27 Nov 2026 (audit H5): ... when it stands at most this (a step) under its storey's floor


def outdoor_area_at(building: dict, level_id: Optional[str], p, kinds: Optional[Sequence[str]] = RAISED_SPACE_KINDS) -> Optional[dict]:
    """26 Nov 2026 (R01 d): the labelled outdoor space (``site.areas`` whose label names one of ``RAISED_SPACE_KINDS``,
    ``outdoor.space_kind``: a terrace, a balcony, a loggia, a deck, a veranda) of ``level_id`` whose drawn or inferred
    outline holds ``p``, or, for a space without an outline, whose label stands within ``OUTDOOR_LABEL_REACH_M`` of it
    (a garden mark beside a terrace's outline stays the ground's; a mark under an entrance canopy, in a courtyard or a
    patio is the ground there, on the ground floor's plan); None (pure). 13 Dec 2026 (round S5): ``kinds`` None takes the
    label of any outdoor space (a canopy too): the levels model asks it for the marks on plans above the street storey."""
    from wenart.levels import outdoor as OD

    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    best = None
    for a in site.get("areas") or []:
        kind = OD.space_kind(a.get("label")) if isinstance(a, dict) else None
        if kind is None or (kinds is not None and kind.get("kind") not in kinds) or \
                a.get("level_id") not in (None, level_id):
            continue
        poly = a.get("polygon") or (a.get("outline_inferred") or {}).get("polygon")
        if poly and len(poly) >= 3:
            if G.point_in_polygon(tuple(p), poly):
                return a
            continue
        anchor = a.get("anchor")
        if anchor and G.distance(tuple(p), tuple(anchor[:2])) <= OUTDOOR_LABEL_REACH_M:
            d = G.distance(tuple(p), tuple(anchor[:2]))
            if best is None or d < best[0]:
                best = (d, a)
    return best[1] if best else None


def classify(marks: list[dict], building: dict, params: dict) -> list[str]:
    """Set ``kind``, ``room_id`` and ``side`` of every mark (mutated; module docstring). Returns warnings."""
    from wenart.blender import site as S
    from wenart.levels import model as LMOD

    warnings = []
    cache: dict = {}
    north, src = S.north_deg(building)
    known = not src.startswith("assumed")
    gl = LMOD.ground_level(building)
    upper = set()                                # 19 Nov 2026 (OA3-08): the storeys above the ground floor
    if gl is not None:
        for lv in building.get("levels") or []:
            o, go = lv.get("order"), gl.get("order")
            if isinstance(o, (int, float)) and isinstance(go, (int, float)):
                if o > go:
                    upper.add(lv["id"])
            elif lv.get("elevation") is not None and gl.get("elevation") is not None \
                    and float(lv["elevation"]) > float(gl["elevation"]) + 1.0:
                upper.add(lv["id"])
    for m in marks:
        if m.get("kind") is not None:            # set by the section, or by an agent edit (set_mark_kind)
            continue
        hint = m.get("kind_hint")
        lid = m.get("level_id") or (gl or {}).get("id")
        m["level_id"] = lid
        if m.get("note") or m.get("point") is None:
            m["kind"] = hint or "unknown"
            if m["kind"] == "unknown":
                warnings.append(f"{m['id']}: mark {m['raw']!r} without a position or keyword: kind unknown")
            continue
        if m.get("site_plan"):                   # 11 Oct 2026 (real04): a site plan's spot height is the ground
            m["kind"] = hint if hint in ("ground_natural", "ground_finished", "slope_top") else "ground_finished"
            continue
        if lid not in cache:
            rooms = [r for r in building.get("rooms") or [] if r.get("level_id") == lid]
            outline = LMOD.level_outline(building, lid) if lid else []
            cache[lid] = (rooms, outline, _outside_doors(building, lid, rooms, outline) if lid else [])
        rooms, outline, doors = cache[lid]
        p = tuple(m["point"])
        room = next((r for r in rooms if len(r.get("polygon") or []) >= 3 and G.point_in_polygon(p, r["polygon"])),
                    None)
        inside = len(outline) >= 3 and G.point_in_polygon(p, outline)
        if room is None and inside:
            near = [(LMOD._dist_to_polygon(p, r["polygon"]), r["id"], r) for r in rooms if len(r.get("polygon") or [])
                    >= 3]
            near = [x for x in near if x[0] <= 0.5]
            room = min(near, key=lambda x: (x[0], x[1]))[2] if near else None
        if room is not None:
            m["room_id"] = room["id"]
            m["kind"] = hint if hint in ("plinth", "slab_top", "entrance", "datum") else "floor"
            continue
        if inside or len(outline) < 3:
            m["kind"] = hint or "unknown"
            if m["kind"] == "unknown":
                warnings.append(f"{m['id']}: mark {m['raw']!r} inside the outline but in no room: kind unknown")
            continue
        cx = sum(q[0] for q in outline) / len(outline)
        cy = sum(q[1] for q in outline) / len(outline)
        d = (p[0] - cx, p[1] - cy)
        n = (d[0] ** 2 + d[1] ** 2) ** 0.5 or 1.0
        m["side"] = S.side_of((d[0] / n, d[1] / n), north, known)
        reach = float(params["door_mark_reach"])
        door = min(((G.distance(p, dd["face"]), dd["id"], dd) for dd in doors
                    if G.distance(p, dd["face"]) <= reach + dd["width"] / 2.0), default=None,
                   key=lambda x: (x[0], x[1]))
        dist = LMOD._dist_to_polygon(p, outline)
        area = outdoor_area_at(building, lid, p) if hint not in ("ground_natural", "ground_finished", "slope_top",
                                                                    "plinth", "entrance") else None
        if door is not None and hint not in ("ground_natural", "slope_top", "plinth"):
            m["kind"] = "entrance" if hint == "entrance" else "threshold"
            m["door_id"] = door[2]["id"]
        elif hint not in ("ground_natural", "ground_finished", "slope_top") and (
                lid in upper or TITLE_MARK_RE.search(str(m.get("raw") or ""))):
            # 19 Nov 2026 (review A3, OA3-08: real14's terrain was a TIN at +15 to +21 m from the '+ 3,50 kotu' heads
            # of the sheets' finish tables and the roof terrace's marks): outside the outline of a storey above the
            # ground floor a mark is a terrace's, a roof's or a title's, and a '+N,NN KOTU' heading names its storey's
            # floor: never ground (the ground floor's and a basement's plans, a site plan or a section give ground: a
            # basement on a sloping site prints the garden's ground beside it, real11)
            m["kind"] = "unknown"
            why = ("a title's or a table's floor elevation" if TITLE_MARK_RE.search(str(m.get("raw") or ""))
                   else f"outside the outline of {lid}, a storey above the ground floor ({(gl or {}).get('id')})")
            warnings.append(f"{m['id']}: mark {m['raw']!r} {why}: never a ground mark, not used")
        elif dist > float(params["ground_reach"]):
            m["kind"] = "unknown"
            warnings.append(f"{m['id']}: mark {m['raw']!r} {dist:.1f} m from the building: another drawing on the "
                            f"sheet, not used")
        elif area is not None:
            # 26 Nov 2026 (R01 d; real15: three '+0.50' marks written in the TERAS outlines were read as the ground, the
            # terrain rose to the floor and the terraces sank into it): a mark inside a labelled outdoor space's face,
            # or within ``OUTDOOR_LABEL_REACH_M`` of its label, is that space's floor (``outdoor.outdoor_spaces``),
            # never the ground. 27 Nov 2026 (audit H5: a garden terrace 'BAHÇE TERASI' prints the garden level, its
            # marks the only ground evidence): only when it stands at its storey's floor, above it or a step under it
            # (``RAISED_FLOOR_TOL_M``: a threshold onto the space); a mark clearly under the floor is the ground there and
            # the space's floor too; the role is said in a warning either way
            m["outdoor_area"] = {"label": area.get("label"), "anchor": area.get("anchor"), "id": area.get("id")}
            floor = next((float(lv["elevation"]) for lv in building.get("levels") or []
                          if lv.get("id") == lid and lv.get("elevation") is not None), None)
            z = m.get("z")
            if z is None or floor is None or float(z) >= floor - RAISED_FLOOR_TOL_M:
                m["kind"] = "floor"
                warnings.append(f"{m['id']}: mark {m['raw']!r} in the outdoor space '{area.get('label')}': its floor, "
                                f"not the ground (R01 d)")
            else:
                m["kind"] = hint if hint in ("ground_natural", "ground_finished", "slope_top") else "ground_finished"
                warnings.append(f"{m['id']}: mark {m['raw']!r} in the outdoor space '{area.get('label')}' stands "
                                f"{floor - float(z):.2f} m under the floor of {lid}: the ground there and the space's "
                                f"floor (R01 d)")
        else:
            m["kind"] = hint if hint in ("ground_natural", "ground_finished", "slope_top", "plinth", "entrance") \
                else "ground_finished"
    return warnings


# --------------------------------------------------------------------------
# Symbols and drawn ramps
# --------------------------------------------------------------------------

def _piece_path(piece: dict) -> Optional[str]:
    ents = [e.strip() for ev in (piece.get("evidence") or [])[:1] for e in str(ev.get("entity") or "").split(",")]
    paths = {insert_path(e) for e in ents if e}
    paths.discard(None)
    return paths.pop() if len(paths) == 1 else None


def mark_symbols(building: dict, marks: list[dict]) -> list[dict]:
    """``[{"piece_id", "symbol", "mark_ids"}]``: the drawn pieces that are level-mark symbols (module docstring);
    pure (the caller moves them)."""
    out = []
    for f in building.get("furniture") or []:
        if f.get("source") != "from_documents" or ST.structure_type(f) in ("stair", "kitchen_counter"):
            continue
        fp = f.get("footprint") or {}
        if not fp.get("center") or not fp.get("size"):
            continue
        path = _piece_path(f)
        poly = G.rotated_rectangle(fp["center"], fp["size"], float(fp.get("rotation_deg") or 0.0))
        grown = G.rotated_rectangle(fp["center"], (float(fp["size"][0]) + 0.1, float(fp["size"][1]) + 0.1),
                                    float(fp.get("rotation_deg") or 0.0))
        near = G.rotated_rectangle(fp["center"], (float(fp["size"][0]) + 1.0, float(fp["size"][1]) + 1.0),
                                   float(fp.get("rotation_deg") or 0.0))
        side = max(float(fp["size"][0]), float(fp["size"][1]))
        small = side <= SYMBOL_MAX_SIDE_M and float(fp["size"][0]) * float(fp["size"][1]) <= SYMBOL_MAX_AREA_M2 \
            and f.get("type") in SYMBOL_TYPES
        hit = []
        for m in marks:
            if m.get("placement") != "spot" or m.get("point") is None:
                continue
            p = tuple(m["point"])
            # the same block reference (its strokes and the mark text), the text beside the symbol, the symbol
            # never larger than 2 m (a whole flat is one block reference too)
            same = path is not None and m.get("group") == path and side <= 2.0 and G.point_in_polygon(p, near)
            if same or (small and G.point_in_polygon(p, grown)):
                hit.append(m)
        if not hit:
            continue
        why = ("the block reference holds the level mark" if path and any(m.get("group") for m in hit)
               else "a small drawn piece around a level mark text")
        reason = (f"a level-mark symbol, not furniture ({why}: {', '.join(repr(m['raw']) for m in hit)}); drawn as "
                  f"{f.get('type')} {float(fp['size'][0]):.2f} x {float(fp['size'][1]):.2f} m")
        sym = {"id": f"sym_{f['id']}", "kind": "level_mark", "level_id": f.get("level_id"), "room_id": f.get("room_id"),
               "footprint": {"center": list(fp["center"]), "size": list(fp["size"]),
                             "rotation_deg": float(fp.get("rotation_deg") or 0.0)},
               "former_piece_id": f["id"], "reason": reason, "crop": None,
               "evidence": [dict(e) for e in (f.get("evidence") or [])[:1]] + [dict(e) for m in hit
                                                                                for e in m["evidence"][:1]],
               "mark_ids": [m["id"] for m in hit]}
        out.append({"piece_id": f["id"], "symbol": sym, "mark_ids": sym["mark_ids"], "polygon": poly})
    return out


def ramp_outlines(strokes: Sequence, outline=None) -> list[dict]:
    """12 Nov 2026 (round-2 review, A2-FC9): the drawn ramp symbols of a page (page metres, pure): an outline (two side
    lines and a far edge; the near edge is the door's line and may be missing) with two lines from its far corners
    meeting at the middle of its near edge, whatever its layer or text. ``outline``: the building's outline (shapely);
    when given, only symbols outside it with their apex within ``RAMP_APEX_REACH_M`` of its edge are kept (a ramp up to
    a door). ``[{"polygon": [far1, far2, near2, near1], "apex", "length", "width", "entities", "layer"}]``."""
    import math

    segs = []
    for st in strokes or ():
        if getattr(st, "arc", None) or getattr(st, "source", "vector") != "vector":
            continue
        pts = [tuple(map(float, p)) for p in st.pts or ()]
        if getattr(st, "closed", False) and len(pts) >= 3:
            pts = pts + [pts[0]]
        for a, b in zip(pts, pts[1:]):
            if 0.5 <= math.dist(a, b) <= 1.2 * RAMP_LEN_M[1] + RAMP_WIDTH_M[1]:
                segs.append((a, b, st.id, getattr(st, "layer", None)))
    if outline is not None and not outline.is_empty and segs:
        import numpy as np
        import shapely

        # one vectorised pass (a drawing holds tens of thousands of segments): near the outline, not inside it
        a = np.array([s[0] for s in segs], dtype=float)
        mid = (a + np.array([s[1] for s in segs], dtype=float)) / 2.0
        near = shapely.distance(outline.boundary, shapely.points(a)) <= RAMP_LEN_M[1] + RAMP_WIDTH_M[1]
        inside = shapely.contains_xy(outline, mid[:, 0], mid[:, 1])
        segs = [s for s, n, i in zip(segs, near, inside) if n and not i]
    cell = RAMP_END_TOL_M
    grid: dict = {}
    for k, (a, b, _, _) in enumerate(segs):
        for e, p in ((0, a), (1, b)):
            grid.setdefault((round(p[0] / cell), round(p[1] / cell)), []).append((k, e))

    def ends_at(p) -> list:
        gx, gy = round(p[0] / cell), round(p[1] / cell)
        return [(k, e) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k, e in grid.get((gx + dx, gy + dy), ())
                if math.dist(segs[k][e], p) <= RAMP_END_TOL_M]

    def joined(p, q, tol) -> Optional[int]:
        for k, e in ends_at(p):
            if math.dist(segs[k][1 - e], q) <= tol:
                return k
        return None

    out: list[dict] = []
    seen: set = set()
    for key, here in grid.items():
        if not 2 <= len(here) <= RAMP_APEX_MAX_ENDS:
            continue
        for i in range(len(here)):
            for j in range(i + 1, len(here)):
                (k1, e1), (k2, e2) = here[i], here[j]
                if k1 == k2:
                    continue
                apex = segs[k1][e1]
                if math.dist(apex, segs[k2][e2]) > RAMP_END_TOL_M:
                    continue
                p1, p2 = segs[k1][1 - e1], segs[k2][1 - e2]
                l1, l2 = math.dist(apex, p1), math.dist(apex, p2)
                width = math.dist(p1, p2)
                if abs(l1 - l2) > RAMP_SIDE_TOL * max(l1, l2) or not RAMP_WIDTH_M[0] <= width <= RAMP_WIDTH_M[1]:
                    continue
                ux, uy = (p2[0] - p1[0]) / width, (p2[1] - p1[1]) / width
                t = (apex[0] - p1[0]) * ux + (apex[1] - p1[1]) * uy
                foot = (p1[0] + ux * t, p1[1] + uy * t)
                length = math.dist(apex, foot)
                if abs(t - width / 2.0) > RAMP_SIDE_TOL * width or not RAMP_LEN_M[0] <= length <= RAMP_LEN_M[1]:
                    continue
                base = joined(p1, p2, RAMP_END_TOL_M * 2)
                if base is None:
                    continue
                vx, vy = apex[0] - foot[0], apex[1] - foot[1]
                q1, q2 = (p1[0] + vx, p1[1] + vy), (p2[0] + vx, p2[1] + vy)
                sides = []
                for p, q in ((p1, q1), (p2, q2)):
                    best = None
                    for k, e in ends_at(p):
                        r = segs[k][1 - e]
                        run = (r[0] - p[0]) * vx / length + (r[1] - p[1]) * vy / length
                        off = abs((r[0] - p[0]) * ux + (r[1] - p[1]) * uy)
                        if run >= RAMP_SIDE_MIN * length and run <= length + 0.3 and off <= 0.05 * length:
                            best = k
                    sides.append(best)
                if None in sides:
                    continue
                poly = [p1, p2, q2, q1]
                if outline is not None and not outline.is_empty:
                    from shapely.geometry import Point, Polygon

                    if outline.boundary.distance(Point(apex)) > RAMP_APEX_REACH_M or \
                            outline.contains(Polygon(poly).centroid):
                        continue
                sig = (round(apex[0], 1), round(apex[1], 1), round(length, 1), round(width, 1))
                if sig in seen:
                    continue
                seen.add(sig)
                ids = sorted({segs[k][2] for k in (k1, k2, base, *sides)})
                out.append({"polygon": [[round(x, 4), round(y, 4)] for x, y in poly],
                            "apex": [round(apex[0], 4), round(apex[1], 4)], "length": round(length, 4),
                            "width": round(width, 4), "entities": ids, "layer": segs[k1][3]})
    return out


def drawn_ramps(texts: Sequence[dict], building: dict, params: dict, outlines: Sequence[dict] = ()) -> list[dict]:
    """``[{"door_id", "text", "point", "evidence"}]``: ``RAMPA`` / ``RAMP`` texts outside the building within
    ``door_ground_reach`` of an outside door (the nearest). 12 Nov 2026 (round-2 review, A2-FC9): ``outlines``, the
    pages' drawn ramp symbols (``ramp_outlines`` in the building frame, each with its ``level_id`` and ``file``): one
    whose apex lies on an outside door's face (within ``RAMP_APEX_REACH_M``, inside the door's width) is that door's
    drawn ramp, with its ``polygon``, ``length``, ``width`` and ``apex`` (``source`` "outline"); a RAMPA text's door that
    has one gets its outline too."""
    from wenart.levels import model as LMOD

    out = []
    cache: dict = {}
    for t in texts:
        if t.get("point") is None or not RAMP_RE.search(B.fold_ascii(t.get("text") or "").upper()):
            continue
        lid = t.get("level_id")
        if lid not in cache:
            rooms = [r for r in building.get("rooms") or [] if r.get("level_id") == lid]
            outline = LMOD.level_outline(building, lid) if lid else []
            cache[lid] = (outline, _outside_doors(building, lid, rooms, outline))
        outline, doors = cache[lid]
        p = tuple(t["point"])
        if len(outline) >= 3 and G.point_in_polygon(p, outline):
            continue
        near = [(G.distance(p, d["face"]), d["id"]) for d in doors
                if G.distance(p, d["face"]) <= float(params["door_ground_reach"])]
        if near:
            out.append({"door_id": min(near)[1], "text": t.get("text"), "point": [round(p[0], 4), round(p[1], 4)],
                        "evidence": [dict(t.get("evidence") or {"file": "", "method": "vector", "confidence": 1.0})]})
    for r in outlines or ():
        lid = r.get("level_id")
        if lid not in cache:
            rooms = [x for x in building.get("rooms") or [] if x.get("level_id") == lid]
            outline = LMOD.level_outline(building, lid) if lid else []
            cache[lid] = (outline, _outside_doors(building, lid, rooms, outline))
        apex = tuple(r["apex"])
        best = None
        for d in cache[lid][1]:
            n = d["outward"]
            dx, dy = apex[0] - d["face"][0], apex[1] - d["face"][1]
            across, along = abs(dx * n[0] + dy * n[1]), abs(-dx * n[1] + dy * n[0])
            if across <= RAMP_APEX_REACH_M and along <= d["width"] / 2.0 and (best is None or along < best[0]):
                best = (along, d["id"])
        if best is None:
            continue
        rec = {"polygon": r["polygon"], "length": r["length"], "width": r["width"], "apex": list(apex),
               "source": "outline", "layer": r.get("layer"),
               "outline_evidence": [{"file": r.get("file") or "", "method": "vector", "confidence": 1.0,
                                     "entity": ",".join(r.get("entities") or [])[:200]}]}
        have = next((x for x in out if x["door_id"] == best[1]), None)
        if have is not None:
            if "polygon" not in have:
                have.update(rec)
            continue
        out.append({"door_id": best[1], "text": None, "point": list(apex), "evidence": rec["outline_evidence"],
                    **rec})
    return out
