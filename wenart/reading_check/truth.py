"""The reading truth: the accepted reading plus a replay of the user's corrections (Milestone 14 track R1; user, 4 Nov
2026: "I want structure recognition to be cumulatively better with the feedbacks I am giving"; derived truth of 6 Nov
2026, decided by the session organizer after four rounds of review).

6 Nov 2026, later (user: "I have never reviewed real21 with my eyes"; "Only consider my revision with the screenshot I
have given into previous projects others I have not seen"): no real reading was reviewed as a whole, so every real
acceptance is withdrawn (the baselines keep the old fields under ``acceptance_withdrawn``) and a REAL project's truth
is SPARSE: the user's correction records only (``build_sparse``; the section "the sparse truth" below): an empty base,
each applicable record's operations as present or absent entries by place, a later record overriding an earlier one at
the same place, project-level assertions (``truth_assert``) for the records that state a level count, storey heights,
a level's floor height or the ground height, and the other unplaced records listed ``not_measurable``. A record that
answers the pipeline's own question (which untitled plan is which floor, a project split, brief data such as
``plan_levels``) is a brief input (``truth_role: brief_input``) and stays out of every truth. The score judges
each entry satisfied or not (``score.match_sparse``). What follows (the accepted reading plus the replay) stays the
truth of the synthetic projects (their exact truth is their accepted reading) and of a real project only after the
user explicitly accepts a reading they looked at (``accepted_seen``, ``truth accept``); there is none now.

What: ``results/reading_truth/<project>.json`` holds, per project, the elements the truth knows in building metres:
the levels (id, label, elevation, order) and, per level, the rooms (label, type, area, centroid, polygon), the doors,
the windows, the other openings (width, centre, wall), the walls (centre line, thickness) and the stairs (centre,
size, turn, flights). Every element carries its ``source`` (``accepted_reading``, ``synthetic`` or
``user_correction``), its confidence and method where the reading gave them, and the flags that mark a code-added
element (``inferred``, ``lift_door``, ``parapet``, ``virtual``; ``label_source`` on a level), so the ranker can weight
them. A negated element is an entry with ``absent: true``: a reading that has it there is penalised (``score.py``); a synthetic
truth may write one too (``Opening.truth_absent``: where the drawing says nothing can be, e.g. the window the loop must not infer
in a store, so an ``inferred`` element there stays a false positive, 6 Dec 2026).

The truth is DERIVED, never merged and never edited by hand::

    truth(project) = the accepted reading's elements + a replay of the project's applicable correction records,
                     in record order, each applied by place

- The accepted reading is stored: ``results/reading_accepted/<project>.json`` (``truth accept``) is the reading the
  user accepted, in the truth's shape (``extract``), with the reader's ids, the commit it was read at, the
  acceptance and the drift check (``truth_of``). It is stored rather than read again at its commit, so a build is
  pure (no reading, no LibreDWG, seconds) and byte-identical from the same inputs; ``truth accept`` replaces it only
  after the user accepted a new reading (``accepted_by_user: true`` in the baseline). A synthetic project's accepted
  reading is its exact truth (``projects/<p>/truth/``).
- The correction store ``results/reading_corrections.jsonl`` is the memory. A record is replayed when
  ``correction_applicable`` allows it (accepted, the user's own words, not held, not placed below
  ``PLACE_CONFIDENCE_MIN`` by the machine) and it carries a ``truth_action``: one element operation, or several under
  ``elements``, each naming its ``level``, ``kind`` and place (``center``; a room's ``polygon``; a wall's ``start``
  and ``end``). Records name places; ``reader_ids`` are hints of the reading the record was located on, and nothing
  joins on an id.
- ``build_truth`` (pure): the accepted entries first, numbered in a deterministic order (``t_<level>_<kind>_<nnnn>``
  by level, kind, then x and y rounded to 1 cm), then the operations in record order, by place with the score's
  tolerances (``score.OPENING_CENTER_M``, ``STAIR_CENTER_M``, the room rule, the wall rules):

  - every operation is checked first (``parse_op``: the place as finite numbers, sizes positive, no wall of no
    length, no room of no area); a refused or unmatched operation changes nothing (its level is put back).
  - ``add`` (door, window, opening, stair): the element of the class (door, window and opening are one class) nearest
    the place, within the tolerance, is replaced: the user's type, width, place (a stair's size and turn) win; with
    none there, or with a negation nearer than every element (the record removed the element at its place first: a
    retype), the element is added (``u_<record>_<n>``). A room: with a polygon the overlap decides (the room of the
    largest IoU, at least ``score.ROOM_IOU_MIN``; a neighbour with the same label is never the room at a polygon); by
    its centre alone, the room holding the centre; the room takes the user's label, type and polygon; else a room
    with a polygon is added. A wall: a wall on the user's line that overlaps the span (centre lines within
    ``WALL_SAME_LINE_M``, or within the score's lateral tolerance with a matching thickness) is the user's wall: it is
    extended over the whole span, the walls of the line it then reaches beyond its drawn extent join it, the user's
    thickness wins (a wall inside its drawn extent stays as drawn); else the wall is added. An add drops a negation of
    its own kind at its place (the newer record wins) and carries the negation's records.
  - ``confirm``: the element of the record's kind at the place keeps its geometry and becomes ``user_correction``;
    with none there the operation is listed ``unmatched`` in the build report, and nothing is invented.
  - ``retype`` (a room, an opening): the element at the place changes its type (label) and keeps its geometry.
  - ``remove``: the element of the record's kind nearest the place (and its double reads within ``DUPLICATE_M``) is
    removed and an absent entry is written at the record's place, so a reading that builds it again counts as an
    absent hit. A wall span (start, end) cuts the walls on its line: the pieces outside the span stay, the part inside
    is removed (a piece shorter than its own thickness is a joint and goes too), and an absent span is written; a span
    that overlaps or touches an earlier negated span on its line makes one negation of their union. A long wall is
    never removed whole for a short span.
  - several records on one element compose in record order; the element's ``corrections`` lists them all (a remove
    and a later add on one element included).
  - no correction creates a level: an operation on a level the accepted reading lacks (left out, not accepted) is
    ``unmatched``; a room given by its centre with no room there is ``unmatched`` (it could never match a reading).

  The result is a snapshot: ``built_from`` names the accepted reading, its commit and the replayed record ids;
  ``build_report`` lists every operation's result by record, operation number and place (``applied``), the
  ``unmatched`` ones with the reason, and the project's records that were not replayed with the reason
  (``not_replayed``); never an element id, which a later record may remove. Every build sets each record's
  ``truth_applied`` from it (``sync_store``), so the store says what the build did.
- ``truth add`` / ``truth remove`` append a record (with the user's words, ``--text``) or add the operation to the
  record named by ``--correction`` (accepted, the user's words, the same project), then rebuild; they never edit the
  truth file, and write nothing when the record would fail the store's checks (``correction_errors``) or the new
  operation is unmatched. A place on an existing element means replace or confirm, never a duplicate. A reader's id
  needs the reading it was taken from (``--reading``) and becomes that element's place; a truth id (informational)
  names the place of that element in the current truth file.
- ``truth accept`` stores a reading only when the baseline's ``accepted_on`` is not older than the reading's commit,
  or with the user's own words (``--user-said``, kept in the file); the stored one moves to ``previous/`` first.
- 21 Nov 2026: ``truth move`` moves a record's machine-located geometry with the user's OK (its operations replaced by
  a reading's elements, or a place given on it; the user's words, the OK's words and the reason logged in the record,
  the score gate judging it at its new place); ``truth exclude`` keeps the user's word that a level's drawing is
  ignored as a brief input (``excluded_levels``: the AI checks' questions and the critic's calibration skip it);
  ``truth add --reading`` also stores the place in the drawing's frame.

Ids are informational only: the score, the ranker's labels and the remark crops all work by place.

Why: four rounds of merging a new reading into a stored truth (by id, then by place) still undid or blurred user
corrections in 18 verified cases (a negated span read again took the long wall's id, a user element missing from a
reading took its neighbour, a double read at a negation became a new positive, ...). A truth derived from fixed inputs
cannot drift: the accepted reading does not change when the reader does, and the replay decides on the accepted
reading, never on a later one.

How: pure functions over the dicts (no AI, no pod); the fields come from ``building.json`` as the pipeline writes it
(rooms: ``polygon``, ``label``, ``room_type``, ``area_computed``; openings: ``type``, ``center``, ``width``,
``wall_id``; walls: ``start``, ``end``, ``thickness``; stairs: the furniture pieces of ``type == "stair"`` with their
``stair`` rule result). Labels are folded with ``wenart.textfold.fold_ascii``.

``python -m wenart.reading_check truth accept --projects p [--work DIR] [--fresh] [--allow-drift]`` stores the
accepted reading (the user's acceptance in the baseline and the drift check are required); ``truth build
[--projects a,b]`` derives and writes the truths; ``truth add|remove --project p --level L --kind door --center x,y
[--width w] (--correction C0012 | --text "the user's words")`` records a correction and rebuilds.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import math
import subprocess
from pathlib import Path
from typing import Iterable, Optional

from wenart.textfold import fold_ascii

REPO = Path(__file__).resolve().parents[2]
TRUTH_DIR = REPO / "results" / "reading_truth"
ACCEPTED_DIR = REPO / "results" / "reading_accepted"
BASELINE_DIR = REPO / "results" / "reading_baseline"
PROJECTS_DIR = REPO / "projects"
CORRECTIONS_PATH = REPO / "results" / "reading_corrections.jsonl"
LEVEL_ANCHORS_PATH = REPO / "results" / "reading_level_anchors.json"
SOURCE_ACCEPTED = "accepted_reading"
SOURCE_SYNTHETIC = "synthetic"
SOURCE_USER = "user_correction"
ELEMENT_TYPES = ("rooms", "doors", "windows", "openings", "walls", "stairs")
KIND_TO_TYPE = {"room": "rooms", "door": "doors", "window": "windows", "opening": "openings", "wall": "walls",
                "stair": "stairs"}
TYPE_KIND = {t: k for k, t in KIND_TO_TYPE.items()}
ELEMENT_KINDS = ("wall", "opening", "door", "window", "room", "stair", "level", "label", "region", "roof", "site",
                 "other")
CORRECTION_FIELDS = ("id", "date", "project", "level", "place", "element_kind", "reader_answer", "right_answer",
                     "user_words", "lesson", "source", "status")
ACCEPT_FIELDS = ("accepted_by_user", "accepted_on", "accepted_scope", "accepted_levels", "accepted_note",
                 "accepted_seen", "acceptance_withdrawn", "acceptance_history")
KEEP_FIELDS = ("status", "inferred", "lift_door", "parapet", "virtual", "label_source")   # kept where present
SYNTHETIC_TRUTH_FILES = ("truth/reading_truth.json", "truth/building.json")
COMMIT_FILE = "reading_check/commit.txt"
UNKNOWN_COMMIT = "unknown"
ROUND = 3                                   # millimetres: enough for the matching tolerances, keeps the files small
TRUTH_ID_PREFIX = "t_"                      # an accepted entry's id (informational: nothing joins on it)
USER_ID_PREFIX = "u_"                       # an entry a record made: u_<record id>_<n>
SCOPE_OFF = "scope_off"                     # an operation off the storeys a scope (truth scope) keeps: not replayed
OPENING_TYPES = ("doors", "windows", "openings")
OPS = ("add", "remove", "confirm", "retype")
DUPLICATE_M = 0.01           # a second element of one kind this close to a removed one is the same element read twice
ROOM_DUPLICATE_IOU = 0.95    # ... a second room this alike
NEAR_EPS_M = 0.01            # a negation must be this much nearer than every element to mark the place as negated
WALL_ANGLE_DEG = 2.0         # a negated wall span cuts walls this parallel to it ...
WALL_PIECE_MIN_M = 0.10      # ... and a piece left shorter than this (or than its own thickness) is a joint
PLACE_CONFIDENCE_MIN = 0.6   # a record the machine located with less confidence waits for the user
WALL_MIN_M = 0.01            # a wall operation shorter than this is refused; walls on a line overlapping by more join
ROOM_MIN_AREA_M2 = 0.01      # a room operation with a polygon of less area is refused
WALL_SAME_LINE_M = 0.05      # a user's wall and a drawn wall whose centre lines lie this close are one wall
SOURCE_CORRECTIONS = "user_corrections"   # a real project's sparse truth: the user's correction records only
SPARSE_STATUS = "sparse"
ASSERT_PREFIX = "a_"                      # a project-level assertion's id: a_<record>_<n>
ASSERT_KINDS = ("level_count", "storey_heights", "level_elevation", "ground_z")
ASSERT_TOL_M = 0.10                       # a height assertion's default tolerance
USER_SAID_20261106 = ("Only consider my revision with the screenshot I have given into previous projects others I "
                      "have not seen")
TRUTH_ROLE_BRIEF = "brief_input"          # a record answering the pipeline's own question: brief data, never truth
SPARSE_KINDS = ("outdoor",)               # kinds only a sparse truth holds: a balcony or terrace (site.outdoor_spaces)
# the attributes a record may assert of an element (``attrs``), and only what the user said (review G4, 6 Nov 2026):
# a door's role or kind, a lift door, a door frame along a chamfer, the main entrance, a stair's turn, the end its
# half landing is at (a direction from the stair's centre in building metres)
ATTR_KEYS = ("flat_entrance", "door_type", "lift_door", "chamfer_frame", "main_entrance", "turn", "landing_toward",
             "outdoor_kind")


# --- small pure helpers ---------------------------------------------------------------------------------------------

def is_truth_id(value) -> bool:
    """True for an id the truth gave (an accepted entry ``t_...`` or an entry of a record ``u_...``)."""
    return isinstance(value, str) and (value.startswith(TRUTH_ID_PREFIX) or value.startswith(USER_ID_PREFIX))


def same_place_pairs(t: str, a: list, b: list) -> list:
    """The ``(i, j)`` pairs of elements of ``a`` and ``b`` (one level, one type) that are the same element by place:
    the score's own rules (``score.match_kind``), one to one."""
    from wenart.reading_check import score as SC

    return SC.match_kind(t, a, b)


def norm_label(label: Optional[str]) -> str:
    """A room or level label normalised for matching: upper case, Turkish diacritics folded, letter-spaced words
    joined, white space collapsed (``'S a l o n'`` -> ``'SALON'``, ``'Çocuk Odası'`` -> ``'COCUK ODASI'``)."""
    if not label:
        return ""
    return " ".join(fold_ascii(str(label)).upper().split())


def _pt(p) -> list:
    return [round(float(p[0]), ROUND), round(float(p[1]), ROUND)]


def _poly(poly) -> list:
    return [_pt(p) for p in (poly or [])]


def centroid(polygon: list) -> Optional[list]:
    """The area centroid of a polygon (shoelace); the mean of the points when the area is zero; None when empty."""
    pts = [(float(p[0]), float(p[1])) for p in (polygon or [])]
    if not pts:
        return None
    if len(pts) < 3:
        return _pt((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    a2 = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        cross = x0 * y1 - x1 * y0
        a2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(a2) < 1e-9:
        return _pt((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    return _pt((cx / (3 * a2), cy / (3 * a2)))


def _primary(element: dict) -> dict:
    """The primary evidence of an element: the first evidence entry that is a dict (else empty)."""
    for ev in element.get("evidence") or []:
        if isinstance(ev, dict):
            return ev
    return {}


def confidence_of(element: dict) -> Optional[float]:
    """The confidence of an element's primary evidence (the first evidence entry that carries one), else None."""
    for ev in element.get("evidence") or []:
        if isinstance(ev, dict) and ev.get("confidence") is not None:
            try:
                return round(float(ev["confidence"]), 3)
            except (TypeError, ValueError):
                return None
    return None


def method_of(element: dict) -> Optional[str]:
    """The method of an element's primary evidence (vector / ocr / ai / inferred / raster ...), else None."""
    return _primary(element).get("method")


def _keep(element: dict, out: dict) -> dict:
    """``out`` with the ``KEEP_FIELDS`` of ``element`` that are set (a code-added element stays recognisable)."""
    for k in KEEP_FIELDS:
        v = element.get(k)
        if v not in (None, False):
            out[k] = v
    return out


def git_head(repo: Path = REPO) -> Optional[str]:
    """The current commit (``git rev-parse HEAD``), None outside a repository."""
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo), capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None if out.returncode == 0 else None


def today() -> str:
    return _dt.date.today().isoformat()


# --- the truth shape of one building --------------------------------------------------------------------------------

def _room(r: dict, source: str) -> dict:
    area = r.get("area_computed")
    from wenart.ingest import room_names as RN    # 28 Nov 2026 (ROOMS-2): a role name is no label; the score reads the
    out = {"id": r.get("id"), "label": RN.reader_label(r) if r.get("label_role") else r.get("label"),  # placeholder
           "room_type": r.get("room_type"),
           "area": round(float(area), ROUND) if area is not None else None,
           "centroid": centroid(r.get("polygon") or []), "polygon": _poly(r.get("polygon")),
           "source": source, "confidence": confidence_of(r), "method": method_of(r)}
    return _keep(r, out)


def _opening(o: dict, source: str) -> dict:
    out = {"id": o.get("id"), "type": o.get("type"), "width": round(float(o["width"]), ROUND) if o.get("width")
           is not None else None, "center": _pt(o["center"]) if o.get("center") else None, "wall_id": o.get("wall_id"),
           "source": source, "confidence": confidence_of(o), "method": method_of(o)}
    return _keep(o, out)


def _wall(w: dict, source: str) -> dict:
    out = {"id": w.get("id"), "start": _pt(w["start"]), "end": _pt(w["end"]),
           "thickness": round(float(w["thickness"]), ROUND) if w.get("thickness") is not None else None,
           "source": source, "confidence": confidence_of(w), "method": method_of(w)}
    return _keep(w, out)


def _stair(f: dict, source: str) -> dict:
    fp = f.get("footprint") or {}
    st = f.get("stair") or {}
    flights = [{"start": _pt(fl["start"]), "end": _pt(fl["end"]), "width": fl.get("width"), "lines": fl.get("lines")}
               for fl in (st.get("flights") or []) if fl.get("start") and fl.get("end")]
    out = {"id": f.get("id"), "center": _pt(fp["center"]) if fp.get("center") else None,
           "size": [round(float(s), ROUND) for s in fp["size"]] if fp.get("size") else None,
           "rotation_deg": fp.get("rotation_deg"), "room_id": f.get("room_id"), "turn": st.get("turn"),
           "flights": flights, "source": source, "confidence": confidence_of(f), "method": method_of(f)}
    return _keep(f, out)


def stairs_of(building: dict) -> list:
    """The drawn stair pieces of a building: the furniture of ``type == "stair"`` (where the pipeline records them)."""
    return [f for f in building.get("furniture") or [] if f.get("type") == "stair"]


SPARSE_OPENING_FIELDS = ("height", "open_passage", "door_style", "flat_entrance", "door_type", "lift_door",
                         "chamfer_frame")


def _sparse_fields(building: dict, per: dict) -> None:
    """The fields a sparse truth's checks read, added in place (``extract(attrs=True)``): an opening's height and
    open passage (no wall over a floor-to-ceiling gap) and the attributes a record may assert (``ATTR_KEYS``), a wall's
    height, a stair's half landing centre, and the level's outdoor spaces (``site.outdoor_spaces``: balconies,
    terraces) under ``outdoor``."""
    by_id = {o.get("id"): o for o in building.get("openings") or []}
    walls = {w.get("id"): w for w in building.get("walls") or []}
    stairs = {f.get("id"): f for f in stairs_of(building)}
    for lid, lv in per.items():
        for t in OPENING_TYPES:
            for e in lv[t]:
                src = by_id.get(e.get("id")) or {}
                for k in SPARSE_OPENING_FIELDS:
                    if src.get(k) not in (None, False):
                        e[k] = src[k]
        for e in lv["walls"]:
            h = (walls.get(e.get("id")) or {}).get("height")
            if isinstance(h, (int, float)):
                e["height"] = float(h)
        for e in lv["stairs"]:
            land = ((stairs.get(e.get("id")) or {}).get("stair") or {}).get("landing")
            poly = land.get("polygon") if isinstance(land, dict) else None
            if isinstance(poly, list) and len(poly) >= 3:
                e["landing_center"] = centroid(poly)
        lv["outdoor"] = []
    for o in (building.get("site") or {}).get("outdoor_spaces") or []:
        if o.get("level_id") in per and len(o.get("polygon") or []) >= 3:
            per[o["level_id"]]["outdoor"].append({"id": o.get("id"), "label": o.get("label"),
                                                  "outdoor_kind": o.get("kind") or o.get("type"),
                                                  "polygon": _poly(o["polygon"]), "centroid": centroid(o["polygon"])})


def extract(building: dict, *, project: Optional[str] = None, status: str = "accepted", commit: Optional[str] = None,
            date: Optional[str] = None, leave_out: Iterable[str] = (), source: str = SOURCE_ACCEPTED,
            attrs: bool = False) -> dict:
    """The truth-shaped dict of a building dict (pure; the reader's ids stay as ``id``). ``leave_out`` names the
    levels (by label) that stay out, as the baseline's ``levels_left_out`` lists them; ``source`` is stamped on every
    element. ``attrs``: also the fields a sparse truth's checks read (``_sparse_fields``)."""
    skip = {norm_label(lbl) for lbl in leave_out}
    levels = [lv for lv in building.get("levels") or [] if norm_label(lv.get("label")) not in skip]
    ids = [lv["id"] for lv in levels]
    per = {lid: {t: [] for t in ELEMENT_TYPES} for lid in ids}
    for r in building.get("rooms") or []:
        if r.get("level_id") in per:
            per[r["level_id"]]["rooms"].append(_room(r, source))
    for o in building.get("openings") or []:
        if o.get("level_id") not in per:
            continue
        kind = {"door": "doors", "window": "windows"}.get(o.get("type"), "openings")
        per[o["level_id"]][kind].append(_opening(o, source))
    for w in building.get("walls") or []:
        if w.get("level_id") in per and w.get("start") and w.get("end"):
            per[w["level_id"]]["walls"].append(_wall(w, source))
    for f in stairs_of(building):
        if f.get("level_id") in per:
            per[f["level_id"]]["stairs"].append(_stair(f, source))
    if attrs:
        _sparse_fields(building, per)
    return {"project": project or (building.get("project") or {}).get("id"), "source": source,
            "status": status, "commit": commit, "date": date or today(),
            "levels": [_keep(lv, {"id": lv["id"], "label": lv.get("label"), "elevation": lv.get("elevation"),
                                  "order": lv.get("order"), "source": source}) for lv in levels],
            "levels_left_out": sorted(leave_out), "per_level": per}


def positives(elements: list) -> list:
    """The elements that exist (an ``absent: true`` entry is a negation, not a truth element)."""
    return [e for e in elements or [] if not e.get("absent")]


def counts(truth: dict) -> dict:
    """``{"levels": n, "rooms": n, ...}`` of a truth dict (the report's table; absent entries not counted)."""
    out = {"levels": len(truth.get("levels") or [])}
    for t in ELEMENT_TYPES:
        out[t] = sum(len(positives(lv.get(t))) for lv in (truth.get("per_level") or {}).values())
    return out


# --- acceptance, drift, commit --------------------------------------------------------------------------------------

def acceptance(baseline: Optional[dict]) -> Optional[dict]:
    """``{"scope", "levels", "on", "note", "seen"}`` when the baseline says ``accepted_by_user: true`` (the user's
    explicit acceptance) and names what the user looked at (``accepted_seen``: the structure run, the comparison
    sheets, the drawings), else None. The pipeline's own ``status: ok`` is not an acceptance.

    6 Nov 2026 (user: "I have never reviewed real21 with my eyes"): real21's and real19's truths had been built from
    the user's words about something else (splitting two buildings, naming the plan levels). Words are an acceptance
    only when they accept a reading the user saw; ``accepted_seen`` records which, and a withdrawn acceptance
    (``acceptance_withdrawn``) is none."""
    if not baseline or baseline.get("accepted_by_user") is not True or baseline.get("acceptance_withdrawn"):
        return None
    if not str(baseline.get("accepted_seen") or "").strip():
        return None
    scope = baseline.get("accepted_scope") or "all"
    return {"scope": "partial" if scope == "partial" else "all",
            "levels": list(baseline.get("accepted_levels") or []) if scope == "partial" else None,
            "on": baseline.get("accepted_on"), "note": baseline.get("accepted_note"),
            "seen": baseline.get("accepted_seen")}


def accepted_projects(baseline_dir: Path = BASELINE_DIR) -> list[str]:
    """The projects whose baseline the user accepted (``accepted_by_user: true``)."""
    out = []
    for path in sorted(Path(baseline_dir).glob("*.json")):
        try:
            if acceptance(json.loads(path.read_text(encoding="utf-8"))):
                out.append(path.stem)
        except (OSError, ValueError):
            continue
    return out


def synthetic_truth_file(project: str, projects_dir: Path = PROJECTS_DIR) -> Optional[Path]:
    """The exact truth file of a synthetic project (``SYNTHETIC_TRUTH_FILES``, the first that exists), else None."""
    for rel in SYNTHETIC_TRUTH_FILES:
        path = Path(projects_dir) / project / rel
        if path.is_file():
            return path
    return None


def synthetic_projects(projects_dir: Path = PROJECTS_DIR) -> list[str]:
    """The ``synthetic-*`` projects that carry an exact truth."""
    return sorted(p.name for p in Path(projects_dir).glob("synthetic-*")
                  if p.is_dir() and synthetic_truth_file(p.name, projects_dir))


def synthetic_truth(project: str, path: Path, *, date: Optional[str] = None) -> dict:
    """The truth of a synthetic project from its exact truth file: ``reading_truth.json`` (this format; every element
    stamped ``source: synthetic``) or ``building.json`` (``extract``)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        rel = str(Path(path).resolve().relative_to(REPO))
    except ValueError:
        rel = str(path)
    if "per_level" in data:
        per = {}
        for lid, lv in (data.get("per_level") or {}).items():
            per[lid] = {}
            for t in ELEMENT_TYPES:
                per[lid][t] = [dict(e, source=SOURCE_SYNTHETIC, confidence=e.get("confidence"),
                                    centroid=e.get("centroid") or (centroid(e.get("polygon")) if t == "rooms"
                                                                   else None))
                               if t == "rooms" else dict(e, source=SOURCE_SYNTHETIC, confidence=e.get("confidence"))
                               for e in (lv.get(t) or [])]
        out = {"project": project, "source": SOURCE_SYNTHETIC, "status": "accepted", "commit": None,
               "date": date or today(),
               "levels": [dict(lv, source=SOURCE_SYNTHETIC) for lv in data.get("levels") or []],
               "levels_left_out": [], "per_level": per}
        for k in ("failure_class", "lesson", "summary"):
            if data.get(k) is not None:
                out[k] = data[k]
    else:
        out = extract(data, project=project, status="accepted", commit=None, date=date, source=SOURCE_SYNTHETIC)
    out["truth_file"] = rel
    return out


def read_commit(folder: Path) -> str:
    """The commit a reading was made at (``reading_check/commit.txt``), ``unknown`` when the reading has none."""
    path = Path(folder) / COMMIT_FILE
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return UNKNOWN_COMMIT
    return text.split()[0] if text else UNKNOWN_COMMIT


def reading(project: str, work: Path, fresh: bool = False) -> Path:
    """``work/<project>`` with its ``building.json``: the reading already there, or a new CPU reading stamped with
    the commit it was made at (``reading_check/commit.txt``)."""
    out = Path(work) / project
    if fresh or not (out / "building.json").is_file():
        from wenart.reading_check import regress as RG
        out = RG.read_project(project, Path(work))
        (out / "reading_check").mkdir(parents=True, exist_ok=True)
        (out / COMMIT_FILE).write_text((git_head() or UNKNOWN_COMMIT) + "\n", encoding="utf-8")
    return out


def drift(baseline: dict, numbers: dict) -> list[str]:
    """The differences of a reading's key numbers from the accepted baseline (``regress.compare``; its count lines
    are symmetric, so a reading with more rooms than the user accepted is a drift too; a better verdict or status is
    no drift of the content). A level the user never saw is caught by ``truth_of`` on the truth's own levels."""
    from wenart.reading_check import regress as RG

    return list(RG.compare(baseline, numbers))


def truth_of(project: str, building: dict, baseline: Optional[dict], *, numbers: Optional[dict] = None,
             commit: Optional[str] = None, date: Optional[str] = None) -> tuple[Optional[dict], list[str]]:
    """The accepted reading of a project in the truth's shape (pure): ``(accepted, messages)``. None without the
    user's acceptance in the baseline; ``status: "drifted"`` with ``drift`` when the reading's numbers differ from the
    accepted ones; the levels limited to the accepted ones (a partial acceptance) and without the baseline's
    ``levels_left_out``. ``truth accept`` stores it; ``build_truth`` derives the truth from it."""
    acc = acceptance(baseline)
    if acc is None:
        return None, [f"{project}: not accepted by the user: the baseline has no accepted_by_user: true with "
                      f"accepted_seen (what the user looked at) (after the user accepts a reading they saw: regress "
                      f"--update, set the acceptance fields, then truth accept)"]
    diffs = drift(baseline, numbers) if numbers is not None else []
    leave_out = (baseline or {}).get("levels_left_out") or []
    truth = extract(building, project=project, commit=commit or UNKNOWN_COMMIT, date=date, leave_out=leave_out)
    if acc["scope"] == "partial":
        keep = set(acc["levels"] or [])
        truth["levels"] = [lv for lv in truth["levels"] if lv["id"] in keep]
        truth["per_level"] = {lid: v for lid, v in truth["per_level"].items() if lid in keep}
    unseen = [lv["id"] for lv in truth["levels"] if lv["id"] not in set((baseline or {}).get("levels") or [])]
    if unseen:                                        # a level the reading has and the user never saw
        diffs.append(f"levels not accepted: {unseen}")
    truth["status"] = "drifted" if diffs else ("partial" if acc["scope"] == "partial" or leave_out else "accepted")
    truth["accepted"] = {"on": acc["on"], "scope": acc["scope"], "levels": acc["levels"], "note": acc["note"]}
    if diffs:
        truth["drift"] = diffs
    msgs = [f"{project}: the reading drifted from the accepted baseline: " + "; ".join(diffs)] if diffs else []
    return truth, msgs


# --- geometry of the replay -----------------------------------------------------------------------------------------

def _parse_xy(text) -> Optional[list]:
    if text is None or text == "":
        return None
    if isinstance(text, (list, tuple)):
        return _pt(text)
    x, y = str(text).split(",")
    return _pt((float(x), float(y)))


def _parse_poly(text) -> list:
    if not text:
        return []
    if isinstance(text, (list, tuple)):
        return _poly(text)
    return [_parse_xy(part) for part in str(text).split(";") if part.strip()]


def _dist(a, b) -> float:
    return math.hypot(float(a[0]) - float(b[0]), float(a[1]) - float(b[1]))


def _anchor(kind: str, element: dict) -> Optional[list]:
    """The point an element is found by: a room's centroid, an opening's or stair's centre, a wall's mid point."""
    if kind in ("rooms",) + SPARSE_KINDS:
        return element.get("centroid") or centroid(element.get("polygon") or [])
    if kind == "walls":
        s, e = element.get("start"), element.get("end")
        return _pt(((s[0] + e[0]) / 2, (s[1] + e[1]) / 2)) if s and e else None
    return element.get("center")


def _inside(pt, polygon) -> bool:
    """True when the point lies inside the polygon (even-odd rule)."""
    x, y = float(pt[0]), float(pt[1])
    inside = False
    pts = polygon or []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / ((y1 - y0) or 1e-12) + x0:
            inside = not inside
    return inside


def _cut(wall: dict, start, end, lateral: Optional[float] = None) -> Optional[list]:
    """The pieces ``[(start, end)]`` of ``wall`` left outside the span ``start``-``end`` (pure), None when the span is
    not on the wall's line (parallel within ``WALL_ANGLE_DEG``, both span ends within ``lateral``, default
    ``score.WALL_LATERAL_M``, of the line) or does not overlap it. A piece shorter than ``WALL_PIECE_MIN_M`` or than the
    wall's thickness is a joint and is dropped."""
    from wenart.reading_check import score as SC

    lateral = SC.WALL_LATERAL_M if lateral is None else lateral
    ws, we = wall.get("start"), wall.get("end")
    lw, ls = _dist(ws, we), _dist(start, end)
    if lw < 1e-6 or ls < 1e-6:
        return None
    ux, uy = (float(we[0]) - float(ws[0])) / lw, (float(we[1]) - float(ws[1])) / lw
    vx, vy = (float(end[0]) - float(start[0])) / ls, (float(end[1]) - float(start[1])) / ls
    if abs(ux * vy - uy * vx) > math.sin(math.radians(WALL_ANGLE_DEG)):
        return None
    along = []
    for q in (start, end):
        dx, dy = float(q[0]) - float(ws[0]), float(q[1]) - float(ws[1])
        if abs(dx * uy - dy * ux) > lateral:
            return None
        along.append(dx * ux + dy * uy)
    lo, hi = max(0.0, min(along)), min(lw, max(along))
    if hi - lo <= 1e-6:
        return None
    least = max(WALL_PIECE_MIN_M, float(wall.get("thickness") or 0.0))
    pieces = [(a, b) for a, b in ((0.0, lo), (hi, lw)) if b - a >= least - 1e-9]
    return [(_pt((float(ws[0]) + ux * a, float(ws[1]) + uy * a)), _pt((float(ws[0]) + ux * b, float(ws[1]) + uy * b)))
            for a, b in pieces]


def _sort_key(t: str, e: dict) -> tuple:
    """The deterministic order of a level's elements of one type: x and y of the anchor rounded to 1 cm, then the
    element itself (its canonical JSON)."""
    a = _anchor(t, e)
    head = (0, round(float(a[0]), 2), round(float(a[1]), 2)) if a else (1, 0.0, 0.0)
    return head + (json.dumps(e, sort_keys=True, ensure_ascii=False),)


# --- the accepted entries and the replay ----------------------------------------------------------------------------

def accepted_entries(accepted: dict) -> dict:
    """The truth's skeleton from an accepted reading (pure): every element keeps its fields, the reader's id becomes
    ``reader_id`` (a hint) and the element gets a truth id from the deterministic order (``_sort_key``):
    ``t_<level>_<kind>_<nnnn>``. The stored reading's own notes (``note``, ``removed``) stay out."""
    out = {k: copy.deepcopy(v) for k, v in accepted.items() if k not in ("per_level", "note", "removed")}
    out["per_level"] = {}
    for lid, lv in (accepted.get("per_level") or {}).items():
        out["per_level"][lid] = {}
        for t in ELEMENT_TYPES:
            els = sorted((copy.deepcopy(e) for e in lv.get(t) or []), key=lambda e: _sort_key(t, e))
            for n, e in enumerate(els, 1):
                rid = e.get("reader_id") or e.get("id")
                e["id"] = f"{TRUTH_ID_PREFIX}{lid}_{TYPE_KIND[t]}_{n:04d}"
                if rid is not None and not is_truth_id(rid):
                    e["reader_id"] = rid
            out["per_level"][lid][t] = els
    return out


def element_from_fields(kind: str, fields: dict, *, source: str, correction: Optional[str],
                        date: Optional[str] = None) -> dict:
    """A truth element of ``kind`` (``KIND_TO_TYPE`` key) from an operation's fields (pure): ``id``, ``label``,
    ``room_type``, ``area``, ``polygon`` (``x,y;x,y;...`` or a list), ``center`` (``x,y``), ``width``, ``wall_id``,
    ``start``, ``end``, ``thickness``, ``size`` (``w,d``), ``turn``. Raises ValueError when the place is missing."""
    t = KIND_TO_TYPE[kind]
    el: dict = {"id": fields.get("id")}
    if t == "rooms":
        poly = _parse_poly(fields.get("polygon"))
        el.update(label=fields.get("label"), room_type=fields.get("room_type"),
                  area=round(float(fields["area"]), ROUND) if fields.get("area") is not None else None,
                  centroid=_parse_xy(fields.get("center")) or centroid(poly), polygon=poly)
        if not el["centroid"]:
            raise ValueError("a room needs --polygon or --center")
    elif t == "walls":
        s, e = _parse_xy(fields.get("start")), _parse_xy(fields.get("end"))
        if not s or not e:
            raise ValueError("a wall needs --start and --end")
        el.update(start=s, end=e, thickness=round(float(fields["thickness"]), ROUND)
                  if fields.get("thickness") is not None else None)
    elif t == "stairs":
        c = _parse_xy(fields.get("center"))
        if not c:
            raise ValueError("a stair needs --center")
        size = _parse_xy(fields.get("size")) if fields.get("size") else None
        el.update(center=c, size=size, rotation_deg=None, room_id=None, turn=fields.get("turn"), flights=[])
    else:
        c = _parse_xy(fields.get("center"))
        if not c:
            raise ValueError(f"a {kind} needs --center")
        el.update(type=kind, width=round(float(fields["width"]), ROUND) if fields.get("width") is not None else None,
                  center=c, wall_id=fields.get("wall_id"))
    el.update(source=source, confidence=None, method="user", correction=correction, added_on=date or today())
    return el


def record_ops(rec: dict) -> list[dict]:
    """The element operations of a record's ``truth_action`` (pure): the ``elements`` list, or the action itself;
    each with its level (the record's when it names none) and kind (the record's element kind when it names none)."""
    act = rec.get("truth_action")
    if not isinstance(act, dict):
        return []
    els = act["elements"] if isinstance(act.get("elements"), list) else [act]
    out = []
    for el in els:
        if not isinstance(el, dict):
            continue
        op = dict(el)
        if op.get("level") is None:
            op["level"] = rec.get("level")
        if op.get("kind") is None:
            op["kind"] = rec.get("element_kind")
        out.append(op)
    return out


def _record_key(rid) -> tuple:
    s = str(rid or "")
    return (len(s), s)


def _number(value, name: str, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} {value!r} is not a number")
    v = float(value)
    if not math.isfinite(v) or (positive and v <= 0):
        raise ValueError(f"{name} {value!r} is not a {'positive ' if positive else ''}finite number")
    return round(v, ROUND)


def _xy(value, name: str, *, positive: bool = False) -> list:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} {value!r} is not two numbers")
    return [_number(value[0], name, positive=positive), _number(value[1], name, positive=positive)]


def _area(poly: list) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]))) / 2.0


def parse_op(op: dict) -> dict:
    """An element operation checked and in its typed form (pure), before anything is applied: ``op`` one of ``OPS``,
    ``kind`` a kind of the truth (or ``level``), the place as numbers (``center``, ``start``, ``end``: two finite
    numbers; ``polygon``: three or more points of positive area), the sizes as positive numbers (``width``,
    ``thickness``, ``size``, ``area``), the texts as texts. A wall shorter than 1 cm or a room of no area is refused.
    Raises ValueError with the reason; a refused operation is ``unmatched`` and changes nothing."""
    if not isinstance(op, dict):
        raise ValueError(f"operation {op!r} is no object")
    what, kind = op.get("op"), op.get("kind")
    if what not in OPS:
        raise ValueError(f"operation {what!r}: one of {', '.join(OPS)}")
    if kind not in tuple(KIND_TO_TYPE) + ("level",) + SPARSE_KINDS:
        raise ValueError(f"kind {kind!r} is no element type of the truth")
    if not isinstance(op.get("level"), str) or not op["level"]:
        raise ValueError(f"level {op.get('level')!r} is no level id")
    out = {"op": what, "kind": kind, "level": op["level"]}
    for k in ("center", "start", "end"):
        if op.get(k) is not None:
            out[k] = _xy(op[k], k)
    if op.get("size") is not None:
        out["size"] = _xy(op["size"], "size", positive=True)
    for k in ("width", "thickness"):
        if op.get(k) is not None:
            out[k] = _number(op[k], k, positive=True)
    for k in ("area", "elevation"):
        if op.get(k) is not None:
            out[k] = _number(op[k], k)
    if op.get("order") is not None:
        if isinstance(op["order"], bool) or not isinstance(op["order"], int):
            raise ValueError(f"order {op['order']!r} is not a whole number")
        out["order"] = op["order"]
    if op.get("polygon") is not None:
        poly = op["polygon"]
        if not isinstance(poly, (list, tuple)) or len(poly) < 3:
            raise ValueError("polygon: three or more points are needed")
        out["polygon"] = [_xy(p, "polygon point") for p in poly]
        if _area(out["polygon"]) < ROOM_MIN_AREA_M2:
            raise ValueError(f"polygon of area {_area(out['polygon']):.4f} m2: a room of no area is refused")
    for k in ("label", "room_type", "turn", "wall_id", "note", "id", "outdoor_kind"):
        if op.get(k) is not None:
            if not isinstance(op[k], str):
                raise ValueError(f"{k} {op[k]!r} is not a text")
            out[k] = op[k]
    if op.get("attrs") is not None:                  # what the user asserted of the element (6 Nov 2026, review G4)
        a = op["attrs"]
        if not isinstance(a, dict) or not a:
            raise ValueError("attrs is no object of asserted attributes")
        for k, v in a.items():
            if k not in ATTR_KEYS:
                raise ValueError(f"attrs: {k!r} is no attribute the score can check ({', '.join(ATTR_KEYS)})")
            if k == "landing_toward":
                v = _xy(v, "landing_toward")
                if math.hypot(*v) < 1e-6:
                    raise ValueError("attrs: landing_toward is no direction")
            elif not isinstance(v, (str, bool)):
                raise ValueError(f"attrs: {k} {v!r} is no text or true/false")
            out.setdefault("attrs", {})[k] = v
    if op.get("frame") is not None:                  # the place in the drawing's own frame (review, origin shifts)
        out["frame"] = parse_frame(op["frame"])
    if op.get("evidence") is not None:
        if not isinstance(op["evidence"], list):
            raise ValueError("evidence is not a list")
        out["evidence"] = copy.deepcopy(op["evidence"])
    t = KIND_TO_TYPE.get(kind)
    if t in OPENING_TYPES or t == "stairs":
        if "center" not in out:
            raise ValueError(f"a {kind} needs its centre")
    elif t == "walls":
        if "start" not in out or "end" not in out:
            raise ValueError("a wall needs its start and end")
        if _dist(out["start"], out["end"]) < WALL_MIN_M:
            raise ValueError("a wall of no length (start and end within 1 cm) is refused")
    elif t == "rooms":
        if "polygon" not in out and "center" not in out:
            raise ValueError("a room needs its polygon or its centre")
    elif kind in SPARSE_KINDS and "polygon" not in out:
        raise ValueError(f"an {kind} space needs its polygon")
    return out


FRAME_POINT_KEYS = ("center", "start", "end")


def parse_frame(frame) -> dict:
    """A place in the drawing's own frame, checked (pure; review of 6 Nov 2026: a record's metre place moves when the
    reader's origin shifts, real15 by 6.7 / 6.5 m): ``file`` (the document), ``page`` (its page number), ``region``
    (the plan region on the page, or None) and the place in page units, as the reading's
    ``documents[].pages[].transform_to_building`` maps them: ``center``, ``start`` and ``end``, or ``polygon``."""
    if not isinstance(frame, dict):
        raise ValueError(f"frame {frame!r} is no object")
    if not isinstance(frame.get("file"), str) or not frame["file"]:
        raise ValueError("frame: the document file is missing")
    if isinstance(frame.get("page"), bool) or not isinstance(frame.get("page"), int):
        raise ValueError(f"frame: page {frame.get('page')!r} is no page number")
    out = {"file": frame["file"], "page": frame["page"], "region": frame.get("region")}
    if out["region"] is not None and not isinstance(out["region"], str):
        raise ValueError(f"frame: region {out['region']!r} is no region id")
    for k in FRAME_POINT_KEYS:
        if frame.get(k) is not None:
            out[k] = [_fnum(v, f"frame {k}") for v in _xy_raw(frame[k], f"frame {k}")]
    if frame.get("polygon") is not None:
        if not isinstance(frame["polygon"], (list, tuple)) or len(frame["polygon"]) < 3:
            raise ValueError("frame polygon: three or more points are needed")
        out["polygon"] = [[_fnum(v, "frame polygon") for v in _xy_raw(q, "frame polygon")] for q in frame["polygon"]]
    if not any(k in out for k in FRAME_POINT_KEYS + ("polygon",)):
        raise ValueError("frame: no place given")
    return out


def _fnum(value, name: str) -> float:
    """A frame coordinate: a finite number kept to 1e-6 page units (a page unit can be 50 m: millimetre rounding of
    building metres would move the place by centimetres)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} {value!r} is not a finite number")
    return round(float(value), 6)


def _xy_raw(value, name: str) -> list:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} {value!r} is not two numbers")
    return list(value)


def frame_transform(building: Optional[dict], frame: dict, level_id: Optional[str] = None) -> Optional[list]:
    """The reading's map from the frame's page (and region) to building metres: the ``transform_to_building``
    ``[a, b, c, d, e, f]`` of that page entry (x = a*u + b*v + c, y = d*u + e*v + f), the base variant first; None when
    the reading has no such page."""
    for doc in (building or {}).get("documents") or []:
        if doc.get("file") != frame.get("file"):
            continue
        pages = [pg for pg in doc.get("pages") or [] if pg.get("page") == frame.get("page")
                 and pg.get("region_id") == frame.get("region") and pg.get("transform_to_building")]
        # one drawn region may serve several levels, each registered with its own shift: the level's own entry first
        pages.sort(key=lambda pg: (level_id is not None and pg.get("level_id") != level_id,
                                   pg.get("variant") not in (None, "base")))
        if pages:
            return list(pages[0]["transform_to_building"])
    return None


def _apply(t: list, q) -> list:
    return _pt((t[0] * q[0] + t[1] * q[1] + t[2], t[3] * q[0] + t[4] * q[1] + t[5]))


def _invert(t: list, q) -> list:
    det = t[0] * t[4] - t[1] * t[3]
    x, y = q[0] - t[2], q[1] - t[5]
    return [round((t[4] * x - t[1] * y) / det, 6), round((-t[3] * x + t[0] * y) / det, 6)]


def place_from_frame(entry: dict, building: Optional[dict],
                     level_id: Optional[str] = None) -> tuple[dict, Optional[str]]:
    """``(entry, note)``: an entry with a drawing-frame place gets its metre place from the reading's own transform
    (a copy; the centroid of a polygon follows); without a frame, or when the reading has no such page, the entry
    keeps its metre place and the note says why."""
    frame = entry.get("frame")
    if not frame:
        return entry, None
    t = frame_transform(building, frame, level_id)
    if t is None:
        return entry, f"the reading has no page {frame.get('file')} p{frame.get('page')} {frame.get('region')}"
    out = dict(entry)
    for k in FRAME_POINT_KEYS:
        if frame.get(k) is not None:
            out[k] = _apply(t, frame[k])
    if frame.get("polygon"):
        out["polygon"] = [_apply(t, q) for q in frame["polygon"]]
        out["centroid"] = centroid(out["polygon"])
    return out, None


def frame_of(place: dict, building: dict, level_id: str) -> Optional[dict]:
    """The drawing-frame place of a metre place on a level of a reading (the inverse of the level's page transform),
    for the backfill of the records; None when the level's page has no transform."""
    lv = next((x for x in building.get("levels") or [] if x.get("id") == level_id), None)
    if lv is None:
        return None
    for doc in building.get("documents") or []:
        for pg in doc.get("pages") or []:
            if pg.get("level_id") != level_id or pg.get("region_id") != lv.get("region_id"):
                continue
            t = pg.get("transform_to_building")
            if not t or pg.get("variant") not in (None, "base") or abs(t[0] * t[4] - t[1] * t[3]) < 1e-12:
                continue
            out = {"file": doc.get("file"), "page": pg.get("page"), "region": pg.get("region_id")}
            for k in FRAME_POINT_KEYS:
                if place.get(k) is not None:
                    out[k] = _invert(t, place[k])
            if place.get("polygon"):
                out["polygon"] = [_invert(t, q) for q in place["polygon"]]
            return out
    return None


def _line(w: dict, start, end, lateral: float) -> Optional[tuple]:
    """``(a0, a1)``: where wall ``w`` lies along the span ``start``-``end`` (metres from ``start``), when it is on
    the span's line (parallel within ``WALL_ANGLE_DEG``, both its ends within ``lateral`` of the line); else None."""
    ls, lw = _dist(start, end), _dist(w["start"], w["end"])
    if ls < 1e-9 or lw < 1e-9:
        return None
    ux, uy = (float(end[0]) - float(start[0])) / ls, (float(end[1]) - float(start[1])) / ls
    vx, vy = (float(w["end"][0]) - float(w["start"][0])) / lw, (float(w["end"][1]) - float(w["start"][1])) / lw
    if abs(ux * vy - uy * vx) > math.sin(math.radians(WALL_ANGLE_DEG)):
        return None
    along = []
    for q in (w["start"], w["end"]):
        dx, dy = float(q[0]) - float(start[0]), float(q[1]) - float(start[1])
        if abs(dx * uy - dy * ux) > lateral:
            return None
        along.append(dx * ux + dy * uy)
    return min(along), max(along)


def _corrections_of(*elements) -> list:
    """The record ids of the elements' ``corrections``, in record order, each once."""
    ids = {c for e in elements for c in (e.get("corrections") or [])}
    return sorted(ids, key=_record_key)


class _Replay:
    """The replay of the records' operations on a truth (in place). Every operation is checked first
    (``parse_op``); it is applied to its level and, when it does not apply, the level is put back as it was: an
    ``unmatched`` operation changes nothing."""

    def __init__(self, truth: dict):
        self.truth = truth
        self.count: dict = {}

    # -- the element bookkeeping
    def _new_id(self, rid: str) -> str:
        self.count[rid] = self.count.get(rid, 0) + 1
        return f"{USER_ID_PREFIX}{rid}_{self.count[rid]}"

    def _touch(self, el: dict, rec: dict, op: dict, changed=(), when: str = "confirmed_on", inherit=()) -> dict:
        rid = rec["id"]
        ids = _corrections_of(el, *inherit)
        if rid not in ids:
            ids.append(rid)
        el["corrections"] = ids
        el["correction"] = rid
        el["source"] = SOURCE_USER
        if changed:
            el["changed"] = sorted(set(el.get("changed") or []) | set(changed))
            el["method"] = "user"
            el["confidence"] = None
        if op.get("note"):
            el["note"] = str(op["note"])
        if op.get("evidence"):
            el["evidence"] = list(op["evidence"])
        el[when] = rec.get("date")
        return el

    def _new(self, rec: dict, op: dict, kind: str, absent: bool = False, base: Optional[dict] = None,
             inherit=()) -> dict:
        if base is not None:                          # a negated element keeps what the reading said of it
            el = copy.deepcopy(base)
        else:
            el = element_from_fields(kind, op, source=SOURCE_USER, correction=rec["id"], date=rec.get("date"))
        hint = op.get("id")
        el["id"] = self._new_id(rec["id"])
        if hint and not is_truth_id(hint):
            el["reader_id"] = hint
        elif base is None:
            el.pop("reader_id", None)
        if absent:
            el["absent"] = True
            el.pop("added_on", None)
            return self._touch(el, rec, op, when="removed_on", inherit=inherit)
        return self._touch(el, rec, op, when="added_on", inherit=inherit)

    # -- one operation
    def apply(self, rec: dict, raw: dict, n: int) -> dict:
        entry = {"record": rec["id"], "n": n, "op": raw.get("op"), "kind": raw.get("kind"), "level": raw.get("level")}

        def unmatched(why):
            return dict(entry, state="unmatched", why=why)

        try:
            op = parse_op(raw)
        except ValueError as exc:
            return unmatched(f"the operation is refused: {exc}")
        place = op.get("center") or op.get("start") or (centroid(op["polygon"]) if op.get("polygon") else None)
        if place is not None:
            entry["place"] = place
        kind, lid = op["kind"], op["level"]
        if kind == "level":
            return self._level(rec, op, entry, unmatched)
        if kind not in KIND_TO_TYPE:
            return unmatched(f"an accepted reading holds no {kind} spaces (a sparse truth's kind only)")
        per = self.truth.get("per_level") or {}
        lv = per.get(lid)
        if lv is None:
            return unmatched(f"level {lid!r} is not in the truth (left out, not accepted, or unknown): no level comes "
                             f"back through a correction")
        for t in ELEMENT_TYPES:
            lv.setdefault(t, [])
        saved, count = copy.deepcopy(lv), dict(self.count)
        t = KIND_TO_TYPE[kind]
        try:
            if t in OPENING_TYPES or t == "stairs":
                res = self._point(rec, op, entry, unmatched, lv, kind, t)
            elif t == "rooms":
                res = self._room(rec, op, entry, unmatched, lv, kind)
            else:
                res = self._wall(rec, op, entry, unmatched, lv, kind)
        except (TypeError, ValueError, KeyError, ZeroDivisionError) as exc:
            res = unmatched(f"the operation could not be applied: {exc}")
        if res.get("state") == "unmatched":                       # nothing of it stays
            per[lid] = saved
            self.count = count
        return res

    def _level(self, rec, op, entry, unmatched):
        lid = op["level"]
        lv = next((x for x in self.truth.get("levels") or [] if x["id"] == lid), None)
        if lv is None:
            return unmatched(f"the level {lid!r} is not in the accepted reading: accept the reading first (no "
                             f"correction creates a level)")
        if op["op"] == "remove":
            return unmatched("a level cannot be negated by a correction: leave it out in the baseline")
        state = "confirmed"
        if op["op"] in ("add", "retype"):
            for k in ("label", "elevation", "order"):
                if op.get(k) is not None and lv.get(k) != op[k]:
                    lv[k] = op[k]
                    state = "changed"
        lv["source"] = SOURCE_USER
        ids = _corrections_of(lv)
        if rec["id"] not in ids:
            ids.append(rec["id"])
        lv["corrections"], lv["correction"] = ids, rec["id"]
        return dict(entry, state=state)

    @staticmethod
    def _near(lv, lists, center, tol, absent=False) -> list:
        out = []
        for t in lists:
            for e in lv.get(t) or []:
                if bool(e.get("absent")) != absent or not e.get("center"):
                    continue
                d = _dist(e["center"], center)
                if d <= tol + 1e-9:
                    out.append((d, t, e))
        return sorted(out, key=lambda x: (round(x[0], 6), x[1], str(x[2].get("id"))))

    def _point(self, rec, op, entry, unmatched, lv, kind, t):
        from wenart.reading_check import score as SC

        what, center = op["op"], op["center"]
        tol = SC.STAIR_CENTER_M if t == "stairs" else SC.OPENING_CENTER_M
        klass = ("stairs",) if t == "stairs" else OPENING_TYPES
        if what == "remove":
            near = self._near(lv, (t,), center, tol)
            removed = []
            if near:
                first = near[0][2]
                for _d, _t, e in near:
                    if e is first or _dist(e["center"], first["center"]) <= DUPLICATE_M:
                        lv[t].remove(e)
                        removed.append(e)
            old = self._near(lv, (t,), center, tol, absent=True)
            if old:                                              # a negation already there: the records compose
                self._touch(old[0][2], rec, op, when="removed_on", inherit=removed)
                state = "negated again"
            else:
                base = None
                if removed:
                    base = dict(removed[0], center=center)
                    if op.get("width") is not None and t != "stairs":
                        base["width"] = op["width"]
                    if op.get("size") is not None and t == "stairs":
                        base["size"] = op["size"]
                lv[t].append(self._new(rec, op, kind, absent=True, base=base, inherit=removed[1:]))
                state = "removed" if removed else "negated"
            out = dict(entry, state=state)
            if removed:
                out["removed"] = len(removed)
            return out
        if what == "confirm":
            near = self._near(lv, (t,), center, tol)
            if not near:
                return unmatched(f"no {kind} at the place to confirm: nothing invented")
            self._touch(near[0][2], rec, op)
            return dict(entry, state="confirmed")
        if what == "retype":
            if t == "stairs":
                return unmatched("a stair has no type to change")
            near = self._near(lv, klass, center, tol)
            if not near:
                return unmatched("nothing of the opening class at the place to retype: nothing invented")
            _d, src, el = near[0]
            changed = []
            if src != t:
                lv[src].remove(el)
                lv[t].append(el)
                changed.append("type")
            el["type"] = kind
            self._touch(el, rec, op, changed)
            return dict(entry, state="retyped" if changed else "confirmed")
        # add
        near = self._near(lv, klass, center, tol)
        neg = self._near(lv, klass, center, tol, absent=True)
        if near and not (neg and neg[0][0] + NEAR_EPS_M < near[0][0]):
            _d, src, el = near[0]
            changed = []
            if src != t:
                lv[src].remove(el)
                lv[t].append(el)
                changed.append("type")
            if t != "stairs":
                el["type"] = kind
                keys = (("center", center), ("width", op.get("width")))
            else:
                keys = (("center", center), ("size", op.get("size")), ("turn", op.get("turn")))
            for key, value in keys:
                if value is not None and el.get(key) != value:
                    el[key] = value
                    changed.append(key)
            dropped = [e for _d, _t, e in self._near(lv, (t,), center, tol, absent=True)]
            self._touch(el, rec, op, changed, inherit=dropped)
            state = "replaced" if changed else "confirmed"
        else:
            # a new element; at a negated place (the record or an earlier one removed the element there) it
            # carries the negation's records too: one element, every record that touched it
            dropped = [e for _d, _t, e in self._near(lv, (t,), center, tol, absent=True)]
            inherit = dropped + ([neg[0][2]] if neg and neg[0][2] not in dropped else [])
            el = self._new(rec, op, kind, inherit=inherit)
            lv[t].append(el)
            state, changed = "added", []
        for e in dropped:                                        # the newer record wins over its own kind's negation
            lv[t].remove(e)
        out = dict(entry, state=state)
        if state == "replaced":
            out["changed"] = sorted(set(changed))
        if dropped:
            out["dropped_negations"] = len(dropped)
        return out

    @staticmethod
    def _room_probe(op) -> dict:
        poly = op.get("polygon") or []
        return {"label": op.get("label"), "polygon": poly,
                "centroid": centroid(poly) if len(poly) >= 3 else op.get("center")}

    @staticmethod
    def _room_at(cands: list, probe: dict) -> Optional[dict]:
        """The room of ``cands`` at the probe's place. With a polygon the overlap decides: the room of the largest
        IoU, at least ``score.ROOM_IOU_MIN`` (a neighbour with the same label is never the room at a polygon).
        Without one: the room holding the probe's centre (the same label first), or the same label within the room
        rule's distance."""
        from wenart.reading_check import score as SC

        if len(probe["polygon"]) >= 3:
            best = sorted(((-SC.polygon_iou(probe["polygon"], e.get("polygon")), str(e.get("id"))), i)
                          for i, e in enumerate(cands))
            if best and -best[0][0][0] >= SC.ROOM_IOU_MIN:
                return cands[best[0][1]]
            return None
        c = probe.get("centroid")
        if not c:
            return None
        holding = [e for e in cands if len(e.get("polygon") or []) >= 3 and _inside(c, e["polygon"])]
        lbl = norm_label(probe.get("label"))
        same = [e for e in holding if lbl and norm_label(e.get("label")) == lbl]
        if same or holding:
            return (same or holding)[0]
        if lbl:
            near = sorted((_dist(e["centroid"], c), str(e.get("id")), i) for i, e in enumerate(cands)
                          if e.get("centroid") and norm_label(e.get("label")) == lbl
                          and _dist(e["centroid"], c) <= SC.ROOM_CENTROID_M)
            return cands[near[0][2]] if near else None
        return None

    def _room_negations(self, lv, el) -> list:
        """The negated rooms at a room's place (the overlap decides, as for a probe with a polygon)."""
        from wenart.reading_check import score as SC

        return [e for e in lv["rooms"] if e.get("absent") and e is not el
                and SC.polygon_iou(e.get("polygon"), el.get("polygon")) >= SC.ROOM_IOU_MIN]

    def _room(self, rec, op, entry, unmatched, lv, kind):
        from wenart.reading_check import score as SC

        what = op["op"]
        probe = self._room_probe(op)
        has_poly = len(probe["polygon"]) >= 3
        pos = positives(lv["rooms"])
        hit = self._room_at(pos, probe)
        if what == "remove":
            removed = []
            if hit is not None:
                removed = [hit] + [e for e in pos if e is not hit
                                   and SC.polygon_iou(e.get("polygon"), hit.get("polygon")) >= ROOM_DUPLICATE_IOU]
                for e in removed:
                    lv["rooms"].remove(e)
            elif not has_poly:
                return unmatched("a room given by its centre alone, with no room there, could never match a reading: "
                                 "give its polygon")
            shape = probe["polygon"] if has_poly else (removed[0].get("polygon") or [])
            old = self._room_at([e for e in lv["rooms"] if e.get("absent")], dict(probe, polygon=shape))
            if old is not None:
                self._touch(old, rec, op, when="removed_on", inherit=removed)
                out = dict(entry, state="negated again")
            else:
                base = None
                if removed:
                    base = copy.deepcopy(removed[0])
                    if has_poly:
                        base.update(polygon=probe["polygon"], centroid=probe["centroid"])
                    for k in ("label", "room_type"):
                        if op.get(k) is not None:
                            base[k] = op[k]
                lv["rooms"].append(self._new(rec, op, kind, absent=True, base=base, inherit=removed[1:]))
                out = dict(entry, state="removed" if removed else "negated")
            if removed:
                out["removed"] = len(removed)
            return out
        if hit is None:
            if what in ("confirm", "retype"):
                return unmatched(f"no room at the place to {what}: nothing invented")
            if not has_poly:
                return unmatched("a room given by its centre alone, with no room there, could never match a reading: "
                                 "give its polygon")
            el = self._new(rec, op, kind)
            dropped = self._room_negations(lv, el)
            if dropped:
                self._touch(el, rec, op, when="added_on", inherit=dropped)
            lv["rooms"].append(el)
            out = dict(entry, state="added")
        else:
            changed = []
            if what != "confirm":
                for k in ("label", "room_type"):
                    if op.get(k) is not None and hit.get(k) != op[k]:
                        hit[k] = op[k]
                        changed.append(k)
            if what == "add" and has_poly and hit.get("polygon") != probe["polygon"]:
                # the user's room: its polygon (and its area) win, as an opening's place does
                hit.update(polygon=probe["polygon"], centroid=probe["centroid"],
                           area=op["area"] if op.get("area") is not None else round(_area(probe["polygon"]), ROUND))
                changed.append("polygon")
            el = hit
            dropped = self._room_negations(lv, el)
            self._touch(el, rec, op, changed, inherit=dropped)
            out = dict(entry, state=("retyped" if what == "retype" else "replaced") if changed else "confirmed")
            if changed:
                out["changed"] = changed
        for e in dropped:
            lv["rooms"].remove(e)
        if dropped:
            out["dropped_negations"] = len(dropped)
        return out

    def _wall(self, rec, op, entry, unmatched, lv, kind):
        from wenart.reading_check import score as SC

        what = op["op"]
        s, e = op["start"], op["end"]
        span = _dist(s, e)
        if what == "retype":
            return unmatched("a wall has no type to change")
        if what == "remove":
            cut = 0
            for w in list(lv["walls"]):
                if w.get("absent"):
                    continue
                pieces = _cut(w, s, e)
                if pieces is None:
                    continue
                at = lv["walls"].index(w)
                lv["walls"].remove(w)
                cut += 1
                for k, (ps, pe) in enumerate(pieces, 1):
                    piece = dict(copy.deepcopy(w), id=f"{w['id']}.{k}", start=ps, end=pe)
                    piece["cut_by"] = list(w.get("cut_by") or []) + [rec["id"]]
                    lv["walls"].insert(at + k - 1, piece)
            # an earlier negated span on the line that overlaps or touches this one: one negation, their union
            old = []
            for x in lv["walls"]:
                if x.get("absent"):
                    pos_ = _line(x, s, e, SC.WALL_LATERAL_M)
                    if pos_ is not None and pos_[1] >= -WALL_MIN_M and pos_[0] <= span + WALL_MIN_M:
                        old.append((x, pos_))
            if old:
                x, (a0, a1) = old[0]
                lo, hi = min(0.0, a0), max(span, a1)
                ux, uy = (e[0] - s[0]) / span, (e[1] - s[1]) / span
                new_s, new_e = _pt((s[0] + ux * lo, s[1] + uy * lo)), _pt((s[0] + ux * hi, s[1] + uy * hi))
                if [x["start"], x["end"]] not in ([new_s, new_e], [new_e, new_s]):
                    x["start"], x["end"] = new_s, new_e
                for y, _p in old[1:]:                               # spans the new one bridges join it too
                    lv["walls"].remove(y)
                self._touch(x, rec, op, when="removed_on", inherit=[y for y, _p in old[1:]])
                out = dict(entry, state="negated again")
            else:
                lv["walls"].append(self._new(rec, op, kind, absent=True))
                out = dict(entry, state="cut" if cut else "negated")
            if cut:
                out["cut"] = cut
            return out
        # add or confirm: a wall on the span's line that overlaps it is the user's wall (its centre line within
        # WALL_SAME_LINE_M, or within the score's lateral tolerance with a thickness the score would match)
        user_t = op.get("thickness")
        on = []
        for w in positives(lv["walls"]):
            pos_ = _line(w, s, e, SC.WALL_LATERAL_M)
            if pos_ is None or min(span, pos_[1]) - max(0.0, pos_[0]) <= WALL_MIN_M:
                continue
            same_line = _line(w, s, e, WALL_SAME_LINE_M) is not None
            same_size = user_t is None or w.get("thickness") is None or \
                abs(float(w["thickness"]) - user_t) <= SC.WALL_THICKNESS_M
            if same_line or same_size:
                on.append((w, pos_))
        if not on:
            if what == "confirm":
                return unmatched("no wall at the place to confirm: nothing invented")
            el = self._new(rec, op, kind)
            lv["walls"].append(el)
            out, dropped = dict(entry, state="added"), self._wall_negations(lv, el)
            if dropped:
                self._touch(el, rec, op, when="added_on", inherit=dropped)
        else:
            on.sort(key=lambda wp: (-_dist(wp[0]["start"], wp[0]["end"]), _sort_key("walls", wp[0])))
            host, (h0, h1) = on[0]
            changed, joined = [], []
            if what == "add":
                # the user's span is covered: the host is extended over it, and the walls of the line it then
                # reaches beyond its own drawn extent join it; a wall inside the host's drawn extent stays as drawn
                lo, hi = min(0.0, h0), max(span, h1)
                for w, (a0, a1) in on[1:]:
                    if a0 >= h0 - WALL_MIN_M and a1 <= h1 + WALL_MIN_M:
                        continue
                    joined.append(w)
                    lo, hi = min(lo, a0), max(hi, a1)
                hs, he = host["start"], host["end"]
                hl = _dist(hs, he)
                hx, hy = (he[0] - hs[0]) / hl, (he[1] - hs[1]) / hl
                ux, uy = (e[0] - s[0]) / span, (e[1] - s[1]) / span
                ends = [(s[0] + ux * a, s[1] + uy * a) for a in (lo, hi)]
                along = sorted((q[0] - hs[0]) * hx + (q[1] - hs[1]) * hy for q in ends)
                new_s = _pt((hs[0] + hx * along[0], hs[1] + hy * along[0]))
                new_e = _pt((hs[0] + hx * along[1], hs[1] + hy * along[1]))
                if _dist(new_s, hs) > WALL_MIN_M or _dist(new_e, he) > WALL_MIN_M:
                    host["start"], host["end"] = new_s, new_e
                    changed += ["start", "end"]
                if user_t is not None and host.get("thickness") != user_t:
                    host["thickness"] = user_t
                    changed.append("thickness")
                for w in joined:
                    lv["walls"].remove(w)
                if joined:
                    changed.append("joined")
            el = host
            dropped = self._wall_negations(lv, el)
            self._touch(el, rec, op, changed, inherit=joined + dropped)
            state = "confirmed"
            if joined:
                state = "joined"
            elif "start" in changed:
                state = "extended"
            elif changed:
                state = "replaced"
            out = dict(entry, state=state)
            if changed:
                out["changed"] = sorted(set(changed))
            if joined:
                out["joined"] = len(joined)
        for x in dropped:
            lv["walls"].remove(x)
        if dropped:
            out["dropped_negations"] = len(dropped)
        return out

    @staticmethod
    def _wall_negations(lv, el) -> list:
        """The negated spans on a wall's line that overlap it (a user's wall there wins over them)."""
        from wenart.reading_check import score as SC

        span = _dist(el["start"], el["end"])
        out = []
        for x in lv["walls"]:
            if x.get("absent") and x is not el:
                pos_ = _line(x, el["start"], el["end"], SC.WALL_LATERAL_M)
                if pos_ is not None and min(span, pos_[1]) - max(0.0, pos_[0]) > WALL_MIN_M:
                    out.append(x)
        return out


def build_truth(project: str, accepted: dict, records: Iterable[dict]) -> dict:
    """The truth of a project (pure): the accepted reading's entries (``accepted_entries``) and the replay of the
    project's applicable records in id order (the module docstring). Every list is in the deterministic order
    (``_sort_key``); the snapshot names what it was built from (``built_from``) and what each operation did
    (``build_report``: by record, operation number and place, never by an element id). The same inputs give the
    same bytes."""
    truth = accepted_entries(accepted)
    replay = _Replay(truth)
    applied, unmatched, not_replayed, replayed = [], [], [], []
    mine = sorted((r for r in records if r.get("project") == project), key=lambda r: _record_key(r.get("id")))
    for rec in mine:
        why = correction_applicable(rec)
        if why is None and not record_ops(rec):
            why = "no truth action (nothing placeable to replay)"
        if why:
            not_replayed.append({"record": rec.get("id"), "why": why})
            continue
        replayed.append(rec["id"])
        for n, op in enumerate(record_ops(rec), 1):
            if op.get(SCOPE_OFF):                    # off the record's storeys (truth scope): reported, not replayed
                applied.append({"record": rec["id"], "n": n, "op": op.get("op"), "kind": op.get("kind"),
                                "level": op.get("level"), "state": SCOPE_OFF})
                continue
            res = replay.apply(rec, op, n)
            (unmatched if res.get("state") == "unmatched" else applied).append(res)
    for lid, lv in (truth.get("per_level") or {}).items():
        for t in ELEMENT_TYPES:
            lv[t] = sorted(lv.get(t) or [], key=lambda e: _sort_key(t, e))
    touched = sorted({res["record"] for res in applied}, key=_record_key)
    truth.pop("corrections", None)
    if touched:
        truth["corrections"] = touched
    truth["built_from"] = {"reading": accepted.get("stored_as") or accepted.get("truth_file"),
                           "reading_commit": accepted.get("commit"), "records": replayed}
    truth.pop("stored_as", None)
    truth["build_report"] = {"applied": applied, "unmatched": unmatched, "not_replayed": not_replayed}
    return truth


# --- the sparse truth of a real project: the user's corrections only (6 Nov 2026) ----------------------------------
#
# User, 6 Nov 2026: "I have never reviewed real21 with my eyes"; "Only consider my revision with the screenshot I have
# given into previous projects others I have not seen". No real reading was ever reviewed as a whole: what the user
# saw are the places of the screenshots, recorded as correction records. A real project's truth is therefore SPARSE:
# it starts empty and holds only what the applicable records assert, replayed in record order by place so a later
# record overrides an earlier one at the same place:
#
# - add / confirm / retype -> a present entry (kind, level, place; the type and the width, a room's label and type, a
#   wall's thickness, a stair's size when the record gives them; what the newer operation leaves out is taken from the
#   entry it replaces);
# - remove, or a negated wall span -> an absent entry (a wall span cuts the entries on its line);
# - a record with no place that explicitly gives something checkable for the project (``truth_assert``: the level
#   count, the storey heights, a level's floor height, the ground height) -> a project-level assertion with its
#   tolerance; any other record without a truth action is listed ``not_measurable`` with the reason.
#
# "The same place": doors, windows and openings are one class within ``score.OPENING_CENTER_M`` (a newer add of any of
# the three replaces the present entry of the class; a remove touches its own type only, so "no window here" and "a
# door here" stand side by side), stairs within ``score.STAIR_CENTER_M``, rooms by polygon IoU >=
# ``score.ROOM_IOU_MIN`` (or the room holding a centre), walls on one line (``_cut``), assertions by what they assert
# (and the level). The score judges each entry satisfied or not on a reading (``score.match_sparse``); nothing the
# truth does not list is judged.

def is_sparse(truth: Optional[dict]) -> bool:
    """True for a sparse truth (the user's corrections only; ``score.match_sparse`` judges it)."""
    return bool(truth) and truth.get("sparse") is True


def record_asserts(rec: dict) -> list[dict]:
    """The project-level assertions of a record (its ``truth_assert`` list; pure)."""
    a = rec.get("truth_assert")
    return [x for x in a if isinstance(x, dict)] if isinstance(a, list) else []


def parse_assert(a: dict) -> dict:
    """A project-level assertion checked and in its typed form (pure): ``what`` one of ``ASSERT_KINDS``;
    ``level_count`` a whole ``value`` >= 1; ``storey_heights`` the storeys' floor heights over the lowest one
    (``values``, ascending, the first 0); ``level_elevation`` a ``level`` id and its ``value``; ``ground_z`` the ground
    height ``value``; heights with a positive ``tolerance`` (default ``ASSERT_TOL_M``). Raises ValueError."""
    if not isinstance(a, dict):
        raise ValueError(f"assertion {a!r} is no object")
    what = a.get("what")
    if what not in ASSERT_KINDS:
        raise ValueError(f"assertion {what!r}: one of {', '.join(ASSERT_KINDS)}")
    out: dict = {"what": what}
    if what == "level_count":
        v = a.get("value")
        if isinstance(v, bool) or not isinstance(v, int) or v < 1:
            raise ValueError(f"level_count {v!r} is no whole number >= 1")
        out["value"] = v
    else:
        out["tolerance"] = _number(a.get("tolerance", ASSERT_TOL_M), "tolerance", positive=True)
        if what == "storey_heights":
            vals = a.get("values")
            if not isinstance(vals, list) or not vals:
                raise ValueError("storey_heights needs its values")
            out["values"] = [_number(v, "storey height") for v in vals]
            if out["values"][0] != 0.0 or out["values"] != sorted(out["values"]):
                raise ValueError("storey_heights: ascending heights over the lowest storey (the first 0)")
        else:
            out["value"] = _number(a.get("value"), what)
        if what == "level_elevation":
            if not isinstance(a.get("level"), str) or not a["level"]:
                raise ValueError(f"level_elevation: level {a.get('level')!r} is no level id")
            out["level"] = a["level"]
    for k in ("note", "source"):
        if a.get(k) is not None:
            if not isinstance(a[k], str):
                raise ValueError(f"{k} {a[k]!r} is not a text")
            out[k] = a[k]
    return out


def not_measurable_why(rec: dict) -> str:
    """Why an applicable record gives the sparse truth nothing to check (pure): its own ``why`` (no element) or
    ``place_note`` (no place), else the bare fact."""
    for k in ("truth_note", "why", "place_note"):
        if str(rec.get(k) or "").strip():
            return f"not measurable yet: {rec[k]}"
    return "not measurable yet: no truth action (no place) and no project-level assertion"


def _level_key(lid: str) -> tuple:
    """Levels in storey order by their id (``L-2`` < ``L-1`` < ``L-1b`` < ``L0`` < ``L1``), others after."""
    s = str(lid)
    if s[:1] == "L":
        num, i = "", 1
        if s[i:i + 1] == "-":
            num, i = "-", 2
        while i < len(s) and s[i].isdigit():
            num += s[i]
            i += 1
        if num not in ("", "-"):
            return (0, int(num), s[i:])
    return (1, 0, s)


_INHERIT = ("label", "room_type", "polygon", "centroid", "size", "turn", "attrs", "frame", "outdoor_kind")
MACHINE_COPIES = ("width", "thickness", "wall_id", "area")   # never asserted by the user: kept out of sparse entries


class _Sparse:
    """The replay of the records' operations on an empty truth (in place): every entry is an assertion of a record.
    Every operation is checked first (``parse_op``); an operation that does not apply changes nothing."""

    def __init__(self, truth: dict):
        self.truth = truth

    @staticmethod
    def _ids(*entries) -> list:
        return _corrections_of(*entries)

    def _entry(self, rec: dict, op: dict, n: int, kind: str, *, absent: bool = False, inherit=(),
               base: Optional[dict] = None) -> dict:
        if kind in SPARSE_KINDS:
            poly = _poly(op.get("polygon"))
            el = {"id": None, "label": op.get("label"), "outdoor_kind": op.get("outdoor_kind"), "polygon": poly,
                  "centroid": centroid(poly), "source": SOURCE_USER, "confidence": None, "method": "user",
                  "correction": rec["id"], "added_on": rec.get("date")}
        else:
            el = element_from_fields(kind, op, source=SOURCE_USER, correction=rec["id"], date=rec.get("date"))
        for e in ([base] if base else []):                 # what the newer operation leaves out, from the replaced one
            for k in _INHERIT:
                if el.get(k) in (None, [], "") and e.get(k) not in (None, [], ""):
                    el[k] = copy.deepcopy(e[k])
        # review of 6 Nov 2026 (F3, F5): the truth asserts only what the user said; a width, a wall thickness, an area
        # or the reader's wall id copied from the reading the record was located on is no assertion of the user's
        for k in MACHINE_COPIES:
            el.pop(k, None)
        if op.get("attrs"):
            el["attrs"] = dict(op["attrs"])
        if op.get("frame"):
            el["frame"] = copy.deepcopy(op["frame"])
        if kind == "room" and not el.get("centroid") and el.get("polygon"):
            el["centroid"] = centroid(el["polygon"])
        el["id"] = f"{USER_ID_PREFIX}{rec['id']}_{n}"
        hint = op.get("id")
        if hint and not is_truth_id(hint):
            el["reader_id"] = hint
        ids = self._ids(*inherit)
        if rec["id"] not in ids:
            ids.append(rec["id"])
        el["corrections"], el["correction"] = ids, rec["id"]
        if op.get("note"):
            el["note"] = str(op["note"])
        if op.get("evidence"):
            el["evidence"] = list(op["evidence"])
        if absent:
            el["absent"] = True
            el.pop("added_on", None)
            el["removed_on"] = rec.get("date")
        return el

    @staticmethod
    def _touch(el: dict, rec: dict, op: dict, inherit=()) -> None:
        ids = _corrections_of(el, *inherit)
        if rec["id"] not in ids:
            ids.append(rec["id"])
        el["corrections"], el["correction"] = ids, rec["id"]
        if op.get("note"):
            el["note"] = str(op["note"])

    def apply(self, rec: dict, raw: dict, n: int) -> dict:
        entry = {"record": rec["id"], "n": n, "op": raw.get("op"), "kind": raw.get("kind"), "level": raw.get("level")}

        def unmatched(why):
            return dict(entry, state="unmatched", why=why)

        try:
            op = parse_op(raw)
        except ValueError as exc:
            return unmatched(f"the operation is refused: {exc}")
        place = op.get("center") or op.get("start") or (centroid(op["polygon"]) if op.get("polygon") else None)
        if place is not None:
            entry["place"] = place
        kind, lid = op["kind"], op["level"]
        if kind == "level":
            return self._level(rec, op, entry, unmatched)
        per = self.truth.setdefault("per_level", {})
        had = lid in per
        saved = copy.deepcopy(per.get(lid))
        lv = per.setdefault(lid, {t: [] for t in ELEMENT_TYPES})
        for t in ELEMENT_TYPES:
            lv.setdefault(t, [])
        t = KIND_TO_TYPE.get(kind) or kind
        if kind in SPARSE_KINDS:
            lv.setdefault(kind, [])
        try:
            if t in OPENING_TYPES or t == "stairs":
                res = self._point(rec, op, n, entry, unmatched, lv, kind, t)
            elif t == "rooms" or kind in SPARSE_KINDS:
                res = self._room(rec, op, n, entry, unmatched, lv, kind, key=t)
            else:
                res = self._wall(rec, op, n, entry, unmatched, lv, kind)
        except (TypeError, ValueError, KeyError, ZeroDivisionError) as exc:
            res = unmatched(f"the operation could not be applied: {exc}")
        if res.get("state") == "unmatched":                       # nothing of it stays
            if had:
                per[lid] = saved
            else:
                per.pop(lid, None)
        return res

    def _level(self, rec, op, entry, unmatched):
        if op["op"] == "remove":
            return unmatched("a level cannot be negated by a correction")
        levels = self.truth.setdefault("levels", [])
        lv = next((x for x in levels if x["id"] == op["level"]), None)
        state = "changed" if lv is not None else "asserted"
        if lv is None:
            lv = {"id": op["level"], "source": SOURCE_USER}
            levels.append(lv)
        for k in ("label", "elevation", "order"):
            if op.get(k) is not None:
                lv[k] = op[k]
        lv["asserted"] = True
        ids = _corrections_of(lv)
        if rec["id"] not in ids:
            ids.append(rec["id"])
        lv["corrections"], lv["correction"] = ids, rec["id"]
        return dict(entry, state=state)

    def _point(self, rec, op, n, entry, unmatched, lv, kind, t):
        from wenart.reading_check import score as SC

        what, center = op["op"], op["center"]
        tol = SC.STAIR_CENTER_M if t == "stairs" else SC.OPENING_CENTER_M
        klass = ("stairs",) if t == "stairs" else OPENING_TYPES
        if what == "retype" and t == "stairs":
            return unmatched("a stair has no type to change")
        if what == "remove":
            near = _Replay._near(lv, (t,), center, tol)
            removed = []
            if near:
                first = near[0][2]
                removed = [e for _d, _t, e in near if e is first or _dist(e["center"], first["center"]) <= DUPLICATE_M]
                for e in removed:
                    lv[t].remove(e)
            old = _Replay._near(lv, (t,), center, tol, absent=True)
            if old:                                              # a negation already there: the records compose
                self._touch(old[0][2], rec, op, inherit=removed)
                return dict(entry, state="negated again")
            lv[t].append(self._entry(rec, op, n, kind, absent=True, inherit=removed,
                                     base=removed[0] if removed else None))
            return dict(entry, state="removed" if removed else "negated")
        # add, confirm, retype: a present entry; the newer record replaces the present entry of the class at the place
        # and cancels the negation of its own type there
        near = _Replay._near(lv, klass, center, tol)
        replaced = [near[0]] if near else []
        for _d, src, e in replaced:
            lv[src].remove(e)
        negs = [e for _d, _t, e in _Replay._near(lv, (t,), center, tol, absent=True)]
        for e in negs:
            lv[t].remove(e)
        el = self._entry(rec, op, n, kind, inherit=[e for _d, _s, e in replaced] + negs,
                         base=replaced[0][2] if replaced else None)
        lv[t].append(el)
        out = dict(entry, state="replaced" if replaced else ("replaced a negation" if negs else "asserted"))
        if negs:
            out["dropped_negations"] = len(negs)
        return out

    def _room(self, rec, op, n, entry, unmatched, lv, kind, key="rooms"):
        from wenart.reading_check import score as SC

        what = op["op"]
        probe = _Replay._room_probe(op)
        has_poly = len(probe["polygon"]) >= 3
        pos = positives(lv[key])
        hit = _Replay._room_at(pos, probe)
        if hit is None and not has_poly:
            return unmatched("a room given by its centre alone, with no room entry there, could never be checked: "
                             "give its polygon")
        shape = probe["polygon"] if has_poly else (hit.get("polygon") or [])
        if what == "remove":
            removed = []
            if hit is not None:
                removed = [hit] + [e for e in pos if e is not hit
                                   and SC.polygon_iou(e.get("polygon"), hit.get("polygon")) >= ROOM_DUPLICATE_IOU]
                for e in removed:
                    lv[key].remove(e)
            old = _Replay._room_at([e for e in lv[key] if e.get("absent")], dict(probe, polygon=shape))
            if old is not None:
                self._touch(old, rec, op, inherit=removed)
                return dict(entry, state="negated again")
            op2 = dict(op, polygon=shape)
            lv[key].append(self._entry(rec, op2, n, kind, absent=True, inherit=removed,
                                           base=removed[0] if removed else None))
            return dict(entry, state="removed" if removed else "negated")
        if hit is not None:
            lv[key].remove(hit)
        negs = [e for e in lv[key] if e.get("absent")
                and SC.polygon_iou(e.get("polygon"), shape) >= SC.ROOM_IOU_MIN]
        for e in negs:
            lv[key].remove(e)
        op2 = dict(op, polygon=shape) if shape else op
        lv[key].append(self._entry(rec, op2, n, kind, inherit=([hit] if hit is not None else []) + negs,
                                       base=hit))
        out = dict(entry, state="replaced" if hit is not None else ("replaced a negation" if negs else "asserted"))
        if negs:
            out["dropped_negations"] = len(negs)
        return out

    def _wall(self, rec, op, n, entry, unmatched, lv, kind):
        from wenart.reading_check import score as SC

        what = op["op"]
        if what == "retype":
            return unmatched("a wall has no type to change")
        s, e = op["start"], op["end"]
        span = _dist(s, e)
        gone, cut_any = [], []
        for w in list(lv["walls"]):
            if what == "remove" and w.get("absent"):
                continue                                         # negations on the line join below
            lateral = SC.WALL_LATERAL_M if (w.get("absent") or what == "remove") else WALL_SAME_LINE_M
            pieces = _cut(w, s, e, lateral)
            if pieces is None:
                continue
            at = lv["walls"].index(w)
            lv["walls"].remove(w)
            cut_any.append(w)
            if not pieces:
                gone.append(w)
            for k, (ps, pe) in enumerate(pieces, 1):
                piece = dict(copy.deepcopy(w), id=f"{w['id']}.{k}", start=ps, end=pe)
                piece["cut_by"] = list(w.get("cut_by") or []) + [rec["id"]]
                lv["walls"].insert(at + k - 1, piece)
        if what == "remove":
            old = []
            for x in lv["walls"]:
                if x.get("absent"):
                    pos_ = _line(x, s, e, SC.WALL_LATERAL_M)
                    if pos_ is not None and pos_[1] >= -WALL_MIN_M and pos_[0] <= span + WALL_MIN_M:
                        old.append((x, pos_))
            if old:                                              # one negation: the union of the spans it touches
                x, (a0, a1) = old[0]
                lo, hi = min([0.0, a0] + [p[0] for _y, p in old[1:]]), max([span, a1] + [p[1] for _y, p in old[1:]])
                ux, uy = (e[0] - s[0]) / span, (e[1] - s[1]) / span
                x["start"], x["end"] = _pt((s[0] + ux * lo, s[1] + uy * lo)), _pt((s[0] + ux * hi, s[1] + uy * hi))
                for y, _p in old[1:]:
                    lv["walls"].remove(y)
                self._touch(x, rec, op, inherit=gone + [y for y, _p in old[1:]])
                out = dict(entry, state="negated again")
            else:
                lv["walls"].append(self._entry(rec, op, n, kind, absent=True, inherit=gone))
                out = dict(entry, state="cut" if cut_any else "negated")
        else:
            base = next((w for w in cut_any if not w.get("absent")), None)
            lv["walls"].append(self._entry(rec, op, n, kind, inherit=cut_any, base=base))
            out = dict(entry, state="replaced" if base is not None else (
                "replaced a negation" if cut_any else "asserted"))
        if cut_any:
            out["cut"] = len(cut_any)
        return out


def wall_runs(ops: list) -> tuple[dict, dict]:
    """The present walls of one record as the user's lines (pure; review of 6 Nov 2026, F5): the record's add or
    confirm wall operations of one level that lie on one line (parallel within ``WALL_ANGLE_DEG``, within
    ``WALL_SAME_LINE_M`` of each other) and touch or overlap (gaps up to ``WALL_SAME_LINE_M``) are one run, from the
    first one's start along its line to the union's far end; a run shorter than ``WALL_PIECE_MIN_M`` is a joint, no
    wall the user could have meant. Returns ``({op number: the run's operation}, {op number: state})``: a run takes the
    number of its first piece, the other pieces and the joints are reported by state only."""
    walls = [(n, op) for n, op in enumerate(ops, 1) if isinstance(op, dict) and op.get("kind") == "wall"
             and not op.get(SCOPE_OFF)
             and op.get("op") in ("add", "confirm")]
    runs, folded, used = {}, {}, set()
    for n, op in walls:
        if n in used:
            continue
        try:
            q = parse_op(op)
        except ValueError:
            continue
        s, e = q["start"], q["end"]
        lo, hi, members = 0.0, _dist(s, e), [n]
        grew = True
        while grew:
            grew = False
            for m, other in walls:
                if m in used or m in members or other.get("level") != op.get("level"):
                    continue
                try:
                    o = parse_op(other)
                except ValueError:
                    continue
                pos = _line(o, s, e, WALL_SAME_LINE_M + 1e-6)
                if pos is None or pos[0] > hi + WALL_SAME_LINE_M or pos[1] < lo - WALL_SAME_LINE_M:
                    continue
                lo, hi, grew = min(lo, pos[0]), max(hi, pos[1]), True
                members.append(m)
        used.update(members)
        span = _dist(s, e)
        ux, uy = (e[0] - s[0]) / span, (e[1] - s[1]) / span
        run = dict(op, start=_pt((s[0] + ux * lo, s[1] + uy * lo)), end=_pt((s[0] + ux * hi, s[1] + uy * hi)))
        for k in ("thickness", "id"):
            run.pop(k, None)
        fr = q.get("frame")
        if fr and fr.get("start") and fr.get("end"):     # the run's ends along the first piece's frame line (affine)
            fs, fe = fr["start"], fr["end"]
            at = lambda a: [round(fs[0] + (fe[0] - fs[0]) * a / span, 6),           # noqa: E731
                            round(fs[1] + (fe[1] - fs[1]) * a / span, 6)]
            run["frame"] = dict(fr, start=at(lo), end=at(hi))
        elif fr:
            run.pop("frame", None)
        if len(members) > 1:
            run["pieces"] = len(members)
        if hi - lo < WALL_PIECE_MIN_M:
            for m in members:
                folded[m] = f"dropped: a joint ({hi - lo:.2f} m), no wall the user could have meant"
            continue
        runs[n] = run
        for m in members[1:]:
            folded[m] = f"merged into the wall run of operation {n}"
    return runs, folded


def load_level_anchors(path: Optional[Path] = None) -> dict:
    """``{project: {level id: {label, elevation, order, source}}}``: the floors the records of each real project were
    made on (``results/reading_level_anchors.json``), so a sparse truth's level is found by its label, order and
    elevation, not by the reader's id alone (review of 6 Nov 2026, G5: an inserted storey renumbers the ids)."""
    path = Path(path or LEVEL_ANCHORS_PATH)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict) and not k.startswith("_")}


def build_sparse(project: str, records: Iterable[dict], anchors: Optional[dict] = None) -> dict:
    """The sparse truth of a real project (pure; the section above): an empty base, the project's applicable records
    replayed in id order (``_Sparse``), their project-level assertions (``truth_assert``), and the records that give
    nothing to check listed ``not_measurable``. ``built_from`` names the replayed and the asserting records,
    ``build_report`` every operation's result by record and number (``applied``, ``unmatched``, ``asserted``) and the
    records not replayed with the reason. The same inputs give the same bytes."""
    truth: dict = {"project": project, "source": SOURCE_CORRECTIONS, "sparse": True, "status": SPARSE_STATUS,
                   "commit": None, "date": None,
                   "note": ("The user's screenshot revisions only (user, 6 Nov 2026: \"" + USER_SAID_20261106 + "\"): "
                            "every entry is an assertion of a correction record, present (the reading must have it) "
                            "or absent (it must not); nothing the truth does not list is judged."),
                   "levels": [], "levels_left_out": [], "per_level": {}, "project_assertions": []}
    replay = _Sparse(truth)
    applied, unmatched, not_replayed, replayed, asserting, asserted, not_measurable = [], [], [], [], [], [], []
    mine = sorted((r for r in records if r.get("project") == project), key=lambda r: _record_key(r.get("id")))
    for rec in mine:
        why = correction_applicable(rec)
        if why:
            not_replayed.append({"record": rec.get("id"), "why": why})
            continue
        ops, asserts = record_ops(rec), record_asserts(rec)
        if not ops and not asserts:
            why = not_measurable_why(rec)
            not_replayed.append({"record": rec["id"], "why": why})
            not_measurable.append({"record": rec["id"], "element_kind": rec.get("element_kind"),
                                   "user_words": rec.get("user_words"), "why": why})
            continue
        if ops:
            replayed.append(rec["id"])
            runs, folded = wall_runs(ops)
            for n, op in enumerate(ops, 1):
                if op.get(SCOPE_OFF):                        # off the record's storeys (truth scope): reported only
                    applied.append({"record": rec["id"], "n": n, "op": op.get("op"), "kind": op.get("kind"),
                                    "level": op.get("level"), "state": SCOPE_OFF})
                    continue
                if n in folded:                              # a piece of a wall run, or a joint: reported, not replayed
                    applied.append({"record": rec["id"], "n": n, "op": op.get("op"), "kind": op.get("kind"),
                                    "level": op.get("level"), "state": folded[n]})
                    continue
                res = replay.apply(rec, runs.get(n, op), n)
                (unmatched if res.get("state") == "unmatched" else applied).append(res)
        if asserts:
            asserting.append(rec["id"])
            for n, raw in enumerate(asserts, 1):
                res = {"record": rec["id"], "n": n, "op": "assert", "kind": raw.get("what")}
                try:
                    a = parse_assert(raw)
                except ValueError as exc:
                    unmatched.append(dict(res, state="unmatched", why=f"the assertion is refused: {exc}"))
                    continue
                same = [x for x in truth["project_assertions"] if x["what"] == a["what"]
                        and x.get("level") == a.get("level")]
                for x in same:                                   # a newer record's assertion of the same thing wins
                    truth["project_assertions"].remove(x)
                ids = _corrections_of(*same)
                if rec["id"] not in ids:
                    ids.append(rec["id"])
                truth["project_assertions"].append(dict(a, id=f"{ASSERT_PREFIX}{rec['id']}_{n}", corrections=ids,
                                                        correction=rec["id"]))
                asserted.append(dict(res, state="replaced" if same else "asserted"))
    per = truth["per_level"]
    for lid, lv in per.items():
        for t in ELEMENT_TYPES + tuple(k for k in SPARSE_KINDS if k in lv):
            lv[t] = sorted(lv.get(t) or [], key=lambda e: _sort_key(t, e))
    truth["per_level"] = {lid: per[lid] for lid in sorted(per, key=_level_key)}
    known = {lv["id"] for lv in truth["levels"]}
    truth["levels"] += [{"id": lid, "source": SOURCE_USER} for lid in truth["per_level"] if lid not in known]
    for lv in truth["levels"]:                       # the level's anchor: the floor the records were made on
        a = (anchors or {}).get(lv["id"])
        if isinstance(a, dict):
            for k in ("label", "elevation", "order"):
                if a.get(k) is not None and lv.get(k) is None:
                    lv[k] = a[k]
            lv["anchor_source"] = a.get("source")
    truth["levels"] = sorted(truth["levels"], key=lambda lv: _level_key(lv["id"]))
    truth["project_assertions"] = sorted(truth["project_assertions"], key=lambda a: (a["what"], a.get("level") or "",
                                                                                     _record_key(a["correction"])))
    touched = sorted({res["record"] for res in applied + asserted}, key=_record_key)
    if touched:
        truth["corrections"] = touched
    truth["not_measurable"] = not_measurable
    truth["built_from"] = {"reading": None, "reading_commit": None, "records": replayed, "asserted": asserting}
    truth["build_report"] = {"applied": applied, "unmatched": unmatched, "asserted": asserted,
                             "not_replayed": not_replayed}
    return truth


def sparse_projects(records: Iterable[dict], projects_dir: Path = PROJECTS_DIR) -> list[str]:
    """The real projects with at least one applicable correction record (their truth is sparse unless the user
    explicitly accepts a reading of theirs they saw)."""
    return sorted({r.get("project") for r in records if correction_applicable(r) is None and r.get("project")
                   and synthetic_truth_file(r["project"], projects_dir) is None})


def entry_count(truth: dict) -> int:
    """How many things a truth asserts: its entries (present and absent), its asserted levels and its project-level
    assertions."""
    n = sum(len(lv.get(t) or []) for lv in (truth.get("per_level") or {}).values()
            for t in ELEMENT_TYPES + SPARSE_KINDS)
    return n + sum(1 for lv in truth.get("levels") or [] if lv.get("asserted")) + \
        len(truth.get("project_assertions") or [])


def applied_of(rec: dict, truth: Optional[dict], why_no_truth: Optional[str] = None) -> dict:
    """A record's ``truth_applied`` as its project's build says (pure): ``replayed`` with each operation's result (by
    operation number and place), ``asserted`` with its project-level assertions (a sparse truth), or ``not_replayed``
    with the reason."""
    if truth is None:                         # the record's own reason first (a proposal waits), then the project's
        return {"status": "not_replayed",
                "why": correction_applicable(rec) or why_no_truth or f"no truth of {rec.get('project')}"}
    rep = truth.get("build_report") or {}
    rid = rec.get("id")
    keys = ("n", "op", "kind", "level", "place", "state", "why")
    if rid in ((truth.get("built_from") or {}).get("records") or []):
        res = sorted((x for x in (rep.get("applied") or []) + (rep.get("unmatched") or []) if x.get("record") == rid
                      and x.get("op") != "assert"), key=lambda x: x.get("n") or 0)
        out = {"status": "replayed", "results": [{k: x[k] for k in keys if x.get(k) is not None} for x in res]}
        if rid in ((truth.get("built_from") or {}).get("asserted") or []):
            out["asserted"] = _assert_results(rep, rid, keys)
        return out
    if rid in ((truth.get("built_from") or {}).get("asserted") or []):
        return {"status": "asserted", "results": _assert_results(rep, rid, keys)}
    why = next((x["why"] for x in rep.get("not_replayed") or [] if x.get("record") == rid), "not in the build")
    return {"status": "not_replayed", "why": why}


def _assert_results(rep: dict, rid: str, keys) -> list:
    res = sorted((x for x in (rep.get("asserted") or []) + (rep.get("unmatched") or []) if x.get("record") == rid
                  and x.get("op") == "assert"), key=lambda x: x.get("n") or 0)
    return [{k: x[k] for k in keys if x.get(k) is not None} for x in res]


def sync_applied(records: list[dict], truths: dict, why_no_truth=None) -> int:
    """Set every record's ``truth_applied`` from its project's truth (``truths``: ``{project: truth}``; a project
    without one gets ``why_no_truth(project)``) (in place); returns how many records changed."""
    changed = 0
    for rec in records:
        p = rec.get("project")
        new = applied_of(rec, truths.get(p), why_no_truth(p) if why_no_truth and p not in truths else None)
        if rec.get("truth_applied") != new:
            rec["truth_applied"] = new
            changed += 1
    return changed


# --- files ----------------------------------------------------------------------------------------------------------

def load_baseline(project: str, baseline_dir: Path = BASELINE_DIR) -> Optional[dict]:
    path = Path(baseline_dir) / f"{project}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def load_truth(project: str, truth_dir: Path = TRUTH_DIR) -> Optional[dict]:
    path = Path(truth_dir) / f"{project}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def dumps(data: dict) -> str:
    """The files' text form (one form for the truth and the stored accepted reading, so a rebuild is byte-equal)."""
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def write_truth(project: str, truth: dict, truth_dir: Path = TRUTH_DIR) -> Path:
    Path(truth_dir).mkdir(parents=True, exist_ok=True)
    path = Path(truth_dir) / f"{project}.json"
    path.write_text(dumps(truth), encoding="utf-8")
    return path


def load_accepted(project: str, accepted_dir: Path = ACCEPTED_DIR) -> Optional[dict]:
    """The stored accepted reading of a real project (``results/reading_accepted/<p>.json``), None without one."""
    path = Path(accepted_dir) / f"{project}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def write_accepted(project: str, accepted: dict, accepted_dir: Path = ACCEPTED_DIR) -> Path:
    Path(accepted_dir).mkdir(parents=True, exist_ok=True)
    path = Path(accepted_dir) / f"{project}.json"
    path.write_text(dumps(accepted), encoding="utf-8")
    return path


def truth_projects(truth_dir: Path = TRUTH_DIR) -> list[str]:
    return sorted(p.stem for p in Path(truth_dir).glob("*.json"))


def default_projects(baseline_dir: Path = BASELINE_DIR, projects_dir: Path = PROJECTS_DIR,
                     records: Optional[list] = None) -> list[str]:
    """What ``truth build`` builds without ``--projects``: the synthetic projects, the real projects with an applicable
    correction record (a sparse truth) and any real project the user explicitly accepted (none since 6 Nov 2026)."""
    records = load_corrections() if records is None else records
    return sorted(set(accepted_projects(baseline_dir)) | set(synthetic_projects(projects_dir))
                  | set(sparse_projects(records, projects_dir)))


def accepted_of(project: str, *, accepted_dir: Path = ACCEPTED_DIR, baseline_dir: Path = BASELINE_DIR,
                projects_dir: Path = PROJECTS_DIR) -> tuple[Optional[dict], Optional[str]]:
    """``(accepted reading, None)`` of a project, or ``(None, why)``: a synthetic project's exact truth; a real
    project's stored accepted reading, while its baseline still says ``accepted_by_user: true``."""
    synth = synthetic_truth_file(project, projects_dir)
    if synth is not None:
        acc = synthetic_truth(project, synth)
        acc["date"] = None                               # no clock in a derived file
        return acc, None
    if acceptance(load_baseline(project, baseline_dir)) is None:
        return None, (f"{project}: the baseline has no accepted_by_user: true with accepted_seen: the truth waits "
                      f"for the user's acceptance of a reading they saw")
    acc = load_accepted(project, accepted_dir)
    if acc is None:
        return None, (f"{project}: no stored accepted reading ({Path(accepted_dir).name}/{project}.json): run "
                      f"`truth accept --projects {project}` after the user accepted the reading")
    stale = reacceptance_problem(load_baseline(project, baseline_dir), acc)
    if stale:
        return None, f"{project}: {stale}"
    try:
        rel = str((Path(accepted_dir) / f"{project}.json").resolve().relative_to(REPO))
    except ValueError:
        rel = str(Path(accepted_dir) / f"{project}.json")
    acc["stored_as"] = rel
    return acc, None


def derive(project: str, records: list[dict], *, accepted_dir: Path = ACCEPTED_DIR, baseline_dir: Path = BASELINE_DIR,
           projects_dir: Path = PROJECTS_DIR) -> tuple[Optional[dict], Optional[str]]:
    """``(truth, None)`` of a project, or ``(None, why)`` (pure over the stored inputs): a synthetic project's exact
    truth plus the replay (``build_truth``); a real project the user explicitly accepted (a reading they saw,
    ``accepted_seen``, and its stored accepted reading) the same way; any other real project with an applicable
    correction record its sparse truth (``build_sparse``: the user's corrections only, 6 Nov 2026)."""
    acc, why = accepted_of(project, accepted_dir=accepted_dir, baseline_dir=baseline_dir, projects_dir=projects_dir)
    if acc is not None:
        return build_truth(project, acc, records), None
    if synthetic_truth_file(project, projects_dir) is None and project in sparse_projects(records, projects_dir):
        return build_sparse(project, records, load_level_anchors().get(project)), None
    return None, why_no_truth(project, accepted_dir=accepted_dir, baseline_dir=baseline_dir,
                              projects_dir=projects_dir, records=records)


def reacceptance_problem(baseline: Optional[dict], acc: dict) -> Optional[str]:
    """Why a stored accepted reading may not serve a re-acceptance, None when it may (pure; review of 6 Nov 2026,
    F7). An acceptance withdrawn once is kept in ``acceptance_history`` when the user accepts again; the new acceptance
    must be newer than every withdrawal, name another reading than the withdrawn ones (``accepted_seen``), and the
    stored reading must be the one stored for it (``truth accept`` after the new acceptance: its ``accepted.on`` is the
    new ``accepted_on``), never the withdrawn reading still in ``results/reading_accepted/``."""
    history = [h for h in (baseline or {}).get("acceptance_history") or [] if isinstance(h, dict)]
    if not history:
        return None
    on = str((baseline or {}).get("accepted_on") or "")
    last = max(str(h.get("on") or "") for h in history)
    if not on or on <= last:
        return f"the acceptance ({on or 'no date'}) is not newer than its withdrawal of {last}"
    seen = str((baseline or {}).get("accepted_seen") or "").strip()
    if seen in {str((h.get("was") or {}).get("accepted_seen") or "").strip() for h in history}:
        return "a re-acceptance names the reading whose acceptance was withdrawn (accepted_seen): show a fresh one"
    if str((acc.get("accepted") or {}).get("on") or "") != on:
        return ("the stored accepted reading is not the one stored for this acceptance: run `truth accept` with a "
                "fresh reading")
    return None


def why_no_truth(project: str, *, accepted_dir: Path = ACCEPTED_DIR, baseline_dir: Path = BASELINE_DIR,
                 projects_dir: Path = PROJECTS_DIR, records: Optional[list] = None) -> str:
    """Why a project has no truth: a real project has no applicable correction record of the user (and no explicit
    acceptance of a reading the user saw); a synthetic one was not built yet."""
    acc, why = accepted_of(project, accepted_dir=accepted_dir, baseline_dir=baseline_dir, projects_dir=projects_dir)
    if acc is not None:
        return f"{project}: no truth built yet (`truth build --projects {project}`)"
    records = load_corrections() if records is None else records
    if synthetic_truth_file(project, projects_dir) is None:
        if project in sparse_projects(records, projects_dir):
            return f"{project}: no truth built yet (`truth build --projects {project}`)"
        return (f"{project}: no applicable correction record of the user (accepted, the user's words, no brief "
                f"input, not held, place confidence >= {PLACE_CONFIDENCE_MIN}) and no acceptance of a reading the user "
                f"saw: no truth")
    return why or f"{project}: no truth built yet (`truth build --projects {project}`)"


def sync_store(records: list[dict], *, truth_dir: Path = TRUTH_DIR, accepted_dir: Path = ACCEPTED_DIR,
               baseline_dir: Path = BASELINE_DIR, projects_dir: Path = PROJECTS_DIR) -> int:
    """Every record's ``truth_applied`` from the truth files on disk (``sync_applied``; in place); returns how many
    records changed. Run after every build, so the store always says what the build did."""
    truths = {p: load_truth(p, truth_dir) for p in truth_projects(truth_dir)}
    return sync_applied(records, truths, lambda p: why_no_truth(p, accepted_dir=accepted_dir,
                                                                baseline_dir=baseline_dir, projects_dir=projects_dir,
                                                                records=records))


def build(projects: list[str], *, truth_dir: Path = TRUTH_DIR, accepted_dir: Path = ACCEPTED_DIR,
          baseline_dir: Path = BASELINE_DIR, projects_dir: Path = PROJECTS_DIR,
          corrections: Path = CORRECTIONS_PATH, prune: bool = False) -> dict:
    """Derive and write the truth of each project (``derive``: synthetic and explicitly accepted projects from their
    accepted reading and the replay, the other real projects with an applicable record sparse), then set every
    record's ``truth_applied`` from the truths (``sync_store``); returns ``{project: truth}`` of the ones written; a
    project without a truth is printed and skipped. ``prune`` (the full build): a real project's truth file whose
    project has no truth any more (no applicable record, no acceptance) is removed, with the reason printed."""
    records = load_corrections(corrections)
    out = {}
    for p in projects:
        truth, why = derive(p, records, accepted_dir=accepted_dir, baseline_dir=baseline_dir,
                            projects_dir=projects_dir)
        if truth is None:
            print(why)
            continue
        write_truth(p, truth, truth_dir)
        rep = truth["build_report"]
        if is_sparse(truth):
            c = counts(truth)
            n_abs = sum(1 for lv in truth["per_level"].values() for t in ELEMENT_TYPES for e in lv.get(t) or []
                        if e.get("absent"))
            print(f"{p}: sparse truth written (the user's corrections only; entries present "
                  f"{sum(c[t] for t in ELEMENT_TYPES)}, absent {n_abs}, project assertions "
                  f"{len(truth['project_assertions'])}; records replayed {len(truth['built_from']['records'])}, "
                  f"asserting {len(truth['built_from']['asserted'])}, not measurable {len(truth['not_measurable'])}, "
                  f"unmatched {len(rep['unmatched'])})")
        else:
            c = counts(truth)
            print(f"{p}: truth written ({truth['source']}, {truth['status']}, reading commit "
                  f"{(truth.get('commit') or '-')[:12]}; " + ", ".join(f"{k} {v}" for k, v in c.items())
                  + f"; records replayed {len(truth['built_from']['records'])}, operations applied "
                  + f"{len(rep['applied'])}, unmatched {len(rep['unmatched'])})")
        for u in rep["unmatched"]:
            print(f"  unmatched {u['record']} {u['op']} {u['kind']} {u.get('level')}: {u['why']}")
        out[p] = truth
    if prune:
        for p in truth_projects(truth_dir):
            if p in out or synthetic_truth_file(p, projects_dir) is not None:
                continue
            truth, why = derive(p, records, accepted_dir=accepted_dir, baseline_dir=baseline_dir,
                                projects_dir=projects_dir)
            if truth is None:
                (Path(truth_dir) / f"{p}.json").unlink()
                print(f"{p}: truth file removed: {why}")
    if records and sync_store(records, truth_dir=truth_dir, accepted_dir=accepted_dir, baseline_dir=baseline_dir,
                              projects_dir=projects_dir):
        save_corrections(records, corrections)
        print("the correction store's truth_applied follows the build")
    return out


def commit_date(commit: Optional[str], repo: Path = REPO) -> Optional[str]:
    """The date (YYYY-MM-DD) of a commit, None when it is unknown."""
    if not commit or commit == UNKNOWN_COMMIT:
        return None
    try:
        res = subprocess.run(["git", "show", "-s", "--format=%cs", commit], cwd=str(repo), capture_output=True,
                             text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    text = res.stdout.strip()
    return text if res.returncode == 0 and len(text) == 10 else None


def archive_accepted(project: str, accepted_dir: Path = ACCEPTED_DIR) -> Optional[Path]:
    """Move the stored accepted reading of a project to ``previous/<project>.<date>.json`` (never overwritten: a
    second one of the same date gets ``.2``, ``.3`` ...); None when there was none."""
    path = Path(accepted_dir) / f"{project}.json"
    if not path.is_file():
        return None
    old = json.loads(path.read_text(encoding="utf-8"))
    day = str(old.get("date") or today())
    folder = Path(accepted_dir) / "previous"
    folder.mkdir(parents=True, exist_ok=True)
    target, k = folder / f"{project}.{day}.json", 1
    while target.exists():
        k += 1
        target = folder / f"{project}.{day}.{k}.json"
    target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.unlink()
    return target


def accept(projects: list[str], work: Path, *, fresh: bool = False, allow_drift: bool = False,
           user_said: Optional[str] = None, accepted_dir: Path = ACCEPTED_DIR, baseline_dir: Path = BASELINE_DIR,
           projects_dir: Path = PROJECTS_DIR, date_of=None) -> dict:
    """Store the accepted reading of each real project (``truth_of`` on a CPU reading: the user's acceptance in the
    baseline, the drift check, the commit the reading was made at); returns ``{project: accepted}``. A drifted reading
    is stored only with ``allow_drift`` (status ``drifted``). Run ``build`` afterwards.

    6 Nov 2026 (review): the reading must be the one the user saw. The baseline's ``accepted_on`` must not be older
    than the reading's commit date (``date_of``, default ``commit_date``); otherwise only the user's own words
    (``user_said``, stored in the file with the date) let it in. A stored accepted reading is never overwritten: it
    moves to ``previous/<project>.<date>.json`` first."""
    date_of = date_of or commit_date
    out = {}
    for p in projects:
        if synthetic_truth_file(p, projects_dir) is not None:
            print(f"{p}: synthetic: its exact truth is its accepted reading, nothing to store")
            continue
        base = load_baseline(p, baseline_dir)
        if acceptance(base) is None:
            print(truth_of(p, {}, base)[1][0])
            continue
        problem = reacceptance_problem(base, {"accepted": {"on": base.get("accepted_on")}})
        if problem:
            print(f"{p}: not stored: {problem}")
            continue
        try:
            folder = reading(p, work, fresh)
            b = json.loads((folder / "building.json").read_text(encoding="utf-8"))
            from wenart.reading_check import regress as RG
            nums = RG.numbers(folder)
        except Exception as exc:                             # a failed reading must not stop the other projects
            print(f"{p}: reading failed: {exc}")
            continue
        acc, msgs = truth_of(p, b, base, numbers=nums, commit=read_commit(folder))
        for m in msgs:
            print(m)
        if acc["status"] == "drifted" and not allow_drift:
            print(f"{p}: not stored (--allow-drift stores it with status drifted)")
            continue
        said = str(user_said or "").strip()
        read_on, ok_on = date_of(acc.get("commit")), (acc.get("accepted") or {}).get("on")
        if not said and not (read_on and ok_on and str(ok_on) >= read_on):
            print(f"{p}: not stored: the user's acceptance ({ok_on or 'no date'}) is older than this reading (commit "
                  f"{str(acc.get('commit'))[:12]} of {read_on or 'an unknown date'}): show the user the reading, then "
                  f"accept it with --user-said \"<the user's words>\"")
            continue
        if said:
            acc["user_said"] = {"words": said, "date": today()}
        moved = archive_accepted(p, accepted_dir)
        if moved is not None:
            print(f"{p}: the previous accepted reading is kept as {moved.parent.name}/{moved.name}")
        path = write_accepted(p, acc, accepted_dir)
        print(f"{p}: accepted reading stored ({acc['status']}, commit {acc['commit'][:12]}) -> {path.name}; "
              f"run `truth build --projects {p}`")
        out[p] = acc
    return out


# --- the correction store -------------------------------------------------------------------------------------------

def load_corrections(path: Path = CORRECTIONS_PATH) -> list[dict]:
    """The correction records (one JSON object per non-empty line)."""
    path = Path(path)
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def save_corrections(records: list[dict], path: Path = CORRECTIONS_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    return path


PLACEABLE_KINDS = ("wall", "door", "window", "opening", "room", "stair")    # an element with one place on a level
SOURCE_REVIEW = "user_review"                                              # a remark captured by `remark add`


def correction_applicable(rec: Optional[dict]) -> Optional[str]:
    """Why a correction record may not go into the truth, None when it may (pure). The truth holds what the user said
    (review of 5 Nov 2026): a record goes in only when it is ``accepted`` (a machine proposal waits for the user) and
    carries the user's words (``user_words``; a remark of the user's review, ``source: user_review``, is the user's
    words itself). 6 Nov 2026 (derived truth): a record a review ``hold``s waits, and a place the machine located
    below ``PLACE_CONFIDENCE_MIN`` waits for the user to check its crop. 6 Nov 2026 (user: "I do not remember seeing
    the real renders of and giving feedback with the screenshots for real19"): a record that answers the pipeline's
    own question (which untitled plan is which floor, two buildings on one sheet, data that goes into the brief such
    as ``plan_levels``) is a brief input (``truth_role: brief_input`` with its ``truth_role_reason``), never truth."""
    if rec is None:
        return "no such record in the correction store"
    if rec.get("truth_role") == TRUTH_ROLE_BRIEF:
        return (f"a brief input, not a revision of a reading the user looked at: "
                f"{rec.get('truth_role_reason') or 'the answer to a question of the pipeline'}")
    if rec.get("status") != "accepted":
        return f"status {rec.get('status')!r}: waits for the user's confirmation"
    if rec.get("source") != SOURCE_REVIEW and not str(rec.get("user_words") or "").strip():
        return "no user words: the record states the session's own note, not the user's"
    hold = rec.get("hold")
    if hold:
        return "held: " + str(hold.get("why") if isinstance(hold, dict) else hold)
    conf = rec.get("place_confidence")
    if rec.get("place_source") == "located_by_machine" and conf is not None:
        if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not math.isfinite(float(conf)):
            return f"place confidence {conf!r} is no number: waits for the user to check the place"
        if float(conf) < PLACE_CONFIDENCE_MIN:
            return (f"place confidence {float(conf):.2f} under {PLACE_CONFIDENCE_MIN}: waits for the user to check "
                    f"the place (`remark confirm {rec.get('id')}`)")
    return None


def correction_errors(records: list[dict], lesson_ids: Iterable[str], projects: Iterable[str]) -> list[str]:
    """What is wrong with the correction records (pure): a missing field, an unknown element kind, a lesson not in
    the lessons file (null needs a ``note``), a project not in ``projects/``, a place that is neither null nor
    ``{x, y}``, a repeated id, a truth action that is no list of operations of ``OPS`` on the truth's kinds.

    5 Nov 2026 (Milestone 14, user: "I want structure recognition to be cumulatively better with the feedbacks I am
    giving"): a correction joins the truth and the ranker's labels only through its place. Two rules keep the store
    placeable: an accepted remark of the user's review (``source: user_review``, ``status: accepted``) about a
    placeable element (``PLACEABLE_KINDS``) needs a ``place`` or an explicit ``place_note`` (why it has none); and a
    record that says ``placeable: true`` needs the same, while ``placeable: false`` needs its ``why``. A record marked
    applied (``truth_applied.status``: ``applied`` or ``replayed``) must be one ``correction_applicable`` allows."""
    lessons, known, seen, out = set(lesson_ids), set(projects), set(), []
    for rec in records:
        rid = rec.get("id")
        for f in CORRECTION_FIELDS:
            if f not in rec:
                out.append(f"{rid}: field {f} missing")
        if rid in seen:
            out.append(f"{rid}: repeated id")
        seen.add(rid)
        if rec.get("element_kind") not in ELEMENT_KINDS:
            out.append(f"{rid}: element_kind {rec.get('element_kind')!r}")
        if rec.get("lesson") is None:
            if not rec.get("note"):
                out.append(f"{rid}: lesson null without a note")
        elif rec["lesson"] not in lessons:
            out.append(f"{rid}: lesson {rec['lesson']} not in the lessons file")
        if rec.get("project") not in known:
            out.append(f"{rid}: project {rec.get('project')!r} not in projects/")
        place = rec.get("place")
        if place is not None and not (isinstance(place, dict) and set(place) >= {"x", "y"}
                                      and all(isinstance(place[k], (int, float)) for k in ("x", "y"))):
            out.append(f"{rid}: place {place!r} is neither null nor {{x, y}}")
        unplaced = place is None and not str(rec.get("place_note") or "").strip()
        if (unplaced and rec.get("element_kind") in PLACEABLE_KINDS and rec.get("source") == SOURCE_REVIEW
                and rec.get("status") == "accepted"):
            out.append(f"{rid}: a {rec['element_kind']} remark of the user's review needs a place or a place_note "
                       f"(why it has none)")
        elif unplaced and rec.get("placeable") is True:
            out.append(f"{rid}: placeable but neither a place nor a place_note")
        if rec.get("placeable") is False and not str(rec.get("why") or "").strip():
            out.append(f"{rid}: placeable false without a why")
        why = correction_applicable(rec)
        if (rec.get("truth_applied") or {}).get("status") in ("applied", "replayed", "asserted") and why:
            out.append(f"{rid}: applied to the truth but {why}")
        role = rec.get("truth_role")
        if role is not None and role != TRUTH_ROLE_BRIEF:
            out.append(f"{rid}: truth_role {role!r}: only {TRUTH_ROLE_BRIEF!r} (a revision has none)")
        if role == TRUTH_ROLE_BRIEF:
            if not str(rec.get("truth_role_reason") or "").strip():
                out.append(f"{rid}: a brief input needs its truth_role_reason")
            if rec.get("truth_action") is not None or rec.get("truth_assert") is not None:
                out.append(f"{rid}: a brief input carries no truth_action or truth_assert (it is never truth)")
        if rec.get("truth_assert") is not None:
            if not isinstance(rec["truth_assert"], list) or not rec["truth_assert"]:
                out.append(f"{rid}: truth_assert is no list of assertions")
            for n, a in enumerate(rec["truth_assert"] if isinstance(rec["truth_assert"], list) else [], 1):
                try:
                    parse_assert(a)
                except ValueError as exc:
                    out.append(f"{rid}: truth_assert {n}: {exc}")
        if not _is_date(rec.get("date")):
            out.append(f"{rid}: date {rec.get('date')!r} is not YYYY-MM-DD")
        conf = rec.get("place_confidence")
        if conf is not None and (isinstance(conf, bool) or not isinstance(conf, (int, float))
                                 or not 0.0 <= float(conf) <= 1.0):
            out.append(f"{rid}: place_confidence {conf!r} is no number from 0 to 1")
        if rec.get("truth_action") is not None:
            ops = record_ops(rec)
            if not ops:
                out.append(f"{rid}: truth_action holds no operation")
            for n, op in enumerate(ops, 1):
                try:
                    parse_op(op)
                except ValueError as exc:
                    out.append(f"{rid}: truth_action operation {n}: {exc}")
    return out


def _is_date(value) -> bool:
    try:
        return isinstance(value, str) and len(value) == 10 and _dt.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


# --- the command line -----------------------------------------------------------------------------------------------

FIELD_ARGS = ("label", "room_type", "area", "polygon", "center", "width", "wall_id", "start", "end", "thickness",
              "size", "turn", "elevation", "order")


def op_from_args(action: str, kind: str, level: str, fields: dict, *, confirm: bool = False, retype: bool = False,
                 hint: Optional[str] = None) -> dict:
    """The element operation of ``truth add|remove`` (pure): the place in the store's form (points as lists, numbers
    as numbers), the reader's id as a hint. Raises ValueError when the place is missing."""
    what = "remove" if action == "remove" else ("confirm" if confirm else ("retype" if retype else "add"))
    op: dict = {"op": what, "kind": kind, "level": level}
    for k in FIELD_ARGS:
        v = fields.get(k)
        if v in (None, ""):
            continue
        if k in ("center", "start", "end", "size"):
            v = _parse_xy(v)
        elif k == "polygon":
            v = _parse_poly(v)
        elif k in ("area", "width", "thickness", "elevation"):
            v = round(float(v), ROUND)
        elif k == "order":
            v = int(v)
        op[k] = v
    if hint:
        op["id"] = hint
    if kind == "level":
        return op
    t = KIND_TO_TYPE[kind]
    if t == "walls" and not (op.get("start") and op.get("end")):
        raise ValueError("a wall needs --start and --end (or --id of a wall in --reading)")
    if t == "rooms" and not (op.get("polygon") or op.get("center")):
        raise ValueError("a room needs --polygon (or --center of a room the truth holds, or --id in --reading)")
    if t not in ("walls", "rooms") and not op.get("center"):
        raise ValueError(f"a {kind} needs --center (or --id of a {kind} in --reading)")
    return op


def reading_element(building: dict, element_id: str, level: Optional[str] = None) -> Optional[tuple]:
    """``(type, truth-shaped element)`` of the reading's element ``element_id`` (``extract``'s shape: its place and
    kind), or None."""
    if not building or not element_id:
        return None
    tr = extract(building)
    for lid, lv in tr["per_level"].items():
        if level is not None and lid != level:
            continue
        for t in ELEMENT_TYPES:
            for e in lv.get(t) or []:
                if e.get("id") == element_id:
                    return t, e
    return None


def place_fields(t: str, el: dict) -> dict:
    """The place and size fields of a truth-shaped element, as ``truth add|remove`` fields."""
    keys = {"rooms": ("label", "room_type", "area", "polygon"), "walls": ("start", "end", "thickness"),
            "stairs": ("center", "size", "turn")}.get(t, ("center", "width", "wall_id"))
    return {k: el.get(k) for k in keys if el.get(k) is not None}


def resolve_id(element_id: str, kind: str, level: str, action: str, *, truth: Optional[dict],
               building: Optional[dict]) -> dict:
    """The place fields ``--id`` names (pure): a truth id in the current truth file, or a reader's id in the reading
    it was taken from (``building``). Refused (ValueError, with what to give instead): a reader's id without its
    reading, an id the reading or the truth lacks, an element of another kind (a door, window or opening may be added
    as another of the three: a retype)."""
    t = KIND_TO_TYPE[kind]
    if is_truth_id(element_id):
        lv = ((truth or {}).get("per_level") or {}).get(level) or {}
        for tt in ELEMENT_TYPES:
            for e in lv.get(tt) or []:
                if e.get("id") == element_id:
                    if tt != t and not (action == "add" and tt in OPENING_TYPES and t in OPENING_TYPES):
                        raise ValueError(f"{element_id} is a {TYPE_KIND[tt]} in the truth, not a {kind}: give "
                                         f"--kind {TYPE_KIND[tt]}")
                    return place_fields(tt, e)
        raise ValueError(f"{element_id}: no such truth id on {level} (truth ids change with every build: give the "
                         f"place, --center / --polygon / --start --end)")
    if building is None:
        raise ValueError(f"{element_id} is a reader's id: give the reading it was taken from (--reading), or the "
                         f"place (--center / --polygon / --start --end)")
    found = reading_element(building, element_id, level)
    if found is None:
        raise ValueError(f"{element_id}: the given reading has no such element on {level}")
    tt, el = found
    if tt != t and not (action == "add" and tt in OPENING_TYPES and t in OPENING_TYPES):
        raise ValueError(f"{element_id} is a {TYPE_KIND[tt]} in the given reading, not a {kind}: give --kind "
                         f"{TYPE_KIND[tt]}" + (" (or add it as a door, window or opening to retype it)"
                                               if tt in OPENING_TYPES else ""))
    return place_fields(tt, el)


def _next_record_id(records: list[dict]) -> str:
    top = 0
    for r in records:
        rid = str(r.get("id", ""))
        if rid[:1] == "C" and rid[1:].isdigit():
            top = max(top, int(rid[1:]))
    return f"C{top + 1:04d}"


def correct(args, *, corrections: Optional[Path] = None, truth_dir: Optional[Path] = None,
            accepted_dir: Optional[Path] = None, baseline_dir: Optional[Path] = None,
            projects_dir: Optional[Path] = None) -> tuple[int, str]:
    """``truth add|remove``: ``(exit code, message)``. The operation goes into a record (a new one with the user's
    words, ``--text``; or the one ``--correction`` names: accepted, with the user's words, of the same project), the
    project's truth is rebuilt with it, and only when the replay applied the operation are the store and the truth
    written. The folders default to the repository's (read when called). A refusal or an unreadable input is an
    answer (exit code 2 and the reason), never a traceback."""
    try:
        return _correct(args, corrections=corrections, truth_dir=truth_dir, accepted_dir=accepted_dir,
                        baseline_dir=baseline_dir, projects_dir=projects_dir)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, json.JSONDecodeError) as exc:
        return 2, str(exc) if type(exc) is ValueError else f"{type(exc).__name__}: {exc}"


def _correct(args, *, corrections, truth_dir, accepted_dir, baseline_dir, projects_dir) -> tuple[int, str]:
    corrections = Path(corrections or CORRECTIONS_PATH)
    truth_dir, accepted_dir = Path(truth_dir or TRUTH_DIR), Path(accepted_dir or ACCEPTED_DIR)
    baseline_dir, projects_dir = Path(baseline_dir or BASELINE_DIR), Path(projects_dir or PROJECTS_DIR)
    g = lambda k: getattr(args, k, None)                 # noqa: E731 - a namespace may lack the optional fields
    project, level, kind, action = g("project"), g("level"), g("kind"), g("action")
    if not project or not kind or not level:
        return 2, "--project, --level and --kind are needed"
    if kind not in tuple(KIND_TO_TYPE) + ("level",):
        return 2, f"--kind {kind!r}: one of {', '.join(KIND_TO_TYPE)} or level"
    if kind == "level" and action == "remove":
        return 2, "a level cannot be negated: correct its elements, or leave it out in the baseline"
    if g("source") not in (None, SOURCE_USER):
        return 2, (f"--source {g('source')}: only the user's corrections enter a truth through add/remove (a "
                   f"synthetic project's truth is its exact truth file)")
    records = load_corrections(corrections)
    rec = None
    if g("correction"):
        rec = next((r for r in records if r.get("id") == g("correction")), None)
        why = correction_applicable(rec)
        if why:
            return 2, f"correction {g('correction')} is not applied: {why}"
        if rec.get("project") != project:
            return 2, f"correction {rec['id']} is a record of {rec.get('project')}, not of {project}"
    elif not str(g("text") or "").strip():
        return 2, "a correction needs the user's words: --text \"...\" (a new record) or --correction <record id>"
    acc, why = accepted_of(project, accepted_dir=accepted_dir, baseline_dir=baseline_dir, projects_dir=projects_dir)
    if acc is None and synthetic_truth_file(project, projects_dir) is not None:
        return 2, why
    # 6 Nov 2026: a real project without an explicit acceptance has a sparse truth (the user's corrections only)
    rebuild = (lambda recs: build_truth(project, acc, recs)) if acc is not None else \
        (lambda recs: build_sparse(project, recs, load_level_anchors().get(project)))
    fields = {k: g(k) for k in FIELD_ARGS}
    hint = None
    if g("id") and kind != "level":
        building = _reading_building(g("reading")) if g("reading") else None
        given = resolve_id(g("id"), kind, level, action, truth=load_truth(project, truth_dir), building=building)
        fields = dict(given, **{k: v for k, v in fields.items() if v not in (None, "")})
        hint = None if is_truth_id(g("id")) else g("id")
    op = op_from_args(action, kind, level, fields, confirm=bool(g("confirm")), retype=bool(g("retype")), hint=hint)
    if g("reading") and kind != "level":
        # 21 Nov 2026: the place in the drawing's own frame too, from the reading the metres were read on (a later
        # reading whose origin shifts, e.g. after a reader change, maps it through its own transform)
        frame = frame_of(op, _reading_building(g("reading")), level)
        if frame is not None:
            op["frame"] = frame
    parse_op(op)                                          # a refused operation is refused here, before any record
    date = g("date") or today()
    if not _is_date(date):
        return 2, f"--date {date!r}: give the date as YYYY-MM-DD"
    new_records = copy.deepcopy(records)
    if rec is not None:
        target = next(r for r in new_records if r.get("id") == rec["id"])
        act = target.get("truth_action")
        ops = record_ops(target)
        same = [n for n, o in enumerate(ops, 1) if {k: v for k, v in o.items() if k != "note"} == op]
        if same:
            number = same[0]                              # the record holds the operation already: rebuild only
        else:
            if not isinstance(act, dict):
                target["truth_action"] = {"op": op["op"], "kind": kind, "elements": [op]}
            elif isinstance(act.get("elements"), list):
                act["elements"].append(op)
            else:
                target["truth_action"] = {"op": act.get("op"), "kind": act.get("kind"), "elements": [act, op]}
            number = len(ops) + 1
            target.setdefault("history", []).append({"date": date, "truth_op_added": op, "by": "truth " + action})
            if target.get("place") is None and kind != "level":
                p = op.get("center") or op.get("start") or centroid(op.get("polygon") or [])
                if p:                                     # the user gave the place now
                    target.update(place={"x": p[0], "y": p[1]}, place_source="given_by_user", place_confidence=1.0)
                    if target.get("level") is None:
                        target["level"] = level
                    target.setdefault("place_note", f"given with `truth {action}`")
    else:
        p = None if kind == "level" else (op.get("center") or op.get("start") or centroid(op.get("polygon") or []))
        target = {"id": _next_record_id(new_records), "date": date, "project": project, "level": level,
                  "place": {"x": p[0], "y": p[1]} if p else None, "element_kind": kind,
                  "reader_answer": g("reader_answer") or "", "right_answer": g("right_answer") or "",
                  "user_words": str(g("text")).strip(), "lesson": g("lesson"), "source": SOURCE_REVIEW,
                  "status": "accepted", "placeable": kind != "level"}
        if kind == "level":
            target["why"] = "a level of the truth"
        else:
            target.update(place_source="given_by_user", place_confidence=1.0,
                          place_note=f"given with `truth {action}`")
        if hint:
            target["reader_ids"] = [hint]
        if not g("lesson"):
            target["note"] = "no lesson yet: the general rule for this correction is still to be written"
        target["truth_action"] = {"op": op["op"], "kind": kind, "elements": [op]}
        new_records.append(target)
        number = 1
    lessons = _lesson_ids()
    errors = correction_errors([target], lessons if lessons is not None else [target.get("lesson")],
                               [x.name for x in projects_dir.iterdir() if x.is_dir()] if projects_dir.is_dir()
                               else [project])
    if errors:
        return 2, "nothing written: the record would break the store's checks: " + "; ".join(errors)
    truth = rebuild(new_records)
    rep = truth["build_report"]
    last = next((x for x in rep["applied"] + rep["unmatched"] if x["record"] == target["id"] and x["n"] == number
                 and x.get("op") != "assert"), {"state": "unmatched", "why": "not replayed"})
    if last.get("state") == "unmatched":                 # only this operation decides; the record's others may wait
        return 2, f"nothing written: the operation is unmatched: {last.get('why')}"
    path = write_truth(project, truth, truth_dir)
    sync_store(new_records, truth_dir=truth_dir, accepted_dir=accepted_dir, baseline_dir=baseline_dir,
               projects_dir=projects_dir)
    save_corrections(new_records, corrections)
    try:
        shown = path.relative_to(REPO)
    except ValueError:
        shown = path
    return 0, (f"{project}: {last['op']} {kind} on {level}: {last['state']}, record {target['id']} operation "
               f"{number}; truth rebuilt -> {shown}")


def _reading_building(path) -> dict:
    """The ``building.json`` of a reading folder (or the file itself); ValueError when there is none."""
    rp = Path(path)
    rp = rp / "building.json" if rp.is_dir() else rp
    if not rp.is_file():
        raise ValueError(f"--reading {path}: no building.json there")
    return json.loads(rp.read_text(encoding="utf-8"))


# --- truth move: a record's geometry moved with the user's OK (21 Nov 2026) ------------------------------------------
MOVE_BY = "truth move"


SCOPE_BY = "truth scope"     # 30 Nov 2026: a record's storeys narrowed by the user's answer (``scope``)


def _id_level(rid) -> "Optional[str]":
    """The level a reader id names (``r_L0_oda``: L0; ``w_L-1_003``: L-1), or None."""
    import re as _re
    m = _re.match(r"^[a-z]+_(L-?\d+[a-z]?)_", str(rid or ""))
    return m.group(1) if m else None


def moved_ops(rec: dict) -> list[dict]:
    """The geometry moves logged in a record's history by ``truth move`` (pure): ``[{date, old_numbers, new_numbers,
    user_words}]``; only a move carrying the user's words and a date counts (the score gate excuses nothing else).
    30 Nov 2026: a storey scope the user's answer narrowed (``truth scope``) counts the same way: its dropped operations
    are the old numbers, judged by the gate only while every entry the record keeps holds (``score.moved_with_ok``)."""
    out = []
    for h in rec.get("history") or []:
        if not isinstance(h, dict) or h.get("by") not in (MOVE_BY, SCOPE_BY) or \
                not str(h.get("user_words") or "").strip():
            continue
        if not _is_date(h.get("date")):
            continue
        out.append({"date": h["date"], "old_numbers": [int(x["n"]) for x in h.get("old_ops") or []],
                    "new_numbers": [int(n) for n in h.get("new_numbers") or []], "user_words": h["user_words"],
                    **({"by": SCOPE_BY} if h.get("by") == SCOPE_BY else {})})
    return out


def moves_by_project(records: Iterable[dict]) -> dict:
    """``{project: {record id: [move, ...]}}`` of the applicable records' logged moves (``moved_ops``; pure)."""
    out: dict = {}
    for rec in records or []:
        if correction_applicable(rec) is not None:
            continue
        mv = moved_ops(rec)
        if mv:
            out.setdefault(rec.get("project"), {})[rec["id"]] = mv
    return out


def move(args, *, corrections: Optional[Path] = None, truth_dir: Optional[Path] = None,
         accepted_dir: Optional[Path] = None, baseline_dir: Optional[Path] = None,
         projects_dir: Optional[Path] = None) -> tuple[int, str]:
    """``truth move``: ``(exit code, message)``. The geometry of a record the machine located moves with the user's OK
    (21 Nov 2026, C0001: the user saw the facade-line rule's reading, "Yes, use the right one"): the record's operations
    of ``--kind`` on ``--level`` (or the numbers ``--ops`` names) are replaced by the reading's elements that ``--id``
    names (``--reading``: their places, each also in the drawing's frame), with the same operation (add, confirm or
    remove); the user's words, the right answer and every other operation stay. The record's history keeps the old
    operations with their numbers, the user's words of the OK (``--text``) and the reason (``--why``), so the score gate
    judges the record at its new place (``score.falls``). The store and the truth are written only when every new
    operation applies. A refusal is an answer (exit code 2), never a traceback."""
    try:
        return _move(args, corrections=Path(corrections or CORRECTIONS_PATH), truth_dir=Path(truth_dir or TRUTH_DIR),
                     accepted_dir=Path(accepted_dir or ACCEPTED_DIR), baseline_dir=Path(baseline_dir or BASELINE_DIR),
                     projects_dir=Path(projects_dir or PROJECTS_DIR))
    except (ValueError, KeyError, TypeError, AttributeError, OSError, json.JSONDecodeError) as exc:
        return 2, str(exc) if type(exc) is ValueError else f"{type(exc).__name__}: {exc}"


def _move(args, *, corrections, truth_dir, accepted_dir, baseline_dir, projects_dir) -> tuple[int, str]:
    g = lambda k: getattr(args, k, None)                 # noqa: E731 - a namespace may lack the optional fields
    project, level, kind, rid = g("project"), g("level"), g("kind"), g("correction")
    if not (project and level and kind and rid):
        return 2, "--project, --level, --kind and --correction are needed"
    if kind not in KIND_TO_TYPE:
        return 2, f"--kind {kind!r}: one of {', '.join(KIND_TO_TYPE)}"
    words, why = str(g("text") or "").strip(), str(g("why") or "").strip()
    if not words:
        return 2, "a move needs the user's words of the OK: --text \"...\""
    if not why:
        return 2, "a move needs its reason: --why \"...\""
    place = {k: g(k) for k in FIELD_ARGS if g(k) not in (None, "")}
    if not g("reading") or not (g("id") or place):
        return 2, ("a move needs the reading (--reading) and the new place: the ids of its elements there (--id a,b,...) "
                   "and/or one place given as numbers on it (--start --end [--thickness], --center [--width])")
    date = g("date") or today()
    if not _is_date(date):
        return 2, f"--date {date!r}: give the date as YYYY-MM-DD"
    records = load_corrections(corrections)
    rec = next((r for r in records if r.get("id") == rid), None)
    why_not = correction_applicable(rec)
    if why_not:
        return 2, f"correction {rid} is not applied: {why_not}"
    if rec.get("project") != project:
        return 2, f"correction {rid} is a record of {rec.get('project')}, not of {project}"
    ops = record_ops(rec)
    if g("ops"):
        numbers = sorted({int(x) for x in str(g("ops")).split(",") if x.strip()})
    else:
        numbers = [n for n, o in enumerate(ops, 1) if o.get("kind") == kind and o.get("level") == level]
    if not numbers or any(not 1 <= n <= len(ops) for n in numbers):
        return 2, f"correction {rid} has no operation {numbers or ''} of a {kind} on {level}"
    old = [ops[n - 1] for n in numbers]
    if any(o.get("kind") != kind or o.get("level") != level for o in old):
        return 2, f"operations {numbers} of {rid} are not all {kind}s on {level}"
    what = {o.get("op") for o in old}
    if len(what) != 1 or not what <= {"add", "confirm", "remove"}:
        return 2, f"operations {numbers} of {rid} are {', '.join(sorted(map(str, what)))}: move add, confirm or " \
                  f"remove operations of one kind at a time"
    building = _reading_building(g("reading"))
    new_ops = []
    for eid in [x.strip() for x in str(g("id") or "").split(",") if x.strip()]:
        found = reading_element(building, eid, level)
        if found is None:
            return 2, f"{eid}: the given reading has no such element on {level}"
        t, el = found
        if t != KIND_TO_TYPE[kind]:
            return 2, f"{eid} is a {TYPE_KIND[t]} in the given reading, not a {kind}"
        op = op_from_args("remove" if what == {"remove"} else "add", kind, level, place_fields(t, el),
                          confirm=what == {"confirm"}, hint=eid)
        frame = frame_of(op, building, level)
        if frame is not None:
            op["frame"] = frame
        new_ops.append(parse_op(op))
    if place:                                           # one place given as numbers, read on the same reading
        op = op_from_args("remove" if what == {"remove"} else "add", kind, level, place, confirm=what == {"confirm"})
        frame = frame_of(op, building, level)
        if frame is not None:
            op["frame"] = frame
        new_ops.append(parse_op(op))
    new_records = copy.deepcopy(records)
    target = next(r for r in new_records if r.get("id") == rid)
    act = target["truth_action"]
    els = act["elements"] if isinstance(act.get("elements"), list) else [act]
    kept = [e for k, e in enumerate(els) if k + 1 not in numbers]
    at = sum(1 for k in range(numbers[0] - 1) if k + 1 not in numbers)
    target["truth_action"] = {"op": act.get("op"), "kind": act.get("kind"),
                              "elements": kept[:at] + [dict(o) for o in new_ops] + kept[at:]}
    new_numbers = list(range(at + 1, at + 1 + len(new_ops)))
    old_ids = {o.get("id") for o in old if o.get("id")}
    target["reader_ids"] = [h for h in target.get("reader_ids") or [] if h not in old_ids] + \
        [o["id"] for o in new_ops if o.get("id")]
    rp = Path(g("reading"))
    target.setdefault("history", []).append({
        "date": date, "by": MOVE_BY, "user_words": words, "reason": why, "level": level, "kind": kind,
        "old_ops": [dict({"n": n}, **{k: v for k, v in o.items() if k not in ("level", "kind")})
                    for n, o in zip(numbers, old)],
        "new_numbers": new_numbers, "from_reading": read_commit(rp) if rp.is_dir() else None})
    lessons = _lesson_ids()
    errors = correction_errors([target], lessons if lessons is not None else [target.get("lesson")],
                               [x.name for x in projects_dir.iterdir() if x.is_dir()] if projects_dir.is_dir()
                               else [project])
    if errors:
        return 2, "nothing written: the record would break the store's checks: " + "; ".join(errors)
    acc, why_acc = accepted_of(project, accepted_dir=accepted_dir, baseline_dir=baseline_dir, projects_dir=projects_dir)
    if acc is None and synthetic_truth_file(project, projects_dir) is not None:
        return 2, why_acc
    truth = build_truth(project, acc, new_records) if acc is not None else \
        build_sparse(project, new_records, load_level_anchors().get(project))
    bad = [x for x in truth["build_report"]["unmatched"] if x["record"] == rid and x.get("n") in new_numbers]
    if bad:
        return 2, "nothing written: " + "; ".join(f"operation {x['n']} is unmatched: {x.get('why')}" for x in bad)
    path = write_truth(project, truth, truth_dir)
    sync_store(new_records, truth_dir=truth_dir, accepted_dir=accepted_dir, baseline_dir=baseline_dir,
               projects_dir=projects_dir)
    save_corrections(new_records, corrections)
    try:
        shown = path.relative_to(REPO)
    except ValueError:
        shown = path
    return 0, (f"{project}: record {rid}: {len(old)} {kind} operation(s) {numbers} moved to {len(new_ops)} at the "
               f"reading's {', '.join(o.get('id') or 'given place' for o in new_ops)} (operations {new_numbers}); truth "
               f"rebuilt -> {shown}")


# --- truth scope: a record's storeys narrowed by the user's answer (30 Nov 2026) ------------------------------------
def scope(args, *, corrections: Optional[Path] = None, truth_dir: Optional[Path] = None,
          accepted_dir: Optional[Path] = None, baseline_dir: Optional[Path] = None,
          projects_dir: Optional[Path] = None) -> tuple[int, str]:
    """``truth scope``: ``(exit code, message)``. A record the machine placed on several storeys holds only on the
    storeys the user's answer names (30 Nov 2026, real10 C0035, the user asked "Does your note also hold for the
    ground floor?": "Upper floors only (L1-L6 keep the stair room and its door; on the ground floor the section
    wins ...)"): ``--levels`` lists them. The record's operations on other storeys leave its truth action, its
    ``storeys`` names the scope, and its own level and place move to the first storey of the scope when they stood
    outside it (the same place: the storeys share the plan). The history keeps the old operations with their numbers,
    the old level, the question (``--question``), the user's words (``--text``) and the reason (``--why``); the score
    gate judges the record on its scope (``moved_ops``). Written only when every kept operation applies; a refusal is
    an answer (exit code 2)."""
    try:
        return _scope(args, corrections=Path(corrections or CORRECTIONS_PATH), truth_dir=Path(truth_dir or TRUTH_DIR),
                      accepted_dir=Path(accepted_dir or ACCEPTED_DIR), baseline_dir=Path(baseline_dir or BASELINE_DIR),
                      projects_dir=Path(projects_dir or PROJECTS_DIR))
    except (ValueError, KeyError, TypeError, AttributeError, OSError, json.JSONDecodeError) as exc:
        return 2, str(exc) if type(exc) is ValueError else f"{type(exc).__name__}: {exc}"


def _scope(args, *, corrections, truth_dir, accepted_dir, baseline_dir, projects_dir) -> tuple[int, str]:
    g = lambda k: getattr(args, k, None)                 # noqa: E731 - a namespace may lack the optional fields
    project, rid = g("project"), g("correction")
    levels = [x.strip() for x in str(g("levels") or "").split(",") if x.strip()]
    if not (project and rid and levels):
        return 2, "--project, --correction and --levels (the storeys the record holds on, comma separated) are needed"
    words, why = str(g("text") or "").strip(), str(g("why") or "").strip()
    if not words:
        return 2, "a scope needs the user's words of the answer: --text \"...\""
    if not why:
        return 2, "a scope needs its reason: --why \"...\""
    date = g("date") or today()
    if not _is_date(date):
        return 2, f"--date {date!r}: give the date as YYYY-MM-DD"
    records = load_corrections(corrections)
    rec = next((r for r in records if r.get("id") == rid), None)
    if rec is None:
        return 2, f"correction {rid}: no such record in the correction store"
    if rec.get("project") != project:
        return 2, f"correction {rid} is a record of {rec.get('project')}, not of {project}"
    if rec.get("status") != "accepted" or rec.get("truth_role") == TRUTH_ROLE_BRIEF:
        return 2, f"correction {rid} is no accepted revision of the user"
    ops = record_ops(rec)
    dropped = [n for n, o in enumerate(ops, 1) if o.get("level") not in levels]
    kept = [n for n, o in enumerate(ops, 1) if o.get("level") in levels]
    if not kept:
        return 2, f"correction {rid} has no operation on {', '.join(levels)}: nothing would be left"
    new_records = copy.deepcopy(records)
    target = next(r for r in new_records if r.get("id") == rid)
    act = target["truth_action"]
    els = act["elements"] if isinstance(act.get("elements"), list) else [act]
    # the round's review (6): every operation keeps its place and number (the entries of the storeys kept stay the
    # same ids); the dropped ones are flagged off the scope and no longer replayed
    els = [dict(e, **({SCOPE_OFF: True} if k + 1 in dropped else {})) for k, e in enumerate(els)]
    target["truth_action"] = {"op": act.get("op"), "kind": act.get("kind"), "elements": els}
    old_level, old_storeys = target.get("level"), target.get("storeys")
    target["storeys"] = list(levels)
    if old_level not in levels:
        target["level"] = levels[0]
    if str(target.get("place_note") or "").strip():
        target["place_note"] = (f"{str(target['place_note']).rstrip()} ({date}: holds on {', '.join(levels)} only, by "
                                f"the user's answer; the old storeys and operations are in the history)")
    old_ids = {o.get("id") for n, o in enumerate(ops, 1) if n in dropped and o.get("id")}
    old_reader = list(target.get("reader_ids") or [])
    # the reader's ids as hints on the storeys kept: those it named there, then the kept operations' own
    hints = [h for h in old_reader if h not in old_ids and _id_level(h) in (None, *levels)]
    for n, o in enumerate(ops, 1):
        h = o.get("id")
        if n in kept and h and not is_truth_id(h) and h not in hints:
            hints.append(h)
    target["reader_ids"] = hints
    entry = {"date": date, "by": SCOPE_BY, "user_words": words, "reason": why, "old_level": old_level,
             "old_storeys": old_storeys, "storeys": list(levels),
             "old_ops": [dict({"n": n}, **{k: v for k, v in ops[n - 1].items() if k not in ("polygon", "frame")})
                         for n in dropped],
             "new_numbers": [], "kept_numbers": kept, "old_reader_ids": old_reader}
    if g("question"):
        entry["question"] = str(g("question")).strip()
    target.setdefault("history", []).append(entry)
    lessons = _lesson_ids()
    errors = correction_errors([target], lessons if lessons is not None else [target.get("lesson")],
                               [x.name for x in projects_dir.iterdir() if x.is_dir()] if projects_dir.is_dir()
                               else [project])
    if errors:
        return 2, "nothing written: the record would break the store's checks: " + "; ".join(errors)
    acc, why_acc = accepted_of(project, accepted_dir=accepted_dir, baseline_dir=baseline_dir, projects_dir=projects_dir)
    if acc is None and synthetic_truth_file(project, projects_dir) is not None:
        return 2, why_acc
    truth = build_truth(project, acc, new_records) if acc is not None else \
        build_sparse(project, new_records, load_level_anchors().get(project))
    bad = [x for x in truth["build_report"]["unmatched"] if x["record"] == rid]
    if bad:
        return 2, "nothing written: " + "; ".join(f"operation {x['n']} is unmatched: {x.get('why')}" for x in bad)
    path = write_truth(project, truth, truth_dir)
    sync_store(new_records, truth_dir=truth_dir, accepted_dir=accepted_dir, baseline_dir=baseline_dir,
               projects_dir=projects_dir)
    save_corrections(new_records, corrections)
    try:
        shown = path.relative_to(REPO)
    except ValueError:
        shown = path
    return 0, (f"{project}: record {rid} holds on {', '.join(levels)} only: operations {dropped} on other storeys "
               f"left its truth action ({len(kept)} kept); truth rebuilt -> {shown}")


# --- levels the user excluded (21 Nov 2026) --------------------------------------------------------------------------
def excluded_levels(records: Optional[Iterable[dict]] = None) -> dict:
    """``{project: {level id: record id}}``: the levels whose drawing the user said to ignore (an accepted brief input
    record with ``excludes_level: true``; real09 L3, 21 Nov 2026: "this drawing is not good we can ignore this
    drawing"). The AI checks' question picker and the critic's calibration skip these levels
    (``bandit.question_list``, ``critic calibrate``); no truth holds them (a brief input is never truth)."""
    out: dict = {}
    for rec in load_corrections() if records is None else records:
        if rec.get("truth_role") == TRUTH_ROLE_BRIEF and rec.get("excludes_level") is True and rec.get("level") \
                and rec.get("status") == "accepted":
            out.setdefault(rec.get("project"), {})[rec["level"]] = rec["id"]
    return out


def is_excluded(excluded: dict, project: Optional[str], level: Optional[str]) -> Optional[str]:
    """The record id that excludes ``level`` of ``project`` (``excluded_levels``), None when the level counts."""
    return ((excluded or {}).get(project) or {}).get(level) if project and level else None


def exclude_level(args, *, corrections: Optional[Path] = None,
                  projects_dir: Optional[Path] = None) -> tuple[int, str]:
    """``truth exclude``: the user's words that a level's drawing is to be ignored, kept as a brief input record
    (``excludes_level: true``, never truth). ``(exit code, message)``; a level already excluded is not repeated."""
    corrections = Path(corrections or CORRECTIONS_PATH)
    projects_dir = Path(projects_dir or PROJECTS_DIR)
    g = lambda k: getattr(args, k, None)                 # noqa: E731 - a namespace may lack the optional fields
    project, level, words = g("project"), g("level"), str(g("text") or "").strip()
    if not project or not level:
        return 2, "--project and --level are needed"
    if not words:
        return 2, "an exclusion needs the user's words: --text \"...\""
    date = g("date") or today()
    if not _is_date(date):
        return 2, f"--date {date!r}: give the date as YYYY-MM-DD"
    records = load_corrections(corrections)
    have = is_excluded(excluded_levels(records), project, level)
    if have:
        return 0, f"{project} {level}: already excluded by {have}"
    rec = {"id": _next_record_id(records), "date": date, "project": project, "level": level, "place": None,
           "element_kind": "level", "reader_answer": g("reader_answer") or "",
           "right_answer": g("right_answer") or ("the level's drawing is left out of the AI checks' questions and the "
                                                 "critic's calibration"),
           "user_words": words, "lesson": g("lesson"), "source": SOURCE_REVIEW, "status": "accepted",
           "placeable": False, "why": "a whole level's drawing the user excludes: no element",
           "truth_role": TRUTH_ROLE_BRIEF, "excludes_level": True,
           "truth_role_reason": g("why") or ("the user's word that this level's drawing is not to be used: a brief "
                                             "input (which drawings count), not a revision of a reading")}
    if not g("lesson"):
        rec["note"] = "no lesson yet: the general rule for this correction is still to be written"
    lessons = _lesson_ids()
    errors = correction_errors([rec], lessons if lessons is not None else [rec.get("lesson")],
                               [x.name for x in projects_dir.iterdir() if x.is_dir()] if projects_dir.is_dir()
                               else [project])
    if errors:
        return 2, "nothing written: the record would break the store's checks: " + "; ".join(errors)
    save_corrections(records + [rec], corrections)
    return 0, f"{project} {level}: excluded (brief input {rec['id']})"


LESSONS_PATH = REPO / "wenart" / "blender" / "architect_lessons.json"


def _lesson_ids(path: Path = LESSONS_PATH) -> Optional[list]:
    """The lesson ids of the lessons file, None when it cannot be read."""
    try:
        return [x["id"] for x in json.loads(Path(path).read_text(encoding="utf-8")).get("lessons", [])]
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return None


def _named(args) -> list[str]:
    """The projects ``--projects a,b`` (or ``--project p``) names."""
    text = getattr(args, "projects", None) or getattr(args, "project", None) or ""
    return [p.strip() for p in str(text).split(",") if p.strip()]


def main(args) -> int:
    action = getattr(args, "action", None)
    if action == "build":
        named = _named(args)
        projects = named or default_projects()
        if not projects:
            print("reading truth: no synthetic project with a truth, no applicable correction record, no accepted "
                  "baseline and no --projects")
            return 2
        done = build(projects, prune=not named)
        return 0 if len(done) == len(projects) else 1
    if action == "accept":
        projects = _named(args)
        if not projects:
            print("reading truth accept: name the projects the user accepted (--projects a,b)")
            return 2
        import tempfile
        work = Path(args.work) if getattr(args, "work", None) else Path(tempfile.mkdtemp(prefix="reading_accept_"))
        done = accept(projects, work, fresh=bool(getattr(args, "fresh", False)),
                      allow_drift=bool(getattr(args, "allow_drift", False)),
                      user_said=getattr(args, "user_said", None))
        return 0 if len(done) == len(projects) else 1
    if action in ("add", "remove"):
        code, msg = correct(args)
        print(f"reading truth {action}: {msg}" if code else msg)
        return code
    if action == "move":
        code, msg = move(args)
        print(f"reading truth move: {msg}" if code else msg)
        return code
    if action == "scope":
        code, msg = scope(args)
        print(f"reading truth scope: {msg}" if code else msg)
        return code
    if action == "exclude":
        code, msg = exclude_level(args)
        print(f"reading truth exclude: {msg}" if code else msg)
        return code
    print(f"reading truth: unknown action {action}")
    return 2
