#!/usr/bin/env python3
"""Run once (review pass 4, cause 9, and pass 5, item 6, 10 Dec 2026): a lesson has the area of the stage it teaches. The lessons of the reading rounds R1 to R4
(UL731 to UL778: the reading agent, its packet, its proposals, the standing rule, the gate, the fit rule) were added with area ``other``, and so were the
structure-side lessons before them (the structure loop and the reader's conventions, UL690 to UL700 and UL353, UL377; the pre-flight, the replay, the fuzz, the
roadmap and the completion and hull rules of round F1, UL702 to UL704, UL706 to UL712, UL714 to UL730). Each was read before it was listed: it teaches how the
drawings are read, how a round is gated or how the building is completed from what the drawings say, not how the furnished building is chosen. Their area
becomes ``reading``; ids, dates, texts and every other field stay. Left as they are on purpose: UL701 (a window added to a room), UL705 (a request for a pod
run), UL713 (a piece's drawn value). Idempotent: a lesson already tagged is left as it is.

    python scripts/retag_reading_lessons_20261210.py [path to architect_lessons.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

IDS = ({353, 377, 690} | set(range(695, 701)) | set(range(702, 705)) | set(range(706, 713)) | set(range(714, 731)) | set(range(731, 779)))
LESSONS = Path(__file__).resolve().parents[1] / "wenart" / "blender" / "architect_lessons.json"


def main(argv=None) -> int:
    path = Path((argv or sys.argv[1:] or [LESSONS])[0])
    data = json.loads(path.read_text(encoding="utf-8"))
    changed = []
    for x in data.get("lessons") or []:
        n = int(str(x["id"])[2:]) if str(x.get("id", "")).startswith("UL") and str(x["id"])[2:].isdigit() else 0
        if n in IDS and x.get("area") == "other":
            x["area"] = "reading"
            changed.append(x["id"])
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"retagged {len(changed)} lesson(s) to area reading: {', '.join(changed[:3])} .. {', '.join(changed[-2:])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
