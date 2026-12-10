"""One build order for the reader's file: ``verify`` measures in it and ``apply`` builds in it (round R4, cause 2, review fix B1/S3).

Why: a room, an opening or a later wall may rest on a wall of the same file. If verify measured the room with a wall standing that apply
removed first (or built after), the area verify accepted was not the area the build made. So the order is one function of the decision's
effect, imported by both sides, and a test keeps the two equal.

Tiers (a stable sort, the file's order inside a tier): 0 stacking anchors (recorded only on the apply side; verify lays the other
measurements on their registration), 1 the walls the reader BUILDS (a ``line_role`` whose role is a wall role), 2 everything else, in the
file's order: a removal (notation, frame, stair edge, furniture) is measured and applied where it stands in the file, so a room before it
sees the wall and a room after it does not, on both sides.
"""
from __future__ import annotations

WALL_ROLES = ("wall", "glazed_wall")       # the roles that build a wall (``schemas.LINE_ROLES`` minus the removals)


def tier_of_effect(effect: dict) -> int:
    """The tier of a decision by its effect (what ``apply`` holds)."""
    op = (effect or {}).get("op")
    if op == "stacking_anchor":
        return 0
    if op == "line_role" and (effect or {}).get("role") in WALL_ROLES:
        return 1
    return 2


def tier_of_rec(rec: dict) -> int:
    """The tier of a proposal by what it says (what ``verify`` holds before it has a verdict): an anchor (own kind or a ``question_answer`` that
    answers as one), a ``line_role`` of a wall role (own kind or a ``question_answer`` that answers as one), else the rest."""
    kind, ans = rec.get("kind"), rec.get("answer") or {}
    if kind == "question_answer":
        kind, ans = ans.get("as"), ans.get("answer") or {}
    if kind == "stacking_anchor":
        return 0
    if kind == "line_role" and ans.get("role") in WALL_ROLES:
        return 1
    return 2
