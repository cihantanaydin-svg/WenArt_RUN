"""Round S21 (18 Dec 2026), part 3: the site builder puts the guard of an unlabelled strip on its outer line (parapet for a double drawn line, balustrade
for a single one), and nothing along the glazing wall or the bay walls (generated plans)."""
from __future__ import annotations

from tests.test_roundS21_strips_20261218 import _stage, plan
from wenart.blender import site as S

FLAT = {"kind": "flat", "z": {"+x": -3.0, "-x": -3.0, "+y": -3.0, "-y": -3.0}, "rect": [0, 5.1, 12, 12]}


def _platforms(outer, **kw):
    out, building, _w, _i = _stage(plan(outer=outer, **kw), upper=True)
    site = {"outdoor_spaces": out, "paving": [], "grass": [], "parking": [], "pools": []}
    return out, S.platforms(site, FLAT, [], None, (), {"L0": [[0, 5.1], [12, 5.1], [12, 12], [0, 12]]}, [])


def _on_outer(pf, out):
    n = len(pf["polygon"])
    line = out[0]["strip"]["outer_line"]["line"]
    return [i for i in range(n) if S.on_guard_edge(pf["polygon"][i], pf["polygon"][(i + 1) % n], [line])]


def test_a_single_outer_line_gets_a_balustrade_on_the_outer_edge_only():
    out, pfs = _platforms("single")
    assert len(pfs) == 2 and all(p["elevated"] and p["guard_only"] for p in pfs), [p["elevated"] for p in pfs]
    pf = pfs[0]
    mine = _on_outer(pf, out)
    assert mine and set(pf["railing_edges"]) == set(mine), "no rail beside the glazing wall or a bay wall"
    assert S.parapet_edges(pf) == []
    parts = {q["part"]: q for q in S.platform_parts(pf, FLAT)}
    assert "railing" in parts and "slab" in parts


def test_a_double_outer_line_gets_a_solid_parapet_in_place_of_the_balustrade():
    out, pfs = _platforms("double")
    pf = pfs[0]
    mine = _on_outer(pf, out)
    assert mine and set(S.parapet_edges(pf)) == set(mine)
    parts = {q["part"]: q for q in S.platform_parts(pf, FLAT)}
    assert "railing" not in parts, "the parapet replaces the balustrade"
    zs = [v[2] for v in parts["wall"]["verts"]]
    assert max(zs) - pf["z"] >= out[0]["guard"]["height_m"] - 1e-6 and out[0]["guard"]["kind"] == "parapet"
    t = out[0]["guard"]["thickness_m"]
    assert t and t >= 0.1                                              # as thick as the gap between the two drawn lines


# ------------------------------------------------------------------------------------------------ review pass 2, R4
def _shifted(outer, ox=2.0, oy=3.0, **kw):
    """The bays of a two-bay strip as the reading hands them to the building frame (``_shift_site`` moves the page by (ox, oy)), staged and built."""
    from wenart.ingest.generic import core as C
    from wenart.ingest import outdoor_strips as OS

    w, o, st, d, b = plan(outer=outer, **kw)
    rows = OS.read_strips(w, o, st, d, [], b)["strips"]
    site = {"outdoor_strips": rows, "outdoor_strips_listed": [], "decor": [], "areas": [], "openings": [], "boundary_walls": [], "voids": []}
    C._shift_site(site, C._Shift(ox, oy))
    out, building, _w, _i = _stage_rows(site["outdoor_strips"], ox, oy)
    sd = {"outdoor_spaces": out, "paving": [], "grass": [], "parking": [], "pools": []}
    flat = dict(FLAT, rect=[-ox, 5.1 - oy, 12 - ox, 12 - oy])
    pfs = S.platforms(sd, flat, [], None, (), {"L0": [[-ox, 5.1 - oy], [12 - ox, 5.1 - oy], [12 - ox, 12 - oy], [-ox, 12 - oy]]}, [])
    return rows, out, pfs


def _stage_rows(rows, ox, oy):
    from tests.test_roundS21_strips_20261218 import OD

    strips = [dict(r, level_id="L0", id=f"{r['id']}_L0") for r in rows]
    building = {"site": {"areas": [], "outdoor_strips": strips, "outdoor_strips_listed": []}, "levels": [], "walls": [], "rooms": [],
                "furniture": [], "openings": []}
    levels = [{"id": "L0", "elevation": 0.0, "order": 0}, {"id": "L1", "elevation": 3.15, "order": 1}]
    ring = lambda y: [[-ox, y - oy], [12 - ox, y - oy], [12 - ox, 12 - oy], [-ox, 12 - oy]]      # noqa: E731
    out = OD.outdoor_spaces(building, levels, {"L0": ring(5.1), "L1": ring(3.3)}, [], [], lambda x, y: -3.0, [], [])
    return out, building, [], []


def test_the_bays_of_a_shifted_strip_each_keep_their_own_records_and_the_guard_stands_on_the_outer_line():
    for outer in ("single", "double"):
        rows, out, pfs = _shifted(outer)
        assert len(rows) == 2 and len(out) == 2 and len(pfs) == 2
        ids = {id(r["glazing"]) for r in rows} | {id(r["outer_line"]) for r in rows}
        assert len(ids) == 4, "no record is shared between two bays"
        for r in rows:                                        # every bay: its polygon, its lines and its symbols moved once, together
            (x0, y0), (x1, y1) = r["outer_line"]["line"]
            xs, ys = [p[0] for p in r["polygon"]], [p[1] for p in r["polygon"]]
            assert min(x0, x1) - 0.2 <= min(xs) and max(xs) <= max(x0, x1) + 0.2 and min(ys) - 0.2 <= y0 <= max(ys) + 0.2, (r["polygon"], r["outer_line"])
            for f in r["strip_furniture"]:
                assert -2.5 < f["center"][0] < 12 and -1.5 < f["center"][1] < 4, f["center"]
        for s, pf in zip(out, pfs):
            (x0, y0), (x1, y1) = s["guard"]["edge"]
            xs, ys = [p[0] for p in s["polygon"]], [p[1] for p in s["polygon"]]
            assert min(x0, x1) - 0.2 <= min(xs) and max(xs) <= max(x0, x1) + 0.2 and min(ys) - 0.2 <= y0 <= max(ys) + 0.2, s["guard"]
            line = s["strip"]["outer_line"]["line"]
            n = len(pf["polygon"])
            mine = [i for i in range(n) if S.on_guard_edge(pf["polygon"][i], pf["polygon"][(i + 1) % n], [line])]
            assert mine, f"{outer}: the platform has no edge on its outer line"
            built = set(pf["railing_edges"]) if outer == "single" else set(S.parapet_edges(pf))
            assert built == set(mine), (outer, built, mine)
