"""Load ``polish.yaml`` (docs/milestone5.md §1.6, §3) and turn its ladder and grids into attempt lists.

Default paths resolve relative to this package, never to the cwd (§1.1).
``models.controlnet.config_dir`` is relative to ``wenart/polish``;
``config_dir(cfg)`` gives the absolute folder.

An attempt is ``{"role", "strength", "control", "scale", "size", "mode"}``:
``role`` ladder (run), grid or presumed_bad (sweep, smoke); ``control`` one of
depth / canny / geometry, or None only for presumed_bad (img2img without
ControlNet, ``scale`` None); ``size`` native or WxH (multiples of 16);
``mode`` plain or anchor (anchor needs a control). ``attempts_from`` checks
every field, so a typo in a grid file stops the run before any GPU work.
"""
from __future__ import annotations

import hashlib
import json
import os
import warnings
from pathlib import Path
from typing import Optional

POLISH_DIR = Path(__file__).resolve().parent
CONFIG_PATH = POLISH_DIR / "polish.yaml"
POLISH_CODE_VERSION = "m5.1"            # part of every attempt key; bump when the polish maths change
PHASE3_ENV = "WENART_POLISH_PHASE3"     # on | off: overrides polish.yaml phase3.enabled (the CLI's --phase3 sets it)
LADDER_ENV = "WENART_POLISH_LADDER"    # a named ladder of polish.yaml (``ladder_<name>``), e.g. first_look (the job's POLISH_LADDER)
FIRST_LOOK = "first_look"
CONTROL_TYPES = ("depth", "canny", "geometry")
MODES = ("plain", "anchor")
ROLES = ("ladder", "grid", "presumed_bad")
ATTEMPT_FIELDS = ("strength", "control", "scale", "size", "mode")


# Round P1 (14 Dec 2026, docs/roadmap_structure.md phase 3): the constants of the phase, a copy of the ``phase3:`` block of
# polish.yaml (the modules that run without PyYAML read this; tests/test_polish_phase3.py pins the two equal).
PHASE3_BUILTIN = {
    "enabled": True,
    "min_forwards": 4,
    # band_px (derived, not a key) = planar_window_px // 2 + planar_window_px - 1 = 9: a half-window-only pixel is kept within band_px of a core
    "region": {"kinds": ["walls", "openings", "slanted", "ceiling"], "planar_window_px": 7, "planar_residual_rel": 0.003,
               "close_px": 5, "min_component_frac": 0.002, "grow_px": 4, "min_share": 0.01, "min_walls_kept": 0.5,
               "band_depth_rel": 0.20},
    "control_region": {"kinds": ["walls", "openings", "slanted", "floor", "ceiling", "objects"],
                       "drop_object_kinds": ["furniture", "decor", "unknown"],
                       "min_component_frac": 0.0002},
    "gate": {},
    "probe": {"enabled": True, "strength": 0.75},
    "prompt": {"context": True},
}


def _merged(base: dict, over: Optional[dict]) -> dict:
    """``over`` laid over ``base`` (dicts merge key by key, anything else replaces; a None value is kept: it
    withdraws a limit)."""
    out = {k: (_merged(v, None) if isinstance(v, dict) else (list(v) if isinstance(v, list) else v))
           for k, v in base.items()}
    for key, value in (over or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merged(out[key], value)
        else:
            out[key] = _merged(value, None) if isinstance(value, dict) else (list(value) if isinstance(value, list)
                                                                           else value)
    return out


def phase3_params(cfg: dict) -> dict:
    """The phase-3 block: ``PHASE3_BUILTIN`` under the config's ``phase3`` (the config wins)."""
    return _merged(PHASE3_BUILTIN, cfg.get("phase3") if isinstance(cfg, dict) else None)


def phase3_on(cfg: dict, override=None) -> bool:
    """The phase-3 switch: ``override`` (True/False, or "on"/"off"), else the environment ``WENART_POLISH_PHASE3``
    (on/off), else the config's ``phase3.enabled`` (default on from round P1, the user's decision of 8 Dec 2026)."""
    for value in (override, os.environ.get(PHASE3_ENV)):
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        if isinstance(value, bool):
            return value
        word = str(value).strip().lower()
        if word in ("on", "true", "1", "yes"):
            return True
        if word in ("off", "false", "0", "no"):
            return False
        raise ValueError(f"phase 3 switch must be on or off, got {value!r}")
    if not (isinstance(cfg, dict) and cfg.get("ladder_phase3")):
        # An older config file (only ``ladder``) has no phase-3 rungs: the Milestone 13 ladder and gate, said once.
        warnings.warn("polish config has no ladder_phase3: phase 3 is off (the Milestone 13 ladder and gate)",
                      stacklevel=2)
        return False
    return bool(phase3_params(cfg).get("enabled"))


def probe_attempt(cfg: dict) -> Optional[dict]:
    """The presumed-bad probe of phase 3 (``phase3.probe``: strength, no control image), role ``presumed_bad``; None when
    ``phase3.probe.enabled`` is false."""
    probe = phase3_params(cfg).get("probe") or {}
    if not probe.get("enabled"):
        return None
    return check_attempt({"role": "presumed_bad", "strength": probe["strength"], "control": None, "scale": None,
                          "size": "native", "mode": "plain"}, "presumed_bad")


def load_config(path: Optional[str | Path] = None) -> dict:
    """The polish config as a dict (``polish.yaml`` of this package when ``path`` is None)."""
    import yaml
    with open(CONFIG_PATH if path is None else path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def config_dir(cfg: dict) -> Path:
    """Absolute folder of the vendored ControlNet config (``models.controlnet.config_dir``)."""
    rel = Path(cfg["models"]["controlnet"]["config_dir"])
    return rel if rel.is_absolute() else POLISH_DIR / rel


def controlnet_config_sha256(cfg: dict) -> str:
    """sha256 of the vendored ControlNet ``config.json`` (part of the attempt key)."""
    return hashlib.sha256((config_dir(cfg) / "config.json").read_bytes()).hexdigest()


def check_attempt(entry: dict, default_role: str) -> dict:
    """One normalised attempt dict; ValueError for a bad field."""
    from wenart.polish.sizing import parse_size

    a = {"role": entry.get("role") or default_role}
    for key in ATTEMPT_FIELDS:
        a[key] = entry.get(key)
    if a["role"] not in ROLES:
        raise ValueError(f"attempt {entry}: role must be one of {ROLES}")
    strength = float(a["strength"])
    if not 0.0 < strength <= 1.0:
        raise ValueError(f"attempt {entry}: strength must be in (0, 1]")
    a["strength"] = strength
    if a["control"] is None:
        if a["role"] != "presumed_bad":
            raise ValueError(f"attempt {entry}: only role presumed_bad may run without a control image")
        a["scale"] = None
    else:
        if a["control"] not in CONTROL_TYPES:
            raise ValueError(f"attempt {entry}: control must be one of {CONTROL_TYPES} or null")
        if a["scale"] is None:
            raise ValueError(f"attempt {entry}: a control image needs a scale")
        a["scale"] = float(a["scale"])
    a["size"] = "native" if a["size"] in (None, "native") else str(a["size"])
    parse_size(a["size"])
    a["mode"] = a["mode"] or "plain"
    if a["mode"] not in MODES:
        raise ValueError(f"attempt {entry}: mode must be one of {MODES}")
    if a["mode"] == "anchor" and a["control"] is None:
        raise ValueError(f"attempt {entry}: mode anchor needs a control image")
    return a


def attempts_from(entries, default_role: str) -> list[dict]:
    """Checked attempt dicts from a list of YAML entries."""
    if not isinstance(entries, list) or not entries:
        raise ValueError("an attempt list must be a non-empty list")
    return [check_attempt(e, default_role) for e in entries]


def ladder_entries(cfg: dict, phase3: Optional[bool] = None) -> list:
    """The raw ladder entries: ``ladder_phase3`` when phase 3 is on, else ``ladder_m13`` (an older config file with only
    ``ladder`` keeps that one for both)."""
    on = phase3_on(cfg) if phase3 is None else bool(phase3)
    key = "ladder_phase3" if on else "ladder_m13"
    entries = cfg.get(key)
    if entries is None:
        entries = cfg.get("ladder")
    if entries is None:
        raise KeyError(key)
    return entries


def ladder_name(cfg: dict, override=None) -> Optional[str]:
    """The named ladder asked for by ``override`` or the environment ``WENART_POLISH_LADDER`` (None when neither is set).

    A name ``<n>`` needs a ``ladder_<n>`` list in the config; ``phase3`` and ``m13`` are the two built-in ladders and
    are returned as None (they follow the phase-3 switch). ValueError for a name the config does not know."""
    for value in (override, os.environ.get(LADDER_ENV)):
        if value is None or not str(value).strip():
            continue
        name = str(value).strip().lower()
        if name in ("phase3", "m13"):
            return None
        if not isinstance(cfg.get(f"ladder_{name}"), list):
            known = sorted(k[len("ladder_"):] for k in cfg if k.startswith("ladder_"))
            raise ValueError(f"unknown ladder {name!r}: polish.yaml has {', '.join(known)}")
        return name
    return None


def named_ladder(cfg: dict, name: str) -> list[dict]:
    """The rungs of ``ladder_<name>`` (role ``ladder``); every rung leaves at least ``phase3.min_forwards`` forwards."""
    if not isinstance(cfg.get(f"ladder_{name}"), list):
        raise ValueError(f"unknown ladder {name!r}")
    attempts = attempts_from(cfg[f"ladder_{name}"], "ladder")
    check_forwards(attempts, int(cfg.get("steps") or 8), int(phase3_params(cfg).get("min_forwards") or 1))
    return attempts


def first_look_ladder(cfg: dict, extra_rung: bool = False) -> list[dict]:
    """The rungs of the first look (``ladder_first_look``), plus ``first_look.extra_rungs`` when ``extra_rung`` is set."""
    attempts = named_ladder(cfg, FIRST_LOOK)
    if extra_rung:
        extra = attempts_from((cfg.get(FIRST_LOOK) or {}).get("extra_rungs"), "ladder")
        check_forwards(extra, int(cfg.get("steps") or 8), int(phase3_params(cfg).get("min_forwards") or 1))
        attempts = attempts + extra
    return attempts


def ladder(cfg: dict, phase3: Optional[bool] = None) -> list[dict]:
    """The run ladder (``polish.yaml: ladder_phase3`` or ``ladder_m13`` by the phase-3 switch), role ``ladder``.

    Phase 3 refuses a rung that leaves fewer than ``phase3.min_forwards`` forwards (``check_forwards``)."""
    on = phase3_on(cfg) if phase3 is None else bool(phase3)
    attempts = attempts_from(ladder_entries(cfg, on), "ladder")
    if on:
        check_forwards(attempts, int(cfg.get("steps") or 8), int(phase3_params(cfg).get("min_forwards") or 1))
    return attempts


def check_forwards(attempts: list, steps: int, min_forwards: int) -> None:
    """ValueError when a rung leaves fewer than ``min_forwards`` denoising steps (``schedule.t_start`` arithmetic)."""
    from wenart.polish import schedule as S
    for a in attempts:
        n = len(S.sigma_tail(steps, a["strength"]))
        if n < min_forwards:
            raise ValueError(f"rung strength {a['strength']} with {steps} steps leaves {n} forwards, "
                             f"phase3.min_forwards is {min_forwards}")


def grid(cfg: dict, name_or_path: str) -> list[dict]:
    """A named grid of ``polish.yaml: grids`` or a YAML/JSON file (a list, or a dict with ``attempts``/``grid``)."""
    grids = cfg.get("grids") or {}
    if name_or_path in grids:
        return attempts_from(grids[name_or_path], "grid")
    path = Path(name_or_path)
    if not path.is_file():
        raise ValueError(f"grid {name_or_path!r}: not a grid of polish.yaml ({', '.join(grids)}) and not a file")
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        import yaml
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("attempts") or data.get("grid")
    return attempts_from(data, "grid")


def models_record(cfg: dict, gate_models: Optional[dict] = None) -> dict:
    """``{"base", "controlnet", "gate"}`` with ``{repo, revision, licence, files}`` per model (§1.6, §3.6)."""
    base = cfg["models"]["base"]
    cn = cfg["models"]["controlnet"]
    rec = {
        "base": {"repo": base["repo"], "revision": base["revision"], "licence": base["licence"],
                 "files": list(base.get("allow_patterns") or [])},
        "controlnet": {"repo": cn["repo"], "revision": cn["revision"], "licence": cn["licence"],
                       "files": list(cn.get("files") or cn.get("allow_patterns") or []),
                       "config_sha256": controlnet_config_sha256(cfg)},
        "gate": {},
    }
    for key, m in ((gate_models or {}).get("models") or {}).items():
        rec["gate"][key] = {"repo": m["repo"], "revision": m["revision"], "licence": m["licence"]}
    return rec
