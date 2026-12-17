"""12 Nov 2026 (the coordinator: the building-sense audit rules are being verified against every project by misfire
hunters; their guards drop in without a rewrite): every change a completion rule makes passes
``wenart.ingest.rule_guards.blocked`` first.

What: every rule key is asked by its rule; a guard (one function) stops one change and the stop is logged with the
rule, its audit ids, the item and the reason; a rule switched off by its key or its audit id (code, environment,
``level_inference.rules_off``) makes no change; without guards the rules work as before.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from test_core_rules_20261112 import block, flat_door, run
from test_sense_rules_20261112 import balcony_site, building, flat

from wenart import building as B
from wenart.ingest import completion as CP
from wenart.ingest import rule_guards as RG
from wenart.ingest import sense_rules as SR

ROOT = Path(__file__).resolve().parents[1] / "wenart" / "ingest"


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    saved = {k: list(v) for k, v in RG.GUARDS.items()}
    yield
    RG.GUARDS.clear()
    RG.GUARDS.update(saved)
    RG.OFF.clear()


def test_every_rule_key_is_asked_by_its_rule():
    src = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("completion.py", "core_rules.py", "sense_rules.py",
                                                                  "exterior.py", "facades.py", "ground_floor.py",
                                                                  "ground_lines.py", "basement.py"))
    eaves = (ROOT.parent / "blender" / "party_eaves.py").read_text(encoding="utf-8")
    # a staged rule (13 Nov 2026) is asked as a whole (RG.active) where its code branches; the build's party eaves
    # read the reading's record of the staged rules (level_inference.rules_staged)
    src += (ROOT.parent / "sheets" / "storeys.py").read_text(encoding="utf-8")     # margin_join: the sheets stage
    # 20 Nov 2026 (R35 angled_wall): the generic reader's walls and openings ask it as a whole
    src += "".join((ROOT / "generic" / f).read_text(encoding="utf-8") for f in ("walls.py", "openings.py", "core.py",
                                                                                 "facade.py"))   # G3 W2 (angled_facades)
    # 28 Nov 2026 (audit fix round 5a fix-up, ENTRANCES-13): the round's own rule modules ask their keys
    src += "".join((ROOT / f).read_text(encoding="utf-8") for f in ("porches.py", "tag_binding.py", "outdoor_checks.py"))
    # 2 Dec 2026 (round G3, part 1): the round's rules ask their keys in the reader's modules (W7, the enclosures, the
    # structure without vision, the tie rule, the stack, the staged own-band W4 rule)
    src += "".join((ROOT / f).read_text(encoding="utf-8") for f in ("twins.py", "rooms.py", "pipeline.py"))
    src += (ROOT / "generic" / "opening_walls.py").read_text(encoding="utf-8")
    # 3 Dec 2026 (G3 fix round): the structure type's one module and the copy rule's
    src += (ROOT / "structure_type.py").read_text(encoding="utf-8")
    src += (ROOT.parent / "blender" / "typical_copies.py").read_text(encoding="utf-8")
    # 3 Dec 2026 (round G4): the thin partitions' own module asks its keys
    src += (ROOT / "generic" / "thin_walls.py").read_text(encoding="utf-8")
    # 4 Dec 2026 (robustness round R1): the robust shape operations, the stage guard and the wall outline ask theirs
    src += (ROOT.parent / "robust.py").read_text(encoding="utf-8")
    src += (ROOT.parent / "blender" / "geom2d.py").read_text(encoding="utf-8")
    # 4 Dec 2026 (round A): the stroke-role pass asks its keys in its own module
    src += (ROOT / "generic" / "stroke_roles.py").read_text(encoding="utf-8")
    # 5 Dec 2026 (round B3): the measured room check and the thin-partition decider ask theirs in their own modules
    src += "".join((ROOT / "generic" / f).read_text(encoding="utf-8") for f in ("room_check.py", "thin_rank.py"))
    # 5 Dec 2026 (round C1): the openings' cut lines ask theirs in their own module
    src += (ROOT / "generic" / "cut_lines.py").read_text(encoding="utf-8")
    # 6 Dec 2026 (round W1): the wall parts' rule asks its key in its own module
    src += (ROOT / "parts_whole.py").read_text(encoding="utf-8")
    # 8 Dec 2026 (round F1): the completions of the build ask their keys in wenart/blender/complete
    src += (ROOT.parent / "blender" / "complete" / "__init__.py").read_text(encoding="utf-8")
    # 8 Dec 2026 (round F1, second review): the door landing is E1's option; ``land_door`` asks its key where it now runs
    src += (ROOT.parent / "blender" / "complete" / "landings.py").read_text(encoding="utf-8")
    # 9 Dec 2026 (round R1, phase 2): the reasoning reader's accepted decisions ask their key where the pipeline reads the file
    src += (ROOT / "agent_reading.py").read_text(encoding="utf-8")
    # 13 Dec 2026 (round S2, review pass 2): the top storey's terrace band asks its key in its own module
    src += (ROOT / "open_ring.py").read_text(encoding="utf-8")
    # 14 Dec 2026 (round S10): the labelled rooms and the shopfronts ask their keys in their own module
    src += (ROOT / "label_rooms.py").read_text(encoding="utf-8")
    # 14 Dec 2026 (round S10, review P2-2): the windows' sill rule asks its key in the site stage
    src += (ROOT.parent / "blender" / "site.py").read_text(encoding="utf-8")
    # 17 Dec 2026 (round S12, review M2): the drawn columns ask their three keys in their own module
    src += (ROOT / "columns.py").read_text(encoding="utf-8")
    # 17 Dec 2026 (round S17): the inferred roof storey asks its key in its own module
    src += (ROOT / "roof_storey.py").read_text(encoding="utf-8")
    asked = set(re.findall(r'RGU?\.(?:blocked|active)\(\s*"([a-z0-9_]+)"', src))
    asked |= {"party_eaves"} if 'staged.get("party_eaves")' in eaves and "RG.STAGED" in src else set()
    asked |= {"stair_box", "stair_typical_copy", "stair_signs"} if "RG.blocked(kind, b" in src else set()
    assert asked == set(RULES := RG.RULES), sorted(set(RULES) ^ asked)
    # (the audit of 26 Nov 2026 numbers its rules apart: 'A-R08', 'A-R09', 'A-R16'; round G3's rules carry their
    # round's ids: 'G3-W7', 'G3-TIE' ...; round G4's 'G4-DRAFT' ...; robustness round R1's 'R1-OUTLINE' ...; round A's
    # 'RA-SR', 'RA-WIN' ...; round A2's 'RA2-BLOCK' ...; round B2's 'RB2-CHECK'; round B3's 'RB3-PASSAGE', 'RB3-FACADE-T' ...; round C1's 'RC1-CUTLINE'; round C2b's 'RC2B-WINDOW'; round B1's 'R27-CONV'; round F1's 'F1-SLAB'; merge round M3's 'M3-COVER'; round S2's 'S2-RING'; round S10's 'S10-LABEL', 'S10-SHOP', 'S10-SILL')
    assert all(ids and all(re.fullmatch(r"(?:A-)?R\d\d(?:-CONV)?|G[34]-[A-Z0-9]+|R1-[A-Z]+|RA2?-[A-Z]+|RB[23]?-[A-Z]+(?:-[A-Z]+)?|RC[12]B?-[A-Z]+|W1-[A-Z]+|F1-[A-Z]+|M3-[A-Z]+|S2-[A-Z]+|S10-[A-Z]+|S12-[A-Z]+", i) for i in ids) and what
               for ids, what in RULES.values())


def test_a_guard_stops_one_change_and_says_why():
    # (19 Nov 2026: the landing door is the reader's rule since the merge of reader A; a core gap shows the guard)
    RG.guard("core_gap")(lambda b, item: "a drawn passage" if item["level_id"] == "L1" else None)
    b = flat_door(block())
    rec = run(b)
    assert [x["level_id"] for x in rec["core_gaps"]] == ["L0"]
    log = b["level_inference"]["guarded"]
    assert [(e["rule"], e["item"]["level_id"], e["reason"]) for e in log] == [("core_gap", "L1", "a drawn passage")]
    assert log[0]["audit"] == ["R16"] and log[0]["item"]["opening"] == "o_L1_gap"


def test_a_rule_switched_off_by_its_audit_id_makes_no_change(monkeypatch):
    monkeypatch.setenv("WENART_RULES_OFF", "R16, stair_box")
    b = flat_door(block())
    rec = run(b)
    assert rec["core_gaps"] == [] and rec["stairs"] == []
    assert {o["id"] for o in b["openings"]} >= {"o_L0_gap", "o_L1_gap"}
    rules = {e["rule"] for e in b["level_inference"]["guarded"]}
    assert {"core_gap", "stair_box"} <= rules
    assert all("WENART_RULES_OFF" in e["reason"] for e in b["level_inference"]["guarded"])


def test_the_building_can_switch_a_rule_off_and_the_log_holds_each_item_once():
    b = building(flat(), site=balcony_site())
    b["level_inference"]["rules_off"] = ["balcony_door"]
    assert SR.balcony_doors(b, B.IdCounter().next) == []
    assert SR.balcony_doors(b, B.IdCounter().next) == []
    assert [e["rule"] for e in b["level_inference"]["guarded"]] == ["balcony_door"]


def test_a_guard_can_keep_a_level_above_ground():
    b = building(flat())
    b["levels"][0].update(kind="basement", order=-1)
    assert CP.below_ground(b, b["levels"][0])
    RG.OFF.add("below_ground")
    assert CP.below_ground(b, b["levels"][0]) is None


def test_without_guards_the_rules_work_as_before():
    b = flat_door(block())
    rec = run(b)
    assert rec["stairs"] and rec["core_gaps"]
    assert "guarded" not in b["level_inference"]
    with pytest.raises(KeyError):
        RG.guard("no_such_rule")
