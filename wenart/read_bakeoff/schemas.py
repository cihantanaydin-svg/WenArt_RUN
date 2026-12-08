"""The nine typed questions of the reading bake-off, their strict answer schemas and their prompts.

Every schema is a closed JSON object (``additionalProperties: false``, every property required) that vLLM's guided
decoding and a validator both accept; a value that may be absent is ``anyOf [type, null]``. No coordinates are ever asked
for: the model names places, rooms, anchors and storeys, never numbers of the drawing (CLAUDE.md, hypothesise then
verify).
"""
from __future__ import annotations

from typing import Optional

# --------------------------------------------------------------------------------------------------------- the kinds
Q1, Q2, Q3, Q4, Q5, Q6, Q7, Q8, Q9 = ("region_class", "storey", "same_or_two", "stacking", "wall_or_notation",
                                      "opening_type", "stair", "completion", "rooms")
KINDS = (Q1, Q2, Q3, Q4, Q5, Q6, Q7, Q8, Q9)
KIND_NUMBER = {k: f"Q{i + 1}" for i, k in enumerate(KINDS)}

REGION_CLASSES = ("floor_plan", "section", "elevation", "site_plan", "detail", "legend", "title_block", "table", "other")
RELATIONS = ("same_storey_drawn_twice", "revision_of_one_storey", "two_storeys")
ANCHOR_KINDS = ("grid_axis", "stair", "lift_shaft", "named_room", "other")
PLACEMENTS = ("same_place", "shifted", "mirrored", "rotated", "unclear")
LINE_CLASSES = ("wall", "double_wall_one", "notation", "furniture", "stair", "railing", "other")
OPENING_TYPES = ("door", "window", "balcony_door", "opening", "closed_wall", "lift_door")
STAIR_KINDS = ("straight", "L", "U", "winder", "spiral", "ramp", "not_a_stair")
UNDER = ("slab", "void", "terrace_open_to_sky", "nothing_drawn")
STEPS = ("yes", "no", "no_door")

REASON = {"type": "string"}


def obj(**props) -> dict:
    """A closed object: every property required."""
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def enum(values) -> dict:
    return {"type": "string", "enum": list(values)}


def nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


SCHEMAS = {
    Q1: obj(region_class=enum(REGION_CLASSES), reason=REASON),
    Q2: obj(storey_name={"type": "string"}, elevation_m=nullable({"type": "number"}),
            repeat_of=nullable({"type": "integer"}), reason=REASON),
    Q3: obj(relation=enum(RELATIONS), reason=REASON),
    Q4: obj(shared_anchors={"type": "array", "items": obj(kind=enum(ANCHOR_KINDS), name={"type": "string"})},
            upper_plan_placement=enum(PLACEMENTS), reason=REASON),
    Q5: obj(line_class=enum(LINE_CLASSES), reason=REASON),
    Q6: obj(opening_type=enum(OPENING_TYPES), reason=REASON),
    Q7: obj(stair_kind=enum(STAIR_KINDS), climbs_toward={"type": "string"},
            connects={"type": "array", "items": {"type": "string"}}, reason=REASON),
    Q8: obj(under=enum(UNDER), door_steps_onto=enum(STEPS), reason=REASON),
    Q9: obj(room_count={"type": "integer"}, room_names={"type": "array", "items": {"type": "string"}}, reason=REASON),
}

# The answer fields a truth or a score compares (everything but the free text ``reason``).
FIELDS = {k: [p for p in s["properties"] if p != "reason"] for k, s in SCHEMAS.items()}

# The "no decision" answer of an arm that has nothing to say (the rules arm where the stored reading holds nothing at the
# place): schema-valid, marked ``abstained`` by the arm record, scored like any answer.
EMPTY_ANSWERS = {
    Q1: {"region_class": "other", "reason": "no reading"},
    Q2: {"storey_name": "", "elevation_m": None, "repeat_of": None, "reason": "no reading"},
    Q3: {"relation": "two_storeys", "reason": "no reading"},
    Q4: {"shared_anchors": [], "upper_plan_placement": "unclear", "reason": "no reading"},
    Q5: {"line_class": "other", "reason": "no reading"},
    Q6: {"opening_type": "closed_wall", "reason": "no reading"},
    Q7: {"stair_kind": "not_a_stair", "climbs_toward": "", "connects": [], "reason": "no reading"},
    Q8: {"under": "nothing_drawn", "door_steps_onto": "no_door", "reason": "no reading"},
    Q9: {"room_count": 0, "room_names": [], "reason": "no reading"},
}

_RULES = ("Answer only from what the drawing shows. Never give coordinates or numbers read off the picture: name "
          "places, rooms, anchors and storeys as the drawing writes them. Give a short reason (one sentence) quoting "
          "the drawn text or the symbol that decided it. Answer with the JSON object only.")

QUESTIONS = {
    Q1: ("Image 1 is one region of a sheet of an architect's CAD drawing set, drawn from the DXF. Which kind of region is "
         "it? Classes: floor_plan (a plan of one storey), section (a vertical cut through the building), elevation (a "
         "facade view), site_plan (plot, garden, street, the building's roof outline), detail (a construction detail), "
         "legend (symbol key or notes), title_block (a sheet frame's title box), table (a schedule), other."),
    Q2: ("Image 1 is a floor-plan region of a drawing set. Give the storey it shows: its name as written on the drawing "
         "(title text), its elevation mark in metres if one is written for it (else null), and whether it is a repeat "
         "(a copy or the same storey drawn again) of another plan region of the same sheet: image 2 shows the other "
         "plan regions of the sheet as numbered thumbnails; give the number of the one it repeats, or null if it "
         "repeats none."),
    Q3: ("Images 1 and 2 are two floor-plan regions of one drawing set whose elevation marks are close together. Are "
         "they: same_storey_drawn_twice (one storey drawn two times, e.g. two copies of a sheet), "
         "revision_of_one_storey (one storey, the second plan a later or changed version of the first), or "
         "two_storeys (two different storeys, one above the other)?"),
    Q4: ("Images 1 and 2 are the plans of two neighbouring storeys (image 1 the lower, image 2 the upper). Name the "
         "anchors both plans share that fix how the upper plan lies on the lower one: grid axis labels (name them as "
         "written), the stair, the lift shaft, a named room (name it as written). Then say whether the upper plan is "
         "drawn in the same place as the lower, shifted, mirrored, or rotated, or unclear. Never give coordinates."),
    Q5: ("Image 1 is a crop of a plan. One set of lines is highlighted in red. What is it? wall (a wall's face or "
         "centre line, hatched wall), double_wall_one (the two faces of ONE wall drawn as two lines), notation "
         "(a dimension, hatch, grid line, frame, text underline or similar), furniture, stair, railing, other."),
    Q6: ("Image 1 is a crop of a plan. The red ring marks a gap or a symbol in a wall line. What is it? door, window, "
         "balcony_door (a glazed door to a balcony or terrace), opening (a doorless passage), closed_wall (nothing: the "
         "wall is solid there), lift_door."),
    Q7: ("Image 1 is a crop of a plan. The red ring marks a stair (or what may be one). Give its kind (straight, L, U, "
         "winder, spiral, ramp, or not_a_stair), where its up arrow points (the named room, or the side of the "
         "drawing: top, bottom, left, right) and the storeys it connects, as named on the drawing."),
    Q8: ("Image 1 is a crop of a plan. The red ring marks a room, balcony or terrace area. What is under it, as the "
         "drawing shows: slab (a built floor), void (an opening in the floor), terrace_open_to_sky (outdoor floor, no "
         "roof), nothing_drawn? And does a door drawn at its edge step onto something there (yes / no), or is no door "
         "drawn at its edge (no_door)?"),
    Q9: ("Image 1 is a crop of a plan. The red ring marks an area. How many separate rooms does the drawing show inside "
         "it, and what are their names as written?"),
}


def prompt_of(kind: str, context: Optional[str] = None) -> str:
    """The text of one item: the question, the item's context line (what the images are), the rules."""
    parts = [QUESTIONS[kind]]
    if context:
        parts.append(context)
    parts.append(_RULES)
    return "\n\n".join(parts)


# -------------------------------------------------------------------------------------------------------------- checks
_FORBIDDEN = ("minimum", "maximum", "pattern", "minLength", "maxLength", "minItems", "maxItems", "format", "$ref",
              "oneOf", "allOf", "not")


def strict_errors(schema: dict, path: str = "") -> list:
    """Why ``schema`` is not strict JSON for guided decoding: an object that is open or leaves a property optional, a
    keyword the servers do not all support. Empty list = strict."""
    errs: list = []
    if not isinstance(schema, dict):
        return [f"{path or '<root>'}: not an object"]
    for k in _FORBIDDEN:
        if k in schema:
            errs.append(f"{path or '<root>'}: keyword {k!r} not allowed")
    if schema.get("type") == "object":
        props = schema.get("properties") or {}
        if schema.get("additionalProperties") is not False:
            errs.append(f"{path or '<root>'}: additionalProperties is not false")
        if sorted(schema.get("required") or []) != sorted(props):
            errs.append(f"{path or '<root>'}: required is not every property")
        for name, sub in props.items():
            errs += strict_errors(sub, f"{path}/{name}")
    if schema.get("type") == "array":
        if "items" not in schema:
            errs.append(f"{path or '<root>'}: array without items")
        else:
            errs += strict_errors(schema["items"], f"{path}[]")
    for sub in schema.get("anyOf") or []:
        errs += strict_errors(sub, f"{path}|")
    return errs


def validate(kind: str, answer) -> list:
    """Violations of ``answer`` against the schema of ``kind`` (empty = valid)."""
    import jsonschema
    v = jsonschema.Draft202012Validator(SCHEMAS[kind])
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
            for e in sorted(v.iter_errors(answer), key=lambda e: [str(p) for p in e.absolute_path])]
