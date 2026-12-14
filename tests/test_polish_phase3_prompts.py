"""CPU tests of the phase-3 prompts (round P1, 14 Dec 2026; wenart/polish/prompt.py): the facade scheme by name, the site
context, the real sun and sky, the realism words, the negative list recorded but not applied, the old text unchanged."""
import json
from pathlib import Path

from wenart.polish import prompt as PR

# --------------------------------------------------------------------------
# Prompts
# --------------------------------------------------------------------------

PROFILE = json.loads((Path(__file__).resolve().parents[1] / "docs" / "examples" / "style_m10.example.json")
                     .read_text(encoding="utf-8"))
LOOKS = {"facade": {"material": "render", "colour": "off white",
                    "scheme": {"family": "modern", "base": "stone_wall_ledgestone", "accent": "wood_cladding"}},
         "roof": {"material": "concrete_tiles", "colour": "anthracite"}, "window_frame": {"material": "aluminium_anthracite"},
         "paving": {"material": "paving", "colour": "grey"}, "garden": {"material": "grass"}}


def test_exterior_prompt_names_the_scheme_the_context_the_sun_and_records_the_negative_list():
    out = PR.build_exterior_prompt(PROFILE, LOOKS, 26.0, "corner", phase3=True)
    text = out["prompt"]
    for word in ("stacked ledgestone", "timber clad", "street", "pavement", "kerb", "neighbouring buildings",
                 "parked cars", "people", "real sky with soft clouds", "late-afternoon", "real photograph"):
        assert word in text, word
    assert out["phase3"] is True and out["negative_applied"] is False
    assert {"cartoon", "flat shading", "plastic look", "CGI render", "empty flat plane"} <= set(out["negative"])
    assert out["scheme"] and out["context"] == PR.PHASE3_CONTEXT
    assert "cartoon" not in text.lower()                     # guidance 0.0: a negative prompt does nothing on Turbo


def test_exterior_prompt_without_phase3_is_the_old_text():
    out = PR.build_exterior_prompt(PROFILE, LOOKS, 26.0, "corner")
    assert "street" not in out["prompt"] and "negative" not in out and "phase3" not in out
    assert out["prompt"].endswith("realistic materials and textures, sharp focus, 26 mm lens.")


def test_a_night_exterior_has_no_people_cars_or_sun():
    """The mood is the profile's ``lighting.mood`` (the old test set a top-level key the prompt never reads, so its body
    never ran). A night view gets no site context (cars, people), no late-afternoon sun, and the day twin gets all three."""
    assert "night" in PR.PHASE3_NIGHT_MOODS
    night = {**PROFILE, "lighting": {**PROFILE["lighting"], "mood": "night"}}
    out = PR.build_exterior_prompt(night, LOOKS, 26.0, None, phase3=True)
    assert out["mood"] == "night" and out["context"] is None
    for word in ("parked cars", "people", "late-afternoon", "street"):
        assert word not in out["prompt"], word
    assert out["negative_applied"] is False
    day = {**PROFILE, "lighting": {**PROFILE["lighting"], "mood": "warm daylight"}}
    out = PR.build_exterior_prompt(day, LOOKS, 26.0, None, phase3=True)
    assert out["mood"] == "warm daylight" and "parked cars" in out["prompt"] and "late-afternoon" in out["prompt"]


def test_interior_prompt_has_the_room_words_and_real_daylight():
    out = PR.build_prompt(PROFILE, "living", ["sofa"], 18.0, phase3=True)
    assert "living room" in out["prompt"] and "real daylight falling through the windows" in out["prompt"]
    assert out["negative"] and out["negative_applied"] is False
    old = PR.build_prompt(PROFILE, "living", ["sofa"], 18.0)
    assert "light through the windows" in old["prompt"] and "negative" not in old
