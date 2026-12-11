"""Round R6, cause 2 (11 Dec 2026): a published stacking anchor that was MEASURED is never turned into a record by a failure to measure it again.

Real13, round 5: the verifier's baseline (the reading without the agent's decisions) could not be made (it ran at another commit than the
pinned re-run), so the two inherited L3-L4 anchors, measured in round 4 on 66 and 42 drawn walls and applied (L4 moved 2.95 m), became "recorded,
not measured: fewer than 4 drawn walls" and L4 stood 2.95 m off (RC2 critical). The packet's reading has the pin in its frames already (the two
stairs are 0.00 m apart there), so what it says of the shift is nothing; the decision's own record, measured in the unpinned frame, stands. An
anchor the published file never measured stays a record (a guess is not an inference, review of 9 Dec 2026, S1). No pod, no model, no network.
"""
from __future__ import annotations

import json

import pytest

from tests.test_roundR1_apply_20261209 import PROJECT, PROJECTS, _prop, packet, reading  # noqa: F401  (fixtures)
from tests.test_roundR4_standing_20261210 import _verify
from wenart.reading_agent import apply as AP
from wenart.reading_agent import verify as VF
from wenart.schema import contracts as C

pytestmark = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")
NO_BASELINE = (None, "the reading without the agent's decisions could not be made: ValueError: the baseline ran at commit 7bec1626, the pinned re-run at 82633cb6")


def _published_anchor(packet, tmp, measured):
    path = tmp / "p1.json"
    path.write_text(json.dumps({"model": "test reader", "round": 1, "project": PROJECT,
                                "proposals": [_prop("a1", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L0", "L1"]})]}), encoding="utf-8")
    vdir = tmp / "round1"
    VF.verify(PROJECT, packet, path, vdir, PROJECTS, published=tmp / "no_results")
    AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS, do_rerun=False)
    doc = json.loads((vdir / "apply" / "accepted.json").read_text(encoding="utf-8"))
    d = next(x for x in doc["decisions"] if x["kind"] == "stacking_anchor")
    e = d["effect"]
    d["changes_draft"] = True
    # the round-1 measure as it stood: a shift of the upper storey measured on enough drawn walls (or not measured at all)
    e.update(measured=measured, shift_m=[-2.95, 2.42], distance_m=3.82, centres_m={"a": [10.0, 5.0], "b": [12.95, 2.58]},
             wall_overlap={"before": 0.19, "after": 0.43, "drawn_walls": {"L0": {"drawn": 66, "inferred_left_out": 0}, "L1": {"drawn": 42, "inferred_left_out": 0}}})
    assert C.check_accepted(doc) == []
    results = tmp / "results"
    (results / PROJECT).mkdir(parents=True)
    (results / PROJECT / "accepted.json").write_text(json.dumps(doc), encoding="utf-8")
    return results


def test_a_measured_published_anchor_stands_when_the_baseline_cannot_be_made(packet, tmp_path, monkeypatch):
    results = _published_anchor(packet, tmp_path, True)
    monkeypatch.setattr(VF, "unpinned_ctx", lambda *a, **k: NO_BASELINE)
    vdir, res = _verify(packet, [], tmp_path, results)
    v = next(x for x in res["verdicts"] if x.get("inherited") and x["kind"] == "stacking_anchor")
    e = v["effect"]
    assert v["verdict"] != "rejected" and e["measured"] is True and e["shift_m"] == [-2.95, 2.42] and e["frame"] == "unpinned", v
    assert "unpinned_unavailable" in e and "stands" in v["message"] and "recorded only" not in v["message"]
    assert v["changes_draft"] is True
    # apply writes it so that the pin is applied (the sheets stage measures the shift again in the frames as they stand; ``measured`` lets it)
    AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS, do_rerun=False)
    doc = json.loads((vdir / "apply" / "accepted.json").read_text(encoding="utf-8"))
    from wenart.sheets import register as RG

    eff = next(d for d in doc["decisions"] if d["effect"]["op"] == "stacking_anchor")["effect"]
    assert RG.anchor_measured(eff, __import__("wenart.reading_agent", fromlist=["params"]).params()) is True


def test_an_anchor_the_published_file_never_measured_stays_a_record(packet, tmp_path, monkeypatch):
    results = _published_anchor(packet, tmp_path, False)
    monkeypatch.setattr(VF, "unpinned_ctx", lambda *a, **k: NO_BASELINE)
    _, res = _verify(packet, [], tmp_path, results)
    v = next(x for x in res["verdicts"] if x.get("inherited") and x["kind"] == "stacking_anchor")
    assert v["effect"]["measured"] is False and "recorded only" in v["message"], v


def test_with_a_baseline_the_anchor_is_measured_again_not_replayed(packet, tmp_path, monkeypatch):
    """With a baseline the anchor is measured again, never replayed from the file (a refuted one is then refused by the measure, as before)."""
    results = _published_anchor(packet, tmp_path, True)
    calls = []

    def refuted(packet_, project, pd, cx, qs):
        calls.append(1)
        return VF.Ctx(cx.src, cx.draft, qs, cx.p), "kept"
    monkeypatch.setattr(VF, "unpinned_ctx", refuted)
    monkeypatch.setattr(VF, "anchor_ids_agree", lambda *a, **k: {}, raising=False)
    _, res = _verify(packet, [], tmp_path, results)
    assert calls, "the baseline is asked for"
    v = next(x for x in res["verdicts"] if x.get("inherited") and x["kind"] == "stacking_anchor")
    assert "stands, in the frame it was made in" not in v["message"]           # measured on the reading, not replayed
