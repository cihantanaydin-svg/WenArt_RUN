"""The building's storeys from the drawing's unused block definitions (20 Nov 2026; pre-pod review R03-01: real03's
tekkat.dwg inserts only the ground-floor plan 'D BLOK_ZK' in model space, but defines, unused, the whole D Blok: the
plans 'D BLOK_BK', 'D BLOK_1K', 'D BLOK_NK' ..., the sections 'D BLOK KESİTLER' and elevations 'D BLOK GÖRÜNÜŞLER' with
marks every 3.20 m, and a building-info block 'XX_BİNA BİLGİLERİ': 'D BLOK / 1BK+ZK+12K / ... BİNA GİRİŞ KOTU : 93.20',
whose entrance level is the plan's own datum mark).

What: ``read(path, plan_values) -> Optional[dict]``: ``{"count", "basements", "pitch_m", "basement_floors_m", "text",
"evidence", "note"}`` from a DXF's block definitions, or None. A building-info text counts only when its entrance level
(BİNA GİRİŞ KOTU) equals a value printed on the drawn plan (``plan_values``: the plan's datum mark) and it names the
inserted plan's building (the block name's prefix, 'D BLOK') or is the only such text; its storeys are read in the
'nBK+ZK+mK' form (n basements, the ground floor and m floors above). The storey pitch comes from the level marks of the
unused section and elevation blocks that share the inserted plan block's name prefix ('D BLOK_ZK' -> 'D BLOK ...'): the
step that most of their consecutive marks rise by, within 2.2-4.5 m (at least three times); the basements' floors walk
down from 0.00 by such steps. It is a lower-trust rung of the storey ladder (logged inferred, the block names as
evidence).

How: ezdxf on the converted DXF, read only when the raw file holds an entrance-level word (``PREFILTER_RE``) and the
storey ladder has no count from the drawn documents; no project data.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Optional

INFO_LEVEL_RE = re.compile(r"(?:BINA\s+)?GIRIS\s+KOTU\s*[:=]?\s*(\d{1,4}[.,]\d{1,2})"
                           r"|ENTRANCE\s+LEVEL\s*[:=]?\s*(\d{1,4}[.,]\d{1,2})")
STOREYS_RE = re.compile(r"(?<![A-Z0-9])(?:(\d)\s*BK?\s*\+\s*)?(?:ZK|Z|ZEMIN|G)\s*\+\s*(\d{1,2})\s*(?:K|NK|KAT)?"
                        r"(?![A-Z0-9])")
MARK_RE = re.compile(r"(?<![\d.,])([+\-±]?)\s*(\d{1,3}[.,]\d{2})(?![\d])")
PITCH_M = (2.2, 4.5)
PITCH_MIN_STEPS = 3
SECTION_WORDS = ("KESIT", "GORUNUS", "SECTION", "ELEVATION", "SCHNITT", "ANSICHT", "COUPE", "FACADE")
# the raw file holds an entrance-level text (KOTU in UTF-8 or next to the DXF's \U+ escapes of the dotted capitals)
PREFILTER_RE = re.compile(rb"(?i)KOTU|ENTRANCE\s+LEVEL")


def _read_dxf(path, strict: bool = False):
    """The one DXF reader with decoded texts (``wenart.cad_text``, round S10)."""
    from wenart.cad_text import read_dxf

    return read_dxf(path, strict=strict)


def _fold(text) -> str:
    from wenart import building as B
    return " ".join(B.fold_ascii(str(text or "")).upper().split())


def _texts(block) -> list[str]:
    out = []
    for e in block:
        t = e.dxftype()
        try:
            if t == "TEXT":
                out.append(e.dxf.text)
            elif t == "MTEXT":
                out.append(e.plain_text())
            elif t == "INSERT":
                out += [a.dxf.text for a in e.attribs]
            elif t == "ATTDEF":
                out.append(e.dxf.text)
        except Exception:  # noqa: BLE001 - a broken entity is skipped
            continue
    return [x for x in out if x]


def _used(doc) -> set:
    used, todo = set(), [doc.modelspace()]
    while todo:
        space = todo.pop()
        for e in space:
            if e.dxftype() == "INSERT":
                name = e.dxf.name
                if name not in used and name in doc.blocks:
                    used.add(name)
                    todo.append(doc.blocks[name])
    return used


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def basement_floors(vals: list, basements: int) -> list:
    """The basements' floor marks, walking down from 0.00 (pure): each the highest mark at least ``PITCH_M[0]`` and at
    most ``PITCH_M[1]`` below the floor above (real03's section: -4.00, the 1st basement; -5.00 below it is no storey)."""
    out, top = [], 0.0
    for _k in range(basements):
        below = [v for v in vals if top - PITCH_M[1] - 1e-6 <= v <= top - PITCH_M[0] + 1e-6]
        if not below:
            break
        top = max(below)
        out.append(round(top, 2))
    return out


def pitch_of(vals: list) -> Optional[float]:
    """The step most consecutive marks rise by within ``PITCH_M``, seen at least ``PITCH_MIN_STEPS`` times (pure)."""
    vals = sorted(set(vals))
    steps = Counter(round(b - a, 2) for a, b in zip(vals, vals[1:]) if PITCH_M[0] <= b - a <= PITCH_M[1])
    if not steps or steps.most_common(1)[0][1] < PITCH_MIN_STEPS:
        return None
    return steps.most_common(1)[0][0]


def read(path, plan_values: set) -> Optional[dict]:
    """The module docstring."""
    import ezdxf
    from ezdxf import recover

    p = Path(path)
    if p.suffix.lower() != ".dxf" or not p.is_file():
        return None
    try:
        if not PREFILTER_RE.search(p.read_bytes()):
            return None                     # no entrance-level text anywhere in the file: nothing to read
    except OSError:
        return None
    try:
        doc = _read_dxf(p, strict=True)[0]
    except Exception:  # noqa: BLE001 - a damaged file: the recover reader
        try:
            doc, _aud = _read_dxf(p)
        except Exception:  # noqa: BLE001
            return None
    used = _used(doc)
    model_inserts = {e.dxf.name for e in doc.modelspace() if e.dxftype() == "INSERT"}
    prefixes = {n.rsplit("_", 1)[0].strip() for n in model_inserts if "_" in n and len(n.rsplit("_", 1)[0].strip()) >= 3}
    folded_px = {_fold(px) for px in prefixes}
    cands = []
    for blk in doc.blocks:
        if blk.name.startswith("*"):
            continue
        for text in _texts(blk):
            f = _fold(text)
            m = INFO_LEVEL_RE.search(f)
            s = STOREYS_RE.search(f) if m else None
            level = _num(m.group(1) or m.group(2)) if m else None
            if s and round(level, 2) in plan_values:
                cands.append((blk.name, text, int(s.group(1) or 0), int(s.group(2)), level,
                              any(px and px in f for px in folded_px)))
    # the text names the inserted plan's building ('D BLOK'), or is the only one with the plan's entrance level
    named = [c for c in cands if c[5]]
    pick = named if named else (cands if len(cands) == 1 else [])
    if not pick or len({(c[2], c[3]) for c in pick}) > 1:
        return None
    name, info_text, basements, above, level, _named = pick[0]
    marks, ev = [], [{"rule": "dwg_building_info", "block": name, "text": " ".join(info_text.split())[:160]}]
    for blk in doc.blocks:
        if blk.name in used or blk.name.startswith("*") or not any(blk.name.startswith(px) for px in prefixes):
            continue
        if not any(w in _fold(blk.name) for w in SECTION_WORDS):
            continue
        vals = set()
        for text in _texts(blk):
            for sign, v in MARK_RE.findall(_fold(text)):
                x = _num(v) * (-1.0 if sign == "-" else 1.0)
                if abs(x) < 200:
                    vals.add(round(x, 2))
        if len(vals) >= 3:
            marks += sorted(vals)
            ev.append({"rule": "dwg_section_marks", "block": blk.name, "text": f"{len(vals)} level marks"})
    pitch = pitch_of(marks)
    floors = basement_floors(sorted(set(marks)), basements) if pitch else []
    short = " ".join(info_text.split())[:80]
    note = (f"the drawing's unused block '{name}' gives {basements} basement(s), the ground floor and {above} floor(s) "
            f"above ('{short}'), its entrance level {level:.2f} the plan's own mark"
            + (f"; the unused section and elevation blocks step {pitch:.2f} m a storey" if pitch else ""))
    return {"count": above + 1, "basements": basements, "pitch_m": pitch, "basement_floors_m": floors,
            "text": short, "evidence": ev[:4], "note": note}


# ---------------------------------------------------------------------------------------------------------------- the roof
# A copy of the ``roof:`` keys of defaults.yaml that the block reader uses (a test pins them).
NOTE_CLAUSES_MAX_CHARS = 300      # the note's per-block clauses are cut between clauses at about this length (a display limit, no reading threshold)


BLOCK_BUILTIN = {
    "roof_block_confidence": 0.4,         # review 1 (S9): lower than a drawn sheet (the views are no sheet of the project)
    "roof_block_regular_share": 0.5,      # a horizontal line at least this share of the longest one's total length is a storey line
    "roof_block_spacing_tol": 0.15,       # storey lines are one spacing apart within this fraction
    "roof_block_rim_share": 0.15,         # ... and a rim line at least this share
    "roof_block_rim_max_storeys": 0.9,    # a rim above the last storey line up to this fraction of the storey spacing is a parapet, more a housing
    "roof_block_slope_min_deg": 3.0,      # a roof slope line stands at least this far off horizontal ...
    "roof_block_slope_max_deg": 70.0,     # ... and at most this far
    "roof_block_slope_len_share": 0.05,   # ... and is at least this share of the view's width long (two of them, or one of three times that)
    "roof_block_max_segments": 400000,    # a view with more strokes is not read (listed)
    "roof_parapet_height_max_m": 1.5,     # a rim up to this high over the last storey line is a parapet (its height), a taller one is no parapet
    "roof_words_language_min": 2,          # a language is the views' when this many of its room words (blender.site.LANGUAGE_WORDS) are in their texts (the roof words are read in it)
    "roof_view_min_storey_lines": 3,      # an unused block is a view of a building only with this many storey lines ...
    "roof_view_spacing_min_m": 2.0,       # ... one storey height apart (metres, where the scale is known: at least this ...
    "roof_view_spacing_max_m": 5.0,       # ... and at most this)
    "roof_block_scale_marks": 3,          # level marks needed to give the view's scale (metres per unit)
}
ROOF_BLOCK_CONFIDENCE = BLOCK_BUILTIN["roof_block_confidence"]
MARK_TEXT_RE = re.compile(r"^\s*([+\-±]?)\s*(\d{1,3}[.,]\d{2})\s*$")


def params() -> dict:
    """``BLOCK_BUILTIN`` over the ``roof:`` block of ``defaults.yaml`` where PyYAML and the file are there."""
    out = dict(BLOCK_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        block = (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("roof") or {}
        out.update({k: float(v) for k, v in block.items() if k in BLOCK_BUILTIN})
    except (ImportError, OSError, ValueError, TypeError):
        pass
    return out


def owner_prefix(name: str) -> Optional[str]:
    """The building a view block belongs to (pure): its name up to the section or elevation word, folded ('D BLOK KESİTLER' ->
    'D BLOK', 'OTOPARK_KESİTLER' -> 'OTOPARK'); None for a nested part of an external drawing ('$' in the name) or a name with no such word."""
    f = _fold(name)
    if "$" in name:
        return None
    hits = [f.find(w) for w in SECTION_WORDS if f.find(w) >= 0]
    if not hits:
        return None
    return f[:min(hits)].strip(" _-") or None


def _flat_strokes(block) -> tuple[list, list]:
    """``(segments [(x0, y0, x1, y1)], marks [(value, y)])`` of a block definition with its nested inserts resolved (ezdxf's
    recursive decomposition); the level-mark texts are read at their insertion height."""
    from ezdxf import disassemble

    segs, marks = [], []
    for e in disassemble.recursive_decompose(block):
        k = e.dxftype()
        try:
            if k == "LINE":
                a, b = e.dxf.start, e.dxf.end
                segs.append((a.x, a.y, b.x, b.y))
            elif k in ("LWPOLYLINE", "POLYLINE"):
                pts = ([(q[0], q[1]) for q in e.get_points("xy")] if k == "LWPOLYLINE"
                       else [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices])
                if getattr(e, "is_closed", False) and pts:
                    pts = pts + [pts[0]]
                segs += [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]
            elif k in ("TEXT", "ATTRIB", "MTEXT"):
                text = e.dxf.text if k != "MTEXT" else e.plain_text()
                m = MARK_TEXT_RE.match(text or "")
                if m:
                    marks.append((_num(m.group(2)) * (-1.0 if m.group(1) == "-" else 1.0), float(e.dxf.insert.y)))
        except Exception:  # noqa: BLE001 - one broken entity is skipped
            continue
    return segs, marks


def _scale_m_per_unit(marks: list, need: int) -> Optional[float]:
    """Metres per drawing unit from the level marks of a view (pure): marks at one height come as a relative and an absolute value, so
    the lowest and the highest value at each height are two series; for each the median of ``Δvalue / Δy`` of consecutive heights;
    the series where most ratios agree within 5 % wins, kept when at least ``need`` agree."""
    by_y: dict = {}
    for v, y in marks:
        by_y.setdefault(round(y, 3), set()).add(round(v, 2))
    best = None
    for pick in (min, max):
        pts = sorted((y, pick(vs)) for y, vs in by_y.items())
        ratios = sorted((v2 - v1) / (y2 - y1) for (y1, v1), (y2, v2) in zip(pts, pts[1:]) if y2 - y1 > 1e-6 and v2 > v1)
        if not ratios:
            continue
        med = ratios[len(ratios) // 2]
        agree = [r for r in ratios if med > 0 and abs(r - med) <= 0.05 * med]
        if len(agree) >= need and (best is None or len(agree) > best[0]):
            best = (len(agree), med)
    return best[1] if best else None


def roof_geometry(segs: list, marks: list, prm: Optional[dict] = None) -> dict:
    """The roof line of a view from its strokes (pure; round S8 pass 2, S4): ``{"kind": "flat" | "pitched" | None, "pitch_pct",
    "rim_units", "spacing_units", "rim_m", "scale_m_per_unit", "housing", "reason"}``. Horizontal strokes are grouped by height
    (their total length): the storey lines are those at least ``roof_block_regular_share`` of the longest group, their spacing the
    storey pitch; the rim is the lines above the last storey line (at least ``roof_block_rim_share``): a rim up to
    ``roof_block_rim_max_storeys`` of the spacing is a parapet (its height from the view's scale, the level marks), a taller one a
    housing. Strokes ``roof_block_slope_min_deg`` to ``roof_block_slope_max_deg`` off horizontal, at least
    ``roof_block_slope_len_share`` of the width long and above the last storey line (two, or one three times that long) make a
    pitched roof (the slope from their angle). No storey line and no slope: nothing is read."""
    import math

    prm = prm or params()
    out = {"kind": None, "pitch_pct": None, "rim_units": None, "spacing_units": None, "rim_m": None,
           "scale_m_per_unit": None, "housing": False, "reason": ""}
    if not segs:
        out["reason"] = "no strokes"
        return out
    xs = [q for sg in segs for q in (sg[0], sg[2])]
    ys = [q for sg in segs for q in (sg[1], sg[3])]
    width = max(xs) - min(xs)
    if width <= 0:
        out["reason"] = "no width"
        return out
    out["scale_m_per_unit"] = _scale_m_per_unit(marks, int(prm["roof_block_scale_marks"]))
    by_y: dict = {}
    for x0, y0, x1, y1 in segs:
        if abs(y1 - y0) < 1e-6 and abs(x1 - x0) > 0.05 * width:
            by_y[round(y0, 1)] = by_y.get(round(y0, 1), 0.0) + abs(x1 - x0)
    if not by_y:
        out["reason"] = "no long horizontal line"
        return out
    longest = max(by_y.values())
    regular = sorted(y for y, n in by_y.items() if n >= prm["roof_block_regular_share"] * longest)
    gaps = sorted(round(b - a, 1) for a, b in zip(regular, regular[1:]) if b - a > 1e-6)
    spacing = max(set(gaps), key=gaps.count) if gaps else None
    y_last = regular[-1]
    if spacing:
        # the storey lines are the run of lines one spacing apart; a long line off that series at the top is the rim
        runs, cur = [], [regular[0]]
        for a, b in zip(regular, regular[1:]):
            if abs((b - a) - spacing) <= prm["roof_block_spacing_tol"] * spacing:
                cur.append(b)
            else:
                runs.append(cur)
                cur = [b]
        runs.append(cur)
        best = max(runs, key=lambda r: (len(r), r[-1]))
        y_last = best[-1]
        regular = best
    # a building view draws at least ``roof_view_min_storey_lines`` storey lines one storey height apart; a symbol (a section-line tag) does not
    if not spacing or len(regular) < int(prm["roof_view_min_storey_lines"]):
        out["reason"] = (f"{len(regular)} storey line(s), fewer than roof_view_min_storey_lines {int(prm['roof_view_min_storey_lines'])}: "
                         f"no view of a building")
        return out
    if out["scale_m_per_unit"] and not prm["roof_view_spacing_min_m"] <= spacing * out["scale_m_per_unit"] <= prm["roof_view_spacing_max_m"]:
        out["reason"] = (f"the storey lines stand {spacing * out['scale_m_per_unit']:.2f} m apart, not a storey height "
                         f"({prm['roof_view_spacing_min_m']:g} to {prm['roof_view_spacing_max_m']:g} m): no view of a building")
        return out
    rim = sorted(y for y, n in by_y.items() if y > y_last + 1e-6 and n >= prm["roof_block_rim_share"] * longest)
    slopes = []
    for x0, y0, x1, y1 in segs:
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        if dx < 1e-6 or dy < 1e-6 or max(y0, y1) < y_last - 0.5 * (spacing or 0.0):
            continue
        ang = math.degrees(math.atan2(dy, dx))
        ln = math.hypot(dx, dy)
        if prm["roof_block_slope_min_deg"] <= ang <= prm["roof_block_slope_max_deg"] and ln >= prm["roof_block_slope_len_share"] * width:
            slopes.append((ln, ang))
    slopes.sort(reverse=True)
    if len(slopes) >= 2 or (slopes and slopes[0][0] >= 3 * prm["roof_block_slope_len_share"] * width):
        ang = slopes[0][1]
        out.update(kind="pitched", pitch_pct=round(math.tan(math.radians(ang)) * 100.0, 1),
                   reason=f"{len(slopes)} sloped line(s) of the roof, the longest {slopes[0][0]:.0f} units at {ang:.1f} degrees")
        return out
    out["spacing_units"] = spacing
    if rim:
        rim_units = rim[-1] - y_last
        out["rim_units"] = round(float(rim_units), 2)
        if out["scale_m_per_unit"]:
            out["rim_m"] = round(float(rim_units * out["scale_m_per_unit"]), 2)
        too_tall = out["rim_m"] is not None and out["rim_m"] > prm["roof_parapet_height_max_m"]
        if spacing and rim_units <= prm["roof_block_rim_max_storeys"] * spacing and not too_tall:
            out.update(kind="flat", reason=f"a flat top line {rim_units:.0f} units over the last storey line (storey spacing {spacing:.0f}): a parapet"
                                           + (f" of {out['rim_m']:.2f} m" if out["rim_m"] else ""))
        else:
            out.update(kind="flat", housing=True,
                       reason=f"a top line {rim_units:.0f} units" + (f" ({out['rim_m']:.2f} m)" if out["rim_m"] else "")
                              + f" over the last storey line, more than a parapet ({prm['roof_parapet_height_max_m']:g} m, "
                                f"{prm['roof_block_rim_max_storeys']:g} of the storey spacing): a housing over a flat roof, no slope")
        return out
    if spacing:
        out.update(kind="flat", reason="the view ends in a horizontal storey line and draws no slope")
    else:
        out["reason"] = "no storey line"
    return out


def _owner_blocks(doc, used, model_prefixes) -> tuple[list, str, dict]:
    """``(block names of the building the plan belongs to, its prefix or "", {other prefix: count})`` (pure over the document): the
    unused view blocks grouped by the building they name; the group named by the inserted plan blocks' prefix, else the only one;
    several groups and none named: no block (a roof word of another building must not decide this one)."""
    groups: dict = {}
    for blk in doc.blocks:
        if blk.name in used or blk.name.startswith("*"):
            continue
        px = owner_prefix(blk.name)
        if px is None and not any(w in _fold(blk.name) for w in SECTION_WORDS):
            continue
        if "$" in blk.name:
            continue
        groups.setdefault(px or "", []).append(blk.name)
    named = [g for g in groups if g and any(g == _fold(m) for m in model_prefixes)]
    if named:
        pick = named[0]
    elif len(groups) == 1:
        pick = next(iter(groups))
    else:
        return [], "", {g: len(v) for g, v in groups.items()}
    return groups[pick], pick, {g: len(v) for g, v in groups.items() if g != pick}


def roof_read(path) -> Optional[dict]:
    """What the section and elevation block definitions that no layout inserts say about the roof (round S8, review S9, pass 2 S4;
    pure apart from reading the file): they are drawings of the building (a titled section or elevation, a name with a
    ``SECTION_WORDS`` word), only not placed on a sheet, so what they draw counts as roof evidence at a lower confidence
    (``roof_block_confidence``) and everything decided on them alone is ``inferred``. Only the views of the building the inserted plan
    belongs to are read (the blocks are grouped by the building their name gives, ``owner_prefix``; never pooled across the
    buildings of a site). Two sources: the texts (roof words, nested inserts resolved) and the roof line (``roof_geometry``: a flat
    top line with a parapet, a housing, sloped lines of a pitched roof).
    ``{"blocks": [names], "owner", "other_owners", "kind": "flat" | "pitched" | None, "words": {class: [texts]}, "pitch_pct",
    "parapet": {"height_m", "rim_m", "rim_units", "source"} | None, "housing": {"rim_m", "rim_units", "block"} | None, "geometry": [per view], "confidence", "evidence", "note"}``;
    None for a file without such blocks."""
    import ezdxf
    from ezdxf import recover

    from wenart.sheets import titles as T

    p = Path(path)
    if p.suffix.lower() != ".dxf" or not p.is_file():
        return None
    try:
        doc = ezdxf.readfile(str(p))
    except Exception:  # noqa: BLE001 - a damaged file: the recover reader
        try:
            doc, _aud = recover.readfile(str(p))
        except Exception:  # noqa: BLE001
            return None
    prm = params()
    used = _used(doc)
    model_prefixes = {n.rsplit("_", 1)[0].strip() for n in {e.dxf.name for e in doc.modelspace() if e.dxftype() == "INSERT"}
                      if "_" in n and len(n.rsplit("_", 1)[0].strip()) >= 3}
    names, owner, others = _owner_blocks(doc, used, model_prefixes)
    if not names and not others:
        return None
    blocks, words, pitch, geo, skipped = [], {}, None, [], []
    word_blocks: set = set()
    languages = T.drawing_languages([t for name in names for t in _texts(doc.blocks[name])], int(prm["roof_words_language_min"]))
    for name in names:
        blk = doc.blocks[name]
        blocks.append(name)
        for text in _texts(blk):
            for w in T.roof_words(text, languages):
                if w["class"] in ("ridge_mark", "roof_slope", "roof_housing", "parapet"):
                    word_blocks.add(name)
                    words.setdefault(w["class"], [])
                    if " ".join(text.split())[:60] not in words[w["class"]]:
                        words[w["class"]].append(" ".join(text.split())[:60])
                if w["class"] == "roof_slope" and pitch is None:
                    pitch = (T.slope_reading(text) or {}).get("pct")
        if sum(1 for _e in blk) > prm["roof_block_max_segments"]:
            skipped.append(name)
            continue
        segs, marks = _flat_strokes(blk)
        if len(segs) > prm["roof_block_max_segments"]:
            skipped.append(name)
            continue
        g = roof_geometry(segs, marks, prm)
        geo.append(dict(g, block=name, strokes=len(segs)))
    kind = "pitched" if words.get("roof_slope") or words.get("ridge_mark") else ("flat" if words.get("roof_housing") or words.get("parapet") else None)
    parapet = None
    if kind is None:
        pitched = [g for g in geo if g["kind"] == "pitched"]
        flats = [g for g in geo if g["kind"] == "flat"]
        if pitched:
            kind = "pitched"
            pitch = pitch or pitched[0]["pitch_pct"]
        elif flats:
            kind = "flat"
    if kind == "flat":
        rims = [g for g in geo if g["kind"] == "flat" and g["rim_units"] and not g["housing"]]
        if rims or words.get("parapet"):
            rim_m = next((g["rim_m"] for g in rims if g["rim_m"]), None)
            height = rim_m if rim_m is not None and rim_m <= prm["roof_parapet_height_max_m"] else None
            parapet = {"height_m": height, "rim_m": rim_m, "rim_units": rims[0]["rim_units"] if rims else None,
                       "source": "the view's top line over the last storey line" if rims else "a parapet word"}
    tall = [g for g in geo if g["kind"] == "flat" and g["housing"] and g["rim_units"]]
    housing = {"rim_m": tall[0]["rim_m"], "rim_units": tall[0]["rim_units"], "block": tall[0]["block"]} if tall and parapet is None else None
    ev = [{"rule": "dwg_unused_block_roof", "block": b} for b in blocks[:4]]
    views = [g["block"] for g in geo if g["kind"] is not None or g["block"] in word_blocks]
    views += [n for n in blocks if n in word_blocks and n not in views]
    no_view = [(g["block"], g["reason"]) for g in geo if g["block"] not in views]
    clauses = [f"{g['block']}: {g['reason']}" for g in geo if g["block"] in views and g["reason"]]
    kept: list = []
    for c in clauses:                                   # whole clauses only: the note is cut between clauses, never inside one
        if kept and sum(len(k) + 2 for k in kept) + len(c) > NOTE_CLAUSES_MAX_CHARS:
            break
        kept.append(c)
    by_block = "; ".join(kept) + (f"; ... ({len(clauses) - len(kept)} more)" if len(kept) < len(clauses) else "")
    note = (f"{len(views)} building view(s) (section or elevation block definitions) of '{owner or 'the drawing'}' that no layout inserts "
            f"({', '.join(views[:3])}{' ...' if len(views) > 3 else ''}) "
            + ("draw " + ", ".join(f"{k} ({'; '.join(v[:2])})" for k, v in words.items()) if words else "name no roof word")
            + (f"; their roof line: {by_block}" if by_block else "")
            + (f"; not a view of a building: {'; '.join(f'{n}: {r}' for n, r in no_view[:3])}" if no_view else "")
            + (f"; views of other buildings left aside: {', '.join(f'{k} ({v})' for k, v in others.items())}" if others else "")
            + (f"; not read (too many strokes): {', '.join(skipped[:3])}" if skipped else ""))
    return {"blocks": blocks[:12], "owner": owner, "other_owners": others, "kind": kind, "words": {k: v[:4] for k, v in words.items()},
            "pitch_pct": pitch, "parapet": parapet, "housing": housing, "views": views,
            "geometry": [{k: v for k, v in g.items() if k != "strokes"} for g in geo][:6],
            "confidence": prm["roof_block_confidence"], "evidence": ev, "note": note}
