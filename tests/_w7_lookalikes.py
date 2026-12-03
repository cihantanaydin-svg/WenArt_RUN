"""G3 fix round (F1): generated drawings for rule W7 (thin partitions), after the review's probe ``gen_w7.py``.

Plan (metres, before the transform): a 12 x 8 m house, outer walls 0.25 m hatched; an interior hatched wall at x
7.9..8.05 with a door into the right room at y 2.0..2.9; the entrance door in the bottom wall at x 1.0..1.9. The left
space (0.25..7.9 x 0.25..7.75) holds a label above y 4 and one below; the thing under test is drawn at y = 4.0 from the
outer wall's inner face (x 0.25) to the interior wall's face (x 7.9). Options: a door in the band (the pair in two spans
with a swing), a door of its own into the upper space (in the top wall), the labels' area texts.

Each drawing is written in one of four ways (``TRANSFORMS``): 0 deg, named layers, metres; 37 deg mirrored, mm; 90 deg,
cm, everything on layer '0'; 211 deg mirrored, metres, layer '0'.
"""
from __future__ import annotations

import math
from pathlib import Path

import ezdxf
from shapely.geometry import box
from shapely.ops import unary_union

TRANSFORMS = [(0.0, False, "m", True), (37.0, True, "mm", True), (90.0, False, "cm", False), (211.0, True, "m", False)]

# name: (element, label above, label below, expect a wall, options)
# element: ("pair", width, layer) | ("wide", width, layer)
LOOK_ALIKES = {
    # the review's families
    "low_parapet_12cm": (("pair", 0.12, "0"), "LIVING", "DINING", {}),
    "beam_solid_KIRIS": (("pair", 0.25, "KIRIS"), "SALON", "MUTFAK", {}),
    "beam_solid_BEAM": (("pair", 0.30, "S-BEAM"), "LIVING", "KITCHEN", {}),
    "void_rail_0": (("pair", 0.05, "0"), "GALERİ BOŞLUĞU", "HOL", {}),
    "void_rail_AIA": (("pair", 0.05, "A-FLOR-HRAL"), "VOID", "HALL", {}),
    "shower_screen": (("pair", 0.05, "0"), "DUŞ", "BANYO", {}),
    "step_tread": (("pair", 0.28, "0"), "LIVING", "DINING", {}),
    "ceiling_bulkhead": (("pair", 0.15, "ASMA TAVAN"), "SALON", "MUTFAK", {}),
    "curtain_PERDE": (("pair", 0.08, "PERDE"), "SALON", "ÇALIŞMA", {}),
    "sliding_track": (("pair", 0.06, "0"), "LIVING", "STUDY", {}),
    "floor_strip": (("pair", 0.05, "0"), "SALON", "MUTFAK", {}),
    "wide_pline_bar": (("wide", 0.20, "0"), "LIVING", "DINING", {}),
    "partial_wall_AIA": (("pair", 0.10, "A-WALL-PRHT"), "LIVING", "DINING", {}),
    # this round's own families
    "breakfast_bar_30cm": (("pair", 0.30, "0"), "MUTFAK", "YEMEK ODASI", {}),
    "counter_edge_TEZGAH": (("pair", 0.06, "TEZGAH"), "MUTFAK", "SALON", {}),
    "landing_edge": (("pair", 0.05, "0"), "MERDİVEN", "HOL", {}),
    "railing_KORKULUK": (("pair", 0.05, "KORKULUK"), "BALKON", "SALON", {}),
    # the upper zone with a door of its own (reachable): the zones still need a wall layer or a door on the line
    "parapet_upper_door": (("pair", 0.12, "0"), "SALON", "MUTFAK", {"upper_door": True}),
    "track_upper_door": (("pair", 0.06, "0"), "LIVING", "STUDY", {"upper_door": True}),
    "prht_upper_door": (("pair", 0.10, "A-WALL-PRHT"), "LIVING", "KITCHEN", {"upper_door": True}),
    "beam_upper_door": (("pair", 0.25, "S-BEAM"), "LIVING", "DINING", {"upper_door": True}),
    # a low wall drawn on the wall layer, wall to wall, each zone with a door of its own (the style bench's low walls)
    "low_wall_DUVAR_upper_door": (("pair", 0.12, "DUVAR"), "SALON", "MUTFAK", {"upper_door": True}),
    "low_wall_A_WALL_upper_door": (("pair", 0.15, "A-WALL"), "LIVING", "DINING", {"upper_door": True}),
    # ... and with a room's label read into the face beyond it (the reading merged a balcony into the open plan)
    "low_wall_merged_face": (("pair", 0.12, "DUVAR"), "SALON", "MUTFAK", {"upper_door": True, "extra_down": "BALKON"}),
    # the landing edge in front of a lift (a lift against a zone is no shaft wall evidence)
    "landing_edge_lift_hall": (("pair", 0.05, "0"), "ASANSÖR", "KAT HOLÜ", {}),
    # area texts that do not split: the open plan's one area on the upper label
    "parapet_area_whole": (("pair", 0.12, "0"), "SALON", "MUTFAK", {"areas": (57.40, None)}),
}
# G3 second fix round: code builds a partition only between two rooms of their own with strong evidence (matching area
# texts or a door hinged in its own gap); the others are undecided (recorded, not built)
PARTITIONS = {      # kept in every way
    "drywall_two_bedrooms_door_0": (("pair", 0.10, "0"), "YATAK ODASI 1", "YATAK ODASI 2", {"door_in_band": True}),
    "drywall_bedroom_bath_door_DUVAR": (("pair", 0.10, "DUVAR"), "BEDROOM", "BATHROOM", {"door_in_band": True}),
    "wc_bath_door_0": (("pair", 0.10, "0"), "WC", "BANYO", {"door_in_band": True}),
    "storeroom_split_door_A1": (("pair", 0.15, "A1"), "DEPO", "DEPO", {"door_in_band": True}),
    "storeroom_split_areas_0": (("pair", 0.20, "0"), "DEPO", "DEPO", {"areas": (27.40, 27.85)}),
    "bedrooms_areas_DUVAR": (("pair", 0.10, "DUVAR"), "YATAK ODASI", "ÇOCUK ODASI", {"areas": (27.65, 27.60)}),
    # German names are read as labels with their area texts (the label lexicon is TR/EN: R4); the roles are multilingual
    "lift_shaft_wall_storeroom": (("pair", 0.20, "0"), "ASANSÖR KUYUSU", "DEPO", {}),
    "de_schlafzimmer_bad_door_areas": (("pair", 0.10, "0"), "SCHLAFZIMMER", "BAD",
                                       {"door_in_band": True, "areas": (27.65, 27.60)}),
}
UNDECIDED = {       # a real partition, but its evidence is not strong: recorded as undecided, not built
    "drywall_two_bedrooms_0": (("pair", 0.10, "0"), "YATAK ODASI 1", "YATAK ODASI 2", {}),
    "drywall_bedroom_study_DUVAR": (("pair", 0.10, "DUVAR"), "BEDROOM", "STUDY", {}),
    "drywall_door_0": (("pair", 0.10, "0"), "YATAK ODASI", "SALON", {"door_in_band": True}),
    "wc_partition_door_0": (("pair", 0.10, "0"), "WC", "HOL", {"door_in_band": True}),
    "closed_kitchen_door_0": (("pair", 0.12, "0"), "MUTFAK", "SALON", {"door_in_band": True}),
    "closed_kitchen_wall_layer": (("pair", 0.12, "A-WALL"), "KITCHEN", "LIVING", {"upper_door": True}),
    "storeroom_split_areas_text_frame": (("pair", 0.20, "0"), "DEPO", "DEPO",
                                         {"areas": (27.40, 27.85), "text_frame": True}),
}


def make(out: Path, element, up: str, down: str, opts: dict, deg: float = 0.0, mirror: bool = False,
         unit: str = "m", named: bool = True) -> Path:
    """Write ``out/plan.dxf`` (and a brief) and return the DXF's path."""
    k = {"m": 1.0, "cm": 100.0, "mm": 1000.0}[unit]
    ins = {"m": 6, "cm": 5, "mm": 4}[unit]
    ang = math.radians(deg)

    def P(x, y):
        y = -y if mirror else y
        X, Y = x * math.cos(ang) - y * math.sin(ang), x * math.sin(ang) + y * math.cos(ang)
        return ((X + 40.0) * k, (Y + 25.0) * k)

    def L(name):
        return name if named else "0"

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = ins
    for name in ("DUVAR", "KAPI", "YAZI", element[2]):
        if name != "0" and name not in doc.layers:
            doc.layers.add(name)
    msp = doc.modelspace()
    W, H, to, ti, xi = 12.0, 8.0, 0.25, 0.15, 7.9
    mat = unary_union([box(0, 0, W, H).difference(box(to, to, W - to, H - to)), box(xi, to, xi + ti, H - to)])
    mat = mat.difference(box(1.0, -0.1, 1.9, to + 0.01)).difference(box(xi - 0.01, 2.0, xi + ti + 0.01, 2.9))
    if opts.get("upper_door"):
        mat = mat.difference(box(4.0, H - to - 0.01, 4.9, H + 0.1))
    for g in getattr(mat, "geoms", [mat]):
        pts = [P(*q) for q in list(g.exterior.coords)[:-1]]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": L("DUVAR")})
        h = msp.add_hatch(dxfattribs={"layer": L("DUVAR")})
        h.set_solid_fill()
        h.paths.add_polyline_path(pts, is_closed=True)
        for r in g.interiors:
            rp = [P(*q) for q in list(r.coords)[:-1]]
            msp.add_lwpolyline(rp, close=True, dxfattribs={"layer": L("DUVAR")})
            h.paths.add_polyline_path(rp, is_closed=True)

    def door(hinge, r, a0, a1, leaf_end):
        c = P(*hinge)
        pts = [P(hinge[0] + r * math.cos(math.radians(a)), hinge[1] + r * math.sin(math.radians(a)))
               for a in (a0, a1)]
        s_, e_ = (math.degrees(math.atan2(q[1] - c[1], q[0] - c[0])) for q in pts)
        if mirror:
            s_, e_ = e_, s_
        msp.add_arc(c, r * k, s_, e_, dxfattribs={"layer": L("KAPI")})
        msp.add_line(c, P(*leaf_end), dxfattribs={"layer": L("KAPI")})
    door((1.0, to), 0.9, 0, 90, (1.0, to + 0.9))
    door((xi, 2.0), 0.9, 90, 180, (xi - 0.9, 2.0))
    if opts.get("upper_door"):
        door((4.0, H - to), 0.9, 270, 360, (4.0, H - to - 0.9))

    y, x0, x1 = 4.0, to, xi
    kind, w, layer = element
    if kind == "pair":
        spans = [(x0, 3.0), (3.9, x1)] if opts.get("door_in_band") else [(x0, x1)]
        for a, b in spans:
            for dy in (-w / 2, w / 2):
                msp.add_line(P(a, y + dy), P(b, y + dy), dxfattribs={"layer": L(layer)})
        if opts.get("door_in_band"):
            door((3.0, y), 0.9, 0, 90, (3.0, y + 0.9))
    else:
        pl = msp.add_lwpolyline([P(x0, y), P(x1, y)], dxfattribs={"layer": L(layer)})
        pl.dxf.const_width = w * k
    if opts.get("second_split"):
        # a second partition, in the right room: a vertical pair at x 10.0 between two storerooms
        for dx in (-0.05, 0.05):
            msp.add_line(P(10.0 + dx, to), P(10.0 + dx, H - to), dxfattribs={"layer": L(layer)})
    areas = opts.get("areas") or (None, None)
    for text, area, (tx, ty) in ((up, areas[0], (3.0, 6.0)), (down, areas[1], (3.0, 2.0))):
        lx, ly = P(tx, ty)
        if opts.get("text_frame"):
            # each text turned with the plan, the area line under the name in the text's own frame (G3 second fix round,
            # R5; the label reader's attachment in turned drawings is next round's item R3)
            rot = deg if not mirror else -deg
            msp.add_text(text, dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": (lx, ly), "rotation": rot})
            if area is not None:
                a = math.radians(rot)
                ax, ay = lx + 0.3 * k * math.sin(a), ly - 0.3 * k * math.cos(a)
                msp.add_text(f"{area:.2f} m2", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": (ax, ay),
                                                           "rotation": rot})
            continue
        msp.add_text(text, dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": (lx, ly)})
        if area is not None:
            # upright, under the name on the sheet (G3 second fix round, R5: the area text is attached in every way)
            msp.add_text(f"{area:.2f} m2", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k,
                                                       "insert": (lx, ly - 0.3 * k)})
    if opts.get("extra_down"):
        msp.add_text(opts["extra_down"], dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": P(6.0, 1.2)})
    if opts.get("second_split"):
        for tx, a in ((9.0, 14.25), (11.0, 12.75)):
            lx, ly = P(tx, 4.0)
            msp.add_text("DEPO", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": (lx, ly)})
            msp.add_text(f"{a:.2f} m2", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k,
                                                    "insert": (lx, ly - 0.3 * k)})
    else:
        msp.add_text("YATAK ODASI" if "YATAK" not in up else "BANYO",
                     dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": P(9.8, 4.0)})
    msp.add_text("ZEMİN KAT PLANI", dxfattribs={"layer": L("YAZI"), "height": 0.25 * k, "insert": P(4.0, -2.0)})
    msp.add_text("ÖLÇEK:1/50", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": P(4.0, -2.5)})
    out.mkdir(parents=True, exist_ok=True)
    doc.saveas(out / "plan.dxf")
    (out / "brief.yaml").write_text("style: Modern\n")
    return out / "plan.dxf"


def w7_read(dxf: Path) -> tuple:
    """``(walls rule W7 built, W7 decision records)`` of the generated drawing (``core.extract``, no AI)."""
    from wenart.ingest import dxf_generic as DG
    from wenart.ingest.generic import core

    ex = core.extract(DG.read_page(dxf, "plan.dxf"), "L0", "plan.dxf", no_ai=True)
    walls = [w for w in ex.walls if isinstance(w.evidence, dict) and w.evidence.get("rule") == "w7_thin_partition"]
    recs = [r for r in (ex.report.get("decisions") or []) if r.get("kind") == "thin_wall"]
    return walls, recs


def w7_walls(dxf: Path) -> list:
    """The walls rule W7 built on the generated drawing (``core.extract``, no AI)."""
    return w7_read(dxf)[0]
