"""Blind judging: neutral names, both orders in different batches, key, 3-of-4 rule, tolerant answers."""
import json
import re
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from wenart.judging import core, make_pairs, tally
from wenart.judging.__main__ import main


def _img(path, size, seed):
    rng = np.random.default_rng(seed)
    arr = rng.integers(0, 255, (size[1], size[0], 3), dtype=np.uint8)
    im = Image.fromarray(arr)
    info = Image.Exif()
    info[0x010E] = "SECRET-RUN-A"
    im.save(path, exif=info) if str(path).endswith(".jpg") else im.save(path)


@pytest.fixture
def spec(tmp_path):
    comps = []
    for i in range(3):
        d = tmp_path / f"run_old_{i}"
        d.mkdir()
        x, y, dr = d / "cycles_old.png", tmp_path / f"run_new_{i}.jpg", d / "plan.png"
        _img(x, (80 + 10 * i, 60), i)
        _img(y, (100, 70), 10 + i)
        _img(dr, (50, 50), 20 + i)
        comps.append({"id": f"c{i}", "x": str(x), "y": str(y), "drawing": str(dr), "note": "ground floor"})
    sp = {"question_kind": "looks", "comparisons": comps}
    f = tmp_path / "spec.json"
    f.write_text(json.dumps(sp))
    return f


def _make(spec, tmp_path, **kw):
    out = tmp_path / "out"
    r = make_pairs(spec, out, seed=7, batch_size=2, **kw)
    key = json.loads((out / "private" / "key.json").read_text())
    return out, r, key


def test_blind_files(spec, tmp_path):
    out, r, key = _make(spec, tmp_path)
    assert r["tasks"] == 6 and r["batches"] == 3
    files = [p for p in (out / "public").rglob("*") if p.is_file()]
    assert files
    for p in files:
        assert not re.search(r"run_|old|new|cycles|plan|\bx\b|\by\b", str(p.relative_to(out / "public")))
        assert p.stat().st_mtime == core.FIXED_MTIME
        if p.suffix == ".jpg":
            im = Image.open(p)
            assert not im.getexif() and "exif" not in im.info and "comment" not in im.info
    assert not any("key" in p.name for p in files)
    text = "".join(p.read_text() for p in (out / "public").rglob("*.json"))
    for bad in ("run_old", "run_new", "cycles", "SECRET", '"c0"'):
        assert bad not in text
    for t in (out / "public").rglob("tasks.json"):
        for task in json.loads(t.read_text()):
            a, b = Image.open(task["image_A"]), Image.open(task["image_B"])
            assert a.size == b.size
            assert Path(task["drawing"]).is_file() and task["note"] == "ground floor"
            assert str(out / "public") in task["image_A"]
        assert (t.parent / "brief.md").is_file()


def test_both_orders_different_batches_and_key(spec, tmp_path):
    out, r, key = _make(spec, tmp_path)
    by_c = {}
    for tid, k in key["tasks"].items():
        by_c.setdefault(k["comparison"], []).append((tid, k))
    assert len(by_c) == 3
    for cid, lst in by_c.items():
        assert len(lst) == 2
        assert {k["order"] for _, k in lst} == {"xy", "yx"}
        assert lst[0][1]["batch"] != lst[1][1]["batch"]
    # key is right: the image shown as A of an "xy" task is the x image (compare to re-encoded x)
    spec_j = json.loads(Path(spec).read_text())
    for tid, k in key["tasks"].items():
        tasks = json.loads((out / "public" / k["batch"] / "tasks.json").read_text())
        t = next(t for t in tasks if t["task"] == tid)
        c = next(c for c in spec_j["comparisons"] if c["id"] == k["comparison"])
        x = Image.open(c["x"]).convert("RGB")
        shown_x = Image.open(t["image_A" if k["A"] == "x" else "image_B"]).convert("RGB")
        assert shown_x.size == x.size
        assert np.abs(np.asarray(shown_x, float) - np.asarray(x, float)).mean() < 12  # JPEG loss only
        other = Image.open(t["image_B" if k["A"] == "x" else "image_A"]).convert("RGB")
        assert np.abs(np.asarray(other, float) - np.asarray(x, float)).mean() > 40


def test_aspects_and_fidelity(spec, tmp_path):
    sp = json.loads(Path(spec).read_text())
    sp["comparisons"][0]["aspects"] = ["materials", "lighting"]
    f = tmp_path / "sp2.json"
    f.write_text(json.dumps(sp))
    out = tmp_path / "o2"
    r = make_pairs(f, out, seed=1)
    assert r["tasks"] == 2 * 2 + 2 * 2
    qs = "".join(t["question"] for p in (out / "public").rglob("tasks.json") for t in json.loads(p.read_text()))
    assert "in its materials? Compare A with B" in qs and "Image 1" not in qs
    sp["question_kind"] = "fidelity"
    sp["comparisons"][0].pop("aspects")
    f.write_text(json.dumps(sp))
    out = tmp_path / "o3"
    make_pairs(f, out, seed=1)
    t = json.loads(next((out / "public").rglob("tasks.json")).read_text())[0]
    assert "matches the drawing better" in t["question"]
    sp["comparisons"][1].pop("drawing")
    f.write_text(json.dumps(sp))
    with pytest.raises(core.SpecError):
        make_pairs(f, tmp_path / "o4", seed=1)


def _answers(out, key, plan, tmp_path, fence=False):
    """plan: judge -> comparison -> 'x'|'y'|'tie'; writes <batch>__<judge>.json."""
    ans = tmp_path / "ans"
    ans.mkdir(exist_ok=True)
    per = {}
    for tid, k in key["tasks"].items():
        for judge, p in plan.items():
            v = p.get(k["comparison"])
            if v is None:
                continue
            w = "tie" if v == "tie" else ("A" if k["A"] == v else "B")
            per.setdefault((k["batch"], judge), []).append(
                {"task": tid, "winner": w, "confidence": "high", "reason": f"{v} better", "artefacts_A": ["blur"],
                 "artefacts_B": []})
    for (b, j), items in per.items():
        txt = json.dumps(items)
        (ans / f"{b}__{j}.json").write_text(f"Here you go:\n```json\n{txt}\n```\nDone." if fence else txt)
    return ans


def test_tally_rule(spec, tmp_path):
    out, r, key = _make(spec, tmp_path)
    plan = {"j1": {"c0": "x", "c1": "y", "c2": "x"}, "j2": {"c0": "x", "c1": "tie", "c2": "y"}}
    ans = _answers(out, key, plan, tmp_path, fence=True)
    res = tally(out, ans, tmp_path / "res")
    by = {c["id"]: c for c in res["comparisons"]}
    assert by["c0"]["votes"] == {"x": 4, "y": 0, "tie": 0} and by["c0"]["verdict"] == "x"
    assert by["c1"]["votes"] == {"x": 0, "y": 2, "tie": 2} and by["c1"]["verdict"] == "tie"
    assert by["c2"]["verdict"] == "tie"
    assert (tmp_path / "res" / "results.md").read_text().count("|") > 20
    assert res["judge_agreement"]["pairs"] > 0 and res["position_bias"]["share_A_among_non_tie"] is not None
    assert json.loads((tmp_path / "res" / "results.json").read_text())["summary"] == {"x": 1, "y": 0, "tie": 2}


def test_missing_votes_and_rejections(spec, tmp_path):
    out, r, key = _make(spec, tmp_path)
    ans = _answers(out, key, {"j1": {"c0": "y", "c1": "y", "c2": "y"}, "j2": {"c0": "y", "c1": "y"}}, tmp_path)
    # j2 lacks c2 (2 votes missing); add junk: unknown task, bad winner, other batch
    f = sorted(ans.glob("*__j1.json"))[0]
    items = json.loads(f.read_text())
    items += [{"task": "nope", "winner": "A"}, {"task": items[0]["task"], "winner": "C"}]
    f.write_text(json.dumps(items))
    other = next(t for t, k in key["tasks"].items() if k["batch"] != f.name.split("__")[0])
    (ans / "garbage__j1.json").write_text("not json")
    f2 = sorted(ans.glob("*__j2.json"))[0]
    f2.write_text(json.dumps([{"task": other, "winner": "A"}]))
    res = tally(out, ans, tmp_path / "res")
    reasons = " ".join(x["reason"] for x in res["rejected"])
    assert "unknown task" in reasons and "bad winner" in reasons and "not in this batch" in reasons
    assert "no JSON list" in reasons
    c2 = next(c for c in res["comparisons"] if c["id"] == "c2")
    assert c2["votes"]["y"] == 2 and c2["missing_votes"] == 2 and c2["verdict"] == "tie"
    assert "missing 2 votes" in (tmp_path / "res" / "results.md").read_text()


def test_three_of_four_with_missing(spec, tmp_path):
    out, r, key = _make(spec, tmp_path)
    ans = _answers(out, key, {"j1": {"c0": "x"}, "j2": {"c0": "x"}}, tmp_path)
    one = sorted(ans.glob("*__j2.json"))[0]
    one.unlink()  # one vote of j2 gone: 3 votes left, all x -> still a win
    res = tally(out, ans, tmp_path / "res")
    c0 = next(c for c in res["comparisons"] if c["id"] == "c0")
    assert c0["n_votes"] == 3 and c0["verdict"] == "x" and c0["missing_votes"] == 1


def test_cli_end_to_end(spec, tmp_path, capsys):
    out = tmp_path / "cli"
    assert main(["pairs", "--spec", str(spec), "--out", str(out), "--seed", "3", "--batch-size", "4", "--max-side", "64"]) == 0
    key = json.loads((out / "private" / "key.json").read_text())
    assert max(Image.open(p).size[0] for p in (out / "public").rglob("*.jpg")) <= 64
    ans = _answers(out, key, {"j1": {"c0": "x", "c1": "x", "c2": "y"}, "j2": {"c0": "x", "c1": "x", "c2": "y"}}, tmp_path)
    assert main(["tally", "--dir", str(out), "--answers", str(ans), "--out", str(tmp_path / "r")]) == 0
    res = json.loads((tmp_path / "r" / "results.json").read_text())
    assert [c["verdict"] for c in res["comparisons"]] == ["x", "x", "y"]
