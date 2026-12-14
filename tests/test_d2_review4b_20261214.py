"""Round D2, review pass 4 (14 Dec 2026), part b: a room_outline block the code cannot use is a warning, never silent.

No PyYAML or no file keeps the BUILTIN quietly (Blender); a broken file, a value that is no number and a key that is no
threshold log a warning that names it, and the BUILTIN value is used for that key.
"""
from __future__ import annotations

import logging

from wenart import robust as RB

from test_d2_review3a_20261214 import _yaml_with


def _warnings(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "wenart.robust" and r.levelno == logging.WARNING]


def test_a_value_that_is_no_number_warns_with_key_and_value_and_the_builtin_is_used(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(RB, "DEFAULTS_PATH", _yaml_with(tmp_path, outline_part_min_width_m="wide", outline_part_min_m2=2.0,
                                                        typo_key=3))
    with caplog.at_level(logging.WARNING, logger="wenart.robust"):
        got = RB.outline_params()
    assert got["outline_part_min_width_m"] == RB.OUTLINE["outline_part_min_width_m"] == 0.9
    assert got["outline_part_min_m2"] == 2.0                                   # the good key is still read
    msgs = _warnings(caplog)
    assert any("outline_part_min_width_m" in m and "'wide'" in m for m in msgs)
    assert any("typo_key" in m for m in msgs)
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="wenart.robust"):
        RB.outline_params()                                                    # read once per file version: no repeat
    assert _warnings(caplog) == []


def test_a_broken_file_warns_and_the_builtin_is_used(tmp_path, monkeypatch, caplog):
    bad = tmp_path / "bad.yaml"
    bad.write_text("room_outline: [1, 2\n", encoding="utf-8")
    monkeypatch.setattr(RB, "DEFAULTS_PATH", bad)
    with caplog.at_level(logging.WARNING, logger="wenart.robust"):
        assert RB.outline_params() == RB.OUTLINE
    assert any("cannot be read" in m and "bad.yaml" in m for m in _warnings(caplog))


def test_a_missing_file_is_not_a_warning(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(RB, "DEFAULTS_PATH", tmp_path / "nowhere.yaml")
    with caplog.at_level(logging.WARNING, logger="wenart.robust"):
        assert RB.outline_params() == RB.OUTLINE
    assert _warnings(caplog) == []


def test_a_block_that_is_no_mapping_warns(tmp_path, monkeypatch, caplog):
    f = tmp_path / "d.yaml"
    f.write_text("room_outline: [1, 2]\n", encoding="utf-8")
    monkeypatch.setattr(RB, "DEFAULTS_PATH", f)
    with caplog.at_level(logging.WARNING, logger="wenart.robust"):
        assert RB.outline_params() == RB.OUTLINE
    assert any("not a mapping" in m for m in _warnings(caplog))
