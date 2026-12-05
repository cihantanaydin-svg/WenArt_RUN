"""Round B (4 Dec 2026): the decider of the thin partitions (walls drawn as two unfilled face lines, ``thin_walls``).

What:
- ``band_key(b)``: a candidate band's id, the one its ``thin_wall`` decision record carries (``w7:`` and its first six
  stroke ids).
- Test-only switches (environment, off by default, never shipped on; the ceiling measures of round B; round B2's
  ``WENART_RB2_TRACE``: the file the two room checks' differing verdicts are written to, ``trace``):
  ``WENART_RB_THIN_ORACLE`` (a labels JSON written by ``reading_check.thin_labels oracle``: the truth decides which of
  the page's candidate bands are walls, in place of the judge; the flow, the room checks and the read cap stay) and
  ``WENART_RB_THIN_READ_CAP`` (``none`` or a number: the level's reads with partitions, in place of the core's cap).

Why: the user, 4 Dec 2026: "We need bigger general improvements". Before a decider is built its real ceiling is
measured by re-reading the bench with the truth deciding (the round's stop rule).

How: pure apart from reading the environment and the labels file (cached per process). The oracle finds the page's
labels by the set of its candidates' ids (the reader knows no project name): the entry whose ids overlap the page's most
(at least ``ORACLE_MIN_SHARE`` of both sets).
"""
from __future__ import annotations

import json
import os
from typing import Optional

ORACLE_ENV = "WENART_RB_THIN_ORACLE"         # test only: the truth decides the candidate bands (never shipped on)
ORACLE_MODE_ENV = "WENART_RB_THIN_ORACLE_MODE"   # test only: ``judge`` (default) or ``nobreaks`` (no room check)
CAP_ENV = "WENART_RB_THIN_READ_CAP"          # test only: ``none`` or the level's reads with partitions
TRACE_ENV = "WENART_RB2_TRACE"               # test only (round B2): a file the room checks' differing verdicts go to
ORACLE_MIN_SHARE = 0.9

_ORACLE_CACHE: dict = {}


def band_key(b) -> str:
    """The id of a candidate band, as its decision record (``thin_walls.record``) carries it."""
    return "w7:" + "+".join(list(b.ids)[:6])


def read_cap(default: Optional[int]) -> Optional[int]:
    """The level's read cap: ``default`` unless the test-only ``WENART_RB_THIN_READ_CAP`` says ``none`` or a number."""
    v = os.environ.get(CAP_ENV, "").strip().lower()
    if not v or v in ("0", "off", "false", "no"):
        # round B3 (review of B2): '0' and 'off' say "this switch is off": the default cap, never an unlimited one
        return default
    if v == "none":
        return None
    try:
        return max(1, int(v))
    except ValueError:
        return default


def trace_path() -> Optional[str]:
    """The trace file ``WENART_RB2_TRACE`` names, or None. Round B3 (review of B2): only an absolute path or a path
    ending in ``.jsonl`` is a file; a switch-like value ('0', '1', 'true', 'off' ...) never writes a file in the
    reader's working directory."""
    path = os.environ.get(TRACE_ENV, "").strip()
    if not path or path.lower() in ("0", "1", "true", "false", "on", "off", "yes", "no"):
        return None
    if not (os.path.isabs(path) or path.endswith(".jsonl")):
        return None
    return path


def trace(note: str) -> None:
    """Round B2 (test only): append ``note`` with the reader's command line (the bench's project) to the file
    ``WENART_RB2_TRACE`` names; nothing when it is unset."""
    import sys
    path = trace_path()
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"argv": sys.argv[-2:], "note": note}) + "\n")
    except OSError:
        pass


def oracle_mode() -> str:
    return os.environ.get(ORACLE_MODE_ENV, "judge").strip().lower() or "judge"


def _oracle_entries() -> Optional[list]:
    path = os.environ.get(ORACLE_ENV, "").strip()
    if not path:
        return None
    if path not in _ORACLE_CACHE:
        try:
            data = json.loads(open(path, encoding="utf-8").read())
        except (OSError, ValueError):
            data = {}
        entries = []
        for project, levels in (data.get("projects") or {}).items():
            for lid, labels in levels.items():
                entries.append((project, lid, {str(k): bool(v) for k, v in labels.items()}))
        _ORACLE_CACHE[path] = entries
    return _ORACLE_CACHE[path]


def oracle_for(bands: list) -> Optional[dict]:
    """The truth's ``{band_key: is_wall}`` for a page whose candidates are ``bands`` (test only; None when the switch is
    off or no entry matches the page's candidates)."""
    entries = _oracle_entries()
    if entries is None:
        return None
    keys = {band_key(b) for b in bands}
    if not keys:
        return None
    best, best_share = None, 0.0
    for _p, _lid, labels in entries:
        common = len(keys & set(labels))
        if not common:
            continue
        share = min(common / len(keys), common / max(1, len(labels)))
        if share > best_share:
            best, best_share = labels, share
    if best is None or best_share < ORACLE_MIN_SHARE:
        return None
    return best
