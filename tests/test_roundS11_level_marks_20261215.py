"""Round S11 (15 Dec 2026): a storey whose plan carries a level mark takes that elevation; a default never wins over a mark in silence.

The case (real13, the pod run of 15 Dec 2026): the shop level L-1 seemed 3 m under the street while the drawing marks it -0.50. The
reading was right (every plan title prints its floor, '(-0.50 KOTU)' ... '(+13.30 KOTU)'; the ground floor's '+2.50' is building z 0, so
the shop floor is -3.00 in the build and the street, printed '+-0.00', is -2.50): the levels stand as drawn. The gaps the diagnosis found
are the ones held here, on three storeys drawn into a small synthetic DXF whose plan titles print -0.50, +2.80 and +5.60:

(a) every title prints its mark: the elevations are the marks, in the frame of the ground floor (0.00, 3.30, 6.10), ``level_mark``, with the
    title text as evidence, and the street storey is the ground floor with the entrance;
(b) the ground floor prints no mark while the storeys above do: the storeys take the height the marks measure (2.80 m), not the 3.00 m
    default, inferred (``elevation_inference``), the ground floor stays z 0;
(c) a storey between two marked ones prints none: it stands at the share of their span (3.05), inferred;
(d) marks no storey height apart are a conflict listed with the marks that lost, the floors keep the defaults;
(e) the reading check finds a level whose elevation is a default while its plan's title prints a mark (``level_elevation_findings``): it
    fires on a build where a default won, stays silent where the marks gave the elevation or the storey was placed by the measured height;
(f) a floor mark the storeys' order refuses is a ``level_mark_mismatch`` conflict and a ``level_marks_refused`` row (contract
    ``check_level_marks_refused``), and a reading finding.
Words of no project, layer, block or language are in the code under test; the titles are the vocabulary table's."""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path

import pytest

from wenart import reading_check as RC
from wenart.ingest import pipeline as PL
from wenart.levels import model as M
from wenart.schema import contracts as C
from wenart.sheets import heights as HT
from wenart.synthetic import conventions as CV
from wenart.synthetic import failure_classes as FC
from wenart.synthetic import failure_projects as FP
from wenart.synthetic.failure_classes import TruthLevel

ROOT = Path(__file__).resolve().parents[1]
STOREYS = [("p0", "ZEMİN KAT PLANI", -0.5), ("p1", "1. KAT PLANI", 2.8), ("p2", "2. KAT PLANI", 5.6), ("p3", "3. KAT PLANI", 8.4)]


def read_storeys(root: Path, tag: str, marked: set, storeys=STOREYS) -> dict:
    """The building read from a DXF of ``storeys`` (stair houses, the entrance on the ground floor) whose plan titles print their mark
    only for the indexes in ``marked``."""
    plans = []
    for i, (key, title, z) in enumerate(storeys):
        plan = FP.stair_house(key, (10.0 + 22 * i, 10.0), CV.mark_title(title, z, "bracket") if i in marked else title)
        if i > 0:
            FP.upper_floor(plan)
        plans.append(plan)
    levels = [TruthLevel(f"L{i}", s[1], s[2], i, s[0]) for i, s in enumerate(storeys)]
    project = FC.FailureProject(f"s11-{tag}", "fuzz", "UL-S11", f"{len(storeys)} storeys, titles marked {sorted(marked)}", plans, levels,
                                dict(CV.BRIEF))
    FC.generate_failure_project(project, root / tag)
    building, _ = PL.run_project(root / tag / project.name, root / tag / "out", no_ai=True)
    return building


def elevations(b: dict) -> list:
    return [(lv["id"], round(lv["elevation"], 2), lv.get("elevation_source")) for lv in b["levels"]]


@pytest.fixture(scope="module")
def root(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("s11")


@pytest.fixture(scope="module")
def marked(root) -> dict:
    return read_storeys(root, "all", {0, 1, 2, 3})


# ------------------------------------------------------------------------------------------------------------------ (a)
def test_every_title_mark_is_its_storeys_elevation_in_the_ground_floors_frame(marked):
    assert elevations(marked) == [("L0", 0.0, "level_mark"), ("L1", 3.3, "level_mark"), ("L2", 6.1, "level_mark"),
                                  ("L3", 8.9, "level_mark")]                       # -0.50, +2.80, +5.60, +8.40 less the ground floor's -0.50
    assert {lv["elevation_rule"] for lv in marked["levels"]} == {"plan_title_marks"}
    steps = [round(b["elevation"] - a["elevation"], 2) for a, b in zip(marked["levels"], marked["levels"][1:])]
    assert steps == [3.3, 2.8, 2.8]                                                  # the marks' differences, not the default 3.00
    assert any("-0.50" in (e.get("text") or "") for e in marked["levels"][0]["evidence"])


def test_the_street_storey_is_the_ground_floor_with_the_entrance(marked):
    li = marked["level_inference"]
    assert li["ground_floor"] == "L0" and li["street_storey"]["id"] == "L0" and not li["street_storey"]["changed"]
    assert not C.check_street_storey(marked) and not C.check_level_marks_refused(marked)


def test_no_finding_where_the_marks_gave_the_elevations(marked):
    assert RC.level_elevation_findings(marked) == []


# ------------------------------------------------------------------------------------------------------------------ (b)
def test_a_ground_floor_with_no_mark_does_not_stop_the_marks_of_the_storeys_above(root):
    # The synthetic truth has the ground floor at -0.50 but no title prints it: the drawing says +2.80, +5.60, +8.40 and nothing else, so
    # the only frame the drawing gives is the ground floor's own +-0.00: z 0, 2.80, 5.60, 8.40. The truth's -0.50 is printed nowhere and
    # cannot be read (the placed floors are inferred, listed, and move to a floor mark where the drawing prints one).
    b = read_storeys(root, "noground", {1, 2, 3})
    assert [(i, e) for i, e, _s in elevations(b)] == [("L0", 0.0), ("L1", 2.8), ("L2", 5.6), ("L3", 8.4)]   # not 0, 3, 6, 9
    assert {s for _i, _e, s in elevations(b)} == {"assumed_default"}               # a placed floor stays assumed: the floor marks may still move it
    for lv in b["levels"][1:]:
        inf = lv["elevation_inference"]
        assert inf["inferred"] and inf["rule"] == "pitch_between_marks" and "2.80" in inf["note"]
    assert RC.level_elevation_findings(b) == []                                    # accounted for, listed as inferred
    sheets = json.loads((root / "noground" / "out" / "sheets.json").read_text(encoding="utf-8"))
    assert any("placed by the storey height 2.80 m" in w for w in sheets["warnings"])      # logged, with the marks


def test_a_storey_with_no_mark_between_two_marked_ones_stands_at_their_share(root):
    b = read_storeys(root, "middle", {0, 2, 3})
    assert elevations(b)[1][:2] == ("L1", 3.05) and elevations(b)[1][2] == "assumed_default"
    assert b["levels"][1]["elevation_inference"]["rule"] == "pitch_between_marks"
    assert [e for _i, e, _s in elevations(b)] == [0.0, 3.05, 6.1, 8.9]
    b = read_storeys(root, "top", {0, 1, 3})
    assert [e for _i, e, _s in elevations(b)] == [0.0, 3.3, 6.1, 8.9]


# ------------------------------------------------------------------------------------------------------------------ (c) units
def _heights(orders=4):
    out = {"levels": [{"level_id": f"L{k}", "floor_z": HT.assumed(3.0 * k, "assumed"), "floor_to_floor": HT.assumed(3.0, "assumed"),
                       "ceiling_height": HT.assumed(2.7, "assumed")} for k in range(orders)],
           "slabs": [{"between": [f"L{k - 1}" if k else None, f"L{k}"], "z_top": HT.assumed(3.0 * k, "assumed")} for k in range(orders)]}
    return out, [{"id": f"L{k}", "order": k} for k in range(orders)]


def test_marks_that_are_no_storey_apart_place_nothing():
    out, levels = _heights()
    assert HT.place_unmarked_storeys(out, levels, {1: 2.8, 2: 2.9, 3: 20.0}, 0.2, "p.dxf", {}) == []
    assert [e["floor_z"]["value"] for e in out["levels"]] == [0.0, 3.0, 6.0, 9.0]


def test_placing_moves_the_floor_to_floor_and_the_slab_with_the_floor():
    out, levels = _heights()
    lines = HT.place_unmarked_storeys(out, levels, {1: 2.8, 2: 5.6, 3: 8.4}, 0.2, "p.dxf", {1: "r2", 2: "r3", 3: "r4"})
    assert len(lines) == 3 and all("inferred" in ln for ln in lines)
    z = {e["level_id"]: e["floor_z"]["value"] for e in out["levels"]}
    assert z == {"L0": 0.0, "L1": 2.8, "L2": 5.6, "L3": 8.4}
    assert out["levels"][0]["floor_to_floor"]["value"] == pytest.approx(2.8) and out["levels"][1]["floor_to_floor"]["value"] == pytest.approx(2.8)
    assert out["slabs"][2]["z_top"]["value"] == pytest.approx(5.6)
    ev = out["levels"][1]["floor_z"]["evidence"][0]
    assert ev["rule"] == "pitch_between_marks" and "L1 +2.80" in ev["text"] and ev["region_id"] == "r2"


def test_a_floor_the_heights_read_is_never_moved_by_the_placing():
    out, levels = _heights()
    out["levels"][0]["floor_z"] = HT._value(0.0, "vector", [])
    out["levels"][1]["floor_z"] = HT._value(3.3, "vector", [])
    HT.place_unmarked_storeys(out, levels, {0: -0.5, 1: 2.8, 3: 8.4}, 0.2, "p.dxf", {})
    z = {e["level_id"]: e["floor_z"]["value"] for e in out["levels"]}
    assert z["L0"] == 0.0 and z["L1"] == 3.3 and z["L2"] == pytest.approx(3.3 + 2.8) and z["L3"] == pytest.approx(3.3 + 2.8 * 2)


# ------------------------------------------------------------------------------------------------------------------ (d)
def test_title_marks_that_are_no_storey_apart_are_a_conflict_with_the_marks_that_lost(root):
    b = read_storeys(root, "odd", {0, 1, 2, 3}, [("p0", "ZEMİN KAT PLANI", 0.0), ("p1", "1. KAT PLANI", 1.0), ("p2", "2. KAT PLANI", 2.0)])
    assert [e for _i, e, _s in elevations(b)] == [0.0, 3.0, 6.0]                   # the floors keep the defaults
    odd = [c for c in b["conflicts"] if c["kind"] == "level_mark_mismatch" and "title marks" in c["description"]]
    assert odd and "+0.00" in odd[0]["description"] and "+1.00" in odd[0]["description"]
    res = odd[0]["resolution"]
    assert "none of them is used as a floor" in res and "no title mark of the two" not in res          # one bad pair drops every title mark
    assert "the floors keep the assumed heights" in res                                              # (the heights are assumed here)


# ------------------------------------------------------------------------------------------------------------------ (e)
def test_the_finding_fires_where_a_default_won_over_a_drawn_mark(marked):
    b = copy.deepcopy(marked)
    l2 = b["levels"][2]
    l2["elevation"], l2["elevation_source"] = 6.0, "assumed_default"                 # as if the heights stage had kept the default
    l2.pop("elevation_rule", None)
    found = RC.level_elevation_findings(b)
    assert len(found) == 1 and found[0]["check"] == "RC6" and found[0]["severity"] == "major" and found[0]["level_id"] == "L2"
    assert "+5.60" in found[0]["message"] and "+6.10" in found[0]["message"] and "-0.10" in found[0]["message"]
    l2["elevation"] = 6.1                                                             # the default happens to agree: nothing to say
    assert RC.level_elevation_findings(b) == []


def test_the_finding_is_minor_where_no_storey_gives_the_frame(marked):
    b = copy.deepcopy(marked)
    for lv in b["levels"]:
        lv["elevation_source"] = "assumed_default"
        lv.pop("elevation_rule", None)
    found = RC.level_elevation_findings(b)
    assert len(found) == 4 and {f["severity"] for f in found} == {"minor"} and "no other storey gives the plans' frame" in found[0]["message"]


def test_the_check_reports_the_finding_as_advisory_rc6(marked, tmp_path):
    b = copy.deepcopy(marked)
    b["levels"][2].update(elevation=6.0, elevation_source="assumed_default")
    (tmp_path / "building.json").write_text(json.dumps(b), encoding="utf-8")
    res = RC.check(tmp_path)
    mine = [f for f in res["findings"] if f.get("claim") == "level_elevation_default"]
    assert len(mine) == 1 and mine[0]["advisory"] and mine[0]["check"] == "RC6"


# ------------------------------------------------------------------------------------------------------------------ (f)
@pytest.fixture(scope="module")
def refused() -> dict:
    path = ROOT / "results" / "readings" / "real18.json.gz"
    if not path.is_file():
        pytest.skip("the stored reading of real18 is not here")
    return M.infer_levels(json.loads(gzip.open(path).read().decode("utf-8")))


def test_a_floor_mark_the_stacking_refuses_is_listed_with_the_mark_that_lost(refused):
    rows = refused["level_inference"]["level_marks_refused"]
    assert [(r["level_id"], r["mark_ids"], r["value"], r["elevation"]) for r in rows] == [("L-2", ["lm_001"], -4.35, -6.0)]
    conflict = [c for c in refused["level_inference"]["conflicts"] if c["element_ids"][:2] == ["L-2", "lm_001"]]
    assert conflict and "lost" in conflict[0]["resolution"] and "2.0-6.0 m apart" in conflict[0]["resolution"]
    assert not C.check_level_marks_refused(refused)
    found = RC.level_elevation_findings(refused)
    assert len(found) == 1 and found[0]["claim"] == "level_mark_refused" and "-4.35" in found[0]["message"]


def test_the_contract_names_a_bad_row(refused):
    bad = copy.deepcopy(refused)
    bad["level_inference"]["level_marks_refused"][0].update(level_id="L9", value="x", rule="other", reason="")
    problems = C.check_level_marks_refused(bad)
    assert len(problems) == 4 and any("L9" in p for p in problems)


# ------------------------------------------------------------------------------------------------------------------ review of 15 Dec 2026
def test_the_sections_pitch_never_overwrites_a_floor_the_title_marks_placed():                                    # M1
    out, levels = _heights()
    HT.place_unmarked_storeys(out, levels, {1: 2.8, 2: 5.6, 3: 8.4}, 0.2, "p.dxf", {})
    lines = HT.apply_pitch(out, levels, 3.2, 0.2, "p.dxf", "the sections' blocks")
    assert not any(f"L{k} z" in ln for k in (1, 2, 3) for ln in lines)
    assert [e["floor_z"]["value"] for e in out["levels"]] == pytest.approx([0.0, 2.8, 5.6, 8.4])
    assert {ev["rule"] for e in out["levels"][1:] for ev in e["floor_z"]["evidence"]} == {"pitch_between_marks"}
    out, levels = _heights()                                                                                         # no marks placed: the pitch still applies
    assert HT.apply_pitch(out, levels, 3.2, 0.2, "p.dxf", "the sections' blocks")
    assert [e["floor_z"]["value"] for e in out["levels"]] == pytest.approx([0.0, 3.2, 6.4, 9.6])


def test_the_finding_names_a_floor_the_sections_pitch_gave_over_a_title_mark(marked):                            # M1
    b = copy.deepcopy(marked)                                                    # no storey took its mark: the plans' frame is unknown
    for lv, z in zip(b["levels"], (0.0, 3.2, 6.4, 9.6)):
        lv.update(elevation=z, elevation_source="assumed_default", elevation_inference={"inferred": True, "rule": "dwg_block_marks", "note": "pitch"})
        lv.pop("elevation_rule", None)
    assert {f["level_id"] for f in RC.level_elevation_findings(b)} == {"L0", "L1", "L2", "L3"}                   # a pitch of the blocks is no placing by the marks
    for lv in b["levels"][1:]:
        lv["elevation_inference"]["rule"] = "pitch_between_marks"
    assert {f["level_id"] for f in RC.level_elevation_findings(b)} == {"L0"}                                     # placed by the marks: accounted for


def test_a_section_floor_off_the_plans_frame_is_a_finding_where_the_frame_is_known(marked):                      # M1
    b = copy.deepcopy(marked)
    b["levels"][3].update(elevation=9.6, elevation_source="section", elevation_rule="slab_bands")
    found = RC.level_elevation_findings(b)
    assert [(f["level_id"], f["severity"]) for f in found] == [("L3", "major")]
    for lv in b["levels"]:
        lv.update(elevation_source="section", elevation_rule="slab_bands")
    assert RC.level_elevation_findings(b) == []                                                                    # no frame, no claim about a section



def test_the_storey_marks_defaults_are_the_builtin_values():                                                    # A1
    import yaml
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["storey_marks"] == HT.STOREY_MARKS_BUILTIN
    from wenart import sheets as S
    assert S.TITLE_STOREY_M == (HT.STOREY_MARKS_BUILTIN["title_storey_min_m"], HT.STOREY_MARKS_BUILTIN["title_storey_max_m"])



def _storeys(root, tag, rows):
    """rows: [(order, title, mark or None)], building read from a DXF whose ground floor is the order 0 plan."""
    plans = []
    for i, (order, title, mark) in enumerate(rows):
        plan = FP.stair_house(f"p{i}", (10.0 + 22 * i, 10.0), CV.mark_title(title, mark, "bracket") if mark is not None else title)
        if order != 0:
            FP.upper_floor(plan)
        plans.append(plan)
    levels = [TruthLevel(f"L{o}", t, m or 0.0, o, f"p{i}") for i, (o, t, m) in enumerate(rows)]
    project = FC.FailureProject(f"s11-{tag}", "fuzz", "UL-S11", tag, plans, levels, dict(CV.BRIEF))
    FC.generate_failure_project(project, root / tag)
    building, _ = PL.run_project(root / tag / project.name, root / tag / "out", no_ai=True)
    return building


def test_basements_with_marks_and_nothing_above_keep_their_printed_floors(root):                                  # M2
    b = _storeys(root, "basements", [(-2, "2. BODRUM KAT PLANI", -6.0), (-1, "1. BODRUM KAT PLANI", -3.2), (0, "ZEMİN KAT PLANI", None),
                                     (1, "1. KAT PLANI", None)])
    z = {lv["id"]: round(lv["elevation"], 2) for lv in b["levels"]}
    assert z["L-2"] == -6.0 and z["L-1"] == -3.2 and z["L0"] == 0.0 and 2.7 <= z["L1"] <= 2.9      # the ground floor is the printed +-0.00 frame
    assert b["levels"][0]["elevation_inference"]["rule"] == "pitch_between_marks"


def test_an_unmarked_ground_floor_between_marked_storeys_stands_at_the_same_share(root):                          # M2
    b = _storeys(root, "between", [(-1, "BODRUM KAT PLANI", -0.5), (0, "ZEMİN KAT PLANI", None), (1, "1. KAT PLANI", 5.2),
                                   (2, "2. KAT PLANI", 7.9)])
    assert [round(lv["elevation"], 2) for lv in b["levels"]] == [-2.85, 0.0, 2.85, 5.55]               # -0.50 / +5.20 / +7.90: the ground floor prints +2.35
    assert not any("level_elevation_default" == f.get("claim") for f in RC.level_elevation_findings(b))


def test_the_ground_floors_frame_is_taken_only_where_every_step_is_a_storey():                                     # M2
    out, levels = _heights()
    HT.place_unmarked_storeys(out, levels, {1: 4.0, 2: 7.0}, 0.2, "p.dxf", {})                  # in the +-0.00 frame the ground floor to L1 is 4.0 m: ok
    assert [e["floor_z"]["value"] for e in out["levels"][:3]] == pytest.approx([0.0, 4.0, 7.0])
    out, levels = _heights()
    HT.place_unmarked_storeys(out, levels, {1: 1.0, 2: 3.8}, 0.2, "p.dxf", {})                  # 1.0 m above the ground floor is no storey: the pitch of the marks
    z = [e["floor_z"]["value"] for e in out["levels"][:3]]
    assert z[0] == 0.0 and z[1] == pytest.approx(2.8) and z[2] == pytest.approx(5.6)



# ------------------------------------------------------------------------------------------------------------------ the contract (M3)
def test_the_elevation_inference_contract_holds_for_a_built_level_and_names_a_bad_record(root):
    b = read_storeys(root, "contract", {1, 2, 3})
    assert C.check_elevation_inference(b) == [] and not [p for p in C.check_building(b) if "elevation" in p]
    bad = copy.deepcopy(b)
    bad["levels"][1]["elevation_inference"] = {"inferred": False, "rule": "guess", "note": 3}
    bad["levels"][2]["elevation_source"] = "measured"
    bad["levels"][3].update(elevation_source="assumed_default", elevation_rule="slab_bands")
    problems = C.check_elevation_inference(bad)
    assert len(problems) == 5 and any("guess" in p for p in problems) and any("measured" in p for p in problems)
    assert any("assumed default" in p for p in problems)
    assert any("elevation" in p for p in C.check_building(bad))                                              # wired into check_building


def test_a_ground_storey_far_off_the_pitch_of_the_marks_is_no_pm0_frame(root):                                 # M5
    b = _storeys(root, "above_only", [(0, "ZEMİN KAT PLANI", None), (1, "1. KAT PLANI", 5.2), (2, "2. KAT PLANI", 7.9),
                                      (3, "3. KAT PLANI", 10.6)])
    assert [round(lv["elevation"], 2) for lv in b["levels"]] == [0.0, 2.7, 5.4, 8.1]           # not 0 / 5.20 / 7.90 / 10.60: 5.20 m is no storey of 2.70 m
    out, levels = _heights()
    HT.place_unmarked_storeys(out, levels, {1: 3.0, 2: 5.8}, 0.2, "p.dxf", {})                  # 3.0 m against a 2.8 m pitch: the frame holds
    assert [e["floor_z"]["value"] for e in out["levels"][:3]] == pytest.approx([0.0, 3.0, 5.8])
