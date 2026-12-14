"""Round D2, review pass 3 (14 Dec 2026), part a: the thresholds are read from defaults.yaml ``room_outline:``.

``robust.outline_params()`` is the BUILTIN ``OUTLINE`` over the yaml block where PyYAML and the file are there (the pattern of
``ingest.storey_labels.params``); an edit of the yaml changes the keep decision, a missing file keeps the BUILTIN.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from shapely.geometry import MultiPolygon, box

from wenart import robust as RB

DEFAULTS = Path(RB.__file__).resolve().parent / "defaults.yaml"


def _yaml_with(tmp_path, **over):
    data = yaml.safe_load(DEFAULTS.read_text(encoding="utf-8"))
    data["room_outline"] = dict(data["room_outline"], **over)
    p = tmp_path / "defaults.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def _wide_room_and_a_1m_lobe():
    # 40 m2 and a 1.0 m wide part of 5 m2 (11 % of the outline): kept as a second room by the default width of 0.9 m
    return MultiPolygon([box(0, 0, 10, 4), box(0, 5, 5, 6)])


def test_the_yaml_is_the_source_of_the_thresholds(tmp_path, monkeypatch):
    assert RB.outline_params() == RB.OUTLINE
    best, rec = RB.valid_outline(_wide_room_and_a_1m_lobe())
    assert rec["level"] == "split"
    monkeypatch.setattr(RB, "DEFAULTS_PATH", _yaml_with(tmp_path, outline_part_min_width_m=1.5))
    assert RB.outline_params()["outline_part_min_width_m"] == 1.5
    best, rec = RB.valid_outline(_wide_room_and_a_1m_lobe())
    assert rec["level"] == "part" and "1.5 m of width" in rec["reason"]
    monkeypatch.setattr(RB, "DEFAULTS_PATH", _yaml_with(tmp_path, outline_part_min_m2=9.0))
    assert RB.valid_outline(_wide_room_and_a_1m_lobe())[1]["level"] == "part"


def test_the_sliver_and_the_share_come_from_the_yaml_too(tmp_path, monkeypatch):
    two = MultiPolygon([box(0, 0, 10, 4), box(0, 5, 3, 6)])          # a 3 m2 part, 7 % of the outline: a part by default
    assert RB.valid_outline(two)[1]["level"] == "part"
    monkeypatch.setattr(RB, "DEFAULTS_PATH", _yaml_with(tmp_path, drop_suspect_share=0.05))
    assert RB.valid_outline(two)[1]["level"] == "split"
    monkeypatch.setattr(RB, "DEFAULTS_PATH", _yaml_with(tmp_path, outline_drop_sliver_m2=5.0))
    assert RB.valid_outline(two)[1]["level"] == "sliver"


def test_a_missing_or_broken_yaml_keeps_the_builtin(tmp_path, monkeypatch):
    monkeypatch.setattr(RB, "DEFAULTS_PATH", tmp_path / "nowhere.yaml")
    assert RB.outline_params() == RB.OUTLINE
    bad = tmp_path / "bad.yaml"
    bad.write_text("room_outline: [1, 2\n", encoding="utf-8")
    monkeypatch.setattr(RB, "DEFAULTS_PATH", bad)
    assert RB.outline_params() == RB.OUTLINE
    odd = _yaml_with(tmp_path, outline_part_min_width_m="wide", unknown_key=3)
    monkeypatch.setattr(RB, "DEFAULTS_PATH", odd)
    assert RB.outline_params() == RB.OUTLINE
