"""Round 5c-B review (30 Nov 2026): generated-variation tests for every rule the round touched (the user's standing rule
of 30 Nov: a fix must hold on buildings we have not seen). Each family is a seeded, parametric set of cases with known
answers (60 or more variations each) covering the forms the rule meets in other projects; the review's crafted probes
are among them. Pure, CPU only."""
from __future__ import annotations

import copy
import json
import math
import random
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
N = 60


def _rot(p, ang, origin=(0.0, 0.0)):
    c, s = math.cos(ang), math.sin(ang)
    return (round(origin[0] + p[0] * c - p[1] * s, 6), round(origin[1] + p[0] * s + p[1] * c, 6))


def _strokes(rows, ang, origin):
    """``Stroke``s from ``(points, layer, id, block)`` rows in a local frame, turned by ``ang`` about ``origin``."""
    from wenart.ingest.generic.model import Stroke
    out = []
    for k, (pts, layer, sid, block) in enumerate(rows):
        out.append(Stroke(id=sid or f"LINE:{k}", kind="polyline" if len(pts) > 2 else "line",
                          pts=[_rot(p, ang, origin) for p in pts], layer=layer, block=block,
                          closed=len(pts) > 2 and pts[0] == pts[-1]))
    return out


# ================================================================================ B3: a wall over a wall (twin_walls)
B3_KINDS = ("copy", "plain", "block", "piece_layer", "dashes", "abutting", "box_in_band", "partial", "no_room",
            "fixture_lines", "opening_beside")


def _b3_case(seed):
    from wenart.ingest.drawn_strokes import Drawn
    rnd = random.Random(seed)
    kind = B3_KINDS[seed % len(B3_KINDS)]
    ang = math.radians(rnd.uniform(0, 360))
    origin = (rnd.uniform(-20, 20), rnd.uniform(-20, 20))
    tk = round(rnd.uniform(0.08, 0.25), 3)
    extra = round(rnd.uniform(0.06, 0.25), 3)
    td = round(tk + extra, 3)
    side = rnd.choice((1, -1))
    lk = round(rnd.uniform(4.0, 9.0), 3)
    L = round(rnd.uniform(1.8, min(4.0, lk - 1.0)), 3)
    a = round(rnd.uniform(0.3, lk - L - 0.3), 3)
    near, far = -side * tk / 2.0, side * (tk / 2.0 + extra)
    od = (near + far) / 2.0
    keep = {"id": "w_K", "level_id": "L1", "start": _rot((0, 0), ang, origin), "end": _rot((lk, 0), ang, origin),
            "thickness": tk}
    dup = {"id": "w_D", "level_id": "L1", "start": _rot((a, od), ang, origin), "end": _rot((a + L, od), ang, origin),
           "thickness": td}
    rows = [([(0, -tk / 2), (lk, -tk / 2)], "DUVAR", None, None), ([(0, tk / 2), (lk, tk / 2)], "DUVAR", None, None)]
    walls = [keep, dup]
    expect = {"fold": False}
    if kind == "copy":
        expect = {"fold": True, "whole": True}
    elif kind == "plain":
        rows.append(([(a, far), (a + L, far)], rnd.choice(("DUVAR", "SIVA", "0", "A-WALL")), None, None))
    elif kind == "block":
        lay = rnd.choice(("0", "ASANSOR", "DUVAR", "LIFT"))
        far2 = far + side * rnd.uniform(1.4, 2.2)
        sid = f"INSERT:L{seed}"
        rows += [([(a, far), (a + L, far)], lay, f"{sid}/0", "LIFT_SHAFT"),
                 ([(a + L, far), (a + L, far2)], lay, f"{sid}/1", "LIFT_SHAFT"),
                 ([(a + L, far2), (a, far2)], lay, f"{sid}/2", "LIFT_SHAFT"),
                 ([(a, far2), (a, far)], lay, f"{sid}/3", "LIFT_SHAFT")]
    elif kind == "piece_layer":
        rows.append(([(a, far), (a + L, far)], rnd.choice(("MERDIVEN", "MOBILYA", "TEFRIS", "SIHHI TESISAT", "TARAMA")),
                     None, None))
    elif kind == "dashes":
        piece, gap = rnd.uniform(0.02, 0.06), rnd.uniform(0.08, 0.22)
        t = a
        while t < a + L:
            rows.append(([(t, far), (min(t + piece, a + L), far)], "DUVAR", None, None))
            t += piece + gap
    elif kind == "abutting":
        n = rnd.choice((2, 3))
        ths = [round(rnd.uniform(0.22, 0.30), 3) for _ in range(n)]
        cs = [a + L * (k + 1) / (n + 1) for k in range(n)]
        if sum(ths) < 0.42 * L:
            ths = [0.42 * L / n + 0.01] * n
        cuts = sorted((c - th / 2, c + th / 2) for c, th in zip(cs, ths))
        t = a
        for lo, hi in cuts:
            rows.append(([(t, far), (lo, far)], "DUVAR", None, None))
            t = hi
        rows.append(([(t, far), (a + L, far)], "DUVAR", None, None))
        for k, (c, th) in enumerate(zip(cs, ths)):
            walls.append({"id": f"w_A{k}", "level_id": "L1", "start": _rot((c, far), ang, origin),
                          "end": _rot((c, far + side * rnd.uniform(1.0, 2.0)), ang, origin), "thickness": th})
    elif kind == "box_in_band":
        bw = rnd.uniform(0.3, 0.8)
        b0 = rnd.uniform(a, a + L - bw)
        sid = f"INSERT:BX{seed}"
        face_k = side * (tk / 2.0 + rnd.uniform(-0.015, 0.005))   # against the thinner wall's face (real14's X-boxes)
        corners = [(b0, face_k), (b0 + bw, face_k), (b0 + bw, far), (b0, far)]
        rows += [([corners[k], corners[(k + 1) % 4]], "DUVAR", f"{sid}/{k}", "DUCT") for k in range(4)]
        rows.append(([corners[0], corners[2]], "DUVAR", f"{sid}/4", "DUCT"))
        expect = {"fold": True, "whole": True}
    elif kind == "fixture_lines":
        # a fixture block's short inner lines that lie on the false face (real14's shower tray 'aqz'): no face
        for k in range(rnd.randint(1, 2)):
            ln = rnd.uniform(0.2, 0.45)
            t = rnd.uniform(a, a + L - ln)
            sid = f"INSERT:T{seed}{k}"
            rows += [([(t, far), (t + ln, far)], rnd.choice(("TEFRIS", "tefriş", "SIHHI")), f"{sid}/0", "aqz"),
                     ([(t, far), (t, far + side * 0.6)], "TEFRIS", f"{sid}/1", "aqz")]
        expect = {"fold": True, "whole": True}
    elif kind == "opening_beside":
        # an opening of the thinner wall beside a short drawn piece: the piece is too short to stay, the opening goes
        # with the fold (real14: o_L1_002 beside the tray's lines)
        ow = rnd.uniform(0.8, 1.6)
        oc = rnd.uniform(a + ow / 2, a + L - ow / 2)
        b_ops = [{"id": "o_1", "level_id": "L1", "type": "opening", "wall_id": "w_K", "center": list(_rot((oc, 0), ang, origin)),
                  "width": round(ow, 3)}]
        rows.append(([(oc + ow / 2, far), (oc + ow / 2 + rnd.uniform(0.05, 0.25), far)], "DUVAR", None, None))
        expect = {"fold": True, "whole": True, "ops": b_ops}
    elif kind == "partial":
        p = round(rnd.uniform(0.35, 0.5) * L, 3)
        start_at_a = rnd.random() < 0.5
        lo, hi = (a, a + p) if start_at_a else (a + L - p, a + L)
        rows.append(([(lo, far), (hi, far)], "DUVAR", None, None))
        expect = {"fold": True, "whole": False, "kept_len": p}
    # the room on the far side, its edge on the far face (a real wall's face, or the copy's false one)
    rooms = [{"id": "r_N", "level_id": "L1", "label": "Oda", "room_type": "bedroom",
              "polygon": [list(_rot(q, ang, origin)) for q in ((a, far), (a + L, far), (a + L, far + side * 2.5),
                                                               (a, far + side * 2.5))]},
             {"id": "r_S", "level_id": "L1", "label": "Hol", "room_type": "hall",
              "polygon": [list(_rot(q, ang, origin)) for q in ((0, near), (lk, near), (lk, near - side * 2.0),
                                                               (0, near - side * 2.0))]}]
    if kind == "no_room":
        rooms = rooms[1:]
    b = {"walls": walls, "rooms": rooms, "openings": list(expect.get("ops") or [])}
    return kind, b, Drawn(_strokes(rows, ang, origin), [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]), expect, (tk, td, far)


@pytest.mark.parametrize("seed", range(len(B3_KINDS) * 8))
def test_b3_generated_wall_over_wall(seed):
    from shapely.geometry import Polygon

    from wenart.ingest.generic import twin_walls as TW
    kind, b, drawn, expect, (tk, td, far) = _b3_case(seed)
    got = TW.merge_twin_walls(b, drawn_by_level={"L1": drawn})
    ids = {w["id"] for w in b["walls"]}
    if not expect["fold"]:
        assert got == [] and "w_D" in ids, (kind, got)
        return
    assert got, kind
    folded = [m for m in b.get("walls_merged") or [] if m.get("false_face")]
    assert folded and all(m["merged_into"] == "w_K" for m in folded), kind
    room = next(r for r in b["rooms"] if r["id"] == "r_N")
    assert "r_N" in {x for m in folded for x in m.get("rooms_to_face") or []}, kind
    if expect["whole"]:
        assert "w_D" not in ids and got == ["w_D"], kind
        # the room reaches the kept wall's face: its area grows by the band
        assert Polygon(room["polygon"]).area > 2.5 * 0.0 + 0.01
    else:
        d = next(w for w in b["walls"] if w["id"] == "w_D")
        length = math.dist(d["start"], d["end"])
        assert abs(length - expect["kept_len"]) <= 0.02 and d["thickness"] == pytest.approx(td), (kind, length)
        assert all(m.get("false_face", {}).get("split_of") == "w_D" for m in folded)


def test_b3_the_reviews_probe_cases_never_fold():
    """The review's p_b3: a far face drawn inside a lift block, on a stair or furniture layer, as 4 cm dashes, or as a
    hatch boundary: never folded (the plain far line is the control)."""
    from wenart.ingest.drawn_strokes import Drawn
    from wenart.ingest.generic import twin_walls as TW
    from wenart.ingest.generic.model import Stroke

    def house():
        return {"walls": [{"id": "w_A", "level_id": "L1", "start": [0, 0], "end": [6, 0], "thickness": 0.10},
                          {"id": "w_B", "level_id": "L1", "start": [1, 0.10], "end": [4, 0.10], "thickness": 0.30}],
                "rooms": [{"id": "r_n", "level_id": "L1", "polygon": [[1, 0.25], [4, 0.25], [4, 2.0], [1, 2.0]]},
                          {"id": "r_s", "level_id": "L1", "polygon": [[0, -3], [6, -3], [6, -0.05], [0, -0.05]]}],
                "openings": []}
    base = [Stroke(id="LINE:1", kind="line", pts=[(0, -0.05), (6, -0.05)], layer="DUVAR"),
            Stroke(id="LINE:2", kind="line", pts=[(0, 0.05), (6, 0.05)], layer="DUVAR")]
    far = [(1, 0.25), (4, 0.25)]
    cases = [[Stroke(id="INSERT:9/0", kind="line", pts=far, layer="ASANSOR", block="LIFT_SHAFT")],
             [Stroke(id="LINE:3", kind="line", pts=far, layer="MERDIVEN")],
             [Stroke(id="LINE:3", kind="line", pts=far, layer="MOBILYA")],
             [Stroke(id=f"LINE:{10 + k}", kind="line", pts=[(1 + 0.25 * k, 0.25), (1.04 + 0.25 * k, 0.25)],
                     layer="DUVAR") for k in range(12)],
             [Stroke(id="HATCH:AA#0", kind="polyline", closed=True, layer="TARAMA",
                     pts=[(1, -0.05), (4, -0.05), (4, 0.25), (1, 0.25), (1, -0.05)])]]
    for extra in cases:
        b = house()
        assert TW.merge_twin_walls(b, drawn_by_level={"L1": Drawn(base + extra, [1, 0, 0, 0, 1, 0])}) == []
    b = house()
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": Drawn(base, [1, 0, 0, 0, 1, 0])}) == ["w_B"]   # the copy


# ============================================================== B4: elevation marks calibrated to the storeys
def _b4_case(seed):
    rnd = random.Random(1000 + seed)
    n = rnd.randint(4, 8)
    # half the buildings have one storey height: then every mark a storey off lands on a floor too (real10: the stair
    # house's roof a storey over the top floor, a basement no mark is printed for), the trap of a storey-off offset
    uniform = seed % 2 == 0
    h0 = round(rnd.uniform(2.8, 3.6), 2)
    basement = uniform or rnd.random() < 0.3
    heights = [h0] * n if uniform else [round(rnd.uniform(2.8, 3.6), 2) for _ in range(n)]
    z, levels = 0.0, []
    if basement:
        levels.append({"id": "L-1", "elevation": -h0 if uniform else -round(rnd.uniform(2.8, 3.4), 2)})
    for k in range(n):
        levels.append({"id": f"L{k}", "elevation": round(z, 3)})
        z += heights[k]
    top = z
    printed = rnd.choice((0.0, 0.2, 0.45, -0.15, 1.0, 2.5, -0.5))      # printed value = building z + printed
    err = rnd.uniform(-0.9, 0.9) if rnd.random() < 0.8 else 0.0           # the drawing's own mapping is off this much
    labelled = rnd.random() < 0.5
    mks, truth = [], []
    floors = list(levels)
    if uniform:
        floors = [lv for lv in floors if lv["id"] != "L-1"]               # the basement's mark not printed
    if rnd.random() < 0.35:
        floors = [lv for lv in floors if lv["id"] != "L0"]                # the ±0.00 mark not printed
    for lv in floors:
        zz = float(lv["elevation"])
        mks.append({"text": f"{zz + printed:+.2f}", "value": round(zz + printed, 2), "z": round(zz + err, 3),
                    "kind": "floor" if labelled and rnd.random() < 0.3 else None})
        truth.append(("floor", lv["id"], zz))
        if rnd.random() < 0.6:                                            # a window head over this floor
            hz = zz + rnd.uniform(2.1, 2.35)
            mks.append({"text": f"{hz + printed:+.2f}", "value": round(hz + printed, 2), "z": round(hz + err, 3),
                        "kind": None})
            truth.append(("head", None, hz))
    pz = top + rnd.uniform(0.6, 1.2)                                      # the parapet over the top floor
    mks.append({"text": f"{pz + printed:+.2f}", "value": round(pz + printed, 2), "z": round(pz + err, 3),
                "kind": "parapet" if labelled else None})
    truth.append(("parapet", None, pz))
    if uniform:                                                           # the stair house's roof, a storey up
        rz = top + h0
        mks.append({"text": f"{rz + printed:+.2f}", "value": round(rz + printed, 2), "z": round(rz + err, 3),
                    "kind": "roof" if labelled else None})
        truth.append(("roof", None, rz))
    mks.append({"text": "161.64", "value": 161.64, "z": round(161.64 + err, 3), "kind": None})   # an absolute mark
    truth.append(("absolute", None, None))
    if rnd.random() < 0.5:                                                # every mark listed twice (symbol and text)
        mks, truth = mks + copy.deepcopy(mks), truth + truth
    order = list(range(len(mks)))
    rnd.shuffle(order)                                                     # a mirrored or reordered sheet
    return levels, [mks[i] for i in order], [truth[i] for i in order], labelled


@pytest.mark.parametrize("seed", range(80))
def test_b4_generated_marks_calibration(seed):
    from wenart.sheets import elevation_data as ED
    levels, mks, truth, labelled = _b4_case(seed)
    n_floor = len({t[1] for t in truth if t[0] == "floor"})
    ED.floor_marks(mks, levels)
    for m, (what, lid, z) in zip(mks, truth):
        if what == "floor":
            if n_floor >= ED.CALIBRATE_MIN:
                assert m["level_id"] == lid and m["z"] == pytest.approx(z, abs=0.011), (seed, m, lid, z)
        elif what in ("head", "parapet", "roof"):
            assert m.get("kind") != "floor", (seed, m, what)
        if what == "parapet" and labelled:
            assert m["kind"] == "parapet"


def test_b4_the_reviews_probe_cases():
    """The review's p_b4 and real10: a missing ±0.00, window heads at storey spacing, a duplicated mark list and the
    real10 frame (offset -2.50 against a storey off -5.50) never shift the floors by a storey."""
    from wenart.sheets import elevation_data as ED
    lv = [{"id": f"L{k}", "elevation": 3.0 * k} for k in range(4)]

    def run(values, zdrawn=None, kinds=None):
        mks = [{"text": f"{v:+.2f}", "value": v, "z": (zdrawn[i] if zdrawn else v), "kind": (kinds[i] if kinds else None)}
               for i, v in enumerate(values)]
        ED.floor_marks(mks, lv)
        return [(m.get("kind"), m.get("level_id"), m["z"]) for m in mks]
    assert run([3, 6, 9, 12])[:3] == [("floor", "L1", 3.0), ("floor", "L2", 6.0), ("floor", "L3", 9.0)]
    got = run([2.1, 5.1, 8.1, 3, 6])
    assert [g[0] for g in got[:3]] == ["other"] * 3 and got[3][:2] == ("floor", "L1") and got[4][:2] == ("floor", "L2")
    r10 = [{"id": f"L{k}", "elevation": 3.0 * k} for k in range(-2, 8)]
    vals = [2.5, 5.5, 8.5, 11.5, 14.5, 17.5, 20.5, 23.5, 26.5, -0.5, 3.3, 6.3]
    mks = [{"text": f"{v:+.2f}", "value": v, "z": v - 2.5, "kind": None} for v in vals] * 2
    ED.floor_marks(mks, r10)
    by = {m["text"]: m for m in mks}
    assert by["+26.50"]["z"] == pytest.approx(24.0) and by["+26.50"]["kind"] == "other"
    assert by["-0.50"]["level_id"] == "L-1" and by["+2.50"]["level_id"] == "L0"


class _T:
    def __init__(self, tid, text, x, y, h):
        self.id, self.text, self.point, self.height = tid, text, (x, y), h


LABELS = (("PARAPET", "parapet"), ("SAÇAK", "eaves"), ("MAHYA", "ridge"), ("(ÇATI ARASI PİYESİ )", "floor"),
          ("TABİİ ZEMİN", "ground"), ("SUBASMAN", "plinth"))


@pytest.mark.parametrize("seed", range(60))
def test_b4_generated_stacked_labels(seed):
    """A mark's label written under its value (the usual way: real17's 'PARAPET' under '+13.00'), over it, or on its
    line names what it marks; a label further away, or another mark's value, does not."""
    from wenart.sheets import elevation_data as ED
    rnd = random.Random(2000 + seed)
    h = rnd.uniform(5.0, 15.0)
    x, y = rnd.uniform(-1e5, 1e5), rnd.uniform(-1e5, 1e5)
    t = _T("T0", f"{rnd.uniform(-3, 30):+.2f}", x, y, h)
    word, kind = rnd.choice(LABELS)
    where = ("under", "over", "line", "far", "under_value")[seed % 5]
    texts = [t]
    sx = x + rnd.uniform(-0.3, 0.3) * h * (1 if rnd.random() < 0.5 else -1)
    if where == "under":
        texts.append(_T("T1", word, sx, y - rnd.uniform(0.9, 1.7) * h, 0.6 * h))
    elif where == "over":
        texts.append(_T("T1", word, sx, y + rnd.uniform(0.9, 1.7) * h, 0.6 * h))
    elif where == "line":
        texts.append(_T("T1", word, x + rnd.choice((-1, 1)) * rnd.uniform(2, 10) * h, y + rnd.uniform(-0.5, 0.5) * h,
                        0.6 * h))
    elif where == "far":
        texts.append(_T("T1", word, sx, y - rnd.uniform(2.6, 6.0) * h, 0.6 * h))
    else:                                       # another mark's value stacked under: no label; its own label further
        texts.append(_T("T1", "+12.50", sx, y - rnd.uniform(0.9, 1.6) * h, h))
        texts.append(_T("T2", word, sx, y - rnd.uniform(2.6, 3.5) * h, 0.6 * h))
    labels = ED.mark_labels(t, texts)
    got = ED.mark_kind([t.text] + [o.text for o in labels])
    if where in ("under", "over", "line"):
        assert got is not None and got[0] == kind, (where, word, got)
    else:
        assert got is None, (where, word, got)


# ============================================================== B5: the stair's well beyond its turn (to_building)
B5_KINDS = ("well", "door", "open_side", "walled_side", "inner_window", "outer_window", "landing_short",
            "landing_deep")


def _b5_case(seed):
    rnd = random.Random(3000 + seed)
    kind = B5_KINDS[seed % len(B5_KINDS)]
    W = round(rnd.uniform(2.2, 3.0), 3)                    # the stair room's width (two flights)
    fw = round(W / 2.0 - 0.05, 3)                          # each flight's width
    x0, y0 = round(rnd.uniform(-30, 30), 3), round(rnd.uniform(-30, 30), 3)
    oy0, oy1 = 1.0, 1.0 + round(rnd.uniform(2.0, 3.2), 3)  # the stair's opening (its flights)
    land = round(rnd.uniform(0.4, 0.7), 3) if kind.startswith("landing") else 0.0
    if kind == "landing_short":
        part = round(max(0.35, fw - land + rnd.uniform(-0.2, 0.1)), 3)
    elif kind == "landing_deep":
        part = round(fw - land + rnd.uniform(0.6, 1.4), 3)
    else:
        part = round(rnd.uniform(0.9, 2.5), 3)
    top = oy1 + land + part                                 # the room's end wall
    back = 0.25 if rnd.random() < 0.5 else 0.0              # a landing polygon that begins a tread early (real14)
    room = [[x0, y0], [x0 + W, y0], [x0 + W, y0 + top], [x0, y0 + top]]
    hole = [[x0, y0 + oy0], [x0 + W, y0 + oy0], [x0 + W, y0 + oy1 + land], [x0, y0 + oy1 + land]]
    b = {"levels": [{"id": "L1", "elevation": 3.0}, {"id": "L2", "elevation": 6.0}],
         "rooms": [{"id": "r", "level_id": "L2", "label": "Merdiven", "room_type": "stair", "polygon": room}],
         "openings": [{"id": "d_in", "level_id": "L2", "type": "door", "center": [x0 + W / 2, y0 - 0.1], "width": 1.0}],
         "walls": [{"id": "w_e", "level_id": "L2", "start": [x0 + W + 0.1, y0], "end": [x0 + W + 0.1, y0 + top],
                    "thickness": 0.2, "exterior": True},
                   {"id": "w_n", "level_id": "L2", "start": [x0, y0 + top + 0.1], "end": [x0 + W, y0 + top + 0.1],
                    "thickness": 0.2, "exterior": True}],
         "furniture": [{"id": "f_L1", "level_id": "L1", "type": "stair", "build": True,
                        "footprint": {"center": [x0 + W / 2, y0 + (oy0 + oy1) / 2], "size": [W, oy1 - oy0],
                                      "rotation_deg": 0.0},
                        "stair": {"flights": [{"start": [x0 + fw / 2, y0 + oy0], "end": [x0 + fw / 2, y0 + oy1],
                                               "width": fw},
                                              {"start": [x0 + W - fw / 2, y0 + oy1], "end": [x0 + W - fw / 2, y0 + oy0],
                                               "width": fw}],
                                  **({"landing": {"polygon": [[x0, y0 + oy1 - back], [x0 + W, y0 + oy1 - back],
                                                              [x0 + W, y0 + oy1 + land], [x0, y0 + oy1 + land]],
                                                  "depth": land + back}} if land else {})}}],
         "slabs": [{"id": "sl_L2", "above_level_id": "L2", "openings": [
             {"id": "sv_L2_001", "kind": "stair_void", "furniture_id": "f_L1", "polygon": hole}]}]}
    py = y0 + oy1 + land + part / 2
    if kind == "door":
        b["openings"].append({"id": "d_p", "level_id": "L2", "type": "door", "center": [x0 - 0.1, py], "width": 0.9})
    elif kind in ("open_side", "walled_side"):
        b["rooms"].append({"id": "r_hall", "level_id": "L2", "label": "Hol", "room_type": "hall",
                           "polygon": [[x0 - 3.0, y0 + oy1 + land], [x0, y0 + oy1 + land], [x0, y0 + top],
                                       [x0 - 3.0, y0 + top]]})
        if kind == "walled_side":
            b["walls"].append({"id": "w_w", "level_id": "L2", "start": [x0, y0 + oy1 + land - 0.2],
                               "end": [x0, y0 + top + 0.2], "thickness": 0.12})
    elif kind in ("inner_window", "outer_window"):
        b["walls"].append({"id": "w_w", "level_id": "L2", "start": [x0 - 0.06, y0], "end": [x0 - 0.06, y0 + top],
                           "thickness": 0.12, "exterior": kind == "outer_window"})
        b["openings"].append({"id": "o_w", "level_id": "L2", "type": "window", "wall_id": "w_w",
                              "center": [x0 - 0.06, py], "width": round(rnd.uniform(0.6, 1.2), 2)})
    return kind, b, part, land, fw


@pytest.mark.parametrize("seed", range(len(B5_KINDS) * 8))
def test_b5_generated_stair_wells(seed):
    from shapely.geometry import Polygon

    from wenart.sheets import to_building as TB
    kind, b, part, land, fw = _b5_case(seed)
    got = TB.stair_well_parts(b)
    voids = [o for o in b["slabs"][0]["openings"] if o.get("rule") == TB.WELL_RULE]
    if kind in ("door", "open_side", "inner_window"):
        assert got == [] and voids == [], (kind, got)
    elif kind in ("well", "walled_side", "outer_window"):
        assert len(voids) == 1 and voids[0]["area_m2"] >= TB.WELL_PART_MIN_M2, (kind, got)
    elif kind == "landing_short":
        assert voids == [] and len(got) == 1 and got[0]["rule"] == TB.WELL_LANDING_RULE, (kind, part, land, fw, got)
        st = b["furniture"][0]["stair"]
        assert st["landing"]["depth"] == pytest.approx(land + part, abs=0.01) and st["drawn_landing"]["depth"] >= land - 1e-9
        hole = Polygon(b["slabs"][0]["openings"][0]["polygon"])
        assert hole.area == pytest.approx(Polygon(b["rooms"][0]["polygon"]).area - 1.0 * (
            max(p[0] for p in b["rooms"][0]["polygon"]) - min(p[0] for p in b["rooms"][0]["polygon"])), abs=0.05)
    else:                                                 # landing_deep: a well, and a finding beside the landing
        assert len(voids) == 1 and voids[0].get("beside_landing") == "f_L1" and "finding" in voids[0]["reason"]


# ============================================================== B6: drawn flues and shafts (generic.flues)
B6_KINDS = ("flue_layer", "flue_word", "twin_cells", "shaft_cross", "no_word", "furniture_layer", "column_layer",
            "sanitary_layer", "hatched", "plain_box", "one_drawing", "one_height")


def _b6_case(seed):
    from wenart.ingest.drawn_strokes import Drawn
    from wenart.ingest.generic.model import Stroke
    rnd = random.Random(4000 + seed)
    kind = B6_KINDS[seed % len(B6_KINDS)]
    s = round(rnd.uniform(0.2, 0.5), 3)
    cells = rnd.choice((2, 3)) if kind == "twin_cells" else 1
    c = (round(rnd.uniform(-20, 20), 3), round(rnd.uniform(-20, 20), 3))
    long_x = rnd.random() < 0.5
    w, d = (s * cells, s) if long_x else (s, s * cells)
    x0, y0 = c[0] - w / 2, c[1] - d / 2
    layer = {"flue_layer": rnd.choice(("baca", "BACA", "Baca-Şaft", "FLUE")), "furniture_layer": "MOBILYA",
             "column_layer": rnd.choice(("S-COLS", "KOLON")), "sanitary_layer": "SIHHI TESISAT"}.get(kind, "0")
    word = kind in ("flue_word", "twin_cells", "shaft_cross", "furniture_layer", "column_layer", "sanitary_layer",
                    "hatched", "plain_box", "one_drawing", "one_height")
    rows = [[(x0, y0), (x0 + w, y0)], [(x0 + w, y0), (x0 + w, y0 + d)], [(x0 + w, y0 + d), (x0, y0 + d)],
            [(x0, y0 + d), (x0, y0)]]
    for k in range(cells):
        if long_x:
            a, bb = (x0 + k * s, y0), (x0 + (k + 1) * s, y0 + d)
            if k:
                rows.append([(x0 + k * s, y0), (x0 + k * s, y0 + d)])
        else:
            a, bb = (x0, y0 + k * s), (x0 + w, y0 + (k + 1) * s)
            if k:
                rows.append([(x0, y0 + k * s), (x0 + w, y0 + k * s)])
        if kind != "plain_box":
            rows.append([a, bb])
        if kind == "shaft_cross":
            rows.append([(a[0], bb[1]), (bb[0], a[1])])
    if kind == "hatched":
        rows += [[(x0 + w * k / 9, y0 + 0.01), (x0 + w * k / 9, y0 + d - 0.01)] for k in range(1, 9)]
    strokes = [Stroke(id=f"LINE:{k}", kind="line", pts=r, layer=layer) for k, r in enumerate(rows)]
    drawn = Drawn(strokes, [1.0, 0.0, 0.0, 0.0, 1.0, 0.0])
    n = rnd.randint(2, 5)
    levels = [{"id": f"L{k}", "elevation": 3.0 * k} for k in range(n)]
    region = {f"L{k}": f"r{k % 2}" for k in range(n)}
    if kind == "one_drawing":
        region = {f"L{k}": "r0" for k in range(n)}
    if kind == "one_height":
        levels = [{"id": "L0", "elevation": 3.0}, {"id": "L0b", "elevation": 3.0}]
        region = {"L0": "r0", "L0b": "r1"}
    pieces = [{"id": f"f_{lv['id']}", "level_id": lv["id"], "type": "unknown", "source": "from_documents",
               "type_method": "none", "footprint": {"center": list(c), "size": [w, d], "rotation_deg": 0.0},
               "drawn_signs": {}, "evidence": [{"entity": "LWPOLYLINE:1"}]} for lv in levels]
    texts = {lv["id"]: ([(rnd.choice(("BACA", "ŞAFT", "Havalandırma", "BACA 25x25")),
                          (c[0] + rnd.uniform(-0.3, 0.3), c[1] + (d / 2 + rnd.uniform(0.05, 0.3))))] if word else [])
             for lv in levels}
    b = {"levels": levels, "furniture": pieces}
    return kind, b, {lv["id"]: drawn for lv in levels}, region, texts, cells


@pytest.mark.parametrize("seed", range(len(B6_KINDS) * 6))
def test_b6_generated_flue_stacks(seed):
    from wenart.ingest.generic import flues as FL
    kind, b, drawn, region, texts, cells = _b6_case(seed)
    got = FL.stacks(b, drawn, region, texts)
    if kind in ("flue_layer", "flue_word", "twin_cells"):
        assert len(got) == 1 and got[0]["kind"] == "flue" and got[0]["cells"] == cells, (kind, got)
        assert sorted(got[0]["pieces"]) == sorted(f["id"] for f in b["furniture"])
    elif kind == "shaft_cross":
        assert len(got) == 1 and got[0]["kind"] == "shaft", (kind, got)
    else:
        assert got == [], (kind, got)


def test_b6_a_cell_read_inside_a_twin_box_goes_with_it():
    """real14's fs_003: the twin 'baca' box (0.50 x 0.25) on every storey, one of its cells also read as a piece on some:
    one stack through every storey, the cell pieces with it."""
    from wenart.ingest.drawn_strokes import Drawn
    from wenart.ingest.generic import flues as FL
    from wenart.ingest.generic.model import Stroke
    rows = [[(8.621, 4.875), (9.121, 4.875)], [(9.121, 4.875), (9.121, 5.125)], [(9.121, 5.125), (8.621, 5.125)],
            [(8.621, 5.125), (8.621, 4.875)], [(8.871, 4.875), (8.871, 5.125)], [(8.621, 4.875), (8.871, 5.125)],
            [(8.871, 4.875), (9.121, 5.125)]]
    drawn = Drawn([Stroke(id=f"LINE:{k}", kind="line", pts=r, layer="baca") for k, r in enumerate(rows)],
                  [1, 0, 0, 0, 1, 0])
    levels = [{"id": f"L{k}", "elevation": 3.0 * k} for k in range(1, 7)]

    def piece(pid, lid, c, size):
        return {"id": pid, "level_id": lid, "type": "unknown", "source": "from_documents", "type_method": "none",
                "footprint": {"center": list(c), "size": list(size), "rotation_deg": 0.0}, "drawn_signs": {},
                "evidence": [{"entity": "LWPOLYLINE:1"}]}
    furn = [piece(f"f_{lv['id']}_083", lv["id"], (8.871, 5.0), (0.5, 0.25)) for lv in levels]
    furn += [piece("f_L3_084", "L3", (8.996, 5.0), (0.25, 0.25))]
    got = FL.stacks({"levels": levels, "furniture": furn}, {lv["id"]: drawn for lv in levels},
                    {lv["id"]: f"r{lv['id']}" for lv in levels})
    assert len(got) == 1 and got[0]["cells"] == 2 and len(got[0]["levels"]) == 6 and "f_L3_084" in got[0]["pieces"]


# ============================================================== B7: the floor hatch round fixture blocks (symbols)
@pytest.mark.parametrize("seed", range(60))
def test_b7_generated_hatch_round_fixture_blocks(seed):
    from wenart.ingest.generic import symbols as SY
    from wenart.ingest.generic.model import Stroke
    rnd = random.Random(5000 + seed)
    names = rnd.sample(["Hela-2", "Lav-1", "Dus-1", "Klozet", "Lavabo", "LAV_45"], rnd.randint(2, 3))
    W, D = rnd.uniform(1.4, 2.6), rnd.uniform(0.9, 1.6)

    def ring(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    strokes = [Stroke(id=f"HATCH:{seed:X}#0", kind="polyline", pts=ring(0, 0, W, D), closed=True,
                      layer=rnd.choice(("tarama", "TARAMA ISLAK ZEMIN", "HATCH")))]
    x = 0.08
    for k, nm in enumerate(names):
        bw, bd = rnd.uniform(0.38, 0.6), rnd.uniform(0.35, 0.62)
        if x + bw > W - 0.05:
            break
        y = rnd.uniform(0.05, D - bd - 0.05)
        strokes.append(Stroke(id=f"INSERT:B{seed}{k}/0", kind="polyline", pts=ring(x, y, x + bw, y + bd), closed=True,
                              layer="0", block=nm))
        x += bw + rnd.uniform(0.1, 0.3)
    placed = [s.block for s in strokes if s.block]
    for k in range(rnd.randint(0, 2)):                    # wall stubs the hatch caught
        sx = rnd.choice((0.0, W))
        strokes.append(Stroke(id=f"LINE:S{k}", kind="line", pts=[(sx, 0.0), (sx, rnd.uniform(0.02, 0.14))],
                              layer="DUVAR"))
    table, _src = SY.load_size_table()
    parts = SY.split_composite(SY.Cluster(SY._segments(strokes, set())), table)
    if len(placed) >= 2:
        assert sorted(SY._block_chain(p) for p, _n in parts) == sorted(placed), (placed, parts)
        assert not any(any(s.id.startswith("HATCH:") for s in p.segs) for p, _n in parts)


# ============================================================== B8: the wet review's risks (wet_fixtures, infer)
def _dec(size, c, texts=(), **signs):
    from shapely.geometry import Polygon

    from wenart.furniture import wet_fixtures as WF
    room = Polygon([(0, 0), (2.6, 0), (2.6, 2.2), (0, 2.2)])
    cand = {"center": list(c), "size": list(size), "rotation_deg": 0.0, "signs": dict(signs),
            "texts": [{"text": t, "pos": list(c)} for t in texts]}
    d = WF.decide(cand, WF.Context(room_poly=room, wet=True, missing=frozenset({"bath", "basin", "wc"})))
    return d.type if d.decided else None


@pytest.mark.parametrize("seed", range(60))
def test_b8_generated_trays_tubs_and_boxes(seed):
    """(a) an X with a drain on a square smaller than any tray (0.67 m) is never a shower; a tray-sized square is;
    (b) a walk-in tray with falls to its drain is a shower, a tub with a bath screen's diagonal a bathtub."""
    rnd = random.Random(6000 + seed)
    case = seed % 4
    if case == 0:
        s = round(rnd.uniform(0.40, 0.64), 3)
        c = (2.6 - s / 2 - rnd.uniform(0, 0.05), s / 2 + rnd.uniform(0, 0.05))
        assert _dec((s, s), c, drain=True, cross=True) != "shower", s
    elif case == 1:
        s = round(rnd.uniform(0.75, 1.2), 3)
        assert _dec((s, s), (s / 2, 2.2 - s / 2), drain=True, cross=True) == "shower", s
    elif case == 2:
        L, W = round(rnd.uniform(1.55, 1.85), 3), round(rnd.uniform(0.78, 0.92), 3)
        assert _dec((L, W), (L / 2, 2.2 - W / 2), drain=True, diagonal=True, falls=True) == "shower", (L, W)
    else:
        L, W = round(rnd.uniform(1.6, 1.85), 3), round(rnd.uniform(0.70, 0.80), 3)
        assert _dec((L, W), (L / 2, 2.2 - W / 2), drain=True, diagonal=True) == "bathtub", (L, W)


@pytest.mark.parametrize("seed", range(60))
def test_b8_generated_words_in_boxes(seed):
    """(d) a floor boiler's or tank's word names an about square box up to 0.9 m, a wall-hung heater's never; (e) a bay
    label vetoes a sink only on a bay-sized outline."""
    from wenart.furniture import infer as IF
    from wenart.furniture import wet_fixtures as WF
    rnd = random.Random(7000 + seed)
    if seed % 2 == 0:
        s = round(rnd.uniform(0.5, 0.88), 3)
        floor_word = rnd.choice(("BOYLER", "KAZAN", "SICAK SU", "BOILER", "Sıcak Su Deposu"))
        wall_word = rnd.choice(("E.ŞOFBEN", "KOMBİ", "TERMOSİFON"))
        got = WF.text_names([{"text": floor_word}], [s, round(s * rnd.uniform(0.85, 1.0), 3)], {})[0]
        assert got == ["technical"], (floor_word, s, got)
        s2 = round(rnd.uniform(0.67, 0.88), 3)          # a floor tank's size, over a wall-hung heater's 0.65 m
        got = WF.text_names([{"text": wall_word}], [s2, s2], {})[0]
        assert "technical" not in got, (wall_word, got)
    else:
        bay = (round(rnd.uniform(0.5, 1.3), 2), round(rnd.uniform(0.45, 0.68), 2))
        run = (round(rnd.uniform(1.8, 3.5), 2), round(rnd.uniform(0.58, 0.65), 2))
        texts = [rnd.choice(("Ç.M.", "B.M.", "ÇM"))]

        def veto(size):
            f = {"id": "f", "type": "unknown", "footprint": {"center": [1, 1], "size": list(size), "rotation_deg": 0.0},
                 "drawn_texts": [{"id": "T0", "text": t, "pos": [1, 1]} for t in texts]}
            return IF.text_vetoes(f, "sink_kitchen")
        assert veto(bay) and not veto(run), (bay, run, texts)


HOSTS = ("kitchen_counter", "kitchen_island", "cabinet", "wardrobe", "rug", "sideboard", "bathroom_vanity")
WORDS = (("Ç.M.", "washing_machine"), ("ÇAMAŞIR MAK.", "washing_machine"), ("LAVABO", "washbasin"),
         ("WC", "toilet"), ("KÜVET", "bathtub"), ("DUŞ", "shower"))


@pytest.mark.parametrize("seed", range(70))
def test_b8_generated_host_rule(seed):
    """(g) only a washing machine (or a dishwasher) in a kitchen counter run's or island's bay is built over; a basin, a
    WC, a tub, a shower, or any box in another piece stands on its own (the review's p_b8g among them)."""
    from wenart.furniture import infer as IF
    rnd = random.Random(8000 + seed)
    host_type = HOSTS[seed % len(HOSTS)]
    word, ftype = WORDS[(seed // len(HOSTS)) % len(WORDS)]
    size = {"washing_machine": (0.6, 0.58), "washbasin": (0.55, 0.45), "toilet": (0.4, 0.6), "bathtub": (1.7, 0.75),
            "shower": (0.9, 0.9)}[ftype]
    hs = (max(size[0] + 0.4, rnd.uniform(1.2, 3.0)), max(size[1] + 0.05, rnd.uniform(0.6, 0.9)))
    c = (rnd.uniform(0.9, 1.5), rnd.uniform(0.6, 0.9))

    def piece(pid, typ, cc, s, texts=()):
        return {"id": pid, "level_id": "L1", "room_id": "r_b", "type": typ, "source": "from_documents", "build": True,
                "type_method": "block_name" if typ != "unknown" else "none",
                "footprint": {"center": list(cc), "size": list(s), "rotation_deg": 0.0},
                "drawn_texts": [{"id": f"T{k}", "text": t, "pos": list(cc)} for k, t in enumerate(texts)],
                "evidence": [{"file": "x.dwg", "entity": "LWPOLYLINE:1", "layer": "TEFRIS"}]}
    rooms = [{"id": "r_b", "level_id": "L1", "label": "Oda", "room_type": "kitchen",
              "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}]
    host = piece("f_host", host_type, c, hs)
    box = piece("f_box", "unknown", (c[0] + rnd.uniform(-0.2, 0.2), c[1]), size, [word])
    b = {"rooms": rooms, "furniture": [host, box], "openings": [], "walls": [], "levels": [], "project": {}}
    got = IF.type_by_code(b, box)
    if got is None:
        return                                            # the outline does not fit the word's type: not named
    assert got["type"] == ftype
    bay = ftype in IF.BAY_APPLIANCES and host_type in IF.BAY_HOSTS
    assert bool(got.get("in_counter")) == bay and (got.get("build") is False) == bay, (word, host_type, got)


# ============================================================== R22: copied storeys against the section (typical_check)
@pytest.mark.parametrize("seed", range(60))
def test_r22_generated_dropped_room_keeps_shared_and_asserted_windows(seed):
    """A room the section removes goes with its pieces, its doors and its own outer windows; a window on a wall it shares
    with a room that stays, and a window a correction of the user asserts, stay (the review, 6: real10 L0's kitchen
    windows win_L0_031 / 032)."""
    from wenart.sheets import typical_check as TCK
    rnd = random.Random(9000 + seed)
    walled = seed % 2 == 0                               # the openings name their walls (the reading's wall_id)
    W, D = rnd.uniform(2.0, 4.5), rnd.uniform(2.0, 4.0)
    x0, y0 = rnd.uniform(-20, 20), rnd.uniform(-20, 20)
    side = rnd.choice(("left", "right"))
    ts = round(rnd.uniform(0.12, 0.32), 3) if walled else 0.15     # the shared wall's thickness
    gone = [[x0, y0], [x0 + W, y0], [x0 + W, y0 + D], [x0, y0 + D]]
    nx = (x0 - 3.0 - ts, x0 - ts) if side == "left" else (x0 + W + ts, x0 + W + 3.0 + ts)
    mate = [[nx[0], y0], [nx[1], y0], [nx[1], y0 + D], [nx[0], y0 + D]]
    sx = x0 - ts / 2 if side == "left" else x0 + W + ts / 2   # the shared wall's axis
    fx = x0 + W + 0.1 if side == "left" else x0 - 0.1          # the room's own outer wall
    into = (1 if side == "left" else -1) * (rnd.uniform(0.0, 0.45) if walled else 0.0)   # real10: a centre off its wall
    ops = [{"id": "win_shared", "level_id": "L0", "type": "window", "center": [sx + into, y0 + rnd.uniform(0.6, D - 0.6)],
            "width": 1.0},
           {"id": "win_own", "level_id": "L0", "type": "window", "center": [fx, y0 + rnd.uniform(0.6, D - 0.6)],
            "width": 1.0},
           {"id": "d_shared", "level_id": "L0", "type": "door", "center": [sx, y0 + D / 2], "width": 0.9},
           {"id": "win_user", "level_id": "L0", "type": "window", "center": [x0 + W / 2, y0 - 0.1], "width": 1.2}]
    walls = []
    if walled:
        walls = [{"id": "w_s", "level_id": "L0", "start": [sx, y0], "end": [sx, y0 + D], "thickness": ts},
                 {"id": "w_o", "level_id": "L0", "start": [fx, y0], "end": [fx, y0 + D], "thickness": 0.2,
                  "exterior": True},
                 {"id": "w_f", "level_id": "L0", "start": [min(nx[0], x0) - 0.2, y0 - 0.1],
                  "end": [max(nx[1], x0 + W) + 0.2, y0 - 0.1], "thickness": 0.2, "exterior": True}]
        for o, wid in zip(ops, ("w_s", "w_o", "w_s", "w_f")):
            o["wall_id"] = wid
        # a facade window of the removed room on the long facade wall it shares with the mate: removed
        ops.append({"id": "win_facade", "level_id": "L0", "type": "window", "wall_id": "w_f",
                    "center": [x0 + W * (0.25 if side == "right" else 0.75), y0 - 0.1], "width": 0.6})
    b = {"rooms": [{"id": "r_gone", "level_id": "L0", "polygon": gone}, {"id": "r_mate", "level_id": "L0",
                                                                        "polygon": mate}],
         "furniture": [{"id": "f_in", "level_id": "L0", "room_id": "r_gone",
                        "footprint": {"center": [x0 + W / 2, y0 + D / 2], "size": [0.5, 0.5], "rotation_deg": 0}}],
         "walls": walls, "openings": ops}
    keep = {"C9": [(x0 + W / 2 + rnd.uniform(-0.1, 0.1), y0 - 0.1)]}
    done = TCK._drop_room(b, b["rooms"][0], None, "test", {}, keep)
    left = {o["id"] for o in b["openings"]}
    assert left == {"win_shared", "win_user"}, (side, walled, left)
    assert done["kept_openings"]["win_user"] == "C9" and done["kept_openings"]["win_shared"] == "shared wall with r_mate"
    assert [f["id"] for f in b["furniture"]] == [] and {r["id"] for r in b["rooms"]} == {"r_mate"}


# ============================================================== B1: truth scope keeps the entry numbers (truth)
@pytest.mark.parametrize("seed", range(50))
def test_b1_generated_scope_keeps_entry_numbers(seed, tmp_path):
    from wenart.reading_check import truth as TR
    rnd = random.Random(10000 + seed)
    lv = [f"L{k}" for k in range(rnd.randint(2, 7))]
    ops = []
    for lid in lv:
        for _ in range(rnd.randint(1, 3)):
            ops.append({"op": "add", "kind": "door", "level": lid,
                        "center": [round(rnd.uniform(0, 9), 2), round(rnd.uniform(0, 9), 2)], "width": 0.9})
    scope = sorted(rnd.sample(lv, rnd.randint(1, len(lv))), key=lv.index)
    rec = {"id": "C1", "date": "2026-11-04", "project": "real10", "level": lv[0], "place": {"x": 1.0, "y": 1.0},
           "element_kind": "door", "reader_answer": "no door", "right_answer": "a door", "user_words": "a door here",
           "lesson": None, "note": "test", "source": "user_review", "status": "accepted", "placeable": True,
           "reader_ids": [f"d_{lid}_00{k}" for k, lid in enumerate(lv)],
           "truth_action": {"op": "add", "kind": "door", "elements": ops}}
    store = tmp_path / "corr.jsonl"
    store.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    args = SimpleNamespace(project="real10", correction="C1", levels=",".join(scope), text="only there",
                           why="the user's answer", date="2026-11-30", question="here too?")
    code, msg = TR.scope(args, corrections=store, truth_dir=tmp_path / "truth", accepted_dir=tmp_path / "acc",
                         baseline_dir=tmp_path / "base", projects_dir=ROOT / "projects")
    assert code == 0, msg
    new = json.loads(store.read_text(encoding="utf-8").splitlines()[0])
    kept = [n for n, o in enumerate(ops, 1) if o["level"] in scope]
    dropped = [n for n, o in enumerate(ops, 1) if o["level"] not in scope]
    flags = [bool(o.get(TR.SCOPE_OFF)) for o in TR.record_ops(new)]
    assert [n for n, f in enumerate(flags, 1) if f] == dropped and len(flags) == len(ops)
    built = json.loads((tmp_path / "truth" / "real10.json").read_text(encoding="utf-8"))
    ids = sorted(int(e["id"].rsplit("_", 1)[1]) for lvl in built["per_level"].values() for v in lvl.values()
                 if isinstance(v, list) for e in v if isinstance(e, dict) and e.get("correction") == "C1")
    assert ids == kept                                     # the kept operations keep their numbers
    assert TR.moved_ops(new)[-1]["old_numbers"] == dropped
    assert all(TR._id_level(h) in scope for h in new["reader_ids"])


# ============================================================== follow-ups: roof hip ends, eaves, chimney, U40
class _Region:
    def __init__(self, rid, strokes, mpu=0.01):
        self.id, self._strokes, self.metres_per_unit, self.file = rid, strokes, mpu, "x.dwg"

    def strokes(self):
        return self._strokes


@pytest.mark.parametrize("seed", range(60))
def test_followup_c_generated_hip_ends(seed):
    """A roof plan's hip lines from the corners of an end to the ridge's end name that end hipped (real17: south);
    slope arrows and a lone diagonal name nothing."""
    from wenart.ingest.generic.model import Stroke
    from wenart.sheets import exterior as EX
    rnd = random.Random(11000 + seed)
    W, D = rnd.uniform(8.0, 20.0), rnd.uniform(6.0, 14.0)
    if W < D + 1.0:
        W = D + rnd.uniform(1.0, 6.0)
    ridge_x = rnd.random() < 0.5                          # the ridge along x (ends west / east) or along y
    if not ridge_x:
        W, D = D, W
    x0, y0 = rnd.uniform(-1e5, 1e5), rnd.uniform(-1e5, 1e5)
    ends = {0: [], 1: ["west"] if ridge_x else ["south"], 2: ["east"] if ridge_x else ["north"],
            3: ["east", "west"] if ridge_x else ["north", "south"]}[seed % 4]
    u = 100.0                                             # page units per metre (mpu 0.01)
    rows = [[(x0, y0), (x0 + W * u, y0)], [(x0 + W * u, y0), (x0 + W * u, y0 + D * u)],
            [(x0 + W * u, y0 + D * u), (x0, y0 + D * u)], [(x0, y0 + D * u), (x0, y0)]]
    half = (D if ridge_x else W) / 2.0
    for e in ends:
        if e == "west":
            apex = (x0 + half * u, y0 + D * u / 2)
            rows += [[(x0, y0), apex], [(x0, y0 + D * u), apex]]
        elif e == "east":
            apex = (x0 + (W - half) * u, y0 + D * u / 2)
            rows += [[(x0 + W * u, y0), apex], [(x0 + W * u, y0 + D * u), apex]]
        elif e == "south":
            apex = (x0 + W * u / 2, y0 + half * u)
            rows += [[(x0, y0), apex], [(x0 + W * u, y0), apex]]
        else:
            apex = (x0 + W * u / 2, y0 + (D - half) * u)
            rows += [[(x0, y0 + D * u), apex], [(x0 + W * u, y0 + D * u), apex]]
    for _ in range(rnd.randint(1, 4)):                    # slope arrows: short diagonals
        ax, ay = x0 + rnd.uniform(1, W - 1) * u, y0 + rnd.uniform(1, D - 1) * u
        rows += [[(ax, ay), (ax + 40, ay + 40)], [(ax, ay), (ax + 40, ay - 40)]]
    if rnd.random() < 0.5:                                # a lone long diagonal (a valley of a dormer, a cut)
        rows.append([(x0 + 0.2 * W * u, y0 + 0.2 * D * u), (x0 + 0.5 * W * u, y0 + 0.6 * D * u)])
    strokes = [Stroke(id=f"LINE:{k}", kind="line", pts=r, layer="CATI") for k, r in enumerate(rows)]
    got = EX.hip_ends_of([_Region("r8", strokes)])
    if not ends:
        assert got is None, got
    else:
        assert got is not None and got["names"] == sorted(ends), (ends, got)


@pytest.mark.parametrize("seed", range(60))
def test_followup_a_generated_elevation_eaves(seed):
    """The build takes the elevations' eaves only where the roof has no drawn eaves height; a drawn one more than
    0.30 m off is kept and the conflict listed."""
    from wenart.blender import roof as RF
    rnd = random.Random(12000 + seed)
    v = round(rnd.uniform(3.0, 20.0), 3)
    case = seed % 4
    roof = {"eaves_from_elevation": {"value": v, "kind": "parapet", "mark": "+13.00", "evidence": []}}
    if case == 1:
        roof["eaves_height"] = {"value": round(v - rnd.uniform(0.5, 2.0), 3), "method": "assumed"}
    elif case == 2:
        roof["eaves_height"] = {"value": round(v + rnd.choice((-1, 1)) * rnd.uniform(0.31, 2.0), 3),
                                "method": "vector"}
    elif case == 3:
        roof["eaves_height"] = {"value": round(v + rnd.uniform(-0.29, 0.29), 3), "method": "vector"}
    out, note = RF.elevation_eaves(roof)
    if case in (0, 1):
        assert out["eaves_height"]["value"] == pytest.approx(v) and out["eaves_height"]["source"] == "elevation"
        assert note["field"] == "eaves_from_elevation"
    elif case == 2:
        assert out["eaves_height"] == roof["eaves_height"] and note["field"] == "conflict"
    else:
        assert out is roof and note is None


@pytest.mark.parametrize("seed", range(60))
def test_followup_b_generated_flue_stacks_as_chimney_sources(seed):
    from wenart.blender import chimney as CH
    rnd = random.Random(13000 + seed)
    stacks = []
    for k in range(rnd.randint(1, 4)):
        lv = [f"L{j}" for j in range(rnd.randint(1, 3), rnd.randint(4, 8))]
        stacks.append({"id": f"fs_{k:03d}", "kind": rnd.choice(("flue", "shaft")), "levels": lv,
                       "center": [round(rnd.uniform(0, 20), 3), round(rnd.uniform(0, 20), 3)], "size": [0.25, 0.25],
                       "rotation_deg": 0.0, "evidence": [{"file": "x.dwg", "method": "vector", "entity": "E"}]})
    got = [s for s in CH.drawn_sources({"flue_stacks": stacks, "furniture": [], "rooms": []}) if s["what"] == "stack"]
    flues = [s for s in stacks if s["kind"] == "flue"]
    assert sorted(s["id"] for s in got) == sorted(s["id"] for s in flues)
    for s in got:
        src = next(x for x in flues if x["id"] == s["id"])
        assert s["kind"] == "flue" and s["level_id"] == src["levels"][-1] and s["center"] == src["center"]


@pytest.mark.parametrize("seed", range(60))
def test_followup_d_generated_u40_reading_records(seed):
    from wenart.audit import lessons as LS
    rnd = random.Random(14000 + seed)
    want = {"UL585": 0, "UL587": 0, "UL588": 0, "UL591": 0, "UL592": 0}
    b = {"level_inference": {"typical_checks": {"vetoed": []}, "stair_well_parts": []}, "walls_merged": [],
         "flue_stacks": [], "furniture": [], "roof": {}}
    for k in range(rnd.randint(0, 2)):
        b["level_inference"]["typical_checks"]["vetoed"].append({"level_id": "L0", "rooms": [f"r_{k}"],
                                                                  "corrections": ["C1"]})
        want["UL585"] += 1
    for k in range(rnd.randint(0, 3)):
        room = rnd.random() < 0.5
        b["walls_merged"].append({"id": f"w_{k}", "level_id": "L1", "false_face": {"drawn_share": 0.1},
                                  **({"rooms_to_face": ["r"]} if room else {})})
        want["UL587"] += 0 if room else 1
    for k in range(rnd.randint(0, 3)):
        beside = rnd.random() < 0.5
        b["level_inference"]["stair_well_parts"].append({"level_id": "L2", "room": "r", "area_m2": 1.5,
                                                          "opening": f"sv_{k}", **({"beside_landing": "f"} if beside
                                                                                   else {})})
        want["UL588"] += 1 if beside else 0
    if rnd.random() < 0.6:
        b["flue_stacks"].append({"id": "fs_001"})
        for k in range(rnd.randint(1, 3)):
            built = rnd.random() < 0.4
            b["furniture"].append({"id": f"f_{k}", "flue_stack": "fs_001", "build": None if built else False})
            want["UL591"] += 1 if built else 0
    if rnd.random() < 0.5:
        v = rnd.uniform(5, 15)
        off = rnd.choice((0.1, 0.5, 1.2))
        b["roof"] = {"eaves_from_elevation": {"value": v, "kind": "parapet", "mark": "+13"},
                     "eaves_height": {"value": v - off}, "over_level_id": "L4"}
        want["UL592"] += 1 if off > 0.30 else 0
    got = LS.reading_records(b)
    by = {k: sum(1 for f in got if f["evidence"]["lesson"] == k) for k in want}
    assert by == want and all(f["check"] == "U40" and f["kind"] == "misread" for f in got)
    assert set(LS.CHECK_LESSONS["U40"]) == set(want)
