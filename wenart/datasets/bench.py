"""The dataset bench: converted dataset floors read by the CPU reader and scored per element kind (21 Nov 2026).

What:
- ``pick <geometries.csv> <pick.json> [--floors N]``: varied buildings of Swiss Dwellings (1-4 flats a floor, 60-700
  entities, rooms, doors and windows; a third of the buildings with stairs), 1-4 floors each, about N floors;
- ``convert <geometries.csv> <pick.json> <bench_dir>``: the picked buildings in the pick's order -> projects
  (``swiss_convert``) until 200 floors, orthogonal and angled alike, and ``manifest.json``;
- ``run <bench_dir> <work_dir> [--timeout S]``: each project read on the CPU (``ingest.pipeline.run_project``, no AI)
  in its own process, one at a time, and scored (``score_one``); the debug images are deleted, ``score.json`` kept;
- ``rescore <bench_dir> <work_dir>``: the stored readings scored again;
- ``report <bench_dir> <work_dir> <out_stem>``: the bench score per element kind (recall, precision, F1 over all
  projects; rooms also the share of matched rooms with the right type; levels by id), the mean project total
  (``reading_check.score.total``), the same where the drawing scale was read, per bench class (``orthogonal``,
  ``angled``: walls at an angle, user, 21 Nov 2026), and the error classes, most frequent first, each with an example
  (``<out_stem>.json`` and ``.md``);
- ``floors <geometries.csv> <bench_dir>``: the floor count of every bench building in the dataset, written to
  ``<bench_dir>/building_floors.json`` (the only file it writes), for the report's storey-count check;
- ``styles <bench_dir> <out_dir> --style thin_pairs|layer0|mm_turned|lookalikes [--seed N] [--only a,b]``: the bench
  drawn in another drafting style, from the same truth (``wenart.datasets.bench_styles``, 3 Dec 2026); ``run``,
  ``rescore`` and ``report`` read the result as they read a converted bench.

Two measures, side by side everywhere (round G1, 30 Nov 2026): ``all-in`` (every level the reading builds, as before)
and ``drawn levels`` (``drawn``): the levels built only as copies of the drawn plan by the storey count's type-default
guess (``sheets/storeys.py`` rung 6, ``storey_inference.rule == "type_default"``: the user's real21 behaviour, which
stays) and every element on them are left out of the reading, never of the truth (G1 review: a copy whose id is a
truth level stays in both, listed). The bench truth holds only the floors the converter drew, so in the all-in
measure every copy counts as invented. The guessed count itself is checked on its own
against the building's floor count in the dataset (``storeys`` in the report).

Why: a large real-geometry test bench for the reader (user OK, 21 Nov 2026); not part of the gated synthetic set.

How: the truth is the converter's exact truth (``truth.synthetic_truth``), the matching the score's own
(``reading_check.score``: ``match``, ``match_rooms``, ``match_points``, ``match_walls``) after ``align`` (each level
turned and moved onto the truth frame, on the longest wall direction); an error class is a missed or
invented element of a kind, refined by what stands near it (a door read as a window, two rooms read as one, a thin wall
or a parapet missed ...).

The project total (round G2, G2-1, 1 Dec 2026: the empty-kind cliff): ``score.total`` gave a kind the truth holds none
of on a building (the bench truth never holds a doorless opening) its full weight and F1 0 as soon as one element of it
was read, so one false opening cost a building 6-7 points, more than all its real gains, and none cost nothing. The
bench total (``bench_total``) keeps every kind with truth as before; a kind with no truth on the building and ``r``
elements read enters with F1 0 and its weight scaled by ``r / (r + 2 N)``, ``N`` the building's truth elements of all
element kinds (``TR.ELEMENT_TYPES``: walls, doors, windows, rooms, stairs, openings; the truth is the same in both
measures, so ``N`` is too): each false read costs about ``w / 2N`` of the weight, as a false read costs among ``N``
truth elements of a kind (F1 ``2N / (2N + 1)``); nothing read costs nothing; the weight never passes the kind's own, so
no false read can raise the total, and many reach the old full penalty. The kind's own numbers (``f1`` 0.0) are
unchanged; the record ``empty_kind`` holds ``r``, ``N`` and the weight share. Every total the bench writes uses it: the
project total, the drawn-levels total, the unaligned total (``total_unaligned``) and the total with the score's own wall
matching (``total_gate``) (G2 review). The gated synthetic score (``reading_check.score.total``) is not the bench's and
keeps its own formula. Nothing else in the scorer changes.

The code that scored (3 Dec 2026, bench styles second review): every score carries ``scorer_identity`` (the sha256 of
``SCORER_FILES``, their folder, the git commit): ``python -m`` imports the current folder's ``wenart`` before
``PYTHONPATH``, so run it with ``PYTHONSAFEPATH=1`` and ``PYTHONPATH=<code>`` (``run`` starts its reader so); ``report`` prints the identities and
warns when a folder mixes them. ``frames`` (report only, in no total) records how each level was laid (``align``).
"""
from __future__ import annotations

import collections
import csv
import json
import math
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from wenart.reading_check import score as SC
from wenart.reading_check import truth as TR

KINDS = ("levels", "rooms", "walls", "doors", "windows", "stairs")
MIN_ORTHOGONAL = 0.0          # 21 Nov 2026 (user: "include slanted walls in the bench too"): no building is left out


# --- picking and converting -----------------------------------------------------------------------------------------

def pick(csv_path: Path, n_floors: int = 200, seed: int = 20261121) -> dict:
    """``{building_id: [floor_id, ...]}``: about ``n_floors`` floors of varied buildings (the module docstring)."""
    csv.field_size_limit(10 ** 9)
    floors: dict = {}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            f = floors.setdefault(row["floor_id"], {"b": row["building_id"], "n": 0, "units": set(),
                                                    "sub": collections.Counter()})
            f["n"] += 1
            f["units"].add(row["unit_id"])
            f["sub"][row["entity_subtype"]] += 1
    ok: dict = collections.defaultdict(list)
    for fid, v in floors.items():
        sub = v["sub"]
        rooms = sum(sub.get(k, 0) for k in ("ROOM", "BEDROOM", "LIVING_ROOM", "LIVING_DINING", "KITCHEN", "BATHROOM"))
        if 1 <= len(v["units"]) <= 4 and 60 <= v["n"] <= 700 and rooms >= 3 and sub.get("DOOR", 0) >= 3 \
                and sub.get("WINDOW", 0) >= 2:
            ok[v["b"]].append((fid, sub.get("STAIRS", 0) > 0))
    rng = random.Random(seed)
    with_stairs = sorted(b for b, fl in ok.items() if any(s for _f, s in fl))
    without = sorted(b for b in ok if b not in set(with_stairs))
    rng.shuffle(with_stairs)
    rng.shuffle(without)
    out, n = {}, 0
    while n < n_floors and (with_stairs or without):
        src = with_stairs if (with_stairs and (rng.random() < 0.33 or not without)) else without
        b = src.pop()
        fids = sorted((f for f, _s in ok[b]), key=lambda x: int(x))[:rng.choice([1, 1, 2, 2, 3, 3, 4])]
        out[b] = fids
        n += len(fids)
    return out


def convert(csv_path: Path, picked: dict, bench_dir: Path, target_floors: int = 200) -> list[str]:
    from wenart.datasets import swiss_convert as SCV
    from wenart.datasets import swiss_dwellings as SD
    from wenart.datasets import turkish_profile as TP

    want = {f for fs in picked.values() for f in fs}
    rows = SD.read_rows(csv_path, want)
    profile = TP.load()
    names, skipped, projects, floors = [], [], [], 0
    for bid in picked:                                  # the pick's own (random) order, until ``target_floors``
        if bid not in rows or floors >= target_floors:
            continue
        name = f"swiss-b{bid}"
        try:
            truth = SCV.convert_building(rows[bid], bench_dir, name, profile, min_orthogonal=MIN_ORTHOGONAL)
        except SCV.NotOrthogonal as exc:
            skipped.append({"building_id": bid, "reason": str(exc)})
            continue
        except Exception as exc:                        # noqa: BLE001 - one bad building never stops the bench
            skipped.append({"building_id": bid, "reason": f"conversion failed: {exc}"})
            continue
        names.append(name)
        floors += len(truth["levels"])
        projects.append({"project": name, "building_id": bid, "floor_ids": truth["dataset"]["floor_ids"],
                         "levels": len(truth["levels"]), "style_unit": truth["style"]["unit"],
                         "counts": TR.counts(truth), "bench_class": truth["dataset"]["bench_class"],
                         "angled_share": truth["dataset"]["angled_share"]})
    manifest = {"dataset": SD.DATASET, "source_file": "geometries.csv", "projects": projects,
                "floors": floors, "skipped": skipped, "min_orthogonal": MIN_ORTHOGONAL}
    (Path(bench_dir) / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")
    return names


# --- reading and scoring ----------------------------------------------------------------------------------------------

def read_one(project_dir: Path, out: Path) -> None:
    from wenart.ingest import pipeline as PL

    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    (out / READER_IDENTITY_FILE).write_text(json.dumps(scorer_identity(), indent=1) + "\n", encoding="utf-8")
    PL.run_project(Path(project_dir), out, no_ai=True)


# --- the drawn-levels measure and the storey count (round G1, 30 Nov 2026) ------------------------------------------

FLOORS_FILE = "building_floors.json"
MEASURES = ("all", "drawn")
MEASURE_NAMES = {"all": "all-in", "drawn": "drawn levels"}


def guessed_storeys(building: dict) -> list[str]:
    """The ids of the levels the reading built only as copies of the drawn plan by the storey count's type-default
    guess (``storey_inference.rule == "type_default"``, written by ``ingest.completion._storeys``): the drawn-levels
    measure leaves them out."""
    return [lv["id"] for lv in building.get("levels") or []
            if (lv.get("storey_inference") or {}).get("rule") == "type_default"]


def drop_levels(d: dict, ids) -> dict:
    """A truth-shaped dict without the levels ``ids`` and every element on them."""
    ids = set(ids)
    return dict(d, levels=[lv for lv in d.get("levels") or [] if lv.get("id") not in ids],
                per_level={k: v for k, v in (d.get("per_level") or {}).items() if k not in ids})


def storeys_record(building: dict, truth: dict) -> dict:
    """What the reading says about the storey count (``level_inference.storeys``) next to the floors the truth draws:
    ``count`` (the chosen count, None when no rung gave one), ``rule``, ``guess``, ``built`` (storey levels built),
    ``guessed_levels`` (levels built by the type-default guess), ``truth_levels``."""
    st = (building.get("level_inference") or {}).get("storeys") or {}
    storeys = [lv for lv in building.get("levels") or [] if (lv.get("kind") or "floor") == "floor"
               and (lv.get("variant") or "base") == "base"]
    return {"count": st.get("count"), "rule": st.get("rule"), "guess": bool(st.get("guess")),
            "drawn": len(st.get("drawn") or []), "built": len(storeys), "guessed_levels": len(guessed_storeys(building)),
            "truth_levels": len(truth.get("levels") or [])}


def floor_counts(csv_path: Path, building_ids: set, chunk_rows: int = 20000) -> dict:
    """``{building_id: {"floors": n, "floor_ids": [...]}}``: the distinct floors of each building in the dataset CSV,
    streamed row by row with the standard ``csv`` module, keeping only the two id columns (the CSV is about 790 MB;
    G1 review: no pandas, which the project does not declare). ``chunk_rows`` is kept for the callers (unused)."""
    import csv

    seen: dict = collections.defaultdict(set)
    want = {str(b) for b in building_ids}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        rows = csv.reader(fh)
        header = next(rows, None) or []
        try:
            ib, jf = header.index("building_id"), header.index("floor_id")
        except ValueError:
            return {}
        for row in rows:
            if len(row) > max(ib, jf):
                bid = row[ib].strip()
                if bid.endswith(".0"):
                    bid = bid[:-2]
                if bid in want:
                    seen[bid].add(row[jf].strip())
    return {b: {"floors": len(seen[b]), "floor_ids": sorted(seen[b], key=lambda x: int(float(x)))}
            for b in sorted(want, key=int) if b in seen}


def write_floors(csv_path: Path, bench_dir: Path) -> Path:
    """``<bench_dir>/building_floors.json``: the dataset floor count of every bench building (its truth's
    ``dataset.building_id``); nothing else is written."""
    ids = set()
    for p in sorted(Path(bench_dir).iterdir()):
        f = p / "truth" / "reading_truth.json"
        if f.is_file():
            bid = (json.loads(f.read_text(encoding="utf-8")).get("dataset") or {}).get("building_id")
            if bid is not None:
                ids.add(str(bid))
    out = Path(bench_dir) / FLOORS_FILE
    data = {"source": Path(csv_path).name, "note": "distinct floor_id values per building_id in the dataset",
            "buildings": floor_counts(Path(csv_path), ids)}
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def _pairs_by_level(truth: dict, read: dict, kind: str) -> dict:
    out = {}
    for lid, tl in (truth.get("per_level") or {}).items():
        tt = TR.positives(tl.get(kind) or [])
        rr = ((read.get("per_level") or {}).get(lid) or {}).get(kind) or []
        out[lid] = (tt, rr, SC.match_kind(kind, tt, rr))
    return out


def _wall_class(t: dict, rr: list) -> str:
    if t.get("parapet"):
        return "parapet wall missed"
    if any(SC.wall_overlap(t, dict(r, thickness=t.get("thickness"))) is not None for r in rr):
        return "wall read with another thickness"
    if _off_axes(t):
        return "angled wall missed"
    return "thin wall (< 10 cm) missed" if float(t.get("thickness") or 0) < 0.10 else "wall missed"


def _angle(w: dict) -> float:
    return math.degrees(math.atan2(w["end"][1] - w["start"][1], w["end"][0] - w["start"][0])) % 180.0


def _off_axes(w: dict) -> bool:
    a = _angle(w) % 90.0
    return min(a, 90.0 - a) > 2.0


def _extra_wall_class(r: dict, tt: list) -> str:
    """A read wall that matched none: a piece of a drawn wall (on its line), axis-aligned steps along a drawn wall at
    an angle, or a wall on no drawn line."""
    if any(SC.wall_overlap(dict(t, thickness=r.get("thickness")), r) is not None for t in tt):
        return "wall split (a piece of a drawn wall read as a wall of its own)"
    if not _off_axes(r):
        from shapely.geometry import LineString, Point
        mid = Point((r["start"][0] + r["end"][0]) / 2, (r["start"][1] + r["end"][1]) / 2)
        if any(_off_axes(t) and LineString([t["start"], t["end"]]).distance(mid) <= 0.4 for t in tt):
            return "angled wall read as axis-aligned steps"
    return "wall invented (on no drawn wall line)"


# --- the bench's fair wall scoring (23 Nov 2026) ----------------------------------------------------------------------
#
# The bench scores walls with its own one-to-one matching (``bench_match_walls``) and verdicts (``wall_verdicts``), not
# with the gate's ``score.match_walls`` (the gate stays as it is). Faults of the first scorer, each fixed so that one
# error counts once and a correct reading is never counted wrong, while real errors still count:
# 1. pairs were ranked by the share of the shorter wall first, so a 4 cm piece (share 1.0) took the truth wall from the
#    2.67 m wall that reads it (share 0.9985): pairs are now ranked by the overlap length (metres) first;
# 2. a piece of a few cm counted as the reading of a long truth wall: a match must cover ``MATCH_MIN_TRUTH_SHARE`` of the
#    truth wall's length;
# 3. a thickness misread counted twice (the read wall a 'split', the truth wall 'read with another thickness'): the
#    unmatched truth and read walls on one line are paired one to one (``bench_match_walls`` ignoring the thickness);
#    the pair is one error, on the truth side;
# 4. the truth lists no piece shorter than 0.30 m or 1.5 x its thickness and no column (``swiss_dwellings.
#    is_listed_wall``: "a reader may fairly fold them into their neighbours"), so a kept junction block or column
#    counted as invented: an unmatched read piece of that size lying on the drawing's wall material (the wall and column
#    hatches, ``truth_material``) is neither a match nor an error; on no material it stays invented;
# 5. overlapping truth walls (two railings drawn over each other, b3431) are one solid in the drawing: a read wall
#    inside their overlap, and a truth wall whose length the walls read on the pair's band cover, are not counted.

MATCH_MIN_TRUTH_SHARE = 0.3   # a match covers at least this share of the truth wall's length (fault 2) ...
PIECES_MIN_SHARE = 0.5        # ... unless the read walls of its thickness on its line cover this share of it together
UNLISTED_MIN_M = 0.30         # a read piece shorter than this, or than ``UNLISTED_RATIO`` x its thickness, is a block
UNLISTED_RATIO = 1.5          # ... (the truth's own ``is_listed_wall`` sizes)
MATERIAL_SHARE = 0.75         # a block lies on wall material when this share of its footprint does ...
MATERIAL_TOL_M = 0.02         # ... the material grown by this much (drawing rounding)
TWIN_COVER_SHARE = 0.8        # an overlapping truth wall counts as read when walls on the pair's band cover this share
TWIN_ANGLE_DEG = 3.0


def _wlen(w: dict) -> float:
    return SC._dist(w["start"], w["end"])


def _overlap_m(t: dict, r: dict, ignore_thickness: bool = False, pieces_share: float = 0.0) -> Optional[tuple]:
    """``(overlap_m, lateral_m)`` of a truth wall and a read wall that pass ``score.wall_overlap`` (the thickness of the
    truth wall lent to the read one when ``ignore_thickness``) and whose overlap covers ``MATCH_MIN_TRUTH_SHARE`` of the
    truth wall, or any part of it when the read walls of its thickness on its line cover ``PIECES_MIN_SHARE`` of it
    together (``pieces_share``: a wall read in short pieces is read; its longest piece is the match); else None."""
    ov = SC.wall_overlap(t, dict(r, thickness=t.get("thickness")) if ignore_thickness else r)
    if ov is None:
        return None
    lt, lr = _wlen(t), _wlen(r)
    over = ov[0] * min(lt, lr)
    if over < MATCH_MIN_TRUTH_SHARE * lt - 1e-9 and pieces_share < PIECES_MIN_SHARE:
        return None
    return round(over, 4), ov[1]


def bench_match_walls(truth: list, read: list, ignore_thickness: bool = False) -> list:
    """The bench's matched ``(truth index, read index)`` pairs of one level's walls: candidates by ``_overlap_m``, ranked
    by the overlap weighed by the thickness agreement (``overlap x (1 - |dt| / 0.1)``: of two read walls over one truth
    wall the one of its thickness), the overlap, the smaller lateral offset, then the places (never the order of the
    lists); then each unmatched truth wall takes a candidate whose truth wall can move to a free candidate of its own
    (one swap, repeated: a wall read twice on one line never leaves a neighbour unmatched that one of the two reads)."""
    cand: dict = collections.defaultdict(dict)
    pairs = []
    for i, t in enumerate(truth):
        lt = _wlen(t)
        near = [r if not ignore_thickness else dict(r, thickness=t.get("thickness")) for r in read]
        share = covered_length(t, near) / lt if lt > 1e-6 else 0.0
        for j, r in enumerate(read):
            ov = _overlap_m(t, r, ignore_thickness, share)
            if ov is None:
                continue
            dt = 0.0 if ignore_thickness else abs(float(t.get("thickness") or 0) - float(r.get("thickness") or 0))
            key = (-round(ov[0] * max(0.0, 1.0 - dt / 0.1), 4), -ov[0], ov[1], SC._at(t, "start", "end", "thickness"),
                   SC._at(r, "start", "end", "thickness"))
            cand[i][j] = key
            pairs.append((key, i, j))
    chosen = dict(SC._greedy(pairs))
    for _round in range(len(truth)):
        taken = {j: i for i, j in chosen.items()}
        moved = False
        for i in sorted(cand):
            if i in chosen:
                continue
            options = []
            for j, key in cand[i].items():
                i2 = taken.get(j)
                if i2 is None:
                    options.append((key, (), j, None, None))
                    continue
                free = [q for q in cand[i2] if q not in taken]
                if free:
                    j2 = min(free, key=lambda q: cand[i2][q])
                    options.append((key, cand[i2][j2], j, i2, j2))
            if not options:
                continue
            _k, _k2, j, i2, j2 = min(options)
            if i2 is not None:
                chosen[i2] = j2
                taken[j2] = i2
            chosen[i] = j
            taken[j] = i
            moved = True
        if not moved:
            break
    return sorted(chosen.items())


def unlisted_size(w: dict) -> bool:
    """A piece the truth would not list by its size (``swiss_dwellings.is_listed_wall``)."""
    length = _wlen(w)
    return length < UNLISTED_MIN_M or length < UNLISTED_RATIO * float(w.get("thickness") or 0.0)


def _footprint(w: dict):
    from shapely.geometry import LineString
    t = max(float(w.get("thickness") or 0.0), 0.01)
    return LineString([w["start"][:2], w["end"][:2]]).buffer(t / 2.0, cap_style=2)


def truth_material(project_dir: Path, truth: dict) -> dict:
    """``{level id: shapely geometry}``: the wall material the bench drawing shows on each level, in the truth frame:
    the HATCH entities of ``plan.dxf`` on the wall, hatch and column layers of the project's style (paths even-odd) (the converter
    hatches the union of every wall, parapet and column, listed or not, less the openings: ``swiss_convert.
    wall_prims``), moved by each plan's origin (``truth.drawing``). Empty when the drawing or its plans are missing."""
    from shapely.geometry import Point, Polygon, box
    from shapely.ops import unary_union

    drawing = truth.get("drawing") or {}
    path = Path(project_dir) / (drawing.get("file") or "plan.dxf")
    upm = float(drawing.get("units_per_metre") or 0.0)
    plans = drawing.get("plans") or []
    if not path.is_file() or upm <= 0 or not plans:
        return {}
    try:
        import ezdxf
        doc = ezdxf.readfile(str(path))
    except Exception:                                   # noqa: BLE001 - no material, the scorer falls back
        return {}
    layers = (truth.get("style") or {}).get("layers") or {}
    want = {layers.get(k) for k in ("wall", "hatch", "structure")} - {None}
    frames = []
    for pl in plans:
        for lid in pl.get("levels") or []:
            tl = (truth.get("per_level") or {}).get(lid) or {}
            pts = [q for w in tl.get("walls") or [] for q in (w["start"], w["end"])]
            pts += [q for rm in tl.get("rooms") or [] for q in rm.get("polygon") or []]
            if pts:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                frames.append((lid, pl["origin_m"], box(min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0, max(ys) + 1.0)))
    parts: dict = collections.defaultdict(list)
    for h in doc.modelspace().query("HATCH"):
        if want and h.dxf.layer not in want:
            continue
        # 3 Dec 2026 (bench styles review, m0): the paths are read even-odd, as a CAD program fills them (a path
        # inside another is a hole); the converter writes its hole paths with ezdxf's default EXTERNAL flag, so the flag
        # made every room closed by a wall ring (shafts, closets, some living rooms) drawn wall material
        geom = hatch_area(h, upm)
        if geom is None or geom.is_empty:
            continue
        c = geom.representative_point()
        for lid, (ox, oy), frame in frames:
            if frame.contains(Point(c.x - ox, c.y - oy)):
                from shapely import affinity
                parts[lid].append(affinity.translate(geom, -ox, -oy))
                break
    # a drawing-style variant (``bench_styles``) draws thin walls as unfilled face lines: their material, listed by the
    # variant in the truth frame, is drawn wall material all the same (a converted bench has none of it)
    for lid, recs in sorted((drawing.get("unfilled_material") or {}).items()):
        for rec in recs:
            g = Polygon(rec["shell"], rec.get("holes") or []).buffer(0)
            if not g.is_empty:
                parts[lid].append(g)
    return {lid: unary_union(g).buffer(0) for lid, g in parts.items()}


def hatch_path_points(path_, upm: float) -> list:
    """One hatch boundary path as points in drawing metres: a polyline path's vertices (bulges flattened), an edge
    path's lines, arcs, ellipses and splines flattened (second review, S5; ``ezdxf.path``), to 1 mm."""
    from ezdxf import path as EP

    try:
        pts = list(EP.from_hatch_boundary_path(path_).flattening(0.001 * upm))
    except Exception:                                 # noqa: BLE001 - a path ezdxf cannot flatten: its plain vertices
        pts = list(getattr(path_, "vertices", None) or [])
    return [(float(v[0]) / upm, float(v[1]) / upm) for v in pts]


def hatch_area(h, upm: float):
    """A hatch's area in drawing metres, its paths read even-odd (a path inside another is a hole, as a CAD program
    fills it; the flag is never asked), polyline and edge paths alike (``hatch_path_points``); None when empty."""
    from shapely.geometry import Polygon

    geom = None
    for path_ in h.paths:
        pts = hatch_path_points(path_, upm)
        if len(pts) < 3:
            continue
        poly = Polygon(pts).buffer(0)
        if not poly.is_empty:
            geom = poly if geom is None else geom.symmetric_difference(poly)
    return None if geom is None or geom.is_empty else geom


def _on_material(w: dict, material) -> bool:
    if material is None or material.is_empty:
        return False
    fp = _footprint(w)
    return fp.area > 0 and fp.intersection(material.buffer(MATERIAL_TOL_M, join_style=2)).area >= \
        MATERIAL_SHARE * fp.area


def _twin_truth(tt: list) -> list:
    """Pairs of truth walls that overlap each other (one solid in the drawing, fault 5): parallel within
    ``TWIN_ANGLE_DEG``, the centre lines no further apart than half their thicknesses together (the bands touch or
    overlap) and overlapping along their axes by a listed wall's length (``UNLISTED_MIN_M``, ``UNLISTED_RATIO`` x the
    thicker; an end-to-end junction overlap is none): ``[(i, j, band)]``, ``band`` the union of the two footprints over
    their common span."""
    from shapely.geometry import LineString
    out = []
    for i, a in enumerate(tt):
        la = _wlen(a)
        if la < 1e-6:
            continue
        ux, uy = (a["end"][0] - a["start"][0]) / la, (a["end"][1] - a["start"][1]) / la
        for j in range(i + 1, len(tt)):
            b = tt[j]
            lb = _wlen(b)
            if lb < 1e-6:
                continue
            vx, vy = (b["end"][0] - b["start"][0]) / lb, (b["end"][1] - b["start"][1]) / lb
            if abs(ux * vy - uy * vx) > math.sin(math.radians(TWIN_ANGLE_DEG)):
                continue
            ss, ds = [], []
            for p in (b["start"], b["end"]):
                dx, dy = p[0] - a["start"][0], p[1] - a["start"][1]
                ss.append(dx * ux + dy * uy)
                ds.append(dx * uy - dy * ux)
            lo, hi = max(0.0, min(ss)), min(la, max(ss))
            ta, tb = float(a.get("thickness") or 0), float(b.get("thickness") or 0)
            if hi - lo < max(UNLISTED_MIN_M, UNLISTED_RATIO * max(ta, tb)) or \
                    max(abs(d) for d in ds) > (ta + tb) / 2.0 + 0.01:
                continue                       # an end-to-end junction overlap is no twin (a block there: fault 4)
            seg_a = LineString([(a["start"][0] + ux * lo, a["start"][1] + uy * lo),
                                (a["start"][0] + ux * hi, a["start"][1] + uy * hi)])
            band = _footprint({"start": list(seg_a.coords[0]), "end": list(seg_a.coords[1]),
                               "thickness": a.get("thickness")}).union(_footprint(b).intersection(
                                   seg_a.buffer(10.0, cap_style=2)))
            out.append((i, j, band))
    return out


def _read_with_twin(t: dict, rr: list, band) -> bool:
    """Truth wall ``t`` (one of two overlapping truth walls, ``band`` their common span) is read with its twin: read
    walls on its line cover ``TWIN_COVER_SHARE`` of its length (``covered_length``: of its thickness, any thickness for
    a read wall lying in the band, the solid the drawing shows there) and half of its footprint (grown by
    ``MATERIAL_TOL_M``: a leaf of two touching leaves read alone leaves the other one's material empty, a missed wall)."""
    from shapely.ops import unary_union
    lt = _wlen(t)
    if lt < 1e-6:
        return False
    grown = band.buffer(SC.WALL_LATERAL_M, cap_style=2)
    lent = []
    for r in rr:
        fp = _footprint(r)
        lent.append(dict(r, thickness=t.get("thickness")) if fp.area > 0 and fp.intersection(grown).area >=
                    0.5 * fp.area else r)
    if covered_length(dict(t), lent) < TWIN_COVER_SHARE * lt:
        return False
    tf = _footprint(t)
    near = [fp for fp in (_footprint(r) for r in rr) if fp.intersects(tf)]
    if not near:
        return False
    got = unary_union(near).buffer(MATERIAL_TOL_M, join_style=2)
    return tf.area > 0 and tf.intersection(got).area >= 0.5 * tf.area


def wall_verdicts(tt: list, rr: list, material=None) -> dict:
    """The bench's verdict on one level's walls (the faults above): ``pairs`` (matched, ``bench_match_walls``),
    ``thick`` (an unmatched truth wall and an unmatched read wall on one line with other thicknesses: one error),
    ``truth_skip`` / ``read_skip`` (``{index: reason}``: not counted either way), ``truth_class`` / ``read_class``
    (``{index: error class}`` of the rest)."""
    pairs = bench_match_walls(tt, rr)
    mt, mr = {i for i, _ in pairs}, {j for _, j in pairs}
    out = {"pairs": pairs, "thick": [], "truth_skip": {}, "read_skip": {}, "truth_class": {}, "read_class": {}}
    twins = _twin_truth(tt)
    for i, j, band in twins:                                     # fault 5: the truth lists one solid twice
        for k in (i, j):
            if k not in mt and k not in out["truth_skip"] and _read_with_twin(tt[k], rr, band):
                out["truth_skip"][k] = "overlaps another truth wall, read with it"
    for j, r in enumerate(rr):
        if j in mr:
            continue
        fp = _footprint(r)
        for i, k, band in twins:
            if fp.area > 0 and fp.intersection(band.buffer(MATERIAL_TOL_M, cap_style=2)).area >= \
                    MATERIAL_SHARE * fp.area:
                out["read_skip"][j] = "inside two overlapping truth walls"
                break
    left_t = [i for i in range(len(tt)) if i not in mt and i not in out["truth_skip"]]
    left_r = [j for j in range(len(rr)) if j not in mr and j not in out["read_skip"]]
    for a, b in bench_match_walls([tt[i] for i in left_t], [rr[j] for j in left_r], ignore_thickness=True):
        out["thick"].append((left_t[a], left_r[b]))               # fault 3: one error for the pair
    paired_t, paired_r = {i for i, _ in out["thick"]}, {j for _, j in out["thick"]}
    for j in left_r:
        if j in paired_r:
            continue
        if unlisted_size(rr[j]) and _on_material(rr[j], material):
            out["read_skip"][j] = "a block on drawn wall material (the truth lists no block)"   # fault 4
            continue
        out["read_class"][j] = _extra_wall_class(rr[j], tt)
    for i in left_t:
        if i in paired_t:
            out["truth_class"][i] = "wall read with another thickness"
        elif any(_overlap_m(tt[i], r) is not None for j, r in enumerate(rr) if j in mr):
            out["truth_class"][i] = "walls merged (read as part of a neighbouring wall on its line)"
        elif tt[i].get("parapet"):
            out["truth_class"][i] = "parapet wall missed"
        elif any(_overlap_m(tt[i], r, ignore_thickness=True) is not None for r in rr):
            out["truth_class"][i] = "wall read with another thickness"
        elif _off_axes(tt[i]):
            out["truth_class"][i] = "angled wall missed"
        else:
            out["truth_class"][i] = ("thin wall (< 10 cm) missed" if float(tt[i].get("thickness") or 0) < 0.10
                                     else "wall missed")
    return out


def bench_wall_stats(truth: dict, read: dict, material: Optional[dict] = None) -> tuple[dict, dict]:
    """The bench's wall numbers (``score._stats``: the skipped walls of ``wall_verdicts`` counted on neither side;
    walls on levels the truth has not are read and unmatched, as in ``score.match``) and the verdicts per level."""
    material = material or {}
    nt = nr = nm = 0
    verdicts = {}
    t_levels = [lv["id"] for lv in truth.get("levels") or []]
    for lid in t_levels:
        tt = TR.positives(((truth.get("per_level") or {}).get(lid) or {}).get("walls") or [])
        rr = ((read.get("per_level") or {}).get(lid) or {}).get("walls") or []
        v = wall_verdicts(tt, rr, material.get(lid))
        verdicts[lid] = v
        nt += len(tt) - len(v["truth_skip"])
        nr += len(rr) - len(v["read_skip"])
        nm += len(v["pairs"])
    if truth.get("status") != "partial":
        nr += sum(len((rl or {}).get("walls") or []) for lid, rl in (read.get("per_level") or {}).items()
                  if lid not in t_levels)
    return SC._stats(nt, nr, nm), verdicts


def errors(project: str, truth: dict, read: dict, material: Optional[dict] = None,
           verdicts: Optional[dict] = None) -> list[dict]:
    """The error instances of one reading: ``{class, kind, level, example}`` (the module docstring); walls by the
    bench's verdicts (``wall_verdicts``; ``material`` the drawing's wall material per level, ``truth_material``)."""
    from shapely.geometry import Polygon

    out = []
    t_levels = [lv["id"] for lv in truth.get("levels") or []]
    r_levels = [lv["id"] for lv in read.get("levels") or []]
    for lid in t_levels:
        if lid not in r_levels:
            out.append({"class": "level missing", "kind": "levels", "level": lid, "example": lid})
    for lid in r_levels:
        if lid not in t_levels:
            out.append({"class": "level invented", "kind": "levels", "level": lid, "example": lid})
    # rooms
    for lid, (tt, rr, m) in _pairs_by_level(truth, read, "rooms").items():
        if lid not in r_levels:
            continue
        mt, mr = {i for i, _ in m}, {j for _, j in m}
        rpolys = [Polygon(r["polygon"]).buffer(0) if len(r.get("polygon") or []) >= 3 else None for r in rr]
        for i, t in enumerate(tt):
            if i in mt:
                continue
            tp = Polygon(t["polygon"]).buffer(0)
            cover = [(j, rp.intersection(tp).area / tp.area) for j, rp in enumerate(rpolys) if rp is not None
                     and tp.area > 0 and rp.intersects(tp)]
            best = max(cover, key=lambda q: q[1], default=(None, 0.0))
            if best[1] >= 0.5:
                cls = "rooms merged (two drawn rooms read as one)"
            else:
                cls = f"room missed ({t.get('room_type') or 'other'}{', unlabelled' if not t.get('label') else ''})"
            out.append({"class": cls, "kind": "rooms", "level": lid,
                        "example": f"{t.get('label') or '-'} {t.get('area')} m2 at {t.get('centroid')}"})
        tpolys = [Polygon(t["polygon"]).buffer(0) for t in tt if len(t.get("polygon") or []) >= 3]
        for j, r in enumerate(rr):
            if j in mr:
                continue
            rp = rpolys[j]
            cls = "room invented"
            if rp is not None and rp.area > 0:
                mrr = rp.minimum_rotated_rectangle
                c = list(mrr.exterior.coords) if mrr.geom_type == "Polygon" else []
                width = min(SC._dist(c[0], c[1]), SC._dist(c[1], c[2])) if len(c) >= 3 else 0.0
                hit = [tp for tp in tpolys if tp.intersects(rp) and tp.intersection(rp).area > 0.2 * rp.area]
                if width < 0.35 or rp.area < 1.0:
                    cls = "room invented in a wall cavity or a narrow gap"
                elif hit:
                    cls = "room split (one drawn room read as several)"
            out.append({"class": cls, "kind": "rooms", "level": lid,
                        "example": f"{r.get('label') or '-'} at {r.get('centroid')}"})
        for i, j in m:
            t, r = tt[i], rr[j]
            if TR.norm_label(t.get("label")) != TR.norm_label(r.get("label")):
                out.append({"class": "room label wrong", "kind": "rooms", "level": lid,
                            "example": f"{t.get('label') or '-'} read {r.get('label') or '-'} at {t.get('centroid')}"})
            elif (t.get("room_type") or "other") != (r.get("room_type") or "other"):
                out.append({"class": f"room type wrong ({t.get('room_type')} read {r.get('room_type')})",
                            "kind": "rooms", "level": lid, "example": f"{t.get('label')} at {t.get('centroid')}"})
    # openings
    for kind, other in (("doors", "windows"), ("windows", "doors")):
        pk = _pairs_by_level(truth, read, kind)
        for lid, (tt, rr, m) in pk.items():
            if lid not in r_levels:
                continue
            mt, mr = {i for i, _ in m}, {j for _, j in m}
            rl = (read.get("per_level") or {}).get(lid) or {}
            alt = (rl.get(other) or []) + (rl.get("openings") or [])
            tl = (truth.get("per_level") or {}).get(lid) or {}
            t_alt = TR.positives(tl.get(other) or [])
            for i, t in enumerate(tt):
                if i in mt:
                    continue
                near = [a for a in alt if a.get("center") and SC._dist(a["center"], t["center"]) <= SC.OPENING_CENTER_M]
                cls = (f"{kind[:-1]} read as {near[0].get('type') or 'opening'}" if near else f"{kind[:-1]} missed")
                out.append({"class": cls, "kind": kind, "level": lid,
                            "example": f"{t.get('id')} {t.get('width')} m at {t.get('center')}"})
            for j, r in enumerate(rr):
                if j in mr or not r.get("center"):
                    continue
                if any(SC._dist(a["center"], r["center"]) <= SC.OPENING_CENTER_M for a in t_alt if a.get("center")):
                    continue                                  # counted on the other kind's side
                out.append({"class": f"{kind[:-1]} invented", "kind": kind, "level": lid,
                            "example": f"{r.get('width')} m at {r.get('center')}"})
    # walls (the bench's own verdicts, ``wall_verdicts``) and stairs
    if verdicts is None:
        verdicts = bench_wall_stats(truth, read, material)[1]
    for lid, v in verdicts.items():
        if lid not in r_levels:
            continue
        tt = TR.positives(((truth.get("per_level") or {}).get(lid) or {}).get("walls") or [])
        rr = ((read.get("per_level") or {}).get(lid) or {}).get("walls") or []
        for i, cls in sorted(v["truth_class"].items()):
            t = tt[i]
            ex = f"{t.get('id')} {t.get('start')}-{t.get('end')} t={t.get('thickness')}"
            if cls == "wall read with another thickness":
                r = next((rr[j] for a, j in v["thick"] if a == i), None)
                if r is not None:
                    ex += f", read t={r.get('thickness')}"
            out.append({"class": cls, "kind": "walls", "level": lid, "example": ex})
        for j, cls in sorted(v["read_class"].items()):
            r = rr[j]
            out.append({"class": cls, "kind": "walls", "level": lid,
                        "example": f"{r.get('start')}-{r.get('end')} t={r.get('thickness')}"})
    for lid, (tt, rr, m) in _pairs_by_level(truth, read, "stairs").items():
        if lid not in r_levels:
            continue
        mt, mr = {i for i, _ in m}, {j for _, j in m}
        out += [{"class": "stair missed", "kind": "stairs", "level": lid, "example": f"at {t.get('center')}"}
                for i, t in enumerate(tt) if i not in mt]
        out += [{"class": "stair invented", "kind": "stairs", "level": lid, "example": f"at {r.get('center')}"}
                for j, r in enumerate(rr) if j not in mr]
    for e in out:
        e["project"] = project
    return out


def _shift_level(rl: dict, dx: float, dy: float, rot: float = 0.0) -> dict:
    """A level of a truth-shaped reading turned by ``rot`` degrees about the origin, then moved by (-dx, -dy) (every
    point the matching reads)."""
    c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def mv(p):
        return [c * p[0] - s_ * p[1] - dx, s_ * p[0] + c * p[1] - dy] if p else p

    out = {}
    for kind, items in rl.items():
        moved = []
        for e in items:
            e = dict(e)
            for key in ("center", "centroid", "start", "end"):
                if e.get(key):
                    e[key] = mv(e[key])
            if e.get("polygon"):
                e["polygon"] = [mv(q) for q in e["polygon"]]
            moved.append(e)
        out[kind] = moved
    return out


def _wall_min(rl: dict) -> Optional[tuple]:
    pts = [(min(w["start"][0], w["end"][0]) - (w.get("thickness") or 0) / 2,
            min(w["start"][1], w["end"][1]) - (w.get("thickness") or 0) / 2) for w in rl.get("walls") or []]
    return (min(p[0] for p in pts), min(p[1] for p in pts)) if pts else None


def _longest_dir(rl: dict) -> Optional[float]:
    """The direction (degrees in [0, 180)) of the longest wall of a level."""
    walls = [w for w in rl.get("walls") or [] if w.get("start") and w.get("end")]
    if not walls:
        return None
    w = max(walls, key=lambda q: SC._dist(q["start"], q["end"]))
    return math.degrees(math.atan2(w["end"][1] - w["start"][1], w["end"][0] - w["start"][0])) % 180.0


LINE_SHIFT_WALLS = 12         # align: the longest walls of each side whose lines vote for a shift
LINE_SHIFT_TOP = 6            # ... the shifts with the most votes are tried


def _diagonal(tl: dict) -> float:
    """The diagonal of a level's truth walls (metres), at least ``LINE_SHIFT_MIN_CAP_M``."""
    pts = [q for w in TR.positives(tl.get("walls") or []) for q in (w.get("start"), w.get("end")) if q]
    if not pts:
        return LINE_SHIFT_MIN_CAP_M
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return max(LINE_SHIFT_MIN_CAP_M, math.hypot(max(xs) - min(xs), max(ys) - min(ys)))


LINE_SHIFT_MIN_CAP_M = 5.0    # 3 Dec 2026 (bench styles review, F1): a line-shift vote may reach the level's diagonal


def _line_shifts(tl: dict, rl: dict, rot: float) -> list[tuple]:
    """21 Nov 2026 (bench: four plans read right but scored 0, their min corners off by a parapet or a step): shifts that
    lay the reading's long wall lines on the truth's. Every pair of a truth wall and a read wall (after the turn) of
    the same direction (2 degrees) and thickness (5 cm) gives one line equation n . s = d (n the wall's normal, d the
    lines' offset); two equations of directions >= 30 degrees apart give a shift; the shifts are rounded to 2 cm and the
    ``LINE_SHIFT_TOP`` most voted returned as ``(dx, dy, rot)``."""
    def longest(ws):
        ws = [w for w in ws if w.get("start") and w.get("end") and SC._dist(w["start"], w["end"]) > 0.5]
        return sorted(ws, key=lambda w: -SC._dist(w["start"], w["end"]))[:LINE_SHIFT_WALLS]

    tt = longest(TR.positives(tl.get("walls") or []))
    rr = longest(_shift_level(rl, 0.0, 0.0, rot).get("walls") or [])
    cap = _diagonal(tl)            # 3 Dec 2026 (F1): was 5 m, which left a turned plan missing a facade misaligned
    eqs = []
    for t in tt:
        lt = SC._dist(t["start"], t["end"])
        ux, uy = (t["end"][0] - t["start"][0]) / lt, (t["end"][1] - t["start"][1]) / lt
        nx, ny = -uy, ux
        mt = ((t["start"][0] + t["end"][0]) / 2, (t["start"][1] + t["end"][1]) / 2)
        for r in rr:
            lr = SC._dist(r["start"], r["end"])
            vx, vy = (r["end"][0] - r["start"][0]) / lr, (r["end"][1] - r["start"][1]) / lr
            if abs(ux * vy - uy * vx) > math.sin(math.radians(2.0)):
                continue
            if abs(float(t.get("thickness") or 0) - float(r.get("thickness") or 0)) > SC.WALL_THICKNESS_M:
                continue
            mr = ((r["start"][0] + r["end"][0]) / 2, (r["start"][1] + r["end"][1]) / 2)
            eqs.append((nx, ny, nx * (mr[0] - mt[0]) + ny * (mr[1] - mt[1])))
    votes: collections.Counter = collections.Counter()
    for i, (ax, ay, ad) in enumerate(eqs):
        for bx, by, bd in eqs[i + 1:]:
            det = ax * by - ay * bx
            if abs(det) < math.sin(math.radians(30.0)):
                continue
            sx, sy = (ad * by - ay * bd) / det, (ax * bd - ad * bx) / det
            if math.hypot(sx, sy) <= cap:
                votes[(round(sx / 0.02) * 0.02, round(sy / 0.02) * 0.02)] += 1
    return [(sx, sy, rot) for (sx, sy), _n in votes.most_common(LINE_SHIFT_TOP)]


OPENING_VOTE_REACH_M = 1.5    # align (round G1): a truth and a read opening this near after a coarse move vote ...
OPENING_VOTE_BIN_M = 0.03     # ... for their offset, in bins this wide
OPENING_VOTE_WIDTH_M = 0.10   # ... when they are of one kind and their widths agree within this
OPENING_VOTE_MIN = 3          # a residual shift needs this many votes ...
OPENING_VOTE_SHARE = 0.3      # ... and this share of the level's read doors and windows


def _opening_shifts(tl: dict, rl: dict, base: tuple) -> list[tuple]:
    """Round G1 (X1, 30 Nov 2026; the bench's swiss-b1167 L2: the min-corner move left the reading 0.26 / 0.20 m off,
    12 elements matched where 119 match on the true frame; the line shifts reach only 5 m): the coarse move ``base``
    refined by the openings. After it, every truth door or window and read one of the same kind and width (within
    ``OPENING_VOTE_WIDTH_M``) within ``OPENING_VOTE_REACH_M`` vote for their offset; a bin holding
    ``OPENING_VOTE_MIN`` votes and ``OPENING_VOTE_SHARE`` of the read openings gives the residual (the mean offset of
    its votes): ``[(dx, dy, rot)]`` composed with ``base`` (``align`` still keeps the move matching most elements)."""
    moved = _shift_level(rl, *base)
    votes: dict = collections.defaultdict(list)
    n_read = 0
    for kind in ("doors", "windows"):
        tt = [t for t in TR.positives(tl.get(kind) or []) if t.get("center")]
        rr = [r for r in moved.get(kind) or [] if r.get("center")]
        n_read += len(rr)
        for t in tt:
            for r in rr:
                dx, dy = r["center"][0] - t["center"][0], r["center"][1] - t["center"][1]
                if math.hypot(dx, dy) > OPENING_VOTE_REACH_M:
                    continue
                if t.get("width") and r.get("width") and \
                        abs(float(t["width"]) - float(r["width"])) > OPENING_VOTE_WIDTH_M:
                    continue
                votes[(round(dx / OPENING_VOTE_BIN_M), round(dy / OPENING_VOTE_BIN_M))].append((dx, dy))
    need = max(OPENING_VOTE_MIN, OPENING_VOTE_SHARE * n_read)
    out = []
    for _key, vs in sorted(votes.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:LINE_SHIFT_TOP]:
        if len(vs) < need:
            break
        ex, ey = sum(v[0] for v in vs) / len(vs), sum(v[1] for v in vs) / len(vs)
        out.append((round(base[0] + ex, 3), round(base[1] + ey, 3), base[2]))
    return out


def _matches(tl: dict, rl: dict) -> int:
    return sum(len(SC.match_kind(k, TR.positives(tl.get(k) or []), rl.get(k) or []))
               for k in ("walls", "doors", "windows"))


XCORR_CELL_M = 0.2            # align (3 Dec 2026, F1): the wall cross-correlation's grid ...
XCORR_STEP_M = 0.1            # ... and the spacing of the points sampled along each wall's centre line


def _wall_points(rl: dict, walls_key: str = "walls") -> list:
    pts = []
    for w in rl.get(walls_key) or []:
        a, b = w.get("start"), w.get("end")
        if not a or not b:
            continue
        L = SC._dist(a, b)
        n = max(1, int(L / XCORR_STEP_M))
        pts += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
    return pts


def _xcorr_shifts(tl: dict, rl: dict, rot: float, top: int = 2) -> list[tuple]:
    """3 Dec 2026 (bench styles review, F1): the coarse moves that lay the reading's wall material on the truth's
    best, by a cross-correlation of the two wall-point grids (``XCORR_CELL_M``, a 3 x 3 blur), whatever the distance:
    the ``top`` peaks as ``(dx, dy, rot)``, refined by the caller (openings, matching)."""
    import numpy as np

    tp = _wall_points({"walls": TR.positives(tl.get("walls") or [])})
    rp = _wall_points(_shift_level(rl, 0.0, 0.0, rot))
    if len(tp) < 10 or len(rp) < 10:
        return []
    xs = [p[0] for p in tp + rp]
    ys = [p[1] for p in tp + rp]
    x0, y0 = min(xs), min(ys)
    nx = int((max(xs) - x0) / XCORR_CELL_M) + 3
    ny = int((max(ys) - y0) / XCORR_CELL_M) + 3
    shape = (2 * nx, 2 * ny)

    def grid(pts):
        g = np.zeros(shape)
        for x, y in pts:
            g[int((x - x0) / XCORR_CELL_M) + 1, int((y - y0) / XCORR_CELL_M) + 1] = 1.0
        return g
    a, b = grid(tp), grid(rp)
    a = sum(np.roll(np.roll(a, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1))   # blur: thickness, rounding
    c = np.fft.irfft2(np.fft.rfft2(a) * np.conj(np.fft.rfft2(b)), s=shape)
    out = []
    for idx in np.argsort(c, axis=None)[::-1][:top * 9]:
        i, j = np.unravel_index(idx, shape)
        ki = i - shape[0] if i > shape[0] // 2 else i
        kj = j - shape[1] if j > shape[1] // 2 else j
        m = (round(-ki * XCORR_CELL_M, 3), round(-kj * XCORR_CELL_M, 3), rot)
        if all(math.hypot(m[0] - q[0], m[1] - q[1]) > 2 * XCORR_CELL_M for q in out):
            out.append(m)
        if len(out) >= top:
            break
    return out


def exact_moves(truth: dict, building: Optional[dict], unusable: Optional[list] = None) -> dict:
    """3 Dec 2026 (bench styles review, F1): ``{level: (dx, dy, rot)}``, the move that lays a reading level on the
    truth frame known from the two drawing frames, where both are known: the reading's page transform
    (``documents[].pages[].transform_to_building``: building = M . page units + t) and the truth's plan origin (sheet
    metres = truth + ``origin_m``). The reader's own origin is mapped into the truth frame and its turn undone; its
    scale is never undone (a misread scale still costs), and its elements are compared where the reader put them on
    its own page (a misread element still costs). None for a level without both, or with a transform that is not six
    finite numbers of positive determinant (a mirrored or broken one: second review, S3)."""
    drawing = (truth or {}).get("drawing") or {}
    upm = float(drawing.get("units_per_metre") or 0.0)
    origin = {lid: pl.get("origin_m") for pl in drawing.get("plans") or [] for lid in pl.get("levels") or []}
    out = {}
    if upm <= 0 or not building:
        return out
    for doc in building.get("documents") or []:
        for pg in doc.get("pages") or []:
            lid, tr = pg.get("level_id"), pg.get("transform_to_building")
            if not lid or lid in out or lid not in origin or not origin[lid] or tr is None:
                continue
            if unusable is not None and lid not in unusable:
                unusable.append(lid)                 # third review: a transform that exists but cannot be used
            if not isinstance(tr, (list, tuple)) or len(tr) != 6:
                continue
            try:                                     # second review (S3): six finite numbers and det > 0, else none
                a, b, c, d, e, f = (float(v) for v in tr)
                ox, oy = float(origin[lid][0]), float(origin[lid][1])
            except (TypeError, ValueError, IndexError):
                continue
            if not all(math.isfinite(v) for v in (a, b, c, d, e, f, ox, oy)):
                continue
            det = a * e - b * d
            if not det > 1e-12:
                continue
            px, py = (-c * e + b * f) / det, (-a * f + d * c) / det          # the page point of the reader's origin
            tx, ty = px / upm - ox, py / upm - oy
            m = (round(-tx, 4), round(-ty, 4), round(-math.degrees(math.atan2(d, a)), 4))
            if all(math.isfinite(v) for v in m):
                out[lid] = m
                if unusable is not None and lid in unusable:
                    unusable.remove(lid)
    return out


STACK_TOL_M = 0.05            # a level whose exact move differs from the reference move by more is stacked off it
INCONSISTENT_MIN = 3          # the exact move is flagged when the vote matches this many more elements ...
INCONSISTENT_SHARE = 0.10     # ... and this share of the level's truth walls, doors and windows


def _same_move(a: tuple, b: tuple) -> bool:
    return math.hypot(a[0] - b[0], a[1] - b[1]) <= STACK_TOL_M and abs((a[2] - b[2] + 180.0) % 360.0 - 180.0) <= 0.5


def reference_move(moves: dict, order: list) -> Optional[str]:
    """Second and third review (S4, stack tie): the level whose move most levels share (within ``STACK_TOL_M`` and 0.5
    degrees); of equal counts the move nearest the truth frame (zero), then the earliest level in ``order``. None
    without moves, and when exactly two levels disagree (``levels_disagree``: neither is blamed)."""
    lids = [lid for lid in order if lid in moves]
    if not lids or levels_disagree(moves, order):
        return None
    return max(lids, key=lambda k: (sum(_same_move(moves[k], moves[j]) for j in lids),
                                    -round(math.hypot(moves[k][0], moves[k][1]), 3), -lids.index(k)))


def levels_disagree(moves: dict, order: list) -> list:
    """The two levels of a two-level reading whose exact moves differ (third review: no reference to blame one by)."""
    lids = [lid for lid in order if lid in moves]
    return lids if len(lids) == 2 and not _same_move(moves[lids[0]], moves[lids[1]]) else []


def align(truth: dict, read: dict, building: Optional[dict] = None) -> tuple[dict, dict]:
    """The reading with each level moved onto the truth frame, and the moves ``{level: {"shift_m", "rot_deg",
    "method"}}`` (only those over 5 cm or 0.5 degrees, or a level stacked off the first one).

    3 Dec 2026 (bench styles review, F1): where the reading's page transform and the truth's plan origin are both known
    (``exact_moves``), a level is laid by that exact move (``method`` ``exact``): the reader's own frame, so nothing
    the reader misplaced on its page is forgiven. A level whose exact move differs from the reference move (the one most
    levels share, ``reference_move``; second review S4) by more than ``STACK_TOL_M`` is stacked off it: its move is
    listed with ``stacked_off_m`` (the error class ``level stacked off the other levels``), as the per-level move always
    was (``frame offset``, now only for a level that itself moved). The vote is computed for an exactly laid level too:
    when it matches clearly more (``INCONSISTENT_MIN``, ``INCONSISTENT_SHARE``) the level is flagged
    ``exact_inconsistent`` (never moved by it). ``out["frames"]`` holds every level's method, move, stacking and turn
    (report only, never in a total). Elsewhere (``method`` ``vote``) the
    turn and shift that match most walls, doors and windows, from: none, the walls' min-corner difference after the
    turn (none, or the one that lays the reading's longest wall on the truth's longest wall direction), the line-shift
    votes up to the level's diagonal (was 5 m), the wall cross-correlation peaks, every other level's move (two
    passes; was only the first level's, to the levels after it), each refined by the openings. The reader's frame is
    the min corner of the reference level's outer walls; a missed parapet or a level registered elsewhere moves every
    element of it, which the per-element numbers should not count again (``frame offset`` is its own error class)."""
    out = dict(read, per_level=dict(read.get("per_level") or {}))
    raw = dict(read.get("per_level") or {})
    unusable: list = []
    exact = exact_moves(truth, building, unusable)
    t_levels = [lid for lid in (truth.get("per_level") or {}) if raw.get(lid)]
    ref_lid = reference_move(exact, t_levels)
    ref = exact[ref_lid] if ref_lid else None
    disagree = levels_disagree(exact, t_levels)
    chosen: dict = {}
    for _pass in range(2):
        for lid in t_levels:
            if lid in exact:
                chosen[lid] = (exact[lid], "exact")
                continue
            tl, rl = truth["per_level"][lid], raw[lid]
            others = [m for k, (m, _how) in chosen.items() if k != lid]
            chosen[lid] = (_vote_move(tl, rl, others), "vote")
        if not any(how == "vote" for _m, how in chosen.values()):
            break
    moves, frames = {}, {}
    for lid in t_levels:
        best, how = chosen[lid]
        tl, rl = truth["per_level"][lid], raw[lid]
        moved = math.hypot(best[0], best[1]) > 0.05 or abs(best[2]) > 0.5
        stacked = turned = inconsistent = None
        if how == "exact" and ref is not None and not _same_move(best, ref):
            stacked = round(math.hypot(best[0] - ref[0], best[1] - ref[1]), 3)
            dr = (best[2] - ref[2] + 180.0) % 360.0 - 180.0
            turned = round(dr, 3) if abs(dr) > 0.5 else None
        if how == "exact":                           # S3: the vote checks the exact move (never replaces it)
            others = [exact[k] for k in t_levels if k in exact and k != lid]
            vote = _vote_move(tl, rl, others)
            m_exact, m_vote = _matches(tl, _shift_level(rl, *best)), _matches(tl, _shift_level(rl, *vote))
            n = sum(len(TR.positives(tl.get(k) or [])) for k in ("walls", "doors", "windows"))
            if m_vote - m_exact >= max(INCONSISTENT_MIN, INCONSISTENT_SHARE * n):
                inconsistent = {"exact_matches": m_exact, "vote_matches": m_vote,
                                "vote_move": [round(vote[0], 3), round(vote[1], 3), round(vote[2], 3)]}
        frames[lid] = {"method": how, "move": [round(best[0], 3), round(best[1], 3), round(best[2], 3)],
                       "stacked_off_m": stacked, "turned_deg": turned, "exact_inconsistent": inconsistent}
        if how == "exact" or (moved and _matches(tl, _shift_level(rl, *best)) > _matches(tl, rl)):
            if moved or how == "exact":
                out["per_level"][lid] = _shift_level(rl, *best)
            if moved or stacked is not None or inconsistent:
                moves[lid] = {"shift_m": [round(best[0], 3), round(best[1], 3)], "rot_deg": round(best[2], 3),
                              "method": how, "moved": moved}
                if stacked is not None:
                    moves[lid]["stacked_off_m"] = stacked
                if inconsistent:
                    moves[lid]["exact_inconsistent"] = inconsistent
    out["frames"] = {"reference_level": ref_lid, "levels": frames, "levels_disagree": disagree,
                     "transform_unusable": [lid for lid in t_levels if lid in unusable]}
    return out, moves


def _vote_move(tl: dict, rl: dict, others: list) -> tuple:
    """The voted move of one level (``align``): the candidate that matches most, refined by the openings."""
    rots = [0.0]
    td, rd = _longest_dir(tl), _longest_dir(rl)
    if td is not None and rd is not None:
        d = (td - rd + 90.0) % 180.0 - 90.0
        if abs(d) > 0.5:
            rots.append(round(d, 3))
    cands = [(0.0, 0.0, 0.0)] + [tuple(m) for m in others]
    tm = _wall_min(tl)
    for rot in rots:
        rm = _wall_min(_shift_level(rl, 0.0, 0.0, rot))
        if tm and rm:
            cands.append((rm[0] - tm[0], rm[1] - tm[1], rot))
        elif rot:
            cands.append((0.0, 0.0, rot))
        lines = _line_shifts(tl, rl, rot)
        cands += lines
        for m in _xcorr_shifts(tl, rl, rot):        # a coarse peak (0.2 m grid) is only a base: a line shift near it
            if any(math.hypot(m[0] - q[0], m[1] - q[1]) <= 2 * XCORR_CELL_M for q in lines):   # is the precise move
                continue
            fine = _opening_shifts(tl, rl, m)       # ... else its openings refine it, else it enters as it is
            cands += fine or [m]
    rank = lambda m: (_matches(tl, _shift_level(rl, *m)), -abs(m[2]), -math.hypot(m[0], m[1]))  # noqa: E731
    best = max(cands, key=rank)
    # round G1 (X1): every coarse move refined by the openings; a refined move replaces the best coarse one only
    # when it matches strictly more elements (never a nudge for a tie)
    refined = [r for m in dict.fromkeys(cands) for r in _opening_shifts(tl, rl, m)]
    if refined:
        top = max(refined, key=rank)
        if rank(top)[0] > rank(best)[0]:
            best = top
    return best


COVER_ANGLE_DEG = 3.0         # wall coverage: a wall covers another within this angle ...


def covered_length(a: dict, others: list) -> float:
    """The length of wall ``a``'s centre line that walls of ``others`` cover: the union of their spans along ``a``'s axis,
    each from a wall within ``COVER_ANGLE_DEG`` of ``a``, its centre line within ``score.WALL_LATERAL_M`` of ``a``'s
    over the shared span and its thickness within ``score.WALL_THICKNESS_M`` (the same solid on the same line)."""
    la = SC._dist(a["start"], a["end"])
    if la < 1e-6:
        return 0.0
    ox, oy = float(a["start"][0]), float(a["start"][1])
    ux, uy = (float(a["end"][0]) - ox) / la, (float(a["end"][1]) - oy) / la
    ta = a.get("thickness")
    spans = []
    for b in others:
        tb = b.get("thickness")
        if ta is not None and tb is not None and abs(float(ta) - float(tb)) > SC.WALL_THICKNESS_M:
            continue
        lb = SC._dist(b["start"], b["end"])
        if lb < 1e-6:
            continue
        cross = abs(((float(b["end"][0]) - float(b["start"][0])) * uy - (float(b["end"][1]) - float(b["start"][1])) * ux)
                    / lb)
        if cross > math.sin(math.radians(COVER_ANGLE_DEG)):
            continue
        pts = []
        for p in (b["start"], b["end"]):
            dx, dy = float(p[0]) - ox, float(p[1]) - oy
            pts.append((dx * ux + dy * uy, dx * uy - dy * ux))
        (s0, d0), (s1, d1) = sorted(pts)
        lo, hi = max(0.0, s0), min(la, s1)
        if hi - lo <= 1e-6:
            continue
        at = (lambda s: d0 + (d1 - d0) * (s - s0) / (s1 - s0)) if s1 - s0 > 1e-9 else (lambda s: d0)
        if max(abs(at(lo)), abs(at(hi))) > SC.WALL_LATERAL_M:
            continue
        spans.append((lo, hi))
    total, end = 0.0, -1.0
    for lo, hi in sorted(spans):
        if hi <= end:
            continue
        total += hi - max(lo, end)
        end = hi
    return total


def wall_coverage(truth: dict, read: dict) -> dict:
    """The length-weighted wall score (21 Nov 2026, next to the one-to-one ``match_walls``): pieces of one drawn wall
    that build the same solid on the same line count as that wall. ``truth_m``: the truth's wall length, ``covered_m``:
    of it covered by read walls; ``read_m``: the read wall length, ``on_truth_m``: of it on truth walls (``covered_length``
    both ways)."""
    out = {"truth_m": 0.0, "covered_m": 0.0, "read_m": 0.0, "on_truth_m": 0.0}
    for lid, tl in (truth.get("per_level") or {}).items():
        tt = [w for w in TR.positives(tl.get("walls") or []) if w.get("start") and w.get("end")]
        rr = [w for w in ((read.get("per_level") or {}).get(lid) or {}).get("walls") or []
              if w.get("start") and w.get("end")]
        for t in tt:
            out["truth_m"] += SC._dist(t["start"], t["end"])
            out["covered_m"] += covered_length(t, rr)
        for r in rr:
            out["read_m"] += SC._dist(r["start"], r["end"])
            out["on_truth_m"] += covered_length(r, tt)
    return {k: round(v, 3) for k, v in out.items()}


def _coverage_stats(c: dict) -> dict:
    rec = c["covered_m"] / c["truth_m"] if c["truth_m"] else 0.0
    prec = c["on_truth_m"] / c["read_m"] if c["read_m"] else 0.0
    return {**{k: round(v, 1) for k, v in c.items()}, "recall": round(rec, 4), "precision": round(prec, 4),
            "f1": round(2 * rec * prec / (rec + prec), 4) if rec + prec else 0.0}


def truth_elements(truth: dict) -> int:
    """``N`` of ``bench_total``: the building's truth elements over every element kind (``TR.ELEMENT_TYPES``) and truth
    level (positives only; pure)."""
    return sum(len(TR.positives((((truth.get("per_level") or {}).get(lv["id"]) or {}).get(kind)) or []))
               for lv in truth.get("levels") or [] for kind in TR.ELEMENT_TYPES)


def bench_total(per_type: dict, n_truth: int) -> float:
    """The bench's weighted project total on 0-100 (round G2, G2-1; the module docstring): ``score.total`` with a kind
    the truth holds none of entered with F1 0 at the weight ``w x r / (r + 2 n_truth)`` (``r`` its elements read)
    instead of ``w``; such a kind's stats get an ``empty_kind`` record. Pure apart from that record."""
    num = den = 0.0
    for kind, w in SC.WEIGHTS.items():
        st = per_type.get(kind)
        if not st or (not st.get("truth") and not st.get("read")):
            continue
        if st.get("truth"):
            num += w * float(st["f1"])
            den += w
            continue
        r = int(st["read"])
        share = r / (r + 2.0 * max(int(n_truth), 0))
        st["empty_kind"] = {"false_reads": r, "truth_elements": int(n_truth), "weight_share": round(share, 4)}
        den += w * share
    return round(100.0 * num / den, 2) if den else 0.0


def score_one(project_dir: Path, read_dir: Path) -> dict:
    """The numbers of one reading against its truth: ``reading_check.score.match`` per kind after ``align`` (the
    unaligned total kept), the room types, the errors."""
    name = Path(project_dir).name
    path = Path(project_dir) / "truth" / "reading_truth.json"
    truth = TR.synthetic_truth(name, path)
    meta = json.loads(path.read_text(encoding="utf-8"))          # the dataset and style fields synthetic_truth drops
    truth["dataset"], truth["style"] = meta.get("dataset") or {}, meta.get("style") or {}
    truth["drawing"] = meta.get("drawing") or {}
    b = json.loads((Path(read_dir) / "building.json").read_text(encoding="utf-8"))
    raw = TR.extract(b, project=name)
    read, shifts = align(truth, raw, b)
    res = SC.match(truth, read, b)
    n_truth = truth_elements(truth)
    # G2 review: every bench total uses the bench's empty-kind weight (``bench_total``): the unaligned one and the
    # gate's one (the score's wall matching) too; ``score.total`` itself (the gated synthetic score) is not changed
    unaligned = SC.match(truth, raw, b)
    res["total_unaligned"] = bench_total({k: unaligned[k] for k in SC.WEIGHTS if isinstance(unaligned.get(k), dict)},
                                         n_truth)
    # 23 Nov 2026: walls by the bench's fair scoring (``wall_verdicts``), the total with them; the gate's numbers kept
    material = truth_material(Path(project_dir), truth)
    res["walls_gate"] = res["walls"]
    res["total_gate"] = bench_total({k: res[k] for k in SC.WEIGHTS if isinstance(res.get(k), dict)}, n_truth)
    res["walls"], verdicts = bench_wall_stats(truth, read, material)
    res["walls"]["skipped"] = {"truth": sum(len(v["truth_skip"]) for v in verdicts.values()),
                               "read": sum(len(v["read_skip"]) for v in verdicts.values())}
    res["total"] = bench_total({k: res[k] for k in SC.WEIGHTS if isinstance(res.get(k), dict)}, n_truth)
    res["scorer"] = "bench_s3"                   # round G2 (G2-1): the empty-kind weight (``bench_total``)
    res["truth_elements"] = n_truth
    res["frame_moves"] = shifts
    res["walls_coverage"] = wall_coverage(truth, read)
    res["bench_class"] = (truth.get("dataset") or {}).get("bench_class") or "orthogonal"
    typed = right = 0
    for lid, (tt, rr, m) in _pairs_by_level(truth, read, "rooms").items():
        for i, j in m:
            typed += 1
            right += (tt[i].get("room_type") or "other") == (rr[j].get("room_type") or "other")
    res["room_types"] = {"matched": typed, "right": right, "share": round(right / typed, 4) if typed else None}
    n_walls = sum(len(lv.get("walls") or []) for lv in (read.get("per_level") or {}).values())
    if not n_walls:
        st = truth.get("style") or {}
        res["errors"] = [{"class": "floor not read: drawing scale not found or misread", "kind": "levels",
                          "level": lv["id"], "project": name,
                          "example": f"unit {st.get('unit')}, $INSUNITS {st.get('insunits')}, dimensions "
                                     f"{'as DIMENSION entities' if st.get('dims_as_entities') else 'exploded'}"}
                         for lv in truth.get("levels") or []]
        res["nothing_read"] = True
    else:
        res["errors"] = errors(name, truth, read, material, verdicts) + [
            {"class": "frame offset (a level read in another origin or turned)", "kind": "levels", "level": lid,
             "project": name, "example": f"shift {s['shift_m']} m, turn {s['rot_deg']} deg"}
            for lid, s in shifts.items() if s.get("moved", True)] + [
            {"class": "level stacked off the other levels (a misplaced level)", "kind": "levels", "level": lid,
             "project": name, "example": f"{s['stacked_off_m']} m off the move most levels share"}
            for lid, s in shifts.items() if s.get("stacked_off_m") is not None] + [
            {"class": "exact move inconsistent (the vote matches clearly more)", "kind": "levels", "level": lid,
             "project": name, "example": f"exact {s['exact_inconsistent']['exact_matches']} vs vote "
                                         f"{s['exact_inconsistent']['vote_matches']} matched"}
            for lid, s in shifts.items() if s.get("exact_inconsistent")] + [
            {"class": "page transform unusable (a level's page transform exists but cannot be used)", "kind": "levels",
             "level": lid, "project": name, "example": "laid by the vote"}
            for lid in (read.get("frames") or {}).get("transform_unusable") or []] + [
            {"class": "levels disagree (two levels whose frames differ)", "kind": "levels", "level": lid,
             "project": name, "example": "neither level blamed"}
            for lid in (read.get("frames") or {}).get("levels_disagree") or []]
    for e in res["errors"]:
        e["bench_class"] = res["bench_class"]
    res["status"] = (b.get("project") or {}).get("status") or b.get("status")
    res["drawn"] = drawn_measure(truth, read, b, material, res)
    res["storeys"] = storeys_record(b, truth)
    res["building_id"] = (truth.get("dataset") or {}).get("building_id")
    res["frames"] = frames_record(truth, raw, read.get("frames"))      # report only, never in a total
    res["scorer_identity"] = scorer_identity()
    rid = Path(read_dir) / READER_IDENTITY_FILE
    try:
        res["reader_identity"] = json.loads(rid.read_text(encoding="utf-8")) if rid.is_file() else None
    except (OSError, ValueError):
        res["reader_identity"] = None
    return res


ELEVATION_TOL_M = 0.05        # a read level whose elevation is further from its truth level's is off (report only)


def frames_record(truth: dict, raw: dict, frames: Optional[dict]) -> dict:
    """Second review (S1, S2, S7; report only, a later decision of the user whether any of it enters a total): how each
    level was laid (by the exact move or the vote), the levels stacked off or turned against the reference move, the
    levels whose exact move the vote contradicts, and the levels read at an elevation off the truth's (levels are
    matched by id; ``ELEVATION_TOL_M``)."""
    lv = (frames or {}).get("levels") or {}
    out = {"levels": len(lv), "exact": sum(1 for f in lv.values() if f["method"] == "exact"),
           "vote": sum(1 for f in lv.values() if f["method"] == "vote"),
           "stacked_off": sorted(k for k, f in lv.items() if f.get("stacked_off_m") is not None),
           "turned": sorted(k for k, f in lv.items() if f.get("turned_deg") is not None),
           "exact_inconsistent": sorted(k for k, f in lv.items() if f.get("exact_inconsistent")),
           "reference_level": (frames or {}).get("reference_level"), "elevation_off": [], "elevation_checked": 0,
           "levels_disagree": list((frames or {}).get("levels_disagree") or []),
           "transform_unusable": list((frames or {}).get("transform_unusable") or [])}
    t_el = {l["id"]: l.get("elevation") for l in truth.get("levels") or []}
    for l in raw.get("levels") or []:
        te, re_ = t_el.get(l.get("id")), l.get("elevation")
        if te is None or re_ is None:
            continue
        try:
            d = float(re_) - float(te)
        except (TypeError, ValueError):
            continue
        out["elevation_checked"] += 1
        if abs(d) > ELEVATION_TOL_M:
            out["elevation_off"].append({"level": l["id"], "read": float(re_), "truth": float(te)})
    return out


SCORER_FILES = ("datasets/bench.py", "reading_check/score.py", "reading_check/truth.py", "textfold.py",
                "ingest/room_names.py", "building.py", "ingest/completion.py")   # every wenart module scoring imports


def code_identity(pkg: Path, files: tuple = SCORER_FILES) -> dict:
    """The identity of the ``wenart`` package folder ``pkg`` (third review): the sha256 of ``files`` (the scorer's
    sources) and of every ``.py`` under ``pkg`` (``tree_sha256``: the reader's code too), the folder, the git commit
    (None when the files are not tracked there: an untracked copy inside another repository), whether the files or the
    tree differ from it, and the ezdxf, shapely and Python versions."""
    import hashlib
    import platform

    pkg = Path(pkg).resolve()
    sums = {f: hashlib.sha256((pkg / f).read_bytes()).hexdigest() for f in files if (pkg / f).is_file()}
    combined = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(sums.items())).encode()).hexdigest()
    tree = hashlib.sha256()
    for q in sorted(pkg.rglob("*.py")):
        if "__pycache__" in q.parts:
            continue
        tree.update(str(q.relative_to(pkg)).encode() + b"\0" + hashlib.sha256(q.read_bytes()).digest())
    commit = dirty = tree_dirty = None
    try:
        got = subprocess.run(["git", "-C", str(pkg), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        tracked = subprocess.run(["git", "-C", str(pkg), "ls-files", "--error-unmatch", "--"] +
                                 [str(pkg / f) for f in sums], capture_output=True, timeout=10)
        if got.returncode == 0 and tracked.returncode == 0:
            commit = got.stdout.strip()
            dirty = subprocess.run(["git", "-C", str(pkg), "diff", "--quiet", "HEAD", "--"] +
                                   [str(pkg / f) for f in sums], capture_output=True, timeout=10).returncode != 0
            tree_dirty = subprocess.run(["git", "-C", str(pkg), "diff", "--quiet", "HEAD", "--", str(pkg)],
                                        capture_output=True, timeout=10).returncode != 0
        elif got.returncode == 0:
            dirty = tree_dirty = True                # inside a repository that does not track these files
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        import ezdxf
        import shapely
        versions = {"ezdxf": ezdxf.__version__, "shapely": shapely.__version__, "python": platform.python_version()}
    except ImportError:
        versions = {"python": platform.python_version()}
    return {"sha256": combined[:16], "files": {k: v[:16] for k, v in sums.items()},
            "tree_sha256": tree.hexdigest()[:16], "code_dir": str(pkg.parent), "commit": commit,
            "files_differ_from_commit": dirty, "tree_differs_from_commit": tree_dirty, "versions": versions}


try:                                                 # once, at import, from the sources this process loaded
    _IDENTITY: dict = code_identity(Path(__file__).resolve().parents[1])
except OSError:
    _IDENTITY = {"sha256": "unknown"}


def scorer_identity() -> dict:
    """Second and third review (the cwd trap: ``python -m`` imports the current folder's code before ``PYTHONPATH``):
    the code that scored, stamped in every ``bench_score.json``: ``code_identity`` of the loaded package, computed once
    at import (a file edited later never changes it)."""
    return dict(_IDENTITY)


READER_IDENTITY_FILE = "reader_identity.json"


def drawn_measure(truth: dict, read: dict, building: dict, material: dict, res: dict) -> dict:
    """The drawn-levels measure of one reading (the module docstring): the per-kind numbers and the total with the
    levels of the type-default guess (``guessed_storeys``) whose ids are no truth level left out of the (aligned)
    reading, scored as
    the all-in numbers are (``score.match``, the bench's walls). ``left_out_levels``: the reading levels left out.
    G1 review (1 Dec 2026, item 0a: a drawn floor the reader missed was hidden when the guess built a copy with its
    id): a truth level is never left out; a guessed reading level whose id is a truth level stays in both and is listed
    in ``guessed_truth_levels``; ``left_out_truth_levels`` is always empty (kept for the report)."""
    guessed = guessed_storeys(building)
    t_ids = {lv["id"] for lv in truth.get("levels") or []}
    drop = [lid for lid in guessed if lid not in t_ids]
    if drop:
        r2 = drop_levels(read, drop)
        d = SC.match(truth, r2, building)
        d["walls"] = bench_wall_stats(truth, r2, material)[0]
        d["total"] = bench_total({k: d[k] for k in SC.WEIGHTS if isinstance(d.get(k), dict)}, truth_elements(truth))
    else:
        d = res
    out = {k: d[k] for k in (*KINDS, "openings") if isinstance(d.get(k), dict)}
    out["total"] = d["total"]
    out["left_out_levels"] = drop
    out["guessed_truth_levels"] = [lid for lid in guessed if lid in t_ids]
    out["left_out_truth_levels"] = []
    return out


def score_safe(project_dir: Path, read_dir: Path) -> dict:
    """``score_one``, or a scorer error recorded for the project (``scorer_error``) instead of a crash of the run or
    the rescore (second review, S3); the stamp of the code that tried."""
    try:
        return score_one(project_dir, read_dir)
    except Exception as exc:                         # noqa: BLE001 - one project never stops a run or a rescore
        return {"error": f"scorer error: {type(exc).__name__}: {str(exc)[-300:]}", "scorer_error": True,
                "scorer_identity": scorer_identity()}


def _reader_env() -> dict:
    """The reader subprocess's environment: this code's folder first on ``PYTHONPATH`` (with ``-P`` the cwd is never
    on the path)."""
    import os
    env = dict(os.environ)
    code = str(Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = code + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PYTHONSAFEPATH"] = "1"
    return env


def run(bench_dir: Path, work: Path, timeout: int = 900, only: Optional[list] = None) -> None:
    work.mkdir(parents=True, exist_ok=True)
    projects = sorted(p for p in Path(bench_dir).iterdir() if (p / "truth" / "reading_truth.json").is_file())
    for p in projects:
        if only and p.name not in only:
            continue
        out = work / p.name
        if (out / "bench_score.json").is_file():
            continue
        t0 = time.time()
        try:                                         # third review: the reader runs this process's code, never the cwd's
            subprocess.run([sys.executable, "-P", "-m", "wenart.datasets.bench", "read", str(p), str(out)], check=True,
                           timeout=timeout, capture_output=True, env=_reader_env())
        except (subprocess.SubprocessError, OSError, ValueError, KeyError) as exc:
            out.mkdir(parents=True, exist_ok=True)
            res = {"error": f"{type(exc).__name__}: {str(exc)[-300:]}", "scorer_identity": scorer_identity()}
        else:
            res = score_safe(p, out)
        res["seconds"] = round(time.time() - t0, 1)
        for sub in ("debug", "sheets_debug"):
            shutil.rmtree(out / sub, ignore_errors=True)
        (out / "bench_score.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{p.name}: {res.get('total', res.get('error'))} ({res['seconds']} s)", flush=True)


# --- the report -------------------------------------------------------------------------------------------------------

def measured(res: dict, measure: str = "all") -> dict:
    """The per-kind numbers and the total of one project's score in a measure (``MEASURES``): the all-in numbers, or
    the drawn-levels ones (``res["drawn"]``; a score written before round G1 has none: its all-in numbers)."""
    if measure == "drawn" and isinstance(res.get("drawn"), dict):
        return res["drawn"]
    return res


def aggregate(results: dict, measure: str = "all") -> dict:
    sums = {k: [0, 0, 0] for k in KINDS}
    types = [0, 0]
    cover = {"truth_m": 0.0, "covered_m": 0.0, "read_m": 0.0, "on_truth_m": 0.0}
    totals, errs, failed = [], collections.Counter(), []
    examples: dict = {}
    frames = collections.Counter()
    idents: collections.Counter = collections.Counter()
    for name, res in sorted(results.items()):
        ident = (res.get("scorer_identity") or {}).get("sha256") or "unstamped"
        idents[ident] += 1
        if "error" in res:
            failed.append({"project": name, "error": res["error"]})
            continue
        fr = res.get("frames") or {}                  # second review (S1, S2, S7): report only, never in a total
        for k in ("levels", "exact", "vote", "elevation_checked"):
            frames[k] += int(fr.get(k) or 0)
        for k in ("stacked_off", "turned", "exact_inconsistent", "elevation_off", "levels_disagree",
                  "transform_unusable"):
            frames[k] += len(fr.get(k) or [])
        m = measured(res, measure)
        left_out = set(m.get("left_out_levels") or []) if measure == "drawn" else set()
        totals.append(m["total"])
        for k in KINDS:
            st = m.get(k) or {}
            sums[k][0] += st.get("truth", 0)
            sums[k][1] += st.get("read", 0)
            sums[k][2] += st.get("matched", 0)
        types[0] += res["room_types"]["matched"]
        types[1] += res["room_types"]["right"]
        for k, v in (res.get("walls_coverage") or {}).items():
            cover[k] += v
        for e in res.get("errors") or []:
            if e.get("level") in left_out:
                continue
            errs[e["class"]] += 1
            if e["class"] not in examples or (examples[e["class"]].get("bench_class") == "angled"
                                              and e.get("bench_class") != "angled"):
                examples[e["class"]] = e              # an orthogonal example where the class has one
    per_kind = {k: SC._stats(nt, nr, nm) for k, (nt, nr, nm) in sums.items()}
    per_kind["room_types"] = {"matched": types[0], "right": types[1],
                              "share": round(types[1] / types[0], 4) if types[0] else None}
    per_kind["walls_coverage"] = _coverage_stats(cover)
    return {"projects": len(results), "scored": len(totals), "failed": failed, "measure": measure,
            "floors": sums["levels"][0], "mean_total": round(sum(totals) / len(totals), 2) if totals else None,
            "per_kind": per_kind, "frames": dict(frames), "scorer_identities": dict(idents),
            "error_classes": [{"class": c, "count": n, "example": examples[c]} for c, n in errs.most_common()]}


def storey_check(results: dict, floors: dict) -> dict:
    """The storey-count check (round G1): the count the type-default guess chose against the building's floor count in
    the dataset (``floors``: ``building_floors.json``'s ``buildings``), next to what keeping only the drawn floors would
    count; and every reading's storey count (the chosen count, else the storeys built) against the dataset."""
    def summary(rows: list, key: str) -> dict:
        errs_ = [r[key] - r["dataset_floors"] for r in rows]
        n = len(errs_)
        return {"n": n, "exact": sum(1 for e in errs_ if e == 0), "within_1": sum(1 for e in errs_ if abs(e) <= 1),
                "mean_abs_error": round(sum(abs(e) for e in errs_) / n, 2) if n else None,
                "mean_error": round(sum(errs_) / n, 2) if n else None}

    guessed, every = [], []
    for name, res in sorted(results.items()):
        st = res.get("storeys")
        bid = str(res.get("building_id") or "")
        ds = (floors.get(bid) or {}).get("floors")
        if not st or ds is None:
            continue
        count = st.get("count") or st.get("built")
        every.append({"project": name, "count": count, "dataset_floors": ds, "truth_levels": st.get("truth_levels")})
        if st.get("rule") == "type_default" and st.get("guessed_levels"):
            guessed.append({"project": name, "guessed": st.get("count"), "drawn": st.get("drawn"),
                            "truth_levels": st.get("truth_levels"), "dataset_floors": ds})
    return {"guessed": guessed, "guessed_summary": summary(guessed, "guessed"),
            "drawn_only_summary": summary(guessed, "drawn"), "every_summary": summary(every, "count"),
            "with_floors": len(every)}


def _measure_block(results: dict, measure: str) -> dict:
    """``aggregate`` of one measure over every project, where the scale was read, and per bench class."""
    agg = aggregate(results, measure)
    ok = {n: r for n, r in results.items() if "error" not in r and not r.get("nothing_read")}
    read = aggregate(ok, measure)
    agg["scale_read"] = {k: read[k] for k in ("projects", "floors", "mean_total", "per_kind")}
    classes = {c: aggregate({n: r for n, r in ok.items() if (r.get("bench_class") or "orthogonal") == c}, measure)
               for c in ("orthogonal", "angled")}
    agg["classes_scale_read"] = {c: {k: a[k] for k in ("projects", "floors", "mean_total", "per_kind")}
                                 for c, a in classes.items()}
    return agg


def _kind_table(blk: dict) -> list[str]:
    read, co, ca = blk["scale_read"], blk["classes_scale_read"]["orthogonal"], blk["classes_scale_read"]["angled"]
    lines = ["| kind | truth | read | matched | recall | precision | F1 all | F1 scale read | F1 orthogonal | "
             "F1 angled |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k in KINDS:
        s, s2 = blk["per_kind"][k], read["per_kind"][k]
        lines.append(f"| {k} | {s['truth']} | {s['read']} | {s['matched']} | {s['recall']:.3f} | "
                     f"{s['precision']:.3f} | {s['f1']:.3f} | {s2['f1']:.3f} | {co['per_kind'][k]['f1']:.3f} | "
                     f"{ca['per_kind'][k]['f1']:.3f} |")
    wc, wc2 = blk["per_kind"]["walls_coverage"], read["per_kind"]["walls_coverage"]
    lines.append(f"| walls, length-weighted (m) | {wc['truth_m']:.0f} | {wc['read_m']:.0f} | {wc['covered_m']:.0f} | "
                 f"{wc['recall']:.3f} | {wc['precision']:.3f} | {wc['f1']:.3f} | {wc2['f1']:.3f} | "
                 f"{co['per_kind']['walls_coverage']['f1']:.3f} | {ca['per_kind']['walls_coverage']['f1']:.3f} |")
    rt, rt2 = blk["per_kind"]["room_types"], read["per_kind"]["room_types"]
    lines.append(f"| room types (of matched rooms) | {rt['matched']} | | {rt['right']} | | | {rt['share']} | "
                 f"{rt2['share']} | {co['per_kind']['room_types']['share']} | {ca['per_kind']['room_types']['share']} |")
    return lines


def _f1(res: dict, measure: str, k: str) -> Optional[float]:
    st = measured(res, measure).get(k)
    return st.get("f1") if isinstance(st, dict) and (st.get("truth") or st.get("read")) else None


def _pair(a, b, fmt="{:.3f}") -> str:
    if a is None and b is None:
        return "-"
    fa = fmt.format(a) if a is not None else "-"
    return fa if a == b else f"{fa} / {fmt.format(b) if b is not None else '-'}"


def _frames_line(agg: dict) -> str:
    """Second review (S1, S2, S7): how the levels were laid, next to the totals; report only (whether stacking and
    elevation should enter the gated total is an open decision of the user)."""
    f = agg.get("frames") or {}
    return (f"Frames (report only, in no total): {f.get('levels', 0)} levels, {f.get('exact', 0)} laid by the exact move "
            f"from the drawing frames, {f.get('vote', 0)} by the vote; {f.get('stacked_off', 0)} stacked off the move "
            f"most levels share, {f.get('turned', 0)} turned against it, {f.get('levels_disagree', 0)} in two-level "
            f"readings whose levels disagree, {f.get('exact_inconsistent', 0)} whose exact move the vote contradicts, "
            f"{f.get('transform_unusable', 0)} whose page transform exists but cannot be used; "
            f"{f.get('elevation_off', 0)} of {f.get('elevation_checked', 0)} levels read at an elevation more than "
            f"{ELEVATION_TOL_M:g} m off the truth's.")


def _identity_line(results: dict) -> str:
    """The code that scored (``scorer_identity``), by its hash, over the scored results (a failure is stamped but never
    counted); a warning when a scored result is unstamped or was scored by other code than this, and when a reading was
    made by other code than the code that scored it (``reader_identity``: the whole package's ``tree_sha256``)."""
    seen: dict = {}
    other = unstamped = reader_diff = 0
    for res in results.values():
        if "error" in res:
            continue
        idt = res.get("scorer_identity") or {}
        key = idt.get("sha256") or "unstamped"
        unstamped += key == "unstamped"
        other += key not in ("unstamped", _IDENTITY.get("sha256"))
        rid = res.get("reader_identity") or {}
        reader_diff += bool(rid) and rid.get("tree_sha256") != idt.get("tree_sha256")
        seen.setdefault(key, {"n": 0, "commit": idt.get("commit"), "dirty": idt.get("files_differ_from_commit"),
                              "dir": idt.get("code_dir")})["n"] += 1
    parts = [f"{k} ({v['n']} projects; commit {str(v['commit'])[:8] if v['commit'] else '-'}"
             f"{', files changed since' if v['dirty'] else ''}; {v['dir'] or '-'})" for k, v in sorted(seen.items())]
    warn = []
    if unstamped:
        warn.append(f"{unstamped} scored results unstamped")
    if other:
        warn.append(f"{other} scored by other code than this ({_IDENTITY.get('sha256')})")
    if reader_diff:
        warn.append(f"{reader_diff} read by other code than the code that scored them")
    return "Scored by: " + ("; ".join(parts) or "-") + "." + (" WARNING: " + "; ".join(warn) + "." if warn else "")


def report(bench_dir: Path, work: Path, out_stem: Path) -> dict:
    results = {}
    for p in sorted(Path(work).iterdir()):
        f = p / "bench_score.json"
        if f.is_file():
            results[p.name] = json.loads(f.read_text(encoding="utf-8"))
    for name, res in results.items():                 # the building id of a score written before round G1
        if "error" not in res and not res.get("building_id"):
            t = Path(bench_dir) / name / "truth" / "reading_truth.json"
            if t.is_file():
                res["building_id"] = (json.loads(t.read_text(encoding="utf-8")).get("dataset") or {}).get("building_id")
    agg = _measure_block(results, "all")
    drawn = _measure_block(results, "drawn")
    read = agg["scale_read"]
    agg["drawn_levels"] = {k: drawn[k] for k in ("mean_total", "per_kind", "scale_read", "classes_scale_read",
                                                 "error_classes")}
    # G1 review (item 0a): the guessed copies over a drawn truth floor (kept in both measures) and the truth levels left
    # out (none by construction), per project
    for key in ("guessed_truth_levels", "left_out_truth_levels"):
        agg["drawn_levels"][key] = {n: measured(r, "drawn").get(key) for n, r in sorted(results.items())
                                    if "error" not in r and measured(r, "drawn").get(key)}
    agg["classes_all"] = {c: sum(1 for r in results.values() if (r.get("bench_class") or "orthogonal") == c)
                          for c in ("orthogonal", "angled")}
    agg["per_project"] = {n: (r.get("total") if "error" not in r else None) for n, r in results.items()}
    agg["per_project_drawn"] = {n: (measured(r, "drawn").get("total") if "error" not in r else None)
                                for n, r in results.items()}
    agg["per_project_kinds"] = {n: {k: {m: _f1(r, m, k) for m in MEASURES} for k in KINDS}
                                for n, r in results.items() if "error" not in r}
    ff = Path(bench_dir) / FLOORS_FILE
    floors = (json.loads(ff.read_text(encoding="utf-8")).get("buildings") or {}) if ff.is_file() else {}
    agg["storeys"] = storey_check(results, floors)
    agg["storeys"]["floors_file"] = FLOORS_FILE if ff.is_file() else None
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    out_stem.with_suffix(".json").write_text(json.dumps(agg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    co, ca = agg["classes_scale_read"]["orthogonal"], agg["classes_scale_read"]["angled"]
    dco, dca = drawn["classes_scale_read"]["orthogonal"], drawn["classes_scale_read"]["angled"]
    left = {n: measured(r, "drawn").get("left_out_levels") for n, r in results.items()
            if "error" not in r and measured(r, "drawn").get("left_out_levels")}
    lines = ["# Dataset bench: Swiss Dwellings in a Turkish drafting style", "",
             f"{agg['projects']} projects ({agg['classes_all']['orthogonal']} orthogonal, {agg['classes_all']['angled']} "
             f"with angled walls), {agg['floors']} floors, {agg['scored']} scored, {len(agg['failed'])} failed. Mean "
             f"project total {agg['mean_total']} (all); where the drawing scale was read: {read['mean_total']} "
             f"({read['projects']} projects, {read['floors']} floors), orthogonal {co['mean_total']} ({co['projects']} "
             f"projects), angled {ca['mean_total']} ({ca['projects']} projects).", "",
             f"Two measures (round G1): **all-in** (every level the reading builds) and **drawn levels** (the "
             f"{sum(len(v) for v in left.values())} levels of {len(left)} projects built only as copies by the storey "
             f"count's type-default guess left out, with every element on them). Mean project total: all-in "
             f"{agg['mean_total']}, drawn levels {drawn['mean_total']}; where the scale was read {read['mean_total']} / "
             f"{drawn['scale_read']['mean_total']}; orthogonal {co['mean_total']} / {dco['mean_total']}; angled "
             f"{ca['mean_total']} / {dca['mean_total']}. Truth levels left out: "
             f"{sum(len(v) for v in agg['drawn_levels']['left_out_truth_levels'].values())} (never); guessed copies "
             f"over a drawn truth floor, kept in both measures: "
             f"{sum(len(v) for v in agg['drawn_levels']['guessed_truth_levels'].values())}"
             + ("" if not agg["drawn_levels"]["guessed_truth_levels"] else
                " (" + ", ".join(f"{n} {'/'.join(v)}" for n, v in agg["drawn_levels"]["guessed_truth_levels"].items())
                + ")") + ".", "",
             _frames_line(agg), "", _identity_line(results), "",
             "| kind | F1 all-in | F1 drawn levels | difference | F1 scale read (all-in / drawn) | read all-in | "
             "read drawn |", "|---|---|---|---|---|---|---|"]
    for k in KINDS:
        a, d = agg["per_kind"][k], drawn["per_kind"][k]
        lines.append(f"| {k} | {a['f1']:.3f} | {d['f1']:.3f} | {d['f1'] - a['f1']:+.3f} | "
                     f"{read['per_kind'][k]['f1']:.3f} / {drawn['scale_read']['per_kind'][k]['f1']:.3f} | {a['read']} | "
                     f"{d['read']} |")
    lines += ["", "### All-in", ""] + _kind_table(agg) + ["", "### Drawn levels", ""] + _kind_table(drawn)
    lines += ["", "The class columns count the projects whose drawing scale was read (a floor not read says "
              "nothing about walls at an angle). Walls are scored twice: one to one (the bench's own "
              "`bench_match_walls` and `wall_verdicts` since 23 Nov 2026: the longest overlap first, a match covers "
              "30 % of the truth wall, a thickness misread is one error, a block on the drawing's wall material and "
              "a wall inside two overlapping truth walls are not counted; a drawn wall read in pieces counts one "
              "piece) and length-weighted (`wall_coverage`: the length of the truth's walls that read walls of the "
              "same thickness cover on their line, and of the read walls on truth walls; pieces that build the same "
              "solid count as the wall).", "",
              "## Error classes", "", "| class | count all-in | count drawn levels | example |", "|---|---|---|---|"]
    dcount = {e["class"]: e["count"] for e in drawn["error_classes"]}
    for e in agg["error_classes"][:25]:
        ex = e["example"]
        lines.append(f"| {e['class']} | {e['count']} | {dcount.get(e['class'], 0)} | {ex['project']} {ex['level']}: "
                     f"{ex['example']} |")
    sc = agg["storeys"]
    lines += ["", "## Storey count (the type-default guess against the dataset)", ""]
    if not sc["floors_file"]:
        lines.append(f"No `{FLOORS_FILE}` in the bench folder (`python -m wenart.datasets.bench floors "
                     f"<geometries.csv> <bench_dir>` writes it).")
    else:
        gs, ds_, es = sc["guessed_summary"], sc["drawn_only_summary"], sc["every_summary"]
        lines += [f"The storey count of a building whose documents give none is guessed from its type (5 storeys for "
                  f"an apartment block with a lift, 3 without) and the drawn plan copied to the guessed storeys. "
                  f"Checked against the floor count of the building in the dataset (`{FLOORS_FILE}`).", "",
                  "| count | projects | exact | within 1 | mean abs error | mean error |", "|---|---|---|---|---|---|",
                  f"| the guess | {gs['n']} | {gs['exact']} | {gs['within_1']} | {gs['mean_abs_error']} | "
                  f"{gs['mean_error']} |",
                  f"| the drawn floors only (no guess), same projects | {ds_['n']} | {ds_['exact']} | "
                  f"{ds_['within_1']} | {ds_['mean_abs_error']} | {ds_['mean_error']} |",
                  f"| every reading's count (all projects with a dataset count) | {es['n']} | {es['exact']} | "
                  f"{es['within_1']} | {es['mean_abs_error']} | {es['mean_error']} |", "",
                  "| project | floors drawn (truth) | guessed storeys | floors in the dataset | error |",
                  "|---|---|---|---|---|"]
        for g in sc["guessed"]:
            lines.append(f"| {g['project']} | {g['truth_levels']} | {g['guessed']} | {g['dataset_floors']} | "
                         f"{g['guessed'] - g['dataset_floors']:+d} |")
    lines += ["", "## Per project (all-in / drawn levels where they differ)", "",
              "| project | class | total | levels | rooms | walls | doors | windows | stairs |",
              "|---|---|---|---|---|---|---|---|---|"]
    for n, r in sorted(results.items()):
        if "error" in r:
            lines.append(f"| {n} | - | failed: {str(r['error'])[:60]} | | | | | | |")
            continue
        cells = [_pair(_f1(r, "all", k), _f1(r, "drawn", k)) for k in KINDS]
        lines.append(f"| {n} | {r.get('bench_class') or 'orthogonal'} | "
                     f"{_pair(r.get('total'), measured(r, 'drawn').get('total'), '{:.2f}')} | " + " | ".join(cells) + " |")
    out_stem.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return agg


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "pick":
        n = int(argv[argv.index("--floors") + 1]) if "--floors" in argv else 200
        picked = pick(Path(argv[1]), n)
        Path(argv[2]).write_text(json.dumps(picked, indent=0) + "\n", encoding="utf-8")
        print(f"{len(picked)} buildings, {sum(len(v) for v in picked.values())} floors")
    elif cmd == "convert":
        picked = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
        names = convert(Path(argv[1]), picked, Path(argv[3]))
        print(f"{len(names)} projects")
    elif cmd == "read":
        read_one(Path(argv[1]), Path(argv[2]))
    elif cmd == "styles":                               # 3 Dec 2026: drawing-style variants (``bench_styles``)
        from wenart.datasets import bench_styles as BS
        return BS.main(argv)
    elif cmd == "run":
        timeout = int(argv[argv.index("--timeout") + 1]) if "--timeout" in argv else 900
        only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
        run(Path(argv[1]), Path(argv[2]), timeout, only)
    elif cmd == "rescore":                              # the stored readings scored again (a scoring change)
        # 23 Nov 2026: ``--out <dir>`` writes ``<dir>/<project>/bench_score.json`` and leaves the stored scores alone
        out_dir = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
        for f in sorted(Path(argv[2]).glob("*/bench_score.json")):
            old = json.loads(f.read_text(encoding="utf-8"))
            dest = (out_dir / f.parent.name / "bench_score.json") if out_dir else f
            if ("error" in old and not old.get("scorer_error")) or not (f.parent / "building.json").is_file():
                if out_dir:                             # a failed reading stays failed in the new scores
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(json.dumps(old, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                continue
            res = score_safe(Path(argv[1]) / f.parent.name, f.parent)
            res["seconds"] = old.get("seconds")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    elif cmd == "report":
        agg = report(Path(argv[1]), Path(argv[2]), Path(argv[3]))
        print(_frames_line(agg))
        results = {f.parent.name: json.loads(f.read_text(encoding="utf-8"))
                   for f in sorted(Path(argv[2]).glob("*/bench_score.json"))}
        print(f"This code: {scorer_identity()['sha256']} ({scorer_identity()['code_dir']}); scored {agg['scored']}, "
              f"failed {len(agg['failed'])}. " + _identity_line(results))
        print(json.dumps({k: agg[k] for k in ("projects", "floors", "mean_total")}
                         | {"mean_total_drawn_levels": agg["drawn_levels"]["mean_total"]}))
    elif cmd == "floors":                               # round G1: the dataset floor counts, for the storey check
        out = write_floors(Path(argv[1]), Path(argv[2]))
        print(f"{out}: {len(json.loads(out.read_text(encoding='utf-8'))['buildings'])} buildings")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
