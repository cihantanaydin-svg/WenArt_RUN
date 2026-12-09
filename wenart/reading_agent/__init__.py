"""The reasoning reader's harness (round R1, 9 Dec 2026; phase 2 of ``docs/roadmap_structure.md``).

What: a CPU harness through which a model that runs OUTSIDE the pipeline (an agent of a Claude Code session: it reads files
and images and writes one JSON file) reads a project's drawings on top of the rule reader's draft. The harness has five
commands (``python -m wenart.reading_agent <cmd>``):

| command | what it does |
|---|---|
| ``packet`` | the reader's packet: ``packet.md``, the images, ``draft.json``, ``questions.json``, ``tools.md`` (and ``feedback.md`` from round 2) |
| ``measure`` | the reader's instrument: a distance, an area, the texts, the layers, a zoomed crop or the line sets at a place |
| ``verify`` | every proposal of ``proposals.json`` measured by code against the drawing and the self-check: accepted from the documents, accepted inferred, or rejected with the measurement |
| ``apply`` | the accepted proposals become decisions of the reader (``decided_by: agent``); the reading is derived again by the pipeline with them pinned |
| ``gate`` | the phase 2 numbers per project (the loop's open findings, the self-check findings, the decisions changed) |

Why (CLAUDE.md, "Hypothesise, then verify"; user decision of 8 Dec 2026): the rule reader gets 85 to 95 percent of a
project right and refuses to guess the rest. A reader that looks at the sheets like an architect proposes the building
(region classes, storeys, stacking, which lines are walls, stairs, completions); code measures every proposal against the
drawing's own geometry and texts. What the drawing confirms is ``from_documents``; what it does not contradict is built
and labelled ``inferred`` (with the model, the round and the reason); what it contradicts is rejected with the measurement.
The rule reader stays the draft and the measuring instrument. A proposal never moves or deletes a drawn line that the
checks confirm.

The hard rule (user, 8 Dec 2026): a pod never needs Claude or any closed model; there is no API key in the project; the
frontier model runs only in a Claude Code session, before the pod, and the pod receives a finished reading. So no module of
this package imports or calls a model API, an HTTP client or a key: the reader is a person or a session that reads
``packet.md`` and writes ``proposals.json``. A model name appears only as data (the ``model`` field of the proposals file, free
text) and in the labels.

How: ``Source`` (``source.py``) loads one reading (a stored one of ``results/readings`` or a fresh output folder) with its
drawings; every id the reader may point at (region, level, wall, opening, stair, room, level mark, line set, text or entity
handle, a pixel box on a named packet image) resolves to a drawn thing in the drawing's own frame. The model never types
coordinates. The thresholds are the ``reading_agent:`` block of ``wenart/defaults.yaml`` (``params()``).
"""
from __future__ import annotations

import copy
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PACKET_VERSION = 1
SWITCH = "p2_agent_reading"               # the rule guard (wenart.ingest.rule_guards.RULES): the pipeline reads an accepted reading
RESULTS_DIR = REPO / "results" / "reading_agent"
ACCEPTED_NAME = "accepted.json"
READING_NAME = "reading.json.gz"

# A copy of the ``reading_agent:`` block of wenart/defaults.yaml (tests pin the two): the packet and the pin hook of the
# sheets stage run where PyYAML may be missing.
BUILTIN = {
    # packet: images
    "sheet_px": 2200, "crop_px": 1568, "banner_px": 34, "label_px": 22,
    "question_window_m": 6.0, "stair_pad_m": 1.5, "ring_m": 0.6, "max_question_images": 60, "region_crop_max": 80,
    # packet: which things are asked
    "margin_low": 0.45, "rule_confidence_low": 0.65, "loop_questions_max": 40, "decision_questions_max": 60,
    "draft_lines_max": 400, "draft_findings_max": 300,
    # measure
    "reach_m": 0.6, "line_reach_m": 0.35, "texts_max": 60, "things_max": 40, "zoom_pad_m": 0.5,
}


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``reading_agent:`` block where PyYAML and the file are there)."""
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("reading_agent") or {}))
    except (ImportError, OSError):
        pass
    return out
