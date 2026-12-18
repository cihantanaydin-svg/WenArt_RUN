"""Round R1 (9 Dec 2026; phase 2 of docs/roadmap_structure.md): the reasoning reader's harness, ``wenart/reading_agent``.

A model that runs OUTSIDE the pipeline (an agent of a Claude Code session) reads a packet and writes one ``proposals.json``;
code measures every proposal against the drawing. The test case is a synthetic project with a known truth
(``synthetic-43-storey-twice``: a set of plans drawn twice, a bracket-named alternative, a terrace and a roof plan under one
label), read by the pipeline's own stages and drawn from its DXF; no pod, no model, no network.
"""
from __future__ import annotations

import ast
import copy
import json
import re
import shutil
from types import SimpleNamespace
from pathlib import Path

import pytest
import yaml

from wenart import reading_agent as RA
from wenart.ingest import pipeline as P
from wenart.reading_agent import measure as MS
from wenart.reading_agent import packet as PK
from wenart.reading_agent import schemas as SC
from wenart.reading_agent import verify as VF
from wenart.reading_agent import source as SR

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "synthetic-43-storey-twice"
PROJECTS = ROOT / "projects"
pytestmark = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")


@pytest.fixture(scope="module")
def reading(tmp_path_factory):
    """The fresh reading of the synthetic project (the pipeline's own stages, no AI answers)."""
    out = tmp_path_factory.mktemp("r1reading") / PROJECT
    out.mkdir(parents=True)
    P.run_project(PROJECTS / PROJECT, out, no_ai=True)
    return out


@pytest.fixture(scope="module")
def packet(reading, tmp_path_factory):
    out = tmp_path_factory.mktemp("r1packet") / PROJECT
    PK.make(PROJECT, out, reading=reading, projects_dir=PROJECTS, loop_dir=out / "no_loop", log=lambda *_: None)
    return out


PROJECT_SECTION = "synthetic-07"


@pytest.fixture(scope="module")
def reading07(tmp_path_factory):
    """The fresh reading of the project that has a section, a site plan and elevations (a storey the plans do not draw)."""
    out = tmp_path_factory.mktemp("r1reading07") / PROJECT_SECTION
    out.mkdir(parents=True)
    P.run_project(PROJECTS / PROJECT_SECTION, out, no_ai=True)
    return out


@pytest.fixture(scope="module")
def packet07(reading07, tmp_path_factory):
    out = tmp_path_factory.mktemp("r1packet07") / PROJECT_SECTION
    PK.make(PROJECT_SECTION, out, reading=reading07, projects_dir=PROJECTS, loop_dir=out / "no_loop", log=lambda *_: None)
    return out


# ----------------------------------------------------------------------------------------------- item 1: the packet
def test_the_packet_has_every_file_of_the_brief(packet):
    for name in ("packet.md", "draft.json", "questions.json", "tools.md", "images.json", "packet.json"):
        assert (packet / name).is_file(), name
    assert (packet / "reading" / "building.json").is_file() and (packet / "reading" / "sheets.json").is_file()
    assert any((packet / "images").glob("sheet-*.jpg")), "a sheet image"
    assert any((packet / "images").glob("region-*.jpg")), "a region crop"


def test_p5_7_packet_md_teaches_the_reader_what_the_user_taught_about_reading(packet):
    from wenart.blender import architect_lessons as LS

    md = (packet / "packet.md").read_text(encoding="utf-8")
    assert "## What the user has taught us about reading" in md and md.index("## What the user has taught us about reading") < md.index("## The ids you may point at")
    shown = LS.reading_lessons()
    assert shown and all(f"**{x['id']}**" in md for x in shown)
    manifest = json.loads((packet / "packet.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["reading_lessons"] == len(shown)
    assert not any(f"**{x['id']}**" in md for x in LS.lessons() if x["area"] != "reading")


def test_every_region_of_the_draft_is_cropped_with_its_id_class_and_level_in_the_banner(packet):
    draft = json.loads((packet / "draft.json").read_text(encoding="utf-8"))
    images = json.loads((packet / "images.json").read_text(encoding="utf-8"))
    assert len(draft["regions"]) == 9
    for r in draft["regions"]:
        entry = images[f"region-{r['id']}"]
        assert (packet / entry["path"]).is_file()
        assert r["id"] in entry["text"] and str(r["class"]) in entry["text"]
        if r["level"]:
            assert r["level"] in entry["text"]
        assert entry["banner_px"] > 0 and entry["size"][1] > entry["banner_px"]


def test_the_draft_holds_the_levels_regions_walls_decisions_and_the_self_check(packet):
    draft = json.loads((packet / "draft.json").read_text(encoding="utf-8"))
    assert [lv["id"] for lv in draft["levels"]] == ["L0", "L0b", "L1", "L2", "L3"]
    assert draft["levels"][2]["elevation"] == 3.0 and draft["levels"][2]["elevation_source"] == "level_mark"
    per = draft["per_level"]["L0"]
    assert per["walls"]["count"] > 0 and per["walls"]["walls"][0][0].startswith("w_")
    assert per["line_sets"]["count"] > 0, "a fresh reading holds its wall-or-notation decisions"
    ls = per["line_sets"]["line_sets"][0]
    assert ls["id"].startswith("ls_L0_") and ls["role"] in ("wall", "notation")
    assert "findings" in draft["self_check"] and "verdict" in draft["self_check"]
    assert {c["region"] for lv in draft["levels"] for c in lv.get("copies", [])}, "the copies of the set drawn twice"


def test_the_questions_have_ids_kinds_crops_and_the_draft_answer(packet):
    qs = json.loads((packet / "questions.json").read_text(encoding="utf-8"))["questions"]
    assert qs and [q["id"] for q in qs] == [f"q{i + 1:03d}" for i in range(len(qs))]
    kinds = {q["kind"] for q in qs}
    assert kinds <= {"line_set", "gap", "self_check", "loop_finding", "level_low", "stair", "completion", "region"}
    for q in qs:
        assert q["draft_answer"] is not None and q["why"] and isinstance(q["points_at"], list)
        if q["image"]:
            assert (packet / q["image"]).is_file()
    assert any(q["image"] for q in qs)


def test_a_pixel_box_on_a_packet_image_resolves_to_the_drawn_thing_under_it(packet):
    src = SR.Source.from_packet(packet, PROJECTS)
    entry = src.images["region-r3"]
    w, h = entry["size"]
    t = src.resolve(f"image:region-r3:0,{entry['banner_px']},{w},{h}")      # the whole drawing of the crop
    r3 = src.regions["r3"]
    assert t.kind == "image_box" and t.region == "r3"
    padx, pady = (r3["box"][2] - r3["box"][0]) * 0.04, (r3["box"][3] - r3["box"][1]) * 0.04
    assert t.box[0] == pytest.approx(r3["box"][0] - padx, abs=1.0) and t.box[3] == pytest.approx(r3["box"][3] + pady, abs=1.0)
    inside = src.things_in(t, 0.0)
    assert any(i["kind"] == "wall" for i in inside) and any(i["kind"] == "room" for i in inside)
    with pytest.raises(SR.ResolveError):
        src.resolve(f"image:region-r3:0,0,{w + 5},{h}")                      # outside the image
    with pytest.raises(SR.ResolveError):
        src.resolve("image:no-such-image:0,0,10,10")


def test_the_resolver_names_every_kind_of_id_and_refuses_the_rest(packet):
    src = SR.Source.from_packet(packet, PROJECTS)
    wall = next(iter(src.walls))
    opening = next(iter(src.openings))
    room = next(iter(src.rooms))
    assert src.resolve("r3").kind == "region" and src.resolve("L1").kind == "level"
    assert src.resolve(wall).kind == "wall" and src.resolve(opening).kind == "opening" and src.resolve(room).kind == "room"
    assert src.resolve("ls_L0_001").kind == "line_set"
    for bad in ("nothing", "w_L9_999", "ls_L0_999"):
        with pytest.raises(SR.ResolveError):
            src.resolve(bad)


def test_round_two_adds_the_feedback_of_the_last_verify(packet, reading, tmp_path):
    out = tmp_path / PROJECT
    shutil.copytree(packet, out)
    (out / "round1").mkdir()
    (out / "round1" / "feedback.md").write_text("# feedback\n- p001 rejected: the measurement\n", encoding="utf-8")
    m = PK.make(PROJECT, out, round_n=2, projects_dir=PROJECTS, loop_dir=out / "no_loop", log=lambda *_: None)
    assert m["feedback"] == "feedback.md" and "p001 rejected" in (out / "feedback.md").read_text(encoding="utf-8")


def test_packet_md_names_the_proposal_kinds_and_the_rules_of_the_answer(packet):
    text = (packet / "packet.md").read_text(encoding="utf-8")
    for kind in ("region_class", "storey", "repeat_of", "stacking_anchor", "line_role", "opening_type", "stair_route",
                 "completion", "storey_from_section", "question_answer"):
        assert f"`{kind}`" in text, kind
    assert "never type a coordinate" in text and "rejected whole" in text


# ----------------------------------------------------------------------------------------------- item 2: measure
@pytest.fixture()
def msrc(packet, tmp_path):
    out = tmp_path / PROJECT
    shutil.copytree(packet, out)
    return SR.Source.from_packet(out, PROJECTS), out


def test_measure_distance_is_the_metres_between_two_drawn_things(msrc):
    src, out = msrc
    wall = src.walls["w_L0_001"]
    opening = next(o for o in src.openings.values() if o["level_id"] == "L0")
    res = MS.measure(src, "distance", wall["id"], opening["id"], packet=out)
    cx = ((wall["start"][0] + wall["end"][0]) / 2, (wall["start"][1] + wall["end"][1]) / 2)
    want = ((cx[0] - opening["center"][0]) ** 2 + (cx[1] - opening["center"][1]) ** 2) ** 0.5
    assert res["centre_distance_m"] == pytest.approx(want, abs=0.002) and res["nearest_m"] <= res["centre_distance_m"]
    assert MS.measure(src, "distance", wall["id"], None, packet=out)["error"].startswith("distance needs --to")


def test_measure_area_of_a_room_equals_its_polygon_and_a_region_is_a_box(msrc):
    src, out = msrc
    room = next(iter(src.rooms.values()))
    res = MS.measure(src, "area", room["id"], packet=out)
    from wenart.reading_agent.source import poly_area
    assert res["area_m2"] == pytest.approx(poly_area(room["polygon"]), abs=0.002)
    assert MS.measure(src, "area", "r3", packet=out)["area_m2"] > 0
    assert "error" in MS.measure(src, "area", next(iter(src.walls)), packet=out)         # a wall is no closed outline


def test_measure_text_and_layers_read_the_drawing_at_a_place(msrc):
    src, out = msrc
    room = next(iter(src.rooms.values()))
    res = MS.measure(src, "text", room["id"], packet=out)
    assert res["count"] >= 1 and all(t["id"].startswith(("TEXT:", "MTEXT:", "ATTRIB:", "ATTDEF:")) for t in res["texts"])
    lay = MS.measure(src, "layers", next(iter(src.walls)), packet=out)
    assert lay["layer_count"] >= 1 and all({"layer", "name_means", "entities", "types", "ids"} <= set(r) for r in lay["layers"])
    assert sum(r["entities"] for r in lay["layers"]) >= 1


def test_measure_lines_lists_the_line_sets_with_their_deciders_and_the_walls(msrc):
    src, out = msrc
    res = MS.measure(src, "lines", "w_L0_001", packet=out)
    assert res["line_sets"] and all({"id", "role", "decided_by", "margin"} <= set(r) for r in res["line_sets"])
    assert any(w["id"] == "w_L0_001" for w in res["walls"])


def test_measure_zoom_writes_a_packet_image_that_resolves_a_pixel_box(msrc):
    src, out = msrc
    res = MS.measure(src, "zoom", "w_L0_001", packet=out)
    assert (out / res["image"]).is_file() and res["name"] == "zoom-001"
    again = SR.Source.from_packet(out, PROJECTS)
    assert res["name"] in again.images
    w, h = res["size"]
    t = again.resolve(f"image:{res['name']}:0,{again.images[res['name']]['banner_px']},{w},{h}")
    assert t.kind == "image_box" and t.file
    assert MS.measure(again, "zoom", "w_L0_001", packet=out)["name"] == "zoom-002"


def test_measure_refuses_what_it_cannot_resolve_and_the_cli_prints_json(msrc, capsys):
    src, out = msrc
    assert "error" in MS.measure(src, "text", "w_L9_999", packet=out)
    assert "error" in MS.measure(src, "nonsense", "w_L0_001", packet=out)
    from wenart.reading_agent import __main__ as CLI
    code = CLI.main(["measure", "--project", PROJECT, "--packet", str(out), "--what", "area", "--at", "r3",
                     "--projects-dir", str(PROJECTS)])
    assert code == 0 and json.loads(capsys.readouterr().out)["area_m2"] > 0
    code = CLI.main(["measure", "--project", PROJECT, "--packet", str(out), "--what", "text", "--at", "zzz"])
    assert code == 1


# ----------------------------------------------------------------------------------------------- item 3: the proposals file
def _doc(*proposals):
    return {"model": "test reader", "round": 1, "project": PROJECT, "proposals": list(proposals)}


def test_every_kind_has_a_valid_example_and_the_format_text_names_it():
    assert set(SC.EXAMPLES) == set(SC.KINDS) and len(SC.KINDS) == 19   # R2: finding_verdict, room_add, opening_add; R4 cause 8: standing_veto; S13: elevation_feature; S14: tag_binding; S15: outdoor_outline, region_block; S21: outdoor_kind
    for kind, ex in SC.EXAMPLES.items():
        assert ex["kind"] == kind
        assert SC.problems(_doc(ex)) == [], kind
        assert f"`{kind}`" in SC.FORMAT_MD
    text = json.dumps(_doc(*SC.EXAMPLES.values()), indent=1)
    assert len(SC.parse(text)["proposals"]) == 19
    from wenart.schema import contracts as C
    assert C.check_proposals(_doc(*SC.EXAMPLES.values())) == []


def _bad(kind, mutate):
    ex = copy.deepcopy(SC.EXAMPLES[kind])
    mutate(ex)
    return SC.problems(_doc(ex))


def test_a_malformed_proposal_of_every_kind_is_rejected_with_the_fault():
    for kind in SC.KINDS:
        assert _bad(kind, lambda e: e.update(kind="made_up")), kind                          # an unknown kind
        assert _bad(kind, lambda e: e.pop("id")), kind                                       # a missing id
        assert _bad(kind, lambda e: e["answer"].update(extra="x")), kind                     # an unknown answer key
        assert _bad(kind, lambda e: e.update(confidence=1.5)), kind
        assert _bad(kind, lambda e: e.update(reason="x" * 400)), kind
        assert _bad(kind, lambda e: e.update(points_at=[])), kind
        assert _bad(kind, lambda e: e.update(note="hello")), kind                            # an unknown proposal key
        assert _bad(kind, lambda e: e["answer"].update(at_m=["1", "2"])), kind
    assert any("number" in p for p in _bad("region_class", lambda e: e["answer"].update({"class": 3})))
    assert any("one of" in p for p in _bad("region_class", lambda e: e["answer"].update({"class": "kitchen"})))
    assert any("exactly one of" in p for p in _bad("storey", lambda e: e["answer"].update(elevation={"metres": "3.5"})))
    assert any("number" in p for p in _bad("storey", lambda e: e["answer"].update(elevation={"from_text": 3.5})))
    assert any("takes 2" in p for p in _bad("stacking_anchor", lambda e: e.update(points_at=["a"])))
    assert any("keep" in p for p in _bad("question_answer", lambda e: e["answer"].update({"as": "keep"})))
    assert any("one of" in p for p in _bad("stair_route", lambda e: e["answer"].update(direction="sideways")))


def test_a_coordinate_anywhere_rejects_the_file_but_a_pixel_box_of_a_packet_image_is_fine():
    assert _bad("repeat_of", lambda e: e["answer"].update(repeat_of="12.5, 3.25"))
    assert _bad("repeat_of", lambda e: e.update(points_at=["r5", "(3.2; 4.1)"]))
    assert _bad("line_role", lambda e: e["answer"].update(role="wall", start=["1", "2"]))
    ok = copy.deepcopy(SC.EXAMPLES["line_role"])
    ok["points_at"] = ["image:region-r3:120,80,340,200"]
    assert SC.problems(_doc(ok)) == []


def test_the_file_is_rejected_whole_with_the_line_of_the_fault():
    good, bad = copy.deepcopy(SC.EXAMPLES["region_class"]), copy.deepcopy(SC.EXAMPLES["repeat_of"])
    bad["answer"]["repeat_of"] = 7
    text = '{\n "model": "m",\n "round": 1,\n "project": "p",\n "proposals": [\n' + json.dumps(good) + ',\n\n' + json.dumps(bad) + '\n]}'
    with pytest.raises(SC.Rejected) as exc:
        SC.parse(text)
    assert "line 8:" in str(exc.value) and "line 6:" not in str(exc.value)
    with pytest.raises(SC.Rejected) as exc:
        SC.parse('{"model": "m",\n "round": 1,\n "project": "p",\n "proposals": [ {"id": "a" ')
    assert "line 4:" in str(exc.value) and "not valid JSON" in str(exc.value)
    dup = _doc(copy.deepcopy(SC.EXAMPLES["region_class"]), copy.deepcopy(SC.EXAMPLES["region_class"]))
    assert any("used twice" in p for p in SC.problems(dup))
    assert SC.problems([1, 2]) and SC.problems({"model": "m"}) and SC.problems(_doc()) == []
    assert SC.problems(dict(_doc(), extra=1)) and SC.problems(dict(_doc(), round=0))


def test_the_packet_takes_its_format_text_from_the_schema_module():
    assert PK.FORMAT_MD == SC.FORMAT_MD


# ----------------------------------------------------------------------------------------------- item 4: verify
def _prop(pid, kind, points, answer, reason="the reader's reason", confidence=0.8):
    return {"id": pid, "kind": kind, "points_at": points, "answer": answer, "reason": reason, "confidence": confidence}


def _verify(packet, project, proposals, tmp_path, name="round1", model="test reader"):
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps({"model": model, "round": 1, "project": project, "proposals": proposals}, indent=1), encoding="utf-8")
    out = tmp_path / name
    res = VF.verify(project, packet, path, out, PROJECTS)
    return res, {v["id"]: v for v in res["verdicts"]}, out


def test_verify_measures_a_right_and_a_wrong_proposal_of_every_kind(packet, packet07, tmp_path):
    src = SR.Source.from_packet(packet, PROJECTS)
    draft = json.loads((packet / "draft.json").read_text(encoding="utf-8"))
    title_of = {r["id"]: r["title_id"] for r in draft["regions"]}
    props = [
        # region_class: the title confirms; a plan is no section
        _prop("rc_ok", "region_class", ["r2"], {"class": "floor_plan"}),
        _prop("rc_bad", "region_class", ["r3"], {"class": "section"}),
        # storey: the title's own mark gives the elevation; a title that names another storey
        _prop("st_ok", "storey", ["r3"], {"level_name": "1. Kat", "elevation": {"from_text": title_of["r3"]}}),
        _prop("st_bad", "storey", ["r4"], {"level_name": "1. Kat"}),
        # repeat_of
        _prop("rp_ok", "repeat_of", ["r6"], {"repeat_of": "r2"}),
        _prop("rp_bad", "repeat_of", ["r3"], {"repeat_of": "r5"}),
        # stacking_anchor
        _prop("sa_ok", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L0", "L1"]}),
        _prop("sa_bad", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L1", "L0"]}),
        # line_role: a drawn wall that bounds a room stays a wall
        _prop("lr_ok", "line_role", ["ls_L0_033"], {"role": "notation"}),
        _prop("lr_bad", "line_role", ["w_L0_002"], {"role": "notation"}),
        # opening_type: a window with a DRAWN 0.9 m sill is no door (see the assumed-value test); the reading's own default sill says nothing
        _prop("ot_ok", "opening_type", ["d_L0_004"], {"type": "door"}),
        _prop("ot_assumed", "opening_type", ["win_L0_001"], {"type": "door"}),
        # stair_route: a stair climbs to a higher storey, and the risers must fit
        _prop("sr_ok", "stair_route", ["f_L0_001"], {"from": "L0", "to": "L1", "direction": "right"}),
        _prop("sr_bad", "stair_route", ["f_L0_001"], {"from": "L0", "to": "L0b", "direction": "right"}),
        # completion: a roof on the top storey only
        _prop("cp_ok", "completion", ["L3"], {"completion": "roof_outline"}),
        _prop("cp_bad", "completion", ["L1"], {"completion": "roof_outline"}),
        # question_answer
        _prop("qa_ok", "question_answer", ["r4"], {"question": "q013", "as": "region_class", "answer": {"class": "floor_plan"}}),
        _prop("qa_bad", "question_answer", ["r4"], {"question": "q999", "as": "keep"}),
    ]
    res, v, out = _verify(packet, PROJECT, props, tmp_path)
    assert res["rejected_whole"] == [] and len(v) == len(props)
    for pid in ("rc_ok", "rp_ok", "sa_ok", "lr_ok", "ot_ok", "qa_ok", "st_ok"):
        assert v[pid]["verdict"] == VF.FROM_DOCUMENTS and v[pid]["label"] == "from_documents", (pid, v[pid]["message"])
    for pid in ("sr_ok", "cp_ok", "ot_assumed"):
        assert v[pid]["verdict"] == VF.INFERRED and v[pid]["label"] == "inferred", (pid, v[pid]["message"])
    assert v["st_ok"]["effect"]["op"] == "storey" and v["st_ok"]["effect"]["level_name"] == "1. Kat"          # the storey is accepted (review)
    assert "assumed, not measured" in v["ot_assumed"]["message"]
    # review 5 (R2: stacking_anchor is applied now): a kind the pipeline only records says so in the verdict, and a storey's verified elevation is not pinned
    assert VF.NOT_APPLIED not in v["lr_ok"]["message"] and VF.NOT_APPLIED not in v["sa_ok"]["message"] and VF.NOT_APPLIED not in v["rc_ok"]["message"]
    assert "not pinned" in v["st_ok"]["message"]
    assert "not applied in this round" in (out / "feedback.md").read_text(encoding="utf-8")
    for pid in ("rc_bad", "st_bad", "rp_bad", "sa_bad", "lr_bad", "sr_bad", "cp_bad", "qa_bad"):
        assert v[pid]["verdict"] == VF.REJECTED and v[pid]["effect"] is None, (pid, v[pid]["message"])
        assert any(not c["ok"] for c in v[pid]["checks"]), pid
    assert "reads as floor_plan" in v["rc_bad"]["message"] and "section" in v["rc_bad"]["message"]
    assert "sizes differ" in v["rp_bad"]["message"] and "wall layer" in v["lr_bad"]["message"]
    assert "0.00 m above" in v["sr_bad"]["message"] and "not the top" in v["cp_bad"]["message"]
    # the storey whose elevation text belongs to the ground floor is refused with the stack that contradicts it
    wrong_text = _prop("st_text", "storey", ["r3"], {"level_name": "1. Kat", "elevation": {"from_text": title_of["r2"]}})
    _, v2, _ = _verify(packet, PROJECT, [wrong_text], tmp_path, "round1b")
    assert v2["st_text"]["verdict"] == VF.REJECTED and "same elevation" in v2["st_text"]["message"]
    # a storey that no plan draws, built from a typical floor: the section is the evidence, the label is inferred
    props7 = [_prop("sx_ok", "storey_from_section", ["r6"], {"level_name": "2. Kat", "repeat_plan": "r3"}),
              _prop("sx_drawn", "storey_from_section", ["r6"], {"level_name": "Zemin Kat", "repeat_plan": "r3"}),
              _prop("sx_plan", "storey_from_section", ["r3"], {"level_name": "2. Kat", "repeat_plan": "r3"}),
              _prop("sx_site", "storey_from_section", ["r6"], {"level_name": "2. Kat", "repeat_plan": "r5"})]
    res7, v7, _ = _verify(packet07, PROJECT_SECTION, props7, tmp_path, "round1c")
    assert v7["sx_ok"]["verdict"] == VF.INFERRED and v7["sx_ok"]["effect"]["op"] == "storey_from_section", v7["sx_ok"]["message"]
    assert v7["sx_ok"]["effect"]["elevation"] == pytest.approx(6.0)
    assert v7["sx_drawn"]["verdict"] == VF.REJECTED and "above the ground floor (order 0)" in v7["sx_drawn"]["message"]
    assert v7["sx_plan"]["verdict"] == VF.REJECTED and "not a section" in v7["sx_plan"]["message"]
    assert v7["sx_site"]["verdict"] == VF.REJECTED and "no floor plan" in v7["sx_site"]["message"]
    del src


def test_a_proposal_never_moves_a_drawn_wall_that_bounds_a_room(packet, tmp_path):
    props = [_prop("w1", "line_role", ["w_L0_002"], {"role": "notation"}), _prop("w2", "line_role", ["w_L0_002"], {"role": "furniture"}),
             _prop("w3", "line_role", ["w_L0_002"], {"role": "frame"})]
    _, v, _ = _verify(packet, PROJECT, props, tmp_path)
    assert all(x["verdict"] == VF.REJECTED and "stays a wall" in x["message"] for x in v.values())


def test_verify_writes_verdicts_feedback_and_a_valid_orchestrator_log(packet, tmp_path):
    from wenart.agent import log as AL

    props = [_prop("a", "region_class", ["r2"], {"class": "floor_plan"}), _prop("b", "region_class", ["r3"], {"class": "section"}),
             _prop("c", "completion", ["L3"], {"completion": "roof_outline"})]
    res, v, out = _verify(packet, PROJECT, props, tmp_path)
    data = json.loads((out / "verdicts.json").read_text(encoding="utf-8"))
    assert data["counts"] == {"accepted_from_documents": 1, "accepted_inferred": 1, "rejected": 1} and data["version"] == 1
    from wenart.schema import contracts as C
    assert C.check_verdicts(data) == []
    fb = (out / "feedback.md").read_text(encoding="utf-8")
    assert "## Rejected (1)" in fb and "| b | region_class | r3 |" in fb and "## Accepted (2)" in fb
    assert "What the self-check of the draft still finds" in fb and "Questions nobody answered" in fb
    log = json.loads((out / "orchestrator" / "log.json").read_text(encoding="utf-8"))
    assert AL.validate_log(log) == []
    edits = [e for e in log["events"] if e["kind"] in ("edit", "rejected_edit")]
    assert [e["kind"] for e in edits] == ["edit", "rejected_edit", "edit"]
    assert edits[1]["validation"]["accepted"] is False and edits[1]["validation"]["failed_checks"]
    assert (out / "orchestrator" / "log.md").is_file()


def test_verify_rejects_a_malformed_file_whole_and_says_the_line(packet, tmp_path):
    bad = _prop("x", "region_class", ["r2"], {"class": "floor_plan"})
    bad["answer"]["class"] = 3
    props = [_prop("a", "region_class", ["r2"], {"class": "floor_plan"}), bad]
    res, v, out = _verify(packet, PROJECT, props, tmp_path)
    assert res["verdicts"] == [] and res["rejected_whole"] and res["rejected_whole"][0].startswith("line ")
    assert "rejected whole" in (out / "feedback.md").read_text(encoding="utf-8")
    wrong_project = tmp_path / "wp.json"
    wrong_project.write_text(json.dumps({"model": "m", "round": 1, "project": "other", "proposals": []}), encoding="utf-8")
    res2 = VF.verify(PROJECT, packet, wrong_project, tmp_path / "wp", PROJECTS)
    assert res2["rejected_whole"] and "this packet is of" in res2["rejected_whole"][0]


def test_verify_cli_prints_the_counts_and_returns_one_for_a_refused_file(packet, tmp_path, capsys):
    from wenart.reading_agent import __main__ as CLI

    f = tmp_path / "p.json"
    f.write_text(json.dumps(_doc(_prop("a", "region_class", ["r2"], {"class": "floor_plan"}))), encoding="utf-8")
    code = CLI.main(["verify", "--project", PROJECT, "--packet", str(packet), "--proposals", str(f), "--out", str(tmp_path / "o0"),
                     "--projects-dir", str(PROJECTS)])
    assert code == 1 and "names no packet" in capsys.readouterr().out, "review of 10 Dec 2026, pass 2: a file with no packet field is refused on the command line"
    code = CLI.main(["verify", "--project", PROJECT, "--packet", str(packet), "--proposals", str(f), "--out", str(tmp_path / "o"),
                     "--projects-dir", str(PROJECTS), "--allow-unnamed-packet"])
    assert code == 0 and "accepted_from_documents" in capsys.readouterr().out
    f.write_text("{not json", encoding="utf-8")
    assert CLI.main(["verify", "--project", PROJECT, "--packet", str(packet), "--proposals", str(f), "--out", str(tmp_path / "o2"),
                     "--projects-dir", str(PROJECTS)]) == 1


# ---------------------------------------------------------------------------------------------- rules of the package
def test_the_thresholds_of_the_package_equal_the_defaults_yaml_block():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["reading_agent"] == RA.BUILTIN


def test_no_module_of_the_package_calls_a_model_an_http_client_or_a_key():
    """The user's hard rule of 8 Dec 2026: a pod never needs Claude or any closed model; no API key in the project; the reader
    is a session that reads files and writes one file."""
    banned = {"anthropic", "openai", "requests", "httpx", "urllib3", "aiohttp", "socket", "http", "urllib"}
    # the package, the pipeline's side of its decisions and the bake-off harness (review of 9 Dec 2026: the rule held for all three)
    files = sorted((ROOT / "wenart" / "reading_agent").glob("*.py")) + [ROOT / "wenart" / "ingest" / "agent_reading.py"] \
        + sorted((ROOT / "wenart" / "read_bakeoff").glob("*.py"))
    assert len(files) > 12
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            assert not (set(names) & banned), f"{path.name} imports {names}"
        assert not re.search(r"api[_-]?key|ANTHROPIC|\bsk-[A-Za-z0-9]{8}", path.read_text(encoding="utf-8"), re.I), path.name


def _opening_cx(opening, want):
    """A stub context that resolves one opening (no reading needed): the check of ``opening_type`` is pure."""
    class _Cx:
        p = RA.params()

        def thing(self, ref, *kinds):
            return SR.Thing(id=ref, kind="opening", level="L0", data=opening)

    return VF.v_opening_type(_Cx(), {"points_at": ["o1"], "answer": {"type": want}})


def test_review2_a_drawn_sill_rejects_window_to_door_but_an_assumed_sill_only_notes_it():
    drawn = {"type": "window", "width": 1.2, "sill_height": 0.9, "center": [1.0, 1.0], "assumed": ["height"]}
    verdict, message, *_ = _opening_cx(drawn, "door")
    assert verdict == VF.REJECTED and "drawn sill" in message
    assumed = dict(drawn, assumed=["height", "sill_height"])
    verdict, message, *_ = _opening_cx(assumed, "door")
    assert verdict == VF.INFERRED and "assumed, not measured" in message and "sill_height" in message
    # a drawn window layer is evidence whatever the sill says
    layered = dict(assumed, evidence=[{"layer": "WINDOW", "text": ""}])
    verdict, message, *_ = _opening_cx(layered, "door")
    assert verdict == VF.REJECTED and "window" in message


def test_review5_the_recorded_kinds_of_verify_are_those_the_pipeline_only_records():
    from wenart.ingest import agent_reading as AGR

    assert tuple(VF.RECORDED_OPS) == tuple(AGR.RECORDED_OPS)
    assert VF.accepted_note("m", {"op": "keep"}).endswith("(recorded)]") and VF.accepted_note("m", {"op": "region_class"}) == "m"


def test_review6_a_storey_from_a_section_fails_on_a_storey_height_that_does_not_fit_and_names_its_fallback(packet07, tmp_path):
    src = SR.Source.from_packet(packet07, PROJECTS)
    # no mark named: accepted inferred with the fallback named in the effect and the message
    _, v, _ = _verify(packet07, PROJECT_SECTION, [_prop("sx_none", "storey_from_section", ["r6"], {"level_name": "2. Kat", "repeat_plan": "r3"})],
                      tmp_path, "r6a")
    assert v["sx_none"]["verdict"] == VF.INFERRED and v["sx_none"]["effect"]["fallback"] == "default storey height"
    assert "fallback: default storey height" in v["sx_none"]["message"] and "marks_read failed" in v["sx_none"]["message"]
    # a level word that names no storey order is refused, not guessed
    word = [_prop("sx_word", "storey_from_section", ["r6"], {"level_name": "Mezzanine of the east wing", "repeat_plan": "r3"}),
            _prop("sx_below", "storey_from_section", ["r6"], {"level_name": "Bodrum Kat", "repeat_plan": "r3"})]
    _, v, _ = _verify(packet07, PROJECT_SECTION, word, tmp_path, "r6b")
    assert v["sx_word"]["verdict"] == VF.REJECTED and "no storey above the ground floor" in v["sx_word"]["message"]
    assert v["sx_below"]["verdict"] == VF.REJECTED
    # the mark gives a storey height that does not fit: the failed check rejects it
    draft = json.loads((packet07 / "draft.json").read_text(encoding="utf-8"))
    qs = json.loads((packet07 / "questions.json").read_text(encoding="utf-8"))["questions"]
    src.marks["lm_top"] = {"id": "lm_top", "value": 6.0, "relative": True, "kind": "slab_top", "level_id": None, "evidence": []}
    rec = {"id": "sx", "kind": "storey_from_section", "points_at": ["r6", "lm_top"], "answer": {"level_name": "2. Kat", "repeat_plan": "r3"},
           "reason": "r", "confidence": 0.8}
    verdict, msg, checks, effect, _ = VF.v_storey_from_section(VF.Ctx(src, draft, qs, RA.params()), rec)
    assert verdict == VF.INFERRED and "fallback" not in effect and effect["elevation"] == 6.0, msg
    tight = dict(RA.params(), storey_max_m=0.5)
    verdict, msg, checks, effect, _ = VF.v_storey_from_section(VF.Ctx(src, draft, qs, tight), rec)
    assert verdict == VF.REJECTED and "storey_height failed" in msg and any(c["name"] == "storey_height" and not c["ok"] for c in checks), msg


def test_review7_a_drawn_wall_stays_a_wall_on_a_level_with_no_room_read(packet, tmp_path):
    src = SR.Source.from_packet(packet, PROJECTS)
    draft = json.loads((packet / "draft.json").read_text(encoding="utf-8"))
    qs = json.loads((packet / "questions.json").read_text(encoding="utf-8"))["questions"]
    real_of_level = src.reading.of_level
    src.reading.of_level = lambda key, lid: [] if key == "rooms" else real_of_level(key, lid)          # a level with no room read
    cx = VF.Ctx(src, draft, qs, RA.params())
    rec = {"id": "w", "kind": "line_role", "points_at": ["w_L0_002"], "answer": {"role": "notation"}, "reason": "r", "confidence": 0.8}
    verdict, msg, checks, effect, _ = VF.v_line_role(cx, rec)
    assert verdict == VF.REJECTED and "stays a wall" in msg and "bounds a room" not in msg, msg
    assert any(c["name"] == "a_confirmed_wall_stays" and not c["ok"] for c in checks)
    # the self-check's drawn-walls finding names the entity: a drawn wall line, whatever the rooms say
    cx.draft = dict(draft, self_check={"findings": [{"id": "f1", "check": "RC4", "element_ids": ["TEXT:1F", "LINE:2A"]}]})
    assert VF.self_check_walls(cx, {"entities": "LINE:2A"}, "ls_L0_999") == "f1"
    assert VF.self_check_walls(cx, {"entities": ["LINE:3B"]}, "ls_L0_999") is None


def test_review7_the_two_faces_of_one_wall_are_found_by_geometry_only():
    from shapely.geometry import LineString

    thing = SR.Thing(id="a", kind="line_set", level="L0", bpoints=[(0, 0), (4, 0)], data={"role": "wall"})
    parts = {"b": SR.Thing(id="b", kind="line_set", level="L0", bpoints=[(0.2, 0.2), (4, 0.2)], data={"role": "wall", "layer": "A-WALL"}),
             "c": SR.Thing(id="c", kind="line_set", level="L0", bpoints=[(0, 1.5), (4, 1.5)], data={"role": "wall", "layer": "A-WALL"}),
             "d": SR.Thing(id="d", kind="line_set", level="L0", bpoints=[(0, 0.2), (4, 0.2)], data={"role": "notation", "layer": "A-WALL"}),
             # pass 2: a parallel line that is only read as a wall by the draft, on a layer that says nothing, bounding no room
             "e": SR.Thing(id="e", kind="line_set", level="L0", bpoints=[(0.1, 0.3), (4, 0.3)], data={"role": "wall", "layer": "XX-1"}),
             "f": SR.Thing(id="f", kind="wall", level="L0", bpoints=[(0.1, 0.3), (4, 0.3)], data={"status": "verified"})}

    class _Src:
        def __init__(self, ids):
            self.ids = ids

        def things_in(self, t, reach, limit=40):
            return [{"id": i, "kind": "line_set"} for i in self.ids]

        def resolve(self, ref):
            return parts[ref]

        def doc(self, f):
            return None

        reading = SimpleNamespace(of_level=lambda key, lid: [])

    class _Cx:
        p = RA.params()

        def __init__(self, ids):
            self.src = _Src(ids)

    g = LineString(thing.bpoints)
    assert VF.wall_pair(_Cx(["b"]), thing, g)[:2] == ("b", 0.2)
    assert VF.wall_pair(_Cx(["c"]), thing, g) is None                 # 1.5 m away: no second face
    assert VF.wall_pair(_Cx(["d"]), thing, g) is None                 # a notation is no second face
    assert VF.wall_pair(_Cx(["e"]), thing, g) is None                 # its draft role "wall" alone confirms nothing
    assert VF.wall_pair(_Cx(["f"]), thing, g)[0] == "f"               # a verified built wall does


def test_pass2_s4_values_the_pipeline_only_records_are_marked_in_the_verdict():
    note = lambda eff: VF.NOT_APPLIED in VF.accepted_note("m", eff)  # noqa: E731
    assert note({"op": "completion", "completion": "roof_flat"}) and note({"op": "completion", "completion": "terrain"})
    assert note({"op": "completion", "completion": "stair_landing"})
    assert note({"op": "completion", "completion": "none", "veto_kinds": ["roof_flat"]})        # a veto of no slab
    assert not note({"op": "completion", "completion": "slab"}) and not note({"op": "completion", "completion": "slab_piece"})
    assert not note({"op": "completion", "completion": "none", "veto_kinds": ["slab"]})
    assert note({"op": "opening_type", "type": "closed"}) and not note({"op": "opening_type", "type": "window"})


def test_pass2_s7_the_ground_floor_is_no_storey_above_the_ground_floor(packet07, tmp_path):
    word = [_prop("sx_zero", "storey_from_section", ["r6"], {"level_name": "Zemin Kat", "repeat_plan": "r3"})]
    _, v, _ = _verify(packet07, PROJECT_SECTION, word, tmp_path, "s7")
    assert v["sx_zero"]["verdict"] == VF.REJECTED and "no storey above the ground floor (order 0)" in v["sx_zero"]["message"]
    chk0 = [c for c in v["sx_zero"]["checks"] if c["name"] == "level_name_has_an_order"][0]
    assert chk0["ok"] is False and chk0["value"] == 0
    from wenart.ingest import agent_reading as AGR

    doc = {"decisions": [{"id": "x", "effect": {"op": "storey_from_section", "section_region": "r6", "level_name": "Zemin Kat",
                                                  "repeat_plan": "r3"}}]}
    assert AGR.storey_decisions(doc) == []
