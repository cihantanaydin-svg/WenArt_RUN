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
             "per_level": {"L1": {"line_sets": {"rows": [{"id": "ls_L1_001"}]}, "gaps_low": [{"id": "gp_L1_007"}],
                                  "walls": {"walls": [["w_L1_001", 0, 0, 1, 0, 0.2, "verified"]]}}}}
    ids = V.draft_ids(draft, "L1", {"region-r4": {"path": "images/region-r4.jpg"}}, "/p")
    assert ids["regions"] == ["r4"] and ids["line_sets"] == ["ls_L1_001"] and ids["gaps"] == ["gp_L1_007"]
    assert ids["walls"] == ["w_L1_001"] and ids["stairs_draft"] == ["f_L1_005"] and ids["packet_region_image"] == "/p/images/region-r4.jpg"
    assert V.wanted(None, "storey", "storey_L1") and V.wanted({"storey"}, "storey", "storey_L1")
    assert V.wanted({"storey_L1"}, "storey", "storey_L1") and not V.wanted({"facade"}, "storey", "storey_L1")
