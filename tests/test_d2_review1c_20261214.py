"""Round D2, review pass 1 (14 Dec 2026), part c: the reading's end sanitises every room, and something reads the record.

- the net: ``pipeline.run_project`` makes every room one valid polygon before it saves the building, whatever a stage
  wrote (a stage that is not the ground-floor cut, here a polygon put in just before the net);
- the report writer lists every reduction (``## Reading``, "Room outlines reduced");
- the reading check: a second part kept as an inferred room is an RC6 major finding, a part dropped a minor one, a sliver
  none; the building is not set to needs_review and the pod is not stopped by it;
- the contract of ``outline_reductions`` (``contracts.check_outline_reductions``).
"""
from __future__ import annotations

from pathlib import Path

from shapely.geometry import Polygon

from wenart import robust as RB
from wenart.reading_check import outline_reduction_findings
from wenart.schema import contracts as K

from test_d2_multipolygon_20261214 import building, room
from test_d2_review1a_20261214 import pinch
from test_d2_review1b_20261214 import pinched_room

ROOT = Path(__file__).resolve().parent.parent


def test_the_reading_end_sanitises_every_room_report_and_all(tmp_path, monkeypatch):
    from wenart.ingest import pipeline as PL

    original = PL._mount_wall_cabinets
    seen = {}

    def inject(building_):
        original(building_)
        victim = building_["rooms"][0]
        seen["id"] = victim["id"]
        x0, y0 = Polygon(victim["polygon"]).bounds[:2]
        victim["polygon"] = [[x0 + a, y0 + b] for a, b in list(pinch(1.5, 1.5).exterior.coords)[:-1]]
        assert not Polygon(victim["polygon"]).is_valid

    monkeypatch.setattr(PL, "_mount_wall_cabinets", inject)
    b, build = PL.run_project(ROOT / "projects" / "real01", tmp_path, no_ai=True)
    victim = next(r for r in b["rooms"] if r["id"] == seen["id"])
    assert all(Polygon(r["polygon"]).is_valid for r in b["rooms"])                      # the net
    assert victim["outline_reduced"]["where"] == "reading.end" and victim["drawn_polygon"]
    assert any(x["room_id"] == seen["id"] and x["level"] == "split" for x in b["outline_reductions"])
    assert any(seen["id"] in w and "outline" in w for w in b["warnings"])
    assert not any("outline" in r for r in build.review_reasons)                       # never a stop of the building
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Room outlines reduced" in report and seen["id"] + "_part2" in report and "reading.end" in report


def test_the_reading_check_reads_the_reductions():
    b = building([pinched_room()])
    RB.sanitise_room_outlines(b, "reading.end")
    got = outline_reduction_findings(b)
    assert len(got) == 1 and got[0]["severity"] == "major" and got[0]["check"] == "RC6"
    assert "r_pinch" in got[0]["message"] and "inferred" in got[0]["message"]
    sliver = building()
    RB.sanitise_room_outlines(sliver, "reading.end")
    assert outline_reduction_findings(sliver) == []
    part = building([room("r_a", [list(p) for p in pinch(10 ** 0.5, 1.0).exterior.coords][:-1])])
    RB.sanitise_room_outlines(part, "reading.end")
    got = outline_reduction_findings(part)
    assert len(got) == 1 and got[0]["severity"] == "minor"


def test_the_outline_reductions_contract():
    b = building([pinched_room()])
    RB.sanitise_room_outlines(b, "reading.end")
    assert [p for p in K.check_building(b) if "outline_reductions" in p] == []
    assert K.check_outline_reductions(b) == []
    bad = dict(b, outline_reductions=[dict(b["outline_reductions"][0], level="odd", second_rooms=["r_nowhere"])])
    problems = K.check_outline_reductions(bad)
    assert any("level" in p for p in problems) and any("r_nowhere" in p for p in problems)
