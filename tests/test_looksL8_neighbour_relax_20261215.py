"""Looks round L8, cause 2 (15 Dec 2026): an inferred neighbour never costs a view.

Case: real13 has no site plan (``plot_source: none``); its neighbour houses are the pipeline's own guess. ext_2 was refused by the
composition rule at 27 % neighbour share with one place quoted, ext_1 by the sun rule, so the project had no right-front exterior view.
Rule: a view refused only by INFERRED neighbouring houses first changes them (a smaller house, one set back to the far side of its
plot, the plot left as garden), measures again, and only refuses when a drawn thing blocks it; every change is on the house's record,
undone when the place is not used; the slot's ring measures at least ``composition_places_min`` places; fewer exterior views than
``exterior_views_min`` are a finding that names why. Pure Python, no Blender.
"""
from pathlib import Path

import numpy as np
import pytest
import yaml

from wenart.blender import exterior as E
from wenart.blender import geom2d
from wenart.blender import site as S

ROOT = Path(__file__).resolve().parents[1]
AIM = (5.0, 0.0, 6.0)
BUILDING = {"walls": [], "openings": []}
POS = (5.0, -34.0, 1.6)
PLOT = [(-10, -30), (6, -30), (6, -8), (-10, -8)]          # a neighbour plot in front on the left: its house fills 28 % of the frame


def _model(plot=PLOT, inferred=True, pid="neighbour_1"):
    m = E.ExteriorModel()
    out = [(0, 0), (10, 0), (10, 10), (0, 10)]
    v, f = geom2d.prism(out, 0, 12)
    m.add_mesh(v, f, "building")
    m.prisms.append((out, 0.0, None, 12.0))
    m.outline, m.z_range = out, (0.0, 12.0)
    m.terrain = {"kind": "flat", "z": {a: 0.0 for a in S.AXES}}
    return add_house(m, plot, inferred, pid, first=True)


def add_house(m, plot, inferred=True, pid="neighbour_1", first=False):
    hs = S.neighbour_houses([{"id": pid, "polygon": plot, "fence": []}], m.terrain, keep_out=[m.outline])
    assert hs["houses"], hs["skipped"]
    h = hs["houses"][0]
    if not inferred:                                       # a house a document draws
        h.update(inferred=False, source="drawn")
    if first:
        m.neighbour_site = hs
        m.site_assumed = []
        m.neighbour_plot_rings = {}
    else:
        m.neighbour_site["houses"].append(h)
    m.site_assumed.append({"object": "site", "field": f"neighbour_house:{h['id']}", "value": h["footprint"], "reason": h["reason"]})
    m.neighbour_plot_rings[pid] = [tuple(p) for p in plot]
    m.add_neighbour_house(h)
    return m


def _check(m, pos=POS, lens=26.0):
    rec = E.frame_fixed(pos, AIM, E.building_points(m), lens)
    return E.composition_check(m, pos, rec["target"], lens, rec["shift_y"], AIM)


def _try(m, relax):
    return E._try(m, BUILDING, [], "ext_1", "corner", [(POS, "34 m")], AIM, lens_mm=26.0, moves=False, relax=relax)


def test_the_new_thresholds_are_named_in_both_places():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["exterior_composition"] == E.COMPOSITION
    c = E.COMPOSITION
    assert c["composition_places_min"] == 6 and c["exterior_views_min"] == 5 and c["relax_enabled"] is True
    assert c["relax_steps"] == ["smaller", "far_side", "garden"] and c["relax_smaller_share"] == 0.7
    assert data["neighbour_houses"] == S.NEIGHBOUR_HOUSES and S.NEIGHBOUR_HOUSES["far_gain_m"] == 1.0


def test_a_ray_knows_which_house_it_met():
    m = _model()
    c = _check(m)
    assert not c["ok"] and c["offenders"] == ["neighbour_1_house"] and 0.25 < c["share"] < 0.32
    # the hit index follows the kept triangles when a label is skipped
    dirs = np.array([[0.0, 1.0, 0.0]])
    labels, t, hit = m.cast(POS, dirs, skip=("building",), want_index=True)
    assert labels[0] in (0, E.LABELS["neighbour"]) and (hit[0] == -1 or m.owners[int(hit[0])] == "neighbour_1_house")
    labels, t, hit = m.cast((5.0, -40.0, 1.6), np.array([[0.0, 1.0, 0.0]]), want_index=True)
    assert labels[0] == E.LABELS["building"] and m.owners[int(hit[0])] is None


def test_an_inferred_neighbour_at_27_percent_is_changed_and_the_view_is_kept():
    m = _model()
    before = list(m.neighbour_site["houses"][0]["footprint"])
    refused = _try(m, relax=False)
    assert refused.get("dropped") and "fill 28% of the frame" in refused["dropped_reason"]
    assert m.neighbour_site["houses"][0]["footprint"] == before            # the rule off: nothing is touched
    plan = _try(m, relax=True)
    assert not plan.get("dropped") and plan["composition"]["ok"]
    rec = plan["composition"]["neighbour_relaxed"]
    assert rec["share_before"] > 0.15 >= rec["share_after"] and "inferred neighbour(s) only" in rec["reason"]
    steps = [(s["house"], s["step"]) for s in rec["steps"]]
    assert steps[0] == ("neighbour_1_house", "smaller") and steps[-1][1] in ("far_side", "garden")
    assert "inferred neighbour changed for this view" in plan["warning"]
    # the site plan's own records say so
    site = m.neighbour_site
    assert site["relaxed"] == [rec] and m.relax_log == [rec]
    kept = site["houses"]
    if kept:                                                                # a smaller or a moved house
        h = kept[0]
        assert h["relaxed"] and h["footprint"] != before and "changed for the view" in h["reason"]
        assert m.site_assumed[0]["value"] == h["footprint"]
    else:                                                                   # the plot left as garden
        assert site["skipped"][0]["relaxed"] and "left as garden" in site["skipped"][0]["reason"]
        assert m.site_assumed[0]["value"] is None and "no neighbouring house" in m.site_assumed[0]["reason"]
    assert _check(m)["ok"]


def test_a_drawn_neighbour_at_the_same_share_is_never_changed_and_the_view_is_refused():
    m = _model(inferred=False)
    before = list(m.neighbour_site["houses"][0]["footprint"])
    plan = _try(m, relax=True)
    assert plan.get("dropped") and "fill 28% of the frame" in plan["dropped_reason"]
    assert m.neighbour_site["houses"][0]["footprint"] == before and not m.relax_log
    assert "relaxed" not in m.neighbour_site and "relaxed" not in m.neighbour_site["houses"][0]


def test_every_change_is_undone_when_an_inferred_neighbour_is_not_the_whole_story():
    # an inferred house that fills the frame beside a drawn one: relaxing the first does not make the view clean
    m = _model()
    add_house(m, [(-2, -30), (14, -30), (14, -8), (-2, -8)], inferred=False, pid="neighbour_2")
    orig = [list(h["footprint"]) for h in m.neighbour_site["houses"]]
    c = _check(m)
    assert not c["ok"] and set(c["offenders"]) == {"neighbour_1_house", "neighbour_2_house"}
    plan = _try(m, relax=True)
    assert plan.get("dropped")
    assert [h["footprint"] for h in m.neighbour_site["houses"]] == orig and not m.relax_log
    assert "relaxed" not in m.neighbour_site and all("relaxed" not in h for h in m.neighbour_site["houses"])
    assert len(m.tris) == len(m.labels) == len(m.owners) == len(m.tops)


def test_a_change_is_undone_when_the_place_is_refused_for_another_reason(monkeypatch):
    m = _model()
    orig = list(m.neighbour_site["houses"][0]["footprint"])
    monkeypatch.setattr(E, "view_check", lambda *a, **k: {"ok": False, "why": "stub: no view", "blocked": 1.0,
                                                          "building_share": 0.0, "aim_visible": False})
    plan = E._try(m, BUILDING, [], "ext_1", "corner", [(POS, "34 m")], AIM, lens_mm=26.0, moves=False, relax=True,
                  cheap_first=True)
    assert plan.get("dropped") and "stub: no view" in plan["dropped_reason"]
    assert m.neighbour_site["houses"][0]["footprint"] == orig and not m.relax_log
    assert _check(m)["share"] > 0.15                                         # the house is back in the model too


def test_the_far_side_step_puts_the_house_deeper_in_its_plot_and_keeps_its_look():
    m = _model()
    h0 = m.neighbour_site["houses"][0]
    rec = E.relax_house(m, h0["id"], "far_side")
    h1 = m.neighbour_site["houses"][0] if m.neighbour_site["houses"][0] is not h0 else None
    assert rec and rec["step"] == "far_side" and rec["to"]["setback_m"] > rec["from"]["setback_m"] + 1.0
    h1 = m.house("neighbour_1_house")
    assert (h1["type"], h1["storeys"], h1["roof"], h1["facade"]) == (h0["type"], h0["storeys"], h0["roof"], h0["facade"])
    assert h1["width_m"] == h0["width_m"] and h1["depth_m"] == h0["depth_m"]
    ys = [p[1] for p in h1["footprint"]]
    assert min(ys) > min(p[1] for p in h0["footprint"]) + 1.0 and max(ys) <= -8.0 - 3.9          # rear_m of the plot left
    assert S.house_far_side_t(h1, m.neighbour_plot_rings["neighbour_1"]) is None                  # nothing more to gain
    assert E.relax_house(m, h0["id"], "smaller")["to"]["depth_m"] == 7.0
    assert E.relax_house(m, h0["id"], "smaller") is None                                          # already the type's smallest


def _plan_with(monkeypatch, inferred, **cfg):
    from tests import test_looksL2_sun_views_20261213 as L2

    b = L2._box()
    m, plan = L2._model(b)
    ring = [(40, -60), (60, -60), (60, -40), (40, -40)]
    m.terrain = m.terrain or {"kind": "flat", "z": {a: 0.0 for a in S.AXES}}
    add_house(m, ring, inferred, "neighbour_9", first=True)
    real = E.composition_check

    def stub(model, pos, *a, **k):
        # the neighbour fills the frame everywhere until it is changed
        r = real(model, pos, *a, **k)
        houses = (model.neighbour_site or {}).get("houses") or []
        if houses and not houses[0].get("relaxed"):
            r = dict(r, ok=False, why="stub: the neighbour fills the frame", score=1.0, side=1, share=0.3,
                     offenders=[houses[0]["id"]])
        return r

    monkeypatch.setattr(E, "composition_check", stub)
    for k, v in cfg.items():
        monkeypatch.setitem(E.COMPOSITION, k, v)
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    return m, plans, dropped


def test_a_corner_slot_lost_to_an_inferred_neighbour_is_found_by_the_relaxed_ring(monkeypatch):
    m, plans, dropped = _plan_with(monkeypatch, True)
    ringed = [p for p in plans if p.get("ring")]
    # the first place that needed it records the change; a later one is clean against the changed neighbour
    first = [p for p in ringed if p["composition"].get("neighbour_relaxed")]
    assert ringed and len(first) == 1
    assert m.neighbour_site["relaxed"] == [first[0]["composition"]["neighbour_relaxed"]]
    assert "changed for this view" in first[0]["warning"]
    assert all(p["composition"]["ok"] for p in ringed)


def test_a_slot_lost_to_a_drawn_neighbour_tries_the_named_number_of_places_first(monkeypatch):
    m, plans, dropped = _plan_with(monkeypatch, False)
    assert not [p for p in plans if p["view"] == "corner"] and not m.relax_log
    lost = [d for d in dropped if d.get("view") == "corner" and d.get("composition_places_tried")]
    assert lost
    for d in lost:
        assert d["composition_places_tried"] >= E.COMPOSITION["composition_places_min"] == d["composition_places_min"]


def test_the_ring_adds_angles_until_the_named_number_of_places_is_measured(monkeypatch):
    few = dict(ring_angles_deg=[0.0], ring_budget=40)
    _m, _p, d0 = _plan_with(monkeypatch, False, composition_places_min=0, **few)
    base = max(d.get("composition_places_tried") or 0 for d in d0 if d.get("view") == "corner")
    _m, _p, d1 = _plan_with(monkeypatch, False, composition_places_min=base + 4, **few)
    more = max(d.get("composition_places_tried") or 0 for d in d1 if d.get("view") == "corner")
    assert more >= base + 4 > base


def test_fewer_views_than_the_minimum_are_a_finding_that_names_why():
    keep = [{"name": f"ext_{k}", "view": "corner"} for k in (3, 4, 5, 6)]
    dropped = [{"name": "ext_1", "view": "corner", "dropped": True, "dropped_reason": "refused by the composition rule",
                "composition_places_tried": 7},
               {"name": "ext_2", "view": "corner", "dropped": True, "dropped_reason": "looks into the sun"}]
    f = E.exterior_views_finding(keep, dropped)
    assert f["kind"] == "exterior_views_short" and f["views"] == 4 and f["min"] == 5
    assert [r["name"] for r in f["dropped"]] == ["ext_1", "ext_2"] and "refused by the composition rule" in f["reason"]
    assert f["dropped"][0]["places_tried"] == 7
    assert E.exterior_views_finding(keep + [{"name": "ext_7", "view": "aerial"}], dropped) is None


def test_the_neighbour_object_is_built_again_from_the_changed_records(monkeypatch):
    """``build.main`` plans the exterior views after ``build_site``: when a view changed an inferred house, the object (and its
    manifest entry, and the ``assumed`` line of the house) is made again from the site plan's records."""
    import sys
    import types

    removed = []

    class Ob(dict):
        visible_volume_scatter = True
        name = S.NEIGHBOUR_HOUSES_NAME

    old = Ob()
    objects = types.SimpleNamespace(get=lambda n: old if n == S.NEIGHBOUR_HOUSES_NAME else None,
                                    remove=lambda ob, do_unlink=True: removed.append(ob))
    monkeypatch.setitem(sys.modules, "bpy", types.SimpleNamespace(data=types.SimpleNamespace(objects=objects)))
    stub = types.SimpleNamespace(new_mesh_object=lambda *a, **k: Ob())
    monkeypatch.setitem(sys.modules, "wenart.blender.common", stub)
    import wenart.blender as pkg
    monkeypatch.setattr(pkg, "common", stub, raising=False)
    m = _model()
    plan = _try(m, relax=True)
    assert not plan.get("dropped")
    site_plan = {"neighbour_houses": m.neighbour_site}
    manifest = [{"wenart_id": S.NEIGHBOUR_HOUSES_NAME, "name": "neighbour_houses"}, {"wenart_id": "other", "name": "o"}]
    assumed = [{"object": "site", "field": "neighbour_house:neighbour_1_house", "value": "old", "reason": "old"},
               {"object": "site", "field": "context", "value": 1, "reason": "kept"}]
    summary = {"objects": ["neighbour_houses", "x"]}
    rec = S.rebuild_neighbour_object(site_plan, None, lambda look: look, manifest, assumed, summary, glass=object())
    assert removed == [old] and summary["neighbour_houses"] is rec
    assert rec["relaxed"] == m.neighbour_site["relaxed"]
    houses = m.neighbour_site["houses"]
    if houses:
        assert rec["built"] and rec["records"][0]["relaxed"] and assumed[0]["value"] == houses[0]["footprint"]
        assert [x["wenart_id"] for x in manifest] == ["other"] or "neighbour_houses" in [x["wenart_id"] for x in manifest]
    else:
        assert rec["built"] is False and rec["left_as_garden"] and assumed[0]["value"] is None
        assert [x["wenart_id"] for x in manifest] == ["other"]
    assert assumed[1] == {"object": "site", "field": "context", "value": 1, "reason": "kept"}
