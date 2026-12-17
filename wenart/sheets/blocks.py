"""Plans of different blocks are never stacked into one house (structure round S1, 13 Dec 2026; user: "Terrible renders
continues you need to fix them").

What: ``resolve(plans, regions, docs, values, warnings, conflict, project_dir=None, decisions=None)`` runs in the sheets stage
after the plans got their levels (``levels.assign_levels``) and before the storeys are counted (``storeys.infer``). It matches
every plan to the block it belongs to by the drawing's own evidence, and when the plans belong to two or more blocks it
builds one of them:

1. a block title: a text ``A BLOK`` / ``BLOCK B`` / ``BAU 2`` ... on the plan (its box), else the nearest one within
   ``title_reach_m`` of the plan; a plan whose box holds two different titles is no block's;
2. the block's area table: the ground (``OTURUM``) and typical (``NORMAL``) areas on the block's plans, or within
   ``table_reach_h`` text heights of a title elsewhere (a site plan);
3. a plan without a title takes the block whose table its measured gross area matches (``storeys.gross_area``, within
   ``area_match``, the next block at least ``margin_min`` further), else the block whose titled plans have its outline size
   (within ``size_match``); a plan the evidence does not settle stays ``undecided`` (kept, listed, asked);
4. the block to build: the brief's ``blocks.build``, else the project's architect answer ``N1b:block``, else the block with the
   most plans (a tie: the one with a ground plan, then the first by its tag); ``decided_by`` and the margin are recorded;
5. the plans of the other blocks are left out (``use: ignored``, "another block, not built", listed in the self-check and the
   report); the plans of the built block that repeat one typical floor (outlines matching within ``copy_rms_m`` and
   ``copy_inside``) are one typical-floor plan standing for the run of storeys they were drawn for; a storey the block has no
   plan for takes the typical floor repeated (the plan above the gap stands for it: phase 1 completion, ``inferred`` with the
   reason). The storey count the plans' levels gave (``levels_count``) stays the count of the storeys (the ladder's
   ``plan_levels`` rung).

Why: real19's drawing holds two blocks ("A BLOK": 2+1 flats, ground 172 m2, upper 253 m2 on two plans; "B BLOK": 3+1, ground 206
m2, upper 289 m2 on one). The brief's ``plan_levels`` (a brief input, never truth) stacked A, B, A and a ground plan of 22 m
width into one house: the upper storey overhung the one below by 2 m on one side and stood back 0.8 m on the other and every
storey had its own window rhythm. Nothing checked which block a plan belongs to (``storeys._first`` and ``floor_role``
compare only the base plan).

How: pure Python on the sheets' regions (no model). The vision model may decide a plan the code leaves ``undecided``
(``decisions``: ``[{region, block, decided_by: agent, margin, reason}]``, Milestone 14); none is wired in this round. The record
(``sheets.json`` ``blocks``, ``building.json`` ``level_inference.storeys.blocks``, contract ``contracts.check_blocks``) lists
every plan with its block, ``decided_by`` and margin, the block built and why, the plans left out, the merged copies, the
typical floors and the open point ``N1b:block`` the architect asks the user (the brief's ``plan_levels`` is a brief input and
is asked again when the block evidence contradicts it). No project, layer or block name is used: the words are the title
words of the languages the pipeline reads (the way ``storeys.AREA_WORDS`` lists the area words).
"""
from __future__ import annotations

import copy
import math
import re
from typing import Callable, Optional

from wenart import building as B
from wenart import textfold as TF
from wenart.sheets import storeys as ST
from wenart.sheets.model import in_box, point_box_distance

OPEN_POINT_KEY = "N1b:block"            # the architect's open point (wenart/blender/architect_storeys.py)
RULE = "block_identity"
NO_EVIDENCE = "no "                  # the start of a ``by_area`` / ``by_size`` reason when there was nothing to compare
OTHER_BLOCK = ST.OTHER_BLOCK                 # the ``ignored_reason`` prefix of a plan of a block that is not built (one constant)
# The thresholds: ``BUILTIN`` is a copy of the ``block_reading:`` block of wenart/defaults.yaml (a test pins the two)
BUILTIN = {
    "title_reach_m": 3.0,         # a block title outside a plan's box but this near it names the plan's block
    "table_reach_h": 8.0,         # an area text this many title heights from a block title outside the plans is that block's
    "area_match": 0.12,           # a plan's gross area within this share of an area text of a block is that block's
    "margin_min": 0.05,           # ... and the next block's share is at least this much larger (else undecided)
    "size_match": 0.10,           # a plan's outline sides within this share of a titled plan of the block are that block's
    "copy_rms_m": 0.15,           # two plans of one block whose outlines fit within this RMS ...
    "copy_inside": 0.95,          # ... with this share of one over the other are copies of one typical floor
    "carry_near_m": 1.5,          # a room label of a repeated copy is carried into the typical floor's plan unless that plan labels a room this near
    "tie_residual_m": 0.25,       # a second label fit is a tie only when its summed label residual is within this of the best fit's (and moves a label more than carry_near_m)
    "outline_ents_max": 200000,   # a plan drawn with more entities than this is measured by its geometry box (its outline cannot be measured in a bounded time)
    "list_in_review": False,      # S15, R4: a block that is not built (and a plan no block fits) is listed in sheets.json needs_review (it STOPS the project) when True; else in project_blocks, the warnings and the report
    "outline_match": 0.02,        # a plan's outline area within this share of one area of a block's table is that table entry (S15, R4: a block's polygon)
}
_WORDS = "(?:" + "|".join(TF.BLOCK_TITLE_WORDS) + ")"     # the shared word table (wenart/textfold.py)
_LETTER_TAG = r"[A-Z]\d{0,2}(?![A-Z0-9])"
_NUMBER_TAG = r"\d{1,2}[A-Z]?(?![A-Z0-9])(?!\s*[/:]\s*\d{2})"        # ``1/100`` is a drawing scale, no pair of block numbers
# a title may name several blocks (``A-B BLOK``, ``A+B BLOK``, ``A/B BLOK``, ``A VE B BLOK``, ``BLOK A-B``): the tags joined by
# punctuation or a conjunction word of the shared word table; ``A BLOK - B BLOK`` is two titles in one text
SHARED_SEP = "+"                              # the joiner of the tags of a shared plan in a record (``A+B``)
_JOIN = r"(?:\s*[-+/&,]\s*|\s+(?:" + "|".join(TF.TAG_CONJUNCTION_WORDS) + r")\s+)"
_LETTERS = rf"{_LETTER_TAG}(?:{_JOIN}{_LETTER_TAG})*"
_NUMBERS = rf"{_NUMBER_TAG}(?:{_JOIN}{_NUMBER_TAG})*"
# A title names its block by a tag (``A``, ``B2``, ``2``) beside a block word. A note that merely carries such a word is not a
# title: a tag followed by ``=`` or a decimal number is a measure (``BINA H=12.50``); a number followed by a word is a count or
# a size (``BLOK 20 CM``, ``BINA : 4 KATLI``).
_AFTER_WORD = (rf"(?:(?P<b>{_LETTERS})(?!\s*=)(?!\s*\d+[.,]\d)"
               rf"|(?P<n>{_NUMBERS})(?![.,]\d)(?!\s*[-.:]?\s*[A-Z])(?!\s*=)(?!\s*\d+[.,]\d))")
TITLE_RE = re.compile(rf"(?<![A-Z0-9])(?:(?P<a>{_LETTERS}|{_NUMBERS})\s*[-.:]?\s*{_WORDS}(?![A-Z0-9])|{_WORDS}(?![A-Z0-9])\s*[-.:]?\s*{_AFTER_WORD})")
# a number (or a range) after a storey word is a storey number (``KAT 1-2 BLOK A``: block A, not block 1+2); ``1. BLOK A TIPI`` is block 1
_STOREYS = "(?:" + "|".join(TF.STOREY_TITLE_WORDS) + ")"
# ... and only where a tag follows the block word (``ZEMIN KAT 1. BLOK PLANI`` is block 1: the number is the block's, no tag follows)
STOREY_NUMBER_RE = re.compile(rf"(?<![A-Z0-9]){_STOREYS}\s*[-.:]?\s*\d{{1,2}}(?:\s*[-/&,+]\s*\d{{1,2}})*(?![A-Z0-9])"
                              rf"(?=\s*[-.:]?\s*{_WORDS}(?![A-Z0-9])\s*[-.:]?\s*{_AFTER_WORD})")


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``block_reading:`` block where PyYAML and the file are there)."""
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("block_reading") or {}))
    except (ImportError, OSError):
        pass
    return out


def tags_of(text) -> list:
    """Every block tag a text names, sorted (``A BLOK`` -> ``[A]``, ``A-B BLOK`` -> ``[A, B]``, ``A BLOK - B BLOK`` -> ``[A, B]``);
    empty when the text is no block title (pure)."""
    out = set()
    for m in TITLE_RE.finditer(STOREY_NUMBER_RE.sub(" ", ST._fold(text))):
        out.update(t for t in re.split(_JOIN, m.group("a") or m.group("b") or m.group("n")) if t)
    return sorted(out)


def tag_of(text) -> Optional[str]:
    """The block tag a title text names (``A BLOK`` -> ``A``, ``BLOCK B2`` -> ``B2``; a title that names several blocks ->
    ``A+B``, a shared plan's), else None (pure)."""
    tags = tags_of(text)
    return SHARED_SEP.join(tags) if tags else None


def split_tag(tag: Optional[str]) -> list:
    """``A+B`` -> ``[A, B]``; ``A`` -> ``[A]``; None -> ``[]`` (pure)."""
    return [t for t in str(tag).split(SHARED_SEP) if t] if tag else []


def is_other_block(r) -> bool:
    """True for a plan region this module left out as another block's."""
    return str(getattr(r, "ignored_reason", "") or "").startswith(OTHER_BLOCK)


# ---------------------------------------------------------------------------------------------------- the evidence
def titles(texts: list) -> list:
    """``[(tag, Txt, file)]`` of every block title among ``texts`` (``[(Txt, file)]``) (pure)."""
    out = []
    for t, f in texts:
        tag = tag_of(t.text)
        if tag:
            out.append((tag, t, f))
    return out


def plan_title(r, ttl: list, p: dict) -> tuple:
    """``(tag | None, method, margin, evidence)``: the block a plan's own titles name. Two different titles in its box: no
    block (``ambiguous``); none in its box: the nearest within ``title_reach_m`` of the box on the same file."""
    inside = [(tag, t) for tag, t, f in ttl if f == r.file and in_box(t.point, r.box)]
    tags = sorted({tag for tag, _ in inside})
    if len(tags) > 1:
        return None, "ambiguous", 0.0, [ST._ev(t, r.file, "block_title") for _, t in inside]
    if tags:
        return tags[0], "title", 1.0, [ST._ev(t, r.file, "block_title") for tag, t in inside if tag == tags[0]][:2]
    mpu = getattr(r, "metres_per_unit", None)
    if not mpu:
        return None, "none", 0.0, []
    near = sorted(((point_box_distance(t.point, r.box) * mpu, tag, t) for tag, t, f in ttl if f == r.file),
                  key=lambda x: (x[0], x[1]))
    near = [x for x in near if x[0] <= p["title_reach_m"]]
    if near and len({x[1] for x in near}) == 1:
        d, tag, t = near[0]
        return tag, "title_near", round(1.0 - d / p["title_reach_m"], 3), [ST._ev(t, r.file, "block_title", distance_m=round(d, 2))]
    return None, "none", 0.0, []


def tables(plans_by_tag: dict, ttl: list, items: list, regions: list, p: dict) -> dict:
    """``{tag: {"ground", "typical", "evidence"}}`` (pure): the area texts inside the plans of a tag, and those outside every
    plan within ``table_reach_h`` title heights of a title of the tag; the value a block's texts repeat most is its area."""
    votes: dict = {}

    def add(tag, item):
        votes.setdefault(tag, {}).setdefault(item["kind"], []).append(item)

    for item in items:
        if item["kind"] not in ("ground", "typical"):
            continue
        owner = next((tag for tag, rs in plans_by_tag.items() for r in rs
                      if r.file == item["file"] and in_box(item["point"], r.box)), None)
        if owner is not None:
            add(owner, item)
            continue
        if any(r.file == item["file"] and in_box(item["point"], r.box) for r in regions if r.use == "read"):
            continue
        best = None
        for tag, t, f in ttl:
            if f != item["file"]:
                continue
            h = max(float(getattr(t, "height", 0.0) or 0.0), 1e-9)
            d = ((item["point"][0] - t.point[0]) ** 2 + (item["point"][1] - t.point[1]) ** 2) ** 0.5
            if d <= p["table_reach_h"] * h and (best is None or d < best[0]):
                best = (d, tag)
        if best is not None:
            add(best[1], item)
    out = {}
    for tag, kinds in votes.items():
        rec = {"ground": None, "typical": None, "evidence": []}
        for kind, its in kinds.items():
            counts: dict = {}
            for it in its:
                counts[it["value"]] = counts.get(it["value"], 0) + 1
            value = max(counts, key=lambda v: (counts[v], -v))
            rec[kind] = value
            rec["evidence"] += next(it for it in its if it["value"] == value)["evidence"][:2]
        out[tag] = rec
    return out


def outline_of(r, p: Optional[dict] = None):
    """A plan's outline in metres: the stage's own (``storeys._outline_m``, cached), or, for a plan drawn with more than
    ``outline_ents_max`` entities whose outline the stage has not measured, the polygon of its geometry box (cached as
    ``_block_outline``; ``outline_source(r)`` says which) (pure)."""
    if hasattr(r, "_outline_metres"):
        return r._outline_metres
    n = len(getattr(r, "ents", None) or [])
    bound = int((p or BUILTIN)["outline_ents_max"])
    mpu = getattr(r, "metres_per_unit", None)
    if n <= bound or not mpu or getattr(r, "geometry_box", None) is None:
        return ST._outline_m(r)
    if not hasattr(r, "_block_outline"):
        from shapely.geometry import box as shp_box

        b = r.geometry_box
        r._block_outline = shp_box(b[0] * mpu, b[1] * mpu, b[2] * mpu, b[3] * mpu)
    return r._block_outline


def outline_source(r) -> str:
    """``geometry_box`` where ``outline_of`` fell back to the plan's geometry box, else ``outline`` (pure)."""
    return "geometry_box" if hasattr(r, "_block_outline") and not hasattr(r, "_outline_metres") else "outline"


def facts(r, p: Optional[dict] = None) -> dict:
    """``{"gross_m2", "long_m", "short_m", "outline_from", "ents"}`` of a plan's outline (None where it has none). A plan drawn with
    more than ``outline_ents_max`` entities is measured by its geometry box (``outline_from: geometry_box``, logged on the row) (pure)."""
    poly = outline_of(r, p)
    src = outline_source(r)
    gross = ST.gross_area(r) if src == "outline" else (round(poly.area, 1) if poly is not None else None)
    out = {"outline_from": src, "ents": len(getattr(r, "ents", None) or [])}
    if poly is None:
        return {"gross_m2": gross, "long_m": None, "short_m": None, **out}
    b = poly.bounds
    w, d = b[2] - b[0], b[3] - b[1]
    return {"gross_m2": gross, "long_m": round(max(w, d), 2), "short_m": round(min(w, d), 2), **out}


def _share(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return abs(a - b) / b if a and b else None


def by_area(fact: dict, tabs: dict, p: dict, ground: Optional[bool] = None) -> tuple:
    """``(tag | None, margin, reason)``: the block whose table the gross area matches (pure). ``ground`` says which areas count:
    a ground plan (True) is matched only against the blocks' ground areas, an upper plan (False) only against their typical
    areas (a ground plan never takes a block through the other block's typical area); None compares both."""
    g = fact.get("gross_m2")
    kinds = ("ground", "typical") if ground is None else (("ground",) if ground else ("typical",))
    shares = {}
    for tag, tab in tabs.items():
        cands = [s for s in (_share(g, tab.get(k)) for k in kinds) if s is not None]
        if cands:
            shares[tag] = min(cands)
    what = "gross area" if ground is None else f"gross area of a {'ground' if ground else 'upper'} plan"
    return _pick(shares, p["area_match"], p["margin_min"], what, g, "m2")


def outline_table(gross: Optional[float], tabs: dict, p: dict) -> Optional[dict]:
    """``{"block", "role", "table_m2", "off"}`` (pure; round S15, 17 Dec 2026, R4): the one entry of the blocks' area tables (a block's
    ``ground`` or ``typical`` area) that a plan's outline area is within ``outline_match`` of, else None. Two blocks within it (a
    tie), or one block's two entries, give None: the outline area then names no block. ``off`` is the share the area is away."""
    if not gross or not tabs:
        return None
    hits = []
    for tag, tab in tabs.items():
        for role in ("ground", "typical"):
            v = tab.get(role)
            sh = _share(gross, v)
            if sh is not None and sh <= p["outline_match"] + 1e-9:
                hits.append({"block": tag, "role": role, "table_m2": v, "off": round(sh, 4)})
    if len({h["block"] for h in hits}) != 1:
        return None
    return min(hits, key=lambda h: h["off"])


def has_evidence(reason: str) -> bool:
    """False when a ``by_area`` / ``by_size`` answer says there was nothing to compare (pure)."""
    return not str(reason).startswith(NO_EVIDENCE)


def by_size(fact: dict, titled: dict, p: dict) -> tuple:
    """``(tag | None, margin, reason)``: the block whose titled plans have this outline size (pure)."""
    shares = {}
    for tag, sizes in titled.items():
        cands = [max(_share(fact["long_m"], l), _share(fact["short_m"], s)) for l, s in sizes
                 if fact.get("long_m") and fact.get("short_m") and l and s]
        if cands:
            shares[tag] = min(cands)
    return _pick(shares, p["size_match"], p["margin_min"], "outline", fact.get("long_m"), "m long")


def _pick(shares: dict, match: float, margin_min: float, what: str, value, unit: str) -> tuple:
    if not shares:
        return None, 0.0, f"{NO_EVIDENCE}{what} to compare"
    order = sorted(shares.items(), key=lambda kv: kv[1])
    best_tag, best = order[0]
    nxt = order[1][1] if len(order) > 1 else 1.0
    margin = round(min(nxt - best, 1.0), 3)
    if best > match:
        return None, margin, f"{what} {value} {unit}: nearest block {best_tag} is {best * 100:.0f} % off (more than {match * 100:.0f} %)"
    if margin < margin_min:
        return None, margin, f"{what} {value} {unit}: blocks {order[0][0]} and {order[1][0]} fit alike (margin {margin})"
    return best_tag, margin, (f"{what} {value} {unit} is {best * 100:.1f} % off block {best_tag}'s, "
                              f"the next block {nxt * 100:.0f} % off")


# --------------------------------------------------------------------------------------------------------- the choice
def owns(row: dict, tag: str) -> bool:
    """Whether a plan row belongs to block ``tag``: the block its title names, or one of the blocks a shared plan's title names (pure)."""
    return row.get("block") == tag or tag in (row.get("shared") or [])


def is_shared(row: dict) -> bool:
    return bool(row.get("shared"))


def _has_ground(rows: list) -> bool:
    return any((r["level_order"] == 0) or r.get("role") == "ground" for r in rows)


def choose(blocks: list, rows: list, values: dict, answers: dict) -> dict:
    """``{"tag", "by", "margin", "reason"}`` (pure): the block to build."""
    tags = [b["tag"] for b in blocks]
    asked = ((values.get("blocks") or {}).get("build") or None)
    asked = ST._fold(asked).replace(" ", "") if asked else None
    for source, want in (("brief", asked), ("architect", ((answers.get(OPEN_POINT_KEY) or {}).get("params") or {}).get("block"))):
        want = ST._fold(want).replace(" ", "") if want else None
        hit = next((t for t in tags if ST._fold(t) == want), None) if want else None
        if hit:
            return {"tag": hit, "by": source, "margin": 1.0,
                    "reason": f"the {'brief (blocks: build)' if source == 'brief' else 'answer to ' + OPEN_POINT_KEY} names block {hit}"}
    counts = {b["tag"]: len(b["plans"]) for b in blocks}
    ground = {b["tag"]: _has_ground([r for r in rows if owns(r, b["tag"])]) for b in blocks}
    order = sorted(tags, key=lambda t: (-counts[t], not ground[t], t))
    top = order[0]
    second = order[1]
    total = sum(counts.values()) or 1
    if counts[top] > counts[second]:
        reason = f"block {top} has the most plans ({counts[top]}; block {second} {counts[second]})"
        margin = round((counts[top] - counts[second]) / total, 3)
    elif ground[top] and not ground[second]:
        reason = (f"blocks {top} and {second} have {counts[top]} plans each; block {top} has a ground plan, block "
                  f"{second} none")
        margin = 0.0
    else:
        reason = f"blocks {top} and {second} have {counts[top]} plans each and the same ground plans: the first by its tag"
        margin = 0.0
    return {"tag": top, "by": "code", "margin": margin, "reason": reason}


def room_texts(r) -> list:
    """The room-name texts (``Txt``) of a plan: its labelled rooms (``generic.labels.room_name_runs``, the reading's own test)
    (pure; a plan without texts has none)."""
    texts = getattr(r, "texts", None)
    if not texts:
        return []
    try:
        from wenart.ingest.generic import labels as GL
        from wenart.sheets import classify as CL

        keep = {t.id for t in GL.room_name_runs(CL.text_runs(r))}
    except (AttributeError, ImportError):
        return []
    return [t for t in texts if t.id in keep]


def label_name(t) -> str:
    """The name a room label carries (its words of two or more letters, no area or size): ``SALON 30.0M2`` -> ``SALON`` (pure)."""
    return " ".join(re.findall(r"[A-Z]{2,}", ST._fold(t.text)))


def _transforms(moving, reference, p: dict) -> list:
    """Every way ``moving``'s outline fits ``reference``'s within ``copy_rms_m``: the four rotations, each also mirrored
    (``register.fit_ring`` takes one rotation at a time, so a symmetric outline gives several): ``[{rotation_deg, mirrored,
    shift, rms_m}]``, ``p_ref = R(rotation) M p + shift`` with ``M`` the mirror about the y axis when ``mirrored`` (pure)."""
    from shapely import affinity
    from wenart.sheets import register as RG

    out = []
    for mirrored in (False, True):
        poly = affinity.scale(moving, -1.0, 1.0, origin=(0.0, 0.0)) if mirrored else moving
        for theta in (0.0, 90.0, 180.0, 270.0):
            fit = RG.fit_ring(poly, reference, rotations=(theta,))
            if fit["rms_m"] <= p["copy_rms_m"]:
                out.append({"rotation_deg": theta, "mirrored": mirrored, "shift": fit["shift"], "rms_m": fit["rms_m"]})
    return out


def _apply(tr: dict, x: float, y: float) -> tuple:
    from wenart.sheets import register as RG

    if tr["mirrored"]:
        x = -x
    px, py = RG._rot(tr["rotation_deg"]) @ [x, y]
    return float(px) + tr["shift"][0], float(py) + tr["shift"][1]


def label_fit(rep, cp, p: dict) -> tuple:
    """``(transform | None, agreeing, why, tied)``: the turn or mirror of ``cp`` on ``rep`` that puts the room labels both plans
    share (same name) onto each other (within ``carry_near_m``); the most agreeing, then the lowest outline RMS, then no
    mirror, then no turn. ``agreeing``: ``[(name, copy text id)]`` of that transform. ``tied``: another transform that
    agrees as many labels (e.g. one shared label on the outline's axis of symmetry): the fit is then ambiguous (None
    otherwise). A plan with no labelled room (or outlines that do not fit) gives ``(None, [], why, None)``. The outline fits
    are cached on ``rep`` per copy (the same pair is asked by the copy test and by the carrying) (pure)."""
    ro, co = outline_of(rep, p), outline_of(cp, p)
    mpu_r, mpu_c = getattr(rep, "metres_per_unit", None), getattr(cp, "metres_per_unit", None)
    if ro is None or co is None or not mpu_r or not mpu_c:
        return None, [], "an outline is missing", None
    cache = rep.__dict__.setdefault("_transform_cache", {})
    if cp.id not in cache:
        cache[cp.id] = _transforms(co, ro, p)
    cands = cache[cp.id]
    if not cands:
        return None, [], f"the outlines do not fit within {p['copy_rms_m']} m (turned, mirrored or not)", None
    rl, cl = room_texts(rep), room_texts(cp)
    if not rl or not cl:
        return None, [], "a plan has no labelled room", None
    scored = []
    for tr in cands:
        agree, resid = [], 0.0
        for t in cl:
            x, y = _apply(tr, t.point[0] * mpu_c, t.point[1] * mpu_c)
            near = [math.hypot(x - u.point[0] * mpu_r, y - u.point[1] * mpu_r) for u in rl if label_name(u) == label_name(t)]
            if near and min(near) <= p["carry_near_m"]:
                agree.append((label_name(t), t.id))
                resid += min(near)
        scored.append(((len(agree), -round(resid, 6), -tr["rms_m"], not tr["mirrored"], tr["rotation_deg"] == 0.0), tr, agree, resid))
    scored.sort(key=lambda x: x[0], reverse=True)
    _key, tr, agree, resid = scored[0]
    if not agree:
        return None, [], "no room label the plans share lies at the same place under any turn or mirror of the outline", None
    # a tie: another transform agrees as many labels with a label residual within ``tie_residual_m`` of the best fit's AND puts a
    # label the best fit does not match more than ``carry_near_m`` elsewhere (a copy-pasted plan whose shared label lies near the
    # outline's axis has a clearly better fit; two fits that land every other label alike do not differ)
    agreed = {i for _, i in agree}
    tied = None
    for _k, tr2, agree2, resid2 in scored[1:]:
        if len(agree2) != len(agree) or abs(resid2 - resid) > p["tie_residual_m"]:
            continue
        moved = []
        for t in cl:
            if t.id in agreed:
                continue
            x1, y1 = _apply(tr, t.point[0] * mpu_c, t.point[1] * mpu_c)
            x2, y2 = _apply(tr2, t.point[0] * mpu_c, t.point[1] * mpu_c)
            if math.hypot(x1 - x2, y1 - y2) > p["carry_near_m"]:
                moved.append(t.text)
        if moved:
            tied = dict(tr2, moves=moved)
            break
    return tr, agree, f"{len(agree)} shared room label(s) agree (rotation {tr['rotation_deg']:.0f}, mirrored {tr['mirrored']})", tied


def copy_frame(rep, cp, p: dict) -> dict:
    """Where the ignored copy ``cp`` stands on its representative ``rep`` (pure; round M2, 13 Dec 2026): ``{"into", "rotation_deg",
    "mirrored", "shift", "rms_m", "mpu", "into_mpu", "by": "labels" | "outline"}`` (``p_rep_m = R(rotation) M p_copy_m + shift``, the
    maths of ``carry_labels``), or ``{"into", "reason"}`` where the fit is missing or ambiguous (the shared room labels agree as well
    under another turn or mirror; an outline with several fits and no label to choose between them). A copy still carries texts
    beside its drawing (a site note such as a street name); this frame brings them into the plan that is read, so the site-note rule
    of the completion counts them as carriers of the same block (``to_plan``)."""
    mpu_r, mpu_c = getattr(rep, "metres_per_unit", None), getattr(cp, "metres_per_unit", None)
    tr, _agree, why, tied = label_fit(rep, cp, p)
    by = "labels"
    if tr is None and why.startswith("a plan has no labelled room"):
        cands = rep.__dict__.get("_transform_cache", {}).get(cp.id) or []
        if len(cands) == 1:                              # an outline with one fit needs no label to say how it lies
            tr, by = cands[0], "outline"
        elif cands:
            why = f"{len(cands)} turns or mirrors of the outline fit and no room label tells them apart"
    if tr is None:
        return {"into": rep.id, "reason": why}
    if tied is not None:
        return {"into": rep.id, "reason": f"the shared labels agree as well under {_name_of(tr)} as under {_name_of(tied)}: ambiguous"}
    return {"into": rep.id, "rotation_deg": tr["rotation_deg"], "mirrored": tr["mirrored"], "shift": [round(v, 4) for v in tr["shift"]],
            "rms_m": tr["rms_m"], "mpu": mpu_c, "into_mpu": mpu_r, "by": by}


def to_plan(frame: dict, point) -> Optional[list]:
    """A point of the copy's drawing (its sheet units) in the representative's sheet units through ``copy_frame``'s record (pure);
    None where the record has no fit."""
    if not frame or frame.get("rotation_deg") is None or not frame.get("mpu") or not frame.get("into_mpu"):
        return None
    x, y = _apply(frame, float(point[0]) * frame["mpu"], float(point[1]) * frame["mpu"])
    return [x / frame["into_mpu"], y / frame["into_mpu"]]


def _name_of(tr: dict) -> str:
    return f"rotation {tr['rotation_deg']:.0f}{', mirrored' if tr['mirrored'] else ''}"


def _copies(a, b, p: dict) -> Optional[dict]:
    rec = ST.stacks(a, b)
    if rec is None:
        return None
    ok = rec["rms_m"] <= p["copy_rms_m"] and rec["inside"] >= p["copy_inside"]
    rec = dict(rec)
    if ok and room_texts(a) and room_texts(b):
        # two plans with labelled rooms are copies only when their labels say so too: a different layout inside the same
        # outline is another floor
        tr, agree, why, _tied = label_fit(a, b, p)
        if tr is None:
            ok = False
            rec["labels"] = f"not copies: {why}"
        else:
            rec["labels"] = why
    return dict(rec, copy=ok)


def carry_labels(rep, others: list, p: dict) -> tuple:
    """``(carried, notes)`` (in place: ``rep.carried_texts``): the room labels of the copies ``others`` that the representative
    plan ``rep`` lacks, carried into ``rep``'s own drawing frame so the reading names the rooms of every storey the typical
    floor stands for. The copy is put on ``rep`` by the turn or mirror of its outline that matches the room labels both plans
    share (``label_fit``); with no shared label that agrees nothing is carried and ``notes`` says why. A label is carried
    only where it lands inside ``rep``'s outline (+0.1 m) and ``rep`` labels no room within ``carry_near_m`` of it (``rep``'s
    own label wins). ``inferred``, method ``copy_plan``, with the source plan."""
    from shapely.geometry import Point

    out: list = []
    notes: list = []
    mpu_r = getattr(rep, "metres_per_unit", None)
    ro = outline_of(rep, p)
    if not mpu_r or ro is None:
        return out, notes
    have = [(t.point[0] * mpu_r, t.point[1] * mpu_r) for t in room_texts(rep)]
    inside = ro.buffer(0.1)
    for m in others:
        mpu_m = getattr(m, "metres_per_unit", None)
        texts = room_texts(m)
        if not texts or not mpu_m:
            continue
        tr, agree, why, tied = label_fit(rep, m, p)
        if tr is None:
            notes.append(f"{m.id}: no label carried into {rep.id}: {why}")
            continue
        k = mpu_m / mpu_r
        n_out, n_have = len(out), len(have)
        for t in texts:
            x, y = _apply(tr, t.point[0] * mpu_m, t.point[1] * mpu_m)
            if not inside.contains(Point(x, y)) or any(math.hypot(x - hx, y - hy) <= p["carry_near_m"] for hx, hy in have):
                continue
            ux, uy = x / mpu_r, y / mpu_r
            hw, hh = (t.box[2] - t.box[0]) * k / 2.0, (t.box[3] - t.box[1]) * k / 2.0
            if tr["rotation_deg"] % 180.0 == 90.0:
                hw, hh = hh, hw
            have.append((x, y))
            out.append({"id": f"copy_plan:{m.id}:{t.id}", "text": t.text, "box": [round(v, 3) for v in (ux - hw, uy - hh, ux + hw, uy + hh)],
                        "height": round(float(t.height) * k, 4),
                        "rotation_deg": round((t.rotation_deg + (0.0 if tr["mirrored"] else tr["rotation_deg"])) % 360.0, 2),
                        "from_region": m.id, "from_entity": t.id, "into_region": rep.id, "method": "copy_plan", "label": "inferred",
                        "transform": {"rotation_deg": tr["rotation_deg"], "mirrored": tr["mirrored"], "rms_m": tr["rms_m"],
                                      "shared_labels": [a for a, _ in agree]},
                        "reason": (f"{rep.id} labels no room here and its copy {m.id} (outline RMS {tr['rms_m']} m, rotation "
                                   f"{tr['rotation_deg']:.0f}, mirrored {tr['mirrored']}, {len(agree)} shared label(s) agree) labels "
                                   f"'{t.text}': the label is carried into the typical floor"),
                        "evidence": {"file": getattr(m, "file", None), "entity": t.id, "method": "inferred", "rule": "copy_plan",
                                     "confidence": 0.6, "text": t.text, "source_plan": m.id}})
        if tied is not None and len(out) > n_out:
            # the shared labels fit two turns or mirrors equally (one label on the outline's axis of symmetry): where the other
            # labels belong is a guess, so nothing is carried from this copy
            notes.append(f"{m.id}: no label carried into {rep.id}: the shared labels agree as well under {_name_of(tr)} as under "
                         f"{_name_of(tied)} ({', '.join(tied['moves'])} would land in different rooms): ambiguous")
            del out[n_out:], have[n_have:]
    rep.carried_texts = out
    return out, notes


def typical_runs(kept: list, p: dict, names: dict, ground_ids: frozenset = frozenset()) -> tuple:
    """``(runs, merged)`` (in place on the plans' levels): the kept plans of the built block grouped into typical floors. Plans
    whose outlines are copies of each other are one typical floor: the highest stands for the run of storeys they were drawn
    for and the others are left out as repeats; the storeys between two plans, and below the first one, that no plan draws are
    stood for by the plan above them (``inferred``). A ground plan (``ground_ids``: the ground floor by its level, or by its area
    against the block's footprint) is never merged: its layout is its own."""
    kept = sorted(kept, key=lambda r: r.level["order"])
    groups: list = []
    for r in kept:
        placed = False
        for g in groups:
            if r.id in ground_ids or g[-1].id in ground_ids:
                continue
            c = _copies(r, g[-1], p)
            if c is not None and c["copy"] and not r.level.get("typical") and not g[-1].level.get("typical"):
                g.append(r)
                placed = True
                break
        if not placed:
            groups.append([r])
    merged, runs = [], []
    prev_top = None
    for g in groups:
        lo = g[0].level["order"]
        hi = max(m.level["order"] for m in g)
        if any(m.level.get("typical") for m in g):
            prev_top = max(prev_top or 0, hi)
            continue
        # the representative copy is the one with the most labelled rooms (ties: the highest); the labels of the others are
        # carried into it where it lacks them
        counts = {m.id: len(room_texts(m)) for m in g}
        rep = max(g, key=lambda m: (counts[m.id], m.level["order"]))
        others = [m for m in g if m is not rep]
        carried, carry_notes = carry_labels(rep, others, p) if others else ([], [])
        top = [m for m in g if counts[m.id] == counts[rep.id]]
        label_sets = {m.id: sorted({label_name(t) for t in room_texts(m)}) for m in top}
        tie = len(top) > 1 and len({tuple(v) for v in label_sets.values()}) > 1
        representative = {"region": rep.id, "labelled_rooms": counts, "tie": tie,
                          "reason": (f"{rep.id} labels the most rooms ({counts[rep.id]}; " + ", ".join(f"{k} {v}" for k, v in counts.items()
                                                                                                      if k != rep.id) + ")"
                                     if len(top) == 1 else f"{len(top)} plans label {counts[rep.id]} rooms: the highest ({rep.id}) is the "
                                     f"representative"),
                          **({"tie_texts": {m.id: [n for n in label_sets[m.id] if any(n not in label_sets[o.id] for o in top if o is not m)]
                                            for m in top}} if tie else {})}
        if prev_top is not None and lo > prev_top + 1:
            lo = prev_top + 1                                   # the storeys no plan draws: the plan above stands for them
        elif prev_top is None and lo > 1:
            lo = 1                                              # no ground plan: the ground floor is the typical plan's (storeys.infer)
        own_orders = {m.level["order"] for m in g}
        run = list(range(lo, hi + 1))
        if len(run) > 1 or len(g) > 1:
            typ_label = ST.typical_name(rep.level["label"])
            labels = [ST._label_for(o, rep.level["label"], typ_label, names) for o in run]
            infer_ids = [B.level_id(o) for o in run if o not in own_orders]
            was = dict(order=rep.level["order"], label=rep.level["label"])
            rep.level.update(order=run[0], id=B.level_id(run[0]), label=labels[0],
                             typical={"label": typ_label, "orders": run, "ids": [B.level_id(o) for o in run],
                                      "labels": labels, "inferred": infer_ids, "how": "block",
                                      "block": {"rule": RULE, "was": was, "merged": [m.id for m in others]}})
            runs.append({"region": rep.id, "orders": run, "level_ids": [B.level_id(o) for o in run], "inferred": infer_ids,
                         "merged": [m.id for m in others],
                         "representative": representative, "carry_notes": carry_notes,
                         "carried_labels": [{"text": c["text"], "from_region": c["from_region"], "into_region": c["into_region"],
                                             "method": c["method"]} for c in carried],
                         "reason": (f"{rep.id} stands for {', '.join(B.level_id(o) for o in run)}: "
                                    + (f"{', '.join(m.id for m in others)} repeat{'s' if len(g) == 2 else ''} it (outlines fit "
                                       f"within {p['copy_rms_m']} m, {p['copy_inside'] * 100:.0f} % inside); " if len(g) > 1 else "")
                                    + (f"{', '.join(infer_ids)} {'has' if len(infer_ids) == 1 else 'have'} no plan of this block: the typical floor is repeated"
                                       if infer_ids else "every storey of the run is drawn")
                                    + (f"; {len(carried)} room label(s) of {', '.join(sorted({c['from_region'] for c in carried}))} "
                                       f"carried into {rep.id} (copy_plan, inferred)" if carried else ""))})
        for m in others:
            m.use, m.ignored_reason = "ignored", f"repeats {rep.id}: the same block and a matching outline (one typical floor)"
            merged.append({"region": m.id, "into": rep.id, "level_id": B.level_id(m.level["order"]),
                           "frame": copy_frame(rep, m, p)})
        prev_top = hi
    return runs, merged


# --------------------------------------------------------------------------------------------------------- the stage
def resolve(plans: list, regions: list, docs: list, values: dict, warnings: list, conflict: Callable,
            project_dir=None, decisions: Optional[list] = None, needs_review: Optional[list] = None) -> Optional[dict]:
    """The block record (the module docstring), or None when the drawing names no two blocks (the plans are untouched). The
    plans of the blocks that are not built are left out of ``plans`` (in place) and ``regions`` marks them ``ignored``."""
    p = params()
    texts = ST.evidence_texts(regions, docs)
    ttl = titles(texts)
    if len({t for tag, _t, _f in ttl for t in split_tag(tag)}) < 2:
        return None
    read = [r for r in plans if r.use == "read" and r.level]
    if len(read) < 2:
        return None
    rows, tagged = [], {}
    for r in read:
        tag, method, margin, ev = plan_title(r, ttl, p)
        names = split_tag(tag)
        fact = facts(r, p)
        rows.append({"region": r.id, "level_id": r.level["id"], "level_order": r.level["order"],
                     "block": names[0] if len(names) == 1 else None,
                     "decided_by": "title" if names else "undecided", "method": method, "margin": margin,
                     "evidence": ev, "reason": None, **fact, "role": None, "_r": r,
                     **({"user_level": r.user_level} if getattr(r, "user_level", None) else {}),
                     **({"shared": names} if len(names) > 1 else {})})
        if len(names) == 1:
            tagged.setdefault(names[0], []).append(r)
    for row in rows:
        if row.get("outline_from") == "geometry_box":
            warnings.append(f"block reading: plan {row['region']} is drawn with {row['ents']} entities (over {p['outline_ents_max']}): "
                            f"its size is its geometry box ({row['gross_m2']} m2, {row['long_m']} x {row['short_m']} m), not its outline (inferred)")
    items = ST.area_items(texts)
    tabs = tables(tagged, [x for x in ttl if SHARED_SEP not in x[0]], items, regions, p)
    sizes = {tag: [(x["long_m"], x["short_m"]) for x in rows if x["block"] == tag and x["long_m"]] for tag in tagged}
    by_region = {d["region"]: d for d in decisions or [] if isinstance(d, dict) and d.get("region")}
    for row in rows:
        row["outline_table"] = outline_table(row.get("gross_m2"), tabs, p)       # round S15: the table entry the outline area is
    for row in rows:
        if is_shared(row):
            # a plan shared by several blocks (a title naming two or more): it belongs to each, and its area is the sum of theirs
            have = [tabs.get(t) for t in row["shared"]]
            if row["gross_m2"] and all(have):
                summed = {k: (sum(h[k] for h in have) if all(h.get(k) for h in have) else None) for k in ("ground", "typical")}
                row["role"] = _role(row["gross_m2"], summed, p)
                if row["role"] is None:
                    row["table_mismatch"] = (f"its gross area {row['gross_m2']:.0f} m2 is none of the summed tables of blocks "
                                             f"{', '.join(row['shared'])} ({summed.get('ground')} / {summed.get('typical')} m2)")
            row["reason"] = (f"its title names blocks {', '.join(row['shared'])}: a plan shared by them, it belongs to each and "
                             f"stays with whichever is built")
            continue
        tab = tabs.get(row["block"]) if row["block"] else None
        if row["block"] and tab and row["gross_m2"]:
            row["role"] = _role(row["gross_m2"], tab, p)
            if row["role"] is None:
                row["table_mismatch"] = (f"its gross area {row['gross_m2']:.0f} m2 is none of block {row['block']}'s table "
                                         f"({tab.get('ground')} / {tab.get('typical')} m2)")
        if row["block"]:
            row["reason"] = f"block title {'on the plan' if row['method'] == 'title' else 'beside the plan'}"
            ot = row.get("outline_table")
            if ot and ot["block"] != row["block"]:
                # the title wins (a drawing slip, a parcel number: S15 diagnosis of real19's r5), the disagreement is a finding
                row["table_vs_title"] = (f"its outline area {row['gross_m2']:.1f} m2 is block {ot['block']}'s {ot['role']} area "
                                         f"{ot['table_m2']:g} m2 ({ot['off'] * 100:.1f} % off) but its title names block {row['block']}")
            continue
        if row["method"] == "ambiguous":
            row["reason"] = "its box holds titles of two blocks"
        agent = by_region.get(row["region"])
        if agent and agent.get("block"):
            row.update(block=agent["block"], decided_by="agent", margin=float(agent.get("margin") or 0.0),
                       reason=str(agent.get("reason") or "decided by the reading agent"), method="agent",
                       model=agent.get("model"), round=agent.get("round"))
            continue
        tag_a, m_a, why_a = by_area(row, tabs, p, ground=row["level_order"] == 0)
        tag_s, m_s, why_s = by_size(row, sizes, p)
        both = has_evidence(why_a) and has_evidence(why_s)
        ot = row.get("outline_table")
        if ot and (both and tag_a != tag_s or not (tag_a or tag_s)):
            # round S15: the code's two signals do not agree or none speaks, and the outline area is one entry of one block's table
            # within ``outline_match``: that block's polygon (a tighter match than ``area_match``)
            row.update(block=ot["block"], decided_by="code", margin=round(1.0 - ot["off"] / p["outline_match"], 3) if p["outline_match"] else 1.0,
                       method="outline_area", role=ot["role"],
                       reason=(f"its outline area {row['gross_m2']:.1f} m2 is block {ot['block']}'s {ot['role']} area {ot['table_m2']:g} m2 "
                               f"({ot['off'] * 100:.1f} % off, within {p['outline_match'] * 100:.0f} %)"
                               + (f"; {why_a}; {why_s}" if both and tag_a != tag_s else "")))
        elif both and tag_a != tag_s:
            # the area and the outline size both speak and do not agree (or one finds no block): the plan is undecided
            row["reason"] = (f"its area ({why_a}) and its outline ({why_s}) do not name the same block")
        elif tag_a or tag_s:
            tag, margin, why, method = (tag_a, m_a, why_a, "area_table") if tag_a else (tag_s, m_s, why_s, "outline")
            if both:
                why, margin = f"{why_a}; {why_s}", min(m_a, m_s)
                method = "area_table+outline"
            row.update(block=tag, decided_by="code", margin=margin, method=method, reason=why)
            tab = tabs.get(tag)
            row["role"] = _role(row["gross_m2"], tab, p) if tab and row["gross_m2"] else None
        else:
            row["reason"] = f"{why_a}; {why_s}" if why_a != why_s else why_a
    block_tags = sorted({row["block"] for row in rows if row["block"]})
    if len(block_tags) < 2:
        return None
    blocks = [{"tag": tag, "plans": [x["region"] for x in rows if owns(x, tag)],
               "table": ({k: tabs[tag][k] for k in ("ground", "typical")} if tag in tabs else None),
               "table_evidence": (tabs[tag]["evidence"] if tag in tabs else []),
               "ground_plan": _has_ground([x for x in rows if owns(x, tag)])} for tag in block_tags]
    choice = choose(blocks, rows, values, ST._project_answers(project_dir))
    built = choice["tag"]
    # the storeys the plans' levels give: the built block's own plans (the shared ones too) and the plans no block claims; the plans of
    # the other blocks never set the storey count of the block that is built
    levels_all = [x["level_order"] for x in rows if owns(x, built) or (x["block"] is None and not is_shared(x))]
    levels_count = max(levels_all) + 1 if levels_all and max(levels_all) >= 0 else None
    ids_before = {x["region"]: x["level_id"] for x in rows}
    built_sizes = [(x["long_m"], x["short_m"]) for x in rows if x["block"] == built and x["long_m"]]
    own_plans = [x["_r"] for x in rows if x["block"] == built]
    for row in rows:
        if is_shared(row) and built in row["shared"]:
            rest = [t for t in row["shared"] if t != built]
            areas = [max([x["gross_m2"] for x in rows if x["block"] == t and x["gross_m2"]]
                         or [v for v in (tabs.get(t) or {}).values() if isinstance(v, (int, float)) and v] or [0.0]) for t in rest]
            out = outside_built(row["_r"], own_plans, p, (", ".join(rest), sum(areas)) if all(areas) else None)
            if out is not None:
                row["outside_built_m2"], row["outside_built_share"], row["outside_built_reason"] = (
                    out["outside_m2"], out["share"], out["reason"])
                if out["unowned_m2"] is not None:
                    row["outside_built_unowned_m2"] = out["unowned_m2"]
            else:
                row["outside_built_reason"] = (f"nothing could be measured: the outline of this plan or of the built block's own plans is "
                                               f"missing, so the part outside block {built} is not known")
                warnings.append(f"block {built}: shared plan {row['region']}: {row['outside_built_reason']}")
    for row in rows:
        if row["block"] is None and not is_shared(row):       # a plan no evidence placed stays in the built block's stack: does its outline fit?
            row["fits_built"], row["fit_reason"] = _fits(row, built, built_sizes, p)
    # a plan no block claims and that does not fit the built block is not stacked into it (the user can force it with the brief's
    # ``blocks: build`` or the answer to N1b: then it stays)
    drop = choice["by"] == "code"
    not_built, left_out = [], []
    for row in rows:
        r = row.pop("_r")
        row["built"] = owns(row, built) or (row["block"] is None and not is_shared(row))
        if not drop and row["built"] and row.get("fits_built") is False:
            row["kept_by"], row["truth_role"] = choice["by"], "brief_input"          # the user's choice keeps it; its level is a brief input
        if drop and row["block"] is None and not is_shared(row) and row.get("fits_built") is False:
            row["built"] = False
            r.use = "ignored"
            r.ignored_reason = (f"{OTHER_BLOCK}: fits no block, it does not fit the built block {built} ({row['fit_reason']}); "
                                f"the typical floor of block {built} is repeated for its storey")
            left_out.append({"region": r.id, "level_id": row["level_id"], "level_order": row["level_order"],
                             "reason": r.ignored_reason})
            warnings.append(f"{r.file} {r.id}: fits no block and does not fit the built block {built} ({row['fit_reason']}): "
                            f"left out, not stacked ({ids_before[r.id]} by the brief); the typical floor is repeated for it")
        if not row["built"] and r.use == "read":
            label = SHARED_SEP.join(row["shared"]) if is_shared(row) else row["block"]
            r.use = "ignored"
            r.ignored_reason = f"{OTHER_BLOCK} (block {label}; block {built} is built: {choice['reason']})"
            not_built.append({"region": r.id, "level_id": row["level_id"], "block": label,
                              "reason": r.ignored_reason})
            warnings.append(f"{r.file} {r.id}: the plan of block {label} ({ids_before[r.id]} by the brief) is another "
                            f"block, not built; block {built} is built ({choice['reason']})")
        row["_plan"] = r
    plans[:] = [r for r in plans if r.use == "read"]
    kept = [row["_plan"] for row in rows if row["built"] and row["_plan"].use == "read" and owns(row, built)]
    undecided = [row["region"] for row in rows if row["block"] is None and not is_shared(row)]
    names: dict = {}
    ground_ids = frozenset(row["region"] for row in rows if row["level_order"] == 0 or row.get("role") == "ground")
    runs, merged = typical_runs(kept, p, names, ground_ids)
    for lo in left_out:
        run = next((t for t in runs if lo["level_order"] in t["orders"] or lo["level_order"] < t["orders"][0]), None)
        if run is not None:
            run.setdefault("left_out", []).append(lo["region"])
            run["reason"] += f"; {lo['level_id']} has no plan of this block ({lo['region']} fits no block): the typical floor is repeated"
            if lo["level_id"] not in run["inferred"]:
                run["inferred"].append(lo["level_id"])
    for m in merged:
        warnings.append(f"block {built}: plan {m['region']} ({m['level_id']}) repeats {m['into']}: one typical floor")
    for run in runs:
        warnings.append(f"block {built}: {run['reason']} (inferred)")
        rp = run.get("representative") or {}
        if rp.get("tie"):
            warnings.append(f"block {built}: the copies of one typical floor label as many rooms but not the same ones "
                            f"({'; '.join(f'{k}: {v}' for k, v in (rp.get('tie_texts') or {}).items())}): {rp['reason']}")
        for note in run.get("carry_notes") or []:
            warnings.append(f"block {built}: {note}")
    for row in rows:
        row.pop("_plan", None)
        row["evidence"] = row["evidence"][:2]
    moved = [{"region": x["region"], "was": ids_before[x["region"]], "now": next((q.level["id"] for q in plans if q.id == x["region"]), None)}
             for x in rows if x["built"] and owns(x, built)]
    moved = [m for m in moved if m["now"] and m["now"] != m["was"]]
    options = list(block_tags)
    misfit = [x["region"] for x in rows if x["block"] is None and not is_shared(x) and x.get("fits_built") is False]
    annex = [x for x in rows if (x.get("outside_built_share") or 0.0) > p["size_match"]]
    if not undecided:
        stacked = ""
    elif left_out:
        stacked = (f" No evidence places {', '.join(undecided)} in a block and its outline does not fit block {built}: "
                   f"{', '.join(x['region'] for x in left_out)} is left out, not stacked, and the typical floor of block {built} is "
                   f"repeated for its storey (the brief's blocks: build or this answer keeps it).")
    else:
        stacked = (f" No evidence places {', '.join(undecided)} in a block; it stays in the stack of block {built}"
                   + (f" although its outline does not fit it ({', '.join(misfit)}; kept because the choice is the {choice['by']}'s)"
                      if misfit else "") + ".")
    if annex:
        stacked += (" " + "; ".join(f"{x['region']} is shared by blocks {', '.join(x['shared'])} and {x['outside_built_m2']} m2 "
                                    f"({x['outside_built_share'] * 100:.0f} %) of it stands outside block {built}'s outline"
                                    + (f" and {x['outside_built_unowned_m2']} m2 of it belong to no block (it is larger than the blocks it names)"
                                       if x.get("outside_built_unowned_m2") is not None else "")
                                    + " (built whole, drawn content)" for x in annex) + ".")
    open_point = {"key": OPEN_POINT_KEY, "default": built, "options": options, "severity": "major",
                  "question": (f"The drawing holds {len(block_tags)} blocks ({', '.join(block_tags)}); their plans cannot be "
                               f"stacked into one house. Block {built} is built ({choice['reason']}).{stacked} Which block should be built? "
                               f"The brief's plan_levels ({', '.join(f'{k} = {v}' for k, v in ids_before.items())}) is a brief input and "
                               f"is asked again where it contradicts the block evidence")}
    rec = {"rule": RULE, "label": "inferred", "n_blocks": len(block_tags), "tags": block_tags, "blocks": blocks,
           "plans": [{k: v for k, v in x.items() if not k.startswith("_")} for x in rows], "built": built,
           "built_by": choice["by"], "built_margin": choice["margin"], "built_reason": choice["reason"],
           "not_built": not_built, "merged": merged, "typical": runs, "levels_count": levels_count,
           "levels_moved": moved, "undecided": undecided, "undecided_misfit": misfit, "left_out": left_out, "open_point": open_point, "params": p}
    rec["project_blocks"] = project_blocks(rec, rows, kept, runs, regions, not_built, left_out)
    for x in rows:
        if x.get("user_level") and not x["built"] and x.get("block") and x["block"] != built:
            conflict("other", [x["region"]],
                     f"the brief's plan_levels answer puts plan {x['region']} at '{x['user_level']}' ({ids_before[x['region']]}) in the house of "
                     f"block {built}, but the block evidence puts it in block {x['block']} ({x['reason']})",
                     f"the plan is not stacked into block {built} (a brief input is not truth); block {x['block']} is listed for review (project_blocks), "
                     f"not built; the question {OPEN_POINT_KEY} asks which block")
        if x.get("table_vs_title"):
            conflict("other", [x["region"]], f"plan {x['region']}: {x['table_vs_title']}",
                     f"the title is kept (block {x['block']}); the table entry is listed for review")
    listed = [{"region": ", ".join(x["plans"]) or None, "file": None, "reason": x["listed"]}
              for x in rec["project_blocks"]["blocks"] if x["listed"]]
    listed += [{"region": lo["region"], "file": None,
                "reason": f"plan {lo['region']} matches no block of the area table: an unidentified block or an earlier design; "
                          f"it is left out, not stacked and not built ({lo['reason']})"} for lo in left_out]
    if needs_review is not None and p["list_in_review"]:
        needs_review.extend(listed)
    else:
        warnings.extend(f"blocks: listed for review, not built: {n['reason']}" for n in listed)
    if choice["by"] != "brief" and choice["by"] != "architect":
        conflict("other", [x["region"] for x in rows],
                 f"the plans belong to {len(block_tags)} blocks ({', '.join(block_tags)}) that the brief's plan_levels stack into "
                 f"one house; block {built} is built, {', '.join(n['region'] for n in not_built) or 'no plan'} left out",
                 f"block {built} built ({choice['reason']}); the question {OPEN_POINT_KEY} asks which block")
    warnings.append(f"blocks: the drawing holds {len(block_tags)} blocks ({', '.join(block_tags)}); plans of different blocks are "
                    f"not stacked: block {built} is built by {choice['by']} ({choice['reason']}), "
                    f"{', '.join(f'{n['region']} (block {n['block']})' for n in not_built) or 'no plan'} not built"
                    + (f"; {', '.join(undecided)} undecided (kept)" if undecided else "") + f"; open point {OPEN_POINT_KEY}")
    return rec


def project_blocks(rec: dict, rows: list, kept: list, runs: list, regions: list, not_built: list, left_out: list) -> dict:
    """The project's block table (round S15, 17 Dec 2026, R4: a drawing that names two blocks holds two buildings, not storeys):
    ``{"rule": "project_blocks", "label": "inferred", "built", "blocks": [{"tag", "table", "plans", "storeys", "built", "placement",
    "listed"}], "site_plans": [region ids], "unidentified": [region ids]}`` (pure). ``storeys`` are the level ids of the block (the
    built block's: its plans' levels and the typical floors' runs; another block's: the levels the brief or the titles gave its plans,
    which are not stacked into the built house). ``placement`` says whether the site plan puts the block on its own parcel: this round
    reads no parcel positions, so the answer is always ``not_read`` and a block that is not built is ``listed`` (a reason for
    ``needs_review``), never built silently."""
    built = rec["built"]
    site = sorted(r.id for r in regions if getattr(r, "cls", None) == "site_plan")
    out = []
    for b in rec["blocks"]:
        tag = b["tag"]
        mine = [x for x in rows if owns(x, tag)]
        if tag == built:
            lv = {q.level["id"] for q in kept if getattr(q, "level", None)}
            for run in runs:
                lv |= set(run.get("level_ids") or []) | set(run.get("inferred") or [])
        else:
            lv = {x["level_id"] for x in mine}
        placement = {"state": "not_read", "site_plans": site,
                     "reason": ("the site plan's parcels are not matched to the blocks' outlines in this reading: no block is placed on its own "
                                "parcel (a second block is built only where the site plan places it unambiguously)")}
        listed = None
        if tag != built:
            listed = (f"block {tag} (plan(s) {', '.join(x['region'] for x in mine) or 'none'}; table {b['table']}) is another building of the "
                      f"project, listed and not built: block {built} is built ({rec['built_reason']}); {placement['reason']}")
        out.append({"tag": tag, "table": b.get("table"), "plans": [x["region"] for x in mine], "storeys": sorted(lv),
                    "built": tag == built, "placement": placement, "listed": listed})
    return {"rule": "project_blocks", "label": "inferred", "built": built, "blocks": out, "site_plans": site,
            "unidentified": [lo["region"] for lo in left_out]}


def tag_levels(rec: Optional[dict], levels: list) -> None:
    """Put ``block`` on every level record that is a storey of the built block (in place; round S15)."""
    pb = rec.get("project_blocks") if isinstance(rec, dict) else None
    if not isinstance(pb, dict):
        return
    owner = {}
    for b in pb.get("blocks") or []:
        if not b.get("built"):
            continue                    # a block that is not built has no level in this building (its plans' level ids are the brief's)
        for lid in b.get("storeys") or []:
            owner.setdefault(lid, []).append(b["tag"])
    for lv in levels or []:
        tags = owner.get(lv.get("id")) if isinstance(lv, dict) else None
        if tags and len(tags) == 1:
            lv["block"] = tags[0]
    from wenart.schema import contracts as CT

    CT.enforce(CT.check_level_blocks(levels, pb) + [m for lv in levels or [] if isinstance(lv, dict) and "block" in lv
                                                    for m in CT.check_level({"id": lv.get("id"), "elevation": 0, "ceiling_height": 1, "block": lv["block"]})],
               "the block of the levels")


def report_lines(rec: Optional[dict], heading: str = "## Blocks") -> list:
    """The report's section on the blocks (the sheets report and the reading's self-check): the plans with their block, how it
    was decided and the margin, the block built, the plans left out as another block's, the typical floors and the open point
    (pure)."""
    if not rec:
        return []
    cell = lambda v: str(v if v is not None else "-").replace("|", "/")
    lines = ["", heading, "",
             f"The drawing holds **{rec['n_blocks']} blocks** ({', '.join(rec['tags'])}); their plans are not stacked into one house. "
             f"Block **{rec['built']}** is built by {rec['built_by']} (margin {rec['built_margin']}): {rec['built_reason']}.", "",
             "| plan | level by the brief | block | decided by | margin | gross m2 | role | why |", "|---|---|---|---|---|---|---|---|"]
    for x in rec["plans"]:
        lines.append(f"| {x['region']}{'' if x.get('built') else ' (not built)'} | {x['level_id']} | "
                     f"{cell(x['block'] or (SHARED_SEP.join(x['shared']) if x.get('shared') else None))} | "
                     f"{x['decided_by']} | {x['margin']} | {cell(x.get('gross_m2'))} | {cell(x.get('role'))} | {cell(x.get('reason'))} |")
    for n in rec["not_built"]:
        lines.append(f"\n- {n['region']} ({n['level_id']} by the brief): **another block, not built** (block {n['block']}).")
    for t in rec["typical"]:
        lines.append(f"\n- Typical floor (inferred): {t['reason']}.")
    for m in rec["merged"]:
        lines.append(f"\n- {m['region']} ({m['level_id']}) is left out: it repeats {m['into']}.")
    if rec.get("undecided"):
        out = {x["region"] for x in rec.get("left_out") or []}
        kept = [r for r in rec["undecided"] if r not in out]
        if kept:
            lines.append(f"\n- Undecided (kept in the stack, asked): {', '.join(kept)}.")
        for x in rec.get("left_out") or []:
            lines.append(f"\n- {x['region']} ({x['level_id']} by the brief): **fits no block**, left out, not stacked: {x['reason']}.")
        for x in rec["plans"]:
            if x.get("fit_reason") and x["region"] in rec["undecided"]:
                lines.append(f"  - {x['region']}: {x['fit_reason']}.")
    op = rec["open_point"]
    lines.append(f"\nOpen point {op['key']} ({op['severity']}): {op['question']}; default {op['default']}, choices {op['options']} "
                 f"(brief `blocks: {{build: X}}`).")
    return lines


def _fits(row: dict, built: str, sizes: list, p: dict) -> tuple:
    """``(True | False | None, reason)``: whether a plan the evidence did not place has the outline size of one of the built
    block's plans (within ``size_match``); None where there is no size to compare (pure)."""
    if not (row.get("long_m") and row.get("short_m") and sizes):
        return None, f"no outline to compare with block {built}"
    best = min(max(_share(row["long_m"], l), _share(row["short_m"], s)) for l, s in sizes)
    if best <= p["size_match"]:
        return True, f"its outline {row['long_m']} x {row['short_m']} m is {best * 100:.1f} % off a plan of block {built}"
    return False, (f"its outline {row['long_m']} x {row['short_m']} m is {best * 100:.0f} % off the nearest plan of block "
                   f"{built} (more than {p['size_match'] * 100:.0f} %): it does not fit the stack")


def outside_built(plan, built_plans: list, p: dict, others: Optional[tuple] = None) -> Optional[dict]:
    """``{outside_m2, share, against, reason, unowned_m2}``: how much of a shared plan's outline stands outside the outline of the
    built block's plan it fits best (``register.fit_ring``, the nearest of the built block's own plans), None where an outline is
    missing. ``others``: ``(names, m2)`` of the other blocks the plan is shared with and their area (None: not known). Nothing
    moves: the shared plan is drawn content and is built whole; this is the record of the part outside, and of how much of it
    belongs to no block where it is larger than the other blocks (pure)."""
    from shapely import affinity
    from wenart.sheets import register as RG

    po = outline_of(plan, p)
    if po is None or po.area <= 0:
        return None
    best = None
    for q in built_plans:
        qo = outline_of(q, p)
        if qo is None or qo.area <= 0:
            continue
        fit = RG.fit_ring(po, qo)
        moved = affinity.translate(affinity.rotate(po, fit["rotation_deg"], origin=(0.0, 0.0)), *fit["shift"])
        out = moved.difference(qo.buffer(0.1)).area
        if best is None or out < best[0]:
            best = (out, q.id, moved.area)
    if best is None:
        return None
    area, against, whole = best
    share = area / whole if whole else 0.0
    area = round(area, 1)
    head = f"{area:.1f} m2 ({share * 100:.0f} %) of its outline stands outside the outline of {against}, the built block's plan it fits best"
    unowned = None
    if area <= 0.0:
        reason = f"its outline lies within the outline of {against}, the built block's plan it fits best: nothing of it stands outside"
    elif not others or not others[1]:
        reason = f"{head}; the area of the other block(s) it is shared with is not known (built whole, drawn content, kept)"
    elif area > others[1] * (1.0 + p["size_match"]):
        unowned = round(area - others[1], 1)
        reason = (f"{head}, but the other block(s) {others[0]} have only {others[1]:.0f} m2: the plan is larger than the blocks it names, "
                  f"{unowned:.1f} m2 of it belong to no block (built whole, drawn content, kept)")
    else:
        reason = f"{head}: the part that is block(s) {others[0]}'s (about {others[1]:.0f} m2) is built too (drawn content, kept)"
    return {"outside_m2": area, "share": round(share, 3), "against": against, "reason": reason, "unowned_m2": unowned}


def _role(gross: float, tab: dict, p: dict) -> Optional[str]:
    """``typical`` / ``ground``: which of the block's two areas a plan's gross area is (within ``area_match``), else None."""
    cands = [(abs(gross - tab[k]) / tab[k], k) for k in ("typical", "ground") if tab.get(k)]
    if not cands:
        return None
    share, role = min(cands)
    return role if share <= p["area_match"] else None
