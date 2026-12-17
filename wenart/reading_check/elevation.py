"""RC19: the elevation shape against the built model (structure round S13, 17 Dec 2026; user: "focus on structure shape").

What: ``drawn_records(out_dir, building, sheets)`` reads every section and elevation region of a pipeline output (and every
region of class ``other`` that ``elevation_shape.classify_region`` recognises) into ``drawn_elevation`` records (the shape the
drawing draws: ``wenart.sheets.elevation_shape``); ``project_built(building, side)`` projects the built model onto the same
facade (pure geometry, no Blender: levels, the walls' and slabs' extent along the view, balconies, openings, the roof); and
``findings(...)`` compares the two and writes ``elevation_shape`` findings per facade with the drawn value, the built value and
the delta, the region and the entities as evidence:

| kind | what is compared |
|---|---|
| ``total_height`` | the drawn top (roof) against the built top |
| ``storey_height`` | each built floor against the nearest drawn storey line (in the printed frame, datum found by votes) |
| ``roof`` | the drawn roof (type, eaves, ridge) against the built roof (only where the view shows the roof's shape) |
| ``parapet`` | the drawn parapet height against the built parapet (or none) |
| ``balcony`` | the drawn balcony bands per storey against the built balconies facing that side (count, width) |
| ``setback`` / ``overhang`` | the drawn silhouette per storey band against the built walls' and slabs' extent |
| ``openings`` | the drawn windows and doors per storey against the built ones on that facade (count, positions) |
| ``ground`` | the drawn ground line against the built plinth's top |
| ``body_width`` | the drawn body's width against the built facade's width (the views then cannot be compared along x) |

Severity by a named delta (``elevation:`` block of ``wenart/defaults.yaml``): major from ``major_m`` of a height, ``shape_major_m``
of a width, minor from ``minor_m`` / ``shape_minor_m``; below the minor delta no finding. No section or elevation region: one
``elevation_missing`` info line (the shape rests on plans only). The check is advisory (counted apart, ``counts["shape"]``).
``completions(...)`` lists what the drawn elevation gives that the model lacks (the storey heights, a parapet, balconies, a set-back)
as ``shape_deltas`` for the build; ``storey_pitch(...)`` is the drawn floors' median pitch (``sheets.heights.apply_pitch`` takes it
where no section gives the heights).
"""
from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Optional

from wenart.sheets import elevation_shape as ES

CHECK = "RC19"
NAME = "elevation shape"
CLAIM = "elevation_shape"
RULE_PITCH = "elevation_storey_lines"

BUILTIN = {
    "minor_m": 0.15,                  # a height differs from the drawn one by this much: minor
    "major_m": 0.50,                  # ... by this much: major
    "shape_minor_m": 0.30,            # a width, a set-back, a balcony's width: minor from this
    "shape_major_m": 1.00,            # ... major from this
    "facade_angle_deg": 30.0,         # a wall faces a side when its outward normal is within this of the side's normal
    "side_reach_m": 0.30,             # a balcony is on a side when its outward edge is within this of the facade's walls
    "storey_search_m": 1.0,           # a built floor looks for a drawn storey line this far
    "body_width_tol_m": 1.0,          # drawn and built body width agree within this (else x is not compared)
    "balcony_width_tol_m": 0.6,       # a drawn and a built balcony of one storey differ in width by more than this: a finding
    "openings_major_share": 0.34,     # a count of openings off by this share of the larger: major
    "openings_major_min": 2,          # ... and by at least this many
    "parapet_major_m": 0.60,          # a drawn parapet this high that the model lacks: major
    "wall_parapet_min_m": 0.2,        # a built wall on the top level lower than this is no parapet
    "band_major_m": 0.60,             # a drawn cornice band this high that the model lacks: major
    "ground_tol_m": 0.5,              # a storey whose floor is this far under the ground line or more is below ground
    "facade_depth_reach_m": 6.0,      # a balcony stands on a facade when its far edge is at most this far behind the facade's walls
    "plinth_floor_margin_m": 0.5,     # the walls of a floor count for the body's width from this far under the plinth top
    "balcony_storey_tol_m": 0.05,     # a drawn balcony band belongs to a storey within levels_tol_m plus this
    "opening_sill_band_m": 0.3,       # a drawn opening belongs to the storey whose floor is at most this under its sill ...
    "opening_top_pad_m": 1.0,         # ... and the top storey reaches this far over its ceiling
    "openings_may_be_major": False,   # the drawn openings are assembled from rectangles (arched and hatched ones are missed): minor at most
}


def params() -> dict:
    out = ES.params()
    out.update(copy.deepcopy(BUILTIN))
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("elevation") or {}))
    except (ImportError, OSError):
        pass
    return out


def _finding(kind: str, severity: str, level: Optional[str], message: str, **extra) -> dict:
    return dict({"check": CHECK, "name": NAME, "severity": severity, "level_id": level, "message": message, "claim": CLAIM,
                 "kind": kind, "advisory": True, "element_ids": []}, **extra)


def _val(v) -> Optional[float]:
    if isinstance(v, dict):
        v = v.get("value")
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


BUILT_NAMES = ("building_built.json", "building_final.json")


def built_model(out_dir, building: dict) -> tuple:
    """``(model, source)``: the built model of a pipeline output (``building_built.json`` of a build, else ``building_final.json``
    of the fit and decor stages, else the reading's own ``building.json``), so the shape is compared with what is built."""
    import json

    for sub in ("", "scene"):
        for name in BUILT_NAMES:
            path = Path(out_dir) / sub / name if sub else Path(out_dir) / name
            if path.is_file():
                try:
                    return json.loads(path.read_text(encoding="utf-8")), name
                except (OSError, ValueError):
                    continue
    return building, "building.json"


# -------------------------------------------------------------------------------------------------- the drawn records
def drawn_records(out_dir, building: dict, sheets: dict, notes: Optional[list] = None, p: Optional[dict] = None, dxf_of=None,
                  regions_out: Optional[dict] = None) -> list:
    """The ``drawn_elevation`` records of a pipeline output: every region of class section or elevation (not ignored), and every
    region of class ``other`` that ``classify_region`` takes for a view; each read from the converted DXF of its document."""
    from wenart import reading_check as RC
    from wenart.ingest import dxf_generic
    from wenart.schema import contracts as K
    from wenart.sheets import model as M

    p = p or params()
    out = []
    notes = notes if notes is not None else []
    for r in sheets.get("regions") or []:
        cls = r.get("class")
        if cls not in ("section", "elevation", "other") or not r.get("box") or not r.get("metres_per_unit"):
            continue
        if r.get("use") == "ignored" and cls != "other":
            continue
        ttl = (r.get("title") or {}).get("text") if isinstance(r.get("title"), dict) else None
        if ES.is_detail(ttl):
            continue
        dxf = dxf_of(r.get("file")) if dxf_of is not None else RC.source_dxf(Path(out_dir), r.get("file"))
        if dxf is None:
            notes.append(f"elevation shape: region {r['id']} ({cls}) not read: no DXF of {r.get('file')} in the output")
            continue
        try:
            gp = dxf_generic.read_page(str(dxf), r["file"], region_box=tuple(r["box"]), units_to_m_override=r["metres_per_unit"])
            ents, texts = M.entities_from_page(gp, r["file"])
            boxes = [e.box for e in ents]
            gb = M.box_union(boxes) or tuple(r["box"])
            reg = M.Region(id=r["id"], file=r["file"], sheet=ES.plain_sheet(r["file"], int(r.get("page") or 1)), box=tuple(r["box"]), geometry_box=gb, ents=ents, texts=texts, cls=cls,
                           metres_per_unit=r["metres_per_unit"], features=dict(r.get("features") or {}) if isinstance(r.get("features"), dict) else {},
                           title=r.get("title") if isinstance(r.get("title"), dict) else None)
            recs = ES.read_region(reg, p)
            if regions_out is not None:
                regions_out[r["id"]] = reg
        except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
            notes.append(f"elevation shape: region {r['id']} not read: {type(exc).__name__}: {str(exc)[:160]}")
            continue
        for rec in recs:
            rec["region_class"] = cls
            bad = K.check_drawn_elevation(rec)
            if bad:
                notes.append(f"elevation shape: region {r['id']} view {rec.get('id')} dropped, it breaks its contract: {bad[0]}")
                continue
            out.append(rec)
    return out


# -------------------------------------------------------------------------------------------------------- the built side
def axes(side: Optional[str], north_deg: Optional[float]) -> Optional[tuple]:
    """``(n, u)``: the unit outward normal of a facade side and the unit direction the view's x grows (the viewer's right), in the
    building frame; None for a side no normal is known for (``cut``, ``all``). A drawing with no north arrow reads the plan's up as north
    (assumed, as the roof reader does)."""
    from wenart.sheets import exterior as EX

    deg = EX.normal_deg(side, north_deg if north_deg is not None else 0.0)
    if deg is None:
        return None
    n = (math.cos(math.radians(deg)), math.sin(math.radians(deg)))
    return n, (-n[1], n[0])


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1]


def level_rows(building: dict) -> list:
    rows = []
    for lv in sorted(building.get("levels") or [], key=lambda l: (l.get("elevation") or 0.0)):
        e = lv.get("elevation")
        if e is None:
            continue
        ceil = _val(lv.get("ceiling_height")) or 0.0
        rows.append({"id": lv["id"], "floor": float(e), "ceiling": float(e) + ceil, "order": lv.get("order")})
    return rows


def _wall_pts(w) -> list:
    return [tuple(w["start"][:2]), tuple(w["end"][:2])]


def _faces(w, centre, n, p) -> bool:
    """The wall's outward normal (away from the level's centre) is within ``facade_angle_deg`` of ``n``."""
    a, b = _wall_pts(w)
    d = (b[0] - a[0], b[1] - a[1])
    ln = math.hypot(*d)
    if ln <= 0:
        return False
    nrm = (-d[1] / ln, d[0] / ln)
    mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    if _dot(nrm, (mid[0] - centre[0], mid[1] - centre[1])) < 0:
        nrm = (-nrm[0], -nrm[1])
    return _dot(nrm, n) >= math.cos(math.radians(p["facade_angle_deg"]))


def project_built(building: dict, side: str, north_deg: Optional[float] = None, p: Optional[dict] = None) -> Optional[dict]:
    """The built model seen from ``side``: per level the extent of its walls and slab along the view (``u`` metres), its facade
    walls, openings and balconies, and the roof, plinth and parapet. None when the side has no known normal."""
    p = p or params()
    ax = axes(side, north_deg)
    if ax is None:
        return None
    n, u = ax
    levels = level_rows(building)
    walls_by = {}
    for w in building.get("walls") or []:
        walls_by.setdefault(w.get("level_id"), []).append(w)
    slabs_by = {}
    for sl in building.get("slabs") or []:
        slabs_by.setdefault(sl.get("above_level_id"), []).append(sl)
    rows = []
    for lv in levels:
        ws = [w for w in walls_by.get(lv["id"], []) if w.get("exterior")] or walls_by.get(lv["id"], [])
        if not ws:
            continue
        pts = [q for w in ws for q in _wall_pts(w)]
        centre = (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
        wu = [_dot(q, u) for q in pts]
        wd = [_dot(q, n) for q in pts]
        su = [_dot(tuple(q[:2]), u) for sl in slabs_by.get(lv["id"], []) for q in sl.get("outline") or []]
        facing = [w for w in ws if _faces(w, centre, n, p)]
        fd = [_dot(q, n) for w in facing for q in _wall_pts(w)]
        rows.append({"level": lv["id"], "floor": lv["floor"], "ceiling": lv["ceiling"], "u0": min(wu), "u1": max(wu),
                     "slab_u0": min(su) if su else None, "slab_u1": max(su) if su else None, "facade_d": max(fd) if fd else None,
                     "centre": centre, "facing_walls": [w["id"] for w in facing]})
    spaces = []
    for sp in (building.get("site") or {}).get("outdoor_spaces") or []:
        kind = str(sp.get("kind") or "")
        poly = [tuple(q[:2]) for q in sp.get("polygon") or [] if len(q) >= 2]
        row = next((r for r in rows if r["level"] == sp.get("level_id")), None)
        if kind not in ("balcony", "loggia") or len(poly) < 3 or row is None or row["facade_d"] is None:
            continue
        ds, us = [_dot(q, n) for q in poly], [_dot(q, u) for q in poly]
        if max(ds) < row["facade_d"] - p["side_reach_m"] or min(ds) > row["facade_d"] + p["facade_depth_reach_m"]:
            continue
        spaces.append({"id": sp.get("id") or sp.get("label"), "level": sp["level_id"], "u0": min(us), "u1": max(us),
                       "depth": round(max(ds) - min(ds), 3), "kind": kind})
    ops = []
    wall_by_id = {w["id"]: w for ws in walls_by.values() for w in ws}
    facing_ids = {wid for r in rows for wid in r["facing_walls"]}
    for o in building.get("openings") or []:
        if o.get("wall_id") in facing_ids and o.get("type") in ("door", "window") and o.get("center"):
            w = wall_by_id.get(o["wall_id"])
            row = next((r for r in rows if r["level"] == o.get("level_id")), None)
            if w is None or row is None:
                continue
            ops.append({"id": o["id"], "level": o["level_id"], "type": o["type"], "u": _dot(tuple(o["center"][:2]), u),
                        "width": float(o.get("width") or 0.0), "sill": row["floor"] + float(o.get("sill_height") or 0.0)})
    roof = building.get("roof") if isinstance(building.get("roof"), dict) else None
    plinth = ((building.get("site") or {}).get("plinth") or {}).get("top_z")
    top_level = rows[-1] if rows else None
    parapet = None
    if top_level is not None:
        hs = [float(w["height"]) for w in walls_by.get(top_level["level"], []) if w.get("parapet") and w.get("height")]
        parapet = max(hs) if hs else None
    top = None
    if roof is not None and _val(roof.get("ridge_height")) is not None:
        top = _val(roof.get("ridge_height"))
    elif top_level is not None:
        top = top_level["ceiling"] + (parapet or 0.0)
    return {"side": side, "n": n, "u": u, "rows": rows, "balconies": spaces, "openings": ops, "roof": roof, "plinth_top": plinth,
            "parapet": parapet, "top": top}


# ------------------------------------------------------------------------------------------------------------- compare
def resolve_datum(rec: dict, building: dict, sheets: dict, p: dict) -> tuple:
    """``(datum_printed, how)``: the printed value that is the building's z 0. The sheets' datum when the drawn floors (storey
    lines of the chain, level marks) match the built floors by it, else the offset the most built floors vote for (at least
    ``datum_votes_min`` floors)."""
    floors = [s["z"] for s in rec["storey_lines"] if s["id"] in rec["floors"]] or [s["z"] for s in rec["storey_lines"]]
    built = [lv["floor"] for lv in level_rows(building)]
    if not floors or not built:
        return None, "no floors"
    tol = p["levels_tol_m"]

    def votes(d):
        return sum(1 for b in built if any(abs(f - d - b) <= tol for f in floors))
    cands = []
    dm = ((sheets.get("heights") or {}).get("datum") or {}) if isinstance(sheets, dict) else {}
    for key in ("relative", "value"):
        if isinstance(dm.get(key), (int, float)):
            cands.append((float(dm[key]), "the sheets' datum"))
    cands += [(f - b, "voted by the floors") for f in floors for b in built]
    best = max(cands, key=lambda c: (votes(c[0]), c[1] == "the sheets' datum"))
    if votes(best[0]) < p["datum_votes_min"]:
        return None, f"fewer than {p['datum_votes_min']} floors agree on a datum"
    return round(best[0], 3), best[1]


def _sev(delta: float, minor: float, major: float) -> Optional[str]:
    d = abs(delta)
    return "major" if d >= major else ("minor" if d >= minor else None)


def _ev_ids(items) -> list:
    out = []
    for it in items:
        for e in (it.get("evidence") or [])[:2]:
            if e.get("entity"):
                out.append(e["entity"])
    return out[:6]


def compare(rec: dict, built: dict, datum: float, p: dict) -> list:
    """The findings of one drawn view against the built model seen from the same side (pure)."""
    out = []
    side, region = rec.get("side"), rec.get("region")
    where = f"{side} facade (region {region})"
    base = {"facade": side, "region": region, "view": rec["id"]}
    rows = built["rows"]
    z = lambda v: None if v is None else round(v - datum, 3)
    # total height / roof
    droof = rec.get("roof") or {}
    broof = built.get("roof")
    top_d = z(rec.get("top_z"))
    top_b = built.get("top")
    if top_d is not None and top_b is not None:
        sev = _sev(top_d - top_b, p["minor_m"], p["major_m"])
        if sev:
            out.append(_finding("total_height", sev, None, f"{where}: the drawn top is at z {top_d:.2f} m, the model's at {top_b:.2f} m "
                                f"({top_d - top_b:+.2f} m)", drawn=top_d, built=round(top_b, 3), delta=round(top_d - top_b, 3),
                                evidence=_ev_ids(rec.get("storey_lines") or [])[:2] + [rec["id"]], **base))
    btype = str((broof or {}).get("type") or "flat")
    kind_b = "curved" if btype == "vault" else ("flat" if btype == "flat" else "pitched")
    if droof.get("type") in ("curved", "pitched"):
        if droof["type"] != kind_b:
            out.append(_finding("roof", "major", None, f"{where}: the drawing shows a {droof['type']} roof (rise {droof.get('rise_m')} m), "
                                f"the model has a {btype} roof", drawn=droof["type"], built=btype, delta=None, **base))
        else:
            for key, dv, bv in (("eaves", z(droof.get("eaves_z")), _val((broof or {}).get("eaves_height"))),
                                ("ridge", z(droof.get("ridge_z")), _val((broof or {}).get("ridge_height")))):
                if dv is None or bv is None:
                    continue
                sev = _sev(dv - bv, p["minor_m"], p["major_m"])
                if sev:
                    out.append(_finding("roof", sev, None, f"{where}: the drawn roof's {key} is at z {dv:.2f} m, the model's at {bv:.2f} m "
                                        f"({dv - bv:+.2f} m)", drawn=dv, built=round(bv, 3), delta=round(dv - bv, 3), part=key, **base))
    elif kind_b != "flat" and droof.get("type") == "flat" and rec.get("class") == "elevation":
        pass                                                   # a gable end seen from the end: the roof's shape is not visible here
    # storey heights
    lines = [(s["z"] - datum, s) for s in rec.get("storey_lines") or []]
    matched = {}
    for r in rows:
        if not lines:
            break
        dz, s = min(lines, key=lambda t: abs(t[0] - r["floor"]))
        if abs(dz - r["floor"]) > p["storey_search_m"]:
            continue
        matched[r["level"]] = (dz, s)
        sev = _sev(dz - r["floor"], p["levels_tol_m"], p["major_m"])
        if sev:
            out.append(_finding("storey_height", sev, r["level"], f"{where}: the floor of {r['level']} is drawn at z {dz:.2f} m, built at "
                                f"{r['floor']:.2f} m ({dz - r['floor']:+.2f} m)", drawn=round(dz, 3), built=round(r["floor"], 3),
                                delta=round(dz - r["floor"], 3), evidence=_ev_ids([s]), **base))
    # ground against the plinth
    g = z((rec.get("ground") or {}).get("z"))
    if g is not None and built.get("plinth_top") is not None:
        sev = _sev(g - built["plinth_top"], p["minor_m"], p["major_m"])
        if sev:
            out.append(_finding("ground", sev, None, f"{where}: the drawn ground line is at z {g:.2f} m, the model's plinth top at "
                                f"{built['plinth_top']:.2f} m ({g - built['plinth_top']:+.2f} m)", drawn=g, built=round(built["plinth_top"], 3),
                                delta=round(g - built["plinth_top"], 3), evidence=_ev_ids([rec["ground"]]), **base))
    # parapet
    par = rec.get("parapet")
    if par and par.get("height_m") is not None and droof.get("type") == "flat":
        bp = built.get("parapet") or 0.0
        sev = _sev(par["height_m"] - bp, p["minor_m"], p["parapet_major_m"])
        if sev:
            out.append(_finding("parapet", sev, None, f"{where}: a parapet {par['height_m']:.2f} m high is drawn on the roof, the model has "
                                + (f"one {bp:.2f} m high" if bp else "none"), drawn=par["height_m"], built=round(bp, 3),
                                delta=round(par["height_m"] - bp, 3), evidence=_ev_ids([par]), **base))
    # cornice band (round S13, review D20 R6): the model draws no band of its own (a wall's parapet flag is no band)
    for bd in rec.get("bands") or []:
        h = bd["z1"] - bd["z0"]
        sev = "major" if h >= p["band_major_m"] else ("minor" if h >= p["minor_m"] else None)
        if sev and not built.get("band"):
            out.append(_finding("band", sev, None, f"{where}: a cornice band {h:.2f} m high (z {bd['z0']:.2f} to {bd['z1']:.2f} m, "
                                f"{max(bd['left_m'], bd['right_m']):.2f} m beyond the walls) is drawn, the model has none", drawn=round(h, 3),
                                built=0.0, delta=round(h, 3), z0=round(bd["z0"] - datum, 3), z1=round(bd["z1"] - datum, 3),
                                evidence=_ev_ids([bd]), **base))
    # body width: when it differs, x is not compared
    walls_u = [(r["u0"], r["u1"]) for r in rows if r["floor"] >= (built.get("plinth_top") or -1e9) - p["plinth_floor_margin_m"]]
    aligned = False
    if walls_u:
        u_min, u_max = min(a for a, b in walls_u), max(b for a, b in walls_u)
        bw, dw = u_max - u_min, rec["body"]["width_m"]
        if abs(bw - dw) > p["body_width_tol_m"]:
            sev = _sev(bw - dw, p["shape_minor_m"], p["shape_major_m"]) or "minor"
            out.append(_finding("body_width", sev, None, f"{where}: the drawn body is {dw:.2f} m wide, the model's facade {bw:.2f} m "
                                f"({dw - bw:+.2f} m): positions along the facade are not compared", drawn=dw, built=round(bw, 3),
                                delta=round(dw - bw, 3), **base))
        else:
            aligned = True
    ground_floor = (g if g is not None else built.get("plinth_top")) 
    above = (lambda r: True) if ground_floor is None else (lambda r: r["floor"] >= ground_floor - p["ground_tol_m"])
    # silhouette: a set-back or an overhang per storey band (storeys at and above the ground)
    if aligned:
        for sil in rec.get("silhouette") or []:
            r = next((q for q in rows if abs(q["floor"] - (sil["z0"] - datum)) <= p["levels_tol_m"]), None)
            if r is None or not above(r):
                continue
            b0 = min(x for x in (r["u0"], r["slab_u0"]) if x is not None) - u_min
            b1 = max(x for x in (r["u1"], r["slab_u1"]) if x is not None) - u_min
            for edge, dv, bv in (("left", sil["x0"], b0), ("right", sil["x1"] - rec["body"]["width_m"], b1 - bw)):
                dlt = dv - bv if edge == "right" else bv - dv
                sev = _sev(dlt, p["shape_minor_m"], p["shape_major_m"])
                if sev:
                    kind = "overhang" if dlt > 0 else "setback"
                    out.append(_finding(kind, sev, r["level"], f"{where}, {r['level']}: the {edge} edge of the drawn silhouette sticks "
                                        f"{'out' if dlt > 0 else 'in'} {abs(dlt):.2f} m more than the model's", drawn=round(dv, 3),
                                        built=round(bv, 3), delta=round(dlt, 3), edge=edge, **base))
    # balconies per storey
    for r in [q for q in rows if above(q)]:
        dr = [b for b in rec.get("balconies") or [] if abs(b["storey_z"] - datum - r["floor"]) <= p["levels_tol_m"] + p["balcony_storey_tol_m"]]
        bl = [b for b in built.get("balconies") or [] if b["level"] == r["level"]]
        if not dr and not bl:
            continue
        if len(dr) != len(bl):
            sev = "major" if (dr and not bl) or (bl and not dr) else "minor"
            panels = [q for q in rec.get("railing_panels") or [] if abs(q["storey_z"] - datum - r["floor"]) <= p["levels_tol_m"] + p["balcony_storey_tol_m"]]
            note = ""
            if not dr and bl and panels:                       # review S13 A1: a drawn 0 with railing-height lines of panel length is not sure
                sev, note = "minor", f"; {len(panels)} short line(s) at a railing's height stand there (a glass railing panel is drawn shorter than a railing)"
            out.append(_finding("balcony", sev, r["level"], f"{where}, {r['level']}: {len(dr)} balcony band(s) drawn, {len(bl)} built "
                                f"({len(dr) - len(bl):+d}){note}", drawn=len(dr), built=len(bl), delta=len(dr) - len(bl),
                                evidence=_ev_ids(dr) + [i for q in panels for i in q["ids"]][:4], **base))
        elif aligned:
            for d, b in zip(sorted(dr, key=lambda t: t["x0"]), sorted(bl, key=lambda t: t["u0"])):
                dwid, bwid = d["width_m"], b["u1"] - b["u0"]
                if abs(dwid - bwid) > p["balcony_width_tol_m"]:
                    out.append(_finding("balcony", _sev(dwid - bwid, p["shape_minor_m"], p["shape_major_m"]) or "minor", r["level"],
                                        f"{where}, {r['level']}: a balcony is drawn {dwid:.2f} m wide, built {bwid:.2f} m", drawn=dwid,
                                        built=round(bwid, 3), delta=round(dwid - bwid, 3), evidence=_ev_ids([d]), **base))
    # openings per storey
    floors = [r["floor"] for r in rows]
    for i, r in enumerate(rows):
        if not above(r):
            continue
        hi = floors[i + 1] if i + 1 < len(floors) else r["ceiling"] + p["opening_top_pad_m"]
        dr = [o for o in rec.get("openings") or [] if o.get("sill") is not None and r["floor"] - p["opening_sill_band_m"] <= o["sill"] - datum < hi - p["opening_sill_band_m"]]
        bl = [o for o in built.get("openings") or [] if o["level"] == r["level"]]
        if not dr and not bl:
            continue
        if matched.get(r["level"]) is None and not dr:
            continue
        extra = ""
        unmatched = 0
        if aligned and dr and bl:
            left = list(bl)
            for o in sorted(dr, key=lambda t: t["x"]):
                near = min(left, key=lambda b: abs((b["u"] - u_min) - o["x"]), default=None)
                if near is not None and abs((near["u"] - u_min) - o["x"]) <= p["opening_x_tol_m"]:
                    left.remove(near)
                else:
                    unmatched += 1
            extra = f"; {len(dr) - unmatched} of {len(dr)} drawn positions match a built opening within {p['opening_x_tol_m']:.2f} m"
        delta = len(dr) - len(bl)
        big = max(len(dr), len(bl))
        major = abs(delta) >= p["openings_major_min"] and abs(delta) >= p["openings_major_share"] * big
        if delta or (unmatched and unmatched >= p["openings_major_min"]):
            sev = "major" if major and p["openings_may_be_major"] else "minor"
            out.append(_finding("openings", sev, r["level"], f"{where}, {r['level']}: {len(dr)} window(s) and door(s) drawn, "
                                f"{len(bl)} built ({delta:+d}){extra}", drawn=len(dr), built=len(bl), delta=delta,
                                unmatched=unmatched, evidence=_ev_ids(dr), **base))
    return out


def findings(out_dir, building: dict, sheets: dict, notes: Optional[list] = None, p: Optional[dict] = None, records: Optional[list] = None) -> tuple:
    """``(findings, drawn records)`` of a pipeline output (the module docstring). Pure of the model: ``records`` may be given."""
    p = p or params()
    notes = notes if notes is not None else []
    recs = records if records is not None else drawn_records(out_dir, building, sheets, notes, p)
    recs = [dict(r) for r in recs]          # the ``datum_printed`` below is set on copies: a record from a cache (``reading_agent.Source``) is never mutated
    out = []
    if not recs:
        out.append(_finding("elevation_missing", "info", None, "no section or elevation is drawn (or none could be read): the building's "
                            "shape rests on the plans only"))
        return out, recs
    north = ((building.get("site") or {}).get("north_deg"))
    for rec in recs:
        if rec.get("side") in (None, "all", "cut"):
            out.append(_finding("elevation_view", "info", None, f"region {rec['region']} ({rec.get('class')}): the view has no facade side "
                                f"in its title: compared on heights only", region=rec["region"], view=rec["id"]))
            built = project_built(building, "south", north, p)               # the heights do not depend on the side
            if built is None:
                continue
            datum, how = resolve_datum(rec, building, sheets, p)
            if datum is None:
                continue
            out += [f for f in compare(rec, built, datum, p) if f["kind"] in ("total_height", "storey_height", "roof")]
            continue
        built = project_built(building, rec["side"], north, p)
        if built is None:
            continue
        datum, how = resolve_datum(rec, building, sheets, p)
        if datum is None:
            out.append(_finding("datum", "info", None, f"{rec['side']} facade (region {rec['region']}): no printed level of the drawing "
                                f"matches the model's floors ({how}): the heights are not compared", region=rec["region"], view=rec["id"]))
            continue
        rec["datum_printed"] = {"value": datum, "method": how}
        out += compare(rec, built, datum, p)
    return out, recs


# --------------------------------------------------------------------------------- what the drawn elevation gives the model
storey_pitch = ES.storey_pitch                  # the drawn floors' median pitch (``sheets.elevation_shape``): the heights take it where no section gives them


def shape_deltas(found: list) -> list:
    """The findings the build cannot yet make good, as ``shape_deltas`` rows for the next round (a parapet, balconies, a set-back, an
    overhang the drawn elevation gives and the model lacks)."""
    keep = ("parapet", "balcony", "setback", "overhang", "openings", "roof", "ground", "band")
    return [{"kind": f["kind"], "facade": f.get("facade"), "level": f.get("level_id"), "drawn": f.get("drawn"), "built": f.get("built"),
             "delta": f.get("delta"), "view": f.get("view"), "region": f.get("region"), "message": f["message"], "evidence": f.get("evidence") or []}
            for f in found if f.get("kind") in keep and f["severity"] in ("major", "minor")]


def agent_gaps(building: dict) -> list:
    """The ``shape_gap`` findings of the drawn features the reasoning reader's accepted ``elevation_feature`` decisions recorded and the build
    cannot make yet (``building["shape_gaps"]``, written by ``ingest.agent_reading.apply_elevation``): one finding per gap, of the gap's own severity
    (minor for a feature the build cannot make, major for a conflict of two drawn values)."""
    out = []
    for g in (building or {}).get("shape_gaps") or []:
        out.append(_finding("shape_gap", g.get("severity") if g.get("severity") in ("major", "minor") else "minor", None, str(g.get("message") or ""), facade=g.get("facade"), feature=g.get("feature"),
                            decision=g.get("decision"), decided_by="agent"))
    return out
