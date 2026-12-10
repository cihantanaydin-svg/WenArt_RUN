#!/usr/bin/env python3
"""Run once (review pass 4, cause 9, 10 Dec 2026): the lessons of the reading rounds R1 to R4 (UL731 to UL778: the reading agent, its packet, its
proposals, the standing rule, the gate, the fit rule) were added with area ``other``; a lesson has the area of the stage it teaches. Their area
becomes ``reading``; ids, dates, texts and every other field stay. Idempotent: a lesson already tagged is left as it is.

    python scripts/retag_reading_lessons_20261210.py [path to architect_lessons.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

FIRST, LAST = 731, 778
LESSONS = Path(__file__).resolve().parents[1] / "wenart" / "blender" / "architect_lessons.json"


def main(argv=None) -> int:
    path = Path((argv or sys.argv[1:] or [LESSONS])[0])
    data = json.loads(path.read_text(encoding="utf-8"))
    changed = []
    for x in data.get("lessons") or []:
        n = int(str(x["id"])[2:]) if str(x.get("id", "")).startswith("UL") and str(x["id"])[2:].isdigit() else 0
        if FIRST <= n <= LAST and x.get("area") == "other":
            x["area"] = "reading"
            changed.append(x["id"])
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"retagged {len(changed)} lesson(s) to area reading: {', '.join(changed[:3])} .. {', '.join(changed[-2:])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
