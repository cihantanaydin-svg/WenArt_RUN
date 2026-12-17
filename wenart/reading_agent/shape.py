"""The drawn elevation in the reasoning reader (round S13, 17 Dec 2026: "focus on structure shape ... use of AI models").

What: the instrument and the checks of the ``elevation_feature`` kind. The rule reader (``wenart.sheets.elevation_shape``) is the draft:
it reads every section and elevation view of a project and gives each line, band and roof an id (``es_<region>_<side>_storey_003``,
``_ground_001``, ``_roof_001``, ``_parapet_001``, ``_balcony_001``, ``_sil_003``, ``_band_001``). The reader (a model in a Claude Code
session) points at those ids, or at a pixel box on a view's picture, and names the feature and the level; code measures the proposal
against the drawing's lines and level marks (``locate``, ``verify``) and ``apply`` (``wenart.ingest.agent_reading``) pins the storey heights
and records what the build cannot yet make as ``shape_deltas``.

Why: the rule reader's draft of a view is only as good as its rules (a ground line merged with a base line, a cornice read as a
silhouette); a model that looks at the view picture corrects it, and code keeps every correction honest: confirmed by the drawing
-> ``from_documents``, not contradicted -> ``inferred`` (model, round, reason), contradicted -> rejected with the measurement.

How: ``locate`` turns a reference into ``{rec, feature, item, lines}``; ``datum`` converts the drawing's printed heights to the building's
(``reading_check.elevation.resolve_datum``); ``view_table`` is the packet's table of a view; ``measure_elevation`` is the command ``measure
--what elevation``. Everything is pure code over the stored reading and the converted drawing; no model is called here.
"""
from __future__ import annotations

import math
from types import SimpleNamespace
from typing import Optional

from wenart.reading_agent.source import ResolveError

MEASURED_SOURCES = ("section", "level_mark")          # a level's floor height read from a drawing (not assumed, not derived)


def _el():
    from wenart.reading_check import elevation as EL

    return EL


def datum(src, rec: dict) -> tuple:
    """``(printed value that is the building's z 0, how)`` of a view (cached on the source)."""
    cache = src.__dict__.setdefault("_elev_datum", {})
    if rec["id"] not in cache:
        EL = _el()
        got = EL.resolve_datum(rec, src.building, src.sheets, EL.params())
        if got[0] is None:           # floors the heights only assume cannot vote: the sheets' datum is the printed height of the building's z 0
            dm = ((src.sheets.get("heights") or {}).get("datum") or {}) if isinstance(src.sheets, dict) else {}
            for key in ("relative", "value"):
                if isinstance(dm.get(key), (int, float)):
                    got = (float(dm[key]), f"the sheets' datum, not voted by the floors ({got[1]})")
                    break
        cache[rec["id"]] = got
    return cache[rec["id"]]


def view_of_box(src, thing, p: Optional[dict] = None) -> Optional[dict]:
    """The view whose region and body hold the centre of a pixel box (a Thing of kind ``image_box`` in DXF units): its x within the body (and its
    y within the body's strokes, review S13 pass 1 M7: views stacked in one region are told apart), ``elevation_view_pad_m`` metres of slack."""
    c = thing.centre()
    if c is None:
        return None
    pad_m = (p or params_of(src))["elevation_view_pad_m"]
    best = None
    for rec in src.elevations().values():
        if thing.region and rec["region"] != thing.region:
            continue
        b = rec["body"]
        pad = pad_m / (rec.get("mpu") or 1.0)
        if b["x0_units"] - pad <= c[0] <= b["x1_units"] + pad and (b.get("y0_units") is None or b["y0_units"] - pad <= c[1] <= b["y1_units"] + pad):
            best = rec
            break
    return best


def box_lines(src, rec: dict, box, p: dict) -> list:
    """The horizontal drawn lines of the view's region that cross a DXF box, ``[{z, x0, x1, len_m, ids}]`` (printed z; x in metres from
    the body's left edge), longest first."""
    from wenart.sheets import elevation_shape as ES
    from wenart.sheets import units_check as UC

    reg = src.elevation_region(rec["region"])
    if reg is None or box is None:
        return []
    mpu = rec["mpu"]
    strokes = [st for e in reg.ents for st in e.strokes]
    x0, y0, x1, y1 = box
    lines = ES.horizontal_lines(UC.segments(strokes), mpu, ES.params())
    off, bx0 = rec["frame"]["offset"], rec["body"]["x0_units"]
    out = []
    for ln in lines:
        if y0 <= ln["y"] <= y1 and ln["x1"] >= x0 and ln["x0"] <= x1 and (ln["x1"] - ln["x0"]) * mpu >= p["elevation_line_min_m"]:
            out.append({"z": round(ln["y"] * mpu + off, 3), "x0": round((ln["x0"] - bx0) * mpu, 3), "x1": round((ln["x1"] - bx0) * mpu, 3),
                        "len_m": round((ln["x1"] - ln["x0"]) * mpu, 3), "ids": ln["ids"][:4]})
    return sorted(out, key=lambda r: -r["len_m"])


def locate(src, ref: str, p: dict) -> dict:
    """What a reference of an ``elevation_feature`` proposal names: ``{rec, feature, item, lines, how}``. An elevation id gives the rule
    reader's item; a pixel box gives the view and the drawn lines in the box (``feature`` None: the proposal says what they are).
    ``ResolveError`` when it is neither."""
    if ref.split(":")[0].upper() in ("TEXT", "MTEXT", "ATTRIB"):              # a level mark text of a view: read from the view's marks, no drawing needed
        found = mark_view(src, ref)
        if found is not None:
            return {"rec": found[0], "feature": None, "item": found[1], "lines": [], "how": "mark",
                    "thing": SimpleNamespace(text=found[1]["text"], kind="text", id=ref)}
    t = src.resolve(ref)
    if t.kind == "elevation_item":
        rec, feature, item = src.elevation_item(ref)
        return {"rec": rec, "feature": feature, "item": item, "lines": [], "how": "id", "thing": t}
    if t.kind == "image_box":
        rec = view_of_box(src, t, p)
        if rec is None:
            raise ResolveError(f"{ref}: the box lies on no drawn elevation view (views: {', '.join(sorted(src.elevations())) or 'none'})")
        return {"rec": rec, "feature": None, "item": None, "lines": box_lines(src, rec, t.box, p), "how": "box", "thing": t}
    if t.kind == "text":
        found = mark_view(src, ref)
        if found is None:
            raise ResolveError(f"{ref} is a text that no drawn elevation view reads as a level mark (views: {', '.join(sorted(src.elevations())) or 'none'})")
        return {"rec": found[0], "feature": None, "item": found[1], "lines": [], "how": "mark", "thing": t}
    raise ResolveError(f"{ref} is a {t.kind}: an elevation proposal points at an elevation item (es_...), a level mark text or a box on a view's picture")


def mark_view(src, ref: str):
    """``(view record, mark row)`` of the view that reads the text ``ref`` as one of its level marks, or None."""
    key = ref.split(":")[-1].upper()
    for rec in src.elevations().values():
        for m in rec.get("marks") or []:
            if str(m["id"]).split(":")[-1].upper() == key and m.get("value") is not None:
                return rec, m
    return None


def lines_at(src, rec: dict, z_printed: float, p: dict) -> list:
    """The drawn horizontal lines of the view's body at a printed height (within ``elevation_line_tol_m``), longest first."""
    mpu, off = rec["mpu"], rec["frame"]["offset"]
    y = (z_printed - off) / mpu
    tol = p["elevation_line_tol_m"] / mpu
    pad = p["elevation_line_pad_m"] / mpu
    box = (rec["body"]["x0_units"] - pad, y - tol, rec["body"]["x1_units"] + pad, y + tol)
    return box_lines(src, rec, box, p)


def mark_near(rec: dict, z: float, reach: float) -> Optional[dict]:
    """The level mark of the view that prints a height within ``reach`` of ``z`` (printed), nearest first."""
    marks = [m for m in rec.get("marks") or [] if m.get("value") is not None and abs(m["value"] - z) <= reach]
    return min(marks, key=lambda m: abs(m["value"] - z)) if marks else None


def drawn_eaves(building: dict) -> Optional[dict]:
    """The eaves height the reading's roof has from a drawing (review S13 pass 1 R3; building z): ``{"value", "ids", "source"}`` or None. The
    roof's own eaves height when it is not assumed (its evidence entities are the ids), else the lowest point of a vault's drawn profile."""
    roof = (building or {}).get("roof") if isinstance((building or {}).get("roof"), dict) else {}
    eh = roof.get("eaves_height")
    if isinstance(eh, dict) and eh.get("value") is not None and eh.get("method") not in ("assumed", "default", "assumed_default", None):
        ids = [str(e.get("entity")) for e in eh.get("evidence") or [] if isinstance(e, dict) and e.get("entity")]
        return {"value": float(eh["value"]), "ids": ids, "source": "roof.eaves_height", "method": eh.get("method")}
    prof = ((roof.get("vault") or {}).get("profile") or []) if isinstance(roof.get("vault"), dict) else []
    zs = [float(q[1]) for q in prof if isinstance(q, (list, tuple)) and len(q) >= 2]
    if zs:
        return {"value": min(zs), "ids": [], "source": "roof.vault.profile", "method": "vector"}
    return None


def ground_conflict(src, rec: dict) -> Optional[dict]:
    """The row of a view whose ground line contradicts the plan's level marks on its side (review S13 pass 2 R1; ``site.measure_ground_side``, the one
    measurement, in the terrain's frame), or None: ``{side, axis, z, elevation_id, marks: [{x, y, z, id}], mark_ids, worst_m, tol_m, default}``."""
    from wenart.blender import site as SITE

    ground = rec.get("ground")
    d = datum(src, rec)[0]
    if not ground or d is None or rec.get("side") in (None, "all", "cut"):
        return None
    row = SITE.measure_ground_side(src.building, rec["side"], round(ground["z"] - d, 3))
    if row is None or row["agrees"]:
        return None
    return {"side": rec["side"], "axis": row["axis"], "z": row["z"], "elevation_id": ground["id"], "marks": row["marks"],
            "mark_ids": [m["id"] for m in row["marks"] if m.get("id")], "worst_m": row["worst_m"], "tol_m": row["tol_m"], "default": "keep_marks"}


def spring_candidates(src, rec: dict, p: dict) -> list:
    """The level marks of a view that could print the roof's spring, eaves or cornice (review S13 pass 1 R3): a mark above the top floor line (by more
    than ``elevation_roof_tol_m``) and below the ridge (by more than it) at whose height a drawn horizontal line stands; ``[{"id", "text", "printed",
    "z"}]`` with ``z`` the building height (None without a datum)."""
    d = datum(src, rec)[0]
    chain = [s_["z"] for s_ in rec.get("storey_lines") or [] if s_["id"] in (rec.get("floors") or [])]
    top = max(chain) if chain else None
    hi = (rec.get("roof") or {}).get("ridge_z")
    out = []
    for m in rec.get("marks") or []:
        v = m.get("value")
        if v is None or top is None or v <= top + p["elevation_roof_tol_m"] or (hi is not None and v >= hi - p["elevation_roof_tol_m"]):
            continue
        if lines_at(src, rec, v, p):
            out.append({"id": m["id"], "text": m.get("text"), "printed": v, "z": None if d is None else round(v - d, 3)})
    return out


def level_of(src, lid: str) -> Optional[dict]:
    return src.levels.get(lid)


def is_measured(lv: dict) -> bool:
    return lv.get("elevation_source") in MEASURED_SOURCES


# ------------------------------------------------------------------------------------------------------ the view's table
def params_of(src) -> dict:
    """The reading agent's parameters (the one accessor, ``reading_agent.params``)."""
    from wenart.reading_agent import params

    return params()


def view_table(rec: dict, src=None) -> dict:
    """The packet's table of one view: its ids with their numbers (printed z; building z where the datum is known)."""
    d = None
    if src is not None:
        d = datum(src, rec)[0]
    z = lambda v: None if v is None else (round(v - d, 3) if d is not None else round(v, 3))
    marks = [{"id": m["id"], "text": m["text"], "value": m["value"], "kind": m.get("kind")} for m in rec.get("marks") or []]
    return {"id": rec["id"], "region": rec["region"], "side": rec.get("side"), "class": rec.get("class"),
            "title": (rec.get("title") or {}).get("text"), "width_m": rec["body"]["width_m"], "datum": d,
            "z_is": "building metres (printed minus datum)" if d is not None else "printed",
            "storey_lines": [{"id": s["id"], "z": z(s["z"]), "printed": s["z"], "floor": s["id"] in (rec.get("floors") or []),
                              "x0": s["x0"], "x1": s["x1"]} for s in rec.get("storey_lines") or []],
            "ground": rec.get("ground") and {"id": rec["ground"]["id"], "z": z(rec["ground"]["z"]), "printed": rec["ground"]["z"]},
            "roof": dict(rec["roof"], eaves_z=z(rec["roof"].get("eaves_z")), ridge_z=z(rec["roof"].get("ridge_z"))),
            "parapet": rec.get("parapet"), "balconies": rec.get("balconies") or [], "bands": rec.get("bands") or [],
            "silhouette": rec.get("silhouette") or [], "openings": len(rec.get("openings") or []), "marks": marks,
            "ground_conflict": None if src is None else ground_conflict(src, rec),
            "roof_springs": [] if src is None else spring_candidates(src, rec, params_of(src)),
            "roof_eaves_drawn": None if src is None else drawn_eaves(src.building)}


def measure_elevation(src, thing, p: dict) -> dict:
    """``measure --what elevation``: for an elevation id its numbers and the level marks that print its height; for a view its table; for
    a pixel box the drawn horizontal lines in it (z printed and building, the mark that prints it); for a level the drawn storey line
    nearest its built floor in every view."""
    out: dict = {"what": "elevation", "at": thing.brief()}
    if thing.kind == "level":
        rows = []
        for rec in src.elevations().values():
            d = datum(src, rec)[0]
            if d is None:
                continue
            floor = thing.data.get("elevation")
            if floor is None:
                continue
            ln = min(rec["storey_lines"], key=lambda s: abs(s["z"] - d - floor), default=None)
            if ln is not None:
                rows.append({"view": rec["id"], "line": ln["id"], "z_building": round(ln["z"] - d, 3), "delta_m": round(ln["z"] - d - floor, 3)})
        out["views"] = rows
        out["built_floor"] = thing.data.get("elevation")
        return out
    if thing.kind == "region":
        out["views"] = [view_table(r, src) for r in src.elevations().values() if r["region"] == thing.id]
        if not out["views"]:
            out["note"] = "no drawn elevation or section view was read in this region"
        return out
    loc = locate(src, thing.id, p)
    rec = loc["rec"]
    d, how = datum(src, rec)
    out["view"] = rec["id"]
    out["datum"] = {"printed": d, "how": how}
    if loc["how"] == "box":
        out["lines"] = [dict(ln, z_building=None if d is None else round(ln["z"] - d, 3),
                             mark=(mark_near(rec, ln["z"], p["elevation_mark_reach_m"]) or {}).get("id")) for ln in loc["lines"][:12]]
        return out
    if loc["feature"] == "view":
        out.update(view_table(rec, src))
        return out
    item = loc["item"]
    out["feature"] = loc["feature"]
    out["item"] = {k: v for k, v in item.items() if k != "evidence"}
    for key in ("z", "z0", "z1", "top_z", "storey_z", "eaves_z", "ridge_z"):
        if isinstance(item.get(key), (int, float)):
            m = mark_near(rec, item[key], p["elevation_mark_reach_m"])
            out.setdefault("marks", {})[key] = m and {"id": m["id"], "text": m["text"]}
            if d is not None:
                out.setdefault("building_z", {})[key] = round(item[key] - d, 3)
    return out
