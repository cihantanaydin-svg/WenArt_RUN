"""The one place every structure step reads a drawn piece's type (round G3 item 3; G3 fix round, F3, 3 Dec 2026).

What: ``structure_type(f)`` is the type a decision about walls, rooms, slabs, levels or storeys reads for a drawn piece
(a dict or a ``FurnitureItem``): its type, or ``unknown`` when that type rests on the vision answers: given by the vision
models (``type_method`` in ``VISION_TYPE_METHODS``), or by a rule that took it from them (``type_basis: vision``: the
type inference's "one named by an AI pass", the member the AI passes named, a code type copied from such a piece).
``is_stair(f)`` is ``structure_type(f) == "stair"``. Vision still types the piece (its ``type``) and names rooms.

Why: the user (G3 queue, item 3): "Room structure must not depend on the vision answers" (real17's pod: a fixture the
vision answers typed a toilet made the WC vanish). The review of G3 (F3): the stair cores, the core landings, the stair
wells, the slab holes and the lift rules read ``f["type"]``; a stair only the vision models typed split a hall into
'Merdiven' 3.12 + 'Kat Holü' 20.88 m2. Every structure step reads the type through this module
(``tests/test_g3_fix1_20261203.py`` holds the structure modules to it).

How: pure; switch ``g3_structure_without_vision`` (``rule_guards``).
"""
from __future__ import annotations

from typing import Optional

VISION_TYPE_METHODS = ("ai_two_pass", "ai_one_pass", "ai")
VISION_BASIS = "vision"


def _get(f, key, default=None):
    return f.get(key, default) if isinstance(f, dict) else getattr(f, key, default)


def from_vision(f) -> bool:
    """Whether a piece's type rests on the vision answers (the module docstring; pure)."""
    return str(_get(f, "type_method") or "") in VISION_TYPE_METHODS or _get(f, "type_basis") == VISION_BASIS


def structure_type(f) -> Optional[str]:
    """The type a structure decision reads (the module docstring; pure)."""
    from wenart.ingest import rule_guards as RG

    t = _get(f, "type")
    if t not in (None, "unknown") and from_vision(f) and RG.active("g3_structure_without_vision"):
        return "unknown"
    return t


def is_stair(f) -> bool:
    return structure_type(f) == "stair"


def carry(dst, sources) -> None:
    """G3 second fix round (S1): a rule that copies a type from other pieces (a mirror twin, another insert of the same
    block, another level) carries the vision basis: when any source's type rests on the vision answers, so does the
    copy's (``type_basis: vision``; in place, dicts only)."""
    if isinstance(dst, dict) and any(from_vision(s) for s in sources or () if s is not None):
        dst["type_basis"] = VISION_BASIS
