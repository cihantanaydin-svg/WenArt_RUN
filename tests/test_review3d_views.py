"""The views.json record builder of ``wenart.review3d`` (no Blender, no drawings: a synthetic building)."""
import json

from wenart.review3d import sheet as SH
from wenart.review3d import views as V


def building():
    return {
        "levels": [{"id": "L0", "label": "Ground", "elevation": 0.0}, {"id": "L1", "label": "First", "elevation": 3.0}],
        "rooms": [{"id": "r_L0_a", "level_id": "L0", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]},
                  {"id": "r_L1_b", "level_id": "L1", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}],
        "openings": [{"id": "d_L0_001", "level_id": "L0", "center": [2, 0]},
                     {"id": "win_L1_001", "level_id": "L1", "center": [4, 1.5]}],
        "furniture": [{"id": "f_L0_005", "level_id": "L0", "type": "stair", "footprint": {"center": [1, 1]}},
                      {"id": "f_L0_006", "level_id": "L0", "type": "sofa", "footprint": {"center": [2, 2]}}],
        "slabs": [{"id": "sl_L0", "above_level_id": "L0"}, {"id": "sl_L1", "above_level_id": "L1"}],
        "site": {"outdoor_spaces": [{"id": "os_L1_balkon", "level_id": "L1", "kind": "balcony", "polygon": [[4, 0], [5, 0], [5, 2]]}],
                 "areas": [{"id": "sa_L0_garden", "level_id": "L0"}]},
    }


def test_storey_ids_are_the_levels_own():
    ids = V.visible_ids(building(), "storey", "L1")
    assert ids["levels"] == ["L1"]
    assert ids["rooms"] == ["r_L1_b"] and ids["openings"] == ["win_L1_001"]
    assert ids["stairs"] == [] and ids["slabs"] == ["sl_L1"] and ids["outdoor_spaces"] == ["os_L1_balkon"]
    assert V.visible_ids(building(), "storey", "L0")["stairs"] == ["f_L0_005"]       # a sofa is not a stair


def test_facade_ids_take_the_projection_and_the_drawn_features():
    facade = {"rows": [{"level": "L0"}, {"level": "L1"}], "openings": [{"id": "win_L1_001"}], "balconies": [{"id": "os_L1_balkon"}]}
    drawn = {"storey_lines": [{"id": "es_r2_north_storey_001"}], "silhouette": [], "openings": [{"id": "es_r2_north_opening_1"}],
             "balconies": [], "roof": {"id": "es_r2_north_roof_001"}, "ground": None}
    ids = V.visible_ids(building(), "facade", facade=facade, drawn=drawn)
    assert ids["levels"] == ["L0", "L1"] and ids["openings"] == ["win_L1_001"] and ids["outdoor_spaces"] == ["os_L1_balkon"]
    assert ids["elevation_features"] == ["es_r2_north_storey_001", "es_r2_north_opening_1", "es_r2_north_roof_001"]


def test_view_record_has_the_scale_and_drops_missing_images():
    rec = V.view_record("storey_L1", "storey", {"model": "a.jpg", "drawing": None}, 50.0, {"levels": ["L1"]}, level="L1",
                        region_id="r6", source={"file": "x.dwg"}, notes=["n"])
    assert rec["images"] == {"model": "a.jpg"} and rec["px_per_m"] == 50.0 and rec["m_per_px"] == 0.02
    assert rec["region_id"] == "r6" and rec["notes"] == ["n"] and json.dumps(rec)


def test_before_after_sheet_pairs_the_same_view_ids(tmp_path):
    from PIL import Image

    def run(name, colour):
        d = tmp_path / name / "p" / "review3d"
        d.mkdir(parents=True)
        for n in ("m", "d"):
            Image.new("RGB", (100, 80), colour if n == "m" else (255, 255, 255)).save(d / f"{n}.jpg")
        views = [{"id": "storey_L0", "images": {"model": str(d / "m.jpg"), "drawing": str(d / "d.jpg")}},
                 {"id": f"only_{name}", "images": {"model": str(d / "m.jpg")}}]
        (d / "views.json").write_text(json.dumps({"views": views}), encoding="utf-8")
        return tmp_path / name

    paths = SH.make_sheets("p", run("w1", (200, 0, 0)), run("w2", (0, 200, 0)), tmp_path / "out")
    assert [p.split("/")[-1] for p in paths] == ["p_storey_L0_before_after.jpg"]
    assert Image.open(paths[0]).width > 300


def test_draft_ids_of_a_level_and_the_view_filter():
    draft = {"levels": [{"id": "L1", "base_region": "r4"}], "stairs": [{"id": "f_L1_005", "level": "L1", "from": "L1"}],
             "per_level": {"L1": {"line_sets": {"line_sets": [{"id": "ls_L1_001"}]}, "gaps_low": [{"id": "gp_L1_007"}],
                                  "walls": {"walls": [["w_L1_001", 0, 0, 1, 0, 0.2, "verified"]]}}}}
    ids = V.draft_ids(draft, "L1", {"region-r4": {"path": "images/region-r4.jpg"}}, "/p")
    assert ids["regions"] == ["r4"] and ids["line_sets"] == ["ls_L1_001"] and ids["gaps"] == ["gp_L1_007"]
    assert ids["walls"] == ["w_L1_001"] and ids["stairs_draft"] == ["f_L1_005"] and ids["packet_region_image"] == "/p/images/region-r4.jpg"
    assert V.wanted(None, "storey", "storey_L1") and V.wanted({"storey"}, "storey", "storey_L1")
    assert V.wanted({"storey_L1"}, "storey", "storey_L1") and not V.wanted({"facade"}, "storey", "storey_L1")


# ---- the review round: collect and the keep rule
from wenart.review3d import collect as CO      # noqa: E402
from wenart.review3d import rounds as RD       # noqa: E402


def prop(i, kind="opening_type", points=("gp_L0_003",), answer=None, reason="a door swing arc stands in the gap"):
    return {"id": i, "kind": kind, "points_at": list(points), "answer": answer or {"type": "door"}, "reason": reason, "confidence": 0.7}


def test_collect_fence_duplicates_ids_and_bad_format():
    a1 = {"view": "storey_L0", "differences": [{"rank": 1, "what": "no door", "where": "L0", "severity": "major", "proposal_ids": ["i1"]}],
          "proposals": [prop("i1"), prop("i2", points=("gp_L0_009",)),
                        dict(prop("i3"), extra="no"),                                   # an unknown key: refused by the format check
                        prop("i4", answer={"type": "door", "width": 1.0})],             # a number in an answer: refused
          "no_edit": [{"what": "a roof is missing", "reason": "no kind", "kind_needed": "roof"}]}
    a2 = "Here is my answer:\n```json\n" + json.dumps({"view": "facade_north", "proposals": [prop("z9"), prop("z8", points=("gp_L1_001",))]}) + "\n```\nthanks"
    doc, src, no_edit = CO.collect_answers({"storey_L0": json.dumps(a1), "facade_north": a2}, "real19", 2, "Claude X", {"fingerprint": "i4-abc", "code_commit": "d77f8469"})
    ids = [p["id"] for p in doc["proposals"]]
    assert ids == ["v001", "v002", "v003"] and len(set(ids)) == 3                      # the duplicate of gp_L0_003 is gone
    assert doc["packet"] == {"fingerprint": "i4-abc", "commit": "d77f8469"} and doc["round"] == 2 and doc["model"] == "Claude X"
    assert src["v001"]["views"] == ["facade_north", "storey_L0"] or sorted(src["v001"]["views"]) == ["facade_north", "storey_L0"]
    assert src["v001"]["difference"] == "no door" or src["v001"]["views"][0] == "facade_north"
    reasons = " ".join(str(n.get("reason")) for n in no_edit)
    assert "extra" in reasons and "no kind" in reasons and len(no_edit) == 3
    from wenart.reading_agent import schemas as SC
    assert SC.problems(doc) == []


def test_collect_an_unreadable_answer_goes_to_no_edit():
    doc, src, no_edit = CO.collect_answers({"storey_L1": "I could not see anything"}, "p", 1, "m")
    assert doc["proposals"] == [] and no_edit[0]["view"] == "storey_L1"


def test_keep_rule():
    assert RD.keep_rule(["y"])[0] and RD.keep_rule(["y", "tie"])[0] and RD.keep_rule(["y", "y"])[0]
    assert not RD.keep_rule(["y", "x"])[0] and not RD.keep_rule(["x"])[0]
    assert not RD.keep_rule(["tie"])[0] and not RD.keep_rule([])[0]
    assert "not judged" in RD.keep_rule([])[1]


def test_kept_accepted_removes_undone_new_decisions_only():
    doc = {"decisions": [{"id": "p1", "label": "inferred", "inherited": {"round": 7}, "changes_draft": True},
                         {"id": "v001", "label": "from_documents", "changes_draft": True}, {"id": "v002", "label": "inferred", "changes_draft": False}],
           "counts": {"rejected": 3}}
    out = RD.kept_accepted(doc, {"v001"})
    assert [d["id"] for d in out["decisions"]] == ["p1", "v001"]
    assert out["counts"]["accepted"] == 2 and out["counts"]["inherited"] == 1 and out["counts"]["from_documents"] == 1 and out["counts"]["rejected"] == 3


def test_touched_views_and_window():
    v = {"id": "v1", "points_at": ["ls_L1_004"], "answer": {"from": "L1", "to": "L2"}, "effect": {}}
    assert RD.touched_views(v, ["facade_north"], ["L0", "L1", "L2"], ["facade_north", "storey_L1", "storey_L2", "storey_L0"]) == \
        ["facade_north", "storey_L1", "storey_L2"]
    view = {"kind": "storey", "level": "L0", "frame": {"frame_m": [0, 0, 10, 8]}, "px_per_m": 50.0}
    b = building()
    win = RD.window_m(view, b, {}, ["r_L0_a"])
    assert win == [-2.5, -2.5, 6.5, 5.5]
    box = RD.pixel_box(view, win, (500, 400))
    assert box == [0, 102, 325, 400]          # the window, grown to the minimum height and clipped to the picture
    assert RD.window_m(view, b, {}, ["TEXT:1"]) is None
