"""The user's lessons for the architect (wenart/blender/architect_lessons.py, wenart/agent/lessons.py; user request of
25 Oct 2026: "the architect should ask the questions and corrections I was asking all along the build; use AI to
understand what I was asking and keep developing with the future requests"). CPU, a scripted model."""
import json
import shutil
from pathlib import Path

import pytest

from wenart.agent import lessons as LA
from wenart.agent.model import MockModel
from wenart.blender import architect as AR
from wenart.blender import architect_details as AD
from wenart.blender import architect_lessons as L

ROOT = Path(__file__).resolve().parents[1]
REAL04 = ROOT / "results" / "furniture" / "real04" / "building_agent.json"


def test_every_lesson_is_well_formed_and_its_rules_exist():
    xs = L.lessons()
    assert len(xs) >= 25 and len({x["id"] for x in xs}) == len(xs)
    known = set(AR.ORDER) | {"build"}
    for x in xs:
        assert x["status"] in L.STATUSES and x["area"] in L.AREAS and x["request"] and x["lesson"], x["id"]
        if x["area"] == "reading":          # its measures are reading checks, gates and tests (RC<n>, gate:<name>, test:<file>::<test>); one with none is shown in the packet
            assert L.reading_measure_problems(x) == [], (x["id"], x["checks"])
        else:
            tests = [c for c in x.get("checks") or [] if str(c).startswith("test:")]     # a named test pins the rule of an architect lesson too (round M1)
            assert L.reading_measure_problems({"checks": tests}) == [], (x["id"], x["checks"])
            assert set(x.get("checks") or []) - set(tests) <= known, (x["id"], x["checks"])
            assert x["status"] == "process" or x["checks"], x["id"]          # a lesson is checked, or how we work
    # the user's requests of this round are there: taste, decor, groups, pillows, terraces, details, the pool deck
    words = " ".join(x["request"] for x in xs).lower()
    for w in ("taste", "decor", "groups", "pillows", "terrace", "stairs", "making any sense", "clashing"):
        assert w in words, w
    assert {"S2", "S3", "S4", "U1", "D3", "K1", "K2", "K3"} <= {c for x in xs for c in x.get("checks") or []}


def test_the_ai_prompt_and_the_report_carry_the_lessons():
    text = L.prompt_text()
    assert text.startswith("What the user has taught us") and "terrace" in text and "process" not in text
    review = {"questions": [{"id": "F5", "status": "fixed", "counts": {"open": 0}},
                            {"id": "U1", "status": "open", "counts": {"open": 2}}]}
    rows = {r["id"]: r for r in L.status_rows(review)}
    assert rows["UL14"]["result"] == "F5 fixed" and "U1 open (2 open)" in rows["UL20"]["result"]
    md = "\n".join(L.report_md(review))
    assert "## What the user taught me" in md and "| UL14 |" in md
    from wenart.agent import architect_ai as AI
    assert "What the user has taught us" in AI.system_prompt()


def test_a_new_request_becomes_a_lesson_with_or_without_ai(tmp_path):
    path = tmp_path / "lessons.json"
    shutil.copy(L.LESSONS_FILE, path)
    want = L.next_id(L.lessons(path))                 # ids have gaps, so the next id is not the count + 1
    raw = LA.add_with_ai("the bathrooms need towels", None, path=path)
    assert raw["id"] == want and raw["status"] == "open" and raw["lesson"] == "the bathrooms need towels"

    def reply(body):
        enum = body["response_format"]["json_schema"]["schema"]["properties"]["checks"]["items"]["enum"]
        assert "S3" in enum and "the kitchen needs" in body["messages"][-1]["content"]
        return {"lesson": "Every kitchen counter is styled with a few useful objects (a board, a bowl, a plant).",
                "area": "decor", "question": "Is every kitchen counter styled?", "checks": ["S3"]}

    model = MockModel(critic=[reply])
    rec = LA.add_with_ai("the kitchen needs some things on the counter", model, path=path)
    # an answer outside the schema is refused by the model wrapper: the request is kept as it is, open
    bad = LA.add_with_ai("the hall needs a mirror", MockModel(critic=[{"lesson": "x"}] * 2), path=path)
    assert bad["status"] == "open" and bad["lesson"] == "the hall needs a mirror"
    assert rec["status"] == "rule" and rec["checks"] == ["S3"] and rec["area"] == "decor"
    assert [x["id"] for x in L.lessons(path)][-3:] == [raw["id"], rec["id"], bad["id"]]


@pytest.mark.skipif(not REAL04.is_file(), reason="no committed real04 building")
def test_the_ai_checks_the_open_lessons_on_a_building(tmp_path):
    b = json.loads(REAL04.read_text(encoding="utf-8"))
    (tmp_path / "building_final.json").write_text(json.dumps(b), encoding="utf-8")

    def reply(body):
        data = json.loads(body["messages"][-1]["content"])
        ids = [x["id"] for x in data["lessons"]]
        assert data["building"]["rooms"] and "UL16" in ids
        return {"verdicts": [{"lesson": "UL16", "verdict": "issue", "elements": ["r_L-1_salon"],
                              "finding": "a dark walnut table beside light oak"}]}

    rec = LA.review_lessons(tmp_path, MockModel(critic=[reply]), out=lambda s: None)
    assert [v["lesson"] for v in rec["verdicts"]] == ["UL16"]
    md = (tmp_path / "orchestrator" / LA.REVIEW_MD).read_text(encoding="utf-8")
    assert "| UL16 | issue |" in md and "r_L-1_salon" in md


def test_the_rooms_are_checked_as_a_set_styled_and_complete():
    room = {"id": "r", "level_id": "L0", "room_type": "living", "polygon": [[0, 0], [5, 0], [5, 4], [0, 4]]}
    pieces = [{"id": "s", "type": "sofa", "room_id": "r", "asset": {"taste": {"wood_tone": "light", "metal": "black"}}},
              {"id": "t", "type": "table_coffee", "room_id": "r", "asset": {"taste": {"wood_tone": "dark"}}},
              {"id": "a", "type": "armchair", "room_id": "r", "asset": {"taste": {"wood_tone": "medium",
                                                                               "metal": "brass"}}}]
    b = {"rooms": [room], "furniture": pieces, "decor": [{"id": "d", "type": "vase", "room_id": "r"}]}
    s2, s3, s4 = AD.styled_rooms(b)
    assert s2["status"] == "open" and "3 wood tones" in s2["answers"][0]["found"] and "2 metal" in s2["answers"][0]["found"]
    assert s3["status"] == "open" and "holds 1 decor" in s3["answers"][0]["found"]
    assert s4["status"] == "open" and "side_table or floor_lamp" in s4["answers"][0]["found"]
    assert "a rug" in s4["answers"][0]["found"]


def test_the_ai_gets_the_checks_evidence_and_the_rooms_facts():
    """25 Oct 2026 pod run: the AI answered "unknown" for 11 of 13 lessons (it saw room names and furniture types
    only). Each lesson now carries what its code checks found, the open findings first, and the rooms their area,
    open-air flag and the models' wood tone and metal."""
    arch = {"questions": [{"id": "U1", "question": "Is the furniture on the terrace made for outside?",
                           "status": "open", "counts": {"ok": 1, "open": 1},
                           "answers": [{"element": "f1", "found": "teak table", "status": "ok"},
                                       {"element": "f2", "found": "an upholstered armchair outside",
                                        "status": "open"}]}]}
    ev = LA.check_evidence(arch, ["U1", "Z9"])
    assert list(ev) == ["U1"] and ev["U1"]["found"][0].startswith("f2: an upholstered armchair")
    b = {"rooms": [{"id": "t", "room_type": "terrace", "level_id": "L1", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}],
         "furniture": [{"id": "f1", "type": "table_dining", "room_id": "t", "source": "added_by_ai",
                        "asset": {"taste": {"wood_tone": "medium", "metal": "black"}}}]}
    room = LA.building_facts(b, arch)["rooms"][0]
    assert room["area_m2"] == 12.0 and room["open_air"] is True
    assert room["furniture"] == [{"id": "f1", "type": "table_dining", "source": "added_by_ai", "wood_tone": "medium",
                                  "metal": "black"}]


# ---------------------------------------------------------------------------------------------------- review pass 4, cause 9
def test_the_architects_prompt_carries_a_lesson_of_every_architect_area_and_none_of_the_reading_area():
    """The newest 40 lessons of all areas were all reading lessons (UL739 to UL778, area ``other``): the AI architect's prompt held no furniture, decor,
    terrace or site lesson. The prompt is chosen per area, newest first across the areas, and never takes a reading lesson."""
    xs = [x for x in L.lessons() if x["status"] != "process"]
    text = L.prompt_text()
    areas = {x["area"] for x in xs if x["area"] not in (L.READING_AREA, "process")}      # the process area: how we work, no prompt takes it (pass 5, item 6)
    assert len(areas) <= L.PROMPT_LIMIT, "more areas than the prompt's limit: the rule needs a second round"
    for a in sorted(areas):
        assert any(f"- {x['lesson']}" in text for x in xs if x["area"] == a), f"no lesson of area {a} in the architect's prompt"
    assert not any(f"- {x['lesson']}" in text for x in xs if x["area"] == L.READING_AREA), "a reading lesson in the architect's prompt"
    assert text.count("\n- ") <= L.PROMPT_LIMIT and "terrace" in text
    # the reading agent's prompt is the reading area, nothing else
    rd = L.prompt_text(consumer="reading")
    assert rd and all(any(x["lesson"] in line for x in xs if x["area"] == L.READING_AREA) for line in rd.splitlines()[1:])
    # the lessons of the reading rounds R1 to R4 are tagged for the stage they teach
    assert all(x["area"] == L.READING_AREA for x in L.lessons() if 731 <= int(x["id"][2:]) <= 778)


def test_the_prompt_takes_the_newest_per_area_in_turn_and_the_limit_is_kept(tmp_path):
    path = tmp_path / "lessons.json"
    items = [{"id": f"UL{n}", "date": f"2026-12-{n % 28 + 1:02d}", "area": "reading", "status": "open", "request": "r", "lesson": f"reading lesson {n}"}
             for n in range(100, 160)]
    items += [{"id": f"UL{n}", "date": "2026-01-01", "area": a, "status": "open", "request": "r", "lesson": f"{a} lesson {n}"}
              for n, a in ((1, "furniture"), (2, "furniture"), (3, "decor"), (4, "site"), (5, "other"))]
    items.append({"id": "UL6", "date": "2026-01-02", "area": "furniture", "status": "process", "request": "r", "lesson": "how we work"})
    path.write_text(json.dumps({"version": 1, "lessons": items}), encoding="utf-8")
    text = L.prompt_text(path, limit=4)
    lines = text.splitlines()[1:]
    assert len(lines) == 4 and not any("reading" in x for x in lines) and not any("how we work" in x for x in lines)
    assert {x.split()[1] for x in lines} == {"furniture", "decor", "site", "other"}              # one of each area before a second of furniture
    assert len(L.prompt_text(path, limit=40).splitlines()) == 1 + 5                                 # every architect lesson, no reading, no process
    assert len(L.prompt_text(path, limit=3, consumer="reading").splitlines()) == 1 + 3


def test_a_new_lesson_has_the_area_of_the_stage_it_teaches(tmp_path):
    path = tmp_path / "lessons.json"
    path.write_text(json.dumps({"version": 1, "lessons": []}), encoding="utf-8")
    assert LA.add_with_ai("the reading agent's gate must compare findings by identity", None, path=path)["area"] == "reading"
    assert LA.add_with_ai("a verdict on a finding with no fit rule refutes nothing", None, path=path)["area"] == "reading"
    assert LA.add_with_ai("the bathrooms need towels", None, path=path)["area"] == "other"
    assert LA.add_with_ai("the bathrooms need towels", None, path=path, area="decor")["area"] == "decor"
    # a model that answers "other" for a reading matter does not make it other; one that names an area keeps it
    reply = {"lesson": "The reading's packet must show everything its questions point at.", "area": "other", "question": "Does the packet show it?", "checks": []}
    assert LA.add_with_ai("the packet", MockModel(critic=[reply]), path=path)["area"] == "reading"
    reply = dict(reply, lesson="Every kitchen counter is styled.", area="decor")
    assert LA.add_with_ai("kitchen counters", MockModel(critic=[reply]), path=path)["area"] == "decor"


def test_p5_5_the_guess_of_a_lessons_area_does_not_take_the_architects_words_and_a_given_area_wins(tmp_path):
    """Review pass 5, item 5: "reading", "proposal", "anchor", "pinned" are words of the furnished building too; a lesson misrouted to ``reading`` leaves the
    architect's prompt for good. The guess takes phrases of the reading stage only (never a round label), and a given area is always used."""
    from tests.test_generality import SPECIFIC

    for text in ("Every living room keeps one anchor piece, never a second sofa", "the kitchen proposal shows the island", "the sink is pinned to the plot boundary",
                 "the reader of the meter sees the door", "round r2 of the garden", "the gate of the garden stays open", "the reading lamp stands by the sofa"):
        assert L.guess_area(text) == "other", text
    for text in ("the reading agent's gate compares findings", "a verdict has a fit rule", "the self-check of the reading", "a stacking anchor is pinned",
                 "the standing decision of a published file", "the packet identity names the commit"):
        assert L.guess_area(text) == "reading", text
    assert all((" " in w or "-" in w or "_" in w) and not SPECIFIC.search(w) and "round r" not in w for w in L.READING_WORDS), L.READING_WORDS
    path = tmp_path / "lessons.json"
    path.write_text(json.dumps({"version": 1, "lessons": []}), encoding="utf-8")
    assert LA.add_with_ai("the self-check lists the walls", None, path=path, area="other")["area"] == "other"          # an explicit area always wins
    assert L.add_lesson("the self-check lists the walls", area="other", path=path)["area"] == "other"
    assert L.add_lesson("the self-check lists the walls", path=path)["area"] == "reading"                             # no area: the guess
    assert L.add_lesson("the kitchen proposal", path=path)["area"] == "other"


def test_p5_6_the_architects_prompt_takes_no_lesson_of_area_process_and_the_structure_lessons_are_of_the_reading_area():
    xs = [x for x in L.lessons() if x["status"] != "process"]
    text = L.prompt_text()
    process = [x for x in xs if x["area"] == "process"]
    assert process, "the stored lessons hold area process lessons of another status"
    assert not any(f"- {x['lesson']}" in text for x in process), "a process-area lesson in the architect's prompt"
    # the structure lessons of the F1 round (completion and hull rules, pre-flight, replay, fuzz) are the reading side's
    by = {x["id"]: x for x in L.lessons()}
    for n in list(range(702, 705)) + list(range(706, 713)) + list(range(714, 731)):
        assert by[f"UL{n}"]["area"] == L.READING_AREA, n
    assert not any(f"- {by[f'UL{n}']['lesson']}" in text for n in range(719, 731)), "a completion or hull lesson in the architect's prompt"


# ---------------------------------------------------------------------------------------------------- review pass 5, item 7
def test_p5_7_a_reading_lesson_names_its_measure_and_a_name_that_does_not_resolve_is_refused():
    ok = {"id": "UL1", "area": "reading", "checks": ["build", "gate:preflight",
                                                      "test:tests/test_lessons.py::test_p5_7_a_reading_lesson_names_its_measure_and_a_name_that_does_not_resolve_is_refused"]}
    assert L.reading_measure_problems(ok) == []
    assert L.reading_measure_problems({"checks": ["RC3", "RC7:low"]}) == []
    for bad in ("RC99", "gate:nothing", "test:tests/test_lessons.py::test_no_such_thing", "test:tests/no_file.py::test_x", "F5"):
        assert L.reading_measure_problems({"checks": [bad]}), bad


def test_p5_7_the_reading_lessons_shown_are_the_unmeasured_first_newest_first_then_the_measured(tmp_path):
    path = tmp_path / "lessons.json"
    items = [{"id": f"UL{n}", "date": f"2026-12-{n % 28 + 1:02d}", "area": "reading", "status": "open", "request": "r", "lesson": f"reading lesson {n}",
              "checks": ["gate:score"] if n % 2 else []} for n in range(100, 110)]
    items.append({"id": "UL200", "date": "2026-12-28", "area": "reading", "status": "process", "request": "r", "lesson": "how we work", "checks": []})
    items.append({"id": "UL201", "date": "2026-12-28", "area": "furniture", "status": "open", "request": "r", "lesson": "a chair", "checks": ["F5"]})
    path.write_text(json.dumps({"version": 1, "lessons": items}), encoding="utf-8")
    shown = L.reading_lessons(path, 8)
    assert len(shown) == 8 and not {"UL200", "UL201"} & {x["id"] for x in shown}
    unmeasured = [x for x in shown if not x["checks"]]
    assert len(unmeasured) == 5 and [x["id"] for x in shown[:5]] == [x["id"] for x in unmeasured]          # every unmeasured one before any measured one
    assert [x["date"] for x in unmeasured] == sorted((x["date"] for x in unmeasured), reverse=True)
    assert len(L.reading_lessons(path, 3)) == 3 and all(not x["checks"] for x in L.reading_lessons(path, 3))
    md = L.reading_md(path, 8, chars=12)
    assert md[0] == "## What the user has taught us about reading" and sum(1 for x in md if x.startswith("- **UL")) == 8
    assert all("how we work" not in x and "a chair" not in x for x in md) and any("(measured by gate:score)" in x for x in md)
    assert any(x.endswith(" ...") for x in md if x.startswith("- **UL"))                                    # cut to the named length
    assert L.reading_md(tmp_path / "none.json") == []


def test_p5_7_the_limit_shows_every_lesson_that_nothing_measures_and_the_values_are_named():
    from wenart.reading_agent import BUILTIN, params

    unmeasured = [x for x in L.lessons() if x["area"] == "reading" and x["status"] != "process" and not x.get("checks")]
    shown = {x["id"] for x in L.reading_lessons()}
    assert unmeasured and {x["id"] for x in unmeasured} <= shown, "a reading lesson that nothing measures is cut from the packet"
    for name in ("reading_lessons_limit", "reading_lesson_chars"):
        assert name in BUILTIN and params()[name] == BUILTIN[name]
        assert any(line.lstrip().startswith(name + ":") for line in (Path(L.LESSONS_FILE).parents[1] / "defaults.yaml").read_text(encoding="utf-8").splitlines()), name
    assert L.prompt_text(consumer="reading").count("\n- ") <= L.PROMPT_LIMIT
