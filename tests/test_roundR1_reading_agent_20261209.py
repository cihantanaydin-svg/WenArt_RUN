"""Round R1 (9 Dec 2026; phase 2 of docs/roadmap_structure.md): the reasoning reader's harness, ``wenart/reading_agent``.

A model that runs OUTSIDE the pipeline (an agent of a Claude Code session) reads a packet and writes one ``proposals.json``;
code measures every proposal against the drawing. The test case is a synthetic project with a known truth
(``synthetic-43-storey-twice``: a set of plans drawn twice, a bracket-named alternative, a terrace and a roof plan under one
label), read by the pipeline's own stages and drawn from its DXF; no pod, no model, no network.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from wenart import reading_agent as RA
from wenart.ingest import pipeline as P
from wenart.reading_agent import packet as PK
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


# ----------------------------------------------------------------------------------------------- item 1: the packet
def test_the_packet_has_every_file_of_the_brief(packet):
    for name in ("packet.md", "draft.json", "questions.json", "tools.md", "images.json", "packet.json"):
        assert (packet / name).is_file(), name
    assert (packet / "reading" / "building.json").is_file() and (packet / "reading" / "sheets.json").is_file()
    assert any((packet / "images").glob("sheet-*.jpg")), "a sheet image"
    assert any((packet / "images").glob("region-*.jpg")), "a region crop"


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


# ---------------------------------------------------------------------------------------------- rules of the package
def test_the_thresholds_of_the_package_equal_the_defaults_yaml_block():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["reading_agent"] == RA.BUILTIN


def test_no_module_of_the_package_calls_a_model_an_http_client_or_a_key():
    """The user's hard rule of 8 Dec 2026: a pod never needs Claude or any closed model; no API key in the project; the reader
    is a session that reads files and writes one file."""
    banned = {"anthropic", "openai", "requests", "httpx", "urllib3", "aiohttp", "socket", "http", "urllib"}
    for path in sorted((ROOT / "wenart" / "reading_agent").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            assert not (set(names) & banned), f"{path.name} imports {names}"
        assert not re.search(r"api[_-]?key|ANTHROPIC|\bsk-[A-Za-z0-9]{8}", path.read_text(encoding="utf-8"), re.I), path.name
