"""Round D1 (7 Dec 2026, lesson UL713): a code rule that changes a piece never leaves its drawn value as None.

The pre-flight of round P1 stopped real09 and real10 at ``cpu_stages``: the reading's wet-cluster split writes an
inferred shower with ``drawn_front_deg: None`` ("the drawing is silent"), ``bath_details.shower_entry`` turned it and
recorded the drawn front with ``setdefault`` (a no-op on a key that holds None), and the refit's locked check refused
the building (``drawn_front_deg None != the drawn front 180.0``): no building, no renders on a pod.

The rule: one helper ``wenart.drawn.keep_drawn`` replaces every ``setdefault("drawn_...")`` in wenart/; the locked check
treats "the drawing is silent" as a value (and says so in its notes) and stays strict when the source has a drawn
value."""
import copy
import os
import re
from pathlib import Path

import pytest

from wenart.drawn import keep_drawn
from wenart.furniture import bath_details as BD
from wenart.furniture import locked as L

ROOT = Path(__file__).resolve().parent.parent
ROOM = {"id": "r1", "room_type": "bathroom", "polygon": [[0, 0], [3, 0], [3, 2.5], [0, 2.5]]}


def _shower(**extra) -> dict:
    """What the reading's wet-cluster split writes (infer.py): an inferred shower, the drawing silent on its front and
    height, standing in a corner: its front on a wall, its right end open (``shower_entry`` turns it)."""
    piece = {"id": "f_L0_001", "level_id": "L0", "room_id": "r1", "type": "shower", "source": "from_documents",
             "status": "unverified", "inferred": True, "build": True, "height": 2.0, "front_deg": 180.0,
             "footprint": {"center": [0.45, 0.45], "size": [0.9, 0.9], "rotation_deg": 0.0},
             "drawn_type": "unknown", "drawn_front_deg": None, "drawn_height": None,
             "drawn_footprint": {"center": [0.45, 0.45], "size": [0.9, 0.9], "rotation_deg": 0.0},
             "adjusted_by_ai": {"by": "code", "stage": "reading", "rule": "wet_cluster", "reason": "split",
                                "changed": {"type": "unknown"}}}
    piece.update(extra)
    return piece


# ------------------------------------------------------------------------------------------------ the helper
def test_keep_drawn_records_when_missing():
    item = {"front_deg": 90.0}
    assert keep_drawn(item, "front_deg") is True and item["drawn_front_deg"] == 90.0
    other = {}
    assert keep_drawn(other, "type", "sofa") is True and other["drawn_type"] == "sofa"


def test_keep_drawn_fills_a_silent_none_for_a_piece_but_never_overwrites_a_recorded_value():
    item = {"drawn_front_deg": None}
    assert keep_drawn(item, "front_deg", 180.0, fill_silent=True) is True and item["drawn_front_deg"] == 180.0
    assert keep_drawn(item, "front_deg", 90.0, fill_silent=True) is False and item["drawn_front_deg"] == 180.0
    zero = {"drawn_front_deg": 0.0}                                # 0.0 is a value, not "missing"
    assert keep_drawn(zero, "front_deg", 90.0, fill_silent=True) is False and zero["drawn_front_deg"] == 0.0


def test_keep_drawn_leaves_a_none_of_an_opening_alone_by_default():
    """tests/test_door_types_20261026.py: a gap drawn with no operation keeps ``drawn_operation`` None whatever a later
    rule sets; only the piece sites ask for ``fill_silent``."""
    gap = {"drawn_operation": None, "operation": "sliding"}
    assert keep_drawn(gap, "operation", "sliding") is False and gap["drawn_operation"] is None


def test_keep_drawn_value_none_keeps_the_silent_marker():
    item = {}
    keep_drawn(item, "height", None)                               # missing, nothing to record: None (as before)
    assert "drawn_height" in item and item["drawn_height"] is None
    silent = {"drawn_height": None}
    assert keep_drawn(silent, "height", None, fill_silent=True) is False and silent["drawn_height"] is None
    held = {"drawn_height": 0.9}
    assert keep_drawn(held, "height", None, fill_silent=True) is False and held["drawn_height"] == 0.9


def test_keep_drawn_default_value_is_a_copy_of_the_current_one():
    item = {"footprint": {"center": [1.0, 2.0], "size": [1.0, 1.0], "rotation_deg": 0.0}}
    keep_drawn(item, "footprint")
    item["footprint"]["center"][0] = 9.0
    assert item["drawn_footprint"]["center"] == [1.0, 2.0]


# ------------------------------------------------------------------------------------------------ the chain
def test_shower_entry_records_the_front_before_its_turn_over_a_silent_drawing():
    piece = _shower()
    assert BD.shower_sides(piece, ROOM)["front"] == "wall"
    BD.shower_entry(piece, ROOM)
    assert piece["front_deg"] != 180.0                              # turned to its open side
    assert piece["drawn_front_deg"] == 180.0                        # the front before the turn
    assert piece["adjusted_by_ai"]["changed"]["front_deg"] == 180.0


def test_the_locked_check_passes_the_turned_shower_of_a_silent_drawing():
    src = _shower()
    fin = copy.deepcopy(src)
    BD.shower_entry(fin, ROOM)
    notes: list = []
    assert L._agent_problems(src, fin, False, "bathroom", notes=notes) == []
    assert notes and "silent on front_deg" in notes[0] and "f_L0_001" in notes[0]
    # the same piece without the fix (a rule that left the silent None in place) also passes: silent is a value
    left = dict(fin, drawn_front_deg=None)
    notes = []
    assert L._agent_problems(src, left, False, "bathroom", notes=notes) == []
    assert notes and "None, nothing recorded" in notes[0]


def test_check_with_notes_returns_the_notes_and_check_stays_a_list():
    src = _shower()
    fin = copy.deepcopy(src)
    BD.shower_entry(fin, ROOM)
    building = {"furniture": [src], "rooms": [ROOM], "walls": [], "openings": []}
    final = {"furniture": [fin], "rooms": [ROOM], "walls": [], "openings": []}
    problems, notes = L.check_with_notes(building, final, "complete")
    assert not [p for p in problems if "drawn_front_deg" in p] and notes
    assert L.check(building, final, "complete") == problems


def test_the_check_stays_strict_when_the_source_has_a_drawn_front():
    src = _shower(drawn_front_deg=180.0)
    turned = copy.deepcopy(src)
    BD.shower_entry(turned, ROOM)                                   # keeps the recorded 180
    assert L._agent_problems(src, turned, False, "bathroom") == []
    # a rule that turns the front and does not record the drawn one: refused, whichever way it forgot
    forgot = dict(turned, drawn_front_deg=None)
    assert any("drawn_front_deg" in p and "the drawn front 180.0" in p
               for p in L._agent_problems(src, forgot, False, "bathroom"))
    wrong = dict(turned, drawn_front_deg=90.0)
    assert any("drawn_front_deg" in p for p in L._agent_problems(src, wrong, False, "bathroom"))
    gone = {k: v for k, v in turned.items() if k != "drawn_front_deg"}
    assert any("front changed without drawn_front_deg" in p for p in L._agent_problems(src, gone, False, "bathroom"))


def test_a_silent_source_never_excuses_a_wrong_recorded_value():
    src = _shower()
    fin = copy.deepcopy(src)
    BD.shower_entry(fin, ROOM)
    fin["drawn_front_deg"] = 33.0                                   # neither None nor the value before the change
    assert any("drawn_front_deg" in p for p in L._agent_problems(src, fin, False, "bathroom"))


# ------------------------------------------------------------------------------------------------ the grep
def test_no_setdefault_of_a_drawn_key_is_left_in_wenart():
    pattern = re.compile(r"""setdefault\(\s*(?:f?["']drawn_|drawn_\w*)""")
    left = []
    for path in sorted((ROOT / "wenart").rglob("*.py")):
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line):
                left.append(f"{path.relative_to(ROOT)}:{no}: {line.strip()}")
    assert not left, "use wenart.drawn.keep_drawn:\n" + "\n".join(left)


# ------------------------------------------------------------------------------------------------ the two projects
@pytest.mark.slow
@pytest.mark.parametrize("project", ["real09", "real10"])
def test_cpu_stages_of_the_two_blocked_projects_no_longer_crash(project, tmp_path):
    """The pre-flight's reading and cpu_stages (fit, assets, decor with the rules, refit) on the project: before the
    round, ``crashed at cpu_stages`` (the refit's locked check). Minutes of CPU: opt in with WENART_D1_REPRO=1."""
    if not os.environ.get("WENART_D1_REPRO"):
        pytest.skip("opt in with WENART_D1_REPRO=1 (the reading and the refit of a whole project, 5 to 20 min)")
    if not (ROOT / "projects" / project).is_dir():
        pytest.skip(f"projects/{project} is not here")
    from wenart import preflight as PF
    from wenart.preflight import stages as ST

    ctx = PF.Context(project=project, work=tmp_path)
    keep = [s for s in ST.STAGES if s.name in ("reading", "cpu_stages")]
    rep = PF.run_stages(keep, ctx)
    rows = {r["name"]: r for r in rep["stages"]} if isinstance(rep.get("stages"), list) else {}
    assert not str(rep.get("verdict", "")).startswith("crashed at cpu_stages"), rep.get("verdict")
    if rows:
        assert rows["cpu_stages"]["status"] != "failed", rows["cpu_stages"]["log_tail"]


# ------------------------------------------------------------------------------------------------ nothing silent
def test_the_layout_path_records_the_locked_check_notes(tmp_path, monkeypatch):
    """layout.py used ``LK.check`` and dropped the notes: its acceptance of a silent drawn value was silent. The notes
    are now in ``completion.json`` and ``completion_report.md``."""
    import json
    from wenart import building as B
    from wenart.furniture import layout as LAY
    from conftest import load_truth
    from test_complete import FakeChooser

    real = L.check_with_notes

    def with_note(*args, **kwargs):
        problems, notes = real(*args, **kwargs)
        return problems, notes + ["f_x: the drawing is silent on front_deg: accepted (round D1)"]

    monkeypatch.setattr(L, "check_with_notes", with_note)
    src = tmp_path / "building.json"
    B.save(load_truth("synthetic-01"), src)
    out = tmp_path / "out" / "building_furnished.json"
    rc = LAY.main([str(src), "--out", str(out), "--server", "http://127.0.0.1:1/v1"], client_factory=FakeChooser)
    assert rc == 0
    completion = json.loads((out.parent / "completion.json").read_text())
    assert completion["locked_notes"] == ["f_x: the drawing is silent on front_deg: accepted (round D1)"]
    assert "Locked check notes" in (out.parent / "completion_report.md").read_text()
