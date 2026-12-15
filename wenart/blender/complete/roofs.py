"""F1 item 3: a roof over the top storey where none is read (switch ``f1_roof_cover``, lesson UL721).

A building of several storeys that shows no roof (no roof drawn, none in a section or on a site plan: ``roof: null``) is
completed with the roof of the region's convention over its top storey (round S8, 14 Dec 2026, ``default_roof``: a pitched
hipped tile roof at the region's pitch, 30 % and an eaves overhang of 0.5 m for the convention of the drawing's language table `tr`, ``roof_default_by_region``
of ``defaults.yaml``; a flat roof only when the top plan is a terrace with a parapet, a parapet line is drawn on it or the
brief says ``roof_default: flat``; never a silent flat lid), its height, outline and thickness assumed by ``roof.derive``,
labelled ``inferred`` with the rule and the reason, listed in ``building["completions"]`` and in the self-check (before this
round the build only warned "roof: null", and F1 built a flat lid). A roof that is read keeps what is read (drawn planes, type, heights); when its
stored outline leaves rooms of the top storey outside it (a room of an inhabited type with at least ``roof_room_min_m2`` of
its floor farther than ``roof_tol_m`` outside), the outline grows to the union of the outline and those rooms (not their
convex hull: an L-shaped storey gets no roof over the notch of its terrace; a room that touches nothing of the outline within
``roof_tol_m`` stays outside and is named in the record) (``outline_before`` and ``completed_by`` kept on the roof record; the drawn planes are never changed). A roof without a stored
outline is derived from the top storey's walls and covers its rooms by construction. Pure (shapely); no AI; no project name."""
from __future__ import annotations

import copy
import math
from typing import Optional

from shapely.geometry import Polygon
from shapely.ops import unary_union

from wenart.blender import complete as C

RULE = "f1_roof_cover"

# A copy of the ``roof:`` block of wenart/defaults.yaml that the default roof reads (a test pins it): the code runs where
# PyYAML is missing (Blender).
ROOF_BUILTIN = {
    "roof_default_by_region": {
        "tr": {"type": "hip", "pitch_pct": 30.0, "overhang_m": 0.5, "covering": "clay_tiles"},
        "default": {"type": "hip", "pitch_pct": 30.0, "overhang_m": 0.5, "covering": "concrete_tiles"},
    },
    "roof_default_parapet_share": 0.5,   # a top storey whose parapet walls make at least this share of its outer walls' length has a flat roof
    "roof_parapet_height_max_m": 1.5,    # ... a wall flagged parapet counts at this height or less (a taller wall is a wall, not a parapet)
    "roof_default_parapet_m": 0.9,       # a flat default roof is built with a parapet this high (inferred) where no drawn parapet or block rim gives its height
    "roof_default_max_storeys": 4,       # the hipped default is for buildings of at most this many storeys above the ground; a taller one is flat with a parapet
    "language_word_min": 2,              # a language is the drawing's when this many of its room words are in the labels
}


from wenart.sheets.roof_hint import DECISION_ORDER  # noqa: E402 - the one list of the decision's steps (exterior.vault_decision reads it too)


def _slope_range() -> tuple[float, float]:
    from wenart.sheets import titles as T

    return T.SLOPE_PCT_PLAUSIBLE


def _poly(points) -> Optional[Polygon]:
    try:
        p = Polygon([(float(x), float(y)) for x, y, *_ in points])
    except (TypeError, ValueError):
        return None
    if len(p.exterior.coords) < 4:
        return None
    return p if p.is_valid else p.buffer(0)


def top_level(building: dict) -> Optional[dict]:
    levels = [lv for lv in building.get("levels") or [] if lv.get("id")]
    return max(levels, key=lambda lv: float(lv.get("elevation") or 0.0)) if levels else None


def off_rooms(vb: dict, roof: dict, p: dict) -> list:
    """``[(room id, m2 off)]``: rooms of the roof's storey of an inhabited type with floor beyond the stored outline."""
    from wenart.blender import outdoor as OD

    out_poly = _poly(roof.get("outline") or [])
    if out_poly is None:
        return []
    lid = roof.get("over_level_id")
    no_types = {str(t) for t in p["slab_no_types"]}
    tol = float(p["roof_tol_m"])
    rows = []
    for r in vb.get("rooms") or []:
        if r.get("level_id") != lid or str(r.get("room_type") or "").lower() in no_types or OD.open_air_room(r):
            continue
        rp = _poly(r.get("polygon") or [])
        if rp is None:
            continue
        off = rp.difference(out_poly.buffer(tol)).area
        if off >= float(p["roof_room_min_m2"]):
            rows.append((r["id"], round(off, 3)))
    return rows


def roof_params() -> dict:
    """``ROOF_BUILTIN`` over the ``roof:`` block of ``defaults.yaml`` where PyYAML and the file are there."""
    out = copy.deepcopy(ROOF_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        block = (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("roof") or {}
        for key in ROOF_BUILTIN:
            if key in block:
                out[key] = copy.deepcopy(block[key])
    except (ImportError, OSError):
        pass
    return out


def region_of(building: dict, p: Optional[dict] = None) -> tuple[str, list]:
    """``(region code, evidence words)`` of the drawing: a language whose room words (``blender.site.LANGUAGE_WORDS``) at
    least ``language_word_min`` of the room and site labels hold, else ``default`` (pure; the convention's key)."""
    try:
        from wenart.blender import site as SITE
    except Exception:  # noqa: BLE001 - no language table: the default convention
        return "default", []
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    texts = [str(r.get("label_raw") or r.get("label") or "") for r in building.get("rooms") or [] if isinstance(r, dict)]
    texts += [str(a.get("label_raw") or a.get("label") or "") for a in site.get("areas") or [] if isinstance(a, dict)]
    blob = SITE._plain(" ".join(texts))
    conventions = (p or roof_params())["roof_default_by_region"]
    for lang, words in SITE.LANGUAGE_WORDS.items():
        if lang not in conventions:
            continue                                            # a language with no convention of its own (data for the roof words only)
        hits = SITE._words_in(blob, words)
        if len(hits) >= int((p or roof_params())["language_word_min"]):
            return lang, sorted(set(hits))[:6]
    return "default", []


def _wall_len(w: dict) -> float:
    try:
        return math.dist([float(v) for v in w["start"][:2]], [float(v) for v in w["end"][:2]])
    except (KeyError, TypeError, ValueError):
        return 0.0


def parapet_evidence(vb: dict, top: dict, p: Optional[dict] = None) -> dict:
    """The parapet evidence of the top storey (round S8 review S2; pure): the walls flagged ``parapet`` at ``roof_parapet_height_max_m``
    or less, their length against the length of the storey's outer walls: ``{"walls", "length_m", "perimeter_m", "share",
    "threshold", "decides"}``; ``decides`` when the share reaches ``roof_default_parapet_share``. A few stubs of a balcony are
    listed and never decide: the same drawing gives the same roof whichever reading finds them."""
    p = p or roof_params()
    walls = [w for w in vb.get("walls") or [] if w.get("level_id") == top["id"]]
    outer = [w for w in walls if w.get("exterior")] or walls
    perimeter = sum(_wall_len(w) for w in outer)
    top_h = float(p["roof_parapet_height_max_m"])
    para = [w for w in walls if w.get("parapet") and (w.get("height") is None or float(w["height"]) <= top_h + 1e-9)]
    length = sum(_wall_len(w) for w in para)
    share = length / perimeter if perimeter > 1e-9 else 0.0
    thr = float(p["roof_default_parapet_share"])
    return {"walls": [w["id"] for w in para][:12], "count": len(para), "length_m": round(length, 3),
            "perimeter_m": round(perimeter, 3), "share": round(share, 3), "threshold": thr, "height_max_m": top_h,
            "decides": bool(para) and share >= thr - 1e-9}


def flat_parapet(vb: dict, top: Optional[dict], blocks: dict, chosen: str, p: Optional[dict] = None) -> Optional[dict]:
    """The parapet of a flat default roof (round S8 pass 2, S5; pure): ``{"value", "method": "inferred", "confidence", "evidence",
    "note"}`` or None when the top storey draws its own parapet (parapet walls that make ``roof_default_parapet_share`` of its outer
    walls, or a roof terrace floor: they are walls of the build; a few stubs of a balcony are no parapet round the roof). The height is the rim the unused section and elevation views draw above the last storey line when it is no
    taller than ``roof_parapet_height_max_m``, else ``roof_default_parapet_m``; both inferred, the reason said."""
    p = p or roof_params()
    if top is not None and (top.get("roof_terrace") or chosen == "terrace_plan" or parapet_evidence(vb, top, p)["decides"]):
        return None
    par = blocks.get("parapet") if isinstance(blocks.get("parapet"), dict) else None
    hs = blocks.get("housing") if isinstance(blocks.get("housing"), dict) else None
    drawn = par.get("height_m") if par else None
    hmax = float(p["roof_parapet_height_max_m"])
    if drawn is not None and 0.0 < float(drawn) <= hmax:
        h, why = round(float(drawn), 3), (f"the unused section and elevation views draw a rim of {float(drawn):.2f} m over the last storey "
                                          f"line ({blocks.get('note')})")
        conf = float(blocks.get("confidence") or 0.4)
    else:
        h = float(p["roof_default_parapet_m"])
        why = (f"no parapet is drawn on the top storey; a flat roof gets a parapet of the default {h:g} m (roof_default_parapet_m)"
               + (f"; the views draw a housing of {hs['rim_m']:.2f} m over the last storey line (taller than a parapet, {hmax:g} m), "
                  f"listed, no parapet" if hs and hs.get("rim_m") else ""))
        conf = 0.0
    return {"value": h, "method": "inferred", "confidence": conf, "evidence": [C.evidence(RULE, why)], "note": why}


def storeys_above_ground(vb: dict) -> int:
    """The number of storeys of the building from the ground up (levels of order 0 or more that stand on their own; pure)."""
    return len([lv for lv in vb.get("levels") or [] if not lv.get("base_level_id") and (lv.get("order") is None or lv.get("order") >= 0)])


def terrace_top(vb: dict, top: dict, p: Optional[dict] = None) -> Optional[str]:
    """Why the top plan keeps a flat roof: it is a roof terrace floor (its title says so) or its parapet walls make
    ``roof_default_parapet_share`` of the storey's outer walls (``parapet_evidence``); None when it is a storey plan (pure)."""
    if top.get("roof_terrace"):
        return f"the top plan {top['id']} is a roof terrace floor ({top.get('label') or 'its title'})"
    ev = parapet_evidence(vb, top, p)
    if ev["decides"]:
        return (f"the top storey {top['id']} draws a parapet ({ev['count']} wall(s), e.g. {ev['walls'][0]}: {ev['length_m']:.1f} m of "
                f"{ev['perimeter_m']:.1f} m of outer walls, {round(100 * ev['share'])} % at least {round(100 * ev['threshold'])} %)")
    return None


def default_roof(vb: dict, brief_value: str = "auto", p: Optional[dict] = None) -> dict:
    """The roof of a building whose drawings show none (round S8; pure): the region's convention by building type
    (``roof_default_by_region``): a hipped tile roof at the region's pitch over every storey plan that is not a terrace
    (``inferred``, its reason in ``inference``); a flat roof (``R.flat_roof``, ``inferred``) when the brief says ``flat``
    or the top plan is a terrace with a parapet (``terrace_top``); the brief's ``pitched`` forces the convention."""
    from wenart.blender import roof as R

    p = p or roof_params()
    top = top_level(vb)
    mode = str(brief_value or "auto")
    hint = vb.get("roof_hint") if isinstance(vb.get("roof_hint"), dict) else {}
    # a roof plan or a ridge mark drawn anywhere (roof_hint) is evidence of a pitched roof: it overrides the storey limit and the
    # unused block definitions (they are for the roof nothing says anything about); a terrace or a parapet that is drawn stays
    blocks = hint.get("blocks") if isinstance(hint.get("blocks"), dict) else {}
    drawn_pitched = (bool(hint.get("roof_plan_words")) or blocks.get("kind") == "pitched") and mode != "flat"
    flat_why, chosen = None, "region_default"
    if mode == "flat":
        flat_why, chosen = "the brief says roof_default: flat", "brief"
    elif mode != "pitched" and top is not None:
        flat_why = terrace_top(vb, top, p)
        if flat_why is not None:
            chosen = "terrace_plan" if top.get("roof_terrace") else "parapet_evidence"
    region, words = region_of(vb, p)
    storeys = storeys_above_ground(vb)
    if mode == "pitched":
        chosen = "brief"
    elif drawn_pitched and flat_why is None:
        chosen = "roof_words" if hint.get("roof_plan_words") else "block_definitions"
    if flat_why is None and mode != "pitched" and not drawn_pitched and top is not None and blocks.get("kind") == "flat":
        # round S8 (review S9a): the section and elevation block definitions no layout inserts are drawings of the building:
        # they draw a roof housing or a parapet and no slope, so the roof is flat (inferred, at their lower confidence)
        flat_why, chosen = f"{blocks.get('note')} (lower confidence than a placed sheet, {blocks.get('confidence')})", "block_definitions"
    if flat_why is None and mode != "pitched" and not drawn_pitched and top is not None \
            and storeys > int(p["roof_default_max_storeys"]):
        flat_why, chosen = (f"the building has {storeys} storeys above the ground, more than the {int(p['roof_default_max_storeys'])} of the "
                            f"hipped default (roof_default_max_storeys): a tall block gets a flat roof with a parapet"), "storey_limit"
    conv = dict(p["roof_default_by_region"].get(region) or p["roof_default_by_region"]["default"])
    seen = [x["region_id"] + ": " + "; ".join(t for ws in x["words"].values() for t in ws[:1]) for x in hint.get("regions") or []][:3]
    seen_text = (f"; roof words are drawn in {', '.join(seen)}" + ("" if hint.get("pitch_pct") else " (no slope text)")) if seen else ""
    drawn_pitch = hint.get("pitch_pct")
    if drawn_pitch is None and blocks.get("kind") == "pitched" and blocks.get("pitch_pct") is not None:
        drawn_pitch = blocks["pitch_pct"]           # the unused views' sloped lines or slope text (lower confidence, inferred)
    pitch_from_text = None
    lo, hi = _slope_range()
    if drawn_pitch is not None and lo <= float(drawn_pitch) <= hi:
        pitch_from_text = float(drawn_pitch)
        conv["pitch_pct"] = pitch_from_text
    if flat_why is not None or top is None or conv.get("type") == "flat":
        rec = R.flat_roof(vb)
        why = flat_why or "the region's convention is a flat roof"
        reason = (f"no roof geometry is read (no roof plan, section or elevation is read as geometry): a flat roof over the top "
                  f"storey {top['id'] if top else '?'} is completed, because {why}; its height, outline and thickness "
                  f"assumed{seen_text} ({RULE})")
        rec["inferred"] = True
        rec["inference"] = {"rule": RULE, "reason": reason, "region": region, "convention": "flat",
                            "parapet_evidence": parapet_evidence(vb, top, p) if top else None, "storeys": storeys}
        rec["decision"] = {"order": DECISION_ORDER, "chosen": chosen if flat_why else "region_default", "reason": reason}
        ph = flat_parapet(vb, top, blocks, chosen if flat_why else "region_default", p)
        if ph is not None:
            rec["parapet_height"] = ph
        rec["evidence"] = [C.evidence(RULE, reason)]
        return rec
    pitch_deg = round(math.degrees(math.atan(float(conv["pitch_pct"]) / 100.0)), 2)
    reason = (f"no roof geometry is read (no roof plan, section or elevation is read as geometry) and the top plan "
              f"{top['id']} is a storey plan, not a terrace"
              f"{'; a roof plan is read as words inside ' + ', '.join(hint.get('roof_plan_words') or []) + ' (a roof plan title or a ridge mark), not as geometry, so the roof is pitched whatever the number of storeys' if hint.get('roof_plan_words') and drawn_pitched else ''}{'; ' + str(blocks.get('note')) + ', so the roof is pitched whatever the number of storeys' if drawn_pitched and not hint.get('roof_plan_words') else ''}: the convention of the drawing's language ({region}), a "
              f"{conv['type']} {conv['covering'].replace('_', ' ')} roof at {conv['pitch_pct']:g} % ({pitch_deg:.1f} degrees"
              f"{(', the slope text ' + repr(hint.get('pitch_text')) if hint.get('pitch_pct') is not None else ', the slope of the unused views') if pitch_from_text is not None else ''}) with a "
              f"{conv['overhang_m']:g} m eaves overhang, is completed over it (inferred; the region is read from "
              f"{', '.join(words) if words else 'nothing: the default convention'}{seen_text}) ({RULE})")
    note = f"the {region} convention (roof_default_by_region)"
    value = lambda v, unit: {"value": v, "method": "assumed", "confidence": 0.0, "evidence": [C.evidence(RULE, reason)],
                             "note": f"{note}: {unit}"}
    pe = hint.get("pitch_evidence") or {}
    from_views = pitch_from_text is not None and hint.get("pitch_pct") is None
    pitch_value = {"value": pitch_deg, "method": "inferred" if from_views else "ocr", "confidence": 0.4 if from_views else 0.6,
                   "note": (f"the roof line of the unused section and elevation views: {conv['pitch_pct']:g} %" if from_views else
                            f"the drawing's slope text {hint.get('pitch_text')!r}: {conv['pitch_pct']:g} %"),
                   "evidence": [{"file": (vb.get("documents") or [{}])[0].get("file") or C.FILE, "method": "ocr", "confidence": 0.6,
                                 "entity": pe.get("entity"), "note": f"{pe.get('region_id')}: {pe.get('text')}"}]}
    rec = {"type": str(conv["type"]), "type_source": "assumed", "over_level_id": top["id"], "outline": None,
           "planes": [], "openings": [], "pitches_deg": [pitch_value if pitch_from_text is not None else value(pitch_deg, f"{conv['pitch_pct']:g} %")],
           "overhang": value(float(conv["overhang_m"]), "eaves overhang"), "covering": None,
           "covering_default": conv["covering"], "covering_source": "inferred", "inferred": True, "status": "assumed", "note": reason,
           "inference": {"rule": RULE, "reason": reason, "region": region, "convention": conv["type"],
                         "pitch_pct": float(conv["pitch_pct"]), "words": words,
                         "parapet_evidence": parapet_evidence(vb, top, p), "storeys": storeys},
           "decision": {"order": DECISION_ORDER, "chosen": chosen, "reason": reason},
           "assumed": [f"no roof evidence: the {region} convention ({conv['type']} roof, {conv['pitch_pct']:g} %, "
                       f"{conv['overhang_m']:g} m overhang, {conv['covering']}); height, outline and thickness assumed"],
           "evidence": [C.evidence(RULE, reason)]}
    for r in vb.get("rooms") or []:
        if r.get("level_id") == top["id"] and str(r.get("room_type") or "").lower() in ("terrace", "roof_terrace") \
                and len(r.get("polygon") or []) >= 3:
            rec["openings"].append({"id": f"ro_{len(rec['openings']) + 1:03d}", "kind": "terrace", "room_id": r["id"],
                                    "polygon": [[round(float(x), 4), round(float(y), 4)] for x, y, *_ in r["polygon"]],
                                    "parapet_height": {"value": None, "method": "assumed", "confidence": 0.0,
                                                       "evidence": [], "note": "not drawn"},
                                    "parapet_wall_ids": [], "source": "derived"})
    return rec


def complete(vb: dict, p: Optional[dict] = None) -> list:
    """Complete the roof of the build's building ``vb`` (in place; returns the new records)."""
    from wenart.blender import roof as R

    p = p or C.params()
    made = []
    levels = vb.get("levels") or []
    if len(levels) < 1:
        return made
    roof = vb.get("roof")
    if not isinstance(roof, dict):
        top = top_level(vb)
        from wenart import views as V

        mode = V.brief_value(vb, None, "roof_default")[0] or "auto"
        made_roof = default_roof(vb, mode if mode in ("auto", "flat", "pitched") else "auto", roof_params())
        vb["roof"] = made_roof
        measured = {"over_level_id": top["id"], "type": made_roof.get("type"), "region": made_roof["inference"].get("region")}
        if made_roof.get("type") == "flat":
            made.append(C.record(vb, RULE, "roof_flat", top["id"], ["roof"], made_roof["inference"]["reason"], measured))
        else:
            made.append(C.record(vb, RULE, "roof_default", top["id"], ["roof"], made_roof["inference"]["reason"], measured))
        return made
    rows = off_rooms(vb, roof, p)
    if rows:
        tol = float(p["roof_tol_m"])
        base = _poly(roof["outline"])
        rp = {rid: _poly(next(r for r in vb["rooms"] if r["id"] == rid)["polygon"]) for rid, _ in rows}
        # the union, its hairline gaps closed (a room that leaves a few cm to the outline): the outline stays one polygon
        merged = unary_union([q.buffer(tol / 2.0, join_style=2) for q in [base] + [q for q in rp.values() if q is not None]]).buffer(-tol / 2.0, join_style=2)
        parts = [g for g in ([merged] if merged.geom_type == "Polygon" else list(getattr(merged, "geoms", [])))
                 if g.geom_type == "Polygon" and g.area > 1e-6]
        keep = next((g for g in parts if g.intersects(base)), None)
        if keep is None:
            return made
        apart = [rid for rid, _ in rows if rp[rid] is None or rp[rid].intersection(keep).area < 0.5 * rp[rid].area]
        rows = [(rid, a) for rid, a in rows if rid not in apart]
        if not rows:
            return made
        roof = copy.deepcopy(roof)
        roof["outline_before"] = copy.deepcopy(roof["outline"])
        roof["outline"] = [[round(x, 3), round(y, 3)] for x, y in list(keep.exterior.coords)[:-1]]
        reason = (f"the roof's outline leaves {len(rows)} room(s) of {roof.get('over_level_id')} outside it "
                  f"({', '.join(r for r, _ in rows[:4])}{' ...' if len(rows) > 4 else ''}): it grows to the union of the outline "
                  f"and those rooms; the drawn planes stay ({RULE})"
                  + (f"; {', '.join(apart)} touch nothing of the outline and stay outside it" if apart else ""))
        roof["completed_by"] = {"rule": RULE, "reason": reason, "rooms": [r for r, _ in rows]}
        vb["roof"] = roof
        made.append(C.record(vb, RULE, "roof_outline", roof.get("over_level_id"), ["roof"] + [r for r, _ in rows], reason,
                             {"rooms": dict(rows), "left_apart": apart}))
    return made
