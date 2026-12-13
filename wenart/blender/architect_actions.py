"""The architect's answers: where they come from and the actions that carry them out (user request of 25 Oct 2026:
"1 no inside window should be outside, 2 yes, 3 yes, ai on the pod needs to be clever and able to answer the
questions and make modifications accordingly").

What: every open question of the review (``wenart/blender/architect.py``) offers ``options``: the actions of
``ACTIONS`` that would settle it, with their parameters. An answer picks one option:

    {"<rule>:<element>": {"option": "<action>", "params": {...}, "answer": "<the words>", "by": "user" | "ai",
                          "where": {"level_id", "centre"}, "reason": "...", "date": "..."}}

``apply_answers(building, answers)`` carries the answers out on the building before anything is planned (pure;
``build.prepare`` calls it first): moving a window that sits in an inside wall to the room's outer wall, enlarging a
room's windows to a tenth of its floor, retyping a room, widening a door, raising a low sill; ``keep`` changes
nothing and closes the question. Every change keeps the drawn values (``drawn_wall_id``, ``drawn_center``,
``drawn_width``, ...) and carries ``corrected_by_ai`` / ``adjusted_by_ai`` with the answer and the reason; an answer
that cannot be carried out (no outer wall with room for the window, ...) leaves the question open with the reason.

Where the answers come from, a later source wins: the AI architect on the pod (``building["agent_overrides"]
["architect"]``, replayed from ``orchestrator/overrides.json``: ``wenart/agent/architect_ai.py``), the building's
``architect_answers``, the project's ``architect_answers.json`` (the user's: ``projects/<p>/architect_answers.json``,
read into the build brief by ``build.brief_args`` so a new answer rebuilds the scene). A bare text answer (the first
form) still works: "store ..." retypes the room to storage, anything else keeps.

Why: the answers must change the building the same way on every run, for every project, and be checked like every
other edit (CLAUDE.md: the AI never edits geometry by hand; code carries the edit out and the review re-checks it).
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Optional

from wenart import geometry as G
from wenart.ingest import structure_type as ST  # noqa: E402  (G3 second fix round, S3: the structure type)
from wenart.drawn import keep_drawn

REPO_ROOT = Path(__file__).resolve().parents[2]
ANSWERS_FILE = "architect_answers.json"
SAMPLE_M = 0.10                 # the outer runs of a wall are sampled every this many metres
PROBE_M = 0.25                  # ... this far beyond each face of the wall
EDGE_MARGIN_M = 0.30            # a moved, widened or new window keeps this far from a corner and another opening
MAX_WINDOW_W = 4.0              # an enlarged window grows to at most this width ...
MAX_GROW = 2.0                  # ... and at most this times its drawn width
NEW_WINDOW_W = (0.8, 2.4)       # a window the architect adds: between these widths
LINTEL_M = 0.25                 # an enlarged window's head stays this far under the ceiling
LOW_SILL_M = 0.45               # a window onto a terrace at its floor may come down to this sill
MAX_RAISE_M = 0.60              # ... and rises at most this much
DOOR_MIN_W = 0.80               # a widened door (a WC door: 0.70)
WC_DOOR_MIN_W = 0.70
SAFE_SILL_M = 0.90              # a raised sill
WHERE_TOL_M = 1.5               # an answer's element must still be this close to where the answer saw it
MIN_WINDOW_H = 0.60
ROOM_TYPES = ("bedroom", "living", "dining", "kitchen", "bathroom", "wc", "office", "study", "storage", "laundry",
              "hall", "dressing", "closet", "other")
OPEN_AIR = ("balcony", "terrace", "roof_terrace", "loggia", "veranda", "patio", "porch", "garden")


def is_open_air(room: Optional[dict]) -> bool:
    """20 Nov 2026 (pre-pod review BP-01: real21's light wells, rooms of type shaft and subtype light_well that the roof
    cuts open, were inside rooms to the architect, which moved their windows onto the blank party walls): a room open
    to the sky: an open-air type (``OPEN_AIR``), a light well (``room_subtype`` or type) or an open-air flag.
    26 Nov 2026 (audit rule R19, real17's air shaft 'H.B 50X50', subtype air_shaft, was missed): the one shared check
    ``outdoor.is_open_air`` (light wells and air shafts by type, subtype or label, the open-air flags)."""
    from wenart.blender import outdoor as OD

    if room is None:
        return False
    return str(room.get("room_type") or "").lower() in OPEN_AIR or OD.is_open_air(room)


def party_wall(wall: Optional[dict]) -> bool:
    """A blank party wall (``party_wall`` and not internal: a neighbour's building behind it): never an opening."""
    pw = (wall or {}).get("party_wall")
    return bool(pw) and not (isinstance(pw, dict) and pw.get("internal"))
DAYLIGHT_RATIO = 0.10
STORE_WORDS = ("store", "storage", "service", "depo", "kiler")

# The actions an answer may pick (``id`` -> what it does); the review offers the ones that fit each question.
ACTIONS = {
    "keep": "keep it as drawn (the question closes; nothing changes)",
    "move_window_to_outer_wall": "a reading error: move the window to the room's outer wall (same size)",
    "enlarge_windows": "enlarge the room's windows (and add one on a blank outer wall if needed) to 1/10 of its floor",
    "retype_room": "the room is another type (params: room_type)",
    "widen_door": f"widen the door to {DOOR_MIN_W:.2f} m ({WC_DOOR_MIN_W:.2f} m for a WC) where the wall allows",
    "raise_sill": f"raise the window's sill to {SAFE_SILL_M:.2f} m (the head stays)",
    "remove_piece": "the piece is not built (it does not belong there)",
    "stair_winders": "the stair's landing becomes winders for comfortable risers (a U stair's half landing, an L "
                     "stair's quarter landing; params: count, 0 = as drawn)",
    # 27 Oct 2026 (a review: the winders were a U-stair rule only): a straight stair with too few treads
    "stair_run": "the straight stair's run gets longer at its foot by treads of its drawn going, where the floor there "
                 "is free, for comfortable risers (params: count, auto or 0 = as drawn)",
    # 27 Oct 2026 (user on real06: "Needs a pathway here, how will the people go up to 2nd floor otherwise?" and "make
    # argus fix these by itself"): a stair whose rise direction no drawing gives is read the other way
    "flip_stair": "the stair's assumed reading turned round: its rise direction (and its half landing at the other "
                  "end), so it leads into its floors; its floor opening is cut again (flights, half landing, headroom, "
                  "never the arrival)",
    "retype_piece": "the piece is another type (params: type)",
    # 26 Oct 2026 (user: "I need ai models to see understand and fix everything before even I look at it"): the
    # fixes of the questions that had only ``keep`` (a door into the air, a bare gap in the facade, a door off its
    # floor, a basin on the floor, a piece in a doorway); the review offers them, a safe one is its ``default``
    "door_to_window": "a reading error: nothing is outside this door or gap: a window at the floor's sill (same width "
                      "and head)",
    "french_window": "a French window: kept full height with a guard (the house's balustrade) across its whole width (1.10 m high)",
    "door_landing": "a drawn door of an upper floor that steps onto nothing gets a landing outside it: a balcony room 1.2 m "
                    "deep, the door's width plus 0.3 m a side, with a floor and the house's guard (inferred; round F1)",
    "snap_threshold": "the door stands on its floor: its threshold at the floor of the rooms it joins",
    "mount_fixture": "the fixture at its working height (a wall-hung basin's rim at 0.85 m)",
    "move_piece": "move the piece to the nearest free place in its room, clear of the doorway or window",
    "gap_to_door": "a door the reading missed: a glazed door in a gap of the facade (sliding from 1.40 m wide); "
                   "inside the house only into a room that needs privacy (a bathroom, a WC, a bedroom): one solid "
                   "leaf; any other inside gap stays an open passage",
    "merge_openings": "one opening read twice: the two become one over both spans (params: other_id)",
    "window_to_door": "a reading error: the room has no door, this opening between two rooms is its door",
    # 26 Oct 2026 (user: "make the AI architect a lot more smart and let it take decisions more"): the decisions a
    # point had none of when its first fix could not be done (a window between two rooms with no free outer wall for
    # it, a doorway a drawn kitchen counter fills)
    "interior_glazing": "a borrowed-light window on purpose: clear glass between two dry rooms (kept where drawn)",
    "high_window": "a high borrowed-light window: its sill at 1.80 m, the head kept (privacy for a wet room)",
    # 29 Oct 2026 (user on real06: "these windows are not making sense", "This window and dolap is not making sense")
    "close_window": "the inner window is closed (the wall stays solid): a wet room behind it, a door beside it, a tall "
                    "piece against it, or no room that needs its light",
    # 29 Oct 2026 (user on real06: "If there is a window here it needs to alight with the stairs"): W6
    "stair_window": "the window is set to the stair in front of it (params: sill, height): its sill a guard height over "
                    "the landing, or lowered to start over the landing when it lights the stair from the level above",
    "close_stair_window": "the window the stair cuts across is closed (the wall stays solid); the window of the level "
                          "above at the same place lights the stair",
    "pass_through": "a serving window over the drawn counter: the doorway becomes a window at counter height between "
                    "the two rooms (the counter stays)",
    # 26 Oct 2026 (user on real06: "these sections not making sense": a 2.95 m flat oak leaf in the facade): D5
    "door_type": "the kind of door (params: kind): French doors, a glazed sliding or folding door, the entrance "
                 "door, a sectional garage door, or two leaves; never one leaf much wider than 1.2 m",
    # 27 Oct 2026 (user: "make argus fix these by itself"): the outdoor spaces (site.outdoor_spaces) as elements
    "guard_edge": "a guard (railing) on open edges of an outdoor space (params: edges [[[x0, y0], [x1, y1]], ...])",
    "cover_space": "a light roof over the part of an outdoor space no floor, space or roof above covers",
    # 27 Oct 2026 (user on real06: "the full windows from top to bottom (with a bit of remaining wall of course)
    # could look better"): W5
    "tall_window": "tall windows: the room's windows to the outside from a low upstand to under the lintel (drawn "
                   "width and position kept; a guard over a drop), one window language per facade of the room",
    # 29 Oct 2026 (user on real06: "This washing machine would not open", "this sink not making sense there"): F4, H2
    "free_front": "a front read the wrong way round: the piece turns on its wall to its free side (its back on a wall), "
                  "else moves at most 0.5 m, so its door or drawers open",
    # 30 Oct 2026 (real04 run 20261029-201533-full: drawn wardrobes with drawn desks 0.17 m before their doors): F4
    "clear_front": "the safest move that lets the door or drawers open: the piece slid along its wall or turned, or "
                   "the piece in front of it slid along its wall or turned with what belongs to it (its chair), at "
                   "most 0.5 m, every code check passed (drawn values kept)",
    "clear_basin": "the basin moves to the nearest solid stretch of wall of its room (along its wall or onto another "
                   "one) for its mirror, at most 0.5 m (params: max_move_m; farther only with your OK)",
    "basin_sill": "a bathroom window over the basin: its sill raised to 1.25 m (the head kept), clear of the tap; the "
                  "mirror hangs beside the basin",
    # 29 Oct 2026 (user: "Doors looks without frames they need frames"; UL122): D7
    "door_frames": "the door's frame (params: frame): framed (a jamb lining, a head and an architrave on its indoor "
                   "faces) or a concealed frameless flush door (minimal and modern styles)",
    # 29 Oct 2026 (user: "Leaving all the doors open in default could be a good approach"; UL127): D9
    "door_state": "the door's leaf (params: state): open (turned open on its swing side, ajar where a piece or a wall "
                  "stops it), ajar or closed",
    # 29 Oct 2026 (user: "this dressing could be a see through dressing room in the both sides"; UL125): D8
    "wardrobe_fronts": "the fronts of a walk-in dressing room's wardrobes (params: kind): slatted or smoked-glass "
                       "sliding doors, open runs (all with real contents and a light inside), or closed fronts",
    # 6 Nov 2026 (real21): the storey count the reading inferred (wenart/blender/architect_storeys.py, N1)
    "storey_count": "the building has another number of storeys (params: count): recorded; the storeys are read, so "
                    "the next reading builds that many",
    # 13 Dec 2026 (structure round S1, wenart/sheets/blocks.py): the block of a drawing that holds the plans of several (N1b)
    "build_block": "the drawing holds the plans of several blocks: build another one (params: block): recorded; the plans "
                   "are read, so the next reading builds it",
    # 27 Nov 2026 (audit rule R17, real06: a passage drawn with dotted lintel lines was read as a window and moved to
    # the facade; real15: a drawn door was made a serving hatch for a misread counter): the gap read again, the
    # equipment yields to a drawn door
    "window_to_passage": "a reading error: the window between two rooms has no window evidence (no window layer, block "
                         "or size tag): it is a doorless passage at the floor (its head kept)",
    "trim_piece": "the drawn counter run yields to the drawn door: trimmed at its end by the door to clear its swing "
                  "and approach, never into a drawn appliance (params: door_id)",
}
# The rules whose answers are carried out first (a door that becomes a window is not widened as a door)
FIRST_RULES = ("E1", "O2", "D4")
GUARD_TOP_M = 1.10              # a guard in front of a French window reaches this far over its floor
BASIN_RIM_M = 0.85              # a washbasin's rim over the floor (0.80-0.90 m)
FIXTURE_TOPS = {"washbasin": (0.78, 0.95, BASIN_RIM_M)}     # the type's working top: (low, high, target)
HIGH_SILL_M = 1.80              # a high borrowed-light window into a wet room (privacy by height)
MIN_HIGH_WINDOW_H = 0.30        # ... at least this tall
PASS_SILL_M = 0.95              # a serving window's sill: just over a 0.90 m counter top
WET_ROOMS = ("bathroom", "wc", "toilet", "shower")


CONTEXT_PARAMS = ("room_id", "window_id", "door_id", "piece_id", "away_from", "other_id",     # name the element, not the choice
                  "why")                                                                     # (29 Oct 2026: a reason text)


def option(action: str, label: Optional[str] = None, **params) -> dict:
    """One option of an open question: ``{"id", "choice", "label", "params"}``; ``choice`` tells two options of the
    same action apart (``retype_room:storage``), the AI architect answers with it."""
    assert action in ACTIONS, action
    extra = [str(v) for k, v in params.items() if k not in CONTEXT_PARAMS and v is not None]
    return {"id": action, "choice": ":".join([action] + extra), "label": label or ACTIONS[action], "params": params}


# --------------------------------------------------------------------------
# Where the answers come from
# --------------------------------------------------------------------------

def project_dir(building: dict) -> Optional[Path]:
    folder = (building.get("project") or {}).get("source_folder")
    if not folder:
        return None
    p = Path(folder)
    return p if p.is_absolute() else REPO_ROOT / p


def project_answers(building: dict, folder=None) -> dict:
    """The user's answers of the project (``<project>/architect_answers.json``: ``{"answers": {...}}`` or the bare
    map); {} without the file."""
    d = Path(folder) if folder else project_dir(building)
    path = d / ANSWERS_FILE if d is not None else None
    if path is None or not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    data = data.get("answers", data) if isinstance(data, dict) else {}
    return {str(k): v for k, v in data.items() if not str(k).startswith("_")}


def normalise(key: str, value) -> dict:
    """An answer as a dict (a bare text answer: "store ..." to a daylight question retypes the room to storage,
    anything else keeps)."""
    if isinstance(value, dict):
        out = dict(value)
        out.setdefault("option", "keep")
        out.setdefault("params", {})
        return out
    text = str(value)
    if key.startswith("L1:") and any(w in text.lower() for w in STORE_WORDS):
        return {"option": "retype_room", "params": {"room_type": "storage"}, "answer": text, "by": "user"}
    return {"option": "keep", "params": {}, "answer": text, "by": "user"}


def answers_of(building: dict, brief_answers: Optional[dict] = None) -> dict:
    """Every answer for this building, normalised; a later source wins: the architect's own defaults
    (``architect_defaults``, 26 Oct 2026: ``build.prepare`` carries out the safe default of every open question that
    has one), the AI's (``agent_overrides.architect``), the building's ``architect_answers``, the user's
    (``brief_answers``: the project file through the brief)."""
    out: dict = {}
    sources = (building.get("architect_defaults") or {},
               ((building.get("agent_overrides") or {}).get("architect") or {}),
               building.get("architect_answers") or {}, brief_answers or {})
    for src in sources:
        if isinstance(src, dict):
            for k, v in src.items():
                if str(k).startswith("_"):
                    continue
                new = normalise(str(k), v)
                # 27 Nov 2026 (audit fix round 3b, item 13): an earlier source's answer that replaces this very answer
                # (its ``replaces`` names this answer's ``answer_id``: a stale answer the AI architect decided again)
                # wins over it here too, in the AI architect's own plans as in the build (``merge_user_answers``)
                if replaces(out.get(str(k)), new):
                    continue
                out[str(k)] = new
    return out


def replaces(newer: Optional[dict], older) -> bool:
    """Whether the answer ``newer`` replaces the answer ``older`` (pure; R02): its ``replaces`` (one summary or a list)
    names ``older``'s ``answer_id``."""
    if not isinstance(newer, dict) or not isinstance(older, dict):
        return False
    reps = newer.get("replaces")
    reps = reps if isinstance(reps, list) else [reps] if isinstance(reps, dict) else []
    ids = {str(x.get("id")) for x in reps if isinstance(x, dict) and x.get("id")}
    return bool(ids) and answer_id(older) in ids


AI_ANSWERS = "orchestrator/architect_answers.json"      # the AI architect's accepted answers (wenart/agent/architect_ai.py)


def answers_for_build(building_path, building: dict, folder=None) -> dict:
    """The answers a build carries out (``cli.build`` puts them into the build brief, so they enter the fingerprint):
    the AI architect's (``<out>/orchestrator/architect_answers.json`` beside the building file), then the user's
    (the project file), which win."""
    out: dict = {}
    path = Path(building_path).parent / AI_ANSWERS
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            out.update((data.get("answers", data) if isinstance(data, dict) else {}) or {})
        except (OSError, ValueError):
            pass
    return merge_user_answers(out, project_answers(building, folder))


def merge_user_answers(ai: dict, user: dict) -> dict:
    """The AI's answers with the user's over them (pure), except (27 Nov 2026, R02, lesson UL396) where the AI's answer
    replaces that very user answer (``replaces`` names its ``answer_id``): the user's answer was stale on this reading
    and the AI architect decided again; the user's file is never changed."""
    out = dict(ai or {})
    for k, v in (user or {}).items():
        if isinstance(v, dict) and replaces(out.get(k), normalise(k, v)):
            continue
        out[k] = v
    return {str(k): v for k, v in out.items() if not str(k).startswith("_")}


# --------------------------------------------------------------------------
# Plan geometry: outer runs of the walls, free spans
# --------------------------------------------------------------------------

class Plan:
    """The rooms, walls and openings of a building with the lookups the actions and the rules need (pure)."""

    def __init__(self, building: dict, head_limit=None):
        self.b = building
        self.head_limit = head_limit           # opening -> the highest head over the floor (the roof), or None
        self.levels = {lv["id"]: lv for lv in building.get("levels") or []}
        self.rooms = [r for r in building.get("rooms") or [] if len(r.get("polygon") or []) >= 3]
        self.room = {r["id"]: r for r in self.rooms}
        self.walls = {w["id"]: w for w in building.get("walls") or []}
        self.openings = {o["id"]: o for o in building.get("openings") or []}
        self._boxes = {r["id"]: (min(p[0] for p in r["polygon"]), min(p[1] for p in r["polygon"]),
                                 max(p[0] for p in r["polygon"]), max(p[1] for p in r["polygon"])) for r in self.rooms}
        self._runs: dict = {}
        # 2 Nov 2026 (real10 run 20261101-233829-full: 202 rooms on 9 floors, 231,000 lookups a prepare round): the
        # rooms of each floor in their order, so a lookup only walks its floor's rooms (the same first hit)
        self._by_level: dict = {}
        for r in self.rooms:
            self._by_level.setdefault(r.get("level_id"), []).append(r)

    def room_at(self, pt, level_id) -> Optional[dict]:
        x, y = pt
        for r in self._by_level.get(level_id, ()):
            x0, y0, x1, y1 = self._boxes[r["id"]]
            if x0 - 1e-9 <= x <= x1 + 1e-9 and y0 - 1e-9 <= y <= y1 + 1e-9 and G.point_in_polygon(pt, r["polygon"]):
                return r
        return None

    @staticmethod
    def is_outside(room: Optional[dict]) -> bool:
        return room is None or is_open_air(room)

    @staticmethod
    def axis(wall: dict):
        (ax, ay), (bx, by) = wall["start"][:2], wall["end"][:2]
        length = math.hypot(bx - ax, by - ay)
        if length < 1e-9:
            return (ax, ay), (1.0, 0.0), 0.0
        return (ax, ay), ((bx - ax) / length, (by - ay) / length), length

    def t_of(self, wall: dict, pt) -> float:
        a, u, _ = self.axis(wall)
        return (pt[0] - a[0]) * u[0] + (pt[1] - a[1]) * u[1]

    def at_t(self, wall: dict, t: float):
        a, u, _ = self.axis(wall)
        return a[0] + u[0] * t, a[1] + u[1] * t

    def outer_runs(self, wall: dict, room_id: str) -> list[tuple[float, float, int]]:
        """``[(t0, t1, side)]``: the stretches of ``wall`` (metres from its start) with ``room_id`` on one side and
        the outside (no room, or an open-air room) on the other; ``side`` +1 when the room lies left of the wall."""
        key = (wall["id"], room_id)
        if key in self._runs:
            return self._runs[key]
        if party_wall(wall):
            self._runs[key] = []           # (BP-01) a blank party wall has no outer run: no opening is put there
            return []
        a, u, length = self.axis(wall)
        n = (-u[1], u[0])
        reach = float(wall.get("thickness") or 0.2) / 2.0 + PROBE_M
        lid = wall.get("level_id")
        box = self._boxes.get(room_id)
        if box is not None and lid == (self.room.get(room_id) or {}).get("level_id"):
            # 2 Nov 2026 (real10): a room whose box lies further than the probe's reach from the wall is never
            # found by a probe (no run; the same result without the samples)
            (bx, by) = (a[0] + u[0] * length, a[1] + u[1] * length)
            if (box[2] + 1e-6 < min(a[0], bx) - reach or box[0] - 1e-6 > max(a[0], bx) + reach
                    or box[3] + 1e-6 < min(a[1], by) - reach or box[1] - 1e-6 > max(a[1], by) + reach):
                self._runs[key] = []
                return []
        runs, cur = [], None
        steps = max(1, int(length / SAMPLE_M))
        for k in range(steps + 1):
            t = length * k / steps
            p = (a[0] + u[0] * t, a[1] + u[1] * t)
            left = self.room_at((p[0] + n[0] * reach, p[1] + n[1] * reach), lid)
            right = self.room_at((p[0] - n[0] * reach, p[1] - n[1] * reach), lid)
            side = 0
            if left is not None and left["id"] == room_id and self.is_outside(right):
                side = 1
            elif right is not None and right["id"] == room_id and self.is_outside(left):
                side = -1
            if side and cur is not None and cur[2] == side:
                cur[1] = t
            elif side:
                cur = [t, t, side]
                runs.append(cur)
            else:
                cur = None
        out = [(r[0], r[1], r[2]) for r in runs if r[1] - r[0] > SAMPLE_M]
        self._runs[key] = out
        return out

    def spans_on(self, wall: dict, skip: tuple = ()) -> list[tuple[float, float]]:
        """The stretches of ``wall`` taken by openings: its own and those of parallel walls within 0.35 m of its line
        (real04 draws the facade line and the inner face of some walls as two walls)."""
        a, u, _ = self.axis(wall)
        out = []
        for o in self.openings.values():
            if o["id"] in skip or o.get("level_id") != wall.get("level_id"):
                continue
            w2 = self.walls.get(o.get("wall_id"))
            if w2 is None:
                continue
            if w2["id"] != wall["id"]:
                _a2, u2, _ = self.axis(w2)
                if abs(u[0] * u2[1] - u[1] * u2[0]) > 0.05:
                    continue
                c = o["center"]
                if abs((c[0] - a[0]) * -u[1] + (c[1] - a[1]) * u[0]) > 0.35 + float(wall.get("thickness") or 0.2):
                    continue
            t = self.t_of(wall, o["center"])
            half = float(o.get("width") or 0.0) / 2.0
            out.append((t - half, t + half))
        return out

    def free_spans(self, wall: dict, room_id: str, skip: tuple = (), margin: float = EDGE_MARGIN_M):
        """The outer stretches of ``wall`` along ``room_id`` without openings (``margin`` from their ends and from
        every opening): ``[(t0, t1, side)]``."""
        taken = self.spans_on(wall, skip)
        out = []
        for t0, t1, side in self.outer_runs(wall, room_id):
            pieces = [(t0 + margin, t1 - margin)]
            for s0, s1 in taken:
                nxt = []
                for p0, p1 in pieces:
                    if s1 + margin <= p0 or s0 - margin >= p1:
                        nxt.append((p0, p1))
                        continue
                    if s0 - margin > p0:
                        nxt.append((p0, s0 - margin))
                    if s1 + margin < p1:
                        nxt.append((s1 + margin, p1))
                pieces = nxt
            out += [(p0, p1, side) for p0, p1 in pieces if p1 - p0 > 0.05]
        return out

    def room_walls(self, room_id: str) -> list[dict]:
        """The walls of the room's level with an outer run along the room."""
        lid = self.room[room_id].get("level_id")
        x0, y0, x1, y1 = self._boxes[room_id]
        out = []
        for w in self.walls.values():
            if w.get("level_id") != lid:
                continue
            xs, ys = (w["start"][0], w["end"][0]), (w["start"][1], w["end"][1])
            if max(xs) < x0 - 0.5 or min(xs) > x1 + 0.5 or max(ys) < y0 - 0.5 or min(ys) > y1 + 0.5:
                continue
            if self.outer_runs(w, room_id):
                out.append(w)
        return out

    def onto_open_air(self, o: dict, room_id: str) -> bool:
        """Whether window ``o`` of ``room_id`` opens onto an open-air room (a terrace, a balcony) of its level."""
        w = self.walls.get(o.get("wall_id"))
        if w is None:
            return False
        a, u, _ = self.axis(w)
        n = (-u[1], u[0])
        t = self.t_of(w, o["center"])
        p = (a[0] + u[0] * t, a[1] + u[1] * t)
        reach = float(w.get("thickness") or 0.2) / 2.0 + PROBE_M
        sides = [self.room_at((p[0] + n[0] * k * reach, p[1] + n[1] * k * reach), w.get("level_id")) for k in (1, -1)]
        ids = [(r or {}).get("id") for r in sides]
        if room_id not in ids:
            return False
        other = sides[1 - ids.index(room_id)]
        # 26 Nov 2026 (R19): a light well or an air shaft is open to the air but no terrace to step onto (no low sill,
        # no garden window onto it)
        from wenart.blender import outdoor as OD

        return is_open_air(other) and not OD.is_void(other)

    def ceiling(self, level_id) -> float:
        lv = self.levels.get(level_id) or {}
        return float(lv.get("ceiling_height") or lv.get("height") or 2.6)

    def top(self, o: dict) -> float:
        """The highest an opening's head may reach over its floor: the ceiling, and the roof over it."""
        top = self.ceiling(o.get("level_id"))
        if self.head_limit is not None:
            lim = self.head_limit(o)
            if lim is not None:
                top = min(top, float(lim))
        return top


def room_area(room: dict) -> float:
    poly = room["polygon"]
    return abs(0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                         for i in range(len(poly))))


def window_glass(o: dict, top: float) -> float:
    """Glass of a window (m2): its width times its height up to ``top`` (the ceiling or the roof over it)."""
    sill = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
    h = float(o.get("height") if o.get("height") is not None else 1.2)
    return float(o.get("width") or 0.0) * max(0.0, min(sill + h, top) - sill)


def outside_glass(plan: Plan, room_id: str) -> tuple[float, list[dict]]:
    """``(m2, windows)``: the room's glass to the outside (windows; a door to the outside counts half) and its
    windows to the outside."""
    room = plan.room[room_id]
    lid = room.get("level_id")
    total, wins = 0.0, []
    for o in plan.openings.values():
        w = plan.walls.get(o.get("wall_id"))
        if w is None or o.get("level_id") != lid or o.get("type") not in ("window", "door"):
            continue
        t = plan.t_of(w, o["center"])
        if not any(t0 - 0.05 <= t <= t1 + 0.05 for t0, t1, _s in plan.outer_runs(w, room_id)):
            continue
        if o["type"] == "window":
            total += window_glass(o, plan.top(o))
            wins.append(o)
        else:
            total += 0.5 * float(o.get("width") or 0.0) * min(float(o.get("height") or 2.1), plan.top(o))
    return total, wins


# --------------------------------------------------------------------------
# The actions
# --------------------------------------------------------------------------

def _keep_drawn(o: dict, *fields, fill_silent: bool = False) -> None:
    for f in fields:
        keep_drawn(o, f, copy.deepcopy(o.get(f)), fill_silent=fill_silent)


def _mark(o: dict, flag: str, key: str, ans: dict, reason: str) -> None:
    o[flag] = {"by": "architect", "answer_key": key, "answer_by": ans.get("by", "user"),
               "answer": ans.get("answer"), "reason": reason}
    ev = o.setdefault("evidence", [])
    if isinstance(ev, list):              # the schema's evidence: the answer (its file), the rule, the reason
        ev.append({"file": ANSWERS_FILE if ans.get("by", "user") == "user" else AI_ANSWERS, "method": "inferred",
                   "confidence": 0.6, "rule": f"architect {key}", "text": reason})


def act_move_window(plan: Plan, key: str, ans: dict, window_id: str, room_id: Optional[str] = None):
    """The window to the outer wall of ``room_id`` (the dark room): a wall parallel to its drawn wall first (the
    reading put it on the wrong side), at the same place along it when there is room, else the nearest free
    stretch; then the other outer walls, the longest free stretch first."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    w0 = plan.walls.get(o.get("wall_id"))
    sides = window_sides(plan, o)
    if not sides or any(Plan.is_outside(r) for r in sides):
        return True, f"{window_id} already looks outside: nothing to move"
    if room_id is None or room_id not in plan.room:
        # the dark one of its two rooms: the habitable room with the least glass to the outside
        room_id = min(sides, key=lambda r: (str(r.get("room_type") or "").lower() not in
                                            ("bedroom", "living", "kitchen", "dining", "office", "study", "other"),
                                            outside_glass(plan, r["id"])[0]))["id"]
    width = float(o.get("width") or 0.0)
    _a0, u0, _ = plan.axis(w0) if w0 else ((0, 0), (1.0, 0.0), 0)
    best = None
    for w in plan.room_walls(room_id):
        if w0 is not None and w["id"] == w0["id"]:
            continue
        _a, u, _l = plan.axis(w)
        parallel = abs(u[0] * u0[0] + u[1] * u0[1]) > 0.9
        want = plan.t_of(w, o["center"])
        for t0, t1, _side in plan.free_spans(w, room_id, skip=(window_id,)):
            if t1 - t0 + 1e-9 < width:
                continue
            t = min(max(want, t0 + width / 2.0), t1 - width / 2.0)
            score = (0 if parallel else 1, abs(t - want) if parallel else -(t1 - t0))
            if best is None or score < best[0]:
                best = (score, w, t)
    if best is None:
        return False, f"{room_id} has no outer wall with {width:.2f} m free for {window_id}"
    _score, w, t = best
    _keep_drawn(o, "wall_id", "center")
    x, y = plan.at_t(w, t)
    was = o.get("wall_id")
    o["wall_id"], o["center"] = w["id"], [round(x, 4), round(y, 4)]
    reason = (f"{window_id} sat in the inside wall {was} between two rooms; moved to the outer wall {w['id']} of "
              f"{room_id} (same size), at {x:.2f}, {y:.2f}")
    _mark(o, "corrected_by_ai", key, ans, reason)
    return True, reason


def window_sides(plan: Plan, o: dict) -> list:
    """The rooms (None: outside) on the two sides of an opening at its centre."""
    w = plan.walls.get(o.get("wall_id"))
    if w is None:
        return []
    a, u, _ = plan.axis(w)
    n = (-u[1], u[0])
    t = plan.t_of(w, o["center"])
    p = (a[0] + u[0] * t, a[1] + u[1] * t)
    reach = float(w.get("thickness") or 0.2) / 2.0 + PROBE_M
    return [plan.room_at((p[0] + n[0] * k * reach, p[1] + n[1] * k * reach), w.get("level_id")) for k in (1, -1)]


def room_side_m(plan: Plan, o: dict, room: Optional[dict]) -> Optional[float]:
    """The length of ``room``'s side along the wall of opening ``o`` (pure; 26 Nov 2026, audit rule R19: W2 made a
    0.50 m window a 0.80 m door into a 0.50 x 0.50 m air shaft): the stretch of the line along the wall, just inside
    the room (the probe of ``window_sides``), that lies in the room's polygon and holds the opening's centre. None when
    the room is not beside the opening."""
    w = plan.walls.get(o.get("wall_id"))
    if w is None or not isinstance(room, dict) or len(room.get("polygon") or []) < 3:
        return None
    a, u, _ = plan.axis(w)
    n = (-u[1], u[0])
    t = plan.t_of(w, o["center"])
    p = (a[0] + u[0] * t, a[1] + u[1] * t)
    reach = float(w.get("thickness") or 0.2) / 2.0 + PROBE_M
    poly = room["polygon"]
    for k in (1, -1):
        q = (p[0] + n[0] * k * reach, p[1] + n[1] * k * reach)
        if not G.point_in_polygon(q, poly):
            continue
        lo, hi = None, None
        for i in range(len(poly)):
            e0, e1 = poly[i], poly[(i + 1) % len(poly)]
            dx, dy = e1[0] - e0[0], e1[1] - e0[1]
            det = u[0] * (-dy) - u[1] * (-dx)
            if abs(det) < 1e-12:
                continue                    # an edge along the line: its ends are crossings of their neighbours
            rx, ry = e0[0] - q[0], e0[1] - q[1]
            s = (rx * (-dy) - ry * (-dx)) / det
            r = (u[0] * ry - u[1] * rx) / det
            if -1e-9 <= r <= 1.0 + 1e-9:
                if s < 0:
                    lo = s if lo is None else max(lo, s)
                else:
                    hi = s if hi is None else min(hi, s)
        if lo is not None and hi is not None:
            return hi - lo
    return None


def door_too_wide(plan: Plan, o: dict, width: float) -> Optional[str]:
    """Why a door ``width`` wide at opening ``o`` is wider than the side of a room it opens into (R19: a door is never
    wider than that side), or None."""
    for r in window_sides(plan, o):
        side = room_side_m(plan, o, r)
        if side is not None and width > side + 0.02:
            return (f"a {width:.2f} m door is wider than the {side:.2f} m side of {r['id']} "
                    f"({r.get('room_type') or 'room'}) it opens into")
    return None


def act_enlarge(plan: Plan, key: str, ans: dict, room_id: str, ratio: float = DAYLIGHT_RATIO):
    """The room's glass to ``ratio`` of its floor: its outside windows wider (within their free stretch, at most
    ``MAX_WINDOW_W`` and ``MAX_GROW`` times their drawn width), then taller (to ``LINTEL_M`` under the ceiling, at most
    ``MAX_RAISE_M``), then a new window on its longest blank outer stretch (sill and head of its windows)."""
    room = plan.room.get(room_id)
    if room is None:
        return False, f"no room {room_id}"
    area = room_area(room)
    need = ratio * area * 1.01                  # a 1 % margin: the sizes are rounded to the millimetre
    have, wins = outside_glass(plan, room_id)
    done = []
    if have + 1e-6 >= need:
        return True, f"{room_id} already has {have:.2f} m2 of glass (1/{area / have:.0f})"
    for o in sorted(wins, key=lambda o: -float(o.get("width") or 0.0)):
        if have >= need:
            break
        w = plan.walls[o["wall_id"]]
        width = float(o["width"])
        h = window_glass(o, plan.top(o)) / max(width, 1e-6)
        t = plan.t_of(w, o["center"])
        span = next(((t0, t1) for t0, t1, _s in plan.free_spans(w, room_id, skip=(o["id"],))
                     if t0 - 1e-6 <= t - width / 2.0 and t + width / 2.0 <= t1 + 1e-6), None)
        if span is None or h <= 0:
            continue
        cap = min(MAX_WINDOW_W, MAX_GROW * float(o.get("drawn_width") or width), span[1] - span[0])
        new_w = min(cap, width + (need - have) / h)
        if new_w <= width + 0.05:
            continue
        nt = min(max(t, span[0] + new_w / 2.0), span[1] - new_w / 2.0)
        _keep_drawn(o, "width", "center")
        x, y = plan.at_t(w, nt)
        o["width"], o["center"] = round(new_w, 3), [round(x, 4), round(y, 4)]
        have += (new_w - width) * h
        done.append(f"{o['id']} {width:.2f} -> {new_w:.2f} m wide")
        _mark(o, "adjusted_by_ai", key, ans, f"widened for daylight ({room_id}: glass to 1/10 of the floor)")
    for o in wins:
        if have >= need:
            break
        sill = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
        h = min(float(o.get("height") if o.get("height") is not None else 1.2), plan.top(o) - sill)
        top = min(plan.ceiling(o.get("level_id")) - LINTEL_M, plan.top(o), sill + h + MAX_RAISE_M)
        if top <= sill + h + 0.05:
            continue
        new_h = min(top - sill, h + (need - have) / max(float(o["width"]), 1e-6))
        _keep_drawn(o, "height")
        have += (new_h - h) * float(o["width"])
        o["height"] = round(new_h, 3)
        done.append(f"{o['id']} {h:.2f} -> {new_h:.2f} m high")
        _mark(o, "adjusted_by_ai", key, ans, f"taller for daylight ({room_id}: glass to 1/10 of the floor)")
    for o in wins:
        # a window onto a terrace or balcony at the room's floor (no drop under it) may come down to a low sill
        if have >= need or not plan.onto_open_air(o, room_id):
            continue
        sill = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
        if sill <= LOW_SILL_M + 0.05:
            continue
        head = min(sill + float(o.get("height") if o.get("height") is not None else 1.2), plan.top(o))
        new_sill = max(LOW_SILL_M, sill - (need - have) / max(float(o["width"]), 1e-6))
        _keep_drawn(o, "sill_height", "height")
        have += (sill - new_sill) * float(o["width"])
        o["sill_height"], o["height"] = round(new_sill, 3), round(head - new_sill, 3)
        done.append(f"{o['id']} sill {sill:.2f} -> {new_sill:.2f} m (it opens onto a terrace at its floor)")
        _mark(o, "adjusted_by_ai", key, ans, f"a lower sill onto the terrace for daylight ({room_id})")
    if have < need:
        # a new window looks like the others of its floor (their median width, sill and height): a bedroom window
        # 1.0 m wide beside 2.7 m ones reads as a mistake; the need for daylight is the least it gets
        typ = typical_window(plan, room.get("level_id"))
        sill = float(wins[0].get("sill_height") or 0.9) if wins else (typ or {}).get("sill", 0.9)
        h = float(wins[0].get("height") or 1.2) if wins else (typ or {}).get(
            "height", min(1.4, plan.ceiling(room.get("level_id")) - LINTEL_M - sill))
        wide = max(NEW_WINDOW_W[1], (typ or {}).get("width", 0.0))
        spans = sorted(((t1 - t0, w, t0, t1) for w in plan.room_walls(room_id)
                        for t0, t1, _s in plan.free_spans(w, room_id)), key=lambda s: -s[0])
        k = 0
        for length, w, t0, t1 in spans:
            if have >= need or length < NEW_WINDOW_W[0]:
                break
            x, y = plan.at_t(w, (t0 + t1) / 2.0)
            k += 1
            nid = f"win_arch_{room_id}_{k}"
            o = {"id": nid, "type": "window", "level_id": room.get("level_id"), "wall_id": w["id"],
                 "center": [round(x, 4), round(y, 4)], "width": wide, "height": round(h, 3),
                 "sill_height": round(sill, 3), "swing_side": None, "status": "unverified", "evidence": []}
            eff = max(0.0, min(sill + h, plan.top(o)) - sill)
            if eff < MIN_WINDOW_H:
                k -= 1
                continue
            new_w = min(length, max(NEW_WINDOW_W[0], (typ or {}).get("width", 0.0), (need - have) / eff))
            o["width"] = round(new_w, 3)
            _mark(o, "added_by_ai", key, ans, f"a new window for daylight ({room_id} had {have:.2f} m2 of glass)")
            plan.b.setdefault("openings", []).append(o)
            plan.openings[nid] = o
            have += new_w * eff
            done.append(f"new window {nid} {new_w:.2f} x {h:.2f} m on {w['id']}")
    text = f"{room_id}: " + "; ".join(done) + f" (glass {have:.2f} m2 = 1/{area / max(have, 1e-6):.0f} of the floor"
    if have + 1e-6 < need:
        text += f"; 1/10 needs {need:.2f} m2: the walls and the roof over them allow no more (a roof window or a " \
                f"dormer would)"
    text += ")"
    # carried out when it reached 1/10, or did all the walls and the roof allow (the shortfall is in the text)
    return bool(done), text if done else f"{room_id}: no window could grow and no outer wall is free"


def typical_window(plan: Plan, level_id) -> Optional[dict]:
    """The median width, sill and height of the windows to the outside of a level (None without any)."""
    rows = []
    for o in plan.openings.values():
        w = plan.walls.get(o.get("wall_id"))
        if o.get("type") != "window" or o.get("level_id") != level_id or w is None or o.get("added_by_ai"):
            continue
        sides = window_sides(plan, o)
        if sides and any(Plan.is_outside(r) for r in sides):
            rows.append((float(o.get("width") or 0.0), float(o.get("sill_height") if o.get("sill_height") is not None
                                                             else 0.9), float(o.get("height") or 1.2)))
    if not rows:
        return None
    mid = lambda k: sorted(r[k] for r in rows)[len(rows) // 2]          # noqa: E731
    return {"width": mid(0), "sill": mid(1), "height": mid(2)}


GAP_APPROACH_M = 0.60          # the approach in front of a gap a drawn piece standing in it blocks
GAP_FREE_MIN_M = 0.60          # ... leaving no free stretch this wide across it (a walkway)
GAP_PIECE_MIN_M = 0.30         # drawn pieces smaller than this both ways (marks) never count
NOT_A_PIECE = ("rug", "detail", "mark", "decor", "flue")


OUTDOOR_LABEL_NEAR_M = 3.0      # an outdoor-space label this close to a passage's outside: it leads there


def outdoor_space_at(building: dict, point, level_id) -> bool:
    """Whether ``point`` (just outside a wall) lies on a drawn outdoor space of the level: an outdoor space, platform
    or site area polygon, or within ``OUTDOOR_LABEL_NEAR_M`` of a labelled site area's anchor (a balcony the reading
    has no outline for yet)."""
    from shapely.geometry import Point, Polygon

    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    pt = Point(float(point[0]), float(point[1]))
    for key in ("outdoor_spaces", "platforms", "areas", "terraces"):
        for a in site.get(key) or []:
            if not isinstance(a, dict) or (a.get("level_id") not in (None, level_id)):
                continue
            poly = a.get("polygon")
            if poly and len(poly) >= 3:
                try:
                    if Polygon([tuple(q[:2]) for q in poly]).buffer(0.05).contains(pt):
                        return True
                except Exception:  # noqa: BLE001 - a broken outline: the anchor below
                    pass
            anchor = a.get("anchor")
            if key == "areas" and anchor and a.get("label") and \
                    math.hypot(float(anchor[0]) - pt.x, float(anchor[1]) - pt.y) <= OUTDOOR_LABEL_NEAR_M:
                return True
    return False


def unsure_passage(o: dict) -> bool:
    """A passage the reading is not sure of: a gap of unclassified content, or a door read only from parallel lines
    without a swing arc (``operation`` sliding from geometry, no block name: a window's frame and glass lines draw
    the same)."""
    if o.get("type") == "opening" and str(o.get("type_raw") or "") == "unclassified gap content":
        # 12 Nov 2026 (review B2 FC-01): the rest a drawn door left of its gap (evidence ``rest_of``) is no passage
        return not any(isinstance(e, dict) and e.get("rest_of") for e in o.get("evidence") or [])
    if o.get("type") != "door" or o.get("operation") != "sliding" or o.get("operation_source") != "geometry":
        return False
    notes = " ".join(str(e.get("note") or "") for e in o.get("evidence") or [] if isinstance(e, dict))
    return "block name" not in notes


DOOR_BESIDE_M = 0.45               # 13 Nov 2026: a door this close to a gap (centres, across a wall's thickness) owns it


def _door_beside(building: dict, o: dict) -> bool:
    """A door of the gap's level stands within ``DOOR_BESIDE_M`` of the gap's centre and overlaps it along the wall
    (pure): the gap is a second read of that door's opening (a plaster face beside the structure's)."""
    c = o.get("center")
    wall = next((w for w in building.get("walls") or [] if w.get("id") == o.get("wall_id")), None)
    if not c or wall is None or wall.get("start") == wall.get("end"):
        return False
    (ax, ay), (bx, by) = wall["start"][:2], wall["end"][:2]
    ln = math.hypot(bx - ax, by - ay)
    u = ((bx - ax) / ln, (by - ay) / ln)
    for d in building.get("openings") or []:
        if d is o or d.get("type") != "door" or d.get("level_id") != o.get("level_id") or not d.get("center"):
            continue
        dx, dy = d["center"][0] - c[0], d["center"][1] - c[1]
        along, across = abs(dx * u[0] + dy * u[1]), abs(dx * u[1] - dy * u[0])
        overlap = (float(d.get("width") or 0.0) + float(o.get("width") or 0.0)) / 2.0 - along
        if across <= DOOR_BESIDE_M and overlap > 0.1:
            return True                    # across a wall's thickness and overlapping along it: one opening read twice
    return False


def gaps_behind_furniture(building: dict) -> list[str]:
    """27 Oct 2026 (pod run 224516, real06: the east wall's two 1.55 m windows, tagged "160/160" on the plan, were read
    as doorless gaps 2.1 m high; the architect makes them windows only at the build, so before it every drawn piece in
    front of them "blocked a door" and the drawn 3-seat sofa could not be built): a passage the reading is not sure of
    (``unsure_passage``: a gap of unclassified content, a sliding door read only from parallel lines) in a wall between
    a room and the outside, with drawn
    furniture standing across its approach (``GAP_APPROACH_M`` into the room),
    is no passage when the pieces leave no free stretch of ``GAP_FREE_MIN_M`` across its width: the drawing puts a
    piece there. It is read as a window at the level's usual sill and height
    (``typical_window``, else 0.90 / 1.20 m), ``corrected_by_ai`` by code with the pieces as evidence, the drawn values
    kept. Pure, in place; returns the reasons."""
    from shapely.geometry import Polygon, box as sbox
    from shapely.ops import unary_union

    plan = Plan(building)
    out = []
    pieces = []
    for f in building.get("furniture") or []:
        fp = f.get("footprint") or {}
        if f.get("source") != "from_documents" or f.get("build") is False or f.get("inferred_as") in NOT_A_PIECE \
                or f.get("type") in NOT_A_PIECE or not fp.get("size"):
            continue
        w, d = (float(v) for v in fp["size"][:2])
        if max(w, d) < GAP_PIECE_MIN_M:
            continue
        a = math.radians(float(fp.get("rotation_deg") or 0.0))
        c, sn = math.cos(a), math.sin(a)
        cx, cy = (float(v) for v in fp["center"][:2])
        poly = Polygon([(cx + x * c - y * sn, cy + x * sn + y * c)
                        for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))])
        pieces.append((f, poly))
    for o in building.get("openings") or []:
        if not unsure_passage(o):
            continue
        wall = plan.walls.get(o.get("wall_id"))
        sides = window_sides(plan, o)
        if wall is None or len(sides) != 2 or sum(1 for r in sides if Plan.is_outside(r)) != 1:
            continue
        k = 1 if not Plan.is_outside(sides[0]) else -1
        room = sides[0] if k == 1 else sides[1]
        # 13 Nov 2026 (review BLD-04): never a window in a stair hall's passage, on an inner wall, or where a door
        # stands within a wall's thickness of the gap (the gap is that door's second read)
        if wall.get("exterior") is False or str(room.get("room_type") or "") == "stair" or _door_beside(building, o):
            continue
        a0, u, _ = plan.axis(wall)
        n = (-u[1] * k, u[0] * k)
        t = plan.t_of(wall, o["center"])
        mid = (a0[0] + u[0] * t, a0[1] + u[1] * t)
        probe = (mid[0] - n[0] * (float(wall.get("thickness") or 0.2) / 2.0 + 0.5),
                 mid[1] - n[1] * (float(wall.get("thickness") or 0.2) / 2.0 + 0.5))
        if outdoor_space_at(building, probe, o.get("level_id")):
            continue                      # onto a drawn balcony, terrace or veranda: a passage
        half_w, face = float(o.get("width") or 0.0) / 2.0, float(wall.get("thickness") or 0.2) / 2.0
        corners = [(mid[0] + u[0] * s * half_w + n[0] * dd, mid[1] + u[1] * s * half_w + n[1] * dd)
                   for s, dd in ((-1, face), (1, face), (1, face + GAP_APPROACH_M), (-1, face + GAP_APPROACH_M))]
        zone = Polygon(corners)
        hits = [(f, poly) for f, poly in pieces if f.get("level_id") == o.get("level_id")
                and (f.get("room_id") in (None, room["id"])) and poly.intersects(zone)]
        if not hits or half_w <= 0:
            continue
        # the pieces' stretches along the wall inside the gap's width, merged; the widest free stretch left
        spans = []
        for _f, poly in hits:
            part = poly.intersection(zone)
            xs = [(x - mid[0]) * u[0] + (y - mid[1]) * u[1] for g in getattr(part, "geoms", [part])
                  if not g.is_empty and hasattr(g, "exterior") for x, y in g.exterior.coords]
            if xs:
                spans.append((max(min(xs), -half_w), min(max(xs), half_w)))
        spans.sort()
        free, at, span = 0.0, -half_w, 0.0
        for lo, hi in spans:
            if hi <= at:
                continue
            free = max(free, lo - at)
            span += hi - max(lo, at)
            at = hi
        free = max(free, half_w - at)
        if free >= GAP_FREE_MIN_M:
            continue                      # a walkway is left across it: it may be a passage
        typ = typical_window(plan, o.get("level_id")) or {}
        sill = float(typ.get("sill") or 0.9)
        height = float(typ.get("height") or 1.2)
        _keep_drawn(o, "type", "sill_height", "height", "threshold_z", "swing_side", "operation")
        ids = sorted(f["id"] for f, _p in hits)
        what = "gap" if o.get("type") == "opening" else "sliding door read from its lines (no swing arc)"
        reason = (f"{o['id']} (a {float(o.get('width') or 0):.2f} m {what} in the outer wall of {room['id']}): drawn "
                  f"{', '.join(ids)} stand(s) across its approach ({span:.2f} m of its width, at most {free:.2f} m free), so "
                  f"it is no passage: "
                  f"read as a window, sill {sill:.2f} m, height {height:.2f} m (the floor's windows)")
        o["type"], o["sill_height"], o["height"] = "window", round(sill, 3), round(height, 3)
        for key in ("threshold_z", "swing_side", "operation", "operation_source"):
            o.pop(key, None)
        o["corrected_by_ai"] = {"by": "code", "rule": "gap_behind_furniture", "reason": reason, "pieces": ids}
        drop_entrance(building, o["id"], "code gap_behind_furniture")          # 28 Oct 2026
        ev = o.setdefault("evidence", [])
        if isinstance(ev, list):
            ev.append({"file": "building.json", "method": "inferred", "confidence": 0.7,
                       "rule": "gap_behind_furniture", "text": reason})
        out.append(reason)
        out.extend(_same_on_typical_floors(building, o, reason))
    return out


TYPICAL_SAME_M = 0.01           # the same drawn opening on the floors one typical plan draws: centres this close


def _same_on_typical_floors(building: dict, o: dict, reason: str) -> list[str]:
    """4 Nov 2026 (real10, user: "Why there is not window here": the master bedroom's drawn 1.50 m window was read as a
    window on L0 only, where the plan's furniture stands in front of it; on L1-L6, drawn by the same NORMAL KAT plan,
    it stayed an untyped gap, and the architect added a window the drawing does not have): the floors one plan draws
    are the same; the same opening on each of them (same plan region, same centre and width) is typed the same way."""
    region = {lv["id"]: lv.get("region_id") for lv in building.get("levels") or []}
    own = region.get(o.get("level_id"))
    if not own:
        return []
    out = []
    for q in building.get("openings") or []:
        if q is o or q.get("level_id") == o.get("level_id") or region.get(q.get("level_id")) != own:
            continue
        if not unsure_passage(q) or abs(float(q.get("width") or 0) - float(o.get("width") or 0)) > TYPICAL_SAME_M:
            continue
        if math.dist(q.get("center") or (1e9, 1e9), o["center"]) > TYPICAL_SAME_M:
            continue
        _keep_drawn(q, "type", "sill_height", "height", "threshold_z", "swing_side", "operation")
        why = (f"{q['id']}: the same drawn gap as {o['id']} on the plan both floors are drawn by ({own}): read as "
               f"{o['id']} is ({reason})")
        q["type"], q["sill_height"], q["height"] = o["type"], o["sill_height"], o["height"]
        for key in ("threshold_z", "swing_side", "operation", "operation_source"):
            q.pop(key, None)
        q["corrected_by_ai"] = {"by": "code", "rule": "gap_behind_furniture", "reason": why, "same_as": o["id"]}
        drop_entrance(building, q["id"], "code gap_behind_furniture")
        ev = q.setdefault("evidence", [])
        if isinstance(ev, list):
            ev.append({"file": "building.json", "method": "inferred", "confidence": 0.7,
                       "rule": "gap_behind_furniture", "text": why})
        out.append(why)
    return out


def drawn_anchor_against(plan: Plan, room: dict, room_type: str) -> Optional[dict]:
    """The drawn piece (``from_documents``, built) that names the room's own type (``architect.ANCHORS``: a bed in a
    bedroom, a sofa in a living room, a toilet in a bathroom, a counter in a kitchen) and that ``room_type`` has no
    place for (pure; 31 Oct 2026), else None. Why: real06 run 20261030-224530-full: the AI's answers to C1 ("cannot
    be reached ... is it a shaft?") retyped three bedrooms and two bathrooms of L1, each with its drawn bed or toilet,
    to storage rooms while their reason said "reachable and not a shaft"; the build lost their accent walls and
    feature panels. The drawn pieces are source data: they say what the room is."""
    from wenart.blender import architect as AR      # lazy: architect imports this module

    own = AR.ANCHORS.get(str(room.get("room_type") or ""))
    if not own or set(own) & set(AR.ANCHORS.get(room_type) or ()):
        return None
    return next((f for f in plan.b.get("furniture") or [] if f.get("room_id") == room.get("id")
                 and f.get("type") in own and f.get("source") in (None, "from_documents")
                 and f.get("build", True) is not False), None)


def act_retype(plan: Plan, key: str, ans: dict, room_id: str, room_type: str):
    r = plan.room.get(room_id)
    if r is None or room_type not in ROOM_TYPES:
        return False, f"cannot retype {room_id} to {room_type!r}"
    piece = drawn_anchor_against(plan, r, room_type) if ans.get("by", "user") != "user" else None
    if piece is not None and r.get("room_type") != room_type:
        # 31 Oct 2026: an answer that is not the user's never retypes a room away from its drawn anchor piece
        return False, (f"{room_id} holds the drawn {piece.get('type')} {piece.get('id')}: its drawn pieces say it is a "
                       f"{r.get('room_type')}, not a {room_type}")
    if r.get("room_type") != room_type:
        keep_drawn(r, "type", r.get("room_type"))
        r["room_type"] = room_type
        r["adjusted_by_ai"] = {"by": "architect", "answer_key": key, "answer_by": ans.get("by", "user"),
                               "answer": ans.get("answer"), "reason": f"the answer to {key}: a {room_type}"}
    return True, f"{room_id} is a {room_type}"


def _piece(plan: Plan, piece_id: str) -> Optional[dict]:
    return next((f for f in plan.b.get("furniture") or [] if f.get("id") == piece_id), None)


def act_stair_winders(plan: Plan, key: str, ans: dict, piece_id: str, count="auto"):
    """A U stair's half landing as winders (``count`` "auto": as many as comfortable risers need; 0: as drawn)."""
    f = _piece(plan, piece_id)
    if f is None or not ST.is_stair(f):
        return False, f"no stair {piece_id}"
    data = f.get("stair") if isinstance(f.get("stair"), dict) else (f.get("details") or {}).get("stair")
    if not isinstance(data, dict):
        return False, f"{piece_id} has no stair record"
    data["winders"] = count if str(count) == "auto" else int(count)
    _mark(f, "adjusted_by_ai", key, ans, f"the answer to {key}: winders {count}")
    return True, f"{piece_id}: winders {count}"


def _space(plan: Plan, space_id: str) -> Optional[dict]:
    site = plan.b.get("site") if isinstance(plan.b.get("site"), dict) else {}
    return next((s for s in site.get("outdoor_spaces") or [] if s.get("id") == space_id or
                 s.get("area_id") == space_id), None)


def guard_segments(value) -> list[list[list[float]]]:
    """The edges of a ``guard_edge`` answer (pure): one edge ``[[x0, y0], [x1, y1]]`` or a list of them; [] when
    none is valid."""
    if not isinstance(value, (list, tuple)) or not value:
        return []
    edges = [value] if isinstance(value[0], (list, tuple)) and value[0] and \
        isinstance(value[0][0], (int, float)) else value
    out = []
    for e in edges:
        try:
            (x0, y0), (x1, y1) = [(float(p[0]), float(p[1])) for p in e]
        except (TypeError, ValueError, IndexError):
            continue
        if math.hypot(x1 - x0, y1 - y0) > 1e-3:
            out.append([[round(x0, 4), round(y0, 4)], [round(x1, 4), round(y1, 4)]])
    return out


def act_guard_edge(plan: Plan, key: str, ans: dict, space_id: str, edges):
    """27 Oct 2026 (Argus M10 O2 / O5): a guard on open edges of an outdoor space: each edge's two ends join the
    space's ``guard_edges`` (``site.platforms`` puts a railing on every platform edge on one of them, after the edges
    are split)."""
    sp = _space(plan, space_id)
    if sp is None:
        return False, f"no outdoor space {space_id}"
    segs = guard_segments(edges)
    if not segs:
        return False, f"no edge given for {space_id} (params.edges [[[x0, y0], [x1, y1]], ...])"
    guards = sp.setdefault("guard_edges", [])
    guards += [g for g in segs if g not in guards]
    _mark(sp, "adjusted_by_ai", key, ans, f"the answer to {key}: a guard on {len(segs)} edge(s)")
    return True, f"{sp['id']}: a guard on " + "; ".join(f"the edge from {g[0]} to {g[1]}" for g in segs)


def act_cover_space(plan: Plan, key: str, ans: dict, space_id: str):
    """27 Oct 2026 (Argus M10 O4): a covered kind left open gets a light roof over the part nothing above covers
    (``outdoor.roof_plan`` with cover ``roof``, the levels' outlines from the slabs) and its posts again."""
    from wenart.levels import outdoor as OD

    sp = _space(plan, space_id)
    if sp is None:
        return False, f"no outdoor space {space_id}"
    spaces = (plan.b.get("site") or {}).get("outdoor_spaces") or []
    outlines = {s.get("above_level_id"): s.get("outline") for s in plan.b.get("slabs") or []
                if s.get("above_level_id") and len(s.get("outline") or []) >= 3}
    was = sp.get("cover")
    sp["cover"] = "roof" if was not in ("roof", "glass", "pergola", "building") else was
    roof = OD.roof_plan(sp, spaces, list(plan.levels.values()), outlines, plan.b, [])
    if roof is None:
        sp["cover"] = was
        return False, f"{sp['id']}: nothing left to cover (the floors and spaces above cover it)"
    sp["roof"] = roof
    OD.assign_posts(spaces, lambda x, y: float(sp.get("z") or 0.0))
    _mark(sp, "adjusted_by_ai", key, ans, f"the answer to {key}: a light roof over {roof.get('area_m2')} m2")
    return True, f"{sp['id']}: a light roof over {roof.get('area_m2')} m2 ({roof.get('reason')})"


def act_stair_run(plan: Plan, key: str, ans: dict, piece_id: str, count="auto"):
    """A straight stair's run longer at its foot (27 Oct 2026; ``count`` "auto": as many treads as comfortable risers
    need where the floor there is free, ``stair_access.run_extension``; 0: as drawn)."""
    from wenart.blender import architect_details as AD
    from wenart.blender import parametric as P
    from wenart.blender import shell
    from wenart.blender import stair_access as SA
    f = _piece(plan, piece_id)
    if f is None or not ST.is_stair(f):
        return False, f"no stair {piece_id}"
    data = f.get("stair") if isinstance(f.get("stair"), dict) else None
    if not isinstance(data, dict):
        return False, f"{piece_id} has no stair record"
    if str(count) != "auto":
        data["extra_treads"] = int(count)
        _mark(f, "adjusted_by_ai", key, ans, f"the answer to {key}: {int(count)} tread(s) added at its foot")
        return True, f"{piece_id}: {int(count)} tread(s) added at its foot"
    level = plan.levels.get(f.get("level_id"))
    item = next((x for x in (shell.plan_stairs(plan.b, level) if level is not None else [])
                 if x["piece"].get("id") == piece_id and x.get("plan")), None)
    if item is None:
        return False, f"{piece_id} cannot be planned"
    try:
        n, why = SA.run_extension(plan.b, f, item["plan"], P.STAIR_WINDER_TARGET_RISER, AD.STAIR["riser"][1])
    except Exception as exc:  # noqa: BLE001 - shapely's errors too: refused with the reason
        return False, f"stair_run failed: {type(exc).__name__}: {exc}"
    if not n:
        return False, f"{piece_id}: {why}"
    data["extra_treads"] = n
    _mark(f, "adjusted_by_ai", key, ans, f"the answer to {key}: {why}")
    return True, f"{piece_id}: {why}"


def act_flip_stair(plan: Plan, key: str, ans: dict, piece_id: str):
    """The other reading of a stair whose rise direction is assumed (27 Oct 2026; ``stair_access.flip``: the direction
    turned round, the half landing at the other end with the flights climbed in the other order, the first that leads
    into both floors; its floor opening derived again, never over the arrival). Refused when the direction is drawn
    (an arrow, a break line, riser text or the plan of the level above) or no other reading leads in."""
    from wenart.blender import stair_access as SA
    f = _piece(plan, piece_id)
    if f is None or not ST.is_stair(f):
        return False, f"no stair {piece_id}"
    try:
        ok, text = SA.flip(plan.b, f, why=f"the answer to {key}")
    except Exception as exc:  # noqa: BLE001 - shapely's errors too: the answer is refused with the reason
        return False, f"flip_stair failed: {type(exc).__name__}: {exc}"
    if ok:
        _mark(f, "adjusted_by_ai", key, ans, text)
    return ok, text


def act_remove_piece(plan: Plan, key: str, ans: dict, piece_id: str, why: str = ""):
    """The piece is not built (an answer: it does not belong where it stands; 25 Oct 2026). ``why`` (27 Nov 2026,
    R17 a: a misread duplicate counter) is logged with the piece's own evidence."""
    f = _piece(plan, piece_id)
    if f is None:
        return False, f"no piece {piece_id}"
    f["build"] = False
    f["not_built_reason"] = f"the answer to {key}: not built" + (f" ({why})" if why else "")
    _mark(f, "adjusted_by_ai", key, ans, f"the answer to {key}: the piece is not built" + (f": {why}" if why else ""))
    return True, f"{piece_id} is not built" + (f": {why}" if why else "")


def act_retype_piece(plan: Plan, key: str, ans: dict, piece_id: str, ftype: str):
    """The piece is another furniture type (the fit gives it a model of that type on the next fit)."""
    f = _piece(plan, piece_id)
    if f is None or not ftype:
        return False, f"cannot retype {piece_id} to {ftype!r}"
    if f.get("type") != ftype:
        keep_drawn(f, "type", f.get("type"), fill_silent=True)
        f["type"] = ftype
        _mark(f, "adjusted_by_ai", key, ans, f"the answer to {key}: a {ftype}")
    return True, f"{piece_id} is a {ftype}"


def act_widen_door(plan: Plan, key: str, ans: dict, door_id: str, room_id: Optional[str] = None):
    o = plan.openings.get(door_id)
    w = plan.walls.get((o or {}).get("wall_id"))
    if o is None or w is None:
        return False, f"no door {door_id} on a wall"
    if o.get("type") not in ("door", "opening"):
        # 28 Oct 2026 (real06: D1 widened d_L0_003, read as a window behind the counter, to 0.80 m)
        return True, f"{door_id} is a {o.get('type')} now: no door to widen"
    want = WC_DOOR_MIN_W if room_id and str(plan.room.get(room_id, {}).get("room_type")) in ("wc", "toilet") \
        else DOOR_MIN_W
    width = float(o.get("width") or 0.0)
    if width >= want:
        return True, f"{door_id} is {width:.2f} m wide"
    t = plan.t_of(w, o["center"])
    _a, _u, length = plan.axis(w)
    lo, hi = 0.1, length - 0.1
    for s0, s1 in plan.spans_on(w, skip=(door_id,)):
        if s1 <= t:
            lo = max(lo, s1 + 0.1)
        elif s0 >= t:
            hi = min(hi, s0 - 0.1)
    if hi - lo < want:
        return False, f"{door_id}: only {hi - lo:.2f} m of wall around it"
    too_wide = door_too_wide(plan, o, want)          # 26 Nov 2026 (R19): never wider than the room's side
    if too_wide:
        return False, f"{door_id}: {too_wide}"
    nt = min(max(t, lo + want / 2.0), hi - want / 2.0)
    _keep_drawn(o, "width", "center")
    x, y = plan.at_t(w, nt)
    o["width"], o["center"] = want, [round(x, 4), round(y, 4)]
    _mark(o, "adjusted_by_ai", key, ans, f"widened from {width:.2f} to {want:.2f} m")
    return True, f"{door_id} {width:.2f} -> {want:.2f} m wide"


def act_raise_sill(plan: Plan, key: str, ans: dict, window_id: str):
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    sill = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
    h = float(o.get("height") if o.get("height") is not None else 1.2)
    if sill >= SAFE_SILL_M:
        return True, f"{window_id}: sill {sill:.2f} m"
    head = sill + h
    if head - SAFE_SILL_M < MIN_WINDOW_H:
        return False, f"{window_id}: a sill at {SAFE_SILL_M:.2f} m leaves less than {MIN_WINDOW_H:.2f} m of window"
    _keep_drawn(o, "sill_height", "height")
    o["sill_height"], o["height"] = SAFE_SILL_M, round(head - SAFE_SILL_M, 3)
    _mark(o, "adjusted_by_ai", key, ans, f"sill raised from {sill:.2f} to {SAFE_SILL_M:.2f} m (head kept)")
    return True, f"{window_id}: sill {sill:.2f} -> {SAFE_SILL_M:.2f} m"


def _two_rooms(plan: Plan, o: dict) -> Optional[list]:
    """The two rooms an opening joins, or None when one side is outside (or the sides are unknown)."""
    sides = window_sides(plan, o)
    if len(sides) != 2 or any(r is None or Plan.is_outside(r) for r in sides):
        return None
    return sides


def act_interior_glazing(plan: Plan, key: str, ans: dict, window_id: str):
    """26 Oct 2026 (user: "let it take decisions more"): a window between two dry rooms is kept on purpose, a
    borrowed-light window with clear glass (``interior_glazing``); a window into a wet room needs ``high_window``."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    rooms = _two_rooms(plan, o)
    if rooms is None:
        return False, f"{window_id} does not stand between two rooms"
    wet = [r["id"] for r in rooms if str(r.get("room_type") or "").lower() in WET_ROOMS]
    if wet:
        return False, f"{window_id} looks into the wet room {wet[0]}: it needs privacy (a high window)"
    o["interior_glazing"] = {"kind": "clear", "rooms": [r["id"] for r in rooms]}
    _mark(o, "adjusted_by_ai", key, ans, f"a borrowed-light window between {rooms[0]['id']} and {rooms[1]['id']} "
                                         f"on purpose (clear glass, kept where drawn)")
    return True, f"{window_id}: a borrowed-light window between {rooms[0]['id']} and {rooms[1]['id']}"


def act_close_window(plan: Plan, key: str, ans: dict, window_id: str):
    """29 Oct 2026: an inner window that makes no sense is not built: the wall stays solid. The window goes to
    ``openings_closed`` with the drawn values and the reason (``corrected_by_ai``), never silently."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    rooms = _two_rooms(plan, o)
    if rooms is None:
        return False, f"{window_id} does not stand between two rooms (an outer window is never closed)"
    rec = copy.deepcopy(o)
    _mark(rec, "corrected_by_ai", key, ans, f"the window between {rooms[0]['id']} and {rooms[1]['id']} is closed: "
          f"the wall stays solid")
    plan.b["openings"] = [x for x in plan.b.get("openings") or [] if x["id"] != window_id]
    plan.openings.pop(window_id, None)
    plan.b.setdefault("openings_closed", []).append(rec)
    return True, f"{window_id} closed (the wall between {rooms[0]['id']} and {rooms[1]['id']} stays solid)"


def act_stair_window(plan: Plan, key: str, ans: dict, window_id: str, sill: float, height: float, why: str = ""):
    """29 Oct 2026 (W6): the window is set to the stair in front of it: ``sill`` and ``height`` over its floor (the
    drawn values kept, ``adjusted_by_ai``); refused when it would not fit under its head limit."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    sill, height = float(sill), float(height)
    if height < MIN_WINDOW_H - 1e-6 or sill + height > plan.top(o) + 1e-6 or sill < 0.0:
        return False, f"{window_id}: sill {sill:.2f} m and {height:.2f} m of glass do not fit under {plan.top(o):.2f} m"
    old = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
    _keep_drawn(o, "sill_height", "height")
    o["sill_height"], o["height"] = round(sill, 3), round(height, 3)
    _mark(o, "adjusted_by_ai", key, ans, f"set to the stair in front of it: sill {old:.2f} -> {sill:.2f} m, "
                                         f"{height:.2f} m of glass" + (f" ({why})" if why else ""))
    return True, f"{window_id}: sill {old:.2f} -> {sill:.2f} m, height {height:.2f} m (the stair)"


def act_close_stair_window(plan: Plan, key: str, ans: dict, window_id: str, why: str = ""):
    """29 Oct 2026 (W6): a window the stair cuts across (a landing over its sill) that cannot rise over it is not
    built; it goes to ``openings_closed`` with the drawn values and the reason (``corrected_by_ai``)."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    rec = copy.deepcopy(o)
    _mark(rec, "corrected_by_ai", key, ans, f"the stair cuts across the window: the wall stays solid"
                                            + (f" ({why})" if why else ""))
    plan.b["openings"] = [x for x in plan.b.get("openings") or [] if x["id"] != window_id]
    plan.openings.pop(window_id, None)
    plan.b.setdefault("openings_closed", []).append(rec)
    return True, f"{window_id} closed (the stair cuts across it)"


def act_high_window(plan: Plan, key: str, ans: dict, window_id: str):
    """26 Oct 2026: a window between a room and a wet room becomes a high borrowed-light window: its sill at
    ``HIGH_SILL_M`` (the head kept, at least ``MIN_HIGH_WINDOW_H`` of glass), so nobody looks into the bathroom."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    rooms = _two_rooms(plan, o)
    if rooms is None:
        return False, f"{window_id} does not stand between two rooms"
    sill = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
    head = min(sill + float(o.get("height") if o.get("height") is not None else 1.2), plan.top(o))
    if head - max(sill, HIGH_SILL_M) < MIN_HIGH_WINDOW_H:
        return False, (f"{window_id}: a sill at {HIGH_SILL_M:.2f} m under its {head:.2f} m head leaves less than "
                       f"{MIN_HIGH_WINDOW_H:.2f} m of window")
    if sill < HIGH_SILL_M:
        _keep_drawn(o, "sill_height", "height")
        o["sill_height"], o["height"] = HIGH_SILL_M, round(head - HIGH_SILL_M, 3)
    o["interior_glazing"] = {"kind": "high", "rooms": [r["id"] for r in rooms]}
    _mark(o, "adjusted_by_ai", key, ans, f"a high borrowed-light window between {rooms[0]['id']} and {rooms[1]['id']}: "
                                         f"sill {sill:.2f} -> {max(sill, HIGH_SILL_M):.2f} m (privacy), head kept")
    return True, f"{window_id}: a high window, sill {sill:.2f} -> {max(sill, HIGH_SILL_M):.2f} m"


def act_pass_through(plan: Plan, key: str, ans: dict, door_id: str):
    """26 Oct 2026: a doorway between two rooms that a drawn counter fills is a serving window over the counter: the
    door or gap becomes a window (same wall, centre and width, its head kept) with its sill at ``PASS_SILL_M``; the
    drawn values stay (``drawn_type`` ...), ``corrected_by_ai``. 27 Oct 2026 (user: "Not every opening inside the house
    requires a door or a window"): it is an open hatch, the build gives it no glass and no frame
    (``door_spacing.open_hatch``)."""
    o = plan.openings.get(door_id)
    if o is None or o.get("type") not in ("door", "opening"):
        return False, f"no door or gap {door_id}"
    rooms = _two_rooms(plan, o)
    if rooms is None:
        return False, f"{door_id} does not join two rooms"
    base = float(o.get("sill_height") or 0.0)
    head = min(base + float(o.get("height") if o.get("height") is not None else 2.1), plan.top(o))
    if head - PASS_SILL_M < MIN_WINDOW_H:
        return False, f"{door_id}: a sill at {PASS_SILL_M:.2f} m leaves less than {MIN_WINDOW_H:.2f} m of opening"
    _keep_drawn(o, "type", "sill_height", "height")
    o["type"] = "window"
    o["sill_height"], o["height"] = PASS_SILL_M, round(head - PASS_SILL_M, 3)
    o["interior_glazing"] = {"kind": "pass_through", "rooms": [r["id"] for r in rooms]}
    for k in ("swing_side", "operation", "threshold_z"):
        o.pop(k, None)
    _mark(o, "corrected_by_ai", key, ans, f"a serving window over the drawn counter between {rooms[0]['id']} and "
                                          f"{rooms[1]['id']}: sill {PASS_SILL_M:.2f} m, head {head:.2f} m")
    return True, f"{door_id}: a serving window over the counter, sill {PASS_SILL_M:.2f} m"


def act_door_to_window(plan: Plan, key: str, ans: dict, door_id: str):
    """An outside door or a bare gap with nothing outside it (a drop, no balcony, terrace or steps) becomes a window
    (26 Oct 2026, user on real06's upper floor: "are the people going to jump off from it?"): same wall, centre and
    width, its head kept, its sill at the floor's usual window sill (the median of the level's outside windows, else
    ``SAFE_SILL_M``). The drawn values stay (``drawn_type``, ``drawn_sill_height``, ...), ``corrected_by_ai``; the
    door's entrance record leaves the site (no steps, canopy or lights for a window)."""
    o = plan.openings.get(door_id)
    if o is None or o.get("type") not in ("door", "opening"):
        return False, f"no door or gap {door_id}"
    rooms = _two_rooms(plan, o)
    if rooms is not None:
        # 27 Oct 2026 (user: "Not every opening inside the house requires a door or a window"): a door or a passage
        # between two rooms of the house is never made a window (a doorway a drawn counter fills: ``pass_through``)
        return False, (f"{door_id} joins {rooms[0]['id']} and {rooms[1]['id']} inside the house: a door or passage "
                       f"between two rooms is never made a window")
    typ = typical_window(plan, o.get("level_id"))
    sill = float(typ["sill"]) if typ and 0.6 <= float(typ["sill"]) <= 1.2 else SAFE_SILL_M
    base = float(o.get("sill_height") or 0.0)
    head = min(base + float(o.get("height") if o.get("height") is not None else 2.1), plan.top(o))
    if head - sill < MIN_WINDOW_H:
        sill = max(0.6, head - MIN_WINDOW_H)
    if head - sill < MIN_WINDOW_H - 1e-6:
        return False, f"{door_id}: {head:.2f} m of wall under the ceiling leaves no window"
    was = o.get("type")
    _keep_drawn(o, "type", "sill_height", "height", "threshold_z", "operation", "swing_side")
    o["type"], o["sill_height"], o["height"] = "window", round(sill, 3), round(head - sill, 3)
    for k in ("threshold_z", "operation", "operation_source", "swing_side"):
        o.pop(k, None)
    reason = (f"{door_id} ({was}, {float(o.get('width') or 0):.2f} m) opens onto nothing outside: read as a window, "
              f"sill {sill:.2f} m, head {head:.2f} m (the floor's windows)")
    _mark(o, "corrected_by_ai", key, ans, reason)
    drop_entrance(plan.b, door_id, f"architect {key}")
    return True, reason


def drop_entrance(building: dict, door_id: str, by: str) -> int:
    """A door that is no door any more loses its site entrance (its steps, path and canopy; mutated): the records go
    to ``site.entrances_removed`` with ``removed_by``. Returns how many were removed (28 Oct 2026: shared by every
    door-to-window change; the furniture rule ``gaps_behind_furniture`` left the entrance standing)."""
    site = building.get("site") if isinstance(building.get("site"), dict) else None
    if site is None or not isinstance(site.get("entrances"), list):
        return 0
    gone = [e for e in site["entrances"] if isinstance(e, dict) and e.get("door_id") == door_id]
    if gone:
        site["entrances"] = [e for e in site["entrances"] if e not in gone]
        site.setdefault("entrances_removed", []).extend(dict(e, removed_by=by) for e in gone)
    return len(gone)


def gap_covered(plan: Plan, o: dict, _seen: frozenset = frozenset()) -> Optional[dict]:
    """Round G2 (G2-5; real10's check pod, model review M12: gaps of one wall made doors by the O2 default and by the
    AI's gap_to_door over each other and over a drawn door): ``{"id", "overlap_m", "reason"}`` when another opening of
    the gap's wall line covers its stretch (``door_spacing.covering``) and is the one to keep: any door (drawn, or one a
    decision made), any drawn window, or a gap drawn at least as strongly (``door_spacing.strength``: its evidence's
    confidence, then its width, then its id); else None (the gap may become a door; the weaker gap beside it is then
    covered by a door and refused when its own decision comes). G2 re-review (probe G2-5: gap A, a stronger gap B over
    it, a drawn window W over B only: decided B then A, A became a door; decided A then B, A's stretch kept no door): a
    gap covers only when it survives itself (the chain resolved: a gap another opening covers holds nothing), so the
    answer never depends on the order the decisions come in."""
    from wenart.blender import door_spacing as DS
    mine = DS.strength(o)
    seen = _seen | {str(o.get("id"))}

    def rank(p) -> int:                  # drawn before decided, a door before a window, any of them before a gap
        if p.get("type") == "door":
            return 0 if DS.drawn_kind(p) == "door" else 2
        if p.get("type") == "window":
            return 1 if DS.drawn_kind(p) == "window" and not p.get("type_inferred") else 3
        return 4
    for p, ov in sorted(DS.covering(plan.b, o, plan.walls),
                        key=lambda x: (-round(x[1], 3), rank(x[0]), str(x[0].get("id")))):
        if p.get("merged_into") or str(p.get("id")) in seen:
            continue                                     # G2 review: an opening merged into another holds nothing
        if p.get("type") == "door":
            what = "the drawn door" if DS.drawn_kind(p) == "door" else "the door a decision made"
        elif p.get("type") == "window":
            # G2 review: a window typed from a gap (the facade rule, a decision) is inferred, not drawn
            what = "the drawn window" if DS.drawn_kind(p) == "window" and not p.get("type_inferred") \
                else "the window inferred there"
        elif (DS.strength(p), str(o.get("id"))) >= (mine, str(p.get("id"))):
            if p.get("type") == "opening" and gap_covered(plan, p, seen) is not None:
                continue                                 # that gap goes to another opening itself: it holds nothing
            what = "the gap drawn as strongly or more"
        else:
            continue
        return {"id": p.get("id"), "overlap_m": ov,
                "reason": (f"{ov:.2f} m of its stretch is already held by {what} {p.get('id')} of the same wall: no door "
                           f"over it, merged into {p.get('id')} (rule G2-5)")}
    return None


def act_gap_to_door(plan: Plan, key: str, ans: dict, door_id: str):
    """A bare gap in an outer wall at its floor onto the ground or a terrace: a glazed door (sliding from 1.40 m
    wide) the reading did not see (26 Oct 2026); the drawn type stays (``drawn_type``), ``corrected_by_ai``."""
    o = plan.openings.get(door_id)
    if o is None or o.get("type") != "opening" or o.get("virtual") or o.get("wall_id") not in plan.walls:
        return False, f"no gap {door_id} in a wall"
    width = float(o.get("width") or 0.0)
    merged = gap_covered(plan, o)
    if merged is not None:
        # Round G2 (G2-5): never a door over a stretch another opening of the wall holds; the gap is logged as merged
        # (G2 review: ``merged_into`` is the id kept, as every other merge writes it; the overlap and the reason beside)
        o["merged_into"] = merged["id"]
        o["merged_detail"] = {"overlap_m": merged["overlap_m"], "reason": merged["reason"], "rule": "G2-5"}
        return False, f"{door_id}: {merged['reason']}"
    rooms = _two_rooms(plan, o)
    if rooms is not None:
        # 27 Oct 2026 (user: "Not every opening inside the house requires a door or a window"; real06: the AI made the
        # 2.00 m passage between the two upper halls a glazed door with a guard): a gap inside the house, drawn with no
        # leaf and no swing arc, stays an open passage; it gets a door only where a room needs privacy (a bathroom, a
        # WC, a bedroom: ``door_spacing.PRIVACY_ROOMS``), one solid leaf (D5 decides a pair when it is wide), never
        # glass, and never a frame against another door
        from wenart.blender import door_spacing as DS
        private = [r["id"] for r in rooms if DS.needs_privacy(r)]
        if not private:
            return False, (f"{door_id}: an open passage between {rooms[0]['id']} and {rooms[1]['id']} (no leaf or "
                           f"swing drawn, neither room needs privacy): it stays open")
        before = copy.deepcopy(o)
        _keep_drawn(o, "type", "operation")
        o["type"], o["operation"], o["operation_source"] = "door", "swing", "architect"
        o.pop("glazed", None)
        o["privacy_door"] = {"rooms": private, "unclear_gap": DS.unclear_gap(o)}
        reason = (f"{door_id}: a {width:.2f} m gap into {', '.join(private)} with no leaf drawn"
                  + (" (unclear lines in it)" if DS.unclear_gap(o) else "") + ": a door for its privacy (one solid "
                  "swing leaf)")
        _mark(o, "corrected_by_ai", key, ans, reason)
        clash = [r for r in DS.conflicts(plan.b, ids={door_id})[0] if r["kind"] in ("overlap", "frames")]
        if clash:
            o.clear()
            o.update(before)
            return False, f"{door_id} as a door: {clash[0]['message']}"
        return True, reason
    _keep_drawn(o, "type", "operation")
    o["type"], o["operation"], o["glazed"] = "door", "sliding" if width >= 1.4 else "swing", True
    o["operation_source"] = "architect"
    reason = f"{door_id}: a bare {width:.2f} m gap in the facade at its floor: a glazed {o['operation']} door"
    _mark(o, "corrected_by_ai", key, ans, reason)
    return True, reason


def act_window_to_door(plan: Plan, key: str, ans: dict, window_id: str):
    """A window between two rooms, one of which no door reaches (a dressing room, an en-suite shower): it is that
    room's door (26 Oct 2026), at least ``WC_DOOR_MIN_W`` wide where the wall allows, 2.10 m high, on the floor
    of its rooms; the drawn values stay, ``corrected_by_ai``."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    sides = window_sides(plan, o)
    if len(sides) != 2 or any(r is None or Plan.is_outside(r) for r in sides):
        return False, f"{window_id} is not between two rooms"
    # 26 Nov 2026 (R19): a door is never wider than the side of a room it opens into (real17: a 0.80 m door into a
    # 0.50 x 0.50 m air shaft)
    too_wide = door_too_wide(plan, o, max(float(o.get("width") or 0.0), WC_DOOR_MIN_W))
    if too_wide:
        return False, f"{window_id}: {too_wide}"
    # 27 Oct 2026 (user on real06: "doors next to each other not making sense": the AI made the windows on both sides
    # of the door between a shower room and a dressing room doors, three doors side by side): a window is the door of
    # a room no door reaches, never a second door of two rooms a door or doorway joins already, and never a door whose
    # frame touches another door (``door_spacing``: two frames of wall between two doors)
    from wenart.blender import door_spacing as DS
    joined = DS.joined_by(plan.b, [r["id"] for r in sides], skip=(window_id,))
    if joined:
        return False, (f"{window_id}: {sides[0]['id']} and {sides[1]['id']} are joined by {', '.join(joined)} already: "
                       f"a window beside their door stays a window")
    before = copy.deepcopy(o)
    _keep_drawn(o, "type", "sill_height", "height")
    floors = [z for z in (room_floor(plan, r) for r in sides) if z is not None]
    o["type"], o["sill_height"], o["height"], o["operation"] = "door", None, 2.1, "swing"
    o["threshold_z"] = round(max(floors), 4) if floors else None
    reason = f"{window_id} between {sides[0]['id']} and {sides[1]['id']}: the door of the room no door reached"
    _mark(o, "corrected_by_ai", key, ans, reason)
    if float(o.get("width") or 0.0) < WC_DOOR_MIN_W:
        act_widen_door(plan, key, ans, window_id, sides[0]["id"])
    clash = [r for r in DS.conflicts(plan.b, ids={window_id})[0] if r["kind"] in ("overlap", "frames")]
    if clash:
        o.clear()
        o.update(before)
        return False, f"{window_id} as a door: {clash[0]['message']}"
    return True, reason


PASSAGE_HEAD_M = 2.10           # a passage read again from a window: its head at least this high (under the ceiling)
PASSAGE_MIN_W = 0.60            # ... and a window this wide or wider (a narrower one is no way through)


def act_window_to_passage(plan: Plan, key: str, ans: dict, window_id: str):
    """27 Nov 2026 (audit rule R17 c; real06: the 1.00 m passage between the master bedroom and the dressing room, drawn
    with two dotted lintel lines, was read as a window and W2 moved it to the facade, sealing the dressing room and the
    shower room): a window between two rooms with no window evidence (``window_evidence``) is the doorless passage the
    drawing shows: an opening at the floor of its rooms, its head kept (at least ``PASSAGE_HEAD_M`` under the ceiling);
    the drawn values stay, ``corrected_by_ai``. A window with window evidence stays a window."""
    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    sides = window_sides(plan, o)
    if len(sides) != 2 or any(r is None or Plan.is_outside(r) for r in sides) or sides[0]["id"] == sides[1]["id"]:
        return False, f"{window_id} is not between two rooms"
    ev = window_evidence(o)
    if ev:
        return False, f"{window_id} is drawn as a window ({ev}): it stays a window"
    if float(o.get("width") or 0.0) + 1e-6 < PASSAGE_MIN_W:
        return False, f"{window_id} ({float(o.get('width') or 0.0):.2f} m) is too narrow for a passage"
    base = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
    head = min(max(base + float(o.get("height") if o.get("height") is not None else 1.2), PASSAGE_HEAD_M), plan.top(o))
    _keep_drawn(o, "type", "sill_height", "height")
    floors = [z for z in (room_floor(plan, r) for r in sides) if z is not None]
    o["type"], o["sill_height"], o["height"] = "opening", 0.0, round(head, 3)
    o["threshold_z"] = round(max(floors), 4) if floors else None
    o.pop("interior_glazing", None)
    reason = (f"{window_id} between {sides[0]['id']} and {sides[1]['id']} has no window evidence (no window layer, "
              f"block or size tag): a doorless passage at the floor, head {head:.2f} m")
    _mark(o, "corrected_by_ai", key, ans, reason)
    return True, reason


def act_merge_openings(plan: Plan, key: str, ans: dict, opening_id: str, other_id: str):
    """Two openings over each other on one wall (one read twice): the first takes both spans, the second is not
    built (``drawn_*`` kept on both; 26 Oct 2026)."""
    o, p = plan.openings.get(opening_id), plan.openings.get(other_id)
    w = plan.walls.get((o or {}).get("wall_id"))
    if o is None or p is None or w is None or p.get("wall_id") != o.get("wall_id"):
        return False, f"{opening_id} and {other_id} are not on one wall"
    ends = []
    for x in (o, p):
        t, h = plan.t_of(w, x["center"]), float(x.get("width") or 0.0) / 2.0
        ends += [t - h, t + h]
    t0, t1 = min(ends), max(ends)
    _keep_drawn(o, "width", "center")
    x, y = plan.at_t(w, (t0 + t1) / 2.0)
    o["width"], o["center"] = round(t1 - t0, 3), [round(x, 4), round(y, 4)]
    _mark(o, "corrected_by_ai", key, ans, f"one opening with {other_id} (read twice): {t1 - t0:.2f} m wide")
    plan.b["openings"] = [x for x in plan.b.get("openings") or [] if x["id"] != other_id]
    plan.openings.pop(other_id, None)
    plan.b.setdefault("openings_merged", []).append(dict(p, merged_into=opening_id))
    return True, f"{opening_id} and {other_id} merged ({t1 - t0:.2f} m)"


def act_french_window(plan: Plan, key: str, ans: dict, door_id: str):
    """A full-height opening over a drop kept as a French window: a guard across its whole width, ``GUARD_TOP_M``
    over its floor, in the house's balustrade language (``facade.guard_boxes`` builds it with
    ``details.balustrade_kind``; 26 Oct 2026: two thin bars were no guard)."""
    o = plan.openings.get(door_id)
    if o is None or o.get("type") not in ("door", "opening", "window"):
        return False, f"no opening {door_id}"
    rooms = _two_rooms(plan, o)
    if rooms is not None:
        # 27 Oct 2026 (real06: the AI put glass guards across a passage and two windows between rooms of one floor): a
        # guard stands only over a drop; between two rooms whose floors differ by at most a step there is none
        from wenart.blender import door_spacing as DS
        zs = [room_floor(plan, r) or 0.0 for r in rooms]
        if abs(zs[0] - zs[1]) <= DS.STEP_M:
            return False, (f"{door_id} joins {rooms[0]['id']} and {rooms[1]['id']} on one floor: no drop, no guard "
                           f"(a guard stands only over a drop)")
    o["guard"] = {"top_m": GUARD_TOP_M, "kind": "balustrade", "reason": f"the answer to {key}: a French window with "
                                                                         f"a guard"}
    _mark(o, "adjusted_by_ai", key, ans, f"a French window: a guard {GUARD_TOP_M:.2f} m high across its width")
    return True, f"{door_id}: a guard across its width"


def act_door_landing(plan: Plan, key: str, ans: dict, door_id: str):
    """E1's option for a drawn door that steps onto nothing (round F1, review of 8 Dec 2026): a landing room outside it
    (``complete.landings.land_door``: a drawn door only, a width inside the door range, free ground outside). The new room
    joins the plan; its floor comes with ``complete.run(..., "landing_slabs")`` after the answers. The user's own answer
    is not checked against the premise here (``premise_refusal`` does it for the others)."""
    from wenart.blender.complete import landings as LA

    rec, text = LA.land_door(plan.b, door_id, answer=key)
    if rec is None:
        return False, text
    room = next(r for r in plan.b["rooms"] if r.get("id") == text)
    plan.rooms.append(room)
    plan.room[room["id"]] = room
    xs, ys = [p[0] for p in room["polygon"]], [p[1] for p in room["polygon"]]
    plan._boxes[room["id"]] = (min(xs), min(ys), max(xs), max(ys))
    plan._by_level.setdefault(room.get("level_id"), []).append(room)
    o = plan.openings.get(door_id)
    if o is not None:
        _mark(o, "adjusted_by_ai", key, ans, f"a landing {room['id']} outside the door")
    return True, rec["reason"]


# --------------------------------------------------------------------------
# D5: what kind of door every outside door and every wide door is (26 Oct 2026)
# --------------------------------------------------------------------------
#
# User on real06 (26 Oct 2026, a render circled: "these sections not making sense"): the living room's 2.95 m outside
# door got no library model and the parametric builder made one flat oak leaf as wide as the opening: a garage door
# on a house that has no garage. An architect decides the kind of every outside door (the room behind it says it)
# and never draws one leaf much wider than 1.2 m; the drawn operation stays the anchor (a drawn sliding door stays a
# sliding door, now glazed panels instead of one slab). ``architect_rules.door_types`` asks, ``act_door_type`` builds.

WIDE_DOOR_M = 1.4               # from this width a door is more than one leaf (= opening_models.WIDE_DOOR_M)
LEAF_MAX_M = 1.2                # no leaf or sliding panel wider than about this
FRENCH_MAX_M = 2.4              # a pair of glazed swing leaves up to this width (two leaves of 1.2 m); wider: sliding
FOLDING_LEAF_M = 0.9            # a folding door's leaves at most this wide
GARAGE_DOOR_MIN_M = 2.2         # a door this wide into a garage, a carport or a service room: a sectional door
DOOR_FRAMES_M = 0.11            # the two jambs and the clearances of a door frame (2 x 0.05 + 0.01)
GARAGE_ROOMS = ("garage", "carport")
SERVICE_ROOMS = GARAGE_ROOMS + ("storage", "store", "technical", "plant", "boiler", "utility", "shed", "workshop",
                                "cellar", "laundry")
DOOR_KINDS = {                  # kind -> the build's door style, operation, glass and what the report says
    "french": {"style": "double", "operation": "double", "glazed": True,
               "label": "French doors: two glazed swing leaves"},
    "glazed_sliding": {"style": "glazed_sliding", "operation": "sliding", "glazed": True,
                       "label": "a glazed sliding door: glazed panels of at most 1.2 m in the frame, one fixed"},
    "glazed_folding": {"style": "folding", "operation": "folding", "glazed": True,
                       "label": "a glazed folding door: glazed leaves of at most 0.9 m"},
    "entrance": {"style": "entrance", "operation": "swing", "glazed": False,
                 "label": "the entrance door: one entrance leaf, glazed side lights where the opening is wider"},
    "garage_sectional": {"style": "sectional", "operation": "sectional", "glazed": False,
                         "label": "a sectional garage door: horizontal panels"},
    "double": {"style": "double", "operation": "double", "glazed": False, "label": "a pair of swing leaves"},
    "sliding_pair": {"style": "sliding", "operation": "sliding", "glazed": False,
                     "label": "sliding leaves of at most 1.2 m parting in the middle"},
    "folding": {"style": "folding", "operation": "folding", "glazed": False,
                "label": "a folding door: leaves of at most 0.9 m"},
}
GLAZED_KINDS = ("french", "glazed_sliding", "glazed_folding")


def drawn_operation(o: dict) -> Optional[str]:
    """The operation the drawing gives a door (``drawn_operation`` once an answer changed it), lower case; None for
    none (a gap the architect made a door)."""
    op = o.get("drawn_operation") if "drawn_operation" in o else o.get("operation")
    return str(op).lower() if op else None


def door_leaves(kind: str, width: float) -> int:
    """How many leaves or panels a door of ``kind`` gets in an opening ``width`` wide (pure): two for a pair, sliding
    panels and folding leaves no wider than ``LEAF_MAX_M`` / ``FOLDING_LEAF_M`` (at least two), one otherwise."""
    clear = max(0.0, float(width) - DOOR_FRAMES_M)
    if kind in ("french", "double"):
        return 2
    if kind in ("glazed_sliding", "sliding_pair"):
        return max(2, int(math.ceil(clear / LEAF_MAX_M - 1e-9)))
    if kind in ("glazed_folding", "folding"):
        return max(2, int(math.ceil(clear / FOLDING_LEAF_M - 1e-9)))
    return 1


def main_entrance_id(building: dict) -> Optional[str]:
    """The main entrance door (``site.entrances``: the one marked ``main``, else the first; a door into the air or
    below the ground is none), as ``opening_models.categorise`` reads it."""
    recs = [r for r in ((building.get("site") or {}).get("entrances") or []) if isinstance(r, dict)
            and not r.get("into_air") and not r.get("below_ground")]
    main = next((r.get("door_id") for r in recs if r.get("main")), None)
    return main if main is not None or not recs else recs[0].get("door_id")


def door_kind(width: float, rooms: list, outer: bool, main: bool, op: Optional[str]
              ) -> tuple[Optional[str], str, list]:
    """``(kind, why, other kinds)`` of a door (pure): ``rooms`` the types of the rooms it joins (an outside door: the
    room behind it), ``outer`` to the outside or an open-air room, ``main`` the main entrance, ``op`` its drawn
    operation. ``kind`` None: one leaf is right (``why`` says so).

    - an outside door into a garage, a carport or a service room (``SERVICE_ROOMS``): ``GARAGE_DOOR_MIN_M`` or wider a
      sectional garage door; from ``WIDE_DOOR_M`` a pair of leaves (a drawn sliding or folding door keeps its way);
    - the main entrance (not drawn sliding, folding or double): the entrance door (side lights when it is wider);
    - an outside door of ``WIDE_DOOR_M`` or more into any other room: glazed: a drawn sliding door a glazed sliding
      door, a drawn folding door a glazed folding door, a drawn pair French doors, else French doors up to
      ``FRENCH_MAX_M`` and a glazed sliding door when wider;
    - an inside door of ``WIDE_DOOR_M`` or more: two sliding leaves for a drawn sliding door, folding leaves for a
      drawn folding door, a pair of swing leaves otherwise (a drawn pocket door stays one leaf)."""
    w = float(width)
    op = (op or "").lower() or None
    as_drawn = "one leaf" if op in (None, "swing", "unknown") else f"its drawn {op} door"
    if outer:
        t = str((rooms or [""])[0] or "").lower()
        if t in SERVICE_ROOMS:
            if w + 1e-6 >= GARAGE_DOOR_MIN_M:
                return "garage_sectional", (f"a {w:.2f} m outside door into the {t}: a sectional garage door, "
                                            f"never one leaf"), ["double"]
            if w + 1e-6 >= WIDE_DOOR_M:
                k = {"sliding": "sliding_pair", "folding": "folding"}.get(op or "", "double")
                return k, f"a {w:.2f} m outside door into the {t}: {DOOR_KINDS[k]['label']}", \
                    [x for x in ("double", "garage_sectional") if x != k]
            return None, f"a {w:.2f} m outside door into the {t}: {as_drawn}", []
        if main and op in (None, "swing", "unknown"):
            return "entrance", (f"the main entrance ({w:.2f} m, into the {t or 'house'}): the entrance door"
                                + (", glazed side lights beside one leaf" if w - DOOR_FRAMES_M > LEAF_MAX_M + 0.05
                                   else "")), ["french"] if w + 1e-6 >= WIDE_DOOR_M else []
        if w + 1e-6 < WIDE_DOOR_M:
            return None, f"a {w:.2f} m outside door{' (the main entrance)' if main else ''}: {as_drawn}", []
        note = f" (the main entrance record names this drawn {op} door)" if main else ""
        if op == "sliding":
            k = "glazed_sliding"
        elif op == "folding":
            k = "glazed_folding"
        elif op == "double" or w <= FRENCH_MAX_M + 1e-6:
            k = "french"
        else:
            k = "glazed_sliding"
        why = (f"a {w:.2f} m outside door into the {t or 'room'}{note}"
               + (f", drawn {op}" if op in ("sliding", "folding", "double") else "")
               + f": {DOOR_KINDS[k]['label']}, never one leaf as wide as the opening")
        return k, why, [x for x in GLAZED_KINDS if x != k]
    if w + 1e-6 < WIDE_DOOR_M or op == "pocket":
        return None, f"a {w:.2f} m inside door: {as_drawn}", []
    k = {"sliding": "sliding_pair", "folding": "folding"}.get(op or "", "double")
    names = " and ".join(str(x or "?") for x in rooms) or "two rooms"
    return k, f"a {w:.2f} m inside door between {names}: {DOOR_KINDS[k]['label']}, never one leaf as wide as the " \
              f"opening", [x for x in ("double", "sliding_pair", "french", "glazed_sliding") if x != k]


def act_door_type(plan: Plan, key: str, ans: dict, door_id: str, kind: str):
    """D5: the door becomes a door of ``kind`` (``DOOR_KINDS``): ``door_type``, the build's ``door_style``,
    ``glazed``, ``leaves`` (``door_leaves``), ``sidelights`` (the entrance) and the operation of the kind (the drawn
    one kept in ``drawn_operation``); ``door_decision`` records the rule, whether it is an outside door (its glazed
    leaves or panels take the windows' frame finish, ``looks.door_look``), the answer and the reason. A door another
    answer made a window has nothing to decide."""
    o = plan.openings.get(door_id)
    spec = DOOR_KINDS.get(kind)
    if o is None:
        return False, f"no door {door_id}"
    if o.get("type") != "door":
        return True, None
    if spec is None:
        return False, f"{door_id}: unknown door kind {kind!r}"
    width = float(o.get("width") or 0.0)
    sides = window_sides(plan, o)
    outs = [Plan.is_outside(r) for r in sides]
    outer = len(sides) == 2 and outs[0] != outs[1]
    leaves = door_leaves(kind, width)
    if o.get("operation") != spec["operation"]:
        _keep_drawn(o, "operation", "operation_source")
        o["operation"], o["operation_source"] = spec["operation"], "architect"
    for f in ("door_style", "glazed", "leaves", "sidelights"):
        if f in o:
            _keep_drawn(o, f)
    o["door_type"], o["door_style"], o["glazed"], o["leaves"] = kind, spec["style"], spec["glazed"], leaves
    if kind == "entrance":
        o["sidelights"] = True
    else:
        o.pop("sidelights", None)
    reason = (f"{door_id} ({width:.2f} m, {'an outside door' if outer else 'an inside door'}): {spec['label']}"
              + (f", {leaves} {'panels' if kind == 'glazed_sliding' else 'leaves'}" if leaves > 1 else ""))
    o["door_decision"] = {"by": "architect", "rule": "architect D5", "kind": kind, "outer": outer,
                          "answer_key": key, "answer_by": ans.get("by", "user"), "answer": ans.get("answer"),
                          "found": ans.get("reason"), "reason": reason}
    if isinstance(o.get("adjusted_by_ai"), dict) or isinstance(o.get("corrected_by_ai"), dict):
        ev = o.setdefault("evidence", [])                # an earlier answer's record stays; this one is the decision
        if isinstance(ev, list):
            ev.append({"file": ANSWERS_FILE if ans.get("by", "user") == "user" else AI_ANSWERS, "method": "inferred",
                       "confidence": 0.6, "rule": f"architect {key}", "text": reason})
    else:
        _mark(o, "adjusted_by_ai", key, ans, reason)
    return True, reason


def room_floor(plan: Plan, room: Optional[dict]) -> Optional[float]:
    """A room's floor z (its level's elevation + ``floor_offset_m``), None for no room."""
    if room is None:
        return None
    lv = plan.levels.get(room.get("level_id")) or {}
    return float(lv.get("elevation") or 0.0) + float(room.get("floor_offset_m") or 0.0)


def act_snap_threshold(plan: Plan, key: str, ans: dict, door_id: str):
    """The door's threshold at the floor of its rooms (the higher one where they differ): a threshold that matches
    neither floor is a reading error (26 Oct 2026, user: "why doors are up")."""
    o = plan.openings.get(door_id)
    if o is None or o.get("type") not in ("door", "opening"):
        return False, f"no door {door_id}"
    floors = [z for z in (room_floor(plan, r) for r in window_sides(plan, o)) if z is not None]
    if not floors:
        return False, f"{door_id}: no room beside it"
    want = round(max(floors), 4)
    old = o.get("threshold_z")
    if old is not None and abs(float(old) - want) <= 0.005:
        return True, f"{door_id}: threshold {want:+.2f} m"
    _keep_drawn(o, "threshold_z")
    o["threshold_z"] = want
    _mark(o, "corrected_by_ai", key, ans, f"threshold {float(old or 0):+.2f} -> {want:+.2f} m (the floor of its rooms)")
    return True, f"{door_id}: threshold {float(old or 0):+.2f} -> {want:+.2f} m"


def fitted_height(f: dict) -> Optional[float]:
    """The height of the library model built for a piece (the fit's ``asset.bbox_m``), None without one (a
    parametric or module piece is built at its working heights by its builder)."""
    a = f.get("asset") if isinstance(f.get("asset"), dict) else {}
    if str(a.get("asset_id") or "").startswith("parametric") or a.get("method") not in (None, "library"):
        return None
    bb = a.get("bbox_m")
    if isinstance(bb, (list, tuple)) and len(bb) >= 3 and bb[2]:
        return float(bb[2])
    return None


def act_mount_fixture(plan: Plan, key: str, ans: dict, piece_id: str):
    """A fixture at its working height: a wall-hung washbasin model (shorter than its rim height) hangs with its
    rim at ``BASIN_RIM_M`` (``mount_bottom_m``; the build hangs it there). A bowl too shallow to hang alone (a
    vessel basin under 0.30 m) cannot: the piece needs another model or a vanity."""
    f = _piece(plan, piece_id)
    if f is None:
        return False, f"no piece {piece_id}"
    rule = FIXTURE_TOPS.get(str(f.get("type") or ""))
    h = fitted_height(f)
    if rule is None or h is None:
        return False, f"{piece_id}: no working height to check"
    low, high, target = rule
    top = h + float(f.get("mount_bottom_m") or 0.0)
    if top >= low:
        return True, f"{piece_id}: top at {top:.2f} m"
    if h < 0.30:
        return False, f"{piece_id}: a {h:.2f} m bowl needs a vanity or another model (it cannot hang alone)"
    _keep_drawn(f, "mount_bottom_m", fill_silent=True)
    f["mount_bottom_m"] = round(target - h, 3)
    _mark(f, "adjusted_by_ai", key, ans, f"hung with its top at {target:.2f} m (the model is {h:.2f} m tall; it "
                                        f"stood on the floor with its rim at {top:.2f} m)")
    return True, f"{piece_id}: rim {top:.2f} -> {target:.2f} m"


MOVE_NEAR_M = 1.0                 # a piece this close to an opening's centre is in its doorway or window strip


def _strip_of(plan: Plan, o: dict) -> list:
    """The doorway (``clashes.DOOR_DEPTH_M`` deep) or window strip (0.5 m) of opening ``o`` on both faces of its
    wall, as rectangles (pure); [] without its wall."""
    from wenart.blender import architect_rules as RR
    from wenart.blender import clashes as CL

    w = plan.walls.get(o.get("wall_id"))
    if w is None:
        return []
    _a, u, _l = plan.axis(w)
    n = (-u[1], u[0])
    c = plan.at_t(w, plan.t_of(w, o["center"]))
    half_t = float(w.get("thickness") or 0.2) / 2.0
    depth = CL.DOOR_DEPTH_M if o.get("type") != "window" else 0.5
    return [RR._box((c[0] + n[0] * sgn * half_t, c[1] + n[1] * sgn * half_t), u, (n[0] * sgn, n[1] * sgn),
                    float(o.get("width") or 0.9), depth) for sgn in (1.0, -1.0)]


def move_targets(plan: Plan, piece_id: str, text: str = "") -> list[str]:
    """What a ``move_piece`` answer moves the piece away from (pure; 27 Oct 2026, run 180412: every move decision of
    the AI failed with "no opening None": the decision never carried its opening): the openings and the other pieces
    of its level that ``text`` (the answer's value and reason) names, in order; else the openings of its level within
    ``MOVE_NEAR_M`` of the piece's plan shape, nearest first."""
    import re

    from shapely.geometry import Point, Polygon

    from wenart.blender import clashes as CL

    f = _piece(plan, piece_id)
    if f is None or not f.get("footprint"):
        return []
    lv = f.get("level_id")
    pieces = {g.get("id"): g for g in plan.b.get("furniture") or [] if g.get("level_id") == lv and g is not f}
    out = []
    for tok in re.findall(r"[A-Za-z0-9_\-]+", text or ""):
        if tok in out or tok == piece_id:
            continue
        if (plan.openings.get(tok) or {}).get("level_id") == lv or tok in pieces:
            out.append(tok)
    if out:
        return out
    parts = [Polygon(q) for q in CL.shape(f) if len(q) >= 3]
    near = []
    for o in plan.openings.values():
        if o.get("level_id") != lv or not o.get("center"):
            continue
        d = min((pp.distance(Point(o["center"][:2])) for pp in parts), default=1e9)
        if d <= MOVE_NEAR_M:
            near.append((round(d, 6), o["id"]))
    return [i for _d, i in sorted(near)]


def approach_strips(plan: Plan, o: dict, room: Optional[dict]) -> list:
    """The code critic's approach strip of door or doorless opening ``o`` in ``room`` (``placer.room_context``'s door
    zone, the strip F7 measures; 2 Nov 2026, rule B) as one convex outline a move pushes a piece out of; [] for a
    window, without a room, or when the critic does not see the opening from that room."""
    from wenart.furniture import placer

    if room is None or o.get("type") == "window":
        return []
    try:
        ctx = placer.room_context(plan.b, room, walkways=False)
    except Exception:  # noqa: BLE001 - a room without a usable outline: the doorway box alone
        return []
    out = []
    for d in ctx.doors:
        if d.id != o.get("id") or d.zone is None or d.zone.is_empty:
            continue
        hull = d.zone.convex_hull
        if hull.geom_type == "Polygon":
            out.append([(float(x), float(y)) for x, y in list(hull.exterior.coords)[:-1]])
    return out


def still_blocks(plan: Plan, moved: dict, door_ids: list) -> Optional[str]:
    """Why the piece ``moved`` (a copy at its new place) still blocks one of ``door_ids`` by the code critic's measure
    (``doorway.door_measures``: on the approach strip over its area threshold, F7, or in the leaf's swing on both
    hinge sides, R3), None when it blocks none (2 Nov 2026, rule B: the architect's move and the critic agree)."""
    from wenart.furniture import doorway as PL

    room = plan.room.get(moved.get("room_id"))
    if room is None or not door_ids:
        return None
    trial = dict(plan.b, furniture=[moved if g.get("id") == moved.get("id") else g
                                    for g in plan.b.get("furniture") or []])
    try:
        measures = PL.door_measures(trial, room)
    except Exception:  # noqa: BLE001 - not measurable: the move's own checks stand
        return None
    for m in measures:
        if m["door"] not in door_ids or moved.get("id") not in m["blockers"]:
            continue
        area = m["approach"].get(moved.get("id"))
        if area is not None:
            return (f"it would still cover {area:.2f} m2 of the {float(m['approach_m']):.1f} m approach strip of "
                    f"{m['door']} (the code critic's F7 allows {float(m['area_min_m2']):.2f} m2)")
        return f"the leaf of {m['door']} would still swing into it on both hinge sides (the code critic's R3)"
    return None


# --------------------------------------------------------------------------
# 27 Nov 2026 (audit rule R17 a; real15: the drawn door between the living room and the kitchen, the only link of the
# north unit and its stair, became a serving hatch because a 5.75 m counter read from the counter's front line and the
# door's lines stood in its swing, 0.34 m off the wall, over the drawn stove, sink and fridge): fixed equipment yields
# to a drawn door. A counter in front of drawn appliances or off its wall is a misread duplicate and is not built; a
# drawn counter run is trimmed at its end by the door, never into a drawn appliance
# --------------------------------------------------------------------------

COUNTER_TYPES = ("kitchen_counter",)
APPLIANCE_TYPES = ("sink_kitchen", "stove", "hob", "cooktop", "oven", "fridge", "dishwasher", "washing_machine")
COUNTER_OFF_WALL_M = 0.20       # a counter whose back stands this far or farther off its wall is not on it
COUNTER_WALL_REACH_M = 0.80     # its wall: a parallel wall face within this of its back
APPLIANCE_BEHIND_M = 0.10       # an appliance whose centre stands this much nearer the wall than the counter's: behind it
APPLIANCE_OVERLAP_M2 = 0.03     # ... overlapping it at least this much
TRIM_CLEAR_M = 0.05             # a trimmed counter ends this far clear of the door's strips
TRIM_STEP_M = 0.05              # its new length is a whole number of these
TRIM_MIN_M = 0.30               # never trimmed shorter than this (a real counter piece)


def _piece_axes(f: dict):
    """``(centre, long axis, short axis, length, depth)`` of a piece's footprint (pure)."""
    fp = f.get("footprint") or {}
    c = (float(fp["center"][0]), float(fp["center"][1]))
    a = math.radians(float(fp.get("rotation_deg") or 0.0))
    sx, sy = float(fp["size"][0]), float(fp["size"][1])
    ex, ey = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    return (c, ex, ey, sx, sy) if sx >= sy else (c, ey, ex, sy, sx)


def counter_wall(plan: Plan, f: dict) -> Optional[tuple[dict, float, tuple]]:
    """``(wall, gap, normal to the wall)`` of a counter's wall (pure): the wall of its level parallel to its long
    axis whose face is nearest its back (within ``COUNTER_WALL_REACH_M``; the back is opposite its ``front_deg`` when
    it has one), ``gap`` the free distance between its back and that face; None without one."""
    c, ux, uy, length, depth = _piece_axes(f)
    front = f.get("front_deg")
    best = None
    for w in plan.walls.values():
        if w.get("level_id") != f.get("level_id"):
            continue
        a, u, wl = plan.axis(w)
        if wl < 0.3 or abs(u[0] * ux[0] + u[1] * ux[1]) < 0.95:
            continue
        t = plan.t_of(w, c)
        if t < -length / 2.0 or t > wl + length / 2.0:
            continue                                    # the wall does not run along the counter
        p = plan.at_t(w, t)
        nx, ny = c[0] - p[0], c[1] - p[1]
        dist = math.hypot(nx, ny)
        if dist < 1e-6:
            continue
        n = (nx / dist, ny / dist)                      # from the wall towards the counter
        if front is not None:
            fr = math.radians(float(front))
            if math.cos(fr) * n[0] + math.sin(fr) * n[1] < 0.3:
                continue                                # the counter's front faces this wall: it is not its back
        gap = dist - float(w.get("thickness") or 0.2) / 2.0 - depth / 2.0
        if -0.1 <= gap <= COUNTER_WALL_REACH_M and (best is None or gap < best[1]):
            best = (w, gap, n)
    return best


def counter_duplicate(plan: Plan, f: dict) -> Optional[str]:
    """Why a drawn counter is a misread duplicate (pure; R17 a), else None: its back stands ``COUNTER_OFF_WALL_M`` or
    more off its wall, or drawn appliances stand behind it (nearer its wall, overlapping it): the counter's front line
    and other lines read as a second counter in front of the drawn run."""
    from shapely.geometry import Polygon

    from wenart.blender import architect_rules as RR

    if str(f.get("type") or "") not in COUNTER_TYPES or f.get("source") not in (None, "from_documents") \
            or not f.get("footprint") or f.get("build") is False:
        return None
    got = counter_wall(plan, f)
    if got is None:
        return None
    w, gap, n = got
    rect = RR.piece_rect(f)
    if rect is None:
        return None
    mine = Polygon(rect)
    c = f["footprint"]["center"]
    behind = []
    for g in plan.b.get("furniture") or []:
        if g is f or g.get("room_id") != f.get("room_id") or g.get("build") is False \
                or str(g.get("type") or "") not in APPLIANCE_TYPES or g.get("source") not in (None, "from_documents"):
            continue
        r = RR.piece_rect(g)
        if r is None:
            continue
        gc = g["footprint"]["center"]
        nearer = (c[0] - gc[0]) * n[0] + (c[1] - gc[1]) * n[1]
        if nearer >= APPLIANCE_BEHIND_M and mine.intersection(Polygon(r)).area >= APPLIANCE_OVERLAP_M2:
            behind.append(f"{g['id']} ({g.get('type')})")
    if gap + 1e-6 >= COUNTER_OFF_WALL_M or behind:
        return (f"{f['id']} ({f.get('type')}) is a misread duplicate: its back stands {gap:.2f} m off {w['id']}"
                + (f" with the drawn {', '.join(behind[:4])} behind it" if behind else "")
                + " (its front line read as a second counter)")
    return None


def act_trim_piece(plan: Plan, key: str, ans: dict, piece_id: str, door_id: Optional[str] = None):
    """R17 a: the drawn counter run ``piece_id`` yields to the drawn door ``door_id``: trimmed at its end by the door
    so it leaves the door's strips (``_strip_of``, ``approach_strips``) ``TRIM_CLEAR_M`` clear (cut at its end nearer
    the door), to a whole number of ``TRIM_STEP_M`` and at least ``TRIM_MIN_M``; refused when the cut would reach a
    drawn appliance of its run or the code critic would still find it in the doorway (``still_blocks``). The drawn
    footprint stays (``drawn_footprint``), ``adjusted_by_ai``."""
    from shapely.geometry import Polygon

    from wenart.blender import architect_rules as RR

    f = _piece(plan, piece_id)
    o = plan.openings.get(door_id or "")
    if f is None or not f.get("footprint") or str(f.get("type") or "") not in COUNTER_TYPES:
        return False, f"no counter {piece_id}"
    if o is None:
        return False, f"{piece_id}: no door {door_id} to clear"
    c, ux, uy, length, depth = _piece_axes(f)
    zones = _strip_of(plan, o) + approach_strips(plan, o, plan.room.get(f.get("room_id")))
    mine = Polygon(RR.piece_rect(f))
    lo, hi = -length / 2.0, length / 2.0
    hit = False
    for z in zones:
        zp = Polygon(z)
        if not zp.is_valid or zp.intersection(mine).area < 1e-4:
            continue
        hit = True
        ts = [(p[0] - c[0]) * ux[0] + (p[1] - c[1]) * ux[1] for p in z]
        z0, z1 = min(ts) - TRIM_CLEAR_M, max(ts) + TRIM_CLEAR_M
        # the run is cut at its end nearer the door, up to past the door's strips (what lies beyond them at that end
        # goes too: never a loose stub behind the door)
        if (z0 + z1) / 2.0 <= (lo + hi) / 2.0:
            lo = max(lo, z1)
        else:
            hi = min(hi, z0)
    if not hit:
        return True, f"{piece_id} is clear of {door_id}: nothing to trim"
    for g in plan.b.get("furniture") or []:
        if g is f or g.get("room_id") != f.get("room_id") or g.get("build") is False \
                or str(g.get("type") or "") not in APPLIANCE_TYPES or not g.get("footprint"):
            continue
        r = RR.piece_rect(g)
        if r is None or Polygon(r).intersection(mine).area < 1e-4:
            continue
        ts = [(p[0] - c[0]) * ux[0] + (p[1] - c[1]) * ux[1] for p in r]
        if min(ts) < lo - 1e-6 or max(ts) > hi + 1e-6:
            return False, f"{piece_id}: trimming it clear of {door_id} would cut into the drawn {g.get('type')} {g['id']}"
    new_len = math.floor((hi - lo) / TRIM_STEP_M + 1e-6) * TRIM_STEP_M
    if new_len + 1e-6 < TRIM_MIN_M:
        return False, f"{piece_id}: trimmed clear of {door_id} it would be {new_len:.2f} m long, less than a counter"
    lo = hi - new_len if lo > -length / 2.0 + 1e-6 else lo
    hi = lo + new_len
    mid = (lo + hi) / 2.0
    trial = copy.deepcopy(f)
    fp = trial["footprint"]
    fp["center"] = [round(c[0] + ux[0] * mid, 4), round(c[1] + ux[1] * mid, 4)]
    sx, sy = float(fp["size"][0]), float(fp["size"][1])
    fp["size"] = [round(new_len, 4), sy] if sx >= sy else [sx, round(new_len, 4)]
    blocked = still_blocks(plan, trial, [o["id"]])
    if blocked:
        return False, f"{piece_id}: trimmed to {new_len:.2f} m {blocked}"
    keep_drawn(f, "footprint", copy.deepcopy(f["footprint"]), fill_silent=True)
    f["footprint"] = fp
    reason = (f"{piece_id} trimmed from {length:.2f} m to {new_len:.2f} m at its end by the drawn door {door_id}, "
              f"clear of its swing and approach (fixed equipment yields to a drawn door; the drawn appliances kept)")
    _mark(f, "adjusted_by_ai", key, ans, reason)
    return True, reason


def act_move_piece(plan: Plan, key: str, ans: dict, piece_id: str, away_from=None):
    """The piece moved the shortest way out of the doorway or the window strip of the openings ``away_from`` names
    and off the pieces it names (ids, a list or comma separated; 27 Oct 2026: a piece too, e.g. a basin over a
    drawn bath) to a free place in its room (``clashes.find_unit_place``: inside the room, clear of the other pieces
    and the doorways; at most 0.5 m for a drawn piece, 1 m for an added one). 27 Oct 2026: a drawn fixture first
    slides along its wall, else is seated in its drawn outline (``fixture_seat.free_fixture``, ``clashes.apply_fixture``:
    a misread or merged outline becomes the real product on a wall, the fitted model follows). 2 Nov 2026 (rule B): away
    from a door or a doorless opening the piece also leaves the code critic's approach strip (``approach_strips``), and
    a move that leaves it blocking the doorway by the critic's measure is refused (``still_blocks``), so the architect's
    F2 and the critic's F7 / R3 agree on the result."""
    from wenart.blender import clashes as CL

    f = _piece(plan, piece_id)
    if f is None or not f.get("footprint"):
        return False, f"no piece {piece_id}"
    ids = [x.strip() for x in (away_from.split(",") if isinstance(away_from, str) else away_from or []) if x.strip()]
    box = []
    for i in ids:
        if i in plan.openings:
            box += _strip_of(plan, plan.openings[i])
        else:
            g = _piece(plan, i)
            if g is not None and g is not f and g.get("footprint"):
                box += CL.shape(g)
    if not box:
        return False, f"{piece_id}: no opening or piece {away_from} to move away from"
    away_from = ", ".join(ids)
    room = plan.room.get(f.get("room_id"))
    door_ids = [i for i in ids if i in plan.openings and plan.openings[i].get("type") != "window"]
    for i in door_ids:
        box += approach_strips(plan, plan.openings[i], room)
    peers = [(g, CL.shape(g)) for g in plan.b.get("furniture") or [] if g is not f and g.get("build") is not False
             and g.get("footprint") and g.get("level_id") == f.get("level_id")
             and str(g.get("type") or "") not in CL.FLOOR_ONLY + CL.SKIP_TYPES]
    doors = [d for d in CL.doorways(plan.b, f.get("level_id"))]
    fixture = CL.FS.drawn_fixture(f)
    wall_backed = str(f.get("type") or "") in WALL_BACKED_TYPES
    if room and (fixture or wall_backed):
        # 27 Oct 2026 (``fixture_seat``): a drawn fixture keeps its wall: it slides along it, else it is seated in its
        # drawn outline (a misread or merged one: real06's bath over its basin); the general move is the fallback.
        # 28 Oct 2026 (user on real06: "If this is a full window this thing here closing the window": Argus moved the
        # child's room dresser 0.46 m straight out from the wall "clear of" its window, and W5 then made that window
        # tall behind it): every wall-backed piece keeps its back on its wall: it slides along it, else it stays
        sf = CL.shape(f)
        fix = CL.FS.free_fixture(f, room["polygon"], box + [p for g, sg in peers if CL.must_clear(f, g) for p in sg]
                                 + [d for d in doors if CL.shape_depth(sf, [d]) <= CL.CLASH_TOL_M],
                                 allow_seat=fixture)
        blocked = None
        if fix is not None and door_ids:
            trial = copy.deepcopy(f)
            CL.apply_fixture(trial, fix, {"by": "architect", "rule": f"architect {key}"}, [])
            blocked = still_blocks(plan, trial, door_ids)
        if fix is not None and blocked is None:
            reason = f"{fix['reason']}, clear of {away_from} (the answer to {key})"
            CL.apply_fixture(f, fix, {"by": "architect", "rule": f"architect {key}", "reason": reason},
                             plan.b.get("decor") or [])
            _mark(f, "adjusted_by_ai", key, ans, reason)
            return True, f"{piece_id}: {reason}"
        if not fixture:
            return False, (f"{piece_id}: no free place along its wall clear of {away_from}"
                           + (f" ({blocked})" if blocked else "")
                           + f": a {f.get('type')} keeps its back on the wall (it stays where it is)")
    move = CL.find_unit_place([f], box, peers, {f.get("room_id"): room["polygon"]} if room else {}, doors)
    if move is None:
        return False, f"{piece_id}: no free place within the move limit clear of {away_from}"
    dx, dy, dist = move
    blocked = still_blocks(plan, CL._moved(f, dx, dy), door_ids)
    if blocked:
        return False, f"{piece_id}: the move of {dist:.2f} m clear of {away_from} is not enough: {blocked}"
    reason = f"moved {dist:.2f} m clear of {away_from} (the answer to {key})"
    keep_drawn(f, "footprint", copy.deepcopy(f["footprint"]), fill_silent=True)
    f["footprint"] = CL._moved(f, dx, dy)["footprint"]
    _mark(f, "adjusted_by_ai", key, ans, reason)
    for d in plan.b.get("decor") or []:
        if d.get("host_id") == piece_id and d.get("center"):
            cc = list(d["center"])
            cc[0], cc[1] = round(float(cc[0]) + dx, 4), round(float(cc[1]) + dy, 4)
            d["center"] = cc
    return True, f"{piece_id}: {reason}"


# --------------------------------------------------------------------------
# F4 / H2: fixtures you can use (29 Oct 2026, ``wenart.furniture.fixture_use``)
# --------------------------------------------------------------------------
#
# User on real06 run 20261028-154514-full: "This washing machine would not open" (its door faced the toilet 0.11 m
# away) and "this sink not making sense there" (a basin right under a window at a 0.90 m sill). F4 (room to use) gives
# a door-fronted piece whose front is blocked the safe default ``free_front`` (the reading-error fix of CLAUDE.md: turned
# on its wall to its free side, else moved at most 0.5 m); H2 (a wall over every basin) moves a basin under a low window
# at most 0.5 m to a solid stretch (``clear_basin``), else raises that window's sill to ``BASIN_SILL_M`` where the
# documents do not give it (``basin_sill``).

def _room_pieces(plan: Plan, f: dict) -> list[dict]:
    return [g for g in plan.b.get("furniture") or [] if g.get("room_id") == f.get("room_id")
            and g.get("build") is not False and g.get("footprint")]


def _door_blocked(plan: Plan, level_id):
    from wenart.blender import clashes as CL
    from wenart.furniture import fixture_seat as FS

    doors = [d for d in CL.doorways(plan.b, level_id) if d and len(d) >= 3]
    return lambda r: any(FS.cut_depth(r, d) > FS.CUT_EPS_M for d in doors)


def _place_piece(plan: Plan, f: dict, fix: dict, key: str, ans: dict) -> None:
    """``fix`` (``fixture_use.free_front`` / ``clear_basin``: a footprint and a front) carried out on ``f`` (in place):
    the drawn values kept, the fitted model following a turned size (``clashes.refit_asset``), the decor resting on it
    moved along, ``adjusted_by_ai`` by the architect with the earlier record under ``previous``."""
    from wenart.blender import clashes as CL

    old = copy.deepcopy(f["footprint"])
    _keep_drawn(f, "footprint", "front_deg", fill_silent=True)
    dx = float(fix["footprint"]["center"][0]) - float(old["center"][0])
    dy = float(fix["footprint"]["center"][1]) - float(old["center"][1])
    f["footprint"] = dict(fix["footprint"])
    f["front_deg"] = fix["front_deg"]
    CL.refit_asset(f, old.get("size"), by=f"architect {key}")
    earlier = copy.deepcopy(f.get("adjusted_by_ai")) if isinstance(f.get("adjusted_by_ai"), dict) else None
    _mark(f, "adjusted_by_ai", key, ans, fix["reason"])
    if earlier:
        f["adjusted_by_ai"]["previous"] = list(earlier.pop("previous", None) or []) + [earlier]
    for d in plan.b.get("decor") or []:
        if d.get("host_id") == f.get("id") and d.get("center"):
            cc = list(d["center"])
            cc[0], cc[1] = round(float(cc[0]) + dx, 4), round(float(cc[1]) + dy, 4)
            d["center"] = cc


def act_free_front(plan: Plan, key: str, ans: dict, piece_id: str):
    """F4 (29 Oct 2026): a door-fronted piece whose front is blocked turned on its wall to its free side, else moved
    at most 0.5 m (``fixture_use.free_front``: its back on a wall, its door free, inside the room, clear of the other
    pieces and the doorways; never a piece of a kitchen run)."""
    from wenart.furniture import fixture_use as FU

    f = _piece(plan, piece_id)
    if f is None or not f.get("footprint"):
        return False, f"no piece {piece_id}"
    room = plan.room.get(f.get("room_id"))
    if room is None:
        return False, f"{piece_id}: no room"
    here = _room_pieces(plan, f)
    if FU.piece_access(f, room["polygon"], here) is None:
        return True, f"{piece_id}: its door opens (free in front)"
    fix = FU.free_front(f, room["polygon"], here, blocked=_door_blocked(plan, f.get("level_id")))
    if fix is None:
        return False, (f"{piece_id}: no side with its back on a wall and its door free, and no such place within "
                       f"{FU.MOVE_MAX_M:.2f} m")
    _place_piece(plan, f, fix, key, ans)
    return True, f"{piece_id}: {fix['reason']}"


def act_clear_front(plan: Plan, key: str, ans: dict, piece_id: str):
    """F4 (30 Oct 2026, real04 run 20261029-201533-full): a door-fronted piece whose door or drawers cannot open gets
    the safest move that clears it (``fixture_use.clear_front``: the piece slid along its wall or turned, or the piece
    in front of it slid along its wall or turned with its unit, at most 0.5 m; inside the room, clear of the other
    pieces, the doorways and the windows, every other front still free). Each moved piece keeps its drawn values and
    is ``adjusted_by_ai`` by the architect with the reason (``_place_piece``)."""
    from wenart.furniture import fixture_use as FU

    f = _piece(plan, piece_id)
    if f is None or not f.get("footprint"):
        return False, f"no piece {piece_id}"
    room = plan.room.get(f.get("room_id"))
    if room is None:
        return False, f"{piece_id}: no room"
    here = _room_pieces(plan, f)
    if FU.piece_access(f, room["polygon"], here, storage=True) is None:
        return True, f"{piece_id}: its door opens (free in front)"
    fix = FU.clear_front(f, room["polygon"], here, blocked=_door_blocked(plan, f.get("level_id")),
                         openings=list(plan.openings.values()), walls=plan.walls)
    if fix is None:
        return False, (f"{piece_id}: no move of it or of what stands in front of it within {FU.MOVE_MAX_M:.2f} m "
                       "passes the code checks")
    for mv in fix["moves"]:
        g = _piece(plan, mv["id"])
        if g is not None:
            _place_piece(plan, g, {"footprint": mv["footprint"], "front_deg": mv["front_deg"], "reason": mv["reason"]},
                         key, ans)
    return True, f"{piece_id}: {fix['reason']}"


def act_clear_basin(plan: Plan, key: str, ans: dict, piece_id: str, max_move=None):
    """H2 (29 Oct 2026): a basin under a low window moved to the nearest solid stretch of wall of its room (along its
    wall or onto another one), at most 0.5 m; farther (``max_move``) only on the user's own answer (CLAUDE.md: a drawn
    fixed piece moves at most 0.5 m)."""
    from wenart.furniture import fixture_use as FU

    f = _piece(plan, piece_id)
    if f is None or not f.get("footprint"):
        return False, f"no piece {piece_id}"
    limit = float(max_move) if max_move not in (None, "") else FU.MOVE_MAX_M
    if limit > FU.MOVE_MAX_M + 1e-9 and ans.get("by", "user") != "user":
        return False, (f"{piece_id}: a drawn basin moves at most {FU.MOVE_MAX_M:.2f} m; {limit:.2f} m needs the "
                       f"user's OK")
    room = plan.room.get(f.get("room_id"))
    if room is None:
        return False, f"{piece_id}: no room"
    openings = list(plan.openings.values())
    if FU.basin_window(f, openings, plan.walls) is None:
        return True, f"{piece_id}: a solid wall over it"
    fix = FU.clear_basin(f, room["polygon"], _room_pieces(plan, f), openings, plan.walls,
                         blocked=_door_blocked(plan, f.get("level_id")), max_move=limit)
    if fix is None:
        return False, f"{piece_id}: no solid stretch of wall for it within {limit:.2f} m"
    _place_piece(plan, f, fix, key, ans)
    return True, f"{piece_id}: {fix['reason']}"


def act_basin_sill(plan: Plan, key: str, ans: dict, window_id: str):
    """H2 (29 Oct 2026): the window over a basin becomes a bathroom window, its sill at ``fixture_use.BASIN_SILL_M``
    (the head kept, at least ``MIN_WINDOW_H`` of glass): clear of the tap, the mirror beside it. Only where the documents
    do not give the window's heights (``heights_given``), unless the user answers it."""
    from wenart.furniture import fixture_use as FU

    o = plan.openings.get(window_id)
    if o is None or o.get("type") != "window":
        return False, f"no window {window_id}"
    given = heights_given(plan.b, o)
    if given and ans.get("by", "user") != "user":
        return False, f"{window_id}: {given} (the documents fix it)"
    sill = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
    if sill >= FU.BASIN_SILL_M - 1e-9:
        return True, f"{window_id}: sill {sill:.2f} m"
    head = min(sill + float(o.get("height") if o.get("height") is not None else 1.2), plan.top(o))
    if head - FU.BASIN_SILL_M < MIN_WINDOW_H - 1e-9:
        return False, (f"{window_id}: a sill at {FU.BASIN_SILL_M:.2f} m under its {head:.2f} m head leaves less than "
                       f"{MIN_WINDOW_H:.2f} m of window")
    _keep_drawn(o, "sill_height", "height")
    o["sill_height"], o["height"] = FU.BASIN_SILL_M, round(head - FU.BASIN_SILL_M, 3)
    _mark(o, "adjusted_by_ai", key, ans, f"a bathroom window over the basin: sill {sill:.2f} -> {FU.BASIN_SILL_M:.2f} m "
                                         f"(head kept), clear of the tap; the mirror hangs beside the basin")
    return True, f"{window_id}: sill {sill:.2f} -> {FU.BASIN_SILL_M:.2f} m (a bathroom window over the basin)"


# --------------------------------------------------------------------------
# W5: tall windows (27 Oct 2026)
# --------------------------------------------------------------------------
#
# User on real06 (27 Oct 2026, a Scandinavian house): "In some of the rooms the full windows from top to bottom (with a
# bit of remaining wall of course) could look better." An architect of a style that favours large glazing draws the
# windows of the living, dining and bed rooms (and of a dry room onto a terrace or the garden) from a low upstand to
# under the lintel. The documents stay the anchor: a window whose sill or head they fix (a drawn value, not an assumed
# default; a section, elevation or sill mark) keeps it; the drawn width and position are never changed. Never in a wet
# room (privacy), never where a wall-backed piece stands in front of the window (a dresser, a wardrobe, a bed head, a
# desk, a sideboard, a kitchen run: the fit caps such a piece at the window's sill, ``fit.window_cap``, so the two
# rules agree: a window with such a piece in front keeps its sill), and all windows of one facade of the room alike
# (one odd tall window beside sill windows reads as a mistake). Over a drop it gets the house's guard (W3).

# The style families (``wenart.style.vocabulary.STYLE_FAMILIES``, pinned in the tests) and their window language:
# ``tall`` favours floor-to-ceiling glazing, ``sill`` keeps sills (punched windows of a classic, rustic or
# Mediterranean facade; an industrial loft's steel windows stand on a sill).
GLAZING = {"scandinavian": "tall", "japandi": "tall", "modern minimal": "tall", "minimal": "tall", "modern": "tall",
           "contemporary": "tall", "industrial": "sill", "mediterranean": "sill", "classic": "sill", "rustic": "sill"}
TALL_SILL_M = 0.20              # a tall window's upstand: the frame's bottom rail stands on ~0.15 m of splash-water
#                                 upstand over the floor slab plus the floor finish; it keeps the skirting, the
#                                 radiator pipes and the vacuum cleaner off the glass
TALL_MIN_GROW_M = 0.30          # a window whose glass would grow less than this is tall already
TALL_ROOMS = ("living", "dining", "bedroom")
TALL_GARDEN_ROOMS = ("kitchen", "office", "study", "other")      # ... and these where the window opens onto a terrace
#                                                                  or a drawn garden space at their floor
FACADE_ANGLE_DEG = 20.0         # windows of a room facing within this angle are one facade of it
WINDOW_FRONT_M = 0.45           # = wenart.furniture.fit.WINDOW_FRONT_M: a piece this close to a window's line ...
WINDOW_OVERLAP_M = 0.10         # = fit.WINDOW_OVERLAP_M: ... overlapping its width this much stands in front of it
# The types whose back stands on a wall (``infer.needs_wall``) and the fixed equipment (``schemas.FIXED_TYPES``), pinned
# in the tests (this module runs in Blender's Python, which has neither shapely nor jsonschema)
WALL_BACKED_TYPES = ("bathtub", "bed", "bed_double", "bed_single", "bookshelf", "bookcase", "bunk_bed", "bed_bunk",
                     "console_table", "crib", "desk", "display_cabinet", "dresser", "fridge", "kitchen_counter",
                     "kitchen_island", "shoe_cabinet", "shower", "sideboard", "sink_kitchen", "stove", "hob", "oven",
                     "dishwasher", "stair", "tall_cabinet", "toilet", "tv_unit", "wardrobe", "washbasin",
                     "washing_machine", "wall_cabinet")
DOC_SOURCES_SKIP = ("assumed", "assumed_default", "default", "inferred", "architect")
WINDOW_DECOR_CLEAR_M = 0.02     # = build.WINDOW_DECOR_CEILING_CLEAR_M: a curtain rod or blind roller under the ceiling


def tall_glazing(family) -> bool:
    """Whether a style family favours tall windows (``GLAZING``; pure): the family's name, else a family word in it
    (a ``sill`` word wins: "modern classic" keeps its sills); unknown or no family: False (the sills stay)."""
    f = str(family or "").strip().lower()
    if f in GLAZING:
        return GLAZING[f] == "tall"
    words = [k for k in GLAZING if k in f]
    return bool(words) and all(GLAZING[k] == "tall" for k in words)


def heights_given(building: dict, o: dict) -> Optional[str]:
    """Why the documents fix window ``o``'s sill or head (pure), None when they do not: a ``sill_height_source`` /
    ``height_source`` that names a document, a sill or height that is neither ``assumed`` nor set by code on a window
    the drawing gave none (``drawn_<field>`` None: a door read as a window), or an elevation that draws the windows
    of its level (``facade.elevations[].positions_m``)."""
    for field, name in (("sill_height", "sill"), ("height", "height")):
        src = o.get(f"{field}_source")
        if src and str(src).lower() not in DOC_SOURCES_SKIP:
            return f"its {name} comes from the {src}"
        v = o.get(field)
        if v is None or field in (o.get("assumed") or ()):
            continue
        if f"drawn_{field}" in o and o.get(f"drawn_{field}") is None:
            continue
        return f"its {name} ({float(v):.2f} m) is drawn"
    lv = next((x for x in building.get("levels") or [] if x.get("id") == o.get("level_id")), None)
    if lv is not None:
        z0 = float(lv.get("elevation") or 0.0)
        z1 = z0 + float(lv.get("ceiling_height") or 2.6)
        for e in ((building.get("facade") or {}) if isinstance(building.get("facade"), dict) else {}).get(
                "elevations") or []:
            for p in (e or {}).get("positions_m") or []:
                if isinstance(p, dict) and p.get("sill") is not None and z0 - 0.05 <= float(p["sill"]) < z1:
                    return f"an elevation draws the openings of level {lv['id']} (their sills and heads)"
    return None


def front_pieces(plan: Plan, o: dict) -> list[str]:
    """The wall-backed pieces (``WALL_BACKED_TYPES``) standing in front of window ``o`` (pure; the geometry of
    ``fit.window_cap``: within ``WINDOW_FRONT_M`` of the window's line, overlapping its width by ``WINDOW_OVERLAP_M``),
    as ``"<id> (<type>)"``."""
    w = plan.walls.get(o.get("wall_id"))
    if w is None or not o.get("center"):
        return []
    _a, u, _l = plan.axis(w)
    n = (-u[1], u[0])
    cx, cy = float(o["center"][0]), float(o["center"][1])
    half = float(o.get("width") or 0.9) / 2.0
    out = []
    for f in plan.b.get("furniture") or []:
        ftype = str(f.get("type") or "")
        fp = f.get("footprint") if isinstance(f.get("footprint"), dict) else None
        if ftype not in WALL_BACKED_TYPES or f.get("build") is False or f.get("level_id") != o.get("level_id") \
                or not fp or not fp.get("center") or not fp.get("size"):
            continue
        try:
            corners = G.rotated_rectangle((float(fp["center"][0]), float(fp["center"][1])),
                                          (float(fp["size"][0]), float(fp["size"][1])),
                                          float(fp.get("rotation_deg") or 0.0))
        except (TypeError, ValueError, IndexError):
            continue
        ts = [(x - cx) * u[0] + (y - cy) * u[1] for x, y in corners]
        ns = [(x - cx) * n[0] + (y - cy) * n[1] for x, y in corners]
        if min(max(ts), half) - max(min(ts), -half) < WINDOW_OVERLAP_M:
            continue
        gap = 0.0 if min(ns) <= 0.0 <= max(ns) else min(abs(min(ns)), abs(max(ns)))
        if gap <= WINDOW_FRONT_M:
            out.append(f"{f.get('id')} ({ftype})")
    return out


def _sill_head(o: dict, top: float) -> tuple[float, float]:
    sill = float(o.get("sill_height") if o.get("sill_height") is not None else 0.9)
    return sill, min(sill + float(o.get("height") if o.get("height") is not None else 1.2), top)


def tall_target(plan: Plan, o: dict) -> tuple[float, float]:
    """``(sill, head)`` of window ``o`` as a tall window: ``TALL_SILL_M`` (a lower drawn sill stays), the head
    ``LINTEL_M`` under the ceiling and under the roof over it (``Plan.top``; a higher head stays)."""
    sill, head = _sill_head(o, plan.top(o))
    return min(sill, TALL_SILL_M), max(head, min(plan.ceiling(o.get("level_id")) - LINTEL_M, plan.top(o)))


def tall_room(plan: Plan, room_id: str) -> bool:
    """Whether a room may get tall windows at all (its type: ``TALL_ROOMS``, or ``TALL_GARDEN_ROOMS`` onto a terrace or
    garden; never a wet room)."""
    t = str((plan.room.get(room_id) or {}).get("room_type") or "").lower()
    return t in TALL_ROOMS or t in TALL_GARDEN_ROOMS


def tall_window_groups(plan: Plan, room_id: str) -> list[dict]:
    """The room's windows to the outside by facade (pure): ``[{"facing_deg", "windows": [{"id", "state", "why"}],
    "state", "why"}]``; a window's ``state`` is ``tall`` (it is, or grows less than ``TALL_MIN_GROW_M``), ``grow`` (it
    may become tall) or ``keep`` (the documents fix it, a wall-backed piece stands in front, a garden room's window
    onto no terrace or garden); a facade grows only when none of its windows is ``keep`` (one window language)."""
    from wenart.blender import outdoor as OD

    room = plan.room.get(room_id)
    if room is None or not tall_room(plan, room_id):
        return []
    rtype = str(room.get("room_type") or "").lower()
    _g, wins = outside_glass(plan, room_id)
    groups: list[dict] = []
    for o in sorted(wins, key=lambda x: x["id"]):
        if o.get("interior_glazing") or o.get("build") is False:
            continue
        sides = window_sides(plan, o)
        ids = [(r or {}).get("id") for r in sides]
        if room_id not in ids:
            continue
        _a, u, _l = plan.axis(plan.walls[o["wall_id"]])
        out = (u[1], -u[0]) if ids[0] == room_id else (-u[1], u[0])      # away from the room
        deg = G.normalise_angle(math.degrees(math.atan2(out[1], out[0])))
        sill, head = _sill_head(o, plan.top(o))
        new_sill, new_head = tall_target(plan, o)
        given = heights_given(plan.b, o)
        front = front_pieces(plan, o)
        if OD.onto_void(sides):
            continue        # 26 Nov 2026 (R19): a window onto a light well or an air shaft stays as drawn (W5 never acts)
        if o.get("tall_window"):
            state, why = "tall", "a tall window (decided)"
        elif given:
            state, why = "keep", f"the documents fix it: {given}"
        elif front:
            state, why = "keep", f"{', '.join(front)} stands in front of it (the piece keeps the sill)"
        elif rtype in TALL_GARDEN_ROOMS and not (plan.onto_open_air(o, room_id) or _onto_garden(plan, o, out)):
            state, why = "keep", f"a {rtype} window onto no terrace or garden"
        elif (sill - new_sill) + (new_head - head) < TALL_MIN_GROW_M:
            state, why = "tall", f"near full height already (sill {sill:.2f} m, head {head:.2f} m)"
        else:
            state, why = "grow", f"sill {sill:.2f} -> {new_sill:.2f} m, head {head:.2f} -> {new_head:.2f} m"
        g = next((g for g in groups if G.angle_difference_deg(g["facing_deg"], deg) < FACADE_ANGLE_DEG), None)
        if g is None:
            g = {"facing_deg": round(deg, 1), "windows": []}
            groups.append(g)
        g["windows"].append({"id": o["id"], "state": state, "why": why})
    for g in groups:
        states = {w["state"] for w in g["windows"]}
        keep = [w for w in g["windows"] if w["state"] == "keep"]
        if keep:
            g["state"] = "keep"
            g["why"] = "; ".join(f"{w['id']}: {w['why']}" for w in keep) + (
                " (its facade keeps one window language)" if "grow" in states else "")
        else:
            g["state"] = "grow" if "grow" in states else "tall"
            g["why"] = "; ".join(f"{w['id']}: {w['why']}" for w in g["windows"])
    return groups


def _onto_garden(plan: Plan, o: dict, out) -> bool:
    """Whether window ``o`` looks onto a drawn outdoor space (a terrace, a garden area) of its level just outside."""
    w = plan.walls.get(o.get("wall_id"))
    reach = float((w or {}).get("thickness") or 0.2) / 2.0 + 0.5
    p = (float(o["center"][0]) + out[0] * reach, float(o["center"][1]) + out[1] * reach)
    try:
        return outdoor_space_at(plan.b, p, o.get("level_id"))
    except (ImportError, KeyError, TypeError, ValueError):
        return False


def _over_drop(plan: Plan, o: dict, room_id: str) -> bool:
    """Whether window ``o`` lies on a floor ``architect_rules.LIMITS["sill_drop_m"]`` or more over the ground (W3's
    rule) and opens onto no terrace or balcony of its floor."""
    from wenart.blender import architect_rules as RULES

    lv = plan.levels.get(o.get("level_id")) or {}
    drop = float(lv.get("elevation") or 0.0) - RULES._ground_z(plan.b)
    return drop >= RULES.LIMITS["sill_drop_m"] and not plan.onto_open_air(o, room_id)


def _refit_window_decor(plan: Plan, o: dict, was: tuple, now: tuple, reason: str) -> list[str]:
    """The curtains and blinds the decor stage hung at window ``o`` (``window_id``) follow its new sill and head
    (``was`` / ``now``: ``(sill, head)`` over the floor; a decor item's ``center[2]`` is its bottom over the floor): a
    curtain rod as far over the new head as over the old one, the curtain down to the floor as before or as far
    under the new sill; a blind's roller over the new head, drawn down the same share of the window."""
    out = []
    top = min(plan.ceiling(o.get("level_id")), plan.top(o)) - WINDOW_DECOR_CLEAR_M
    (s0, h0), (s1, h1) = was, now
    for d in plan.b.get("decor") or []:
        kind = str(d.get("type") or "")
        if d.get("window_id") != o["id"] or kind not in ("curtain", "blind") or not d.get("center") or \
                len(d["center"]) < 3 or not d.get("size") or len(d["size"]) < 3:
            continue
        bottom, size = float(d["center"][2]), float(d["size"][2])
        new_top = min(h1 + max(0.0, bottom + size - h0), top)
        if kind == "curtain":
            new_bottom = bottom if bottom <= 0.05 else max(0.01, s1 - max(0.0, s0 - bottom))
        else:
            share = size / max(h0 - s0, 1e-6)
            new_bottom = new_top - share * (h1 - s1)
        if new_top - new_bottom < 0.3:
            continue
        placed = {"center": list(d["center"]), "size": list(d["size"])}
        c, s = list(d["center"]), list(d["size"])
        c[2], s[2] = round(new_bottom, 3), round(new_top - new_bottom, 3)
        d["center"], d["size"] = c, s
        d["adjusted_by_ai"] = {"by": "architect", "reason": f"follows the tall window {o['id']} ({reason})",
                               "was": placed}
        out.append(d.get("id") or kind)
    return out


def act_tall_window(plan: Plan, key: str, ans: dict, room_id: str):
    """W5: the room's windows of every facade that may grow (``tall_window_groups``) become tall windows
    (``tall_target``: sill ``TALL_SILL_M``, head ``LINTEL_M`` under the ceiling or the roof); the drawn width and
    position stay, ``drawn_sill_height`` / ``drawn_height`` are kept, the window carries ``tall_window`` and
    ``adjusted_by_ai``; over a drop it gets the house's guard (``act_french_window``'s, ``GUARD_TOP_M``), and its
    curtains and blinds follow (``_refit_window_decor``)."""
    if room_id not in plan.room:
        return False, f"no room {room_id}"
    groups = tall_window_groups(plan, room_id)
    done, kept = [], []
    for g in groups:
        if g["state"] != "grow":
            if g["state"] == "keep":
                kept.append(g["why"])
            continue
        for rec in g["windows"]:
            if rec["state"] != "grow":
                continue
            o = plan.openings[rec["id"]]
            was = _sill_head(o, plan.top(o))
            sill, head = tall_target(plan, o)
            _keep_drawn(o, "sill_height", "height")
            o["sill_height"], o["height"] = round(sill, 3), round(head - sill, 3)
            guard = _over_drop(plan, o, room_id) and sill + 1e-6 < GUARD_TOP_M
            reason = (f"a tall window: sill {was[0]:.2f} -> {sill:.2f} m (a {TALL_SILL_M:.2f} m upstand), head "
                      f"{was[1]:.2f} -> {head:.2f} m ({LINTEL_M:.2f} m lintel under the ceiling or the roof); the "
                      f"documents give no sill or head, the drawn width {float(o.get('width') or 0):.2f} m and the "
                      f"position stay")
            if guard:
                o["guard"] = {"top_m": GUARD_TOP_M, "kind": "balustrade",
                              "reason": f"the answer to {key}: a tall window over a drop"}
                reason += f"; a guard {GUARD_TOP_M:.2f} m high across it (an upper floor over a drop)"
            o["tall_window"] = {"sill_m": round(sill, 3), "head_m": round(head, 3), "was": [round(was[0], 3),
                                round(was[1], 3)], "facing_deg": g["facing_deg"], "guard": guard}
            _mark(o, "adjusted_by_ai", key, ans, reason)
            decor = _refit_window_decor(plan, o, was, (sill, head), reason)
            done.append(f"{o['id']} sill {was[0]:.2f} -> {sill:.2f} m, head {was[1]:.2f} -> {head:.2f} m"
                        + (" (guard)" if guard else "") + (f" ({', '.join(decor)} follow)" if decor else ""))
    if not done:
        if any(g["state"] == "tall" for g in groups) and not kept:
            return True, f"{room_id}: its windows are tall already"
        return False, f"{room_id}: no facade may get tall windows" + (f" ({'; '.join(kept)})" if kept else "")
    text = f"{room_id}: tall windows: " + "; ".join(done)
    if kept:
        text += f" (kept: {'; '.join(kept)})"
    return True, text


# --------------------------------------------------------------------------
# Carrying the answers out
# --------------------------------------------------------------------------

def centre_of(plan: Plan, element: str):
    if element in plan.room:
        poly = plan.room[element]["polygon"]
        return sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
    if element in plan.openings:
        return tuple(plan.openings[element]["center"][:2])
    return None


def act_door_frames(plan: Plan, key: str, ans: dict, door_id: str, frame: str):
    """D7 (29 Oct 2026, UL122): the door's frame decision (``frame_decision``: ``frameless`` or not, who decided, the
    answer key, the reason); ``looks.frameless_reason`` builds a concealed door on a flush leaf only, and the
    architect's own default never takes a frame away."""
    o = plan.openings.get(door_id)
    if o is None or o.get("type") != "door":
        return False, f"no door {door_id}"
    if frame not in ("framed", "frameless"):
        return False, f"{door_id}: unknown frame {frame!r}"
    reason = (f"{door_id}: a concealed frameless flush door" if frame == "frameless" else
              f"{door_id}: framed (a jamb lining, a head and an architrave on its indoor faces)")
    o["frame_decision"] = {"frameless": frame == "frameless", "by": ans.get("by", "user"), "key": key,
                           "answer": ans.get("answer"), "reason": reason}
    return True, reason


def act_door_state(plan: Plan, key: str, ans: dict, door_id: str, state: str):
    """D9 (29 Oct 2026, UL127): the door's leaf state. The architect's own default (open) only records the decision
    (``state_decision``: the build's rule opens it, ajar where its leaf is stopped); an answer of the AI or the user
    fixes it (``open_state``, which ``door_states`` takes as the documents', still checked against the pieces)."""
    from wenart.blender import door_states as DS

    o = plan.openings.get(door_id)
    if o is None or o.get("type") != "door":
        return False, f"no door {door_id}"
    if state not in DS.STATES:
        return False, f"{door_id}: unknown door state {state!r}"
    by = ans.get("by", "user")
    reason = f"{door_id}: {state}" + (" (the default: every interior door open, UL127)" if by == "architect" else "")
    o["state_decision"] = {"state": state, "by": by, "key": key, "answer": ans.get("answer"), "reason": reason}
    if by != "architect" or state != "open":
        o["open_state"] = state
    return True, reason


def act_wardrobe_fronts(plan: Plan, key: str, ans: dict, room_id: str, kind: str):
    """D8 (29 Oct 2026, UL120, UL125): the fronts of a walk-in dressing room's wardrobes (``room["wardrobe_fronts"]``:
    ``kind``, who decided, the answer key; ``wardrobe_fronts.walk_in_front`` reads it)."""
    from wenart.blender import wardrobe_fronts as WF

    room = plan.room.get(room_id)
    if room is None:
        return False, f"no room {room_id}"
    if kind not in WF.CHOICES:
        return False, f"{room_id}: unknown wardrobe front {kind!r}"
    reason = f"{room_id}: {WF.FRONT_WHAT[kind]}"
    room["wardrobe_fronts"] = {"kind": kind, "by": ans.get("by", "user"), "key": key, "answer": ans.get("answer"),
                               "reason": reason}
    return True, reason


def resolve(plan: Plan, element: str, where: Optional[dict]) -> Optional[str]:
    """The element an answer names (``resolve_how``'s element; None when nothing is there)."""
    return resolve_how(plan, element, where)[0]


PLACE_KINDS = ("room", "window", "door", "opening")


def resolve_how(plan: Plan, element: str, where: Optional[dict]) -> tuple[Optional[str], Optional[str]]:
    """``(element, how)`` of an answer: its id (``how`` "id"), when it is still where the answer saw it (``where``,
    within ``WHERE_TOL_M``); else (ids change between readings of the plan) the room or opening of the same level at or
    nearest to ``where`` (within 1 m; ``how`` "place"); ``(None, None)`` when nothing is there. 27 Nov 2026 (audit
    rule R02): an answer found "by place" is carried out only when its signature says it is the same element
    (``replay_check``)."""
    here = centre_of(plan, element)
    if here is None and (not isinstance(where, dict) or where.get("kind") not in PLACE_KINDS):
        return element, "id"            # a wall, a piece, a tree, a platform, the plan: by its id
    if here is not None:
        if not isinstance(where, dict) or not where.get("centre") or (
                G.distance(here, where["centre"][:2]) <= WHERE_TOL_M
                and where.get("level_id") in (None, (plan.room.get(element) or plan.openings.get(element) or {})
                                              .get("level_id"))):
            return element, "id"
    if not isinstance(where, dict) or not where.get("centre"):
        return None, None
    cx, cy = where["centre"][:2]
    lid = where.get("level_id")
    if where.get("kind") == "room":
        r = plan.room_at((cx, cy), lid)
        # the room at the place is the named one itself (its outline changed, its centre moved): found by id
        return (r["id"], "id" if r["id"] == element else "place") if r else (None, None)
    best = None
    for o in plan.openings.values():
        if o.get("level_id") == lid and where.get("kind") in (None, o.get("type")):
            d = G.distance(o["center"], (cx, cy))
            if d <= 1.0 and (best is None or d < best[0]):
                best = (d, o["id"])
    return (best[1], "id" if best[1] == element else "place") if best else (None, None)


# --------------------------------------------------------------------------
# 27 Nov 2026 (audit rule R02, lesson UL396; real06: 112 answers of 25-30 Oct and real10: 317 of 2 Nov were replayed
# on readings of 26 Nov, re-targeted by place onto other elements: AI.french_window:d_L1_011, a '1.98 m outside door',
# put a guard across the balcony door d_L1_002; E1:d_L0_024's door_to_window made real10's mirror balcony door d_L0_025
# a window): an answer carries the signature of the element it was given for, and a replayed answer is carried out
# only when its question is raised again for the element it resolves to and the signature matches. A stale answer is
# never carried out; it is logged and shown, and the AI architect decides again (the user is not asked again).
# --------------------------------------------------------------------------

SIG_VERSION = 1
SIG_WIDTH_TOL_M = 0.10          # an opening's width: the same within this
SIG_WALL_TOL_DEG = 15.0         # its host wall's direction (mod 180)
SIG_NORMAL_TOL_DEG = 45.0       # its outward normal (an inside opening has none)
SIG_AREA_TOL = 0.25             # a room's or an outdoor space's area: the same within this share
SIG_SIZE_TOL_M = 0.10           # a piece's two sizes
SIG_LENGTH_TOL_M = 0.30         # a wall's length
SIG_LANDING_PROBE_M = 0.50      # what an outer opening lands on is looked for this far out of its wall face
SIG_LANDING_TOL_M = 0.30


def _fold(text) -> str:
    """A label as the signature compares it: ASCII, lower case, single spaces (Turkish dotless i read as i)."""
    import unicodedata

    s = str(text or "").replace("ı", "i").replace("İ", "I")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def _room_text(room: Optional[dict]) -> str:
    """One side of an opening in a signature: ``outside``, else ``<drawn type>|<label>`` (an open-air room keeps its
    type: a balcony room is something to step onto)."""
    if room is None:
        return "outside"
    rtype = str(room.get("drawn_type") or room.get("room_type") or "")
    return f"{rtype}|{_fold(room.get('label') or room.get('name') or '')}"


def element_kind(plan: Plan, element: str) -> Optional[str]:
    """``room``, ``door`` / ``window`` / ``opening`` (as drawn: ``drawn_type``), ``piece``, ``space``, ``wall`` or
    None (pure)."""
    if element in plan.room:
        return "room"
    if element in plan.openings:
        o = plan.openings[element]
        return str(o.get("drawn_type") or o.get("type") or "opening")
    if _piece(plan, element) is not None:
        return "piece"
    if _space(plan, element) is not None:
        return "space"
    if element in plan.walls:
        return "wall"
    return None


def _deg(v) -> float:
    return math.degrees(math.atan2(v[1], v[0])) % 360.0


def opening_outward(plan: Plan, o: dict) -> Optional[tuple]:
    """``(normal, inside room, mid point)`` of an opening with the outside (no room, or an open-air room) on exactly
    one side, the normal pointing out; None for an inside opening or one without its wall (pure)."""
    w = plan.walls.get(o.get("wall_id"))
    sides = window_sides(plan, o)
    if w is None or len(sides) != 2:
        return None
    out = [Plan.is_outside(r) for r in sides]
    if out[0] == out[1]:
        return None
    a, u, _ = plan.axis(w)
    n = (-u[1], u[0]) if out[0] else (u[1], -u[0])
    t = plan.t_of(w, o["center"])
    return n, sides[1] if out[0] else sides[0], (a[0] + u[0] * t, a[1] + u[1] * t)


def landing_outside(plan: Plan, o: dict) -> Optional[dict]:
    """What an outer opening steps onto at its floor (``site.landing_at``: an open-air room that is no void, an outdoor
    space os_*, a platform), probed ``SIG_LANDING_PROBE_M`` out of its wall face; None for nothing (or an inside
    opening). Pure; never raises."""
    got = opening_outward(plan, o)
    if got is None:
        return None
    n, room, mid = got
    w = plan.walls.get(o.get("wall_id")) or {}
    reach = float(w.get("thickness") or 0.2) / 2.0 + SIG_LANDING_PROBE_M
    probe = (mid[0] + n[0] * reach, mid[1] + n[1] * reach)
    floor = room_floor(plan, room)
    if floor is None:
        floor = float((plan.levels.get(o.get("level_id")) or {}).get("elevation") or 0.0)
    try:
        from wenart.blender import site as S
        return S.landing_at(plan.b, o.get("level_id"), probe, floor, tol=SIG_LANDING_TOL_M)
    except Exception:  # noqa: BLE001 - no landing test: nothing is claimed
        return None


def element_signature(plan: Plan, rule: str, element: str, key: Optional[str] = None) -> dict:
    """What an answer was given for (pure; R02): the rule, the element's kind and level and, by kind, an opening's host
    wall direction, outward normal, the rooms on both sides (their drawn types and labels), what it lands on and its
    width; a room's type, label and area; a piece's type, room and sizes; an outdoor space's kind and area; a wall's
    direction and length. Drawn values (``drawn_type``, ``drawn_width``, ``drawn_wall_id``, ``drawn_center``) are used
    where an answer changed them, so the signature of an element stays the same while answers are carried out."""
    sig: dict = {"v": SIG_VERSION, "rule": rule, "key": key or f"{rule}:{element}",
                 "kind": element_kind(plan, element)}
    if element in plan.room:
        r = plan.room[element]
        sig.update(level=r.get("level_id"), room=_room_text(r), area=round(room_area(r), 2))
        return sig
    if element in plan.openings:
        o = plan.openings[element]
        at = dict(o, wall_id=o.get("drawn_wall_id") or o.get("wall_id"), center=o.get("drawn_center") or o.get("center"))
        w = plan.walls.get(at.get("wall_id"))
        width = o.get("drawn_width") if o.get("drawn_width") is not None else o.get("width")
        sig.update(level=o.get("level_id"), width=round(float(width or 0.0), 3))
        if w is not None and at.get("center"):
            _a, u, _l = plan.axis(w)
            sig["wall_deg"] = round(_deg(u) % 180.0, 1)
            sig["sides"] = sorted(_room_text(r) for r in window_sides(plan, at))
            got = opening_outward(plan, at)
            sig["out_deg"] = round(_deg(got[0]), 1) if got else None
            if got:
                land = landing_outside(plan, at)
                sig["outside"] = str(land.get("kind")) if land else "air"
        return sig
    f = _piece(plan, element)
    if f is not None:
        fp = f.get("drawn_footprint") if isinstance(f.get("drawn_footprint"), dict) else (f.get("footprint") or {})
        size = sorted(round(float(v), 2) for v in (fp.get("size") or [])[:2])
        sig.update(level=f.get("level_id"), type=str(f.get("drawn_type") or f.get("type") or ""),
                   room=_room_text(plan.room.get(f.get("room_id"))) if f.get("room_id") in plan.room else None,
                   size=size)
        return sig
    s = _space(plan, element)
    if s is not None:
        poly = s.get("polygon") or []
        sig.update(level=s.get("level_id"), space=str(s.get("kind") or ""),
                   area=round(abs(G.polygon_area(poly)), 2) if len(poly) >= 3 else None)
        return sig
    if element in plan.walls:
        w = plan.walls[element]
        _a, u, length = plan.axis(w)
        sig.update(level=w.get("level_id"), wall_deg=round(_deg(u) % 180.0, 1), length=round(length, 2))
    return sig


def _angle_off(a: float, b: float, period: float) -> float:
    d = abs(float(a) - float(b)) % period
    return min(d, period - d)


def signature_diff(stored: dict, now: dict) -> list[str]:
    """What differs between the signature an answer carries and the element's signature now (pure; [] = the same
    element). Only the fields both have are compared, each within its tolerance (``SIG_*``)."""
    out = []

    def both(k):
        return k in stored and k in now

    for k in ("kind", "level", "outside", "space", "type"):
        if both(k) and stored[k] is not None and now[k] is not None and stored[k] != now[k]:
            out.append(f"{k} {stored[k]} -> {now[k]}")
    if both("wall_deg") and _angle_off(stored["wall_deg"], now["wall_deg"], 180.0) > SIG_WALL_TOL_DEG:
        out.append(f"host wall direction {stored['wall_deg']:.0f} -> {now['wall_deg']:.0f} deg")
    if both("out_deg"):
        if (stored["out_deg"] is None) != (now["out_deg"] is None):
            out.append("an outer opening -> an inside one" if now["out_deg"] is None else
                       "an inside opening -> an outer one")
        elif stored["out_deg"] is not None and _angle_off(stored["out_deg"], now["out_deg"], 360.0) > SIG_NORMAL_TOL_DEG:
            out.append(f"outward normal {stored['out_deg']:.0f} -> {now['out_deg']:.0f} deg")
    if both("sides") and list(stored["sides"] or []) != list(now["sides"] or []):
        out.append(f"rooms on its sides {' / '.join(stored['sides'] or [])} -> {' / '.join(now['sides'] or [])}")
    if both("room") and stored["room"] is not None and now["room"] is not None and stored["room"] != now["room"]:
        out.append(f"room {stored['room']} -> {now['room']}")
    if both("width") and abs(float(stored["width"] or 0) - float(now["width"] or 0)) > SIG_WIDTH_TOL_M + 1e-9:
        out.append(f"width {float(stored['width'] or 0):.2f} -> {float(now['width'] or 0):.2f} m")
    if both("length") and abs(float(stored["length"] or 0) - float(now["length"] or 0)) > SIG_LENGTH_TOL_M + 1e-9:
        out.append(f"length {float(stored['length'] or 0):.2f} -> {float(now['length'] or 0):.2f} m")
    if both("area") and stored["area"] and now["area"] and \
            abs(float(stored["area"]) - float(now["area"])) > SIG_AREA_TOL * max(float(stored["area"]), 1e-6):
        out.append(f"area {float(stored['area']):.1f} -> {float(now['area']):.1f} m2")
    if both("size") and len(stored["size"] or []) == len(now["size"] or []) == 2 and any(
            abs(float(x) - float(y)) > SIG_SIZE_TOL_M + 1e-9 for x, y in zip(stored["size"], now["size"])):
        out.append(f"size {stored['size']} -> {now['size']} m")
    return out


def answer_id(ans: dict) -> str:
    """A short fingerprint of one answer (its choice, parameters, author, date, place and words; pure): a new answer
    names the stale answer it replaces by it (``replaces``)."""
    import hashlib

    keep = {k: ans.get(k) for k in ("option", "params", "by", "date", "where", "answer")}
    return hashlib.sha1(json.dumps(keep, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:12]


def stale_summary(key: str, ans: dict, why: str, target: Optional[str] = None, how: Optional[str] = None) -> dict:
    """What the report and the AI architect see of a stale answer (pure); ``how`` (round 3b): how it resolved to
    ``target`` (``id``: its own id where it saw it; ``place``: another element at its old place)."""
    return {"key": key, "id": answer_id(ans), "by": ans.get("by", "user"), "option": ans.get("option") or "keep",
            "choice": ans.get("choice") or ans.get("option") or "keep", "params": dict(ans.get("params") or {}),
            "date": ans.get("date"), "answer": ans.get("answer"), "why": why, "element": target,
            "signed": isinstance(ans.get("signature"), dict), **({"how": how} if how else {})}


UNSIGNED_SINCE = "27 Nov 2026"


def unsigned_text(element: str, ans: dict) -> str:
    """Why an unsigned machine answer is not replayed (audit fix round 3b, item 8; pure)."""
    who = {"ai": "the AI architect", "argus": "Argus, the auditor", "architect": "the architect's default"}.get(
        str(ans.get("by") or ""), f"'{ans.get('by')}'")
    return (f"an answer of {who} that carries no signature of its element ({element}): a machine answer is replayed only "
            f"with its signature (since {UNSIGNED_SINCE}), never by its id alone; the AI architect decides again")


def replay_check(plan: Plan, key: str, ans: dict, retire_unsigned: bool = False) -> dict:
    """``{"target", "how", "stale", "params"}`` of an answer that is not the architect's own default of this run (pure;
    R02): the element it resolves to (``resolve_how``), why it is stale (or None) and its parameters for this reading:
    an answer re-targeted by place without a signature is stale (its element moved: the nearest element there is
    another one); an answer with a signature is stale when the element it resolves to differs from it
    (``signature_diff``).

    27 Nov 2026 (audit fix round 3b): ``params`` names the elements of this reading (``resolve_params``: an answer
    re-targeted by place acts on its target, every other element it names is found again or the answer is stale);
    ``retire_unsigned`` (the build's replay gate): a machine answer (not the user's) without a signature is stale
    whatever its id says (item 8: ids move between readings)."""
    rule, _sep, element = key.partition(":")
    where = ans.get("where") if isinstance(ans.get("where"), dict) else None
    target, how = resolve_how(plan, element, where)
    params = dict(ans.get("params") or {})
    out = {"target": target, "how": how, "stale": None, "params": params}
    if target is None:
        return out
    sig = ans.get("signature") if isinstance(ans.get("signature"), dict) else None
    if sig is None and retire_unsigned and ans.get("by", "user") != "user":
        out["stale"] = unsigned_text(element, ans)
        return out
    if how == "place" and sig is None:
        c = (where or {}).get("centre") or [0, 0]
        out["stale"] = (f"{element} is no longer where the answer saw it ({where.get('kind')} at {float(c[0]):.2f}, "
                        f"{float(c[1]):.2f} on {where.get('level_id')}); {target} there is not shown to be the same "
                        f"element (the answer carries no signature)")
        return out
    if sig is not None:
        diff = signature_diff(sig, element_signature(plan, rule, target, key))
        if diff:
            out["stale"] = f"{target} is not the element the answer was given for: {'; '.join(diff)}"
            return out
    out["params"], why = resolve_params(plan, rule, element, target, how, params, sig)
    if why:
        out["stale"] = why
    return out


# --------------------------------------------------------------------------
# 27 Nov 2026 (audit fix round 3b, item 2; the reviewer's exp6: an answer re-targeted by place onto d2 was checked on d2
# and carried out on d1, the element its params still named): the other elements an answer names (its params) are part
# of what it was given for. An open point's signature keeps theirs (``refs``: kind, level, place and their own
# signature); a replayed answer re-targeted by place acts on its target, and every other element it names is found
# again (by id where it still is that element, else by place) or the answer is stale.
# --------------------------------------------------------------------------

REF_PARAMS = ("room_id", "window_id", "door_id", "piece_id", "space_id", "opening_id", "other_id", "away_from")
REF_PLACE_M = 1.0               # an element an answer names, found again by place: of its kind within this of its place


def ref_ids(value) -> list[str]:
    """The element ids a parameter holds (one id, a comma-separated list or a list; pure)."""
    if isinstance(value, str):
        return [x.strip() for x in value.split(",") if x.strip()]
    if isinstance(value, (list, tuple)):
        return [str(x).strip() for x in value if isinstance(x, str) and str(x).strip()]
    return []


def element_spot(plan: Plan, element: str) -> Optional[tuple]:
    """Where an element stands in plan, as drawn (pure): a room's vertex mean, an opening's drawn centre, a piece's drawn
    footprint centre, an outdoor space's centroid, a wall's middle; None when it is not in the plan."""
    try:
        if element in plan.room:
            return centre_of(plan, element)
        if element in plan.openings:
            o = plan.openings[element]
            c = o.get("drawn_center") or o.get("center")
            return (float(c[0]), float(c[1])) if c else None
        f = _piece(plan, element)
        if f is not None:
            fp = f.get("drawn_footprint") if isinstance(f.get("drawn_footprint"), dict) else (f.get("footprint") or {})
            c = fp.get("center")
            return (float(c[0]), float(c[1])) if c else None
        s = _space(plan, element)
        if s is not None and len(s.get("polygon") or []) >= 3:
            return tuple(G.polygon_centroid(s["polygon"])[:2])
        if element in plan.walls:
            a, u, length = plan.axis(plan.walls[element])
            return a[0] + u[0] * length / 2.0, a[1] + u[1] * length / 2.0
    except (TypeError, ValueError, IndexError, KeyError, ZeroDivisionError):
        return None
    return None


def ref_signature(plan: Plan, rule: str, element: str) -> Optional[dict]:
    """The signature an answer keeps of another element it names (pure): ``element_signature`` without the rule and
    key, with the element's place (``centre``); None for an element not in the plan."""
    if element_kind(plan, element) is None:
        return None
    sig = {k: v for k, v in element_signature(plan, rule, element).items() if k not in ("v", "rule", "key")}
    spot = element_spot(plan, element)
    if spot is not None:
        sig["centre"] = [round(float(spot[0]), 3), round(float(spot[1]), 3)]
    return sig


def option_refs(plan: Plan, rule: str, element: str, options) -> dict:
    """``{id: ref_signature}`` of every element other than ``element`` that the parameters of ``options`` (option
    dicts or bare params) name (pure)."""
    ids = set()
    for opt in options or []:
        params = (opt.get("params") if "params" in opt else opt) if isinstance(opt, dict) else None
        for k, v in (params or {}).items():
            if k in REF_PARAMS:
                ids |= {i for i in ref_ids(v) if i != element}
    out = {}
    for i in sorted(ids):
        try:
            got = ref_signature(plan, rule, i)
        except Exception:  # noqa: BLE001 - an element the signature cannot read: no ref (the answer is checked by id)
            got = None
        if got:
            out[i] = got
    return out


def _near_of_kind(plan: Plan, kind: Optional[str], level, c, reach: float) -> list[tuple[float, str]]:
    """``[(distance, id)]`` of the elements of ``kind`` on ``level`` (any level when None) within ``reach`` of ``c``,
    nearest first (pure)."""
    if kind == "room":
        items = [(i, r) for i, r in plan.room.items()]
    elif kind in ("door", "window", "opening"):
        items = [(i, o) for i, o in plan.openings.items()
                 if str(o.get("drawn_type") or o.get("type") or "opening") == kind]
    elif kind == "piece":
        items = [(str(f["id"]), f) for f in plan.b.get("furniture") or [] if f.get("id")]
    elif kind == "space":
        site = plan.b.get("site") if isinstance(plan.b.get("site"), dict) else {}
        items = [(str(s["id"]), s) for s in site.get("outdoor_spaces") or [] if s.get("id")]
    elif kind == "wall":
        items = list(plan.walls.items())
    else:
        items = []
    out = []
    for i, el in items:
        if level is not None and el.get("level_id") != level:
            continue
        if kind == "piece":
            fp = el.get("drawn_footprint") if isinstance(el.get("drawn_footprint"), dict) else (el.get("footprint") or {})
            here = tuple(fp["center"][:2]) if fp.get("center") else None
        else:
            here = element_spot(plan, i)
        if here is None:
            continue
        d = G.distance(here, c[:2])
        if d <= reach:
            out.append((d, i))
    return sorted(out)


def find_ref(plan: Plan, rule: str, element: str, stored: dict) -> Optional[str]:
    """The element of this reading that is the one an answer named ``element`` (pure): ``element`` itself where its
    signature still matches (and it stands within ``WHERE_TOL_M`` of its kept place), else the nearest element of its
    kind on its level within ``REF_PLACE_M`` of that place whose signature matches; None when none is."""
    def same(i: str) -> bool:
        try:
            return not signature_diff(stored, element_signature(plan, rule, i))
        except Exception:  # noqa: BLE001 - an element the signature cannot read is not shown to be the same
            return False

    c = stored.get("centre")
    if element_kind(plan, element) is not None and same(element):
        here = element_spot(plan, element)
        if not c or here is None or G.distance(here, c[:2]) <= WHERE_TOL_M:
            return element
    if not c:
        return None
    return next((i for _d, i in _near_of_kind(plan, stored.get("kind"), stored.get("level"), c, REF_PLACE_M)
                 if i != element and same(i)), None)


def resolve_params(plan: Plan, rule: str, element: str, target: str, how: Optional[str], params: dict,
                   sig: Optional[dict]) -> tuple[dict, Optional[str]]:
    """``(params, why_stale)`` of a replayed answer on this reading (pure): every element id in its parameters
    (``REF_PARAMS``) equal to its own element becomes the element it resolves to (``target``: an answer re-targeted by
    place acts on its target); every other one is found again (``find_ref`` with the signature's ``refs``); without a
    kept signature of it, an answer found by its id keeps the ids that are still in the plan, one re-targeted by place
    cannot confirm them. ``why_stale`` says which element could not be found again (the answer is then stale)."""
    refs = sig.get("refs") if isinstance(sig, dict) and isinstance(sig.get("refs"), dict) else {}
    out = {}
    for k, v in (params or {}).items():
        ids = ref_ids(v) if k in REF_PARAMS else []
        if not ids:
            out[k] = v
            continue
        got = []
        for i in ids:
            if i == element:
                got.append(target)
                continue
            stored = refs.get(i)
            if isinstance(stored, dict):
                new = find_ref(plan, rule, i, stored)
                if new is None:
                    return dict(params), (f"its {k} {i} is not found again in this reading (no {stored.get('kind')} that "
                                          f"matches it at or near its place)")
                got.append(new)
            elif how == "place":
                return dict(params), (f"it was found again by place ({target} for {element}); its {k} {i} cannot be "
                                      f"confirmed (the answer keeps no signature of it)")
            elif element_kind(plan, i) is None:
                return dict(params), f"its {k} {i} is not in this reading"
            else:
                got.append(i)
        out[k] = got if isinstance(v, (list, tuple)) else (", ".join(got) if len(ids) > 1 or "," in str(v) else got[0])
    return out, None


def stamp_signatures(building: dict, questions: list) -> None:
    """Every open point of a review gets the signature of its element (``element_signature``, in place; R02): the AI
    architect's and the architect's answers copy it, so a later reading can tell whether the answer still fits.
    27 Nov 2026 (round 3b, item 2): with the signatures of the other elements its options name (``refs``)."""
    plan = None
    for q in questions or []:
        for a in q.get("answers") or []:
            if not a.get("open") or a.get("signature"):
                continue
            if plan is None:
                plan = Plan(building)
            try:
                sig = element_signature(plan, q["id"], str(a["element"]))
                refs = option_refs(plan, q["id"], str(a["element"]), a.get("options"))
                if refs:
                    sig["refs"] = refs
                a["signature"] = sig
            except Exception:  # noqa: BLE001 - an element the signature cannot read: the answer goes without one
                continue


# --------------------------------------------------------------------------
# The ways between the rooms: no answer cuts one (31 Oct 2026, real06 run 20261030-224530-full: the AI made the only
# passage between the living room and the kitchen a serving hatch; the kitchen, its stair and the whole upper floor
# were cut off from the entrance, and C1 then asked about 11 of 12 rooms)
# --------------------------------------------------------------------------

def _stair_piece(f: dict) -> bool:
    return ST.structure_type(f) in ("stair", "stairs", "staircase")


def walk_signature(building: dict) -> tuple:
    """What a person walks through between rooms (pure): every door and passage (its type, wall, place and width) and
    every stair piece; an answer that changes none of them cannot cut a way."""
    doors = sorted((str(o.get("id")), json.dumps([o.get("type"), o.get("level_id"), o.get("wall_id"), o.get("center"),
                                                  o.get("width"), o.get("line"), bool(o.get("virtual"))], default=str))
                   for o in building.get("openings") or [] if o.get("type") in ("door", "opening"))
    stairs = sorted((str(f.get("id")), json.dumps([f.get("type"), f.get("build"), f.get("room_id"), f.get("level_id"),
                                                   f.get("footprint"), f.get("stair")], sort_keys=True, default=str))
                    for f in building.get("furniture") or [] if _stair_piece(f))
    return tuple(doors), tuple(stairs)


def walk_snapshot(building: dict) -> dict:
    """What an answer may change of the ways between rooms, kept to put back: the openings list and a copy of each
    door and passage (a window is never a way), the furniture list and a copy of each stair, the site's entrances and
    the lengths of the lists of closed and merged openings."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    openings = building.get("openings") if isinstance(building.get("openings"), list) else None
    furniture = building.get("furniture") if isinstance(building.get("furniture"), list) else None
    ways = [o for o in openings or [] if o.get("type") in ("door", "opening")] + \
        [f for f in furniture or [] if _stair_piece(f)]
    return {"signature": walk_signature(building),
            "openings": list(openings) if openings is not None else None,
            "furniture": list(furniture) if furniture is not None else None,
            "copies": {id(x): copy.deepcopy(x) for x in ways},
            "entrances": list(site["entrances"]) if isinstance(site.get("entrances"), list) else None,
            "lists": {k: len(building[k]) if isinstance(building.get(k), list) else None
                      for k in ("openings_closed", "openings_merged")},
            "removed": len(site["entrances_removed"]) if isinstance(site.get("entrances_removed"), list) else None}


def walk_before(building: dict, snap: dict) -> dict:
    """The building as ``snap`` saw it (a view on the snapshot's copies; pure)."""
    view = dict(building)
    for k in ("openings", "furniture"):
        if snap[k] is not None:
            view[k] = [snap["copies"].get(id(x), x) for x in snap[k]]
    if isinstance(building.get("site"), dict) and snap["entrances"] is not None:
        view["site"] = dict(building["site"], entrances=snap["entrances"])
    return view


def walk_restore(building: dict, snap: dict, plan: Optional[Plan] = None) -> None:
    """Put the ways between rooms back as ``snap`` saw them (in place; the same opening and stair objects, their
    contents as they were): an answer that cut one is undone whole."""
    for k in ("openings", "furniture"):
        if snap[k] is None:
            continue
        for x in snap[k]:
            was = snap["copies"].get(id(x))
            if was is not None:
                x.clear()
                x.update(was)
        building[k] = list(snap[k])
    for k, n in snap["lists"].items():
        if n is None:
            building.pop(k, None)
        elif isinstance(building.get(k), list):
            building[k] = building[k][:n]
    site = building.get("site")
    if isinstance(site, dict):
        if snap["entrances"] is not None:
            site["entrances"] = list(snap["entrances"])
        if snap["removed"] is None:
            site.pop("entrances_removed", None)
        elif isinstance(site.get("entrances_removed"), list):
            site["entrances_removed"] = site["entrances_removed"][:snap["removed"]]
    if plan is not None:
        plan.openings = {o["id"]: o for o in building.get("openings") or []}


def walk_cut(building: dict, snap: dict) -> Optional[str]:
    """Why the change since ``snap`` is undone: it took away the only way between two rooms (``architect.cut_links``,
    on the whole house and, 27 Nov 2026 (R17), within each floor), or (27 Nov 2026, audit rule R02: real10's mirror
    balcony os_L0_balkon_mirror_1 lost its only door d_L0_025 to a stale door_to_window answer) the only door or passage
    onto an outdoor space (``lost_spaces``); None when every room and space still reaches what it reached (or nothing
    a person walks through changed)."""
    if walk_signature(building) == snap["signature"]:
        return None
    from wenart.blender import architect as AR      # lazy: architect imports this module
    before = walk_before(building, snap)
    cuts = AR.cut_links(before, building)
    lost = lost_spaces(before, building)
    if not cuts and not lost:
        return None
    return "; ".join(([AR.cut_text(cuts)] if cuts else []) + lost)


def space_ways(building: dict) -> dict:
    """``{outdoor space id: [door or passage ids]}`` (pure; R02): the doors and doorless openings (not virtual) that
    land on each outdoor space of the site (``landing_outside``) or that the space lists as its doors and are still a
    door or a passage."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    spaces = [s for s in site.get("outdoor_spaces") or [] if isinstance(s, dict) and s.get("id")]
    if not spaces:
        return {}
    plan = Plan(building)
    ways = {o["id"]: o for o in building.get("openings") or [] if o.get("type") in ("door", "opening")
            and not o.get("virtual")}
    out: dict = {s["id"]: sorted(str(d) for d in s.get("doors") or [] if d in ways) for s in spaces}
    for o in ways.values():
        land = landing_outside(plan, o)
        if land is not None and land.get("id") in out and o["id"] not in out[land["id"]]:
            out[land["id"]] = sorted(out[land["id"]] + [o["id"]])
    return out


def lost_spaces(before: dict, after: dict) -> list[str]:
    """The outdoor spaces (os_*) that ``after`` left with no door or passage while ``before`` had one (pure; R02)."""
    was, now = space_ways(before), space_ways(after)
    return [f"{', '.join(ids)} was the only way onto the outdoor space {sid}" for sid, ids in sorted(was.items())
            if ids and not now.get(sid)]


# --------------------------------------------------------------------------
# 27 Nov 2026 (audit rules R02 and R17): what the drawing says an opening is, and the premise checks of the answers
# that change a door, a window or a room
# --------------------------------------------------------------------------

# door size tags ('K1-80/210', 'K:90/210', 'CK3 260/240', '80/210'): ``wenart.ingest.tag_grammar`` (27 Nov 2026, R09)
# a size tag this high names a door: the one definition of the reader's tag grammar (round 5a4 review, point 6)
from wenart.ingest.tag_grammar import DOOR_HIGH_CM as DOOR_TAG_MIN_H_CM  # noqa: E402
NOT_DRAWN_RULES = ("inferred_door", "lift_door", "cut_span_door", "wide_gap", "glazed_facade", "framed_window",
                   "basement_footprint", "gap_behind_furniture", "door_over_window", "inferred_window", "no_glass")
WINDOW_RULES = ("framed_window", "glazed_facade", "door_over_window", "sliding_window", "window_block")


def _tag_cm(text, width=None) -> Optional[tuple[int, int]]:
    """``(width, height)`` in cm of a door size tag; a glued 'K290/210' (K2 + 90 or 2.90 m, TAGS-1) takes the reading
    nearest the door's own ``width`` (m)."""
    from wenart.ingest import tag_grammar as TG

    m = TG.door_size(text, 0)
    if m is not None and m.ambiguous and width:
        m = m.pick(width) or m
    return (m.w_cm, m.h_cm) if m else None


def door_tag(o: dict) -> Optional[tuple[float, float, str]]:
    """``(width, height, text)`` of the door size tag the documents give an opening (pure; R17 e): its ``door_tags``,
    or an evidence entry of a size tag ('K1-80/210', '90/210') at least ``DOOR_TAG_MIN_H_CM`` high; None without."""
    texts = [str(t) for t in o.get("door_tags") or []]
    for e in o.get("evidence") or []:
        if isinstance(e, dict) and (str(e.get("rule") or "").startswith("size_tag") or e.get("rule") in
                                    ("door_tag", "own_door_tag")):
            texts += [str(e.get(k)) for k in ("text", "tag") if e.get(k)]
    for t in texts:
        got = _tag_cm(t, o.get("width"))
        if got and got[1] >= DOOR_TAG_MIN_H_CM:
            return got[0] / 100.0, got[1] / 100.0, t.strip()
    return None


def drawn_door_evidence(o: dict) -> Optional[str]:
    """What says a door is drawn (pure; R17 a): its swing arc, its door block, its door size tag or its swing read
    from the drawing; None for a door the reading or a rule only inferred (a gap, a lift's landing door, a facade
    frame, a door the architect made). A drawn door is never made a window or a hatch."""
    if str(o.get("drawn_type") or o.get("type") or "") != "door" or o.get("lift_door") or o.get("virtual"):
        return None
    from wenart.ingest.generic import layer_names as LN

    for e in o.get("evidence") or []:
        if not isinstance(e, dict):
            continue
        rule = str(e.get("rule") or "")
        note = str(e.get("note") or "").lower()
        if rule.startswith("architect") or rule in NOT_DRAWN_RULES or note.startswith("unclassified gap"):
            continue
        ents = [x.strip().upper() for x in str(e.get("entity") or "").split(",")]
        if any(x.startswith("ARC:") for x in ents):
            return "its drawn swing arc"
        if any(x.startswith("INSERT:") for x in ents) and str(e.get("method") or "vector") == "vector":
            return "its door block"
        for name in str(e.get("block") or e.get("block_name") or "").split("/"):
            if name and LN.layer_role(name) == "door":
                return f"its door block '{name}'"
        if "leaf" in note and (e.get("door_layer") or LN.layer_role(str(e.get("layer") or "")) == "door"):
            return f"its leaves drawn on the door layer '{e.get('layer') or ''}'".replace(" ''", "")
    tag = door_tag(o)
    if tag:
        return f"its door size tag '{tag[2]}'"
    if o.get("operation_source") == "block_name":
        return "its door block"
    return None                 # a swing side alone is no drawn swing (the reading sets one for a door read from lines)


NOT_WINDOW_RULES = ("inferred_window", "no_glass", "gap_behind_furniture", "wide_gap", "inferred")
STROKES = ("LINE:", "LWPOLYLINE:", "POLYLINE:", "ARC:")


def window_evidence(o: dict) -> Optional[str]:
    """What says a window is drawn as a window (pure; R17 c): a window size tag, a window block or layer, frame or sash
    lines on a window layer, a glass hatch or the frame and glass strokes the reading's window rule read in its gap
    (round 3b: a HATCH counts); None for a
    window without any (no evidence, only inferred evidence, a gap of unclassified content) or one code made from a
    door or a gap (``drawn_type``). W2 never moves a window without it to a facade: it is read again as a passage."""
    from wenart.ingest.generic import layer_names as LN

    if str(o.get("drawn_type") or "window") != "window":
        return None
    raw = str(o.get("type_raw") or "").lower()
    if "unclassified gap" in raw:
        return None
    if not o.get("evidence"):
        return "a window record without evidence (taken as drawn)"     # a hand-made building: no reading to doubt
    if "window size tag" in raw or "window frame" in raw or "window block" in raw:
        return f"its {raw.split(',')[0]}"
    strokes = None
    for e in o.get("evidence") or []:
        if not isinstance(e, dict):
            continue
        rule = str(e.get("rule") or "")
        note = str(e.get("note") or "").lower()
        if rule.startswith("architect") or rule in NOT_WINDOW_RULES or note.startswith("unclassified gap"):
            continue
        if rule == "size_tag":
            got = _tag_cm(e.get("text") or e.get("tag"))
            if got is None or got[1] < DOOR_TAG_MIN_H_CM:
                return f"its window size tag '{e.get('text') or e.get('tag') or ''}'".replace(" ''", "")
        if rule in WINDOW_RULES:
            return f"its window frame lines ({rule})"
        for name in (str(e.get("layer") or ""), *str(e.get("block") or e.get("block_name") or "").split("/")):
            if name and LN.layer_role(name) == "window":
                return f"its window layer or block '{name}'"
        if "window layer" in note or "sash" in note:
            return "its sash lines on a window layer"
        entity = str(e.get("entity") or "")
        ents = [x.strip().upper() for x in entity.split(",")]
        if str(e.get("method") or "vector") != "vector" or entity.startswith("gap:"):
            continue
        if any(x.startswith("INSERT:") for x in ents):
            # 28 Nov 2026 (round 5a2, OPENINGS2-3; real15's sliding glass door block, 32 leaves on KAPI): a block is
            # window evidence only when its name or layer says window or most of its strokes lie on a window or
            # glass layer (``block_roles``, the reader's count); a block of a door's strokes is none
            if block_says(e) != "door":
                return "its window block"
            continue
        # 27 Nov 2026 (audit fix round 3b, item 12; real14 win_L6_015: the glass drawn as a HATCH in its gap lost W2's
        # move): a hatch the reading's window rule read in the gap is its glass
        if any(x.startswith("HATCH:") for x in ents):
            return "its glass hatch in the wall"
        if strokes is None and any(x.startswith(STROKES) for x in ents):
            strokes = "its frame and glass strokes in the wall"
    return strokes


def block_says(e: dict) -> Optional[str]:
    """What a block insert in an opening's evidence draws (pure; round 5a2, OPENINGS2-3): 'window' when its name or
    layer says window or most of its strokes lie on a window or glass layer, 'door' when most lie on a door layer (or
    its name says door), None when the reader recorded nothing (taken as before: a window block)."""
    from wenart.ingest.generic import layer_names as LN

    for name in [str(e.get("layer") or "")] + str(e.get("block") or e.get("block_name") or "").split("/"):
        roles = LN.layer_roles(name) if name else set()
        if "door" in roles and roles & {"window", "glass"}:
            continue                    # 5a3 (A4): a name of both kinds ('KAPI-PENCERE') says nothing about the kind
        if "window" in roles or "glass" in roles:
            return "window"
        if "door" in roles:
            return "door"
    counts = e.get("block_roles") if isinstance(e.get("block_roles"), dict) else {}
    total = sum(int(v) for v in counts.values())
    if not total:
        return None
    win = int(counts.get("window", 0)) + int(counts.get("glass", 0))
    door = int(counts.get("door", 0))
    if door * 2 > total:
        return "door"
    return "window" if win * 2 >= total or win >= door else None


def other_doors(plan: Plan, room_id: str, skip: str) -> list[str]:
    """The doors (type door, not virtual) other than ``skip`` that join ``room_id`` to a room or the outside (pure)."""
    out = []
    for o in plan.openings.values():
        if o["id"] == skip or o.get("type") != "door" or o.get("virtual"):
            continue
        if room_id in [(r or {}).get("id") for r in window_sides(plan, o)]:
            out.append(o["id"])
    return sorted(out)


NO_DAYLIGHT_TYPES = ("storage", "technical", "shaft", "closet", "store")
LIVED_IN_TYPES = ("living", "bedroom", "kitchen", "dining", "office", "study")


def premise_refusal_door_landing(o: dict) -> Optional[str]:
    """Why the door ``o`` is given no landing (pure), else None: only a drawn door (``drawn_door_evidence``) with a width
    inside the door range (``complete.landing_door_min_m`` to ``landing_door_max_m``)."""
    from wenart.blender import complete as C
    from wenart.blender.complete import landings as LA

    if not drawn_door_evidence(o):
        return f"{o.get('id')} has no drawn door evidence: only a drawn door is given a landing"
    return LA.door_range(o, C.params())


def premise_refusal(plan: Plan, rule: str, opt: str, target: Optional[str], params: dict, ans: dict) -> Optional[str]:
    """Why an answer that is not the user's is not carried out because what it rests on is not true in this reading
    (pure; 27 Nov 2026, audit rules R02 and R17, like ``c1_refusal``), else None:

    - ``door_to_window`` / ``pass_through`` on a drawn door (``drawn_door_evidence``): a drawn door is never made a
      window or a hatch; ``door_to_window`` (E1, O2) on an opening with something outside to step onto (an outdoor
      space, a balcony or terrace room, a platform at its floor: ``landing_outside``);
    - ``door_landing`` (F1) on a door with no drawn door evidence or a width outside the door range
      (``premise_refusal_door_landing``);
    - ``french_window`` on an opening onto such a landing at its floor: no drop, no guard;
    - ``move_window_to_outer_wall`` on a window between two rooms with no window evidence (``window_evidence``): never
      a new facade window the elevations do not show (it is read again as a passage);
    - ``retype_room``: each rule's own premise (``retype_premise``, audit fix round 3b, item 4): the daylight premise
      only for an answer that claims the room has no daylight (L1, the AI's own retype of a lived-in room to a room
      that needs none, an answer whose words say so), the size premise for R4, the width for R1, the missing anchor
      for R2, no type and no name for R5; and a retype to a type with an anchor piece (``architect.ANCHORS``: a bed, a
      sofa, a toilet, a counter) of a room whose drawn pieces hold none;
    - ``gap_to_door`` into rooms that another door already reaches (R17 f: no privacy door from an unclassified gap);
    - ``clear_basin`` of a drawn piece, and ``move_piece`` / ``clear_front`` away from a window of drawn fixed
      equipment (``fixture_use.FIXED_TYPES``, source ``from_documents``; R17 d on every path, round 3b item 3): drawn
      sanitary ware and a drawn kitchen run are never moved because of a window."""
    if ans.get("by", "user") == "user":
        return None
    if opt == "door_landing":
        oid = params.get("door_id") or target
        o = plan.openings.get(oid)
        if o is None or o.get("type") != "door":
            return f"no door {oid}"
        return premise_refusal_door_landing(o)
    if opt in ("door_to_window", "pass_through", "french_window"):
        oid = params.get("door_id") or target
        o = plan.openings.get(oid)
        if o is None:
            return None
        if opt in ("door_to_window", "pass_through") and o.get("type") == "door":
            drawn = drawn_door_evidence(o)
            if drawn:
                return f"{oid} is a drawn door ({drawn}): a drawn door is never made a window or a hatch"
        if opt in ("door_to_window", "french_window"):
            land = landing_outside(plan, o)
            if land is not None:
                what = f"the {land.get('kind')} {land.get('id')}"
                return (f"{oid} opens onto {what} at its floor: something is outside to step onto, so it stays a door "
                        f"or passage" if opt == "door_to_window" else
                        f"{oid} opens onto {what} at its floor: no drop, no guard")
    elif opt == "move_window_to_outer_wall":
        wid = params.get("window_id") or (target if target in plan.openings else None)
        o = plan.openings.get(wid)
        if o is not None and o.get("type") == "window":
            sides = window_sides(plan, o)
            if sides and not any(Plan.is_outside(r) for r in sides) and window_evidence(o) is None:
                return (f"{wid} has no window evidence (no window layer, block or size tag, only lines in a gap): it is "
                        f"never moved to a facade the drawings do not show (it is read again as a passage)")
    elif opt == "retype_room":
        rid = params.get("room_id") or target
        r = plan.room.get(rid)
        new = str(params.get("room_type") or "")
        if r is not None and new != r.get("room_type"):
            why = retype_premise(plan, rule, r, new, ans)
            if why:
                return why
            # a room whose drawn pieces say what it is: a retype to a type with an anchor piece (a bed, a sofa, a
            # toilet, a counter) needs that piece drawn in it (real06: an old decision made the dressing room with its
            # two drawn wardrobes a bedroom "for its double bed", a bed of another reading)
            from wenart.blender import architect as AR      # lazy: architect imports this module
            anchors = AR.ANCHORS.get(new) or ()
            drawn = [f for f in plan.b.get("furniture") or [] if f.get("room_id") == rid
                     and f.get("source") in (None, "from_documents") and f.get("build", True) is not False]
            if anchors and drawn and not any(str(f.get("type") or "") in anchors for f in drawn):
                return (f"{rid} holds the drawn {', '.join(sorted({str(f.get('type')) for f in drawn})[:4])} and no "
                        f"{' or '.join(anchors[:2])}: the premise of a {new} is not drawn in this reading")
    elif opt == "gap_to_door":
        oid = params.get("door_id") or target
        o = plan.openings.get(oid)
        rooms = _two_rooms(plan, o) if o is not None else None
        if rooms is not None:
            from wenart.blender import door_spacing as DS
            private = [x["id"] for x in rooms if DS.needs_privacy(x)]
            served = {rid: other_doors(plan, rid, oid) for rid in private}
            if private and all(served.values()):
                return (f"{oid}: {', '.join(f'{rid} is reached by {served[rid][0]}' for rid in private)} already: no "
                        f"second (privacy) door from a gap")
    elif opt in ("clear_basin", "move_piece", "clear_front"):
        return fixed_piece_refusal(plan, opt, params.get("piece_id") or target, params)
    return None


def drawn_fixed(f: Optional[dict]) -> bool:
    """Whether a piece is fixed equipment the documents draw (pure; CLAUDE.md: stairs, kitchen runs and appliances,
    sanitary ware, treated like walls): a ``fixture_use.FIXED_TYPES`` type (as drawn or as typed now) with source
    ``from_documents`` (or none)."""
    from wenart.furniture import fixture_use as FU

    if not isinstance(f, dict) or f.get("source") not in (None, "from_documents"):
        return False
    return any(str(f.get(k) or "") in FU.FIXED_TYPES for k in ("drawn_type", "type"))


def fixed_piece_refusal(plan: Plan, opt: str, piece_id: Optional[str], params: dict) -> Optional[str]:
    """27 Nov 2026 (audit fix round 3b, item 3; the reviewer's exp8 / exp9: the AI's own clear_basin moved a drawn basin
    0.46 m that H2 keeps, and a legacy move_piece away from what is now a window re-seated real06's drawn kitchen sink):
    R17 d on every path: ``clear_basin`` never moves a drawn piece (a drawn basin under a window is normal, its mirror
    hangs beside it), ``move_piece`` / ``clear_front`` never move drawn fixed equipment (``drawn_fixed``) away from a
    window (``away_from`` naming a window). Moves out of a door's swing stay allowed (at most 0.5 m, CLAUDE.md). Pure."""
    f = _piece(plan, piece_id) if piece_id else None
    if f is None:
        return None
    what = str(f.get("drawn_type") or f.get("type") or "piece")
    if opt == "clear_basin":
        if f.get("source") in (None, "from_documents"):
            return (f"{piece_id} is a drawn {what}: drawn sanitary ware is never moved because of a window (R17 d; a "
                    f"basin under a window is normal, its mirror hangs beside it)")
        return None
    if not drawn_fixed(f):
        return None
    windows = [i for i in ref_ids(params.get("away_from")) if (plan.openings.get(i) or {}).get("type") == "window"]
    if windows:
        return (f"{piece_id} is drawn fixed equipment (a {what}): it is never moved because of a window "
                f"({', '.join(windows)}; R17 d)")
    return None


NO_DAYLIGHT_WORDS = ("daylight", "day light", "no window", "without window", "windowless", "no light", "dark",
                     "natural light", "unlit")


def claims_no_daylight(rule: str, new: str, old: str, ans: dict) -> bool:
    """Whether a retype rests on the claim that the room has no daylight (pure; round 3b, item 4): L1 (the daylight
    rule), the AI's own retype of a lived-in room to a room that needs none (the rule of 24 Nov 2026,
    ``architect_ai.dark_retype_refusal``), or an answer to a room that needs no daylight whose words say so."""
    if rule == "L1":
        return True
    if new not in NO_DAYLIGHT_TYPES:
        return False
    if rule.startswith("AI.") and old in LIVED_IN_TYPES:
        return True
    words = " ".join(str(ans.get(k) or "") for k in ("answer", "reason")).lower()
    return any(w in words for w in NO_DAYLIGHT_WORDS)


def retype_premise(plan: Plan, rule: str, r: dict, new: str, ans: dict) -> Optional[str]:
    """Why a retype of the room ``r`` to ``new`` by ``rule`` is refused because its rule's own premise is not true in
    this reading (pure; 27 Nov 2026, audit fix round 3b, item 4; the reviewer's exp7: R4's storage retype of a 4 m2
    'bedroom' was refused because the room had a window): each rule checks what it rests on:

    - the daylight claim (``claims_no_daylight``): the room has no glass to the outside of ``DAYLIGHT_RATIO`` of its
      floor;
    - R4 (a room too small for its type): its area is still under the type's minimum (``architect_rules.ROOM_MIN_M2``);
    - R1 (a bedroom too narrow): it is a bedroom narrower than ``architect.BED_ROOM_MIN_M``;
    - R2 (a room without its anchor piece): it still lacks its type's anchor (``architect.ANCHORS``);
    - R5 (a room with no type and no name): it has neither."""
    from wenart.blender import architect as AR          # lazy: architect imports this module
    from wenart.blender import architect_rules as RU    # lazy: architect_rules imports this module

    rid, old = r["id"], str(r.get("room_type") or "")
    area = room_area(r)
    if claims_no_daylight(rule, new, old, ans):
        have, _wins = outside_glass(plan, rid)
        if area > 0 and have + 1e-6 >= DAYLIGHT_RATIO * area:
            return (f"{rid} has {have:.2f} m2 of glass to the outside (at least 1/{1 / DAYLIGHT_RATIO:.0f} of its "
                    f"{area:.1f} m2 floor): the premise of a room without daylight is not true in this reading, "
                    f"its type stays {old}")
    if rule == "R4":
        low = RU.ROOM_MIN_M2.get(old)
        if low is None or area + 1e-6 >= low:
            return (f"{rid} is a {old or 'room'} of {area:.1f} m2" + (f" (a {old} has at least {low:g} m2)" if low else "")
                    + f": the premise of a room too small for its type is not true in this reading, its type stays "
                      f"{old}")
    elif rule == "R1":
        xs, ys = [p[0] for p in r["polygon"]], [p[1] for p in r["polygon"]]
        narrow = min(max(xs) - min(xs), max(ys) - min(ys))
        if old != "bedroom" or narrow + 1e-6 >= AR.BED_ROOM_MIN_M:
            return (f"{rid} is a {old or 'room'} {narrow:.2f} m wide: the premise of a bedroom narrower than "
                    f"{AR.BED_ROOM_MIN_M:.2f} m is not true in this reading, its type stays {old}")
    elif rule == "R2":
        want = AR.ANCHORS.get(old) or ()
        have = {str(f.get("type") or "") for f in plan.b.get("furniture") or []
                if f.get("room_id") == rid and f.get("build", True) is not False}
        if not want or have & set(want):
            held = ", ".join(sorted(have & set(want))) or "none is needed"
            return (f"{rid} holds its {old or 'room'}'s anchor piece ({held}): the premise of a room without its anchor "
                    f"piece is not true in this reading, its type stays {old}")
    elif rule == "R5":
        name = r.get("label") or r.get("name")
        if old not in RU.UNKNOWN_TYPES or name:
            return (f"{rid} is a {old or 'room'}" + (f" named '{name}'" if name else "")
                    + ": the premise of a room with no type and no name is not true in this reading")
    return None


def c1_refusal(building: dict, room_id: str, room_type: str) -> Optional[str]:
    """Why C1's retype of ``room_id`` to ``room_type`` is not carried out (31 Oct 2026): the room is reached from the
    entrance in this reading without walking through a bedroom (the point is gone), it is reached through a bedroom
    and the answer is the shaft answer (``architect.C1_SHAFT_TYPE``: given to a room nothing reached), or it is one of
    more than half of the rooms that nothing reaches (a reading problem of the room graph: ``architect.circulation``;
    no room is retyped for it). None: it still holds."""
    from wenart.blender import architect as AR      # lazy: architect imports this module
    walk = AR.circulation(building)
    if not walk["starts"]:
        return None
    if room_id in walk["free"] or (room_id in walk["reached"] and room_type == AR.C1_SHAFT_TYPE):
        return (f"{room_id} is reached from the entrance ({', '.join(walk['starts'])}) in this reading of the plan: "
                f"not a shaft, its type stays")
    if room_id in walk["unreached"] and walk["reading_problem"]:
        return (f"{len(walk['unreached'])} of {len(walk['rooms'])} rooms cannot be reached from the entrance: a "
                f"reading problem of the room graph (a door, a passage or a stair lost), no room is retyped for it")
    return None


def replayed(ans: dict) -> bool:
    """An answer the replay gate checks (R02): every answer but the architect's own defaults of this run."""
    return ans.get("by", "user") != "architect"


def apply_answers(building: dict, answers: dict, head_limit=None, replay: Optional[dict] = None) -> list[dict]:
    """Carry ``answers`` (``answers_of``) out on ``building`` (pure; in place), in the order of their keys; windows
    are sized under ``head_limit(opening)`` (the roof over them: ``roof.opening_head_limit``; None: the ceiling).
    Returns ``[{"key", "option", "ok", "change", "by", "element"}]``; an answer whose element is gone or whose
    action fails has ``ok`` False and the reason.

    31 Oct 2026 (real06 run 20261030-224530-full): an answer that is not the user's never takes away the only way
    between two rooms (a door or passage made a window or a hatch, closed or merged away, a stair left out): code
    checks the room graph after it (``walk_cut``) and undoes it whole, with the reason; C1's retype is carried out
    only while its point holds (``c1_refusal``).

    27 Nov 2026 (audit rule R02, lesson UL396): an answer that is not the architect's own default of this run
    (``replayed``) is checked first (``replay_check``): re-targeted by place without a signature, or onto an element its
    signature does not match, it is stale and not carried out (``stale`` True, ``old`` its summary). ``replay``
    (``building["architect_replay"]``, set by ``build.prepare``: ``{"admitted": {key: element}, "stale": {key: why},
    "withhold": bool}``) adds this run's review: an answer is carried out only when it is admitted (its question is
    raised for its element in this reading); one the gate calls stale is recorded stale; with ``withhold`` the others
    wait (``withheld``: the gate's first round). An answer that is not the user's is also refused when its premise is
    not true in this reading (``premise_refusal``, ``premise`` True; R02 and R17).

    27 Nov 2026 (audit fix round 3b): an answer acts on the elements of this reading (``replay_check``'s ``params``:
    re-targeted by place it acts on its target, item 2); every answer the gate checked (``keys``, a stored default too)
    goes through it; with ``withhold`` every one of them waits (the answer-free default chain); a gate that never saw
    an answer does not carry it out (a plan made before: concern 5); the record says ``how`` it resolved and why the
    gate made it stale (``unsigned``, ``unchecked``: its rule did not run, ``not_raised``); a fallback default of a
    stale answer's point is marked (``fallback``, ``fallback_for``: the stale answers' ids)."""
    out = []
    plan = Plan(building, head_limit)
    replay = building.get("architect_replay") if replay is None else replay
    replay = replay if isinstance(replay, dict) else None
    gate_stale = dict((replay or {}).get("stale") or {})
    gate_admitted = dict((replay or {}).get("admitted") or {})
    gate_keys = set((replay or {}).get("keys") or ()) | set(gate_stale) | set(gate_admitted)
    for key in sorted(answers, key=lambda k: (k.partition(":")[0] not in FIRST_RULES, k)):
        ans = answers[key]
        rule, _sep, element = key.partition(":")
        opt = ans.get("option") or "keep"
        params = dict(ans.get("params") or {})
        rec = {"key": key, "rule": rule, "option": opt, "by": ans.get("by", "user"), "answer": ans.get("answer")}
        if ans.get("replaces"):
            rec["replaces"] = ans["replaces"]
        if ans.get("fallback"):                         # round 3b, item 7: the safe default of a stale answer's point
            rec["fallback"] = True
            rec["fallback_for"] = list(ans.get("fallback_for") or [])
        stale = None
        # a fallback default (round 3b, item 7) is this run's own answer: the gate's verdict on the stale answer it
        # replaces (of the same key) is not its verdict
        if (replayed(ans) or key in gate_keys) and not (ans.get("fallback") and ans.get("by") == "architect"):
            chk = replay_check(plan, key, ans)
            target, stale, params = chk["target"], chk["stale"], chk["params"]
            rec["how"] = chk["how"]
            if replay is not None and replay.get("withhold") and key not in gate_admitted \
                    and (key in gate_keys or (target is not None and stale is None)):
                # the answer-free review (the replay gate's default chain): every stored answer waits, stale or not
                rec.update(element=target or element, ok=False, withheld=True, change=None)
                out.append(rec)
                continue
            if replay is not None and key in gate_stale:
                # round 3b: the gate's verdict stands, made on the reading before any answer was carried out (an
                # earlier answer of this plan may have moved or closed the element since)
                stale = gate_stale[key]
                target = (replay.get("targets") or {}).get(key) or target or element
                rec["how"] = (replay.get("how") or {}).get(key) or rec["how"]
                rec.update({k: True for k in ("unsigned", "unchecked", "not_raised")
                            if key in ((replay.get("why") or {}).get(k) or ())})
            elif target is not None and stale is None and replay is not None:
                if key in gate_admitted:
                    pass
                elif replay.get("withhold"):
                    rec.update(element=target, ok=False, withheld=True, change=None)
                    out.append(rec)
                    continue
                else:
                    # round 3b (concern 5): a gate given with the building (a plan made before) that never saw this
                    # answer does not carry it out unchecked
                    stale = "not checked by this plan's replay gate (it came after the gate was made)"
        else:
            target = resolve(plan, element, ans.get("where"))
        rec["element"] = target or element
        why_not = premise_refusal(plan, rule, opt, target, params, ans) if target is not None and not stale else None
        if target is None:
            rec.update(ok=False, skipped=True, change=f"{element} is not in this reading of the plan (nothing at the "
                                                      f"place the answer named)")
        elif stale:
            rec.update(ok=False, stale=True, change=(f"not applied: {stale}" if rec.get("unchecked") else
                                                     f"stale: not applied: {stale}"),
                       old=stale_summary(key, ans, stale, target, rec.get("how")))
        elif why_not:
            rec.update(ok=False, premise=True, change=why_not)
        elif opt == "keep":
            rec.update(ok=True, change=None)
        else:
            placed = _window_places(plan)
            guard = walk_snapshot(building) if rec["by"] != "user" else None
            try:
                if opt == "storey_count":                   # 6 Nov 2026 (real21): N1, recorded for the reading
                    from wenart.blender import architect_storeys as ASTO
                    ok, text = ASTO.act_storey_count(building, key, ans, params.get("count"))
                elif opt == "build_block":                  # 13 Dec 2026 (round S1): N1b, recorded for the reading
                    from wenart.blender import architect_storeys as ASTO
                    ok, text = ASTO.act_build_block(building, key, ans, params.get("block"))
                elif opt == "move_window_to_outer_wall":
                    ok, text = act_move_window(plan, key, ans, params.get("window_id") or target,
                                               params.get("room_id") or (target if target in plan.room else None))
                elif opt == "enlarge_windows":
                    ok, text = act_enlarge(plan, key, ans, params.get("room_id") or target)
                elif opt == "retype_room":
                    why = c1_refusal(building, params.get("room_id") or target, str(params.get("room_type") or "")) \
                        if rule == "C1" and guard is not None else None
                    ok, text = (False, why) if why else act_retype(plan, key, ans, params.get("room_id") or target,
                                                                   str(params.get("room_type") or ""))
                elif opt == "widen_door":
                    ok, text = act_widen_door(plan, key, ans, params.get("door_id") or target, params.get("room_id"))
                elif opt == "raise_sill":
                    ok, text = act_raise_sill(plan, key, ans, params.get("window_id") or target)
                elif opt == "stair_winders":
                    ok, text = act_stair_winders(plan, key, ans, params.get("piece_id") or target,
                                                 params.get("count", "auto"))
                elif opt == "flip_stair":
                    ok, text = act_flip_stair(plan, key, ans, params.get("piece_id") or target)
                elif opt == "stair_run":
                    ok, text = act_stair_run(plan, key, ans, params.get("piece_id") or target,
                                             params.get("count", "auto"))
                elif opt == "remove_piece":
                    ok, text = act_remove_piece(plan, key, ans, params.get("piece_id") or target,
                                                str(params.get("why") or ""))
                elif opt == "trim_piece":                   # 27 Nov 2026 (R17 a)
                    ok, text = act_trim_piece(plan, key, ans, params.get("piece_id") or target, params.get("door_id"))
                elif opt == "window_to_passage":            # 27 Nov 2026 (R17 c)
                    ok, text = act_window_to_passage(plan, key, ans, params.get("window_id") or target)
                elif opt == "retype_piece":
                    ok, text = act_retype_piece(plan, key, ans, params.get("piece_id") or target,
                                                str(params.get("type") or ""))
                elif opt == "door_to_window":
                    ok, text = act_door_to_window(plan, key, ans, params.get("door_id") or target)
                elif opt == "french_window":
                    ok, text = act_french_window(plan, key, ans, params.get("door_id") or target)
                elif opt == "door_landing":
                    ok, text = act_door_landing(plan, key, ans, params.get("door_id") or target)
                elif opt == "snap_threshold":
                    ok, text = act_snap_threshold(plan, key, ans, params.get("door_id") or target)
                elif opt == "mount_fixture":
                    ok, text = act_mount_fixture(plan, key, ans, params.get("piece_id") or target)
                elif opt == "window_to_door":
                    ok, text = act_window_to_door(plan, key, ans, params.get("window_id") or target)
                elif opt == "gap_to_door":
                    ok, text = act_gap_to_door(plan, key, ans, params.get("door_id") or target)
                elif opt == "merge_openings":
                    ok, text = act_merge_openings(plan, key, ans, params.get("door_id") or target,
                                                  str(params.get("other_id") or ""))
                elif opt == "move_piece":
                    ok, text = act_move_piece(plan, key, ans, params.get("piece_id") or target,
                                              params.get("away_from"))
                elif opt == "interior_glazing":
                    ok, text = act_interior_glazing(plan, key, ans, params.get("window_id") or target)
                elif opt == "high_window":
                    ok, text = act_high_window(plan, key, ans, params.get("window_id") or target)
                elif opt == "close_window":
                    ok, text = act_close_window(plan, key, ans, params.get("window_id") or target)
                elif opt == "stair_window":
                    ok, text = act_stair_window(plan, key, ans, params.get("window_id") or target,
                                                float(params.get("sill") or 0.0), float(params.get("height") or 0.0),
                                                str(params.get("why") or ""))
                elif opt == "close_stair_window":
                    ok, text = act_close_stair_window(plan, key, ans, params.get("window_id") or target,
                                                      str(params.get("why") or ""))
                elif opt == "pass_through":
                    ok, text = act_pass_through(plan, key, ans, params.get("door_id") or target)
                elif opt == "door_type":
                    ok, text = act_door_type(plan, key, ans, params.get("door_id") or target,
                                             str(params.get("kind") or ""))
                elif opt == "guard_edge":
                    ok, text = act_guard_edge(plan, key, ans, params.get("space_id") or target,
                                              params.get("edges") or params.get("edge"))
                elif opt == "cover_space":
                    ok, text = act_cover_space(plan, key, ans, params.get("space_id") or target)
                elif opt == "tall_window":
                    ok, text = act_tall_window(plan, key, ans, params.get("room_id") or target)
                elif opt == "free_front":
                    ok, text = act_free_front(plan, key, ans, params.get("piece_id") or target)
                elif opt == "clear_front":
                    ok, text = act_clear_front(plan, key, ans, params.get("piece_id") or target)
                elif opt == "clear_basin":
                    ok, text = act_clear_basin(plan, key, ans, params.get("piece_id") or target,
                                               params.get("max_move_m"))
                elif opt == "basin_sill":
                    ok, text = act_basin_sill(plan, key, ans, params.get("window_id") or target)
                elif opt == "door_frames":
                    ok, text = act_door_frames(plan, key, ans, params.get("door_id") or target,
                                               str(params.get("frame") or "framed"))
                elif opt == "door_state":
                    ok, text = act_door_state(plan, key, ans, params.get("door_id") or target,
                                              str(params.get("state") or "open"))
                elif opt == "wardrobe_fronts":
                    ok, text = act_wardrobe_fronts(plan, key, ans, params.get("room_id") or target,
                                                   str(params.get("kind") or ""))
                else:
                    ok, text = False, f"unknown option {opt!r}"
            except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
                ok, text = False, f"{opt} failed: {type(exc).__name__}: {exc}"
            if ok and guard is not None:
                try:
                    cut = walk_cut(building, guard)
                except Exception as exc:  # noqa: BLE001 - shapely's errors too: the change stays, the note says why
                    cut, text = None, f"{text} (the walk check could not run: {type(exc).__name__}: {exc})"
                if cut:
                    walk_restore(building, guard, plan)
                    ok, text = False, f"{text}: undone, {cut}"
            # 30 Oct 2026 (lesson UL211): a window the answer moved, widened or added keeps its pier to the facade's
            # corner like a drawn one (window_order.piers; build.prepare checks every window again)
            changed = tuple(i for i, at in _window_places(plan).items() if placed.get(i) != at) if ok else ()
            if changed:
                from wenart.blender import window_order as WO
                text = "; ".join([text] + [r["why"] for r in WO.piers(building, only=changed)])
            rec.update(ok=bool(ok), change=text)
        out.append(rec)
    return out


def _window_places(plan: Plan) -> dict:
    """Every window's wall, centre and width (what a move, a widening or a new window changes)."""
    return {o["id"]: (o.get("wall_id"), tuple(o.get("center") or ()), o.get("width"))
            for o in plan.b.get("openings") or [] if o.get("type") == "window"}
