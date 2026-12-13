"""Round S4 (13 Dec 2026): a room no text names takes the name of the same room on another storey of its block.

Generated two-storey (and three-storey) plans; no project, layer or language word is the rule's. Each test fails on the code of
the round before (``wenart.ingest.storey_labels`` did not exist; ``twins.mirror_labels`` copies inside one storey only).
"""
from __future__ import annotations

import copy
import pathlib

import yaml

from wenart.ingest import storey_labels as SL
from wenart.ingest import twins as TW
from wenart.schema import contracts as K

ROOT = pathlib.Path(__file__).resolve().parents[1]


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


# one flat: a big room, a medium one, a small one (all different sizes: no mirror axis can pair them), side by side
PLAN = [("a", box(0.0, 0.0, 5.0, 4.0), "ALPHA", "living"), ("b", box(5.1, 0.0, 8.1, 4.0), "BETA", "kitchen"),
        ("c", box(0.0, 4.1, 2.0, 6.1), "GAMMA", "bathroom"), ("d", box(2.1, 4.1, 6.1, 6.1), "DELTA", "bedroom"),
        ("e", box(6.2, 4.1, 8.1, 6.1), "EPS", "hall")]


def storey(level_id, named=True, shift=(0.0, 0.0), skip=()):
    rooms = []
    for key, poly, text, rtype in PLAN:
        if key in skip:
            continue
        pts = [[x + shift[0], y + shift[1]] for x, y in poly]
        rooms.append({"id": f"r_{level_id}_{key}", "level_id": level_id, "polygon": pts, "label": text.title() if named else "Oda",
                      "label_raw": text if named else None, "room_type": rtype if named else "unknown", "room_subtype": None,
                      "area_computed": 1.0})
    return rooms


LEVELS = [{"id": "L1", "elevation": 3.0}, {"id": "L2", "elevation": 6.0}, {"id": "L3", "elevation": 9.0}]


def by_id(rooms, rid):
    return next(r for r in rooms if r["id"] == rid)


def test_a_blank_room_takes_the_name_of_the_same_room_on_another_storey():
    rooms = storey("L1", named=False) + storey("L2")
    notes, rec = SL.storey_twin_labels(rooms, LEVELS)
    r = by_id(rooms, "r_L1_a")
    assert r["label"] == "Alpha" and r["room_type"] == "living" and r["inferred"] is True and r["label_raw"] is None
    li = r["label_inferred"]
    assert li["method"] == "storey_twin" and li["of"] == "r_L2_a" and li["of_level"] == "L2" and li["iou"] == 1.0
    assert [x["room"] for x in rec["named"]] == [f"r_L1_{k}" for k in "abcde"] and not rec["unnamed"] and len(notes) == 5
    assert K.check_storey_labels({"rooms": rooms, "level_inference": {"storey_labels": rec}}) == []


def test_the_mirror_rule_alone_names_nothing_across_storeys():
    rooms = storey("L1", named=False) + storey("L2")
    assert TW.mirror_labels(rooms) == [] and all(r["label_raw"] is None for r in rooms if r["level_id"] == "L1")


def test_a_room_of_another_footprint_is_not_named():
    rooms = storey("L1", named=False) + storey("L2")
    by_id(rooms, "r_L1_c")["polygon"] = box(0.0, 4.1, 2.5, 6.1)           # 0.5 m wider: another room
    SL.storey_twin_labels(rooms, LEVELS)
    assert by_id(rooms, "r_L1_c").get("label_inferred") is None and by_id(rooms, "r_L1_a")["label"] == "Alpha"


def test_a_storey_that_draws_another_building_names_nothing():
    """The other storey is shifted by 1 m: no room has the same place in the frame, no storey pair shares a footprint."""
    rooms = storey("L1", named=False) + storey("L2", shift=(1.0, 0.0))
    notes, rec = SL.storey_twin_labels(rooms, LEVELS)
    assert not notes and not rec["named"] and len(rec["unnamed"]) == 5 and all(r.get("label_inferred") is None for r in rooms)


def test_one_equal_room_alone_is_no_block():
    """A storey that shares fewer than ``block_rooms_min`` footprints is another building, whatever one room says."""
    rooms = storey("L1", named=False, skip=("b", "c", "d", "e")) + storey("L2", skip=("b", "c", "d", "e"))
    assert SL.storey_twin_labels(rooms, LEVELS)[1]["named"] == []


def test_the_neighbours_must_agree():
    l1 = storey("L1", named=False)
    by_id(l1, "r_L1_b")["label_raw"] = "ZETA"          # L1's kitchen carries another text: ALPHA's neighbour disagrees with L2's
    by_id(l1, "r_L1_b")["label"] = "Zeta"
    rooms = l1 + storey("L2")
    SL.storey_twin_labels(rooms, LEVELS)
    assert by_id(rooms, "r_L1_a").get("label_inferred") is None, "ALPHA's labelled neighbour ZETA has no ZETA beside ALPHA on L2"
    assert by_id(rooms, "r_L1_c")["label"] == "Gamma", "a room whose neighbours agree is still named"


def test_a_majority_of_storeys_decides_and_a_tie_names_nothing_and_is_a_finding():
    l1 = storey("L1", named=False)
    l2, l3 = storey("L2"), storey("L3")
    by_id(l3, "r_L3_a")["label_raw"], by_id(l3, "r_L3_a")["label"] = "OTHER", "Other"
    rooms = copy.deepcopy(l1 + l2 + l3)
    # L2 and L3 name ALPHA differently, 1 : 1: no majority
    notes, rec = SL.storey_twin_labels(rooms, LEVELS)
    assert by_id(rooms, "r_L1_a").get("label_inferred") is None
    assert [d["room"] for d in rec["disagree"]] == ["r_L1_a"] and {v["label"] for v in rec["disagree"][0]["votes"]} == {"Alpha", "Other"}
    assert any("no majority" in n for n in notes) and any(x["room"] == "r_L1_a" for x in rec["unnamed"])
    # a third storey that agrees with L2 makes a majority of 2 : 1
    l4 = storey("L4")
    rooms = copy.deepcopy(l1 + l2 + l3 + l4)
    SL.storey_twin_labels(rooms, LEVELS + [{"id": "L4", "elevation": 12.0}])
    r = by_id(rooms, "r_L1_a")
    assert r["label"] == "Alpha" and len(r["label_inferred"]["votes"]) == 3


def test_a_variant_of_the_same_storey_is_no_other_storey():
    levels = [{"id": "L1", "elevation": 3.0}, {"id": "L1b", "elevation": 3.0}]
    rooms = storey("L1", named=False) + storey("L1b")
    assert SL.storey_twin_labels(rooms, levels)[1]["named"] == []


def test_a_room_with_a_text_or_a_label_already_is_never_changed():
    rooms = storey("L1", named=False) + storey("L2")
    by_id(rooms, "r_L1_a")["label_inferred"] = {"method": "mirror", "of": "x"}
    by_id(rooms, "r_L1_a")["label"] = "Mirrored"
    by_id(rooms, "r_L1_b")["label_raw"], by_id(rooms, "r_L1_b")["label"] = "OWN", "Own"
    SL.storey_twin_labels(rooms, LEVELS)
    assert by_id(rooms, "r_L1_a")["label"] == "Mirrored" and by_id(rooms, "r_L1_b")["label"] == "Own"


def test_the_named_room_is_not_a_source_for_another():
    """A room named here by a twin is not a text: it names no third room (no chain of inferences)."""
    rooms = storey("L1", named=False) + storey("L2", named=False) + storey("L3")
    SL.storey_twin_labels(rooms, LEVELS)
    l2a = by_id(rooms, "r_L2_a")
    assert l2a["label_inferred"]["of_level"] == "L3" and [v["level_id"] for v in l2a["label_inferred"]["votes"]] == ["L3"]


def test_the_contract_names_a_twin_record_that_lacks_its_source():
    rooms = storey("L1", named=False) + storey("L2")
    SL.storey_twin_labels(rooms, LEVELS)
    bad = copy.deepcopy(rooms)
    del by_id(bad, "r_L1_a")["label_inferred"]["of_level"]
    by_id(bad, "r_L1_b")["label_inferred"]["iou"] = 3.0
    by_id(bad, "r_L1_c")["inferred"] = False
    problems = K.check_storey_labels({"rooms": bad})
    assert any("of_level" in p for p in problems) and any("iou" in p for p in problems) and any("not marked inferred" in p for p in problems)


def test_the_thresholds_equal_the_defaults_yaml_block():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["storey_labels"] == SL.BUILTIN and SL.params() == SL.BUILTIN


def test_the_pipeline_runs_the_rule_after_the_mirror_labels_and_lists_what_stays_unknown():
    src = (ROOT / "wenart" / "ingest" / "pipeline.py").read_text(encoding="utf-8")
    assert src.index("TW.mirror_labels(") < src.index("SL.storey_twin_labels(") and "storey_label_disagree" in src
