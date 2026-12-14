"""Project brief with its defaults (docs/milestone5.md §1.1, §6).

What: ``load_brief(project_dir)`` reads ``<project_dir>/brief.yaml`` and
fills every key the brief does not set from the ``brief:`` block of
``wenart/defaults.yaml`` (``empty_rooms``, ``decor``, ``polish``,
``style_photos``, ``ceiling_height``, ``render``; Milestone 10:
``slab_thickness``, ``furnished_rooms``, ``furnished_rooms_keep``,
``furnished_rooms_keep_size``, ``variants``, ``failed_levels``, ``site``,
``exterior``, ``render.exterior_views``, ``render.twin_rooms``). It returns
``{"values": dict, "assumed": [keys], "path": str | None, "warnings": [str]}``:

- ``values``: one dict with every brief key: the brief's own keys (also
  those the defaults do not know, such as ``style`` / ``styles``) and the
  defaults for the rest. Nested blocks (``render:``) are merged key by key.
- ``assumed``: the keys whose value came from the defaults, nested ones as
  dotted paths (``render.samples``), in the order of ``defaults.yaml``.
  Readers that use an assumed value say so in their output (CLAUDE.md:
  nothing silent).
- ``warnings``: a brief value of the wrong type (``polish: "no"``) is not
  used: the default is taken, the key is listed as assumed and the warning
  says why. A missing ``brief.yaml`` gives the defaults and one warning.
  Keys with a value rule of their own (``VALUE_RULES``) are checked by it
  instead of by the default's type: ``render.lens_mm`` (Milestone 8) is
  ``auto`` (the default: 18 mm, 16 mm in narrow rooms) or a number from 14
  to 35 (mm); anything else is reported and the default is used.

Milestone 11 (docs/milestone11.md §17, the user's decisions of 9 Oct 2026): ``markers_in_final`` (D3, default
false: no unverified stripes in any render), ``roof_terraces`` (D5: ``auto`` | ``cut`` | ``closed``) and
``site_options.front_court`` (D6: ``auto`` | ``yes`` | ``no``; YAML reads a bare yes / no as a boolean, both
spellings are taken). ``site`` stays the word ``full`` / ``ground`` every M10 reader expects; a brief that writes
``site: {mode: full, front_court: yes}`` (the contract's ``site.front_court``) is read as ``site: full`` plus
``site_options: {front_court: yes}`` (``split_site``); ``front_court(brief)`` reads either.

Why one loader: the brief stored in ``building.project.brief`` is the brief
at ingest/layout time and can be stale (docs/milestone5.md §1.1), so the
Milestone 5 readers (polish, vision check, report) load ``brief.yaml``
through this module, usually via ``wenart.views.project_paths``.

Milestone 13 (docs/milestone13.md §13.2 T5, §13.3): ``library.licence_mode`` (D1: ``commercial`` | ``relaxed``) and
``render.white_balance_k`` (K5: null = one whitepoint per project metered on the first interior camera, the render
stage's ``--white-balance project``; a number from 1800 to 100000 K locks that whitepoint to a colour temperature,
``--white-balance kelvin:K``). ``white_balance_k(brief)`` gives the number or None, ``white_balance_arg(brief)`` the
render flag value.
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Optional

DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"
BRIEF_FILE = "brief.yaml"
# The brief's lens range (mm): the same as ``wenart.blender.cameras.LENS_RANGE_MM`` (tests/test_brief.py pins it).
# A copy, so the stages that read the brief (sheets, pipeline) do not import the Blender camera code.
LENS_RANGE_MM = (14.0, 35.0)
# Milestone 13: the brief's white balance range in Kelvin, the same as ``wenart.blender.render.parse_white_balance``
# accepts for ``kelvin:K`` (Blender's ``white_balance_temperature`` range; tests/test_brief.py pins it). A copy, for
# the same reason as the lens range.
WHITE_BALANCE_RANGE_K = (1800.0, 100000.0)
WHITE_BALANCE_PROJECT = "project"      # the render flag value when the brief locks no temperature


def brief_defaults(defaults: Optional[dict] = None) -> dict:
    """The ``brief:`` block of ``wenart/defaults.yaml`` (or of the given defaults dict)."""
    if defaults is None:
        import yaml  # lazy: the package imports where PyYAML is missing (Blender)
        defaults = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
    return copy.deepcopy(defaults.get("brief") or {})


def _kind(value: Any) -> str:
    """Coarse YAML type of a value: bool, number, str, list, dict or none."""
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "str"
    if isinstance(value, (list, tuple)):
        return "list"
    if isinstance(value, dict):
        return "dict"
    return type(value).__name__


def _lens_problem(value: Any) -> Optional[str]:
    """``render.lens_mm``: ``auto`` or a number from 14 to 35 (mm, ``LENS_RANGE_MM``)."""
    if value == "auto":
        return None
    lo, hi = LENS_RANGE_MM
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= float(value) <= hi:
        return f"expected auto or a lens from {lo:g} to {hi:g} mm, got {value!r}"
    return None


def _one_of(*allowed: str):
    """A rule for a key that takes one word of ``allowed``."""
    def rule(value: Any) -> Optional[str]:
        if value in allowed:
            return None
        return f"expected one of {', '.join(allowed)}, got {value!r}"
    return rule


def _variants_problem(value: Any) -> Optional[str]:
    """``variants`` (Milestone 10): ``all``, ``base`` or a list of alternative names as titled."""
    if value in ("all", "base"):
        return None
    if isinstance(value, list) and value and all(isinstance(v, str) and v.strip() for v in value):
        return None
    return f"expected all, base or a list of alternative names, got {value!r}"


def _names_problem(value: Any) -> Optional[str]:
    """``furnished_rooms_keep`` (Milestone 10): a list of room ids or labels."""
    if isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value):
        return None
    return f"expected a list of room ids or labels, got {value!r}"


# Dotted keys whose value has a rule of its own (instead of the default's type): a problem text or None.
def _metres(lo: float, hi: float):
    """A rule for a length in metres from ``lo`` to ``hi`` (Milestone 10: slab thickness, ceiling height)."""
    def problem(value: Any) -> Optional[str]:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= float(value) <= hi:
            return f"expected a length from {lo:g} to {hi:g} m, got {value!r}"
        return None
    return problem


def _white_balance_problem(value: Any) -> Optional[str]:
    """``render.white_balance_k`` (Milestone 13): null (the project whitepoint metered once) or a colour temperature
    from 1800 to 100000 K (``WHITE_BALANCE_RANGE_K``)."""
    if value is None:
        return None
    lo, hi = WHITE_BALANCE_RANGE_K
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= float(value) <= hi:
        return f"expected null or a colour temperature from {lo:g} to {hi:g} K, got {value!r}"
    return None


def _plan_levels_problem(value) -> Optional[str]:
    """``plan_levels``: a list of ``{box: [x0, y0, x1, y1], level: str}`` (3 Nov 2026)."""
    if not isinstance(value, list):
        return f"expected a list of {{box, level}}, got {value!r}"
    for item in value:
        box = item.get("box") if isinstance(item, dict) else None
        if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)
                and isinstance(item.get("level"), str) and item["level"].strip()):
            return f"expected {{box: [x0, y0, x1, y1], level: text}}, got {item!r}"
    return None


def _plan_copies_problem(value) -> Optional[str]:
    """``plan_copies`` (round S1, 6 Dec 2026): ``{<level id or label>: <region id>}``."""
    if isinstance(value, dict) and all(isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
                                       for k, v in value.items()):
        return None
    return f"expected {{level id or label: region id}}, got {value!r}"


VALUE_RULES = {
    "plan_copies": _plan_copies_problem,
    "render.lens_mm": _lens_problem,
    "slab_thickness": _metres(0.05, 0.6),                # Milestone 10 (review): a slab, never a typo of cm
    "ceiling_height": _metres(1.8, 6.0),
    # Milestone 10 (docs/milestone10.md §1.3)
    "furnished_rooms": _one_of("keep", "complete"),
    "furnished_rooms_keep": _names_problem,
    "variants": _variants_problem,
    # 4 Nov 2026 (Milestone 14 R2, user: "never leave a level out; carry confidence instead"): ``build_marked`` (the
    # default) builds a region with review reasons when it has a scale, a frame and walls, marking its level
    # ``reading_confidence: low``; ``leave_out`` and ``stop`` stay for briefs that ask for them
    "failed_levels": _one_of("build_marked", "leave_out", "stop"),
    "plan_levels": _plan_levels_problem,
    # 13 Dec 2026 (structure round S1, ``wenart.sheets.blocks``): the block to build when the drawing holds several
    "blocks.build": lambda v: None if v is None or (isinstance(v, str) and 0 < len(v.strip()) <= 3) else
    f"expected null or a block tag (A, B2, 1), got {v!r}",
    # 6 Dec 2026 (round W1, ``wenart.ingest.parts_whole``): the user's answers to the wall-part questions
    "wall_parts": lambda v: __import__("wenart.ingest.parts_whole", fromlist=["problem"]).problem(v),
    # 6 Nov 2026 (real21): the user's storey count (wenart/sheets/storeys.py); null = counted from the documents
    "storeys": lambda v: None if v is None or (isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 60) else
    f"expected null or a storey count from 1 to 60, got {v!r}",
    "site": _one_of("full", "ground"),
    "render.twin_rooms": _one_of("one", "all"),
    # Milestone 11 (docs/milestone11.md §17: D5, D6)
    "roof_terraces": _one_of("auto", "cut", "closed"),
    "roof_default": _one_of("auto", "flat", "pitched"),      # round S8 (14 Dec 2026)
    "site_options.front_court": lambda v: None if v in ("auto", "yes", "no") or isinstance(v, bool) else
    f"expected one of auto, yes, no, got {v!r}",
    # Milestone 12 (docs/milestone12.md §3.3, D3a): the ground floor above the ground when nothing about it is drawn
    "levels.ground_rise": _metres(0.0, 1.5),
    # Milestone 13 (docs/milestone13.md §13.3, D1): the library licence mode of the fit
    "library.licence_mode": _one_of("commercial", "relaxed"),
    # Milestone 13 (docs/milestone13.md §13.2 T5, K5): the project white balance locked to a colour temperature
    "render.white_balance_k": _white_balance_problem,
}

# Values YAML reads as booleans that a rule takes as words (``front_court: yes``).
BOOL_WORDS = {"site_options.front_court": {True: "yes", False: "no"}}


def split_site(raw: dict) -> dict:
    """A brief whose ``site`` is a mapping (``{mode: full, front_court: yes}``, the contract's
    ``site.front_court``, docs/milestone11.md §17) as ``site: <mode>`` plus ``site_options`` (pure; a copy). The
    mode is left out when the mapping names none (the default then applies, assumed); an explicit
    ``site_options`` key wins over the same key inside ``site``."""
    site = raw.get("site")
    if not isinstance(site, dict):
        return raw
    out = dict(raw)
    if site.get("mode") is not None:
        out["site"] = site["mode"]
    else:
        out.pop("site")
    opts = {k: v for k, v in site.items() if k != "mode"}
    if isinstance(raw.get("site_options"), dict):
        opts.update(raw["site_options"])
    if opts:
        out["site_options"] = opts
    return out


def _merge(raw: dict, defaults: dict, prefix: str, assumed: list[str], warnings: list[str]) -> dict:
    """``raw`` over ``defaults``, recursively for dict defaults; records assumed keys and type problems."""
    values: dict = {}
    for key, default in defaults.items():
        path = f"{prefix}{key}"
        if key not in raw or raw[key] is None:
            if key in raw:
                warnings.append(f"brief.yaml {path}: empty; default {default!r} used")
            if isinstance(default, dict):
                values[key] = _merge({}, default, path + ".", assumed, warnings)
            else:
                values[key] = copy.deepcopy(default)
                assumed.append(path)
            continue
        given = raw[key]
        rule = VALUE_RULES.get(path)
        if rule is not None:
            problem = rule(given)
            if problem:
                warnings.append(f"brief.yaml {path}: {problem}; default {default!r} used")
                values[key] = copy.deepcopy(default)
                assumed.append(path)
            else:
                values[key] = copy.deepcopy(BOOL_WORDS.get(path, {}).get(given, given)
                                            if isinstance(given, bool) else given)
            continue
        want, got = _kind(default), _kind(given)
        if want == "dict" and got == "dict":
            values[key] = _merge(given, default, path + ".", assumed, warnings)
            for extra in given:
                if extra not in default:
                    values[key][extra] = copy.deepcopy(given[extra])
            continue
        if want != "none" and want != got:
            warnings.append(f"brief.yaml {path}: expected {want}, got {got} {given!r}; default {default!r} used")
            if isinstance(default, dict):
                values[key] = _merge({}, default, path + ".", assumed, warnings)
            else:
                values[key] = copy.deepcopy(default)
                assumed.append(path)
            continue
        if want == "list" and any(not isinstance(v, str) for v in given) and key == "style_photos":
            warnings.append(f"brief.yaml {path}: expected a list of file names, got {given!r}; default "
                            f"{default!r} used")
            values[key] = copy.deepcopy(default)
            assumed.append(path)
            continue
        values[key] = copy.deepcopy(given)
    for key, given in raw.items():
        if key not in defaults:
            values[key] = copy.deepcopy(given)
    return values


def merge_brief(raw: Optional[dict], defaults: Optional[dict] = None) -> dict:
    """``{"values", "assumed", "warnings"}`` of a raw brief dict (pure; ``defaults`` = the ``brief:`` block)."""
    defaults = brief_defaults() if defaults is None else copy.deepcopy(defaults)
    warnings: list[str] = []
    if raw is not None and not isinstance(raw, dict):
        warnings.append(f"brief.yaml is not a mapping ({type(raw).__name__}); defaults used")
        raw = {}
    assumed: list[str] = []
    values = _merge(split_site(raw or {}), defaults, "", assumed, warnings)
    return {"values": values, "assumed": assumed, "warnings": warnings}


def load_brief(project_dir) -> dict:
    """``{"values", "assumed", "path", "warnings"}`` of ``<project_dir>/brief.yaml`` + the defaults.

    A missing folder or ``brief.yaml`` is not an error: every value is
    assumed and ``warnings`` says so. A YAML syntax error raises (a broken
    brief must not be silently replaced by defaults).
    """
    import yaml

    path = Path(project_dir) / BRIEF_FILE
    raw = None
    if path.is_file():
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if raw is None:
            raw = {}
    out = merge_brief(raw)
    if raw is None:
        out["warnings"].insert(0, f"no {BRIEF_FILE} in {project_dir}: every brief value is a default")
    out["path"] = str(path) if path.is_file() else None
    return {"values": out["values"], "assumed": out["assumed"], "path": out["path"], "warnings": out["warnings"]}


def value(brief: Optional[dict], key: str, default: Any = None) -> Any:
    """``brief["values"][key]`` of a ``load_brief`` result (dotted keys reach nested blocks), else ``default``."""
    cur: Any = (brief or {}).get("values") or {}
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def lens_mm(brief: Optional[dict]) -> Optional[float]:
    """The brief's ``render.lens_mm`` as a float (validated by ``load_brief``), or None for ``auto`` (the
    camera rule of ``wenart.blender.cameras.room_lens``: 18 mm, 16 mm in rooms narrower than 2.2 m)."""
    v = value(brief, "render.lens_mm", "auto")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def white_balance_k(brief: Optional[dict]) -> Optional[float]:
    """The brief's ``render.white_balance_k`` as a float (validated by ``load_brief``), or None for null (the
    project whitepoint is metered once on the first interior camera, Milestone 13 K5)."""
    v = value(brief, "render.white_balance_k", None)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def white_balance_arg(brief: Optional[dict]) -> str:
    """The render stage's ``--white-balance`` value for a brief (``wenart.blender.render.parse_white_balance``):
    ``kelvin:<K>`` when ``render.white_balance_k`` is set, else ``project`` (``WHITE_BALANCE_PROJECT``)."""
    k = white_balance_k(brief)
    return WHITE_BALANCE_PROJECT if k is None else f"kelvin:{k:g}"


def front_court(brief: Optional[dict]) -> str:
    """D6 ``site_options.front_court`` of a ``load_brief`` result (docs/milestone11.md §17): ``auto`` (the
    default), ``yes`` or ``no``."""
    v = value(brief, "site_options.front_court", "auto")
    if isinstance(v, bool):
        v = BOOL_WORDS["site_options.front_court"][v]
    return v if v in ("auto", "yes", "no") else "auto"


def levels_block(brief: Optional[dict]) -> dict:
    """Milestone 12 (docs/milestone12.md §3.3, §3.7): the brief's ``levels:`` block of a ``load_brief`` result, or of
    a raw brief dict (``building.project.brief``): ``ground_rise`` (D3a), ``accessible_entrance`` and any key of the
    top-level ``levels:`` block of ``defaults.yaml`` the brief sets ({} when there is none). The values are checked
    by ``wenart.levels.model.level_params``."""
    if not isinstance(brief, dict):
        return {}
    block = value(brief, "levels", None) if "values" in brief else brief.get("levels")
    return dict(block) if isinstance(block, dict) else {}


def is_assumed(brief: Optional[dict], key: str) -> bool:
    """True when ``key`` (dotted for nested keys) came from the defaults, or when there is no brief at all."""
    if not brief:
        return True
    return key in (brief.get("assumed") or [])
