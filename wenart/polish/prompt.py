"""Polish prompt of one view (docs/milestone5.md §3.5).

What: one English paragraph, no negative prompt (guidance 0 for Z-Image-Turbo):

    "Photorealistic interior photograph of a {room words} in {family} style.
    {wall words} walls, {floor words} floor{, furniture list}. {mood} light
    through the windows, soft natural shadows, realistic materials and
    textures, sharp focus, {lens} mm lens."

Where the words come from (nothing is guessed; every fallback is listed in
``warnings``):

- room words: the room type of the building JSON (``ROOM_WORDS``);
- family: the profile's ``family`` (Milestone 7) or, for older profiles,
  the style family word of its ``source_text``
  (``wenart.style.profile.match_text``); no family word -> the "in ... style"
  part is left out;
- wall / floor words: the slugs of the rendered style profile, the wet-room
  slots for bathrooms, WCs and kitchens (as the scene builder does), through
  ``MATERIAL_WORDS``; Milestone 10: the walls' ``colour`` (a phrase of
  ``wenart.style.colours``, "warm greige walls": ``surface_words``) and, in a room
  type the profile's ``wall_accent`` names, "one <colour> <material> accent
  wall" (``accent_words``); a lamps-on mood (``vocabulary.LIGHTING[mood]
  ["lamps_on"]``) says the light comes from the lamps;
- mood: ``style_profile.lighting.mood`` through ``MOOD_WORDS``;
- lens: the view's own camera ``lens_mm`` (Milestone 8: 18 or 16 mm for
  searched cameras, the brief's ``render.lens_mm`` when it sets one; the
  M5-M7 prompts said 24 mm); without a lens the prompt names none and a
  warning says so;
- furniture list: the own-room required and optional furniture of the view
  (``wenart.vision_check.expected.expected_view``), largest first,
  deduplicated types, at most 8. Pieces of type ``unknown`` or status
  ``unverified`` are left out: their type is not known, so naming one would
  push the model towards a guess.

The tables cover every slug of ``wenart.style.vocabulary`` (MATERIALS,
FURNITURE_MATERIALS, LIGHTING moods, STYLE_FAMILIES) and every room and
furniture type of the building schema; tests check that, so a new slug
without words fails a test instead of reaching a prompt as a raw slug.

Round P1 (14 Dec 2026, phase 3 of docs/roadmap_structure.md; ``phase3=True``, off by default here, on in the runner by
``polish.phase3``): the polish is strong enough to change the look, so the prompt says what a real photograph of the place
shows. Exterior: the style's facade scheme by name (``exterior_looks.facade.scheme`` of the scene manifest: the base cladding
on the lower storeys, the accent cladding), then the context a real site has (a street in front with pavement and kerb,
neighbouring buildings of the same scale, a few parked cars, one or two people, trees and real grass, a real sky with
clouds, sun by the mood). Interior: the room type's words and real daylight through the windows. Both end on realism words
(natural colours, weathered real materials with fine texture). The negative list (``NEGATIVE_WORDS``) is recorded in the
prompt record with ``negative_applied: false``: Z-Image-Turbo runs with guidance 0.0, where a negative prompt does nothing,
so what the list forbids is said in the positive words instead. Every word comes from the tables of this module and
``wenart.style.vocabulary``; no project word.

Milestone 10 (docs/milestone10.md §4; track F): the wall and floor words
carry the profile's colour phrase where the slot has one ("warm greige
smooth painted walls"; a slug never carries a colour, §1.6b row 14); a
child's room (``room_subtype``) has its own room words; ``decor`` (decor
types of the view, optional) adds up to ``MAX_DECOR`` of ``DECOR_WORDS``
after the furniture. Both are optional arguments, so a caller without them
gets the Milestone 9 prompt.
"""
from __future__ import annotations

from typing import Optional

from wenart.style import vocabulary as VOC

MAX_FURNITURE = 8
MAX_DECOR = 4                     # Milestone 10: decor words after the furniture

# Room types of wenart/schema/building.schema.json.
ROOM_WORDS: dict[str, str] = {
    "living": "living room",
    "bedroom": "bedroom",
    "kitchen": "kitchen",
    "bathroom": "bathroom",
    "wc": "small toilet room",
    "hall": "hallway",
    "balcony": "balcony",
    "storage": "storage room",
    "dining": "dining room",          # Milestone 7 (docs/milestone7.md §6.5)
    "prayer": "prayer room",
    "stair": "stair hall",
    "shaft": "shaft",
    "garage": "garage",               # 4 Nov 2026 (UL320): GARAJ, carport
    "technical": "technical plant room",   # 4 Nov 2026 (UL321): boiler or heating room
    "porch": "covered entrance porch",     # 27 Nov 2026 (R08): an open porch under the slab above
    "terrace": "open roof terrace",        # 13 Dec 2026 (S2 review): open_ring's band under the open sky
    "void": "open space under the eaves",  # 13 Dec 2026 (S2 review): open_ring's band under a closed roof, no floor
    "other": "room",
    "unknown": "room",
}

# Style family keywords of vocabulary.STYLE_FAMILIES.
FAMILY_WORDS: dict[str, str] = {
    "scandinavian": "Scandinavian",
    "japandi": "Japandi",
    "modern minimal": "modern minimalist",
    "minimal": "minimalist",
    "modern": "modern",
    "industrial": "industrial",
    "mediterranean": "Mediterranean",
    "classic": "classic",
    "rustic": "rustic",
}

# Material slugs of vocabulary.MATERIALS and vocabulary.FURNITURE_MATERIALS,
# written to be followed by "walls" or "floor".
MATERIAL_WORDS: dict[str, str] = {
    "wood_oak_light": "light oak wood",
    "wood_walnut": "dark walnut wood",
    "wood_parquet": "herringbone parquet",
    "concrete_polished": "polished concrete",
    "terracotta": "terracotta tile",
    "marble": "white marble",
    "tiles_light": "light ceramic tile",
    "carpet": "carpet",
    "plaster_white": "white plaster",
    "plaster_cream": "cream plaster",
    "plaster_charcoal": "charcoal grey plaster",
    "plaster_exterior": "grey exterior plaster",
    "brick": "exposed red brick",
    "wood_panel": "dark wood panelled",
    "painted_wood_white": "white painted wood",
    "painted_metal_white": "white painted metal",
    "fabric_linen": "natural linen",
    "fabric_white": "white fabric",
    # 29 Oct 2026 (UL121): the bedding's procedural fabrics; 30 Oct 2026 (UL138): the towels' terry cloth
    "fabric_cotton": "cotton percale", "fabric_velvet": "velvet", "fabric_knit": "chunky knit",
    "fabric_boucle": "boucle", "fabric_wool": "wool", "fabric_houndstooth": "houndstooth wool",
    "fabric_stripe": "striped wool", "fabric_herringbone": "herringbone wool", "fabric_terry": "terry cloth",
    # 1 Nov 2026 (UL236): the bedding's variants
    "fabric_sateen": "cotton sateen", "fabric_waffle": "waffle weave cotton", "fabric_chunky_knit": "chunky hand knit",
    "ceramic_white": "white ceramic",
    "steel_brushed": "brushed steel",
    "stone_worktop": "dark stone",
    "rock_boulder": "natural boulder",               # 1 Nov 2026 (UL248, UL249): the landscape's boulders
    "lacquer_dark": "dark lacquered",
    "screen_black": "glossy black screen",            # 29 Oct 2026: a TV's, a laptop's or a monitor's screen
    "led_strip": "warm LED light strip",              # 29 Oct 2026 (UL114): the bathroom details' LED strips
    "plant_green": "green plant",
    "wood_veneer_oak": "light oak veneer",
    "wood_veneer_walnut": "walnut veneer",
    "mirror": "mirror glass",                    # Milestone 9: the mirror decor
    # Milestone 10 (docs/milestone10.md §4.3, §4.8; every slug of wenart/style/finishes.py). Colours are not in these words:
    # a slug never carries a colour, the profile's colour name is separate.
    # wall finishes
    "paint": "smooth painted",
    "lime_plaster": "soft lime plaster",
    "microcement": "polished microcement",
    "venetian_plaster": "glossy Venetian plaster",
    "wood_slat": "wood slat panelled",
    "stone_wall_ledgestone": "stacked ledgestone",
    "stone_wall_rubble": "rough rubble stone",
    "stone_wall_ashlar": "cut ashlar stone",
    "stone_wall_slate": "dark slate stone",
    "brick_red": "exposed red brick",
    "brick_white": "white painted brick",
    "brick_grey": "grey brick",
    "brick_reclaimed": "reclaimed mixed brick",
    "concrete_exposed": "exposed board-marked concrete",
    "wallpaper_stripe": "striped wallpapered",
    "wallpaper_botanical": "botanical wallpapered",
    "wallpaper_geometric": "geometric wallpapered",
    "wallpaper_check": "checked wallpapered",
    "wallpaper_herringbone": "herringbone wallpapered",
    "wallpaper_grasscloth": "grasscloth wallpapered",
    # wet walls and tile floors
    "tiles_subway": "subway tile",
    "tiles_large_porcelain": "large-format porcelain tile",
    "tiles_large_gloss": "glossy large-format porcelain tile",      # 29 Oct 2026 (K11): the modern kitchens' floor
    "tiles_zellige": "handmade zellige tile",
    "tiles_hexagon": "hexagon tile",
    "tiles_mosaic": "small mosaic tile",
    "tiles_cement": "matt cement tile",
    "marble_slab": "veined marble slab",
    # floors
    "wood_oak_natural": "natural oak",
    "wood_oak_whitewashed": "whitewashed oak",
    "wood_oak_smoked": "dark smoked oak",
    "wood_oak_grey": "grey oak",
    "wood_wide_plank": "wide plank wood",
    "wood_herringbone_light": "light herringbone parquet",
    "wood_herringbone_mid": "mid-tone herringbone parquet",
    "wood_herringbone_dark": "dark herringbone parquet",
    "wood_chevron_light": "light chevron parquet",
    "wood_chevron_mid": "mid-tone chevron parquet",
    "wood_chevron_dark": "dark chevron parquet",
    "wood_ash": "pale ash wood",
    "wood_bamboo": "bamboo",
    "terrazzo": "speckled terrazzo",
    "travertine": "honed travertine",
    "limestone": "pale limestone",
    "slate_floor": "dark slate",
    "vinyl": "smooth vinyl",
    "cork": "cork",
    "carpet_wool": "wool carpet",
    "sisal": "woven sisal",
    # window frames
    "pvc_white": "white PVC",
    "aluminium_anthracite": "anthracite aluminium",
    "steel_black": "black steel",
    "dark_bronze": "dark bronze metal",
    "oak": "oak",
    # exterior
    "render": "smooth render",
    "stone_cladding": "stone cladding",
    "wood_cladding": "timber cladding",
    "fibre_cement": "fibre cement board",
    "clay_tiles": "clay roof tile",
    "concrete_tiles": "concrete roof tile",
    "slate": "slate roof",
    "standing_seam": "standing seam metal",
    "green_roof": "green sedum roof",
    "paving": "concrete paving",
    "paving_stone": "natural stone paving",
    "gravel": "gravel",
    "grass": "green lawn",
    "decking": "composite decking",
    "asphalt": "asphalt road",                      # 30 Oct 2026 (UL162): the streets outside the plot
    "leather_tan": "tan leather",                   # 30 Oct 2026 (UL160): the holdall's leather
    "leather_black": "black leather",               # 31 Oct 2026: the holdall's black leather ...
    "thread_waxed": "tan stitching",                # ... and its stitching
    "lacquer_matte": "matte lacquered panels",      # 31 Oct 2026 (UL223): the built-in wardrobe's matte lacquer
    "melamine_linen": "linen-textured melamine",    # 1 Nov 2026 (UL246): the built-in wardrobe's inside
    "book_pages": "cream book pages",               # 30 Oct 2026 (UL154): a book's page block
    "fruit_red": "red apple skin", "fruit_orange": "orange peel", "fruit_yellow": "yellow lemon peel",
    "fruit_green": "green pear skin", "oil_amber": "golden olive oil", "cardboard": "brown cardboard",   # UL186
    "coffee_liquid": "black coffee",                # 30 Oct 2026 (UL213): the coffee in a mug
    # 31 Oct 2026: the bathroom's small items (bath_objects.SMALL_ITEM_KEYS)
    "glass_bottle_clear": "clear glass bottle", "glass_bottle_frosted": "frosted glass",
    "glass_bottle_amber": "amber glass bottle", "glass_bottle_smoke": "smoked glass",
    "liquid_scent": "golden perfume", "liquid_soap": "amber hand soap", "liquid_diffuser": "fragrance oil",
    "cotton_wool": "fluffy cotton wool", "soap_bar": "bar of soap", "stoneware_speckled": "speckled stoneware glaze",
    "rattan_reed": "rattan reeds", "rattan_cane": "woven rattan cane", "plant_leaf": "glossy green leaves",
    "rattan": "woven rattan",
    # furniture woods and handles
    "wood_veneer_oak_light": "light natural oak veneer",
    "wood_veneer_ash": "ash veneer",
    "wood_veneer_maple": "pale maple veneer",
    "wood_veneer_teak": "teak veneer",
    "wood_veneer_black_oak": "dark oak veneer",
    "wood_veneer_cherry": "cherry veneer",
    "metal_black": "black metal",
    "metal_brass": "brass",
}

# Lighting moods of vocabulary.LIGHTING, written to be followed by "light".
MOOD_WORDS: dict[str, str] = {
    "warm daylight": "Warm daytime",
    "cool daylight": "Cool daytime",
    "golden evening": "Golden evening",
    "overcast": "Soft overcast",
    "night": "Dim night",
    "bright noon": "Bright midday",              # Milestone 10 (docs/milestone10.md §4.9)
    "blue hour": "Cool blue-hour",
    "cloudy soft": "Soft cloudy",
    "interior evening": "Warm lamp-lit evening",
}

# Furniture types of the building schema (``unknown`` is never named).
FURNITURE_WORDS: dict[str, str] = {
    "bed_single": "single bed",
    "bed_double": "double bed",
    "sofa": "sofa",
    "armchair": "armchair",
    "table_dining": "dining table",
    "table_coffee": "coffee table",
    "desk": "desk",
    "chair": "chair",
    "wardrobe": "wardrobe",
    "kitchen_counter": "kitchen counter",
    "kitchen_island": "kitchen island",
    "fridge": "fridge",
    "stove": "stove",
    "sink_kitchen": "kitchen sink",
    "washbasin": "washbasin",
    "toilet": "toilet",
    "shower": "shower",
    "bathtub": "bathtub",
    "tv_unit": "TV unit",
    "bookshelf": "bookshelf",
    "nightstand": "nightstand",
    "dresser": "dresser",
    "washing_machine": "washing machine",
    # Milestone 7 (docs/milestone7.md §6.5): documented-only types.
    "stair": "staircase",
    "side_table": "side table",
    "floor_lamp": "floor lamp",
    "potted_plant": "potted plant",
    # Milestone 10 (docs/milestone10.md §1.1)
    "sofa_corner": "corner sofa",
    "chaise": "chaise longue",
    "ottoman": "ottoman",
    "bench": "bench",
    "bar_stool": "bar stool",
    "office_chair": "office chair",
    "console_table": "console table",
    "crib": "crib",
    "bunk_bed": "bunk bed",
    "sideboard": "sideboard",
    "shoe_cabinet": "shoe cabinet",
    "display_cabinet": "glass display cabinet",
    "tall_cabinet": "tall cabinet",
    "wall_cabinet": "wall cabinets",
}

# Decor types of the building schema (docs/milestone10.md §4.6; Milestone 8/9 types too), plural where several
# stand in a room.
DECOR_WORDS: dict[str, str] = {
    "cushion": "cushions", "book_set": "books", "plant": "potted plant", "rug": "rug", "wall_art": "framed wall art",
    "vase": "vase", "bowl": "bowl", "plant_small": "small plant", "table_lamp": "table lamp", "mirror": "wall mirror",
    "curtain": "linen curtains", "blind": "roller blind", "throw": "throw blanket", "books": "stacked books",
    "candle": "candles", "basket": "woven basket", "tray": "tray", "clock": "wall clock", "sculpture": "sculpture",
    "plant_large": "large indoor plant", "pendant_light": "pendant light", "ceiling_light": "ceiling light",
    # 28 Oct 2026: the kitchen worktop items (wenart.furniture.decor.kitchen_worktop_decor)
    "microwave": "countertop microwave", "kettle": "kettle", "coffee_machine": "coffee machine", "toaster": "toaster",
    "chopping_board": "chopping board", "utensil_pot": "utensil pot", "fruit_bowl": "fruit bowl",
    # 29 Oct 2026 (UL115, UL118): the worktop styling sets (wenart.blender.kitchen_details)
    "storage_jars": "glass storage jars", "plate_stack": "stacked plates and bowls",
    "cookware": "pots and pans on the hob", "cutting_boards": "wooden cutting boards", "oil_bottles": "oil bottles",
    "dried_grass_vase": "dried pampas grass in a vase", "coffee_station": "coffee station",
    "plate": "set table with plates", "glass": "glasses",            # 28 Oct 2026 (wenart.furniture.tabletop)
    # 29 Oct 2026 (wenart.furniture.tabletop.work_set): the desk's work set
    "laptop": "open laptop", "monitor": "computer monitor", "keyboard": "keyboard", "computer_mouse": "computer mouse",
    "stationery": "notebooks and a pen pot",                          # 30 Oct 2026 (UL164)
    "knife_block": "knife block", "pepper_mills": "salt and pepper mills",           # 30 Oct 2026 (UL212)
    "desk_organiser": "magazine file holder, desk clock and a small plant",       # 30 Oct 2026 (UL212)
    "mug": "ceramic coffee mug", "mug_on_books": "coffee mug on a stack of books",   # 30 Oct 2026 (UL213)
    "mug_pair": "two coffee mugs",
    "tv": "flat television",                                          # 29 Oct 2026 (UL99)
    # 29 Oct 2026 (wenart.furniture.bath_details, UL114, UL123, UL124): the bathroom's accessories
    "toilet_paper_holder": "toilet paper holder", "toilet_brush": "toilet brush", "towel_rail": "heated towel rail",
    "towel_shelf": "towel shelf", "towel_bar": "towel bar", "feature_panel": "feature wall panel",
    "cove_light": "cove light", "install_wall": "half-height installation wall with lit niches",   # UL205
    # 29 Oct 2026 (wenart.furniture.room_details, UL113, UL115): the reference photos' details
    "wall_niche": "lit wall niche with styled shelves", "intercom": "video intercom panel",
    "floor_vase": "floor vase with pampas grass", "art_leaning": "large art frame leaning on the wall",
    "bag": "weekend bag on the floor", "desk_wall_unit": "wall shelves and cabinets over the desk",
    # 30 Oct 2026 (wenart.furniture.salon_details, photo P16, UL153)
    "panel_wall": "handle-less full-height wall panels with a lit niche", "wall_discs": "black round wall discs",
}
# rooms[].room_subtype words (Milestone 10: a child's room holds cribs and bunk beds; 4 Nov 2026, UL305 / UL316: a
# common area of a building with several dwellings, a shared hall or a fire stair, with its own lobby finishes).
# ``{room}`` is the room type's words.
SUBTYPE_WORDS: dict[str, str] = {"child": "child's bedroom", "common": "communal {room} of an apartment building",
                                  "light_well": "open-air light well",   # 6 Nov 2026 (UL334): never furnished
                                  "air_shaft": "open-air air shaft"}     # 21 Nov 2026: an open-air void like a light well
# The room types a subtype applies to (a subtype not listed applies to every room type).
SUBTYPE_ROOM_TYPES: dict[str, tuple] = {"child": ("bedroom",)}

PROMPT_TAIL = "light through the windows, soft natural shadows, realistic materials and textures, sharp focus"
# Round P1 (phase 3): the tails with real daylight and the realism words (what the negative list forbids, said in the positive).
PHASE3_REALISM = "natural colours, realistic materials with fine surface texture and slight wear, sharp focus"
PHASE3_TAIL = f"real daylight falling through the windows, soft natural shadows, {PHASE3_REALISM}"
PHASE3_LAMPS_TAIL = ("light with the lamps switched on and the last real daylight outside the windows, soft natural "
                     f"shadows, {PHASE3_REALISM}")
# What a render looks like and a photograph does not (the user's words of 13 Dec 2026: flat, plastic, cartoon, an empty
# plane). Recorded per view; Turbo takes no negative prompt (guidance 0.0), see the module docstring.
NEGATIVE_WORDS = ("cartoon", "flat shading", "plastic look", "CGI render", "empty flat plane", "uniform untextured surfaces")
# First look 1A (Milestone 16, 18 Dec 2026): the prompt of a polish at full strength. It asks for a real photograph and
# keeps the project's style words (family, materials, mood, lens). ``build_prompt`` and ``build_exterior_prompt`` take
# ``photo=True`` for it.
PHOTO_INTERIOR_FIRST = "Interiors-magazine photograph of"
PHOTO_INTERIOR_TAIL = ("natural window light, real materials and fabrics with fine texture and slight wear, shot on a "
                       "full-frame camera, sharp focus")
PHOTO_INTERIOR_LAMPS_TAIL = ("lamps switched on and the last real daylight at the windows, real materials and fabrics with "
                             "fine texture and slight wear, shot on a full-frame camera, sharp focus")
PHOTO_EXTERIOR_FIRST = ("A real photograph of the built house by an architecture photographer, full-frame camera, natural "
                        "daylight")
PHOTO_EXTERIOR_CONTEXT = ("a real street in front of the plot with pavement and kerb, neighbouring buildings of the same "
                          "scale, a few parked cars, one or two people, mature trees, real planting and real grass")
PHOTO_EXTERIOR_TAIL = ("a real architectural photograph with real materials, real planting, street and sky, "
                       f"{PHASE3_REALISM}")


def _words(table: dict, key, what: str, warnings: list) -> Optional[str]:
    if key is None:
        return None
    if key in table:
        return table[key]
    warnings.append(f"no prompt words for {what} {key!r}; used the slug")
    return str(key).replace("_", " ")


def _slot(profile: dict, slot: str) -> Optional[str]:
    entry = (profile or {}).get(slot)
    if isinstance(entry, dict):
        return entry.get("material")
    return entry if isinstance(entry, str) else None


def style_family(profile: dict) -> Optional[str]:
    """The style family keyword (``vocabulary.STYLE_FAMILIES``) of the rendered profile, or None:
    the profile's ``family`` field (Milestone 7) when it names a family, else the old derivation."""
    from wenart.style.profile import match_text
    recorded = (profile or {}).get("family")
    if isinstance(recorded, str) and recorded in dict(VOC.STYLE_FAMILIES):
        return recorded
    text = (profile or {}).get("source_text")
    family = match_text(text)["family"] if isinstance(text, str) and text.strip() else None
    if family:
        return family
    names = dict(VOC.STYLE_FAMILIES)
    for term in (profile or {}).get("matched_terms") or []:
        word = str(term).split(":")[-1].strip().lower()
        if word in names:
            return word
    return None


def _slot_colour(profile: dict, slot: str) -> Optional[str]:
    entry = (profile or {}).get(slot)
    colour = entry.get("colour") if isinstance(entry, dict) else None
    return colour if isinstance(colour, str) and colour.strip() else None


def surfaces(profile: dict, room_type: Optional[str]) -> dict:
    """``{"walls": slug, "walls_colour": phrase | None, "floor": slug, "floor_colour": phrase | None, "wet": bool}``:
    the wet-room slots for bathrooms, WCs and kitchens; Milestone 10: the colour phrase of the slot that gave each
    material (None when it has none)."""
    wet = room_type in VOC.WET_ROOM_TYPES
    walls = _slot(profile, "wet_walls") if wet else None
    floor = _slot(profile, "wet_floor") if wet else None
    wall_slot = "wet_walls" if walls else "walls"
    floor_slot = "wet_floor" if floor else "floor"
    return {"walls": walls or _slot(profile, "walls"), "floor": floor or _slot(profile, "floor"), "wet": wet,
            "walls_colour": _slot_colour(profile, wall_slot), "floor_colour": _slot_colour(profile, floor_slot)}


# Milestone 10 (docs/milestone10.md §1.4, §4.1): finishes whose look is the colour itself. Words of this module's own
# (the style tables of ``MATERIAL_WORDS`` are another track's); a slug in ``MATERIAL_WORDS`` wins.
COLOUR_SURFACE_WORDS: dict[str, str] = {
    "paint": "painted",
    "lime_plaster": "lime plaster",
    "microcement": "microcement",
    "venetian_plaster": "polished Venetian plaster",
}
LAMPS_TAIL = ("light with the lamps switched on and the last daylight outside the windows, soft natural shadows, "
              "realistic materials and textures, sharp focus")


def colour_phrase(colour) -> Optional[str]:
    """A style colour phrase as prompt words: its canonical form when ``wenart.style.colours`` knows it ("Sage
    Green" -> "sage"), else the phrase as written, lower case (an unknown phrase is not guessed at)."""
    if not isinstance(colour, str) or not colour.strip():
        return None
    try:
        from wenart.style import colours as COL
        canonical = COL.canonical_phrase(colour)
    except (ImportError, AttributeError, TypeError, ValueError):
        canonical = None
    return str(canonical or colour).strip().lower().replace("_", " ")


def surface_words(slug, colour, what: str, warnings: list, table: Optional[dict] = None) -> Optional[str]:
    """Words of a wall finish with its colour in front: ``paint`` + "warm greige" -> "warm greige painted". The
    material words come from ``table`` (default ``MATERIAL_WORDS``), then ``COLOUR_SURFACE_WORDS``; a slug in
    neither is a warning and is used as plain words. A colour already inside the material words is not said
    twice."""
    if slug is None:
        words = None
    else:
        table = MATERIAL_WORDS if table is None else table
        words = table.get(slug) or COLOUR_SURFACE_WORDS.get(slug)
        if words is None:
            warnings.append(f"no prompt words for {what} {slug!r}; used the slug")
            words = str(slug).replace("_", " ")
    cw = colour_phrase(colour)
    if cw and words and cw not in words.lower():
        return f"{cw} {words}"
    return words or cw


def accent_words(profile: dict, room_type: Optional[str], warnings: list) -> Optional[str]:
    """``one terracotta painted accent wall`` when the profile's ``wall_accent`` names this room type, else None."""
    acc = (profile or {}).get("wall_accent")
    if not isinstance(acc, dict) or not acc.get("material"):
        return None
    if room_type not in (acc.get("room_types") or ()):
        return None
    words = surface_words(acc["material"], acc.get("colour"), "accent wall material", warnings)
    return f"one {words} accent wall" if words else None


def lamps_on(mood) -> bool:
    """True for a lighting mood whose lamps are on (``vocabulary.LIGHTING[mood]["lamps_on"]``, Milestone 10)."""
    entry = (VOC.LIGHTING or {}).get(mood) if mood is not None else None
    return bool(isinstance(entry, dict) and entry.get("lamps_on"))


def furniture_types(expected: Optional[dict], limit: int = MAX_FURNITURE) -> list[str]:
    """Own-room required/optional furniture types of an ``expected_view`` result, largest first, unique, <= limit."""
    if not expected:
        return []
    elements = sorted(expected.get("elements") or [], key=lambda e: -int(e.get("pixels") or 0))
    types: list[str] = []
    for e in elements:
        if e.get("kind") != "furniture" or not e.get("own_room") or e.get("role") not in ("required", "optional"):
            continue
        ftype = e.get("type")
        if not ftype or ftype == "unknown" or e.get("status") == "unverified" or e.get("type_unverified"):
            continue
        if ftype not in types:
            types.append(ftype)
        if len(types) >= limit:
            break
    return types


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def lens_words(lens_mm) -> Optional[str]:
    """``"18 mm lens"`` for a camera lens in mm (None for none or a non-positive value)."""
    if isinstance(lens_mm, bool) or not isinstance(lens_mm, (int, float)) or not float(lens_mm) > 0:
        return None
    return f"{float(lens_mm):g} mm lens"


def build_prompt(style_profile: dict, room_type: Optional[str], furniture: list[str],
                 lens_mm: Optional[float] = None, room_subtype: Optional[str] = None,
                 decor: Optional[list[str]] = None, phase3: bool = False, photo: bool = False) -> dict:
    """The prompt of one view and the words it was made from; ``lens_mm``: the view camera's own lens;
    Milestone 10: ``room_subtype`` (``child``) and ``decor`` (decor types of the view, deduplicated, at most
    ``MAX_DECOR``).

    Returns ``{"prompt", "room_type", "room_words", "family", "walls", "walls_colour", "accent", "floor",
    "floor_colour", "mood", "lamps_on", "furniture": [types], "decor": [types], "lens_mm", "warnings": [...]}``;
    ``phase3`` (round P1): the real-daylight tail with the realism words, and ``"phase3": True``, ``"negative"``
    (``NEGATIVE_WORDS``) and ``"negative_applied": False`` in the record; ``photo`` (first look 1A, Milestone 16): an
    interiors-magazine photograph with natural window light, real materials and fabrics (``"photo": True`` in the record;
    it also sets ``phase3``).
    """
    warnings: list[str] = []
    phase3 = bool(phase3 or photo)
    profile = style_profile or {}
    room = ROOM_WORDS.get(room_type or "unknown")
    if room is None:
        warnings.append(f"no prompt words for room type {room_type!r}; used 'room'")
        room = "room"
    if room_subtype and room_type in SUBTYPE_ROOM_TYPES.get(room_subtype, (room_type,)):
        room = (_words(SUBTYPE_WORDS, room_subtype, "room subtype", warnings) or room).format(room=room)
    family = style_family(profile)
    family_words = _words(FAMILY_WORDS, family, "style family", warnings)
    if family is None:
        warnings.append("no style family word in the rendered profile; prompt says no style")
    surf = surfaces(profile, room_type)
    wall_words = surface_words(surf["walls"], surf["walls_colour"], "wall material", warnings)
    accent = accent_words(profile, room_type, warnings)
    # Milestone 10: the floor slot's colour phrase in front of its words, as the walls' (said once).
    floor_words = surface_words(surf["floor"], surf["floor_colour"], "floor material", warnings)
    mood = ((profile.get("lighting") or {}).get("mood"))
    mood_words = _words(MOOD_WORDS, mood, "light mood", warnings)
    if mood is None:
        warnings.append("no light mood in the rendered profile; prompt says 'Natural light'")
        mood_words = "Natural"
    furniture = [f for f in furniture if f and f != "unknown"][:MAX_FURNITURE]
    furniture_words = [_words(FURNITURE_WORDS, f, "furniture type", warnings) for f in furniture]
    decor_types: list[str] = []
    for d in decor or []:
        if d and d not in decor_types:
            decor_types.append(d)
    decor_types = decor_types[:MAX_DECOR]
    decor_words = [_words(DECOR_WORDS, d, "decor type", warnings) for d in decor_types]

    first = (f"{PHOTO_INTERIOR_FIRST} {_article(room)} {room}" if photo
             else f"Photorealistic interior photograph of {_article(room)} {room}")
    if family_words:
        first += f" in {family_words} style"
    parts = []
    if wall_words:
        parts.append(f"{wall_words} walls")
    if accent:
        parts.append(accent)
    if floor_words:
        parts.append(f"{floor_words} floor")
    parts += furniture_words + decor_words
    sentences = [first + "."]
    if parts:
        second = ", ".join(parts)
        sentences.append(second[:1].upper() + second[1:] + ".")
    lens = lens_words(lens_mm)
    if lens is None:
        warnings.append("no camera lens for the view; prompt names no lens")
    if photo:
        tail = PHOTO_INTERIOR_LAMPS_TAIL if lamps_on(mood) else PHOTO_INTERIOR_TAIL
    elif phase3:
        tail = PHASE3_LAMPS_TAIL if lamps_on(mood) else PHASE3_TAIL
    else:
        tail = LAMPS_TAIL if lamps_on(mood) else PROMPT_TAIL
    sentences.append((f"{mood_words} light, {tail}" if photo else f"{mood_words} {tail}")
                     + (f", {lens}." if lens else "."))
    out = {"prompt": " ".join(sentences), "room_type": room_type, "room_words": room, "family": family,
           "walls": surf["walls"], "walls_colour": surf["walls_colour"], "accent": accent, "floor": surf["floor"],
           "floor_colour": surf["floor_colour"], "mood": mood, "lamps_on": lamps_on(mood), "furniture": furniture,
           "decor": decor_types, "lens_mm": float(lens_mm) if lens else None, "warnings": warnings}
    if phase3:
        out.update(phase3=True, negative=list(NEGATIVE_WORDS), negative_applied=False)
    if photo:
        out["photo"] = True
    return out


# --------------------------------------------------------------------------
# Exterior views (Milestone 10, docs/milestone10.md §3.3 items 3 and 5, §4.8)
# --------------------------------------------------------------------------
#
# What: the prompt of an exterior view is built from the outside looks the build resolved
# (``scene manifest exterior_looks``: per slot ``{material, colour, source, assumed, reason}``), not from the
# interior profile: "Photorealistic architectural photograph of a house exterior in {family} style, seen
# {view}. {colour} {facade words} facade, {roof words} roof, {frame words} window frames, {paving} and {garden}.
# {mood} sunlight under a clear sky, soft natural shadows, realistic materials and textures, sharp focus,
# {lens} mm lens."
#
# Why: the interior tables say "walls" and "floor"; an outside view needs facade, roof, frames and ground, and
# its light comes from the sky, not "through the windows".
#
# How: slugs of ``wenart.blender.exterior`` (the E-owned ``EXTERIOR_WORDS`` / ``EXTERIOR_FALLBACK``) and of the
# M10 vocabulary go through the tables below; ``brick_*``, ``painted:<colour>`` and ``render:<colour>`` are
# built from their colour word; a slug the tables do not know is used as plain words and listed in ``warnings``
# (never silently), exactly as the interior prompt does.

# Material slugs of the outside slots, written to be followed by "facade", "roof", "window frames" or the like.
EXTERIOR_MATERIAL_WORDS: dict[str, str] = {
    # facade
    "render": "smooth rendered",
    "plaster_exterior": "grey exterior plaster",
    "fibre_cement": "fibre-cement board",
    "stone_cladding": "natural stone clad",
    "wood_cladding": "timber clad",
    "concrete_exposed": "exposed concrete",
    "brick": "exposed red brick",
    "brick_red": "red brick",
    "paint": "painted",
    "microcement": "microcement",
    # roof
    "clay_tiles": "clay tile",
    "concrete_tiles": "concrete tile",
    "slate": "slate",
    "standing_seam": "standing-seam metal",
    "green_roof": "green sedum",
    # window frames and doors
    "pvc": "white PVC",
    "pvc_white": "white PVC",
    "aluminium": "aluminium",
    "aluminium_anthracite": "anthracite aluminium",
    "steel": "steel",
    "steel_black": "black steel",
    "dark_bronze": "dark bronze",
    "oak": "oak",
    "glass": "glass",
    # ground
    "paving": "concrete paver",
    "gravel": "gravel",
    "decking": "timber decking",
    "stone": "natural stone",
    "grass": "lawn",
    "concrete": "concrete",
    "soil": "bare soil",
}
# The noun that follows the words of a slot.
EXTERIOR_SLOT_NOUN: dict[str, str] = {
    "facade": "facade",
    "roof": "roof",
    "window_frame": "window frames",
    "door": "front door",
    "paving": "paving",
    "garden": "garden",
}
# Slots named in the prompt, in this order (the door and the ground are short clauses at the end).
EXTERIOR_PROMPT_SLOTS = ("facade", "roof", "window_frame", "door", "paving", "garden")
# Lighting moods of vocabulary.LIGHTING, written for an outside view (sun and sky, not "through the windows").
EXTERIOR_MOOD_WORDS: dict[str, str] = {
    "warm daylight": "Warm daytime sunlight under a clear sky",
    "cool daylight": "Cool daytime sunlight under a clear sky",
    "golden evening": "Golden evening sunlight low over the roofs",
    "overcast": "Soft overcast daylight under a grey sky",
    "night": "Dim night light with a dark blue sky",
    "bright noon": "Bright noon sunlight under a clear sky",
    "blue hour": "Soft blue-hour light after sunset",
    "cloudy soft": "Soft cloudy daylight under a pale sky",
    "interior evening": "Dusk light with warm lamps lit behind the windows",
}
EXTERIOR_TAIL = "soft natural shadows, realistic materials and textures, sharp focus"
# Round P1 (phase 3): the tail of a real photograph, and the context of a real site (see the module docstring).
PHASE3_EXTERIOR_TAIL = f"soft natural shadows, a real photograph, {PHASE3_REALISM}"
PHASE3_CONTEXT = ("a real street in front of the plot with pavement and kerb, neighbouring buildings of the same scale, "
                  "a few parked cars, one or two people on the pavement, mature trees and real grass")
PHASE3_NIGHT_MOODS = ("night", "blue hour", "interior evening")     # no sun, no clouds, no people in the light
# Sun and sky for the phase-3 exterior prompt, by the style's lighting mood: a clear-day mood gets the late-afternoon sun
# of the render's sun (35 degrees up) and a real sky with clouds; the other moods keep their own words.
PHASE3_SUN_MOODS = ("warm daylight", "cool daylight", "bright noon", None)
PHASE3_SUN_WORDS = "Warm late-afternoon sunlight under a real sky with soft clouds"
PHASE3_SKY_SUFFIX = {"overcast": " and a real sky of layered clouds", "cloudy soft": " and a real sky of layered clouds",
                     "golden evening": " and a real sky with soft clouds"}
# Camera views of the scene manifest (``view``): how the picture is taken.
EXTERIOR_VIEW_WORDS: dict[str, str] = {
    "corner": "from a corner of the plot at eye level, two facades in view",
    "aerial": "in a three-quarter aerial view from above, roof and two facades in view",
    "elevation": "straight on from the front, one facade in view",
}
EXTERIOR_DEFAULT_VIEW = "from outside, two facades in view"


def exterior_material_words(slug, colour=None, warnings: Optional[list] = None) -> Optional[str]:
    """The words of one outside material slug (plus its colour name), or None for no slug.

    ``brick_<variant>`` -> "<variant> brick", ``painted:<colour>`` -> "<colour> painted", ``render:<colour>`` ->
    "<colour> smooth rendered"; a plain slug goes through ``EXTERIOR_MATERIAL_WORDS``, then the interior
    ``MATERIAL_WORDS`` (a window frame or door that takes the inside look). A slug no table knows is used as plain
    words and listed in ``warnings``. The colour name goes in front unless the material words already hold it."""
    if not slug:
        return None
    slug = str(slug)
    inline = None
    if slug in EXTERIOR_MATERIAL_WORDS:
        words = EXTERIOR_MATERIAL_WORDS[slug]
    elif slug.startswith("painted:") or slug.startswith("render:"):
        head, _, tail = slug.partition(":")
        inline = tail.replace("_", " ").strip() or None
        words = "painted" if head == "painted" else "smooth rendered"
    elif slug.startswith("brick_"):
        words = slug[len("brick_"):].replace("_", " ") + " brick"
    elif slug in MATERIAL_WORDS:
        words = MATERIAL_WORDS[slug]
    else:
        if warnings is not None:
            warnings.append(f"no prompt words for exterior material {slug!r}; used the slug")
        words = slug.replace("_", " ").replace(":", " ")
    name = inline or (str(colour).replace("_", " ").strip() if colour else None)
    if name and name.lower() not in words.lower():
        words = f"{name} {words}"
    return words


def exterior_mood_words(mood, warnings: Optional[list] = None) -> str:
    """The light sentence start for a lighting mood of the style profile (``EXTERIOR_MOOD_WORDS``; a mood only
    ``MOOD_WORDS`` knows becomes "<words> light"; no mood = "Natural daylight", listed in ``warnings``)."""
    if mood is None:
        if warnings is not None:
            warnings.append("no light mood in the rendered profile; exterior prompt says 'Natural daylight'")
        return "Natural daylight under a clear sky"
    if mood in EXTERIOR_MOOD_WORDS:
        return EXTERIOR_MOOD_WORDS[mood]
    if mood in MOOD_WORDS:
        return f"{MOOD_WORDS[mood]} light"
    if warnings is not None:
        warnings.append(f"no prompt words for light mood {mood!r}; used the slug")
    return f"{str(mood).replace('_', ' ').capitalize()} light"


def exterior_look_words(looks: Optional[dict], warnings: list) -> dict:
    """``{slot: words}`` of the outside looks (a scene manifest ``exterior_looks`` block) for the slots of
    ``EXTERIOR_PROMPT_SLOTS``, with the slot noun ("smooth rendered facade"). A slot without a look is left out;
    a non-dict entry is a warning."""
    out: dict = {}
    for slot in EXTERIOR_PROMPT_SLOTS:
        look = (looks or {}).get(slot)
        if look is None:
            continue
        if not isinstance(look, dict):
            warnings.append(f"exterior look {slot!r} is not a record; left out of the prompt")
            continue
        words = exterior_material_words(look.get("material"), look.get("colour"), warnings)
        if words:
            out[slot] = f"{words} {EXTERIOR_SLOT_NOUN[slot]}"
    return out


def facade_scheme_words(exterior_looks: Optional[dict], warnings: list) -> Optional[str]:
    """The style's facade scheme by name ("stacked ledgestone walls on the base storeys and timber clad walls as accents"),
    from ``exterior_looks.facade.scheme`` of the scene manifest (``base``, ``accent`` slugs of the scheme the build used);
    None when the facade came from the documents (no scheme) or the scheme names no cladding. A cladding that is the facade's
    own material is not said twice."""
    facade = (exterior_looks or {}).get("facade")
    scheme = facade.get("scheme") if isinstance(facade, dict) else None
    if not isinstance(scheme, dict):
        return None
    own = exterior_material_words(facade.get("material"), None) if facade.get("material") else None
    parts = []
    for key, where in (("base", "on the base storeys"), ("accent", "as accents")):
        slug = scheme.get(key)
        words = exterior_material_words(slug, None, warnings) if slug else None
        if words and words != own:
            parts.append(f"{words} walls {where}")
    return " and ".join(parts) if parts else None


def phase3_sun_words(mood) -> Optional[str]:
    """The light sentence start of the phase-3 exterior prompt for a clear-day mood (None: use the mood's own words)."""
    return PHASE3_SUN_WORDS if mood in PHASE3_SUN_MOODS else None


def build_exterior_prompt(style_profile: dict, exterior_looks: Optional[dict], lens_mm: Optional[float] = None,
                          view: Optional[str] = None, phase3: bool = False, photo: bool = False) -> dict:
    """The prompt of one exterior view and the words it was made from.

    ``exterior_looks``: the scene manifest's block (``{slot: {material, colour, ...}}``); ``view``: the camera's
    ``view`` (corner / aerial / elevation, else a neutral phrase); ``lens_mm``: the camera's own lens.

    Returns ``{"prompt", "view_kind": "exterior", "view", "family", "mood", "looks": {slot: words}, "lens_mm",
    "warnings": [...]}``; ``phase3`` (round P1): the facade scheme by name (``scheme``), the site context (``context``), the
    real-photograph tail, and ``"phase3": True``, ``"negative"`` and ``"negative_applied": False``; ``photo`` (first look
    1A, Milestone 16, implies ``phase3``): the words of an architecture photographer's photograph of the built house, with
    a real street, real planting and a real sky (``"photo": True`` in the record)."""
    warnings: list[str] = []
    phase3 = bool(phase3 or photo)
    profile = style_profile or {}
    family = style_family(profile)
    family_words = _words(FAMILY_WORDS, family, "style family", warnings)
    if family is None:
        warnings.append("no style family word in the rendered profile; exterior prompt says no style")
    mood = ((profile.get("lighting") or {}).get("mood"))
    mood_words = exterior_mood_words(mood, warnings)
    if not exterior_looks:
        warnings.append("no exterior looks in the scene manifest; the prompt names no material")
    words = exterior_look_words(exterior_looks, warnings)
    view_words = EXTERIOR_VIEW_WORDS.get(view) if view else None
    if view and view_words is None:
        warnings.append(f"no prompt words for exterior view {view!r}; used a neutral phrase")
    first = PHOTO_EXTERIOR_FIRST if photo else "Photorealistic architectural photograph of a house exterior"
    if family_words:
        first += f", in {family_words} style" if photo else f" in {family_words} style"
    first += f", seen {view_words or EXTERIOR_DEFAULT_VIEW}."
    sentences = [first]
    building = [words[s] for s in ("facade", "roof", "window_frame") if s in words]
    scheme = facade_scheme_words(exterior_looks, warnings) if phase3 else None
    if building:
        if scheme:
            building[0] = f"{building[0]} ({scheme})" if "facade" in words else building[0]
        second = ", ".join(building)
        sentences.append(second[:1].upper() + second[1:] + ".")
    ground = [words[s] for s in ("door", "paving", "garden") if s in words]
    if ground:
        third = ", ".join(ground)
        sentences.append(third[:1].upper() + third[1:] + ".")
    context = None
    if phase3 and mood not in PHASE3_NIGHT_MOODS:
        context = PHOTO_EXTERIOR_CONTEXT if photo else PHASE3_CONTEXT
        sentences.append(context[:1].upper() + context[1:] + ".")
    lens = lens_words(lens_mm)
    if lens is None:
        warnings.append("no camera lens for the view; prompt names no lens")
    if phase3:
        light = phase3_sun_words(mood) or mood_words
        if mood in PHASE3_SKY_SUFFIX:
            light += PHASE3_SKY_SUFFIX[mood]
        tail = PHOTO_EXTERIOR_TAIL if photo else PHASE3_EXTERIOR_TAIL
        sentences.append(f"{light}, {tail}" + (f", {lens}." if lens else "."))
    else:
        sentences.append(f"{mood_words}, {EXTERIOR_TAIL}" + (f", {lens}." if lens else "."))
    out = {"prompt": " ".join(sentences), "view_kind": "exterior", "view": view, "family": family, "mood": mood,
           "looks": words, "lens_mm": float(lens_mm) if lens else None, "warnings": warnings}
    if phase3:
        out.update(phase3=True, scheme=scheme, context=context, negative=list(NEGATIVE_WORDS), negative_applied=False)
    if photo:
        out["photo"] = True
    return out
