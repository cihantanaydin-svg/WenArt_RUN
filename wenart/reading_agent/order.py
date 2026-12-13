"""One build order for the reader's file: ``verify`` measures in it and ``apply`` builds in it (round R4, cause 2, review fix B1/S3).

Why: a room, an opening or a later wall may rest on a wall of the same file. If verify measured the room with a wall standing that apply
removed first (or built after), the area verify accepted was not the area the build made. So the order is one function of the decision's
effect, imported by both sides, and a test keeps the two equal.

Tiers (a stable sort, the file's order inside a tier): 0 stacking anchors (recorded only on the apply side; verify lays the other
measurements on their registration), 1 the walls the reader BUILDS (a ``line_role`` whose role is a wall role), 2 everything else, in the
file's order: a removal (notation, frame, stair edge, furniture) is measured and applied where it stands in the file, so a room before it
sees the wall and a room after it does not, on both sides. Round S6 (review 2, B): 2.5 the hull completion of a level (it names no drawn line): after the rooms of the file, so a room a
``room_add`` of the same file builds is a room behind the line it closes, in verify's dry apply and in apply alike.
"""
from __future__ import annotations

HULL_TIER = 2.5          # round S6 (cause 1, review 2 B): a ``hull_wall`` completion at a level: after the walls (tier 1) AND after the rest (tier 2), so a room the same file adds (a label's room) is a room behind the line
WALL_ROLES = ("wall", "glazed_wall", "wall_extension")       # the roles that build a wall (``schemas.LINE_ROLES`` minus the removals)


def tier_of_effect(effect: dict) -> int:
    """The tier of a decision by its effect (what ``apply`` holds)."""
    op = (effect or {}).get("op")
    if op == "stacking_anchor":
        return 0
    if op == "line_role" and (effect or {}).get("role") in WALL_ROLES:
        # round R10 (cause 1): a decision on a wall ANOTHER decision made (``target_made_by``) builds nothing: it waits for its maker, whatever the
        # file's order (a glazed wall of round 5 stands before the line_role of round 4 that built its wall)
        return 2 if (effect or {}).get("target_made_by") else 1
    if op == "completion" and (effect or {}).get("completion") == "hull_wall":
        return HULL_TIER             # round S6 (cause 1): the hull is closed after every wall, room and opening of the file stands (the rooms are what the line closes onto)
    return 2


def tier_of_rec(rec: dict, drawn_line=None) -> int:
    """The tier of a proposal by what it says (what ``verify`` holds before it has a verdict): an anchor (own kind or a ``question_answer`` that
    answers as one), a ``line_role`` of a wall role (own kind or a ``question_answer`` that answers as one), else the rest.

    Round R5 (cause 1): a ``completion`` of kind ``hull_wall`` that points at a drawn line (a line set, a picture box or an entity) IS a wall the
    reader builds (``verify.v_completion`` measures it as a ``line_role`` wall and ``apply`` builds it as one, tier 1): its tier is 1 too, so a
    room or an opening of the same file that rests on it is measured after it, whatever the file's order. ``drawn_line(ref) -> bool`` says whether
    a reference is a drawn line (the caller resolves it; None: nothing is known, the completion stays in the rest)."""
    kind, ans = rec.get("kind"), rec.get("answer") or {}
    if kind == "question_answer":
        kind, ans = ans.get("as"), ans.get("answer") or {}
    if kind == "stacking_anchor":
        return 0
    if kind == "line_role" and ans.get("role") in WALL_ROLES:
        return 1
    if kind == "completion" and ans.get("completion") == "hull_wall" and drawn_line is not None and rec.get("points_at") \
            and drawn_line(rec["points_at"][0]):
        return 1
    if kind == "completion" and ans.get("completion") == "hull_wall":
        return HULL_TIER             # round S6 (cause 1): a hull_wall that names no drawn line closes the hull of its level, after the rest of the file
    return 2
