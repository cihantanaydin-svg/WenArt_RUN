"""Structure round S18 (17 Dec 2026, diagnosis D21 row 26-3): the stair checks understand a flight of steps.

real26's pre-flight said "fix before a pod run" only because of its two entrance flights: they were "a stair that arrives nowhere" (the stair
walk's two open rows), RC17 ``stair_blocked`` critical (twice) and RC16 risers of 0.489 m. Held here on the stored reading of real26:

(a) the stair walk (``stair_access.fix_arrivals``) gives a flight of steps its own row ``steps``, never ``open`` and never completed (UL720 / UL728
    skip it), and the result keeps its contract (``check_stair_access``); a steps row without a text is a contract problem;
(b) RC16 checks the flight as the build plans it: its risers are 0.164 / 0.171 m (no ``risers`` finding), no storey rise is counted;
(c) RC17 ``stair_blocked`` finds nothing (a flight of steps is never blocked);
(d) the sense checks' stair lists leave the flight out (it joins no two storeys);
(e) the pre-flight's stair walk counts the steps rows apart from the open ones.
Words of no project, layer, block or language are in the code under test."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from wenart.blender import stair_access as SA
from wenart.levels import model as M
from wenart.reading_check import sense as SE
from wenart.reading_check import stairs as RS
from wenart.reading_check import structure as STR
from wenart.schema import contracts as K

ROOT = Path(__file__).resolve().parents[1]
FLIGHTS = {"f_L0_007", "f_L0_008"}          # f_L0_007 is the steps of an entrance door (the site builds it), f_L0_008 has no door at its head


@pytest.fixture(scope="module")
def real26():
    path = ROOT / "results" / "readings" / "real26.json.gz"
    if not path.is_file():
        pytest.skip("no stored reading of real26")
    return M.infer_levels(json.load(gzip.open(path, "rt", encoding="utf-8")))


def test_the_stair_walk_gives_a_flight_of_steps_its_own_row_never_open(real26):
    import copy

    res = SA.fix_arrivals(copy.deepcopy(real26))
    rows = {r["stair"]: r for r in res["stairs"]}
    assert {sid for sid, r in rows.items() if r["status"] == "steps"} == {"f_L0_008"}        # f_L0_007 is the entrance door's steps: no plan, no row
    assert res["steps"] == 1 and res["open"] == 0 and not res.get("contract_problems")
    assert "reaches no floor above" in rows["f_L0_008"]["found"] and "7 steps" in rows["f_L0_008"]["found"]
    assert not [r for r in res["stairs"] if r["stair"] == "f_L0_007"]
    assert K.check_stair_access(res) == []


def test_assess_does_not_judge_a_flight_of_steps(real26):
    f = next(x for x in real26["furniture"] if x["id"] == "f_L0_008")
    rec = SA.assess(real26, f)
    assert rec["judged"] is False and "flight of 7 steps" in rec["note"]


def test_a_steps_row_without_a_text_is_a_contract_problem():
    assert K.check_stair_row({"stair": "s", "level_id": "L0", "status": "steps", "found": "a flight of steps"}) == []
    assert K.check_stair_row({"stair": "s", "level_id": "L0", "status": "steps"})
    assert K.check_stair_access({"stairs": [{"stair": "s", "level_id": "L0", "status": "steps", "found": "x"}], "fixed": 0,
                                 "open": 0, "steps": 1}) == []
    assert K.check_stair_access({"stairs": [{"stair": "s", "level_id": "L0", "status": "steps", "found": "x"}], "fixed": 0,
                                 "open": 0, "steps": 0})


def test_rc16_checks_the_flight_at_its_own_rise_and_finds_no_riser_error(real26):
    recs = {r["id"]: r for r in RS.stairs(real26)}
    for sid in FLIGHTS:
        assert recs[sid]["kind"] == "steps" and recs[sid]["risers"] == 7
        assert not [v for v in recs[sid]["violations"] if v["check"] == "risers"]
    assert not any(f["rule"] == "risers" and set(f["element_ids"]) & FLIGHTS for f in RS.findings_of(real26))


def test_rc17_finds_no_blocked_stair_where_the_flights_are_steps(real26):
    assert [f for f in STR.stairs_blocked(real26) if f["severity"] == "critical"] == []


def test_the_sense_checks_leave_a_flight_of_steps_out_of_the_storeys_stairs(real26):
    ids = {i for i, _p in SE.stairs_of(real26, "L0")}
    assert not ids & FLIGHTS and "f_L0_006" in ids
    assert not {i for i, _p in SE.core_stairs(real26, "L0")} & FLIGHTS


def test_the_preflight_counts_steps_apart_from_open_stairs(real26, monkeypatch, tmp_path):
    from wenart.preflight import stages as PS

    (tmp_path / "building_final.json").write_text(json.dumps(real26), encoding="utf-8")

    class Ctx:
        out = tmp_path

    res = PS.stair_walk(Ctx())
    assert res.counts["stairs_steps"] == 1 and res.counts["stairs_open"] == 0


def test_a_drawn_flights_numbers_outside_the_riser_range_are_listed_minor_not_an_error(real26):
    from wenart.levels import checks as LC

    found = [v for v in LC.check_levels(real26) if v["check"] == "L5" and v["target"] == "d_L0_004"]
    assert found and all(v["severity"] == "minor" and "as drawn" in v["message"] for v in found)


def test_m2_the_flight_of_steps_riser_limits_come_from_the_rules_and_the_stair_rise_block(tmp_path, monkeypatch):
    import yaml
    from wenart import brief
    from wenart.levels import rules as R
    from wenart.levels import stair_rise as SR2
    from wenart.reading_check import stairs as RC

    lo, hi = SR2.steps_riser_limits()
    assert lo == R.level_params()["riser_min_outdoor"] and hi == SR2.PARAMS_BUILTIN["steps_riser_max_m"]
    assert RC.steps_limits() == (lo, hi) and not hasattr(RC, "STEPS_RISER_M")
    path = Path(brief.DEFAULTS_PATH)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["stair_rise"]["steps_riser_max_m"] == hi
    data["stair_rise"]["steps_riser_max_m"] = 0.30
    p2 = tmp_path / "defaults.yaml"
    p2.write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", p2)
    assert RC.steps_limits()[1] == 0.30
