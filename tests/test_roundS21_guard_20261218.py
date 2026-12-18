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
