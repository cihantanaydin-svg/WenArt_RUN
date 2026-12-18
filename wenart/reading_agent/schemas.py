"""The proposals file of the reasoning reader (round R1, item 3): strict, typed, one file out of a session.

What: ``proposals.json`` holds ``{"model", "round", "project", "proposals": [...]}``. A proposal is ``{id, kind, points_at, answer,
reason, confidence}`` of one of ten kinds (``KINDS``). ``parse(text)`` / ``load(path)`` return the document or raise ``Rejected``
naming the line of the first fault; ``problems(doc)`` lists every fault (the contract of ``wenart/schema/contracts.py``,
``check_proposals``, calls it).

Why: the reader is a model outside the pipeline; its words must never reach the pipeline unchecked. The file is closed: an unknown
kind, an unknown key, a missing id, a number in an answer or a coordinate anywhere rejects the WHOLE file (a half-trusted file is
worse than a refused one: the reader sees the line and writes it again). The reader never types a coordinate: ``points_at`` holds
ids of the packet (or a pixel box ``image:<name>:x0,y0,x1,y1`` on a packet image, resolved by code), ``answer`` holds words and ids.

How: ``SPEC`` is the single description of the kinds (what ``points_at`` must be, which answer keys with which values); ``FORMAT_MD``
(the packet's rules of the answer) and ``EXAMPLES`` (one valid proposal per kind, checked by a test) are made from it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from wenart.schema.contracts import CODE_COMPLETION_KINDS, COMPLETION_KINDS, ELEVATION_FEATURES, ELEVATION_ROOF_TYPES, ROOF_SPRING_PARTS, ELEVATION_PREFER

KINDS = ("region_class", "storey", "repeat_of", "stacking_anchor", "line_role", "opening_type", "stair_route", "completion",
         "storey_from_section", "finding_verdict", "room_add", "opening_add", "tag_binding", "question_answer", "standing_veto", "elevation_feature",
         "outdoor_outline", "region_block", "outdoor_kind")
REGION_CLASSES = ("floor_plan", "alternative_floor_plan", "furniture_plan", "roof_plan", "site_plan", "section", "elevation",
                  "detail", "title_block", "legend", "schedule", "3d_view", "other")
LINE_ROLES = ("wall", "notation", "frame", "stair_edge", "furniture", "glazed_wall", "wall_extension")    # round R4 (cause 4): glazed_wall = a wall whose line set is drawn on a window or door layer, with its drawn size tags as its openings; round R7 (cause 1c): wall_extension = the drawn line of a wall the reading built short of it
OPENING_TYPES = ("door", "window", "opening", "closed")
DIRECTIONS = ("up", "down", "left", "right")
COMPLETIONS = tuple(k for k in COMPLETION_KINDS if k not in CODE_COMPLETION_KINDS) + ("none",)   # review S7: the roof default is the code's
ELEVATION_KEYS = ("from_text", "from_mark", "same_as")
FINDING_VERDICTS = ("false", "by_design")
ROOM_SIZES = ("small", "medium", "large")
OUTDOOR_KINDS = ("loggia", "balcony", "terrace", "not_outdoor", "keep")   # round S21: what an unlabelled strip is (``keep``: the draft's kind stands)
TAG_BINDS = ("opening", "notation")      # round S14: a size tag labels the opening it points at, or no opening (a notation)
# round R3 (item 5): the room types a reader may name for a room it points at in the picture where no label is drawn (the project's vocabulary,
# ``building.ROOM_TYPES`` without the types that say nothing)
def _room_add_types() -> tuple:
    from wenart.building import ROOM_TYPES

    return tuple(t for t in ROOM_TYPES if t not in ("other", "unknown")) + COMMERCIAL_ROOM_TYPES   # review of 10 Dec 2026: derived, never a second list


COMMERCIAL_ROOM_TYPES = ("shop",)       # round R4 (cause 4): a commercial unit; the schema's room type is ``other``, ``room_use`` says shop (``agent_build.add_room``)
ROOM_ADD_TYPES = _room_add_types()

FACADE_SIDES = ("north", "south", "east", "west", "cut")       # round S13: the side an elevation shows (the title's word class), ``cut``: a section
ID_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.:\-]{0,79}$")
IMAGE_BOX_RE = re.compile(r"^image:[A-Za-z0-9_.\-]+:\d+(?:\.\d+)?,\d+(?:\.\d+)?,\d+(?:\.\d+)?,\d+(?:\.\d+)?$")
PROPOSAL_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,32}$")
COORD_STRING_RE = re.compile(r"-?\d+(?:[.,]\d+)?\s*[,;]\s*-?\d+(?:[.,]\d+)?")
COORD_KEYS = frozenset({"x", "y", "z", "xy", "xyz", "coord", "coords", "coordinate", "coordinates", "point", "points", "position",
                        "pos", "at_m", "bbox", "box", "polygon", "outline", "line", "vertices", "start", "end", "center",
                        "centre", "footprint", "offset", "translate", "move_to", "size", "width", "height", "length"})
TOP_KEYS = ("model", "round", "project", "proposals")
OPTIONAL_TOP_KEYS = ("packet",)    # review of 10 Dec 2026 (B4): {"fingerprint": ..., "commit": ...}, copied from packet.md
PROPOSAL_KEYS = ("id", "kind", "points_at", "answer", "reason", "confidence")
REASON_MAX = 300
TEXT_MAX = 120


class Rejected(ValueError):
    """The whole proposals file is refused; the message names the line (``line N: ...``) and the fault."""

    def __init__(self, problems: list):
        self.problems = list(problems)
        super().__init__("proposals file rejected whole: " + "; ".join(self.problems[:12])
                         + (f"; ... and {len(self.problems) - 12} more" if len(self.problems) > 12 else ""))


# ------------------------------------------------------------------------------------------------------ value checks
def _is_id(v) -> bool:
    return isinstance(v, str) and bool(ID_RE.match(v))


def _is_ref(v) -> bool:
    return _is_id(v) or (isinstance(v, str) and bool(IMAGE_BOX_RE.match(v)))


def _text(v) -> bool:
    return isinstance(v, str) and 0 < len(v.strip()) <= TEXT_MAX


def _enum(values):
    def check(v, where):
        return [] if isinstance(v, str) and v in values else [f"{where} is {v!r}, one of {', '.join(values)}"]
    return check


def _idv(v, where):
    return [] if _is_id(v) else [f"{where} is {v!r}, not an id of the packet"]


def _txt(v, where):
    return [] if _text(v) else [f"{where} is {v!r}, not a text of 1 to {TEXT_MAX} characters"]


def _elevation(v, where):
    if not isinstance(v, dict) or len(v) != 1 or next(iter(v)) not in ELEVATION_KEYS:
        return [f"{where} is {v!r}, an object with exactly one of {', '.join(ELEVATION_KEYS)} (an id, never a number)"]
    return _idv(next(iter(v.values())), f"{where}.{next(iter(v))}")


def _levels2(v, where):
    if not isinstance(v, list) or len(v) != 2 or not all(_is_id(x) for x in v):
        return [f"{where} is {v!r}, a list of the two level ids, one per drawn id of points_at, in order"]
    return []


# kind -> (points_at: (min, max), required answer keys {key: check})
SPEC = {
    "region_class": ((1, 1), {"class": _enum(REGION_CLASSES)}),
    "storey": ((1, 1), {"level_name": _txt}),
    "repeat_of": ((1, 1), {"repeat_of": _idv}),
    "stacking_anchor": ((2, 2), {"levels": _levels2}),
    "line_role": ((1, 1), {"role": _enum(LINE_ROLES)}),
    "opening_type": ((1, 1), {"type": _enum(OPENING_TYPES)}),
    "stair_route": ((1, 1), {"from": _idv, "to": _idv, "direction": _enum(DIRECTIONS)}),
    "completion": ((1, 1), {"completion": _enum(COMPLETIONS)}),
    "storey_from_section": ((1, 12), {"level_name": _txt, "repeat_plan": _idv}),
    "finding_verdict": ((1, 6), {"finding": _idv, "verdict": _enum(FINDING_VERDICTS), "because": _txt}),
    "room_add": ((1, 1), {}),                    # ``area_range`` (a text) or ``type`` (a picture box): exactly one, ``_answer_problems``
    "opening_add": ((1, 2), {"type": _enum(("door", "window"))}),   # two ids of openings: the merge of one wall's two leaves (``verify.v_opening_add``)
    "tag_binding": ((1, 2), {"binds": _enum(TAG_BINDS)}),   # round S14: [the tag's row id (stag_...), the opening id] or [the tag's row id] with ``notation`` (``verify.v_tag_binding``)
    "question_answer": ((1, 6), {"question": _idv, "as": None}),
    "outdoor_outline": ((1, 1), {"candidate": _idv}),           # round S15 (R5): a drawn candidate ``oc_<n>`` of an outdoor space, or ``keep``
    "outdoor_kind": ((1, 1), {"kind": _enum(OUTDOOR_KINDS)}),   # round S21 (R5): the kind of an unlabelled outdoor strip (``os_...``, or a listed strip ``ss_...``)
    "region_block": ((1, 1), {"block": _txt}),                # round S15 (R4): the block (tag) a plan region belongs to, as the block table names it
    "standing_veto": ((1, 1), {"because": _txt}),           # round R4 (cause 8): a decision of the published file the reader withdraws (``standing.json``)
    "elevation_feature": ((1, 2), {"feature": _enum(ELEVATION_FEATURES), "level": _idv}),   # round S13: a line or band of a drawn elevation, the level it belongs to (or ``none``)
}
OPTIONAL = {"elevation_feature": {"roof_type": _enum(ELEVATION_ROOF_TYPES), "side": _enum(FACADE_SIDES), "part": _enum(ROOF_SPRING_PARTS),
                         "prefer": _enum(ELEVATION_PREFER)}, "storey": {"elevation": _elevation}, "stair_route": {"top_of": _idv},
            "room_add": {"area_range": _enum(ROOM_SIZES), "type": _enum(ROOM_ADD_TYPES)}}

EXAMPLES = {
    "region_class": {"id": "p001", "kind": "region_class", "points_at": ["r4"], "answer": {"class": "floor_plan"},
                     "reason": "the title names a storey plan and the region holds room labels", "confidence": 0.9},
    "storey": {"id": "p002", "kind": "storey", "points_at": ["r4"],
               "answer": {"level_name": "2. Kat", "elevation": {"from_mark": "lm_3"}},
               "reason": "the title says second floor; the level mark beside it gives the elevation", "confidence": 0.8},
    "repeat_of": {"id": "p003", "kind": "repeat_of", "points_at": ["r5"], "answer": {"repeat_of": "r4"},
                  "reason": "the same outline and the same room names, drawn again on the next sheet", "confidence": 0.85},
    "stacking_anchor": {"id": "p004", "kind": "stacking_anchor", "points_at": ["stair_L0_1", "stair_L1_1"],
                        "answer": {"levels": ["L0", "L1"]}, "reason": "the same stair core on both storeys",
                        "confidence": 0.8},
    "line_role": {"id": "p005", "kind": "line_role", "points_at": ["ls_L0_012"], "answer": {"role": "notation"},
                  "reason": "a dimension line beside the wall, no thickness", "confidence": 0.7},
    "opening_type": {"id": "p006", "kind": "opening_type", "points_at": ["gp_L0_003"], "answer": {"type": "door"},
                     "reason": "a door swing arc stands in the gap", "confidence": 0.75},
    "stair_route": {"id": "p007", "kind": "stair_route", "points_at": ["stair_L0_1"],
                    "answer": {"from": "L0", "to": "L1", "direction": "up"},
                    "reason": "the tread numbers rise toward the top of the page", "confidence": 0.8},
    "completion": {"id": "p008", "kind": "completion", "points_at": ["L1"], "answer": {"completion": "slab"},
                   "reason": "the storey has rooms and no drawn floor slab", "confidence": 0.6},
    "storey_from_section": {"id": "p009", "kind": "storey_from_section", "points_at": ["r7", "lm_4"],
                            "answer": {"level_name": "3. Kat", "repeat_plan": "r5"},
                            "reason": "the section marks a third floor that no plan draws; the typical floor repeats",
                            "confidence": 0.6},
    "elevation_feature": {"id": "p015", "kind": "elevation_feature", "points_at": ["es_r2_north_storey_003", "TEXT:9B1191"],
                          "answer": {"feature": "storey_line", "level": "L1"},
                          "reason": "the drawn line at the level mark +5.20 is the floor of the first floor on the north elevation", "confidence": 0.8},
    "finding_verdict": {"id": "p011", "kind": "finding_verdict", "points_at": ["TEXT:C4A1", "TEXT:C476E"],
                        "answer": {"finding": "sc004", "verdict": "false", "because": "the wall the finding misses is built and its room text is drawn"},
                        "reason": "the finding says the wall is not built; the reading holds it at the place and the drawing names its room",
                        "confidence": 0.8},
    "room_add": {"id": "p012", "kind": "room_add", "points_at": ["TEXT:C47A"], "answer": {"area_range": "small"},
                 "reason": "the text names a room and the walls close a small face round it, but no room covers it", "confidence": 0.7},
    "tag_binding": {"id": "p018", "kind": "tag_binding", "points_at": ["stag_L0_004", "win_L0_008"], "answer": {"binds": "opening"},
                    "reason": "the stacked size tag 385/270 stands against this window's glazing, the other candidate is a door", "confidence": 0.8},
    "opening_add": {"id": "p013", "kind": "opening_add", "points_at": ["gp_L0_007"], "answer": {"type": "door"},
                    "reason": "a swing arc is drawn in the gap and no opening was built there", "confidence": 0.7},
    "outdoor_outline": {"id": "p016", "kind": "outdoor_outline", "points_at": ["os_L1_balkon_1"], "answer": {"candidate": "oc_1"},
                        "reason": "the drawn railing and the facade close a rectangle round the label and the printed area is its area; the built outline is a smaller rectangle",
                        "confidence": 0.8},
    "outdoor_kind": {"id": "p019", "kind": "outdoor_kind", "points_at": ["os_ss_001_L0"], "answer": {"kind": "terrace"},
                     "reason": "the strip is open to the sky: the plan above is set back and draws no wall over it, the garden chairs stand on a deck",
                     "confidence": 0.7},
    "region_block": {"id": "p017", "kind": "region_block", "points_at": ["r5"], "answer": {"block": "B"},
                     "reason": "the plan's outline is the polygon the site diagram draws for block B and its title says B; the brief stacks it with block A",
                     "confidence": 0.8},
    "standing_veto": {"id": "p014", "kind": "standing_veto", "points_at": ["st007"], "answer": {"because": "the stair it joins is a different core on this plan"},
                      "reason": "the published decision pairs two stairs that the packet's crops show are two different cores", "confidence": 0.7},
    "question_answer": {"id": "p010", "kind": "question_answer", "points_at": ["ls_L0_020"],
                        "answer": {"question": "q012", "as": "line_role", "answer": {"role": "wall"}},
                        "reason": "the line bounds a room and lies on the wall layer", "confidence": 0.9},
}


# valid proposals of a kind that carry optional keys (round R2; a test checks them like EXAMPLES)
EXTRA_EXAMPLES = {
    "room_add_type": {"id": "p012", "kind": "room_add", "points_at": ["image:L0_plan:120,80,240,200"], "answer": {"type": "bedroom"},
                      "reason": "no label is drawn in this face; its door, its window and the bed block beside it make it a bedroom", "confidence": 0.6},
    "opening_add_merge": {"id": "p013", "kind": "opening_add", "points_at": ["opening_L0_1", "opening_L0_2"], "answer": {"type": "door"},
                          "reason": "the two leaves stand side by side in one wall and the drawn size tags 100/220 and 50/220 are one 1.5 m double door",
                          "confidence": 0.8},
    "stair_route_top_of": {"id": "p011", "kind": "stair_route", "points_at": ["stair_L1_2"],
                           "answer": {"from": "L1", "to": "none", "direction": "up", "top_of": "stair_L0_2"},
                           "reason": "this is the top flight of the stair from L0; the section shows it only between the basements and the "
                                     "level above has a room here", "confidence": 0.8},
}

# ------------------------------------------------------------------------------------------------------ the checks
def _coordinates(node, where: str) -> list:
    """A coordinate anywhere: a key that names one, a list of numbers, or a text that reads as an ``x, y`` pair."""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if str(k).lower() in COORD_KEYS:
                out.append(f"{where}.{k}: a coordinate-like key (you point at ids; code resolves them)")
            out += _coordinates(v, f"{where}.{k}")
    elif isinstance(node, list):
        if len(node) >= 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in node):
            out.append(f"{where}: a list of numbers (a coordinate)")
        for i, v in enumerate(node):
            out += _coordinates(v, f"{where}[{i}]")
    elif isinstance(node, str) and COORD_STRING_RE.search(node) and not IMAGE_BOX_RE.match(node):
        out.append(f"{where}: {node[:40]!r} reads as a coordinate pair")
    return out


def _leaves_are_text(node, where: str) -> list:
    if isinstance(node, dict):
        return [p for k, v in node.items() for p in _leaves_are_text(v, f"{where}.{k}")]
    if isinstance(node, list):
        return [p for i, v in enumerate(node) for p in _leaves_are_text(v, f"{where}[{i}]")]
    if isinstance(node, str):
        return []
    return [f"{where} is {node!r}: an answer holds text only, no number, no boolean, no null"]


def _answer_problems(kind: str, answer, where: str) -> list:
    keys, optional = SPEC[kind][1], OPTIONAL.get(kind, {})
    if not isinstance(answer, dict):
        return [f"{where} is {type(answer).__name__}, not an object"]
    out = _leaves_are_text(answer, where)
    if out:
        return out
    for k in answer:
        if k not in keys and k not in optional and not (kind == "question_answer" and k == "answer"):
            out.append(f"{where}.{k}: unknown key for kind {kind} (keys: {', '.join(list(keys) + list(optional))})")
    for k, check in keys.items():
        if k not in answer:
            out.append(f"{where}.{k}: missing")
        elif check is not None:
            out += check(answer[k], f"{where}.{k}")
    for k, check in optional.items():
        if k in answer:
            out += check(answer[k], f"{where}.{k}")
    if kind == "room_add" and isinstance(answer, dict) and sum(1 for k in ("area_range", "type") if k in answer) != 1:
        out.append(f"{where}: a room_add answers with exactly one of area_range (you point at the room's label text) or type "
                   f"(you point at a picture box where no label is drawn)")
    if kind == "question_answer" and "as" in answer:
        inner = answer["as"]
        if inner == "keep":
            if "answer" in answer:
                out.append(f"{where}.answer: 'as': 'keep' takes no answer")
        elif inner not in KINDS or inner in ("question_answer", "standing_veto"):
            out.append(f"{where}.as is {inner!r}, 'keep' or one of {', '.join(k for k in KINDS if k not in ('question_answer', 'standing_veto'))}")
        elif "answer" not in answer:
            out.append(f"{where}.answer: missing (the {inner} answer)")
        else:
            out += _answer_problems(inner, answer["answer"], f"{where}.answer")
    return out


def proposal_problems(rec, where: str) -> list:
    """Every fault of one proposal (each starts with ``where``)."""
    if not isinstance(rec, dict):
        return [f"{where}: a proposal is {type(rec).__name__}, not an object"]
    out = []
    for k in rec:
        if k not in PROPOSAL_KEYS:
            out.append(f"{where}.{k}: unknown key (a proposal has {', '.join(PROPOSAL_KEYS)})")
    for k in PROPOSAL_KEYS:
        if k not in rec:
            out.append(f"{where}.{k}: missing")
    out += _coordinates({k: v for k, v in rec.items() if k in ("answer", "points_at")}, where)
    if "id" in rec and not (isinstance(rec["id"], str) and PROPOSAL_ID_RE.match(rec["id"])):
        out.append(f"{where}.id is {rec['id']!r}, a short text of letters, digits, '_' and '-'")
    kind = rec.get("kind")
    if "kind" in rec and kind not in KINDS:
        out.append(f"{where}.kind is {kind!r}, one of {', '.join(KINDS)}")
    if "reason" in rec and not (isinstance(rec["reason"], str) and 0 < len(rec["reason"].strip()) <= REASON_MAX):
        out.append(f"{where}.reason is not a sentence of 1 to {REASON_MAX} characters")
    if "confidence" in rec:
        c = rec["confidence"]
        if isinstance(c, bool) or not isinstance(c, (int, float)) or not 0 <= c <= 1:
            out.append(f"{where}.confidence is {c!r}, a number from 0 to 1")
    if "points_at" in rec:
        pts = rec["points_at"]
        if not isinstance(pts, list) or not pts or not all(_is_ref(p) for p in pts):
            out.append(f"{where}.points_at is {str(pts)[:60]!r}, a non-empty list of ids or image:<name>:x0,y0,x1,y1 boxes")
        elif kind in SPEC and not SPEC[kind][0][0] <= len(pts) <= SPEC[kind][0][1]:
            lo, hi = SPEC[kind][0]
            out.append(f"{where}.points_at holds {len(pts)} ids, kind {kind} takes {lo if lo == hi else f'{lo} to {hi}'}")
    if "answer" in rec and kind in SPEC:
        out += _answer_problems(kind, rec["answer"], f"{where}.answer")
    return out


def problems(doc, lines: Optional[dict] = None) -> list:
    """Every fault of a proposals document; ``lines`` (from ``proposal_lines``) prefixes each with ``line N:``."""
    lines = lines or {}
    out = []

    def at(key, text):
        n = lines.get(key)
        return f"line {n}: {text}" if n else text

    if not isinstance(doc, dict):
        return [at("top", f"the file is {type(doc).__name__}, not an object")]
    for k in doc:
        if k not in TOP_KEYS and k not in OPTIONAL_TOP_KEYS:
            out.append(at("top", f"{k}: unknown key (the file has {', '.join(TOP_KEYS + OPTIONAL_TOP_KEYS)})"))
    if "packet" in doc:
        pk = doc["packet"]
        if not (isinstance(pk, dict) and _text(pk.get("fingerprint")) and set(pk) <= {"fingerprint", "commit"}
                and (pk.get("commit") is None or isinstance(pk.get("commit"), str))):
            out.append(at("top", f"packet is {pk!r}, the object of the packet identity line of packet.md: "
                                 '{"fingerprint": "<hex>", "commit": "<hex>"}'))
    for k in TOP_KEYS:
        if k not in doc:
            out.append(at("top", f"{k}: missing"))
    if "model" in doc and not _text(doc["model"]):
        out.append(at("top", f"model is {doc['model']!r}, the name of your model as text"))
    if "round" in doc and (isinstance(doc["round"], bool) or not isinstance(doc["round"], int) or doc["round"] < 1):
        out.append(at("top", f"round is {doc['round']!r}, an integer from 1"))
    if "project" in doc and not _is_id(doc["project"]):
        out.append(at("top", f"project is {doc['project']!r}, a project name"))
    props = doc.get("proposals")
    if "proposals" in doc and not isinstance(props, list):
        out.append(at("top", f"proposals is {type(props).__name__}, not a list"))
        props = []
    seen: dict = {}
    for i, rec in enumerate(props or []):
        name = (rec.get("id") if isinstance(rec, dict) and isinstance(rec.get("id"), str) else None) or f"#{i + 1}"
        for p in proposal_problems(rec, f"proposal {name}"):
            out.append(at(i, p))
        if isinstance(rec, dict) and isinstance(rec.get("id"), str):
            if rec["id"] in seen:
                out.append(at(i, f"proposal {name}.id: used twice (first at proposal #{seen[rec['id']] + 1})"))
            seen.setdefault(rec["id"], i)
    return out


# --------------------------------------------------------------------------------------------------- parse with lines
def _skip(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t\r\n":
        i += 1
    return i


def proposal_lines(text: str) -> dict:
    """The line of the document's start (``"top"``) and of each proposal (index -> line), 1-based, by scanning the top level once."""
    dec = json.JSONDecoder()
    out: dict = {}

    def line(pos):
        return text.count("\n", 0, pos) + 1
    try:
        i = _skip(text, 0)
        out["top"] = line(i)
        if text[i:i + 1] != "{":
            return out
        i = _skip(text, i + 1)
        while i < len(text) and text[i] != "}":
            key, i = dec.raw_decode(text, i)
            i = _skip(text, i)
            i = _skip(text, i + 1)                                   # the colon
            if key == "proposals" and text[i:i + 1] == "[":
                i = _skip(text, i + 1)
                n = 0
                while i < len(text) and text[i] != "]":
                    out[n] = line(i)
                    _, i = dec.raw_decode(text, i)
                    n += 1
                    i = _skip(text, i)
                    if text[i:i + 1] == ",":
                        i = _skip(text, i + 1)
            else:
                _, i = dec.raw_decode(text, i)
            i = _skip(text, i)
            if text[i:i + 1] == ",":
                i = _skip(text, i + 1)
    except (ValueError, IndexError):
        pass
    return out


def parse(text: str) -> dict:
    """The proposals document of ``text`` or ``Rejected`` (every fault names its line)."""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Rejected([f"line {exc.lineno}: not valid JSON ({exc.msg}, column {exc.colno})"]) from None
    found = problems(doc, proposal_lines(text))
    if found:
        raise Rejected(found)
    return doc


def load(path) -> dict:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise Rejected([f"line 1: the file cannot be read ({exc})"]) from None
    return parse(text)


# -------------------------------------------------------------------------------------------------------- the text
def _alt(values) -> str:
    return "\\|".join(values)


def _answer_cell(kind: str) -> str:
    return {
        "region_class": '`{"class": "' + _alt(REGION_CLASSES) + '"}`',
        "storey": '`{"level_name": "2. Kat", "elevation": {"from_text": "<text id>"}}` (or `{"from_mark": "<level mark id>"}`, or '
                  '`{"same_as": "<level id>"}`; the key `elevation` is optional)',
        "repeat_of": '`{"repeat_of": "<region id>"}`',
        "stacking_anchor": '`{"levels": ["L1", "L2"]}` (the level of each id, in order)',
        "line_role": '`{"role": "' + _alt(LINE_ROLES) + '"}`',
        "opening_type": '`{"type": "' + _alt(OPENING_TYPES) + '"}`',
        "stair_route": '`{"from": "L0", "to": "L1", "direction": "' + _alt(DIRECTIONS) + '"}` (the way the first numbered '
                       'flight climbs on the page); a stair that is only the top flight of the stair from the level below, drawn again '
                       'on its own plan: `{"from": "<its own level>", "to": "none", "direction": "up", "top_of": "<the lower stair id>"}` '
                       '(code checks that the lower stair arrives where this one stands and that the level above has a room over it)',
        "completion": '`{"completion": "' + _alt(COMPLETIONS) + '"}` (`none`: no completion here; the reason says why)',
        "storey_from_section": '`{"level_name": "3. Kat", "repeat_plan": "<plan region id>"}`',
        "finding_verdict": '`{"finding": "<finding id: sc<nnn>, lf_<nnn> or the id of its question, q<nnn>>", "verdict": "' + _alt(FINDING_VERDICTS) + '", "because": '
                           '"<a short text>"}` (the finding is false, or a rule of the reader decided it on purpose)',
        "room_add": '`{"area_range": "' + _alt(ROOM_SIZES) + '"}` (the room\'s label is the text you point at; code finds the closed face of the walls round '
                    'it and checks its area against the named size) or, where no label is drawn, `{"type": "' + _alt(ROOM_ADD_TYPES) + '"}` and a '
                    'picture box in the face (code closes the face from the built and the drawn walls, names the room by its type, marks the name inferred; `shop` is a commercial unit; for `balcony` or `porch` the box is the label place and an open strip the drawn lines close with the facade wall is a closed face, even on a layer that draws no walls)',
        "opening_add": '`{"type": "door\\|window"}` (a door or window where the draft built none; two ids of openings side by side in one wall '
                       'whose drawn size tags are one door: code merges them into one opening of that type and the summed width; or the id of a drawn door or '
                       'window LINE (`ls_...` on a door or window layer): every size tag within a few cm of it that has no opening at its place is cut as an '
                       'opening of the wall that hosts the line, the tag as evidence)',
        "tag_binding": '`{"binds": "' + _alt(TAG_BINDS) + '"}` (`opening`: the size tag labels the opening you point at second; `notation`: it labels no opening)',
        "question_answer": '`{"question": "q012", "as": "<one of the kinds above, or keep>", "answer": {...that kind\'s answer...}}` '
                           '(`keep`: the draft is right)',
        "elevation_feature": '`{"feature": "' + _alt(ELEVATION_FEATURES) + '", "level": "<level id or none>"}` (optional `"roof_type": "'
                             + _alt(ELEVATION_ROOF_TYPES) + '"` for a roof line, `"side": "' + _alt(FACADE_SIDES) + '"`, `"part": "' + _alt(ROOF_SPRING_PARTS)
                             + '"` for a `roof_spring`: the printed level mark of the vault\'s spring, the eaves or the cornice; `"prefer": "' + _alt(ELEVATION_PREFER)
                             + '"` decides a roof_spring that contradicts the drawn eaves (`section`, the default, or `elevation`) or a ground_line that contradicts the plan\'s level marks (`marks`, the default, or `elevation`)); code measures the line or band against the '
                             'drawing\'s lines and level marks',
        "outdoor_outline": '`{"candidate": "oc_1"}` (one of the candidate ids the packet lists for the outdoor space: a rectangle the drawing draws round the label, '
                           'four sides drawn, leaning on the facade (a candidate with an open side is listed for the record and refused by code); code checks its area against the printed area: within the tolerance it is the outline, '
                           'within the wide band it is the outline and a finding, beyond it is refused; the candidate is never scaled to a number) or `{"candidate": "keep"}` (the built outline is right)',
        "outdoor_kind": '`{"kind": "loggia"}` (or `balcony`, `terrace`, `not_outdoor`, `keep`: what an unlabelled strip outside a glazing wall is; the packet lists the strips the code '
                        'built, loggia when the storey above spans it, else balcony, and the strips it listed because no furniture stands in them; code checks a loggia against the storey above '
                        '(it must cover the strip), a balcony or terrace against the same (nothing may span it) and never changes the guard the drawn outer line gives; `not_outdoor` withdraws a built '
                        'strip and says why; `keep` says the draft is right)',
        "region_block": '`{"block": "A"}` (the tag of a block of the packet\'s block table; code checks the plan region\'s outline area against that block\'s '
                        'table entry and applies it where the evidence allows; a plan of another block than the one built is listed, never stacked)',
        "standing_veto": '`{"because": "<a short text>"}` (withdraw the standing decision `st...` of the published file: it does not fit the drawing; '
                         'every standing decision you do not veto and do not answer again stays, code measures it again)',
    }[kind]


POINTS_CELL = {
    "region_class": "a region id", "storey": "the plan region's id", "repeat_of": "a region id",
    "stacking_anchor": "two drawn ids that are the same place (stairs, grid texts, columns)",
    "line_role": "a line-set id (`ls_...`) or a wall id; or, for a wall the draft missed, a pixel box on the drawn line or pair (role `wall` only: code "
                 "reads the lines in the box, a parallel pair gives the wall, a single line a wall of the level's thickness) or a drawn entity; `glazed_wall`: a "
                 "wall whose line is drawn on a window or door layer and has drawn size tags beside it (`P6 100/150`): code builds the wall and cuts one "
                 "opening per tag, its width and height from the tag; a `wall` answered on a line set that lies on a door or window FRAME layer is built on the "
                 "drawn wall pair beside the frame (the frame line is kept as evidence) and, with no pair beside it, on the line itself; but a frame line that a drawn size tag stands on is built as GLAZED (one opening per tag, a tag wider than its line and covering it makes the whole line one opening), never as a solid wall; `wall_extension`: the drawn line of a wall that the reading built SHORT of it (a built wall "
                 "lies on the line and the line runs on past its end): code moves the wall's end to the line's end, the new stretch must cut no room", "opening_type": "an opening id or a gap id (`gp_...`)",
    "stair_route": "a stair id", "completion": "a room, level or region id; `hull_wall`: the drawn line or pair the hull wall stands on (a pixel box or "
                  "a line-set id), code builds it as a wall decision; at a LEVEL id (`hull_wall` pointing at a storey) code closes the gaps of that storey's outer hull along the "
                  "lines of the walls (an L corner or a straight stretch, never a diagonal) and gives every room label that then has a closed face its room, so name the level when the "
                  "walls stop short of a corner or a room has no closed face",
    "storey_from_section": "the section region id, then the level texts or marks it reads",
    "finding_verdict": "the EVIDENCE: the ids of the drawn or read things at the finding's place that show it false (a wall, a room, a text, "
                       "a line set); at least one, two for a critical finding. What fits depends on the kind (code measures it): a room or the label's text "
                       "for a room finding, the lift or shaft room on the OTHER storey for a core that does not continue, a single drawn line at the edge of "
                       "an outdoor space (`os_...`) for unbuilt wall, a room that holds two flat entrance doors or the stair for a landing, the element "
                       "itself for a missing lift, stair or balcony, a schedule table's text for a label no room was read for",
    "room_add": "the text id of the room's name (a drawn label no room covers, `<letters> <area>` labels and any text layer count), or a pixel box in a "
                "face that draws no label (answer `type`; a `balcony` or `porch` box on a drawn strip outside the facade counts)",
    "opening_add": "a gap id (`gp_...`) or a pixel box on the gap or its door or window symbol; or the ids of two openings side by side in one wall (a merge); "
                   "or a line-set id on a door or window layer whose size tag stands beside it with no opening",
    "tag_binding": "the size tag's row id (`stag_...`, in the question), then, for `opening`, the id of the opening it labels (one of the question's candidates, "
                   "or any opening of the tag's level within reach of the tag)",
    "question_answer": "the question's own ids",
    "elevation_feature": "the elevation item's id (`es_<region>_<side>_storey_003`, `_ground_001`, `_roof_001`, `_parapet_001`, `_balcony_001`, `_sil_003`, "
                         "`_band_001`; the packet's elevation table lists them) and, for a `storey_line`, optionally the level mark text that prints its height; "
                         "or a pixel box on the line or band in a view's picture (code reads the drawn lines in the box); a `ground_line` (the street or ground of a facade side) "
                         "may add the level mark text that prints its height, a `roof_spring` points at the level mark text (`TEXT:<handle>`) of the spring, eaves or cornice "
                         "(code checks that a drawn horizontal line of the view stands at the mark's height)",
    "outdoor_outline": "the id of the outdoor space (`os_...`) whose built outline and printed area disagree (the packet's question lists its candidates and shows "
                       "a crop with the outline and the area text), or the id of the text that holds its area",
    "outdoor_kind": "the id of the outdoor space (`os_...`) the code built from an unlabelled strip, or of the strip it listed (`ss_...`) (the packet's question gives the lines, the symbols and the storey above)",
    "region_block": "the plan region's id (`r<n>`) whose outline area matches an entry of the block table (the packet's block table lists the blocks, their "
                    "plans and areas)",
    "standing_veto": "the standing item's id (`st001`, in `standing.json` and the table of `packet.md`)",
}


def format_md() -> str:
    rows = "\n".join(f"| `{k}` | {POINTS_CELL[k]} | {_answer_cell(k)} |" for k in KINDS)
    example = json.dumps({"model": "<your model name, free text>", "round": 1, "project": "<project>",
                          "proposals": [EXAMPLES["region_class"]]}, ensure_ascii=False, indent=1)
    return f"""\
## The proposals file

Write ONE json file, `proposals.json`:

```json
{example}
```

Every proposal has `id` (unique in the file), `kind`, `points_at` (a non-empty list of ids of this packet, or pixel boxes
`image:<image name>:x0,y0,x1,y1` on a packet image), `answer` (an object of text: NO numbers, NO coordinates), `reason` (one
sentence, at most {REASON_MAX} characters) and `confidence` (0 to 1). A file with an unknown kind, an unknown key, a missing id,
a number in an answer or a coordinate anywhere is rejected whole, with the line. You never type a coordinate: you point at
ids; code resolves them.

The file names its packet: copy the `packet identity` line of `packet.md` into it as `"packet": {{"fingerprint": "...", "commit": "..."}}`.
The question ids (`q012`) and finding ids (`sc031`, `lf_004`) of two packets do not agree; code refuses a file written for another packet.

| kind | points_at | answer |
|---|---|---|
{rows}

What code does with a proposal: `accepted_from_documents` (the drawing's geometry and texts confirm it), `accepted_inferred`
(nothing contradicts it: it is built, labelled `inferred`, with your model, the round and your reason) or `rejected` (a
measurement contradicts it; the next round's `feedback.md` says which). A proposal never moves or deletes a drawn line the checks
confirm: a wall that bounds a room, lies on a wall layer and is drawn by the document stays a wall.
"""


FORMAT_MD = format_md()
