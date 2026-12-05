"""Round B (4 Dec 2026): the thin partitions' ceiling hooks (test only, off by default) and the bench labeller."""
import json

import pytest

from wenart.ingest.generic import thin_decider as TD
from wenart.ingest.generic import thin_walls as TW


def _band(ids, lo=0.0, hi=2.0):
    return TW.Band("WALL", (1.0, 0.0), (0.0, 1.0), lo, hi, 0.0, 0.08, list(ids))


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in (TD.ORACLE_ENV, TD.ORACLE_MODE_ENV, TD.CAP_ENV):
        monkeypatch.delenv(k, raising=False)
    TD._ORACLE_CACHE.clear()
    yield
    TD._ORACLE_CACHE.clear()


def test_hooks_off_by_default():
    bands = [_band(["L:1", "L:2"]), _band(["L:3", "L:4"])]
    assert TD.oracle_for(bands) is None
    assert TD.read_cap(4) == 4
    assert TD.oracle_mode() == "judge"


def test_read_cap_switch(monkeypatch):
    for value, want in (("none", None), ("off", 4), ("8", 8), ("16", 16), ("x", 4), ("", 4)):
        monkeypatch.setenv(TD.CAP_ENV, value)
        assert TD.read_cap(4) == want


def test_band_key_is_the_record_id():
    class Rec:
        def __init__(self):
            self.rows = []

        def add_fill(self, row):
            self.rows.append(row)
    b = _band([f"LINE:{i}" for i in range(9)])
    rec = Rec()
    TW.record(rec, b, "notation", "w7_free_end")
    assert rec.rows[0]["id"] == TD.band_key(b) == "w7:" + "+".join(f"LINE:{i}" for i in range(6))


def test_oracle_finds_the_page_by_its_candidates(tmp_path, monkeypatch):
    a, b, c = _band(["L:1", "L:2"]), _band(["L:3", "L:4"]), _band(["L:5", "L:6"])
    labels = {"projects": {"p1": {"L0": {TD.band_key(a): True, TD.band_key(b): False, TD.band_key(c): True}},
                           "p2": {"L0": {"w7:X:1+X:2": True}}}}
    path = tmp_path / "oracle.json"
    path.write_text(json.dumps(labels))
    monkeypatch.setenv(TD.ORACLE_ENV, str(path))
    got = TD.oracle_for([a, b, c])
    assert got == {TD.band_key(a): True, TD.band_key(b): False, TD.band_key(c): True}
    # a page whose candidates are not the entry's (less than ORACLE_MIN_SHARE in common) gets no oracle
    assert TD.oracle_for([a, _band(["Q:1", "Q:2"]), _band(["Q:3", "Q:4"])]) is None


def test_label_category():
    from wenart.reading_check import thin_labels as TL
    walls = [{"start": [0.0, 0.0], "end": [4.0, 0.0], "thickness": 0.08},
             {"start": [0.0, 2.0], "end": [4.0, 2.0], "thickness": 0.08}]
    assert TL.category([1.0, 0.02], [3.0, 0.02], walls, matched=set()) == "new"
    assert TL.category([1.0, 0.02], [3.0, 0.02], walls, matched={0}) == "dup"
    assert TL.category([1.0, 1.0], [3.0, 1.0], walls, matched=set()) == "false"


def test_core_uses_the_hooks_only_through_the_switches():
    from pathlib import Path
    src = (Path(TD.__file__).parent / "core.py").read_text(encoding="utf-8")
    # (round B3: with the decider the level's budget is its read budget, ``thin_rank.read_budget``)
    assert "TD.read_cap(TR.read_budget(page, G4_READS_PER_LEVEL) if decided else G4_READS_PER_LEVEL)" in src
    assert src.count("TD.oracle_for(") == 1
