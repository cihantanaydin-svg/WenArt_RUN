"""Round P3 (7 Dec 2026): the generator combines the drawings' conventions on purpose (``wenart.synthetic.conventions``,
``wenart.synthetic.fuzz``).

What: the weak projects regenerate byte-equal through the conventions module, and each convention at its default axes on the
base flat gives the weak project's drawing and truth; the matrix (conventions, axes, bases, the pairs that cannot go together
with their reason); a seeded draw is reproducible down to the bytes; every generated project is well formed (a closed outline
unless the convention opens it, a title, a door and a room label, truth counts that match the plan); a project of every
pair of compatible conventions reads without a crash; ``--minimise`` returns the one convention that fails; ``--gate``
fails on a planted fall, a new failing kind, a crash and a project no longer drawn.

Why (user, 7 Dec 2026, lesson UL710 measure 3): an unseen combination of conventions must break a test here before a
brand-new project shows it.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from wenart.synthetic import conventions as CV
from wenart.synthetic import failure_classes as FC
from wenart.synthetic import fuzz as F
from wenart.synthetic import weak_projects as WP
from wenart.synthetic.failure_projects import failure_projects

ROOT = Path(__file__).resolve().parents[1]
COMMITTED = ROOT / "projects"
FILES = (FC.DXF_FILE, "brief.yaml", FC.TRUTH_FILE)


# --------------------------------------------------------------------------------------------------------------------
# The weak projects through the conventions module
# --------------------------------------------------------------------------------------------------------------------

def test_weak_projects_regenerate_byte_equal(tmp_path):
    """synthetic-24 ... synthetic-44 (and the failure classes the module also draws) are byte-equal to the committed files."""
    names = []
    for project in failure_projects():
        FC.generate_failure_project(project, tmp_path)
        names.append(project.name)
        for f in FILES:
            assert (tmp_path / project.name / f).read_bytes() == (COMMITTED / project.name / f).read_bytes(), \
                f"{project.name}/{f} differs from the committed file"
    weak = [fn().name for _kind, fn in WP.PROJECTS]
    assert len(weak) == 20 and set(weak) <= set(names)
    assert weak[0] == "synthetic-24-sliding-windows" and weak[-1] == "synthetic-44-frame-walls"


# weak project -> (base, {convention: axes}) that draws the same plan (the drawing and the truth of its levels)
SAME_AS_WEAK = {
    "synthetic-24-sliding-windows": ("house", {"sliding_openings": {}}),
    "synthetic-25-stair-edge": ("house", {"stair_edge": {}}),
    "synthetic-26-corner-shower": ("house", {"furniture_arcs": {}}),
    "synthetic-28-stair-edge-run": ("house", {"stair_edge": {"run": True}}),
    "synthetic-31-plain-layers": ("house", {"plain_layers": {}}),
    "synthetic-32-sliding-window-tag": ("house", {"sliding_openings": {"sashes": False, "salon_pair": "window_tag",
                                                                       "kitchen": "lift"}}),
    "synthetic-33-double-wall": ("house", {"double_wall": {}}),
    "synthetic-34-open-passage": ("house", {"open_passage": {}}),
    "synthetic-38-cut-line-openings": ("house", {"cut_line_openings": {}}),
    "synthetic-39-partial-windows": ("house", {"partial_windows": {}}),
    "synthetic-40-far-repeat": ("house", {"copies": {"kind": "far_repeat", "gap": 14.0}}),
    "synthetic-41-balcony-doors": ("house", {"balcony_element": {}}),
    "synthetic-44-frame-walls": ("house", {"partial_walls": {}, "sheet_frame": {}}),
}


@pytest.mark.parametrize("weak", sorted(SAME_AS_WEAK))
def test_default_axes_draw_the_weak_projects_plan(tmp_path, weak):
    base, chosen = SAME_AS_WEAK[weak]
    project = CV.build("fuzz-test", base, chosen)
    FC.generate_failure_project(project, tmp_path)
    assert (tmp_path / "fuzz-test" / FC.DXF_FILE).read_bytes() == (COMMITTED / weak / FC.DXF_FILE).read_bytes()
    mine = json.loads((tmp_path / "fuzz-test" / FC.TRUTH_FILE).read_text(encoding="utf-8"))
    theirs = json.loads((COMMITTED / weak / FC.TRUTH_FILE).read_text(encoding="utf-8"))
    assert mine["per_level"] == theirs["per_level"] and mine["levels"] == theirs["levels"]


# --------------------------------------------------------------------------------------------------------------------
# The matrix
# --------------------------------------------------------------------------------------------------------------------

def test_registry_is_consistent():
    assert set(CV.ORDER) == set(CV.REGISTRY) and len(CV.ORDER) >= 15
    for n, c in CV.REGISTRY.items():
        assert c.name == n and c.summary and c.truth and c.cites, n
        assert not re.search(r"real\d|synthetic-?\d", n), f"{n}: a convention is named after the drawing feature"
        for a, vals in c.axes.items():
            assert len(vals) >= 2 and len(set(vals)) == len(vals), (n, a)
        assert set(c.bases) <= set(CV.BASES)
        assert c.level in ("plan", "project")
    for a in CV.ORDER:
        for b in CV.ORDER:
            assert (CV.conflict(a, b) is None) == (CV.conflict(b, a) is None), f"{a} / {b}: not symmetric"
            if a != b and CV.conflict(a, b):
                assert len(CV.conflict(a, b)) > 8, f"{a} + {b}: a conflict names its reason"
    assert CV.conflict("copies", "copies")                 # a convention twice is no pair
    assert len(CV.pairs()) >= 100                          # most pairs go together: the matrix is a matrix


def test_axes_cover_the_drawings_features():
    """The axes the brief names: frame (layer, line pitch), double wall (cavity), title (level mark, bracket suffix),
    openings (swing, sliding, cut-line, block), stair (straight, U, curved, winder), copies (far repeat, storey twice)."""
    R = CV.REGISTRY
    assert {"layer", "pitch"} <= set(R["sheet_frame"].axes) and "cavity" in R["double_wall"].axes
    assert set(R["title_marks"].axes["mark"]) >= {"bracket", "plain"} and "scale" in R["title_marks"].axes["suffix"]
    assert set(R["copies"].axes["kind"]) == {"far_repeat", "storey_twice"}
    assert set(R["stair"].axes["kind"]) >= {"u_landing", "u_winder", "curved"}
    assert {"sliding_openings", "cut_line_openings", "balcony_element", "stair_edge"} <= set(R)    # sliding, cut-line, block, straight


@pytest.mark.parametrize("base", CV.BASES)
def test_every_convention_draws_on_its_bases(tmp_path, base):
    """Every convention at every axis value draws on every base it claims, with a truth that parses."""
    for n in CV.ORDER:
        c = CV.REGISTRY[n]
        if base not in c.bases:
            continue
        variants = [{}] + [{a: v} for a, vals in c.axes.items() for v in vals[1:]]
        for axes in variants:
            project = CV.build(f"fuzz-{n}", base, {n: axes})
            truth = FC.reading_truth(project)
            assert truth["per_level"] and all(lv["rooms"] for lv in truth["per_level"].values()), (n, base, axes)
            FC.write_dxf(project, tmp_path / f"{n}.dxf")


def test_conflicting_pairs_are_refused():
    conflicting = [(a, b) for a in CV.ORDER for b in CV.ORDER if a < b and CV.conflict(a, b)]
    assert conflicting
    a, b = conflicting[0]
    with pytest.raises(ValueError, match="cannot be combined"):
        CV.build("x", "house", {a: {}, b: {}})
    with pytest.raises(ValueError, match="unknown convention"):
        CV.build("x", "house", {"no_such_convention": {}})
    with pytest.raises(ValueError, match="axis"):
        CV.build("x", "house", {"sheet_frame": {"layer": "no-such-layer"}})


def test_matrix_text_lists_every_convention():
    text = F.matrix_text()
    assert all(n in text for n in CV.ORDER) and "cannot be drawn together" in text


# --------------------------------------------------------------------------------------------------------------------
# The draw
# --------------------------------------------------------------------------------------------------------------------

def test_draw_is_a_pure_function_of_seed_and_k():
    a = [F.draw(20261207, k) for k in range(30)]
    b = [F.draw(20261207, k) for k in range(30)]
    assert [s.to_json() for s in a] == [s.to_json() for s in b]
    assert [s.name for s in a] == [f"fuzz-20261207-{k}" for k in range(30)]
    assert [s.to_json() for s in a] != [F.draw(20261208, k).to_json() for k in range(30)]
    for s in a:
        assert CV.compatible(s.conventions) is None and 1 <= len(s.conventions) <= 4
        assert all(s.base in CV.REGISTRY[n].bases for n in s.conventions)


def test_draw_covers_the_matrix():
    sels = [F.draw(1, k) for k in range(400)]
    assert {s.base for s in sels} == set(CV.BASES)
    assert {n for s in sels for n in s.conventions} == set(CV.ORDER)
    assert any(len(s.conventions) == 4 for s in sels)


def test_draw_with_named_conventions_and_base():
    s = F.draw(5, 0, base="stair", names=["sheet_frame", "title_marks"])
    assert s.base == "stair" and list(s.conventions) == ["title_marks", "sheet_frame"]
    with pytest.raises(ValueError, match="cannot be combined"):
        F.draw(5, 0, names=["cut_line_openings", "plain_layers"])
    with pytest.raises(ValueError, match="unknown"):
        F.draw(5, 0, names=["nope"])
    with pytest.raises(ValueError, match="unknown base"):
        F.draw(5, 0, base="villa")


def test_seeded_fuzz_of_three_projects_is_reproducible(tmp_path):
    """The same seed twice: the same projects, byte for byte (DXF, brief, truth and the selection)."""
    for run in ("a", "b"):
        for k in range(3):
            F.generate(F.draw(777, k), tmp_path / run)
    for k in range(3):
        for f in (*FILES, "fuzz.json"):
            assert (tmp_path / "a" / f"fuzz-777-{k}" / f).read_bytes() == (tmp_path / "b" / f"fuzz-777-{k}" / f).read_bytes()


def _expected_counts(project) -> dict:
    out = {}
    for lv in project.levels:
        plan = next(p for p in project.plans if p.key == lv.plan)
        faces = [f for f in FC.room_faces(plan) if not any(f.contains(Point(p)) for p in plan.not_rooms)]
        ops = [o for o in plan.openings if o.truth_type != "absent" and not o.truth_absent]
        kind = lambda o: o.truth_type or {"door": "door", "sliding": "door", "garage": "door", "window": "window",
                                          "opening": "opening"}[o.kind]
        out[lv.id] = {"rooms": len(faces), "doors": sum(kind(o) == "door" for o in ops),
                      "windows": sum(kind(o) == "window" for o in ops), "openings": sum(kind(o) == "opening" for o in ops),
                      "stairs": len(plan.stairs)}
    return out


def test_every_generated_project_is_well_formed(tmp_path):
    """40 drawn projects: a closed outline (unless ``partial_walls`` leaves the north side open), every drawn level titled, a
    door and a room label on every level, and truth counts that match the plan."""
    for k in range(40):
        sel = F.draw(20261207, k)
        project = F.generate(sel, tmp_path)
        truth = json.loads((tmp_path / sel.name / FC.TRUTH_FILE).read_text(encoding="utf-8"))
        assert truth["failure_class"] == "fuzz" and truth["fuzz"]["base"] == sel.base
        assert FC.counts(truth) == _expected_counts(project), sel.name
        for lv in project.levels:
            plan = next(p for p in project.plans if p.key == lv.plan)
            assert plan.title, f"{sel.name}: level {lv.id} has no title"
            per = truth["per_level"][lv.id]
            assert any(not d.get("absent") for d in per["doors"]), f"{sel.name}/{lv.id}: no door"
            assert any(r["label"] for r in per["rooms"]), f"{sel.name}/{lv.id}: no room label"
            u = unary_union([w.rect() for w in plan.walls])
            polys = [u] if u.geom_type == "Polygon" else list(u.geoms)
            footprint = unary_union([Polygon(p.exterior) for p in polys])
            box = footprint.envelope
            closed = abs(footprint.area - box.area) < 0.01 * box.area
            if lv.plan == "p0" and "partial_walls" in sel.conventions:
                assert not closed, f"{sel.name}: partial_walls leaves the outline open"
            elif lv.plan == "p0":
                assert closed, f"{sel.name}: the outline of the main plan is not closed"


# --------------------------------------------------------------------------------------------------------------------
# Every compatible pair reads
# --------------------------------------------------------------------------------------------------------------------

def pair_cover() -> list:
    """Compatible sets of at most four conventions that together hold every compatible pair (greedy: each set grows by the
    convention that covers the most pairs not yet held)."""
    todo = set(CV.pairs())

    def gain(cur, n):
        return sum(1 for x in cur if (x, n) in todo or (n, x) in todo)

    sets = []
    while todo:
        a, b = sorted(todo, key=lambda p: (CV.ORDER.index(p[0]), CV.ORDER.index(p[1])))[0]
        cur = [a, b]
        while len(cur) < 4:
            best = max((n for n in CV.ORDER if n not in cur and CV.compatible(cur + [n]) is None),
                       key=lambda n: (gain(cur, n), -CV.ORDER.index(n)), default=None)
            if best is None or gain(cur, best) == 0:
                break
            cur.append(best)
        cur = [n for n in CV.ORDER if n in cur]
        sets.append(cur)
        todo -= {(x, y) for i, x in enumerate(cur) for y in cur[i + 1:]}
    return sets


def test_pair_cover_holds_every_compatible_pair():
    sets = pair_cover()
    held = {(x, y) for s in sets for i, x in enumerate(s) for y in s[i + 1:]}
    assert held >= set(CV.pairs())
    assert len(sets) <= 40


@pytest.mark.slow
def test_every_compatible_pair_reads_without_a_crash(tmp_path):
    """A project of every pair of compatible conventions (the pairs packed into sets of up to four, the four bases in
    turn): generated and read; the reading may score low, it must not raise."""
    crashed = []
    for i, names in enumerate(pair_cover()):
        base = CV.BASES[i % len(CV.BASES)]
        if any(base not in CV.REGISTRY[n].bases for n in names):
            base = "house"
        sel = F.Selection(f"fuzz-pair-{i}", 0, i, base, {n: CV.REGISTRY[n].defaults() for n in names})
        rec = F.evaluate(sel, tmp_path / "projects", tmp_path / "readings")
        if rec["error"]:
            crashed.append((names, base, rec["error"]))
    assert not crashed, crashed


# --------------------------------------------------------------------------------------------------------------------
# The minimiser
# --------------------------------------------------------------------------------------------------------------------

def _rec(kinds: dict, total: float = 100.0) -> dict:
    return {"name": "x", "base": "house", "conventions": {}, "total": total, "inferred_beyond": 0, "kinds": kinds,
            "seconds": 1.0, "error": None}


def test_minimise_returns_the_one_convention_that_fails():
    sel = F.Selection("p", 1, 1, "upper", {n: CV.REGISTRY[n].defaults()
                                           for n in ("partial_windows", "dimension_chain", "title_marks", "sheet_frame")})
    calls = []

    def fake(base, conventions):
        calls.append((base, sorted(conventions)))
        return _rec({"window_missed": 1}, 99.5) if "partial_windows" in conventions else _rec({})

    res = F.minimise(sel, _rec({"window_missed": 1}, 99.5), fake, log=lambda *_: None)
    assert list(res["conventions"]) == ["partial_windows"] and res["base"] == "house" and res["target"] == "window_missed"
    assert all(s["kept_failing"] for s in res["steps"] if s.get("drop") != "partial_windows")


def test_minimise_keeps_both_when_the_failure_needs_both():
    sel = F.Selection("p", 1, 1, "house", {n: CV.REGISTRY[n].defaults() for n in ("title_marks", "sheet_frame", "spaced_labels")})
    fake = lambda base, conventions: _rec({"level_missed": 1}, 80.0) if {"title_marks", "sheet_frame"} <= set(conventions) \
        else _rec({})
    res = F.minimise(sel, _rec({"level_missed": 1}, 80.0), fake, log=lambda *_: None)
    assert list(res["conventions"]) == ["title_marks", "sheet_frame"]
    with pytest.raises(ValueError, match="does not fail"):
        F.minimise(sel, _rec({}), fake, log=lambda *_: None)
    with pytest.raises(ValueError, match="no failing kind"):
        F.minimise(sel, _rec({"level_missed": 1}), fake, kind="door_missed", log=lambda *_: None)


def _planted(monkeypatch, fails_with: str, kind: str = "window_missed"):
    """Replace the reading and the score of ``F.evaluate`` by a planted failure: the projects are still generated (their DXF
    is written), but a selection fails with ``kind`` exactly when ``fails_with`` is among its conventions, whatever the reader
    does today: the test is about the minimiser and its files, not about a miss of the reader that a fix will remove."""
    def evaluate(sel, root, readings):
        F.generate(sel, root)
        failing = fails_with in sel.conventions
        return {"name": sel.name, "base": sel.base, "conventions": sel.conventions, "total": 97.5 if failing else 100.0,
                "inferred_beyond": 0, "kinds": {kind: 1} if failing else {}, "seconds": 0.1, "error": None}
    monkeypatch.setattr(F, "evaluate", evaluate)


def test_minimise_on_a_planted_failure(tmp_path, monkeypatch):
    """stair + partial_windows + two conventions that never fail: the minimal combination is partial_windows alone on the
    simplest base, with its DXF and its json written (the failure is planted, so a fix of the reader cannot break the test)."""
    _planted(monkeypatch, "partial_windows")
    sel = F.Selection("fuzz-min-1", 1, 1, "stair", {"partial_windows": CV.REGISTRY["partial_windows"].defaults(),
                                                    "spaced_labels": {"which": "alternate"},
                                                    "dimension_chain": {"where": "inner"}})
    F.generate(sel, tmp_path / "projects")
    assert F.minimise_project("fuzz-min-1", tmp_path, log=lambda *_: None) == 0
    doc = json.loads((tmp_path / "minimal" / "fuzz-min-1-min.json").read_text(encoding="utf-8"))
    assert list(doc["conventions"]) == ["partial_windows"] and doc["base"] == "house"
    assert doc["target"] == "window_missed" and "window_missed" in doc["result"]["kinds"]
    assert (tmp_path / "minimal" / "fuzz-min-1-min" / FC.DXF_FILE).is_file()
    assert not list((tmp_path / "projects").glob("*-try*")), "the trial projects are removed"


def test_minimise_of_a_project_that_does_not_fail(tmp_path, monkeypatch):
    _planted(monkeypatch, "no_such_convention")
    sel = F.Selection("fuzz-min-2", 1, 2, "house", {"plain_layers": {}})
    F.generate(sel, tmp_path / "projects")
    assert F.minimise_project("fuzz-min-2", tmp_path, log=lambda *_: None) == 2
    assert F.minimise_project("fuzz-no-such", tmp_path, log=lambda *_: None) == 2


@pytest.mark.parametrize("base", ["house", "stair", "upper", "terrace"])
def test_a_moved_title_never_lands_on_the_sheet_frame(base):
    """The title that a dimension chain pushed down (``plan.title_at``) is inside the frame and no frame line crosses it
    (fuzz-20261207-3: the title sat on the inner top line of the title strip)."""
    from shapely.geometry import LineString, box
    project = CV.build("t", base, {"dimension_chain": {"where": "outer"}, "sheet_frame": CV.REGISTRY["sheet_frame"].defaults()})
    tb = CV.title_box(project.plans[0])
    assert tb is not None
    frame = [LineString(p.pts + [p.pts[0]]) for p in project.sheet_prims if p.layer == CV.FRAME_LAYER and p.kind == "poly"]
    assert frame
    title = box(*tb)
    assert not any(line.intersects(title) for line in frame)
    outer = Polygon(project.sheet_prims[[p.layer for p in project.sheet_prims].index(CV.FRAME_LAYER)].pts)
    assert outer.contains(title)


def test_a_title_at_its_default_place_stays_out_of_the_extent():
    """The extent of the committed projects does not move: a default title is not part of it (byte-equal synthetic-44)."""
    project = CV.build("t", "house", {})
    assert CV.title_box(project.plans[0]) is None
    assert CV.sheet_extent(project, titles=True) == CV.sheet_extent(project)


def test_over_budget_lines_name_every_slow_project_and_the_slow_run():
    slow = dict(_rec({}), name="fuzz-1-7", seconds=F.PROJECT_SECONDS + 5)
    fast = dict(_rec({}), name="fuzz-1-8", seconds=3.0)
    lines = F.over_budget([slow, fast], 100.0, 100)
    assert len(lines) == 1 and "fuzz-1-7" in lines[0] and "fuzz-1-8" not in lines[0]
    run = F.over_budget([fast], F.BUDGET_MINUTES * 60 * 2, 100)
    assert len(run) == 1 and "the run took" in run[0]
    assert F.over_budget([fast], F.BUDGET_MINUTES * 60 * 2, 200) == []        # the budget scales with the count
    assert F.over_budget([fast], 10.0, 100) == []


# --------------------------------------------------------------------------------------------------------------------
# The score, the report and the gate
# --------------------------------------------------------------------------------------------------------------------

def test_kinds_of_names_missed_invented_and_absent():
    res = {"levels": {"truth": 2, "read": 2, "matched": 2, "absent_hits": 0},
           "doors": {"truth": 6, "read": 5, "matched": 4, "absent_hits": 0},
           "windows": {"truth": 9, "read": 11, "matched": 9, "absent_hits": 1},
           "walls": {"truth": 20, "read": 20, "matched": 20, "absent_hits": 0}}
    assert F.kinds_of(res) == {"door_missed": 2, "door_invented": 1, "window_invented": 1, "window_absent_hit": 1}
    assert F.kinds_of(res, "needs_review")["needs_review"] == 1


def fake_results() -> list:
    return [dict(_rec({}), name="fuzz-1-0", conventions={"sheet_frame": {}}),
            dict(_rec({"wall_invented": 3}, 97.0), name="fuzz-1-1", conventions={"sheet_frame": {}, "partial_walls": {}}),
            dict(_rec({"level_missed": 1, "door_missed": 6}, 60.0), name="fuzz-1-2",
                 conventions={"title_marks": {}, "sheet_frame": {}, "dimension_chain": {}}, base="upper")]


def test_report_has_the_tables():
    text = F.report(fake_results(), seed=1, count=3, seconds=42.0, commit="abc")
    for part in ("## The worst 10 combinations", "## Per convention", "## Per pair of conventions", "## Per project",
                 "fuzz-1-2", "level_missed", "title_marks + sheet_frame", "time: **42 s**"):
        assert part in text, part
    assert text.index("fuzz-1-2") < text.index("fuzz-1-1")           # the worst first
    assert F.worst(fake_results(), 10)[0]["name"] == "fuzz-1-2" and len(F.worst(fake_results(), 10)) == 2
    nothing = F.report([_rec({})], seed=1, count=1, seconds=1.0)
    assert "the run found nothing" in nothing


def stored_of(results: list) -> dict:
    return {"seed": 1, "count": 3, "projects": {r["name"]: {k: r[k] for k in ("total", "inferred_beyond", "kinds", "error")}
                                                for r in results}}


def test_gate_fails_on_a_planted_fall():
    results = fake_results()
    stored = stored_of(results)
    assert F.falls(stored, results) == [] and F.falls(None, results) == []
    # a project's score falls past the synthetic tolerance (2.0): 97 -> 91
    worse = copy.deepcopy(results)
    worse[1]["total"] = 91.0
    assert any("fuzz-1-1" in x and "97.00 -> 91.00" in x for x in F.falls(stored, worse))
    # within the tolerance: no fall
    near = copy.deepcopy(results)
    near[1]["total"] = 96.0
    assert F.falls(stored, near) == []
    # a project that scored better, a lower stored baseline: no fall
    assert F.falls(stored_of(worse), results) == []


def test_gate_fails_on_a_new_kind_a_crash_and_a_missing_project():
    results = fake_results()
    stored = stored_of(results)
    kind = copy.deepcopy(results)
    kind[1]["kinds"] = {"wall_invented": 3, "door_invented": 1}
    assert any("a new failing kind: door_invented" in x for x in F.falls(stored, kind))
    crash = copy.deepcopy(results)
    crash[0].update(total=0.0, kinds={"crashed": 1}, error="ValueError: boom")
    assert any("fuzz-1-0" in x and "reading failed" in x for x in F.falls(stored, crash))
    assert any("fuzz-1-2" in x and "not scored" in x for x in F.falls(stored, results[:2]))


def test_gate_through_the_command_line(tmp_path, capsys):
    """Store a run of two projects, hold the gate against it, then plant a fall in the stored file: the gate fails (exit 1)
    and the stored file is not replaced."""
    stored = tmp_path / "results" / "latest.json"
    args = ["--seed", "31", "--count", "2", "--stored", str(stored)]
    assert F.main(args + ["--update", "--out", str(tmp_path / "w1")]) == 0
    doc = json.loads(stored.read_text(encoding="utf-8"))
    assert doc["seed"] == 31 and doc["count"] == 2 and sorted(doc["projects"]) == ["fuzz-31-0", "fuzz-31-1"]
    assert (tmp_path / "results" / f"{doc['date']}.md").is_file()
    assert F.main(args + ["--gate", "--out", str(tmp_path / "w2")]) == 0
    assert "GATE: holds" in capsys.readouterr().out
    doc["projects"]["fuzz-31-0"]["total"] = 100.0 + 50.0                       # a stored score the run cannot reach
    stored.write_text(json.dumps(doc), encoding="utf-8")
    assert F.main(args + ["--update", "--out", str(tmp_path / "w3")]) == 1
    out = capsys.readouterr().out
    assert "GATE: fell" in out and "fuzz-31-0" in out and "not stored" in out
    assert json.loads(stored.read_text(encoding="utf-8"))["projects"]["fuzz-31-0"]["total"] == 150.0
    assert F.main(["--seed", "99", "--count", "2", "--stored", str(stored), "--gate", "--out", str(tmp_path / "w4")]) == 2


def test_the_committed_run_is_the_stored_gate_baseline():
    stored = F.load_latest()
    assert stored and stored["seed"] == F.SEED_DEFAULT and stored["count"] == F.COUNT_DEFAULT
    assert sorted(stored["projects"]) == sorted(F.name_of(F.SEED_DEFAULT, k) for k in range(F.COUNT_DEFAULT))
    for name, p in stored["projects"].items():
        k = int(name.rsplit("-", 1)[1])
        sel = F.draw(F.SEED_DEFAULT, k)
        assert p["base"] == sel.base and p["conventions"] == sel.conventions, f"{name}: the draw changed since the run"
    assert (ROOT / "results" / "fuzz" / f"{stored['date']}.md").is_file()
