"""``verify``: every proposal of the reasoning reader measured by code against the drawing (round R1, item 4).

What: ``verify(project, packet, proposals, out)`` reads ``proposals.json`` (strictly: a file the format refuses is refused whole,
``schemas.Rejected``), measures every proposal against the packet's reading and its DXF drawings, and writes

- ``verdicts.json``: one record per proposal, ``verdict`` = ``accepted_from_documents`` (the drawing's geometry or texts confirm it),
  ``accepted_inferred`` (nothing contradicts it; it is built and labelled ``inferred``) or ``rejected`` (a measurement contradicts it);
  each with its ``checks`` (name, ok, the number, the limit), ``message`` (the measurement in one sentence), ``effect`` (what ``apply``
  does: a typed record, never a coordinate) and ``changes_draft`` (False where the proposal only confirms the draft);
- ``feedback.md`` for the next round: what was rejected and why, what was accepted, what the self-check still finds, the questions
  nobody answered;
- ``orchestrator/log.json`` and ``log.md`` (``wenart.agent.log.AgentLog``: an ``edit`` per accepted proposal, a ``rejected_edit`` per
  rejected one, with the failed checks).

Why: the model is the hypothesis, the drawing is the verification (CLAUDE.md, "Hypothesise, then verify"). A proposal never moves or
deletes a drawn line the checks confirm: a wall that bounds a room, lies on a wall layer and is drawn by the document stays a wall.
No check here asks a model; every number is measured on the drawing with the same instruments as ``measure``.

How: one function per proposal kind (``v_<kind>``), each returning ``(verdict, message, checks, effect, changes)``; ``question_answer``
unwraps into the kind it answers. Thresholds: ``defaults.yaml`` ``reading_agent:`` (``params()``).
"""
from __future__ import annotations

import copy
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Optional

from wenart.read_bakeoff import readings as RD
from wenart.reading_agent import fit as FT
from wenart.reading_agent import order as OD
from wenart.reading_agent import ident as IDENT
from wenart.reading_agent import params
from wenart.reading_agent import pointed as PT
from wenart.reading_agent import questions as Q
from wenart.reading_agent import schemas as SC
from wenart.reading_agent import standing as ST
from wenart.reading_agent.draft import page_side
from wenart.reading_agent.measure import AREA_TEXT_RE
from wenart.reading_agent.source import REPO, ResolveError, Source, Thing, read_json, write_json
from wenart.sheets import levels as LV
from wenart.sheets import titles as TT
from wenart.sheets.classify import PLAN_CLASSES

FROM_DOCUMENTS, INFERRED, REJECTED = "accepted_from_documents", "accepted_inferred", "rejected"
VERDICTS = (FROM_DOCUMENTS, INFERRED, REJECTED)
VERDICTS_NAME = "verdicts.json"
FEEDBACK_NAME = "feedback.md"
VERDICTS_VERSION = 1
STOREY_CLASSES = PLAN_CLASSES + ("roof_plan",)
SIDES = ("up", "down", "left", "right")


def r3(v):
    return None if v is None else round(float(v), 3)


def chk(name: str, ok: bool, value=None, limit=None, note: str = "") -> dict:
    out = {"name": name, "ok": bool(ok)}
    if value is not None:
        out["value"] = value
    if limit is not None:
        out["limit"] = limit
    if note:
        out["note"] = note
    return out


class Reject(Exception):
    """A proposal is refused before any measurement (an id that does not exist, a thing of the wrong kind)."""


class Ctx:
    """What a verdict needs: the reading and its drawings, the draft and the questions of the packet, the thresholds."""

    def __init__(self, src: Source, draft: dict, questions: list, p: dict):
        self.src, self.draft, self.p = src, draft, p
        self.questions = {q["id"]: q for q in questions}
        self.regions = {r["id"]: r for r in draft.get("regions") or []}
        self.completions = list(draft.get("completions") or [])
        self.dry: list = []             # round R4 (cause 2): what accepted proposals changed in memory while the file is measured (``dry_apply``)
        self.dry_snap: Optional[dict] = None   # ... and the lists as the packet holds them, taken before the first one (``undry`` puts them back)
        self.standing: dict = {}        # round R4 (cause 8): the packet's standing items by id (``standing.json``): what a ``standing_veto`` may point at
        self.pins: dict = {}            # round R2 (item 4, review B2): level id -> where the file's verified anchors put it, composed along the chain (``compose_pins``)
        self.round: Optional[int] = None  # round R10 (cause 1): the round being verified; a thing a proposal makes in memory (``dry_apply``) carries its ``made_by`` as the file will

    # ------------------------------------------------------------------------------------------------ helpers
    def thing(self, ref: str, *kinds) -> Thing:
        try:
            t = self.src.resolve(ref)
        except ResolveError as exc:
            raise Reject(str(exc)) from None
        if kinds and t.kind not in kinds:
            raise Reject(f"{ref} is a {t.kind}, this proposal needs a {' or '.join(kinds)}")
        return t

    def region(self, ref: str) -> dict:
        r = self.src.regions.get(ref)
        if r is None:
            raise Reject(f"{ref} is no region of the packet (regions: {', '.join(sorted(self.src.regions)[:12])})")
        return r

    def level(self, ref: str) -> dict:
        lv = self.src.levels.get(ref)
        if lv is None:
            raise Reject(f"{ref} is no level of the reading (levels: {', '.join(sorted(self.src.levels))})")
        return lv

    def title_of(self, rid: str) -> str:
        return str(((self.src.regions.get(rid) or {}).get("title") or {}).get("text") or "")

    def texts_of_region(self, rid: str, limit: int = 3000) -> list:
        r = self.src.regions.get(rid) or {}
        if not r.get("box"):
            return []
        return self.src.texts_in(r.get("file"), r["box"], limit=limit)

    def order_of_level(self, lid: str):
        return (self.src.levels.get(lid) or {}).get("order")


def norm_texts(rows: list, title: str = "") -> set:
    out = set()
    tt = TT.fold(title) if title else None
    for x in rows:
        s = TT.fold(x["text"])
        if len(s) >= 2 and s != tt and not s.replace(".", "").replace(",", "").replace("+", "").replace("-", "").isdigit():
            out.add(s)
    return out


def region_pin(cx, rid: str) -> dict:
    """What the pipeline matches a pinned region against when it reads the drawings again (review of 9 Dec 2026): the region's own
    drawing box (DXF units), its title text and its file. An id alone is a position in the reader's list, not an identity."""
    r = cx.src.regions.get(rid) or {}
    box = r.get("box")
    return {"box": [round(float(v), 3) for v in box] if box else None, "title": cx.title_of(rid) or None, "file": r.get("file")}


# ------------------------------------------------------------------------------------------------------ region_class
def v_region_class(cx: Ctx, rec: dict):
    p, src = cx.p, cx.src
    rid = rec["points_at"][0]
    r = cx.region(rid)
    want = rec["answer"]["class"]
    have = r.get("class")
    f = r.get("features") or {}
    title = cx.title_of(rid)
    tcls = (TT.class_of(title) or (None,))[0] if title else None
    labels, pairs, swings = int(f.get("room_labels") or 0), int(f.get("wall_pairs") or 0), int(f.get("door_swings") or 0)
    plan_like = labels >= p["plan_like_room_labels"] and pairs >= p["plan_like_wall_pairs"] and swings >= p["plan_like_door_swings"]
    plan_evidence = labels >= p["plan_room_labels_min"] and pairs >= p["plan_wall_pairs_min"]
    checks = [chk("draft_class", True, have), chk("title_class", True, tcls),
              chk("room_labels", True, labels), chk("wall_pairs", True, pairs), chk("door_swings", True, swings)]
    effect = {"op": "region_class", "region": rid, "class": want, "was": have, "pin": region_pin(cx, rid)}
    if want == have:
        why = f"the draft reads it the same ({r.get('class_method')}, confidence {r.get('class_confidence')})"
        return FROM_DOCUMENTS, f"{rid} is {want}: {why}", checks, effect, False
    by_title = r.get("class_method") == "title" and tcls == have and have is not None
    if by_title and want != tcls:
        checks.append(chk("title_confirms_the_draft", False, title[:60], want))
        return REJECTED, f"the title of {rid} ({title[:60]!r}) reads as {tcls}, not {want}", checks, effect, True
    if want in PLAN_CLASSES:
        ok = plan_evidence
        checks.append(chk("plan_evidence", ok, {"room_labels": labels, "wall_pairs": pairs},
                          {"room_labels": p["plan_room_labels_min"], "wall_pairs": p["plan_wall_pairs_min"]}))
        if labels < 1 and pairs < p["plan_wall_pairs_min"]:
            return REJECTED, f"{rid} holds {labels} room labels and {pairs} wall face pairs: no plan", checks, effect, True
        if ok:
            return FROM_DOCUMENTS, (f"{rid} holds {labels} room labels, {pairs} wall face pairs and {swings} door swings: "
                                    f"the drawing is a plan"), checks, effect, True
        return INFERRED, f"{rid} has {labels} room labels and {pairs} wall face pairs: weak for a plan, nothing against it", checks, effect, True
    if want == "roof_plan":
        slopes = sum(1 for x in cx.texts_of_region(rid) if TT.slope_pct(x["text"], roof=True) is not None)
        checks += [chk("slope_texts", slopes >= 1, slopes, 1), chk("room_labels_few", labels < 2, labels, 2)]
        if labels >= 2:
            return REJECTED, f"{rid} holds {labels} room labels: a roof plan names no rooms", checks, effect, True
        if slopes or tcls == "roof_plan":
            return FROM_DOCUMENTS, f"{rid}: {slopes} slope texts" + (f", title {title[:40]!r}" if tcls == "roof_plan" else ""), checks, effect, True
        return INFERRED, f"{rid}: no slope text, {labels} room labels; nothing against a roof plan", checks, effect, True
    if want == "schedule":
        n = sum(1 for x in cx.texts_of_region(rid) if AREA_TEXT_RE.search(x["text"]))
        ok = n >= p["schedule_area_texts_min"]
        checks.append(chk("area_texts", ok, n, p["schedule_area_texts_min"]))
        if plan_like:
            return REJECTED, f"{rid} reads as a plan ({labels} room labels, {pairs} wall face pairs, {swings} door swings)", checks, effect, True
        return (FROM_DOCUMENTS if ok else INFERRED), f"{rid}: {n} area texts", checks, effect, True
    # section, elevation, site_plan, detail, title_block, legend, 3d_view, other
    checks.append(chk("not_plan_like", not plan_like, {"room_labels": labels, "wall_pairs": pairs, "door_swings": swings},
                      {"room_labels": p["plan_like_room_labels"], "wall_pairs": p["plan_like_wall_pairs"],
                       "door_swings": p["plan_like_door_swings"]}))
    if plan_like:
        return REJECTED, (f"{rid} reads as a plan: {labels} room labels, {pairs} wall face pairs, {swings} door swings; "
                          f"it is no {want}"), checks, effect, True
    if want == "site_plan":
        area = TT.site_area_sheet(cx.texts_of_region(rid), *_site_area_params())        # round S13 (review D20): a block-area table is a site sheet
        checks.append(chk("block_area_table", bool(area), area))
        if area:
            return FROM_DOCUMENTS, (f"{rid}: the texts hold the block-area table words {', '.join(area['classes'])} and {area['areas']} area texts"), \
                checks, effect, True
    if want in ("elevation", "section"):
        area = TT.site_area_sheet(cx.texts_of_region(rid), *_site_area_params())
        if area:
            checks.append(chk("block_area_table", True, area))
            return REJECTED, (f"{rid} holds the block-area table words {', '.join(area['classes'])} and {area['areas']} area texts: a site sheet, "
                              f"no {want}"), checks, effect, True
        views = [v for v in cx.src.elevations().values() if v["region"] == rid]       # round S13: the rule reader measured a drawn view in it
        checks.append(chk("drawn_views", bool(views), len(views)))
        if views and all(v["class"] == want for v in views):
            effect["views"] = [v["id"] for v in views]
            effect["facades"] = [v.get("side") for v in views]
            return FROM_DOCUMENTS, (f"{rid}: {len(views)} drawn view(s) with storey lines and level marks ({', '.join(str(v.get('side')) for v in views)})"), \
                checks, effect, True
    if tcls == want or (want == "site_plan" and (f.get("site_words") or f.get("street_words"))):
        return FROM_DOCUMENTS, f"{rid}: " + (f"title {title[:40]!r} reads as {tcls}" if tcls == want else "site words are written on it"), \
            checks, effect, True
    return INFERRED, f"{rid}: no plan evidence ({labels} room labels, {pairs} wall face pairs); nothing against {want}", checks, effect, True


# ------------------------------------------------------------------------------------------------------ storey
def elevation_of(cx: Ctx, spec: dict) -> tuple:
    """``(value, ref, how)`` of an elevation reference of a ``storey`` answer; ``Reject`` when the reference reads none."""
    (key, ref), = spec.items()
    if key == "from_text":
        t = cx.thing(ref, "text")
        marks = TT.marks_of(t.text)
        v = marks[0] if marks else RD.mark_of(t.text)
        if v is None:
            raise Reject(f"the text {ref} ({(t.text or '')[:40]!r}) reads no elevation")
        return float(v), ref, f"the text {ref} reads {t.text!r}"
    if key == "from_mark":
        m = cx.src.marks.get(ref)
        if m is None or m.get("value") is None:
            raise Reject(f"{ref} is no level mark of the reading")
        return float(m["value"]), ref, f"the level mark {ref} ({m.get('raw')!r})"
    lv = cx.level(ref)
    if lv.get("elevation") is None:
        raise Reject(f"level {ref} has no elevation")
    return float(lv["elevation"]), ref, f"the same as {ref}"


def elevation_problems(cx: Ctx, own_level: Optional[str], order, value: float) -> list:
    """The checks of an elevation against the other levels' (distinct, ordered, a storey apart)."""
    p = cx.p
    checks = []
    others = [lv for lv in cx.src.levels.values() if lv["id"] != own_level and lv.get("elevation") is not None
              and (own_level is None or lv.get("order") != cx.order_of_level(own_level))]
    for lv in sorted(others, key=lambda v: (v.get("order", 0), v["id"])):
        d = value - float(lv["elevation"])
        if abs(d) <= p["elevation_tol_m"]:
            checks.append(chk(f"distinct_from_{lv['id']}", False, r3(value), r3(lv["elevation"]),
                              f"{lv['id']} stands at the same elevation"))
        if order is not None and lv.get("order") is not None and lv["order"] != order:
            below = lv["order"] < order
            ok = d > 0 if below else d < 0
            if not ok:
                checks.append(chk(f"order_with_{lv['id']}", False, r3(value), r3(lv["elevation"]),
                                  f"storey {order} must lie {'above' if below else 'below'} storey {lv['order']}"))
    ordered = sorted(float(lv["elevation"]) for lv in others)
    below = max((e for e in ordered if e < value - p["elevation_tol_m"]), default=None)
    above = min((e for e in ordered if e > value + p["elevation_tol_m"]), default=None)
    for nb in (below, above):
        if nb is not None and abs(value - nb) < p["storey_min_m"]:
            checks.append(chk("storey_rise", False, r3(abs(value - nb)), p["storey_min_m"],
                              f"{abs(value - nb):.2f} m to the storey at {nb:+.2f} m is less than a storey"))
    return checks


def v_storey(cx: Ctx, rec: dict):
    p = cx.p
    rid = rec["points_at"][0]
    r = cx.region(rid)
    cls = r.get("class")
    ans = rec["answer"]
    name = ans["level_name"]
    checks = [chk("region_class", cls in STOREY_CLASSES, cls, "a plan")]
    effect = {"op": "storey", "region": rid, "level_name": name, "pin": region_pin(cx, rid)}
    if cls not in STOREY_CLASSES:
        return REJECTED, f"{rid} is a {cls}: a storey is named on a plan (propose region_class first)", checks, effect, True
    mine = LV.level_of(name)
    order = mine.order if mine is not None else None
    title = cx.title_of(rid)
    theirs = LV.level_of(title) if title else None
    own_level = cx.src.level_of_region(rid)
    effect.update({"order": order, "kind": mine.kind if mine else None, "level": own_level})
    if theirs is not None and mine is not None and (theirs.order != mine.order or theirs.kind != mine.kind):
        checks.append(chk("title_names_this_storey", False, {"title": theirs.label, "order": theirs.order},
                          {"proposal": mine.label, "order": mine.order}))
        return REJECTED, (f"the title {title[:60]!r} of {rid} names {theirs.label!r} (order {theirs.order}); the proposal says "
                          f"{name!r} (order {mine.order})"), checks, effect, True
    value = None
    how = ""
    if ans.get("elevation"):
        try:
            value, ref, how = elevation_of(cx, ans["elevation"])
        except Reject as exc:
            checks.append(chk("elevation_readable", False, None, None, str(exc)))
            return REJECTED, str(exc), checks, effect, True
        effect.update({"elevation": r3(value), "elevation_from": ref})
        bad = elevation_problems(cx, own_level, order if order is not None else cx.order_of_level(own_level or ""), value)
        checks += bad
        if bad:
            return REJECTED, f"elevation {value:+.2f} m ({how}): " + "; ".join(b["note"] for b in bad), checks, effect, True
        checks.append(chk("elevation_fits_the_stack", True, r3(value)))
    lv = cx.src.levels.get(own_level or "") or {}
    same_label = mine is not None and lv and lv.get("label") and (LV.level_of(str(lv["label"])) or mine).order == mine.order
    title_ok = theirs is not None and mine is not None
    elev_ok = value is None or (lv.get("elevation") is not None and abs(float(lv["elevation"]) - value) <= p["elevation_tol_m"]) \
        or any(abs(m - value) <= p["elevation_tol_m"] for m in TT.marks_of(title))
    changes = not (same_label and elev_ok)
    effect["was"] = {"label": lv.get("label"), "elevation": lv.get("elevation")}
    if title_ok and elev_ok:
        return FROM_DOCUMENTS, (f"the title {title[:50]!r} names {theirs.label!r}" + (f"; {how} agrees with the drawing" if how else "")), \
            checks, effect, changes
    return INFERRED, ("no title names the storey" if theirs is None else "the title agrees") + (f"; elevation {value:+.2f} m from {how}"
                                                                                               if value is not None else ""), \
        checks, effect, changes


# ------------------------------------------------------------------------------------------------------ repeat_of
def v_repeat_of(cx: Ctx, rec: dict):
    p = cx.p
    rid, other = rec["points_at"][0], rec["answer"]["repeat_of"]
    a, b = cx.region(rid), cx.region(other)
    effect = {"op": "repeat_of", "region": rid, "of": other, "pin": region_pin(cx, rid), "of_pin": region_pin(cx, other)}
    checks = [chk("two_regions", rid != other, rid, other)]
    if rid == other:
        return REJECTED, "a region cannot repeat itself", checks, effect, True
    plans = STOREY_CLASSES
    checks.append(chk("both_plans", a.get("class") in plans and b.get("class") in plans, [a.get("class"), b.get("class")], "plans"))
    if a.get("class") not in plans or b.get("class") not in plans:
        return REJECTED, f"{rid} is a {a.get('class')} and {other} a {b.get('class')}: only plans repeat", checks, effect, True
    (w1, h1), (w2, h2) = (a.get("box_m") or [0, 0]), (b.get("box_m") or [0, 0])
    sizes = sorted(((w1, h1), (h1, w1)), key=lambda t: abs(t[0] - w2) + abs(t[1] - h2))[0]
    dw = abs(sizes[0] - w2) / max(w2, 1e-6)
    dh = abs(sizes[1] - h2) / max(h2, 1e-6)
    d = max(dw, dh)
    t1, t2 = norm_texts(cx.texts_of_region(rid), cx.title_of(rid)), norm_texts(cx.texts_of_region(other), cx.title_of(other))
    jac = len(t1 & t2) / len(t1 | t2) if (t1 | t2) else 0.0
    checks += [chk("same_size", d <= p["repeat_size_tol"], r3(d), p["repeat_size_tol"]),
               chk("same_texts", jac >= p["repeat_text_min"], r3(jac), p["repeat_text_min"],
                   f"{len(t1 & t2)} of {len(t1 | t2)} texts shared")]
    effect["measured"] = {"size_difference": r3(d), "text_share": r3(jac)}
    draft_copy = (cx.regions.get(rid) or {}).get("copy") or {}
    if d > p["repeat_size_reject"]:
        return REJECTED, f"{rid} is {w1:.1f} x {h1:.1f} m and {other} {w2:.1f} x {h2:.1f} m: sizes differ by {d:.0%}", checks, effect, True
    if jac < p["repeat_text_reject"] and (t1 or t2):
        return REJECTED, f"{rid} and {other} share {jac:.0%} of their texts ({len(t1 & t2)} of {len(t1 | t2)})", checks, effect, True
    already = draft_copy.get("of") == other
    if d <= p["repeat_size_tol"] and jac >= p["repeat_text_min"]:
        return FROM_DOCUMENTS, (f"{rid} and {other}: same size within {d:.1%}, {jac:.0%} of the texts shared"
                                + (" (the draft reads it the same)" if already else "")), checks, effect, not already
    return INFERRED, f"{rid} and {other}: size differs by {d:.1%}, {jac:.0%} of the texts shared; nothing decisive", checks, effect, not already


# ------------------------------------------------------------------------------------------------------ stacking_anchor
def level_centre(cx: Ctx, t: Thing, level: str):
    if t.bcentre():
        return t.bcentre()
    c = t.centre()
    return tuple(cx.src.to_building(level, c)) if c and cx.src.to_building(level, c) else None


def is_drawn_wall(w: dict) -> bool:
    """A wall the drawing itself draws (round R2, item 1): not a completion (a hull wall, a parapet, a copy: ``inferred``) and with at
    least one evidence entry that is no inference (``vector``, ``ocr``, ``derived``). Only these measure a registration: the
    walls the pipeline adds along a hull follow the registration, they do not test it."""
    if w.get("inferred"):
        return False
    ev = w.get("evidence") or []
    return any(e.get("method") not in (None, "inferred") for e in ev) if ev else False


def drawn_walls(cx: Ctx, level: str) -> tuple:
    """``(drawn, inferred)`` walls with a start and an end on a level."""
    ws = [w for w in cx.src.reading.of_level("walls", level) if w.get("start") and w.get("end")]
    return [w for w in ws if is_drawn_wall(w)], [w for w in ws if not is_drawn_wall(w)]


def wall_union(cx: Ctx, level: str, shift=(0.0, 0.0), drawn_only: bool = True, rotate=None, flip=None):
    """The buffered union of a level's walls (the drawn ones only by default), moved by ``shift`` (building metres); with ``rotate``
    ``(degrees, pivot)`` turned about the pivot first (``p' = R (p - pivot) + pivot + shift``, as ``register.pin_level`` moves a storey)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    drawn, other = drawn_walls(cx, level)
    if flip:                                     # round R5 (cause 2): ``(axis degrees, pivot)``: mirrored about the axis through the pivot first
        from wenart.sheets import register as RG

        fm, pv = RG.reflection_matrix(flip[0]), flip[1]

        def mv(q):
            x, y = q[0] - pv[0], q[1] - pv[1]
            return (float(fm[0, 0] * x + fm[0, 1] * y) + pv[0] + shift[0], float(fm[1, 0] * x + fm[1, 1] * y) + pv[1] + shift[1])
    elif rotate:
        c, s_ = math.cos(math.radians(rotate[0])), math.sin(math.radians(rotate[0]))
        pv = rotate[1]

        def mv(q):
            x, y = q[0] - pv[0], q[1] - pv[1]
            return (c * x - s_ * y + pv[0] + shift[0], s_ * x + c * y + pv[1] + shift[1])
    else:
        def mv(q):
            return (q[0] + shift[0], q[1] + shift[1])
    geoms = [LineString([mv(w["start"]), mv(w["end"])]) for w in (drawn if drawn_only else drawn + other)]
    return unary_union([g.buffer(cx.p["wall_overlap_buffer_m"]) for g in geoms]) if geoms else None


def overlap(a, b) -> float:
    if a is None or b is None or a.is_empty or b.is_empty:
        return 0.0
    return a.intersection(b).area / max(min(a.area, b.area), 1e-9)


def candidate_shifts(cx: Ctx, level: str) -> list:
    """The other placements the rule reader found for a level (``registration["candidates"]``: the axis grid, the lift core's walls,
    the core stair's arc sets, the stair lines), as ``[(name, (dx, dy))]``: the move in building metres from where the level stands to
    where that candidate puts it; candidates of another rotation are left out. A reading made before round R2 stores none: then the
    placement the rule reader chose (shaft, stair) is the only one known and is not listed again."""
    rid = cx.src.level_region(level)
    reg = (cx.src.regions.get(rid or "") or {}).get("registration") or {}
    here = reg.get("shift_m")
    out = []
    for name, c in sorted((reg.get("candidates") or {}).items()):
        if not here or not c.get("shift_m") or abs(float(c.get("rotation_deg") or 0.0) - float(reg.get("rotation_deg") or 0.0)) > cx.p["candidate_rotation_tol_deg"]:
            continue
        out.append((name, (float(c["shift_m"][0]) - float(here[0]), float(c["shift_m"][1]) - float(here[1]))))
    return out


def anchor_record(cx: Ctx, t: Thing, level: str) -> dict:
    """What the pipeline needs to find an anchor again when it reads the drawings (round R2): the thing, its region with the pin that
    region is matched by, and its place in the drawing (source units: code-resolved, never typed by the reader)."""
    c = t.centre()
    return {"thing": t.id, "kind": t.kind, "level": level, "region": t.region, "pin": region_pin(cx, t.region) if t.region else None,
            "at": [round(float(c[0]), 4), round(float(c[1]), 4)] if c else None}


def v_stacking_anchor(cx: Ctx, rec: dict):
    p = cx.p
    ids = rec["points_at"]
    la, lb = rec["answer"]["levels"]
    effect = {"op": "stacking_anchor", "levels": [la, lb], "things": ids}
    checks = []
    cx.level(la)
    cx.level(lb)
    ta, tb = cx.thing(ids[0]), cx.thing(ids[1])
    checks.append(chk("two_levels", la != lb, la, lb))
    if la == lb:
        return REJECTED, "an anchor joins two different levels", checks, effect, True
    if cx.src.levels[la].get("order") == cx.src.levels[lb].get("order"):
        return REJECTED, f"{la} and {lb} are one storey (variants of each other): they are registered to each other already", \
            checks + [chk("different_storeys", False, la, lb)], effect, True
    for t, lv in ((ta, la), (tb, lb)):
        ok = t.level == lv
        checks.append(chk(f"{t.id}_on_level", ok, t.level, lv))
        if not ok:
            return REJECTED, f"{t.id} lies on {t.level or 'no level'}, not on {lv}", checks, effect, True
    same_kind = ta.kind == tb.kind and (ta.kind != "text" or TT.fold(ta.text or "") == TT.fold(tb.text or ""))
    checks.append(chk("same_kind_of_thing", same_kind, [ta.kind, tb.kind]))
    if not same_kind:
        return REJECTED, f"{ta.id} is a {ta.kind}{' ' + repr(ta.text) if ta.text else ''}, {tb.id} a {tb.kind}" \
                         f"{' ' + repr(tb.text) if tb.text else ''}: not the same thing", checks, effect, True
    pa, pb = level_centre(cx, ta, la), level_centre(cx, tb, lb)
    if pa is None or pb is None:
        checks.append(chk("both_have_a_place", False, None, None, "no place in the building frames"))
        return REJECTED, "the two things have no place in the building frames", checks, effect, True
    d = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
    shift = (pa[0] - pb[0], pa[1] - pb[1])
    effect["distance_m"] = r3(d)
    effect["shift_m"] = [r3(shift[0]), r3(shift[1])]
    effect["anchor_a"], effect["anchor_b"] = anchor_record(cx, ta, la), anchor_record(cx, tb, lb)
    effect["centres_m"] = {"a": [round(float(pa[0]), 4), round(float(pa[1]), 4)], "b": [round(float(pb[0]), 4), round(float(pb[1]), 4)]}
    checks.append(chk("coincide_in_the_registered_frames", d <= p["anchor_m"], r3(d), p["anchor_m"]))
    if d <= p["anchor_m"]:
        return FROM_DOCUMENTS, f"{ta.id} on {la} and {tb.id} on {lb} are {d:.2f} m apart in the registered frames: they stack", \
            checks, effect, False
    checks.append(chk("shift_is_a_registration_error", d <= p["anchor_shift_max_m"], r3(d), p["anchor_shift_max_m"]))
    if d > p["anchor_shift_max_m"]:
        return REJECTED, f"{ta.id} and {tb.id} are {d:.2f} m apart: more than a registration error ({p['anchor_shift_max_m']:.0f} m)", \
            checks, effect, True
    # round R2: the shift is measured on the walls the drawing draws (never the hull and parapet walls the pipeline added: they follow
    # the registration), against where the level stands and against the other placements the rule reader found
    da, ia = drawn_walls(cx, la)
    db, ib = drawn_walls(cx, lb)
    counts = {la: {"drawn": len(da), "inferred_left_out": len(ia)}, lb: {"drawn": len(db), "inferred_left_out": len(ib)}}
    wa = wall_union(cx, la)
    before = overlap(wa, wall_union(cx, lb))
    after = overlap(wa, wall_union(cx, lb, shift))
    cands = []
    for name, delta in candidate_shifts(cx, lb):
        cands.append({"name": name, "delta_m": [r3(delta[0]), r3(delta[1])], "overlap": r3(overlap(wa, wall_union(cx, lb, delta))),
                      "agrees_with_the_anchor": math.hypot(delta[0] - shift[0], delta[1] - shift[1]) <= p["anchor_candidate_m"]})
    effect["wall_overlap"] = {"before": r3(before), "after": r3(after), "drawn_walls": counts}
    effect["candidates"] = cands
    measured = min(len(da), len(db)) >= p["anchor_walls_min"]
    effect["measured"] = bool(measured)                      # review of 9 Dec 2026 (S1): a pin is applied only when the drawn walls measured it
    agree = [c for c in cands if c["agrees_with_the_anchor"]]
    best = max(cands, key=lambda c: c["overlap"], default=None)
    checks.append(chk("drawn_walls_measure_it", measured, [len(da), len(db)], p["anchor_walls_min"],
                      f"drawn walls {la} {len(da)} (+{len(ia)} inferred left out), {lb} {len(db)} (+{len(ib)} inferred left out)"))
    gain = after - before
    drop_ok = (not measured) or gain >= -p["anchor_overlap_drop"]
    checks.append(chk("drawn_wall_overlap_does_not_fall", drop_ok, r3(gain), -p["anchor_overlap_drop"],
                      f"overlap of the drawn walls {before:.2f} to {after:.2f}"))
    cand_note = ("; the other placements: " + ", ".join(f"{c['name']} {c['overlap']:.2f}" + (" (agrees)" if c["agrees_with_the_anchor"] else "")
                                                       for c in cands)) if cands else ""
    if not drop_ok:
        return REJECTED, (f"the registered frames put {ta.id} and {tb.id} {d:.2f} m apart; moving {lb} onto {la} changes the overlap of the "
                          f"drawn walls ({len(da)} and {len(db)}; inferred walls left out) from {before:.2f} to {after:.2f}: it falls"
                          + cand_note), checks, effect, True
    if measured and gain < p["anchor_gain_min"] and not agree:
        # review of 9 Dec 2026 (S1): nothing measures this shift (no gain on the drawn walls, no other placement of the rule reader
        # lies where it puts the storey): it is a guess, not an inference
        checks.append(chk("a_measure_supports_the_shift", False, r3(gain), p["anchor_gain_min"],
                          "no gain in the overlap of the drawn walls and no other placement agrees"))
        return REJECTED, (f"shifting {lb} by {d:.2f} m moves the overlap of the drawn walls only from {before:.2f} to {after:.2f} (a gain under "
                          f"{p['anchor_gain_min']:.2f}) and none of the other placements agrees with it" + cand_note), checks, effect, True
    if measured and gain >= p["anchor_gain_min"] and agree:
        return FROM_DOCUMENTS, (f"{ta.id} and {tb.id} are {d:.2f} m apart in the registered frames; shifting {lb} by {d:.2f} m lifts the "
                                f"overlap of the drawn walls from {before:.2f} to {after:.2f} and {', '.join(c['name'] for c in agree)} of the rule "
                                f"reader agree" + cand_note), checks, effect, True
    return INFERRED, (f"{ta.id} and {tb.id} are {d:.2f} m apart in the registered frames; shifting {lb} by {d:.2f} m changes the overlap of the "
                      + (f"drawn walls from {before:.2f} to {after:.2f}" if measured else f"drawn walls ({len(da)} and {len(db)}: too few to measure)")
                      + cand_note + ("" if not best or best["overlap"] <= after + p["anchor_overlap_drop"] else
                                     f"; {best['name']} would overlap more ({best['overlap']:.2f})")), checks, effect, True


def pair_rotations(cx: Ctx, done: dict) -> None:
    """Round R2: two accepted anchors of one pair of storeys that name different things give a turn (``register.anchor_rotation``);
    the turn is measured against the drawn walls like the shift, and ``effect["pair_rotation"]`` of both decisions records whether it
    would hold (``ok``: measured on enough drawn walls and the overlap does not fall by more than ``anchor_overlap_drop`` against the
    shift alone). It is a measurement ONLY (``applied: false``): the ingest refuses a rotated region transform
    (``pipeline._region_origin``), so the pipeline always applies the shift alone and keeps the turn in its note."""
    from wenart.sheets import register as RG

    groups: dict = {}
    for i in sorted(done):
        v = done[i]
        e = v.get("effect") or {}
        if e.get("op") == "stacking_anchor" and v["verdict"] != REJECTED and v.get("changes_draft") and e.get("centres_m") and e.get("shift_m") \
                and e.get("frame") != "unpinned":
            groups.setdefault(tuple(e["levels"]), []).append(v)
    for (la, lb), rows in groups.items():
        e0 = rows[0]["effect"]
        distinct = [v for v in rows[1:] if tuple(v["effect"]["things"]) != tuple(e0["things"])]
        if not distinct:
            continue
        v1 = distinct[0]
        e1 = v1["effect"]
        pa0, pb0 = e0["centres_m"]["a"], e0["centres_m"]["b"]
        deg, note = RG.anchor_rotation(pa0, pb0, e1["centres_m"]["a"], e1["centres_m"]["b"], cx.p)
        flip_rec = pair_flip(cx, la, lb, (rows[0], v1), pa0, pb0, deg)
        rec: dict = {"with": [rows[0]["id"], v1["id"]], "deg": None if deg is None else r3(deg), "ok": False}
        if deg is None:
            rec["why"] = note.lstrip("; ")
        else:
            da, _ = drawn_walls(cx, la)
            db, _ = drawn_walls(cx, lb)
            wa = wall_union(cx, la)
            shift = (pa0[0] - pb0[0], pa0[1] - pb0[1])
            t_only = overlap(wa, wall_union(cx, lb, shift))
            t_rot = overlap(wa, wall_union(cx, lb, shift, rotate=(deg, pb0)))
            measured = min(len(da), len(db)) >= cx.p["anchor_walls_min"]
            rec.update({"overlap_shift_only": r3(t_only), "overlap_with_turn": r3(t_rot)})
            if not measured:
                rec["why"] = f"too few drawn walls to measure it ({len(da)} and {len(db)})"
            elif t_rot < t_only - cx.p["anchor_overlap_drop"]:
                rec["why"] = f"the turn lowers the overlap of the drawn walls from {t_only:.2f} to {t_rot:.2f}"
            else:
                rec["ok"] = True
                rec["why"] = f"the turn keeps the overlap of the drawn walls ({t_only:.2f} to {t_rot:.2f})"
        rec["applied"] = False
        rec["note"] = RG.TURN_NOT_APPLIED
        for v in (rows[0], v1):
            v["effect"]["pair_flip"] = v["effect"].get("pair_flip") or flip_rec      # ``mirror_pairs`` measured it first when it applies
            v["effect"]["pair_rotation"] = rec
            v["message"] = (v.get("message") or "") + (f"; with {rec['with'][1] if v is rows[0] else rec['with'][0]} a turn of "
                                                         f"{rec['deg']:+.2f} degrees: {rec['why']} ({RG.TURN_NOT_APPLIED})" if rec["deg"] is not None
                                                         else f"; no turn from the second anchor: {rec['why']}")


MIRROR_CHECKS = ("drawn_wall_overlap_does_not_fall", "a_measure_supports_the_shift")      # the checks a mirrored storey fails on one anchor alone
MIRROR_TOLERATED = ("coincide_in_the_registered_frames",)             # ... and the one every shifted anchor fails: it only says the shift is not nil


def mirror_pairs(cx: Ctx, done: dict) -> None:
    """Round R5 (cause 2): a storey drawn as the mirror image of the one below fails its anchors one at a time (the shift of a pair does not lift
    the overlap of the drawn walls: ``drawn_wall_overlap_does_not_fall`` / ``a_measure_supports_the_shift``) and holds as a pair. For every pair
    of storeys with two anchors of distinct things (the file's first two, in the file's order, whatever their verdicts: one that failed only a
    wall-overlap check counts) that ``pair_flip`` measures as a mirror (``applied``), both anchors are accepted as ``inferred`` and say so
    (``effect.mirrored``, the reason, the passed check ``mirrored_storey_explains_it``); a single anchor never gets here. A first anchor already
    accepted keeps its verdict and gains the mirror in its message. Nothing is written but the verdicts."""
    groups: dict = {}
    for i in sorted(done):
        v = done[i]
        e = v.get("effect") or v.get("rejected_effect") or {}            # a rejected verdict keeps its measured effect apart
        if e.get("op") != "stacking_anchor" or e.get("frame") == "unpinned" or not (e.get("centres_m") and e.get("shift_m") and e.get("levels")):
            continue
        failed = [c["name"] for c in v.get("checks") or [] if not c.get("ok", True) and c["name"] not in MIRROR_TOLERATED]
        if v["verdict"] == REJECTED and (not failed or any(n not in MIRROR_CHECKS for n in failed)):
            continue                                          # rejected for another reason (a different thing, a far shift, no place): no mirror cures it
        groups.setdefault(tuple(e["levels"]), []).append(v)
    pairs: dict = {}
    eff = lambda v: v.get("effect") or v["rejected_effect"]          # noqa: E731
    for (la, lb), rows in groups.items():
        first = rows[0]
        distinct = [v for v in rows[1:] if tuple(eff(v)["things"]) != tuple(eff(first)["things"])]
        if not distinct:
            continue
        second = distinct[0]
        e0, e1 = eff(first), eff(second)
        from wenart.sheets import register as RG

        pa0, pb0 = e0["centres_m"]["a"], e0["centres_m"]["b"]
        turn, _ = RG.anchor_rotation(pa0, pb0, e1["centres_m"]["a"], e1["centres_m"]["b"], cx.p)
        rec = pair_flip(cx, la, lb, ({"id": first["id"], "effect": e0}, {"id": second["id"], "effect": e1}), pa0, pb0, turn)
        for v in (first, second):
            eff(v)["pair_flip"] = rec
        pairs[(la, lb)] = (first, second, rec)
    stack_confirms(cx, pairs)                       # round R9 (cause 2): a storey of the same stack that is measured mirrored confirms a sibling pair
    for (la, lb), (first, second, rec) in pairs.items():
        if not rec["applied"]:
            continue
        for v, other in ((first, second), (second, first)):
            why = (f"{v['id']} and {other['id']} together say that {lb} is drawn as the MIRROR IMAGE of {la} (about the axis at "
                   f"{rec['axis_deg']:.1f} degrees): {rec['why']}; the storey is placed mirrored (inferred)")
            if v["verdict"] == REJECTED:
                v["verdict"], v["label"] = INFERRED, "inferred"
                v["message"] = why + f" (alone: {v['message']})"
                v["effect"], v["rejected_effect"] = (v.get("rejected_effect") or v.get("effect")), None
                if v.get("points_at"):
                    v["effect"]["pointed"] = PT.pointed(cx.src, v["points_at"])
            else:
                v["message"] = v["message"] + "; " + why
                v["verdict"], v["label"] = INFERRED, "inferred"          # review 1.2: the mirror is inferred, so is the anchor that carries it
            v["effect"]["mirrored"] = True
            v["effect"]["measured_by"] = rec.get("measured_by")           # round R9 (cause 1): the anchors or the wall overlap carried the mirror
            v["effect"]["measured"] = True
            v["changes_draft"] = True
            v["checks"] = [c for c in v.get("checks") or [] if c.get("name") not in MIRROR_CHECKS] + [
                chk("mirrored_storey_explains_it", True, rec["overlap_with_flip"], rec["overlap_shift_only"], rec["why"])]


def stack_confirms(cx: Ctx, pairs: dict) -> None:
    """Round R9 (cause 2): a mirror the stack confirms. ``pairs`` is ``{(lower, upper): (first, second, pair_flip record)}`` as ``mirror_pairs``
    measured it. When one storey of a stack (the same lower storey) is measured mirrored (``applied``) about an axis, a sibling pair of that lower
    storey is a mirror too when it is the SAME MAP: the same axis (the drawing's own x or y) and the same mirror line. The map a pin applies is
    ``p -> reflect(p - pivot) + pivot + shift``; its mirror line runs through the point ``(pa0 + pb0) / 2`` of the first pair (``line_point``), not
    through the pivot (a drawn thing of the pair), so two pairs on different first things are compared by the distance of their lines across the axis,
    which must be within ``stacking_flip_pivot_tol_m``. The sibling's second anchor must also tell the mirror from the shift (the shift alone leaves it
    over ``anchor_m`` away), lie within ``stacking_flip_tol_m`` of the reflection about the applied axis, have no turn that explains it, enough drawn
    walls, and the overlap must not fall (``anchor_overlap_drop``). The record gets ``measured_by`` ``stack``, ``confirmed_by`` (the storey),
    ``confirmed_with`` (its two anchors) and the real distance of the lines in ``why``. Nothing is written but the records; only a pair measured by
    itself confirms (no chain)."""
    done_axes = [(k, r) for k, (_, _, r) in sorted(pairs.items()) if r.get("applied") and r.get("kind") in ("x", "y") and r.get("line_point")
                 and r.get("measured_by") != "stack"]
    for (la, lb), (_, _, rec) in sorted(pairs.items()):
        if rec.get("applied") or rec.get("kind") not in ("x", "y") or not rec.get("line_point") or not rec.get("measured"):
            continue
        if rec.get("overlap_with_flip", 0.0) < rec.get("overlap_shift_only", 0.0) - cx.p["anchor_overlap_drop"] or rec.get("shift_gap_m", 0.0) <= cx.p["anchor_m"] \
                or rec.get("overlap_with_turn") is not None or rec.get("residual_m", 0.0) > cx.p["stacking_flip_tol_m"]:
            continue
        for (la2, lb2), other in done_axes:
            if la2 != la or lb2 == lb or other["kind"] != rec["kind"]:
                continue
            th = math.radians(90.0 if rec["kind"] == "x" else 0.0)
            off = abs((rec["line_point"][0] - other["line_point"][0]) * -math.sin(th) + (rec["line_point"][1] - other["line_point"][1]) * math.cos(th))
            if off <= cx.p["stacking_flip_pivot_tol_m"]:
                rec.update(ok=True, applied=True, measured_by="stack", confirmed_by=lb2, confirmed_with=list(other["with"]))
                rec["why"] = (f"{lb2} is measured mirrored on the same lower storey {la} about the same axis and the same mirror line (the lines of the two "
                              f"maps lie {off:.3f} m apart across the {rec['kind']} axis): the stack confirms it; the shift alone leaves the second anchor "
                              f"{rec['shift_gap_m']:.2f} m off, the second anchor lies {rec['residual_m']:.2f} m off the reflection, and the overlap of the drawn "
                              f"walls does not fall ({rec['overlap_shift_only']:.2f} to {rec['overlap_with_flip']:.2f})")
                break


def pair_flip(cx: Ctx, la: str, lb: str, rows: tuple, pa0, pb0, turn) -> dict:
    """Round R5 (cause 2): what two accepted anchors of one pair of storeys say about a MIRRORED storey: ``register.anchor_flip`` gives the
    reflection that lays the second pair on the first (the reader only pointed at the pairs; code measures the axis), and the drawn walls
    measure it like the shift: ``ok`` when enough drawn walls stand on both storeys, the overlap with the mirror rises over the shift alone by
    ``anchor_gain_min`` AND over the turn the pair gives (a turn within ``anchor_rotation_max_deg`` that holds is the better reading, a mirror
    never replaces it), and the mirror axis is the drawing's own x or y axis (``kind``; another axis is recorded, not applied). Round R9 (cause 1): where
    the walls give no such gain (a lower storey drawn half, a plan the shift lays on itself about as well), the anchors measure the mirror
    (``measured_by`` ``anchors``, the other ``wall_overlap``): see the thresholds ``anchor_flip_residual_m``, ``anchor_m`` and ``anchor_overlap_drop``.
    ``applied`` is True only then: ``agent_reading.pin_registration`` mirrors the storey, and the level is labelled ``inferred`` (mirrored)."""
    from wenart.sheets import register as RG

    e1 = rows[1]["effect"]
    fl, note = RG.anchor_flip(pa0, pb0, e1["centres_m"]["a"], e1["centres_m"]["b"], cx.p)
    rec: dict = {"with": [rows[0]["id"], rows[1]["id"]], "axis_deg": None, "ok": False, "applied": False}
    if fl is None:
        rec["why"] = note.lstrip("; ")
        return rec
    resid = fl["snapped_residual_m"] if fl.get("snapped_residual_m") is not None else fl["residual_m"]       # round R9: about the axis the pin applies
    rec.update({"axis_deg": fl["axis_deg"], "kind": fl["kind"], "residual_m": resid, "bisector_residual_m": fl["residual_m"], "pivot": fl["pivot"],
                "line_point": [round((pa0[0] + pb0[0]) / 2.0, 4), round((pa0[1] + pb0[1]) / 2.0, 4)]})   # a point of the mirror line of the map the pin applies
    da, _ = drawn_walls(cx, la)
    db, _ = drawn_walls(cx, lb)
    wa = wall_union(cx, la)
    shift = (pa0[0] - pb0[0], pa0[1] - pb0[1])
    base = overlap(wa, wall_union(cx, lb, shift))
    mirror = overlap(wa, wall_union(cx, lb, shift, flip=(fl["axis_deg"], tuple(pb0))))
    turned = overlap(wa, wall_union(cx, lb, shift, rotate=(turn, pb0))) if turn is not None else None
    rec.update({"overlap_shift_only": r3(base), "overlap_with_flip": r3(mirror)})
    if turned is not None:
        rec["overlap_with_turn"] = r3(turned)
    measured = min(len(da), len(db)) >= cx.p["anchor_walls_min"]
    best_other = max(base, turned if turned is not None else 0.0)
    # round R9 (cause 1): the anchors themselves measure the mirror: it lays the second anchor's thing on its partner (``residual_m``, within
    # ``anchor_flip_residual_m``) where the shift alone leaves them farther than ``anchor_m`` apart, on an axis of the drawing, with no turn that
    # explains the pair, and the drawn walls do not overlap less under it than under the shift (``anchor_overlap_drop``)
    pa1, pb1 = e1["centres_m"]["a"], e1["centres_m"]["b"]
    gap = math.hypot(pa1[0] - pb1[0] - shift[0], pa1[1] - pb1[1] - shift[1])
    rec["shift_gap_m"] = r3(gap)
    rec["measured"] = bool(measured)
    anchors_carry = bool(fl["kind"] and turned is None and resid <= cx.p["anchor_flip_residual_m"] and gap > cx.p["anchor_m"]
                         and mirror >= base - cx.p["anchor_overlap_drop"])
    rec["measured_by"] = None
    if not measured:
        rec["why"] = f"too few drawn walls to measure it ({len(da)} and {len(db)})"
    elif mirror >= best_other + cx.p["anchor_gain_min"]:
        rec["ok"] = True
        rec["measured_by"] = "wall_overlap"
        rec["why"] = (f"the mirror lifts the overlap of the drawn walls from {best_other:.2f} to {mirror:.2f}"
                      + ("" if fl["kind"] else f"; the axis is no axis of the drawing (x or y within {cx.p['stacking_flip_axis_tol_deg']:.0f} degrees): recorded only"))
    elif anchors_carry:
        rec["ok"] = True
        rec["measured_by"] = "anchors"
        rec["why"] = (f"the two anchors carry the mirror: it lays the second anchor on its partner within {resid:.2f} m "
                      f"(at most {cx.p['anchor_flip_residual_m']:.2f}) where the shift alone leaves them {gap:.2f} m apart, the axis is the drawing's own "
                      f"{fl['kind']} axis, and the overlap of the drawn walls does not fall ({base:.2f} to {mirror:.2f}; "
                      f"a gain under {cx.p['anchor_gain_min']:.2f} is all the walls can say)")
    else:
        rec["why"] = (f"the mirror lifts the overlap of the drawn walls only from {best_other:.2f} to {mirror:.2f} (a gain under "
                      f"{cx.p['anchor_gain_min']:.2f}): the shift or the turn explains the pair as well"
                      + ("" if mirror >= base - cx.p["anchor_overlap_drop"] else f"; under the mirror the overlap falls ({base:.2f} to {mirror:.2f})"))
    rec["applied"] = bool(rec["ok"] and fl["kind"])
    return rec


# ------------------------------------------------------------------------------------------------------ line_role
NON_WALL = ("notation", "frame", "stair_edge", "furniture")


def line_geometry(t: Thing):
    from shapely.geometry import LineString, Point

    pts = [tuple(q) for q in t.bpoints]
    if len(pts) >= 2:
        return LineString(pts)
    return Point(pts[0]) if pts else None


def room_bound(cx: Ctx, g, lid) -> tuple:
    """``(bound, cut)``: the largest share of the line ``g`` that runs along a room outline (within ``line_bound_room_m``) and that
    runs inside a room."""
    from shapely.geometry import Polygon

    rooms = [Polygon(rm["polygon"]) for rm in cx.src.reading.of_level("rooms", lid) if rm.get("polygon") and len(rm["polygon"]) >= 3]
    rooms = [x if x.is_valid else x.buffer(0) for x in rooms]
    length = g.length if g is not None and g.geom_type == "LineString" else 0.0
    bound = cut = 0.0
    if length > 0:
        for pg in rooms:
            bound = max(bound, g.intersection(pg.boundary.buffer(cx.p["line_bound_room_m"])).length / length)
            cut = max(cut, g.intersection(pg.buffer(-cx.p["line_bound_room_m"])).length / length)
    return bound, cut


def layer_of(cx: Ctx, t: Thing) -> Optional[str]:
    """The DXF layer of a line set, or of the first entity a built wall stands on."""
    layer = t.data.get("layer") if t.kind == "line_set" else None
    if layer is None and t.kind == "wall":
        for ev in t.data.get("evidence") or []:
            for h in str(ev.get("entity") or "").split(","):
                d = cx.src.doc(ev.get("file"))
                e = d.doc.entitydb.get(h.split(":")[-1]) if d else None
                if e is not None:
                    return str(e.dxf.layer)
    return layer


def wall_confirmed(cx: Ctx, o: Thing, og) -> Optional[str]:
    """Why a line is a confirmed wall by itself (not by its draft role): a wall layer, a verified built wall, or a room it bounds
    over ``line_bound_share`` of its length; None when none holds."""
    from wenart.ingest.generic import layer_names as LN

    layer = layer_of(cx, o)
    if layer and LN.name_role(layer) == "wall":
        return f"on the wall layer {layer}"
    if o.kind == "wall" and o.data.get("status") == "verified":
        return "a verified built wall"
    bound, _ = room_bound(cx, og, o.level)
    if bound >= cx.p["line_bound_share"]:
        return f"bounds a room over {bound:.0%}"
    return None


def wall_pair(cx: Ctx, t: Thing, g):
    """The other face of a drawn wall: a wall-role line parallel to ``g`` (within ``line_pair_angle_deg``), ``line_pair_gap_min_m`` to
    ``line_pair_gap_max_m`` away and facing it over ``line_pair_overlap_share`` of its length, and itself a confirmed wall
    (``wall_confirmed``: its layer, a verified built wall or a room it bounds, not its draft role: two misread parallel lines
    would protect each other); ``(id, gap_m, why)`` or None."""
    p = cx.p
    if g is None or g.geom_type != "LineString" or g.length <= 0 or not t.level:
        return None
    (x0, y0), (x1, y1) = g.coords[0], g.coords[-1]
    ang = math.atan2(y1 - y0, x1 - x0)
    for it in cx.src.things_in(t, p["line_pair_gap_max_m"], limit=80):
        if it.get("kind") not in ("line_set", "wall") or it.get("id") == t.id:
            continue
        try:
            o = cx.src.resolve(it["id"])
        except ResolveError:
            continue
        if o.kind == "line_set" and (o.data.get("role") or "wall") != "wall":
            continue                                                       # a notation is no second face
        og = line_geometry(o)
        if og is None or og.geom_type != "LineString" or og.length <= 0:
            continue
        (a0, b0), (a1, b1) = og.coords[0], og.coords[-1]
        d = abs(math.atan2(b1 - b0, a1 - a0) - ang) % math.pi
        if math.degrees(min(d, math.pi - d)) > p["line_pair_angle_deg"]:
            continue
        gap = g.distance(og)
        if not p["line_pair_gap_min_m"] <= gap <= p["line_pair_gap_max_m"]:
            continue
        if g.intersection(og.buffer(gap + 1e-3, cap_style=2)).length / g.length >= p["line_pair_overlap_share"]:
            why = wall_confirmed(cx, o, og)
            if why:
                return it["id"], round(gap, 3), why
    return None


def self_check_walls(cx: Ctx, effect: dict, ref: str) -> Optional[str]:
    """The id of the self-check's RC4 finding (a drawn wall the model does not build) that names this line's entities, or None."""
    ents = effect.get("entities")
    handles = {str(h).split(":")[-1] for x in (ents if isinstance(ents, list) else [ents]) if x for h in str(x).split(",")}
    for f in (cx.draft.get("self_check") or {}).get("findings") or []:
        if f.get("check") != "RC4":
            continue
        ids = {str(i).split(":")[-1] for i in f.get("element_ids") or []} | {str(i) for i in f.get("element_ids") or []}
        if ref in ids or (handles & ids):
            return f.get("id") or "RC4"
    return None


def box_lines(cx: Ctx, t: Thing, pad_m: float = 0.0) -> tuple:
    """``(window, rows)``: the straight drawn lines inside a picture box (or round a drawn entity), by code. ``window`` is the box as a shapely
    rectangle in building metres (grown by ``pad_m``); ``rows`` are ``{"seg", "entity", "layer", "inside"}``: every LINE or polyline
    segment of the drawing that meets it, with the length of it inside. A reader's box names where to look, code reads what is drawn."""
    from shapely.geometry import LineString
    from shapely.geometry import box as sbox

    src = cx.src
    if t.kind == "entity":
        segs = src.entity_segments(t)
        pts = [q for s in segs for q in s]
    else:
        pts = list(t.bpoints)
    if not (pts and t.level and t.file and t.box):
        return None, []
    x0, y0 = min(q[0] for q in pts) - pad_m, min(q[1] for q in pts) - pad_m
    x1, y1 = max(q[0] for q in pts) + pad_m, max(q[1] for q in pts) + pad_m
    win = sbox(x0, y0, x1, y1)
    mpu = t.mpu or 1.0
    grow = (pad_m + 0.5) / mpu
    rows = []
    for e in src.entities_in(t.file, (t.box[0] - grow, t.box[1] - grow, t.box[2] + grow, t.box[3] + grow)):
        try:
            layer = str(e.dxf.layer)
        except Exception:  # noqa: BLE001
            layer = ""
        for a, b in src.segments_of(e, t.level):
            inside = LineString([a, b]).intersection(win).length
            if inside > 0:
                rows.append({"seg": (a, b), "entity": f"{e.dxftype()}:{e.dxf.handle}", "layer": layer, "inside": inside})
    return win, rows


def wall_from_lines(cx: Ctx, win, rows: list, lid) -> Optional[dict]:
    """The wall the drawn lines of a box make (round R3, item 6): the best parallel PAIR (within ``line_pair_angle_deg``, ``line_wall_thickness_m``
    apart, overlapping over ``line_box_wall_min_m`` and ``line_pair_overlap_share`` of the shorter), its centre line the middle between the
    faces and its width their gap; else the longest SINGLE line at least ``line_box_wall_min_m`` inside the box, its width the level's wall
    thickness. ``{"line", "width", "pair", "entities", "layers", "length"}`` or None when the box holds no line of wall length."""
    from shapely.geometry import LineString

    p = cx.p
    need = p["line_box_wall_min_m"]
    clipped = []
    for r in rows:
        g = LineString(r["seg"]).intersection(win)
        if g.geom_type == "LineString" and g.length >= need:
            clipped.append(dict(r, cut=(tuple(g.coords[0]), tuple(g.coords[-1])), length=g.length))
    if not clipped:
        return None
    best = None
    lo, hi = p["line_wall_thickness_m"]
    for i, a in enumerate(clipped):
        (ax0, ay0), (ax1, ay1) = a["cut"]
        ux, uy = (ax1 - ax0) / a["length"], (ay1 - ay0) / a["length"]
        for b in clipped[i + 1:]:
            (bx0, by0), (bx1, by1) = b["cut"]
            vx, vy = (bx1 - bx0) / b["length"], (by1 - by0) / b["length"]
            if abs(ux * vy - uy * vx) > math.sin(math.radians(p["line_pair_angle_deg"])):
                continue
            gap = abs((bx0 - ax0) * uy - (by0 - ay0) * ux)
            if not lo <= gap <= hi:
                continue
            sa = sorted(((bx0 - ax0) * ux + (by0 - ay0) * uy, (bx1 - ax0) * ux + (by1 - ay0) * uy))
            s0, s1 = max(0.0, sa[0]), min(a["length"], sa[1])
            overlap = s1 - s0
            if overlap < need or overlap < p["line_pair_overlap_share"] * min(a["length"], b["length"]):
                continue
            side = ((bx0 - ax0) * -uy + (by0 - ay0) * ux)
            sign = 1.0 if side >= 0 else -1.0
            nx, ny = -uy * sign * gap / 2.0, ux * sign * gap / 2.0
            line = [[ax0 + ux * s0 + nx, ay0 + uy * s0 + ny], [ax0 + ux * s1 + nx, ay0 + uy * s1 + ny]]
            if best is None or overlap > best["length"]:
                best = {"line": line, "width": gap, "pair": True, "entities": [a["entity"], b["entity"]], "layers": [a["layer"], b["layer"]], "length": overlap}
    if best:
        return best
    a = max(clipped, key=lambda r: r["length"])
    walls = sorted(float(w.get("thickness") or 0) for w in cx.src.building.get("walls") or [] if w.get("level_id") == lid and w.get("thickness"))
    return {"line": [list(a["cut"][0]), list(a["cut"][1])], "width": walls[len(walls) // 2] if walls else p["build_wall_thickness_m"], "pair": False,
            "entities": [a["entity"]], "layers": [a["layer"]], "length": a["length"]}


def line_meets_building(cx: Ctx, g, lid) -> Optional[str]:
    """None when the line ``g`` (building metres) meets the building of level ``lid``: an end of it lies within ``line_box_meet_reach_m`` of a
    built wall, or it lies within that reach of the level's plan hull; else why not."""
    from shapely.geometry import LineString, Point

    reach = cx.p["line_box_meet_reach_m"]
    ends = [Point(g.coords[0]), Point(g.coords[-1])]
    for w in cx.src.reading.of_level("walls", lid):
        if w.get("start") and w.get("end"):
            seg = LineString([tuple(w["start"][:2]), tuple(w["end"][:2])])
            if any(seg.distance(e) <= reach for e in ends):
                return None
    hull = cx.src.plan_footprint(lid)[0]
    if hull is not None and g.distance(hull) <= reach:
        return None
    return f"meets no wall of {lid} (within {reach:.1f} m of an end) and lies off its plan hull"


def v_line_role_box(cx: Ctx, rec: dict, t: Thing, completion: Optional[str] = None, glazed: bool = False):
    """Round R3 (item 6): ``line_role`` ``wall`` on a picture box (or a drawn entity, or a ``hull_wall`` completion that names a line): code reads
    the drawn lines of the box (``box_lines``), makes the wall of them (``wall_from_lines``: a parallel pair, else a single line at the level's wall
    thickness), and measures it as the R2 wall decision does: it must not cut a room (``line_cuts_room_share``), lie on a layer that holds no walls
    (text, dimension, furniture, hatch, axis) or stand already (a built wall along it). ``from_documents`` when the lines lie on a wall layer,
    ``inferred`` otherwise; rejected when the box holds no line of ``line_box_wall_min_m``. Applied: ``agent_build.set_line_role`` builds the wall
    from the lines the verdict carries."""
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import layer_names as LN

    p = cx.p
    ref = rec["points_at"][0]
    role = rec["answer"].get("role", "wall")
    lid = t.level
    effect = {"op": "line_role", "target": ref, "level": lid, "role": role, "was": "", "from_box": True}
    if completion:
        effect["completion"] = completion
    checks = [chk("box_has_a_place", bool(lid and (t.bpoints or t.box)), lid)]
    if role != "wall":
        return REJECTED, (f"{ref} is a picture box or a drawn entity: only the role wall can be answered on it (point at the line set or the wall "
                          f"of a line that is no wall)"), checks, effect, True
    if not lid:
        return REJECTED, f"{ref} has no place in the building frame", checks, effect, True
    win, rows = box_lines(cx, t, p["line_pair_gap_max_m"] if t.kind == "entity" else 0.0)
    made = wall_from_lines(cx, win, rows, lid) if win is not None else None
    checks.append(chk("a_line_of_wall_length", made is not None, len(rows), p["line_box_wall_min_m"],
                      f"{len(rows)} drawn line segment(s) meet the box"))
    if made is None:
        return REJECTED, f"{ref}: the box holds no drawn line of wall length ({p['line_box_wall_min_m']:.1f} m): there is no line to build a wall on", \
            checks, effect, True
    from shapely.geometry import LineString

    g = LineString([tuple(q) for q in made["line"]])
    layers = [x for x in made["layers"] if x]
    on_wall_layer = bool(layers) and all(LN.draws_walls(x) for x in layers)
    bad = [x for x in layers if LN.name_role(x) in ("text", "dimension", "furniture", "hatch", "axis")]
    effect.update(line=[[round(q[0], 4), round(q[1], 4)] for q in made["line"]], width=r3(made["width"]), pair=made["pair"], entities=",".join(made["entities"]),
                  layer=layers[0] if layers else None, layers=layers, length_m=r3(made["length"]))
    checks.append(chk("layer_can_hold_a_wall", not bad, bad or [LN.name_role(x) for x in layers]))
    if bad:
        return REJECTED, f"the lines of {ref} lie on a {LN.name_role(bad[0])} layer ({bad[0]})", checks, effect, True
    if not glazed and not on_wall_layer:
        up = frame_glazed(cx, rec, t, [list(q) for q in made["line"]], layers)           # round S6 (cause 3)
        if up is not None:
            return up
    frame_note = ""
    fr = AB.frame_resolve(cx.src.decisions(lid), made["line"], layers[0], ref, effect.get("entities"), p, glazed=glazed) \
        if layers and all(AB.is_frame_layer(x) for x in layers) and not on_wall_layer else None
    if fr is not None:                                        # round R7 (cause 2): the box holds a door or window frame: the one frame rule, shared with the line-set path
        frame, fw = fr["frame"], fr["pair"]
        checks.append(chk("a_frame_line_is_no_wall", True, fw["id"] if fw else None, p["frame_wall_reach_m"],
                          f"the lines are on the {frame['role']} layer {frame['layer']}: the wall is the wall-layer pair beside them" if fw else
                          f"the lines are on the {frame['role']} layer {frame['layer']} and no wall pair stands within {p['frame_wall_reach_m']:g} m: built on the line"))
        if fr["unpaired"]:
            effect.update(frame=frame, frame_unpaired=True)
            frame_note = "; " + AB.frame_unpaired_note(frame, p)
        if fw is not None:
            made = dict(made, line=fw["line"], width=fw["width"] or made["width"], pair=bool(fw["width"]), entities=[fw["id"]], layers=[fw["layer"]], length=line_string(fw["line"]).length)
            g = line_string(fw["line"])
            layers, on_wall_layer = [fw["layer"]], True
            effect.update(line=fw["line"], width=r3(made["width"]), pair=made["pair"], entities=fw["id"], layer=fw["layer"], layers=layers, frame=frame, resolved_to=fw["id"])
            frame_note = (f"; the lines of {ref} are the {frame['role']} frame ({frame['layer']}), the wall is the drawn pair {fw['id']} ({layer_note(fw)}) "
                          f"{fw['distance']:.2f} m from it and the frame line is kept as evidence")
    _, cut = room_bound(cx, g, lid)
    checks.append(chk("does_not_cut_a_room", cut < p["line_cuts_room_share"], r3(cut), p["line_cuts_room_share"]))
    if cut >= p["line_cuts_room_share"]:
        return REJECTED, f"the line of {ref} runs inside a room over {cut:.0%} of its length: a wall does not cut a room", checks, effect, True
    meets = line_meets_building(cx, g, lid)                   # review of 10 Dec 2026: a wall stands in the building, not in the air
    checks.append(chk("meets_the_building", meets is None, meets, p["line_box_meet_reach_m"], "a wall end or the hull of the level"))
    if meets is not None:
        return REJECTED, f"the line of {ref} {meets}: a wall stands in the building", checks, effect, True
    got = stands_or_extends(cx, ref, made["line"], made["width"], lid, effect, checks, on_wall_layer, stands=True)
    if got is not None:
        return got
    what = (f"a drawn pair {made['width']:.2f} m apart" if made["pair"] else f"a single drawn line (a wall of the level's {made['width']:.2f} m)")
    how = f"on the wall layer {layers[0]}" if on_wall_layer else f"on layer {layers[0] if layers else '?'}"
    return (FROM_DOCUMENTS if on_wall_layer else INFERRED), (f"{ref}: {what}, {made['length']:.1f} m long, {how}; it cuts no room"
                                                             + (f" (the completion {completion} names this line)" if completion else "") + frame_note), checks, effect, True


def stands_or_extends(cx: Ctx, ref: str, line, width: float, lid: str, effect: dict, checks: list, on_wall_layer: bool, stands: bool):
    """The one check of the two ``wall`` paths (the line-set path and the picture-box path; round R7, review pass 1 finding 2): a built wall of the level
    that the line lies on. If the line runs on past it, the verdict is that wall's extension (``extension_verdict``); else, when ``stands``, the wall
    stands there already (``INFERRED``, ``changes_draft`` False: nothing to build, the apply says ``confirmed``). None when no built wall lies on the
    line (or ``stands`` is false and none is extended): the wall is built."""
    from wenart.ingest import agent_build as AB

    p = cx.p
    drafted = level_walls_as_drafted(cx, lid)
    for w in drafted:                                               # an extension may be of any wall, a wall another decision made too (it is recorded by its maker)
        if not (w.get("start") and w.get("end")):
            continue
        ext = AB.level_extension(cx.src.building, w, line, p, drafted, things_of_the_draft(cx, lid, "openings"))
        if ext:
            return extension_verdict(cx, ref, w, line, ext, effect, checks, on_wall_layer)
    if stands:
        # round R7 x R10 (merge): the one measure of ``apply`` (``agent_build.walls_stand_on``: inside the wall's span, across its thickness, parallel within
        # ``line_pair_angle_deg``, walls end to end counted together), on the walls no decision made: verify never confirms a decision against its own wall,
        # and says "nothing to build" only when the apply confirms
        on = AB.walls_stand_on(walls_of_the_draft(cx, lid), line, width, p)
        if on["stands"]:
            checks.append(chk("no_wall_stands_there", False, ", ".join(on["walls"])))
            return INFERRED, (f"{', '.join(on['walls'])} stand{'s' if len(on['walls']) == 1 else ''} on the drawn lines of {ref} already "
                              f"({on['overlap_m']:.2f} m of the line)"), checks, effect, False
    return None


def extension_verdict(cx: Ctx, ref: str, w: dict, line, ext: dict, effect: dict, checks: list, on_wall_layer: bool):
    """The verdict of a wall that a drawn line extends (round R7, cause 1c), shared by the role ``wall_extension`` and by a ``wall`` whose line lies
    on a built wall: the new part of the wall (the stretch the line adds at each end) must cut no room (``line_cuts_room_share``), and the wall is
    the wall of the effect (``wall``, ``extend``, ``line``). ``from_documents`` when the line is drawn on a wall layer, else ``inferred``."""
    from shapely.geometry import LineString

    from wenart.ingest import agent_build as AB

    p = cx.p
    (sx, sy), (ex, ey) = w["start"][:2], w["end"][:2]
    n = math.hypot(ex - sx, ey - sy)
    ux, uy = (ex - sx) / n, (ey - sy) / n
    pieces = []
    if ext["start_m"] > 0:
        pieces.append(LineString([(sx - ux * ext["start_m"], sy - uy * ext["start_m"]), (sx, sy)]))
    if ext["end_m"] > 0:
        pieces.append(LineString([(ex, ey), (ex + ux * ext["end_m"], ey + uy * ext["end_m"])]))
    cut = max((room_bound(cx, g, w.get("level_id"))[1] for g in pieces), default=0.0)
    checks.append(chk("the_extension_cuts_no_room", cut < p["line_cuts_room_share"], r3(cut), p["line_cuts_room_share"]))
    effect.update(wall=w["id"], extend={"start_m": r3(ext["start_m"]), "end_m": r3(ext["end_m"])}, line=[[round(q[0], 4), round(q[1], 4)] for q in line[:2]])
    AB.made_wall_record(w, effect)                      # round R7 x R10 (merge): a wall a decision made is found again by its maker, not by its number (``agent_build.host_wall_id``)
    if cut >= p["line_cuts_room_share"]:
        return REJECTED, f"{ref}: the stretch that would extend {w['id']} runs inside a room over {cut:.0%} of its length: a wall does not cut a room", \
            checks, effect, True
    words = " and ".join(x for x in (f"{ext['start_m']:.2f} m at its start" if ext["start_m"] else "", f"{ext['end_m']:.2f} m at its end" if ext["end_m"] else "") if x)
    return (FROM_DOCUMENTS if on_wall_layer else INFERRED), (f"{w['id']} lies on the drawn line of {ref} and stops short of it: extended by {words}; "
                                                              f"the new stretch cuts no room"), checks, effect, True


def v_wall_extension(cx: Ctx, rec: dict):
    """Round R7 (cause 1c): ``line_role`` ``wall_extension``: the line (a line set, a picture box or a drawn entity) is the drawn line of a wall the reading
    built SHORT of it: a built wall lies on the line (``agent_build.wall_extension``: parallel, on its axis, over ``line_wall_overlap_share``) and the line
    runs on past one or both of its ends by at least ``wall_extend_min_m``. The new stretch must cut no room and the line must lie on a layer that can
    hold a wall. Applied: ``agent_build`` moves the wall's ends to the line's ends (``adjusted_by_ai``: both ends before and after, the line as evidence)."""
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import layer_names as LN

    p = cx.p
    ref = rec["points_at"][0]
    t = cx.thing(ref, "line_set", "image_box", "entity")
    lid = t.level
    effect = {"op": "line_role", "target": ref, "level": lid, "role": "wall_extension", "was": "wall", "from_box": t.kind != "line_set"}
    checks = [chk("has_a_place", bool(lid and (t.bpoints or t.box)), lid)]
    if not lid:
        return REJECTED, f"{ref} has no place in the building frame", checks, effect, True
    layers: list = []
    if t.kind == "line_set":
        pts = [tuple(q) for q in t.bpoints]
        if len(pts) < 2:
            return REJECTED, f"{ref} has no line in the building frame", checks, effect, True
        line = [list(pts[0]), list(pts[-1])]
        layer = layer_of(cx, t)
        layers = [layer] if layer else []
        effect.update(entities=t.data.get("entity"), layer=layer)
    else:
        win, rows = box_lines(cx, t, p["line_pair_gap_max_m"] if t.kind == "entity" else 0.0)
        made = wall_from_lines(cx, win, rows, lid) if win is not None else None
        checks.append(chk("a_line_of_wall_length", made is not None, len(rows), p["line_box_wall_min_m"]))
        if made is None:
            return REJECTED, f"{ref}: the box holds no drawn line of wall length ({p['line_box_wall_min_m']:.1f} m)", checks, effect, True
        line, layers = made["line"], [x for x in made["layers"] if x]
        effect.update(entities=",".join(made["entities"]), layer=layers[0] if layers else None, layers=layers, width=r3(made["width"]), pair=made["pair"])
    bad = [x for x in layers if LN.name_role(x) in ("text", "dimension", "furniture", "hatch", "axis")]
    checks.append(chk("layer_can_hold_a_wall", not bad, bad or [LN.name_role(x) for x in layers]))
    if bad:
        return REJECTED, f"{ref} lies on a {LN.name_role(bad[0])} layer ({bad[0]})", checks, effect, True
    best = None
    drafted = level_walls_as_drafted(cx, lid)
    for w in drafted:
        if not (w.get("start") and w.get("end")):
            continue
        ext = AB.level_extension(cx.src.building, w, line, p, drafted, things_of_the_draft(cx, lid, "openings"))
        if ext and (best is None or ext["overlap_m"] > best[1]["overlap_m"]):
            best = (w, ext)
    checks.append(chk("a_built_wall_lies_on_the_line_and_stops_short", best is not None, best[0]["id"] if best else None, p["wall_extend_min_m"],
                      "a wall on the line (parallel, on its axis) that the line runs on past by at least wall_extend_min_m"))
    if best is None:
        return REJECTED, (f"{ref}: no built wall of {lid} lies on that line and stops short of it (the line runs past a wall's end by at least "
                          f"{p['wall_extend_min_m']:.2f} m): answer wall where nothing is built there"), checks, effect, True
    on_wall_layer = bool(layers) and all(LN.draws_walls(x) for x in layers)
    return extension_verdict(cx, ref, best[0], line, best[1], effect, checks, on_wall_layer)


def nearer_wall(cx: Ctx, lid, line, points: list):
    """Review 2 (S2): ``(wall id, distance)`` of a built wall of the level that a size tag (the places of its numbers, ``points``) stands nearer to
    than to ``line`` (review 3, C2: strictly nearer; an exact tie keeps the tag on both), that runs parallel to the line (within ``line_pair_angle_deg``), and that the tag runs along (the place projects within the wall's span plus
    ``glazed_tag_along_m``): one tag belongs to one line, the nearest. A wall that is this line's own (parallel, its centre within its half
    thickness and ``glazed_tag_nearer_m`` of the line) is no competitor. None when no wall is nearer."""
    from shapely.geometry import LineString, Point

    p = cx.p
    ls = LineString([tuple(line[0]), tuple(line[1])])
    margin, along_tol = float(p["glazed_tag_nearer_m"]), float(p["glazed_tag_along_m"])

    def off(a, b, q):            # the distance of q from the line through a, b and its place along it
        n = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
        return abs((q[0] - a[0]) * uy - (q[1] - a[1]) * ux), (q[0] - a[0]) * ux + (q[1] - a[1]) * uy, n

    d_self = min(off(line[0], line[1], q)[0] for q in points)
    best = None
    reading = getattr(cx.src, "reading", None)
    for w in (reading.of_level("walls", lid) if reading is not None else []):
        a, b = (w.get("start") or [None, None])[:2], (w.get("end") or [None, None])[:2]
        if None in a or None in b or math.hypot(b[0] - a[0], b[1] - a[1]) <= 1e-6:
            continue
        wl = LineString([tuple(a), tuple(b)])
        ang = abs(math.atan2(b[1] - a[1], b[0] - a[0]) - math.atan2(line[1][1] - line[0][1], line[1][0] - line[0][0])) % math.pi
        if math.degrees(min(ang, math.pi - ang)) > p["line_pair_angle_deg"]:
            continue                                       # a tag is written along its wall: only a parallel wall competes (a wall at the corner is no neighbour)
        if ls.distance(wl.interpolate(0.5, normalized=True)) <= float(w.get("thickness") or 0.0) / 2.0 + margin:
            continue                                       # the line's own wall
        for q in points:
            dist, along, n = off(a, b, q)
            if -along_tol <= along <= n + along_tol and dist < d_self - 1e-6 and (best is None or dist < best[1]):
                best = (w.get("id"), dist)
    return best


def glazed_tags(cx: Ctx, t: Thing, line) -> tuple:
    """``(tags, notes)``: the drawn size tags beside a wall's line (round R4, cause 4). A text of the drawing that ``tag_grammar.parse`` reads
    as a door or window size tag (``P6 100/150``, ``K1 100/220``), whose place lies within ``glazed_tag_reach_m`` of the line; the same text
    twice within ``glazed_dup_m`` (a text on two layers) is one. Each row: ``{id, text, tag, at, d, along}``, ``along`` the tag's
    place projected on the line (m from its start). A tag counts only when its place projects within the wall's span (``glazed_tag_along_m`` of
    slack) and lies within the reach of the LINE: a tag past the wall's end belongs to the wall that continues there (review fix B8). A glued
    width that reads two ways is no width (noted)."""
    from wenart.ingest import tag_grammar as TG

    p, src = cx.p, cx.src
    notes: list = []
    if not (t.file and t.mpu and t.level and line):
        return [], notes
    (x0, y0), (x1, y1) = line
    ln = math.hypot(x1 - x0, y1 - y0)
    if ln <= 1e-6:
        return [], notes
    box = t.box
    if box is None:
        return [], notes
    pad = p["glazed_tag_reach_m"] / t.mpu
    rows = src.texts_in(t.file, (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad), limit=400)
    conv = TG.glued_convention(rows)
    # round R5 (cause 6): a tag written as several short texts ('P10', '470', '205') is one tag (``tag_grammar.join_split``)
    joined = TG.join_split(rows, lambda r: r["text"], lambda r: r["at"], lambda r: r.get("height"), lambda r: r.get("layer"),
                           gap=p["tag_join_gap_m"] / t.mpu, width_per_height=p["finding_text_width_per_height"], convention=conv)
    if joined:
        gone = {id(x) for j in joined for x in j["items"]}
        rows = [r for r in rows if id(r) not in gone] + [
            {"id": "+".join(x["id"] for x in j["items"]), "text": j["text"], "at": [round(j["centre"][0], 3), round(j["centre"][1], 3)],
             "layer": j["layer"], "height": j["height"], "joined": [x["id"] for x in j["items"]],
             "parts_at": [list(x["at"]) for x in j["items"] if x.get("at") and not str(x.get("text") or "")[:1].isalpha()] or [list(x["at"]) for x in j["items"] if x.get("at")]} for j in joined]
        notes.append(f"{len(joined)} size tag(s) written as several texts read as one: " + "; ".join(f"{' + '.join(x['id'] for x in j['items'])} = {j['text']!r}" for j in joined[:4]))
    out: list = []
    for r in rows:
        tg = TG.parse(r["text"], r.get("layer"), convention=conv)
        if tg is None:
            continue
        at = src.to_building(t.level, r["at"])
        if not at:
            continue
        ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
        along = (at[0] - x0) * ux + (at[1] - y0) * uy
        d = abs((at[0] - x0) * uy - (at[1] - y0) * ux)            # the distance from the LINE: a tag beside the wall's span, not past its end
        seen_at = [(at[0], at[1])]
        numbers = []
        for q in r.get("parts_at") or []:
            # round S6 (cause 3): a tag written as several texts stands where its NUMBERS stand, not at the mean of its parts: a code written under
            # the numbers pulls the mean off the line the numbers stand on. Review 2 (S2): the code only joins the parts; it never reaches further
            # (review 3, C1: the mean of all parts is not the start of the distance either)
            bq = src.to_building(t.level, q)
            if bq:
                numbers.append((bq[0], bq[1]))
        if numbers:
            d = min(abs((bq[0] - x0) * uy - (bq[1] - y0) * ux) for bq in numbers)
            seen_at += numbers
        if d > p["glazed_tag_reach_m"]:
            continue
        # review 2 (S2): one tag, one line: a built wall of the level that the numbers of the tag stand nearer to (and that the tag runs along) has the tag
        near = nearer_wall(cx, t.level, line, seen_at[1:] or seen_at)
        if near is not None:
            notes.append(f"{r['id']} ({tg.text}): stands nearer to the wall {near[0]} ({near[1]:.2f} m) than to this line: the tag is that wall's")
            continue
        if not -p["glazed_tag_along_m"] <= along <= ln + p["glazed_tag_along_m"]:
            # round S6 (cause 3): a tag standing ON the line whose width covers it names a run of panes this line belongs to, though its place
            # projects past the line's end (the size is written once for the run); one that covers nothing of the line belongs to the wall past it
            if not (d <= p["glazed_on_line_m"] and not tg.ambiguous and tg.w > ln
                    and along - tg.w / 2.0 <= p["tag_span_slack_m"] and along + tg.w / 2.0 >= ln - p["tag_span_slack_m"]):
                continue
        if tg.ambiguous:
            notes.append(f"{r['id']} ({tg.text}): the width reads two ways, no width taken")
            continue
        if any(o["text"] == tg.text and math.hypot(o["at"][0] - at[0], o["at"][1] - at[1]) <= p["glazed_dup_m"] for o in out):
            continue
        out.append({"id": r["id"], "text": tg.text, "tag": tg, "at": [at[0], at[1]], "d": d, "along": min(max(along, 0.0), ln)})
    out.sort(key=lambda o: o["along"])
    return out, notes


def open_air_beside(cx: Ctx, lid, line) -> bool:
    """Round S6 (review 1, S5; review 2, S3): a room of the open air of the level (``outdoor.open_air_room``: a balcony, terrace, loggia, veranda,
    patio, porch or garden room, or one marked open to the sky) lies within ``glazed_open_air_m`` of the line: the glass door of a wall onto it is
    the way out, never a window. A garage, a parking area or an entrance hall is not: a shop front beside one stays a window."""
    from shapely.geometry import LineString, Polygon

    from wenart.blender import outdoor as OD

    ls = LineString([tuple(line[0]), tuple(line[1])])
    reach = float(cx.p["glazed_open_air_m"])
    for r in cx.src.reading.of_level("rooms", lid):
        try:
            if len(r.get("polygon") or []) >= 3 and OD.open_air_room(r) and Polygon(r["polygon"]).distance(ls) <= reach:
                return True
        except (TypeError, ValueError):
            continue
    return False


def glazed_openings(cx: Ctx, t: Thing, line, lid: str) -> tuple:
    """``(openings, notes)``: one opening per drawn size tag beside the wall's line, as ``opening_add`` evidence demands (round R4, cause 4):
    the type is the tag's (``tag_kind``: a tag as high as a door is a door's, one under a window's, else the code's or words'), the width and
    the height the tag's, a window's sill the storey default (``apply_window_sill_m``; floor-level glass, a tag as high as a French window,
    has none) lowered so the head stays under the wall's height, a door's none; the place is the tag's, projected on the line and kept
    inside it. A tag whose opening would overlap an earlier one, or whose place an opening of the reading holds already, is left out (noted)."""
    from wenart.ingest import agent_build as AB
    from wenart.ingest import tag_binding as TB

    p = cx.p
    tags, notes = glazed_tags(cx, t, line)
    (x0, y0), (x1, y1) = line
    ln = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
    heights = sorted(float(w["height"]) for w in cx.src.reading.of_level("walls", lid) if w.get("height"))
    wall_h = heights[len(heights) // 2] if heights else p["build_wall_height_m"]
    margin = p["build_opening_margin_m"]
    existing = [o for o in things_of_the_draft(cx, lid, "openings") if o.get("center")]       # an opening a decision made (a pinned one) is no opening of the draft
    air = open_air_beside(cx, lid, line)
    out: list = []
    last = None
    for tg in tags:
        s_ = tg["tag"]
        kind = tag_kind({"w": s_.w, "h": s_.h}, {}, p) or ("door" if s_.says_door else ("window" if s_.says_window else None))
        onto_air = air and s_.w <= TB.DOOR_MAX_W_M        # the ingest's own cap: a floor-level glazed opening wider than a balcony door is glass, never that door
        if kind == "door" and s_.says_window and not s_.says_door and s_.w > p["glazed_door_max_width_m"] and not onto_air:
            kind = "window"        # round S6 (cause 3): a tag whose code says window and that is wider than any door leaf pair is floor-level glass (a shop front), never a door;
            #                        with a balcony or terrace outside it stays the door onto it, as the ingest's own rule keeps it (``tag_binding._door_may``)
        if kind is None:
            notes.append(f"{tg['id']} ({s_.text}): the tag's height and code say neither door nor window")
            continue
        width = s_.w
        # round R10 (cause 3): a tag as wide as its drawn line (within ``tag_fills_line_tol_m``) names the whole line: a glazed front has no solid margin
        # (the margin is for a tag that leaves wall on both sides); a tag wider than the line by more than the tolerance names more than the line holds
        fills = abs(width - ln) <= p["tag_fills_line_tol_m"]
        # round S6 (cause 3): a tag WIDER than its line, standing on it, names a run of panes of which this line is one (a shop front drawn in several
        # line sets, the size written once for the run): its extent, centred on its place, covers the line within ``tag_span_slack_m``; the whole line is the
        # opening, never a solid wall. A tag that does not cover the line belongs to the wall that continues past it and stays refused.
        wider = (not fills) and width > ln + p["tag_fills_line_tol_m"] and tg["d"] <= p["glazed_on_line_m"] \
            and tg["along"] - width / 2.0 <= p["tag_span_slack_m"] and tg["along"] + width / 2.0 >= ln - p["tag_span_slack_m"]
        if wider:
            fills = True
        if fills and ln >= (p["door_width_min_m"] if kind == "door" else p["window_width_min_m"]):
            width = ln
        elif width > ln - margin or width < (p["door_width_min_m"] if kind == "door" else p["window_width_min_m"]):
            why = (f" (narrower than the line by {ln - width:.2f} m: more than {p['tag_fills_line_tol_m']:.2f} m, so not the whole line, and less than the "
                   f"{margin:.2f} m margin, so no solid wall on both sides)" if p["tag_fills_line_tol_m"] < ln - width < margin else "")
            notes.append(f"{tg['id']} ({s_.text}): {width:.2f} m does not fit a wall of {ln:.2f} m{why}")
            continue
        else:
            fills = False
        mid = ln / 2.0 if fills else min(max(tg["along"], width / 2.0 + margin / 2.0), ln - width / 2.0 - margin / 2.0)
        place = [round(x0 + ux * mid, 4), round(y0 + uy * mid, 4)]
        if last is not None and mid - width / 2.0 < last - 1e-6:
            notes.append(f"{tg['id']} ({s_.text}): would overlap the opening of the tag before it")
            continue
        clash = AB.opening_clash(existing, line, mid, width, p["opening_wall_reach_m"])          # review pass 1 finding 3: extents along the wall, not centres
        if clash is not None:
            notes.append(f"{tg['id']} ({s_.text}): an opening of the reading stands there already ({clash.get('id')}: {float(clash.get('width') or 0.0):.2f} m, "
                         f"its extent meets this one)")
            continue
        height = min(s_.h, wall_h)
        sill = 0.0 if kind == "door" or s_.floor_level else p["apply_window_sill_m"]
        if sill + height > wall_h:
            sill = max(0.0, wall_h - height)
        last = mid + width / 2.0
        out.append({"tag_id": tg["id"], "tag": s_.text, "type": kind, "width": r3(width), "height": r3(height), "sill": r3(sill), "place": place,
                    "floor_level": bool(s_.floor_level), "assumed": [] if kind == "door" or s_.floor_level else ["sill_height"],
                    **({"fills_line": True, "tag_width": r3(s_.w)} if fills else {}), **({"tag_wider_than_line": True} if wider else {})})
    return out, notes


def frame_glazed(cx: Ctx, rec: dict, t: Thing, line, layers: list):
    """Round S6 (cause 3): a ``wall`` answered on a line that lies on a window or door FRAME layer (none of the lines is on a wall layer) and that a
    drawn size tag stands on (within ``glazed_on_line_m``) is a glazed wall, never a solid one: the frame layer says the line is glass or a door, the
    tag says how wide and how high. Returns the verdict of the ``glazed_wall`` measure (its message says the answer was turned, its effect carries
    ``auto_glazed``), or None when the line is no tagged frame line or the glazed measure refuses it (the plain wall measure then goes on, and its
    message says why the glazed one did not take it). Pure: the reader's own answer is never changed in the file, the verdict records the turn."""
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import layer_names as LN

    if not (layers and line and all(AB.is_frame_layer(x) for x in layers) and not any(LN.draws_walls(x) for x in layers)):
        return None
    tags, _ = glazed_tags(cx, t, line)
    on = [g for g in tags if g["d"] <= cx.p["glazed_on_line_m"]]
    if not on:
        return None
    verdict, msg, checks, effect, changes = v_glazed_wall(cx, dict(rec, answer=dict(rec["answer"], role="glazed_wall")))
    if verdict == REJECTED:
        return None
    effect["auto_glazed"] = {"answered": "wall", "layers": list(layers), "tags": [g["text"] for g in on][:6],
                             "reason": "a line on a window or door frame layer with a drawn size tag on it is glazed, never a solid wall"}
    checks.append(chk("frame_line_with_tags_is_glazed", True, [g["text"] for g in on][:6], cx.p["glazed_on_line_m"],
                      f"the line is on the frame layer {layers[0]} and a size tag stands on it: answered wall, measured as glazed_wall"))
    return verdict, f"the answer wall is a glazed wall here (the line is on the frame layer {layers[0]} and carries the tag {on[0]['text']}): {msg}", checks, effect, changes


def v_glazed_wall(cx: Ctx, rec: dict):
    """Round R4 (cause 4): ``line_role`` ``glazed_wall``: a wall whose line set (or picture box, or entity) lies on a window or door layer, or has a
    drawn size tag standing on its line (measured: ``on_a_window_or_door_layer_or_tag_on_the_line``), and has drawn size tags beside it. Measured as the wall it is (``v_line_role`` with the role ``wall``: it cuts no room, meets the building, lies on a
    layer that can hold a wall), and every drawn size tag within ``glazed_tag_reach_m`` of it is one opening (``glazed_openings``); a glazed wall
    with no tag is refused (a plain ``wall`` says that). Applied: ``agent_build.set_line_role`` builds the wall (or finds it standing) and cuts the
    openings with the evidence of ``opening_add``: the tag's text, width, height."""
    ref = rec["points_at"][0]
    as_wall = dict(rec, answer=dict(rec["answer"], role="wall"))
    verdict, msg, checks, effect, changes = v_line_role(cx, as_wall, glazed=True)
    effect["glazed_wall"] = True
    if verdict == REJECTED:
        return verdict, msg, checks, effect, changes
    t = cx.thing(ref, "line_set", "wall", "image_box", "entity")
    line = effect.get("line") or ([[q[0], q[1]] for q in (t.bpoints or [])][:2] if len(t.bpoints or []) >= 2 else None)
    if line is None and t.kind == "wall" and t.data.get("start") and t.data.get("end"):
        line = [t.data["start"][:2], t.data["end"][:2]]
    ops, notes = glazed_openings(cx, t, line, t.level) if line else ([], ["the wall has no line in the building frame"])
    # the role's defining condition (review fix B8): the line lies on a window or door layer, or a drawn size tag stands on the line itself
    from wenart.ingest.generic import layer_names as LN

    layers = [x for x in ((effect.get("layers") or [effect.get("layer")] or []) if not effect.get("frame") else [effect["frame"]["layer"]]) if x]
    if not layers and t.kind == "wall":
        layers = [str(e.get("layer")) for e in t.data.get("evidence") or [] if e.get("layer")]
    on_layer = any(LN.name_role(x) in ("door", "window") for x in layers)
    on_line = bool(line) and any(g["d"] <= cx.p["glazed_on_line_m"] for g in glazed_tags(cx, t, line)[0])
    checks.append(chk("on_a_window_or_door_layer_or_tag_on_the_line", on_layer or on_line, layers, cx.p["glazed_on_line_m"],
                      "a glazed wall lies on a window or door layer, or a size tag stands on its line"))
    if not (on_layer or on_line):
        return REJECTED, (f"{ref}: its line is on {', '.join(layers) or 'no named layer'}, not on a window or door layer, and no size tag stands on it "
                          f"(within {cx.p['glazed_on_line_m']:.1f} m): a glazed wall is that; answer wall otherwise"), checks, effect, True
    checks.append(chk("size_tags_beside_the_wall", bool(ops), [o["tag"] for o in ops], cx.p["glazed_tag_reach_m"],
                      "; ".join(notes[:4]) or "a drawn size tag within reach of the wall is one opening"))
    if not ops:
        return REJECTED, (f"{ref}: no drawn size tag lies within {cx.p['glazed_tag_reach_m']:.1f} m of the wall that cuts an opening"
                          + (f" ({'; '.join(notes[:3])})" if notes else "") + ": a glazed wall needs the tags that say what is glazed (answer wall otherwise)"), \
            checks, effect, True
    effect["openings"] = ops
    names = ", ".join(f"{o['tag']} ({o['type']} {o['width']:.2f} x {o['height']:.2f} m)" for o in ops[:6])
    whole = [o["tag"] for o in ops if o.get("fills_line") and not o.get("tag_wider_than_line")]
    wider = [f"{o['tag']} ({o['tag_width']:.2f} m)" for o in ops if o.get("tag_wider_than_line")]
    if (whole or wider) and verdict == FROM_DOCUMENTS:
        verdict = INFERRED                     # round R10 (cause 3): the width of the opening is the line's, the tag says it is as wide: inferred, the tag its evidence
    return verdict, f"{msg}; the drawn size tags are its openings: {names}" \
        + (f" [{', '.join(whole)}: as wide as the drawn line within {cx.p['tag_fills_line_tol_m']:.2f} m, so the whole line is the opening (inferred)]" if whole else "") \
        + (f" [{', '.join(wider)}: wider than the {math.hypot(line[1][0] - line[0][0], line[1][1] - line[0][1]):.2f} m line it stands on and covering it within {cx.p['tag_span_slack_m']:.2f} m: the tag names a run of "
           f"panes, this line is one of them, so the whole line is glazed, never a solid wall (inferred)]" if wider else "") \
        + (f" [left out: {'; '.join(notes[:3])}]" if notes else ""), checks, effect, True


def built_wall_on(cx: Ctx, t: Thing, lid) -> Optional[str]:
    """Round R10 (cause 2): the id of the wall (or the ids, ``, ``-joined, of the walls end to end) of the reading that stands on the drawn lines of the
    line set ``t`` (``apply``'s own test, ``agent_build.walls_stand_on``), None when none does. A wall a DECISION made
    (``made_by``) is not counted: the packet's reading has the published decisions pinned, so it holds the wall this very decision built, and the reading
    the file is applied to (the draft) does not. The role label of the line set (``final_answer``) is read off the walls of the pinned reading, so it
    says "wall" for the decision's own work; it is no wall."""
    from wenart.ingest import agent_build as AB

    line = t.data.get("line")
    if not (isinstance(line, (list, tuple)) and len(line) == 2):
        return None
    rec = next((r for r in cx.src.decisions(lid) if r.get("id") == t.data.get("entity")), None)
    width = float(((rec or {}).get("features") or {}).get("width") or cx.p["line_wall_thickness_m"][0])
    # review B1, S4, S5: the one measure of ``agent_build`` (inside the wall's span, across its thickness, parallel; walls end to end count together)
    on = AB.walls_stand_on(walls_of_the_draft(cx, lid), line, width, cx.p)
    return ", ".join(on["walls"]) if on["stands"] else None


def made_by_a_decision(thing) -> bool:
    """Whether a decision made ``thing`` (``made_by`` or ``made_by_alias``): it is no part of the draft (``things_of_the_draft``)."""
    from wenart.ingest import agent_build as AB

    return bool(thing) and bool(AB.made_by_keys(thing))


def things_of_the_draft(cx: Ctx, lid, kind: str) -> list:
    """The things of ``kind`` (``walls``, ``openings``, ``rooms``) of the reading of ``lid`` that no decision made (round R7 x R10, merge review pass 1, B1):
    what the draft holds. Verify measures a decision against the draft. The packet's reading has the published decisions pinned, so a thing a decision
    made (``made_by`` or ``made_by_alias``: a wall, an opening, a room) stands in it for that very decision; the file is applied to the draft, which does
    not hold it. Every check of "it stands there already" counts these things only: a decision is never confirmed by its own work."""
    from wenart.ingest import agent_build as AB

    return [x for x in cx.src.reading.of_level(kind, lid) if not AB.made_by_keys(x)]


def level_walls_as_drafted(cx: Ctx, lid) -> list:
    """Every wall of the reading of ``lid`` with the ends the draft gives it: a wall a decision extended is measured before that extension
    (``agent_build.wall_before_extensions``), else the wall itself (round R7 x R10, merge review pass 1, S1). The walls a decision made stay in: they are
    the things an extension is recorded on (``effect.target_made_by``)."""
    from wenart.ingest import agent_build as AB

    return [AB.wall_before_extensions(w) for w in cx.src.reading.of_level("walls", lid)]


def walls_of_the_draft(cx: Ctx, lid) -> list:
    """The walls of the draft (``things_of_the_draft``), each with the ends the draft gives it: a drawn wall that a decision extended stands as drawn
    (``agent_build.wall_before_extensions``), so the stand measure of ``built_wall_on`` and ``stands_or_extends`` does not read the extension as the drawing's."""
    from wenart.ingest import agent_build as AB

    return [AB.wall_before_extensions(w) for w in things_of_the_draft(cx, lid, "walls")]


def AB_is_frame(layer) -> bool:
    from wenart.ingest import agent_build as AB

    return AB.is_frame_layer(layer)


def line_string(line):
    from shapely.geometry import LineString

    return LineString([tuple(q[:2]) for q in line])


def layer_note(fw: dict) -> str:
    return f"{fw['width']:.2f} m wide, layer {fw['layer']}" if fw.get("width") else f"a single line, layer {fw['layer']}"


def frame_wall(cx: Ctx, t: Thing, g) -> Optional[dict]:
    """Round R7 (cause 2): ``agent_build.frame_wall_of`` on the level's decision records, for the line ``g`` of the thing ``t`` (the frame line)."""
    from wenart.ingest import agent_build as AB

    if g is None or g.geom_type != "LineString" or g.length <= 0 or not t.level:
        return None
    return AB.frame_wall_of(cx.src.decisions(t.level), [list(g.coords[0]), list(g.coords[-1])], p=cx.p, skip=t.data.get("entity"))


def v_line_role(cx: Ctx, rec: dict, glazed: bool = False):
    from shapely.geometry import LineString, Polygon

    p, src = cx.p, cx.src
    ref = rec["points_at"][0]
    if rec["answer"].get("role") == "glazed_wall":
        return v_glazed_wall(cx, rec)
    if rec["answer"].get("role") == "wall_extension":
        return v_wall_extension(cx, rec)
    t = cx.thing(ref, "line_set", "wall", "image_box", "entity")
    if t.kind in ("image_box", "entity"):
        return v_line_role_box(cx, rec, t, glazed=glazed)
    role = rec["answer"]["role"]
    lid = t.level
    draft_role = "wall" if t.kind == "wall" else (t.data.get("role") or "")
    effect = {"op": "line_role", "target": ref, "level": lid, "role": role, "was": draft_role,
              "entities": t.data.get("entity") if t.kind == "line_set" else [e.get("entity") for e in t.data.get("evidence") or []][:4],
              "layer": t.data.get("layer") if t.kind == "line_set" else None}
    if t.kind == "wall" and t.data.get("made_by"):
        effect["target_made_by"] = str(t.data["made_by"])        # round R10 (cause 1): a wall a decision made is named by its maker (``agent_build.target_wall_id``), not by its number in this run
        if t.data.get("start") and t.data.get("end"):
            effect["target_axis"] = {"start": [round(float(t.data["start"][0]), 4), round(float(t.data["start"][1]), 4)],
                                     "end": [round(float(t.data["end"][0]), 4), round(float(t.data["end"][1]), 4)],
                                     "thickness": round(float(t.data.get("thickness") or 0.0), 3)}      # review S7: its axis, so the wall at its place is found only when it is the same wall again
    g = line_geometry(t)
    bound, cut = room_bound(cx, g, lid)
    layer = layer_of(cx, t)
    from wenart.ingest.generic import layer_names as LN
    lrole = LN.name_role(layer) if layer else None
    checks = [chk("draft_role", True, draft_role), chk("layer", True, layer, None, f"the layer name reads as {lrole}" if lrole else ""),
              chk("bounds_a_room", True, r3(bound)), chk("inside_a_room", True, r3(cut))]
    unbuilt = ""
    if role == "wall" and draft_role == "wall" and t.kind == "line_set":
        # round R10 (cause 2): a role label of "wall" is what was READ; a wall confirms the decision only when one is BUILT on the line set (``built_wall_on``)
        stand = built_wall_on(cx, t, lid)
        effect["built_wall"] = stand
        checks.append(chk("a_built_wall_stands_there", stand is not None, stand, cx.p["line_wall_overlap_share"],
                          "a wall of the reading (no decision made it) lies along the line set"))
        if stand is None:
            unbuilt = (f"the draft's role label reads wall ({t.data.get('rule') or 'no rule'}) but no built wall stands on {ref} (the walls of the reading "
                       f"stand on its lines, within half their thickness plus {cx.p['line_wall_confirm_pad_m']:.2f} m and between their ends, or the walls there are a decision's "
                       f"own): this decision builds it; ")
            effect["draft_role"], effect["was"], draft_role = "wall", "notation", "notation"
    if role == "wall" and not glazed and t.kind == "line_set" and g is not None and g.geom_type == "LineString" and g.length > 0 and layer:
        up = frame_glazed(cx, rec, t, [list(g.coords[0]), list(g.coords[-1])], [layer])        # round S6 (cause 3)
        if up is not None:
            return up
    side_same = (role == "wall") == (draft_role == "wall")
    if side_same:
        return FROM_DOCUMENTS, f"the reader says {role}, the draft reads {draft_role or 'wall'} ({t.data.get('rule') or 'built wall'})", \
            checks, effect, role != draft_role and role in NON_WALL and draft_role in NON_WALL
    if role in NON_WALL:                                           # a wall proposed as a notation, a frame ...
        drawn = (lrole == "wall") or t.data.get("status") == "verified" or t.kind == "wall"
        # review of 9 Dec 2026: a drawn wall is protected by what the drawing says of it, not by the rooms alone (a level with no
        # room read has none): a room it bounds, its wall layer, its second face, the self-check's drawn-walls finding
        why = []
        if bound >= p["line_bound_share"] and drawn:
            why.append(f"bounds a room over {bound:.0%} of its length")
        if lrole == "wall" and draft_role == "wall":
            why.append(f"lies on a wall layer ({layer}) and the draft reads it as a wall")
        if t.kind == "wall" and t.data.get("status") == "verified":
            why.append("is a built wall the drawing confirms")
        pair = wall_pair(cx, t, g)
        if pair:
            why.append(f"has a second wall face {pair[0]} {pair[1]:.2f} m away ({pair[2]}: a wall pair)")
        rc4 = self_check_walls(cx, effect, ref)
        if rc4:
            why.append(f"is a drawn wall line the self-check lists ({rc4})")
        confirmed = bool(why)
        checks.append(chk("a_confirmed_wall_stays", not confirmed, {"bounds_room_share": r3(bound), "wall_layer": lrole == "wall",
                                                                     "wall_pair": pair[0] if pair else None, "self_check": rc4},
                          p["line_bound_share"]))
        if confirmed:
            return REJECTED, f"{ref} " + "; ".join(why) + ": a confirmed wall stays a wall", checks, effect, True
        if role == "stair_edge":
            near = [x for x in src.things_in(t, p["stair_edge_reach_m"]) if x["kind"] == "stair"]
            checks.append(chk("stair_near", bool(near), len(near), 1))
            if not near:
                return REJECTED, f"no stair lies within {p['stair_edge_reach_m']:.1f} m of {ref}", checks, effect, True
        if role == "frame":
            rg = src.regions.get(t.region or "") or {}
            if rg.get("box") and t.points:
                box = rg["box"]
                m = min(abs(t.points[0][0] - box[0]), abs(t.points[0][0] - box[2]), abs(t.points[0][1] - box[1]),
                        abs(t.points[0][1] - box[3]))
                lim = p["frame_edge_share"] * max(box[2] - box[0], box[3] - box[1])
                checks.append(chk("at_the_region_edge", m <= lim, r3(m), r3(lim)))
                if m > lim:
                    return REJECTED, f"{ref} lies {m:.1f} units from the edge of {t.region}: no sheet frame", checks, effect, True
        return INFERRED, f"{ref} bounds no room ({bound:.0%}); nothing confirms it as a wall, nothing against {role}", checks, effect, True
    # proposed wall on a line the draft reads as a notation
    frame_note = ""
    fr = None
    if t.kind == "line_set" and g is not None and g.geom_type == "LineString" and g.length > 0:        # round R7 (cause 2): the one frame rule, shared with the box path
        from wenart.ingest import agent_build as AB

        fr = AB.frame_resolve(cx.src.decisions(lid), [list(g.coords[0]), list(g.coords[-1])], layer, ref, t.data.get("entity"), p, skip=t.data.get("entity"), glazed=glazed)
    if fr is not None:
        frame, fw = fr["frame"], fr["pair"]
        checks.append(chk("a_frame_line_is_no_wall", True, fw["id"] if fw else None, p["frame_wall_reach_m"],
                          f"the line is on the {frame['role']} layer {frame['layer']}: the wall is the wall-layer pair beside it" if fw else
                          f"the line is on the {frame['role']} layer {frame['layer']} and no wall pair stands within {p['frame_wall_reach_m']:g} m: built on the line"))
        if fr["unpaired"]:
            effect.update(frame=frame, frame_unpaired=True)
            frame_note = "; " + AB.frame_unpaired_note(frame, p)
        if fw is not None:
            g = line_string(fw["line"])
            bound, cut = room_bound(cx, g, lid)
            layer, lrole = fw["layer"], "wall"
            effect.update(line=fw["line"], width=fw["width"], pair=bool(fw["width"]), entities=fw["id"], layer=fw["layer"], from_box=True, frame=frame, resolved_to=fw["id"])
            frame_note = (f"; {ref} is the {frame['role']} frame ({frame['layer']}), the wall is the drawn pair {fw['id']} ({layer_note(fw)}) {fw['distance']:.2f} m "
                          f"from it and the frame line is kept as evidence")
    cuts = cut >= p["line_cuts_room_share"]
    checks.append(chk("does_not_cut_a_room", not cuts, r3(cut), p["line_cuts_room_share"]))
    if cuts:
        return REJECTED, f"{ref} runs inside a room over {cut:.0%} of its length: a wall does not cut a room", checks, effect, True
    bad_layer = lrole in ("text", "dimension", "furniture", "hatch", "axis")
    checks.append(chk("layer_can_hold_a_wall", not bad_layer, lrole))
    if bad_layer:
        return REJECTED, f"{ref} lies on a {lrole} layer ({layer})", checks, effect, True
    if t.kind == "line_set" and len(t.bpoints or []) >= 2:                 # round R7 (cause 1c): a wall proposed on a line that a built wall lies on extends it
        line = [list(q) for q in effect["line"]] if effect.get("line") else [list(t.bpoints[0]), list(t.bpoints[-1])]
        got = stands_or_extends(cx, ref, line, float(effect.get("width") or 0.0), lid, effect, checks, lrole == "wall", stands=bool(effect.get("frame")))
        if got is not None:
            return got
    if bound >= p["line_bound_share"] and lrole == "wall":
        return FROM_DOCUMENTS, f"{unbuilt}{ref} bounds a room over {bound:.0%} of its length on a wall layer ({layer})" + frame_note, checks, effect, True
    return INFERRED, f"{unbuilt}{ref}: bounds a room over {bound:.0%}, layer {layer or '?'}; nothing against a wall" + frame_note, checks, effect, True


# ------------------------------------------------------------------------------------------------------ opening_type
def gap_record(cx: Ctx, gid: str) -> Optional[dict]:
    import re

    m = re.match(r"^gp_(.+)_(\d{3,})$", gid)
    if not m:
        return None
    n = 0
    for rec in cx.src.decisions(m.group(1)):
        if rec.get("kind") == "gap_kind" and rec.get("place"):
            n += 1
            if n == int(m.group(2)):
                return rec
    return None


def _place(t, how: str):
    """Where a thing stands (metres, the reading's frame): the anchor ``ingest.agent_reading`` finds the built record by when the
    id of a fresh reading differs from the id here."""
    d = t.data if isinstance(t.data, dict) else {}
    c = d.get("center") or d.get("place")
    if c is None and isinstance(d.get("footprint"), dict):
        c = d["footprint"].get("center")
    if c is None and how == "footprint" and isinstance(d.get("footprint"), dict) and d["footprint"].get("polygon"):
        pts = d["footprint"]["polygon"]
        c = [sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)]
    return [round(float(c[0]), 3), round(float(c[1]), 3)] if c and len(c) >= 2 else None


def v_opening_type(cx: Ctx, rec: dict):
    p = cx.p
    ref = rec["points_at"][0]
    t = cx.thing(ref, "opening", "gap")
    want = rec["answer"]["type"]
    effect = {"op": "opening_type", "target": ref, "level": t.level, "type": want}
    effect["place"] = _place(t, "center")
    checks = []
    if t.kind == "opening":
        o = t.data
        have = o.get("type")
        effect["was"] = have
        # review of 9 Dec 2026: a value the reading only assumed (``assumed``: the default 0.9 m sill, a default width, a guessed swing
        # side) is no measurement: it neither rejects nor confirms (as ``sense_rules._opening_refusal`` reads it)
        assumed = set(o.get("assumed") or [])
        w = o.get("width") if "width" not in assumed else None
        sill = o.get("sill_height") if "sill_height" not in assumed else None
        swing = o.get("swing_side") if "swing_side" not in assumed else None
        from wenart.ingest import sense_rules as SRU

        win_ev = SRU.window_evidence(o, [], plain=False)
        said = [k for k in ("width", "sill_height", "swing_side") if k in assumed and o.get(k) is not None]
        note = (" (assumed, not measured: " + ", ".join(said) + ")") if said else ""
        checks += [chk("draft_type", True, have), chk("width_m", True, r3(w), None, "assumed" if "width" in assumed else ""),
                   chk("sill_m", True, r3(sill), None, "assumed" if "sill_height" in assumed else ""),
                   chk("swing_drawn", True, bool(swing), None, "assumed" if "swing_side" in assumed else ""),
                   chk("window_evidence_drawn", True, win_ev)]
        if want == have:
            return FROM_DOCUMENTS, f"{ref} is a {have} in the draft ({r3(w)} m wide, sill {'not read' if sill is None else str(r3(sill)) + ' m'}){note}", checks, effect, False
        if want == "door":
            bad = []
            if win_ev:
                bad.append(f"the drawing shows a window: {win_ev}")
            if sill is not None and sill > p["door_sill_max_m"]:
                bad.append(f"its drawn sill is {sill:.2f} m above the floor (a door at most {p['door_sill_max_m']:.2f})")
            if w is not None and not p["door_width_min_m"] <= w <= p["door_width_max_m"]:
                bad.append(f"it is {w:.2f} m wide (a door {p['door_width_min_m']:.2f} to {p['door_width_max_m']:.2f})")
            checks.append(chk("fits_a_door", not bad, {"sill_m": r3(sill), "width_m": r3(w), "window_evidence": win_ev}))
            if bad:
                return REJECTED, f"{ref}: " + "; ".join(bad), checks, effect, True
            return (FROM_DOCUMENTS if swing else INFERRED), (f"{ref}: sill {'not drawn' if sill is None else str(r3(sill)) + ' m'}, width "
                                                          f"{'not drawn' if w is None else str(r3(w)) + ' m'}" +
                                                          (", a swing is drawn" if swing else ", no swing is drawn") + note), checks, effect, True
        if want == "window":
            bad = []
            if swing and (sill or 0) <= p["door_sill_max_m"]:
                bad.append("a door swing is drawn at floor level")
            if w is not None and w < p["window_width_min_m"]:
                bad.append(f"it is {w:.2f} m wide")
            checks.append(chk("fits_a_window", not bad, {"sill_m": r3(sill), "width_m": r3(w), "swing": bool(swing)}))
            if bad:
                return REJECTED, f"{ref}: " + "; ".join(bad), checks, effect, True
            return INFERRED, f"{ref}: width {'not drawn' if w is None else str(r3(w)) + ' m'}, sill {'not drawn' if sill is None else str(r3(sill)) + ' m'}, no swing at the floor{note}", checks, effect, True
        if swing:
            checks.append(chk("no_swing_drawn", False, True))
            return REJECTED, f"{ref} has a door swing drawn: it is no {want}", checks, effect, True
        return INFERRED, f"{ref}: no swing drawn; nothing against {want}{note}", checks, effect, True
    # a gap decision: its features are the drawing's evidence
    rec_g = gap_record(cx, ref)
    f = (rec_g or {}).get("features") or {}
    have = t.data.get("final_answer")
    effect["was"] = have
    door_ev = bool(f.get("arcs_swing") or f.get("arcs_door_like") or f.get("named_door") or f.get("open_leaves") or f.get("sliding_leaves"))
    win_ev = bool(f.get("named_window") or f.get("glass_lines") or f.get("role_window"))
    checks += [chk("draft_type", True, have), chk("door_evidence", True, door_ev, None,
                                                   f"swing arcs {f.get('arcs_swing')}, named {f.get('named_door')}"),
               chk("window_evidence", True, win_ev, None, f"glass lines {f.get('glass_lines')}, named {f.get('named_window')}")]
    if want == have or (want == "closed" and have == "closed_wall"):
        return FROM_DOCUMENTS, f"{ref} is a {have} in the draft ({t.data.get('rule')}, margin {r3(t.data.get('margin'))})", \
            checks, effect, False
    if want == "closed" and (door_ev or win_ev):
        checks.append(chk("nothing_drawn_in_the_gap", False, {"door": door_ev, "window": win_ev}))
        return REJECTED, f"{ref} has drawn {'door' if door_ev else 'window'} evidence: it is not a closed wall", checks, effect, True
    if want == "door" and win_ev and not door_ev:
        checks.append(chk("door_evidence", False, False))
        return REJECTED, f"{ref} has window evidence ({f.get('glass_lines')} glass lines) and no swing, leaf or door name", checks, effect, True
    if want == "window" and door_ev and not win_ev:
        checks.append(chk("window_evidence", False, False))
        return REJECTED, f"{ref} has door evidence ({f.get('arcs_swing')} swing arcs) and no glass or window name", checks, effect, True
    if want == "opening" and door_ev:
        checks.append(chk("no_door_evidence", False, True))
        return REJECTED, f"{ref} has door evidence drawn: it is no plain opening", checks, effect, True
    ok = (want == "door" and door_ev) or (want == "window" and win_ev)
    return (FROM_DOCUMENTS if ok else INFERRED), (f"{ref}: " + ("the drawn evidence agrees" if ok else "no evidence either way")), \
        checks, effect, True


# ------------------------------------------------------------------------------------------------------ stair_route
TREAD_NOTE_RE = re.compile(r"(?<![\d.,])(\d{1,2})\s*[xX\u00d7*]\s*(\d{1,2}(?:[.,]\d{1,2})?)(?![\d])")
TREAD_NUMBER_RE = re.compile(r"^\s*(\d{1,2})\s*$")


def scan_treads(cx: Ctx, t: Thing, rise: Optional[float] = None) -> dict:
    """The treads the DRAWING numbers or states around a stair, read from its texts (round R2, item 2): ``{"note": {...} | None,
    "numbers": {...} | None}``. ``note``: a stair note ``n x h`` (h in centimetres, ``tread_note_h_cm``) within ``tread_note_reach_m``:
    n risers of h. ``numbers``: whole-number texts within ``tread_text_pad_m`` of the footprint that form a run 1..N (at least
    ``tread_numbers_min`` distinct, at least ``tread_numbers_share`` of N present): N risers.
    Review of 9 Dec 2026 (S2): of the notes in reach the NEAREST one to the stair is taken, and, when the storey ``rise`` (metres) is
    known, the nearest one whose n x h fits it within ``rise_note_tol_m``; a note that fits nothing is not read and is named in
    ``ignored`` (it may be a note of another stair or of a ramp)."""
    p = cx.p
    out = {"note": None, "numbers": None, "ignored": []}
    if not (t.file and t.box and t.mpu):
        return out
    pad = p["tread_text_pad_m"] / t.mpu
    near = cx.src.texts_in(t.file, (t.box[0] - pad, t.box[1] - pad, t.box[2] + pad, t.box[3] + pad), limit=400)
    reach = p["tread_note_reach_m"] / t.mpu
    wide = cx.src.texts_in(t.file, (t.box[0] - reach, t.box[1] - reach, t.box[2] + reach, t.box[3] + reach), limit=800)
    mid = ((t.box[0] + t.box[2]) / 2.0, (t.box[1] + t.box[3]) / 2.0)
    notes = []
    for x in wide:
        m = TREAD_NOTE_RE.search(x["text"])
        if not m:
            continue
        n, h = int(m.group(1)), float(m.group(2).replace(",", "."))
        lo, hi = p["tread_note_h_cm"]
        if lo <= h <= hi and p["tread_note_n"][0] <= n <= p["tread_note_n"][1]:
            notes.append((math.hypot(x["at"][0] - mid[0], x["at"][1] - mid[1]) * t.mpu, x["id"], n, h, x))
    for dist, _, n, h, x in sorted(notes, key=lambda r: r[:2]):
        if rise is not None and abs(n * h / 100.0 - float(rise)) > p["rise_note_tol_m"]:
            out["ignored"].append(f"{x['text'].strip()[:40]!r} ({x['id']}): {n} x {h:g} cm = {n * h / 100.0:.2f} m, {dist:.1f} m from the stair, "
                                  f"the storey rises {float(rise):.2f} m")
            continue
        out["note"] = {"risers": n, "riser_m": round(h / 100.0, 4), "text_id": x["id"],
                       "source": f"the stair note {x['text'].strip()[:40]!r} ({x['id']}): {n} risers of {h:g} cm"}
        break
    vals = sorted({int(m.group(1)) for x in near for m in [TREAD_NUMBER_RE.match(x["text"])] if m and 1 <= int(m.group(1)) <= p["tread_numbers_max"]})
    if len(vals) >= p["tread_numbers_min"] and vals[0] == 1 and len(vals) / vals[-1] >= p["tread_numbers_share"]:
        out["numbers"] = {"risers": vals[-1], "source": f"the numbered treads 1 to {vals[-1]} in the drawing ({len(vals)} numbers read)"}
    return out


def stair_over(cx: Ctx, piece: dict, level: Optional[str], poly=None) -> Optional[str]:
    """The id of a stair of ``level`` that stands over ``tread_upper_share`` of the smaller footprint of it and ``piece`` (the plans of one
    storey stack in one registration; None without a level or a footprint)."""
    poly = poly if poly is not None else stair_polygon(piece)
    if level is None or poly is None or poly.area <= 0:
        return None
    for g in cx.src.stairs.values():
        if g.get("level_id") != level or g.get("id") == piece.get("id"):
            continue
        other = stair_polygon(g)
        if other is not None and other.area > 0 and poly.intersection(other).area / min(poly.area, other.area) >= cx.p["tread_upper_share"]:
            return g.get("id")
    return None


def tread_numbers_at(cx: Ctx, t: Thing) -> dict:
    """The numbered treads the drawing shows around a stair: ``{number: (x, y)}`` in the building's metres of its level (the number texts within
    ``tread_text_pad_m`` of the footprint, positions through the level's frame; a number drawn twice keeps the first). Empty without a drawing."""
    out: dict = {}
    if not (t.file and t.box and t.mpu and t.level):
        return out
    pad = cx.p["tread_text_pad_m"] / t.mpu
    for x in cx.src.texts_in(t.file, (t.box[0] - pad, t.box[1] - pad, t.box[2] + pad, t.box[3] + pad), limit=400):
        m = TREAD_NUMBER_RE.match(x["text"])
        if not m or not 1 <= int(m.group(1)) <= cx.p["tread_numbers_max"] or int(m.group(1)) in out:
            continue
        at = cx.src.to_building(t.level, x["at"])
        if at is not None:
            out[int(m.group(1))] = (float(at[0]), float(at[1]))
    return out


def same_stair_numbers(cx: Ctx, t: Thing, up: Thing, above: str, own: int) -> bool:
    """Round S18 (review pass 3): whether the stair ``up`` the plan above draws is THIS stair, decided by where the tread numbers sit (pure
    measure, no riser height: one count can fit two storeys). Both read in the building's metres, the upper laid in this level's frame by the
    file's pins: it is the same stair when its numbers 1..``own`` lie where ours do (a restart at 1: the plan above draws the stair whole; each
    number within ``tread_number_match_m`` of ours, at least ``tread_numbers_share`` of them), or when it numbers only beyond our cut (its lowest
    number is over ``own`` and its number ``own`` + 1 follows within ``tread_number_match_m`` of our last). Otherwise it is another stair's flight."""
    p = cx.p
    mine, theirs = tread_numbers_at(cx, t), tread_numbers_at(cx, up)
    if not mine or not theirs or own <= 0:
        return False
    move = pin_map(cx, above, t.level)
    theirs = {k: tuple(move(v)) for k, v in theirs.items()}
    pad = float(p["tread_number_match_m"])

    def near(a, b):
        return math.hypot(a[0] - b[0], a[1] - b[1]) <= pad

    shared = [k for k in range(1, own + 1) if k in mine and k in theirs]
    if shared and len(shared) / own >= p["tread_numbers_share"] and sum(near(mine[k], theirs[k]) for k in shared) / len(shared) >= p["tread_numbers_share"]:
        return True
    last = max(mine)
    return min(theirs) > own and (last + 1) in theirs and near(mine[last], theirs[last + 1])


def upper_plan_count(cx: Ctx, t: Thing, rise: Optional[float], own: int) -> Optional[dict]:
    """Round S18 (17 Dec 2026, the reader round on real26: ``stair_route`` of a basement stair refused with "3.10 m over 8 risers ... 0.388 m
    each" while the ground plan draws the same stair whole with 16 numbered treads): a plan draws a stair only up to its cut; the part above
    the cut is dashed or left to the plan above. When the numbered treads of this plan (``own``) leave the storey's rise outside the riser band,
    and the plan above draws a stair over the same place (their footprints share ``tread_upper_share`` of the smaller, in the registration the
    file pins) whose own numbered treads run on beyond ours and put the rise in the band, that is the stair's count: a veto never rests on a
    count the drawing's own plans contradict. Review S18 R2: not when a stair of the level over that plan stands over it too (a stacked core: the plan
    above draws the flight that LEAVES this storey, its numbers are another stair's). ``{"risers", "stair", "source"}`` naming the count and why, or None (pure)."""
    p = cx.p
    if rise is None or rise <= 0 or own <= 0 or t.level is None:
        return None
    if p["riser_min_m"] <= rise / own <= p["riser_max_m"]:
        return None
    above = cx.src.next_level(t.level)
    mine = stair_polygon(t.data)
    if above is None or mine is None or mine.area <= 0:
        return None
    best = None
    for g in cx.src.stairs.values():
        if g.get("level_id") != above or g.get("id") == t.data.get("id"):
            continue
        n = int(((g.get("stair") or {}).get("steps_drawn")) or 0)
        poly = stair_polygon(g)
        if n <= own or poly is None or poly.area <= 0 or not p["riser_min_m"] <= rise / n <= p["riser_max_m"]:
            continue
        if stair_over(cx, g, cx.src.next_level(above), poly):
            continue                      # review R2: a stair goes on up from it, so it is the flight that leaves a stacked core, not ours drawn whole
        if not same_stair_numbers(cx, t, cx.src.resolve(g["id"]), above, own):
            continue                      # pass 3: the numbers decide, not the riser height (one count can fit both storeys)
        poly = pin_geom(cx, poly, above, t.level)
        share = mine.intersection(poly).area / min(mine.area, poly.area)
        if share >= p["tread_upper_share"] and (best is None or share > best[0]):
            best = (share, g, n)
    if best is None:
        return None
    share, g, n = best
    return {"risers": n, "stair": g.get("id"),
            "source": (f"the numbered treads 1 to {n} of the same stair drawn on {above} ({g.get('id')}, {share:.0%} of the footprints shared): "
                       f"this plan numbers {own} before its cut")}


def drawn_treads(cx: Ctx, t: Thing, rise: Optional[float] = None) -> dict:
    """How many risers a stair has (round R2, item 2), from what the drawing says before what the draft counted: the stair note
    (``n x h = H``: the record's ``formula`` or one found in the drawing), else the numbered treads (winders included: the numbers
    run through the turn; the record's ``steps_drawn`` or the run found in the drawing, the higher), else the draft's own count of
    tread lines, winders and one riser per flight. ``{"risers", "kind", "source", "draft_count", "steps_drawn", "note_rise_m"}``;
    ``kind`` is ``note``, ``numbers`` or ``draft`` (the only one that gets a tolerance band)."""
    st = t.data.get("stair") or {}
    flights = st.get("flights") or []
    lines = sum(int(fl.get("lines") or 0) for fl in flights)
    winders = int(st.get("winders") or 0)
    draft = lines + winders + len(flights)
    base = {"draft_count": draft, "straight_lines": lines, "winders": winders, "flights": len(flights),
            "steps_drawn": st.get("steps_drawn")}
    f = st.get("formula") or {}
    got = scan_treads(cx, t, rise)
    base["ignored_notes"] = list(got.get("ignored") or [])
    if f.get("risers"):
        note_rise = f.get("rise_m") or (float(f["risers"]) * float(f["riser_m"]) if f.get("riser_m") else None)
        return dict(base, risers=int(f["risers"]), kind="note", note_rise_m=r3(note_rise),
                    source=f"the stair note {str(f.get('text') or '')[:40]!r}: {int(f['risers'])} risers"
                           + (f" of {float(f['riser_m']) * 100:g} cm" if f.get("riser_m") else ""))
    if got["note"]:
        n = got["note"]
        return dict(base, risers=n["risers"], kind="note", source=n["source"], note_rise_m=r3(float(n["risers"]) * n["riser_m"]))
    held = int(st.get("steps_drawn") or 0)
    own = max(held, int((got["numbers"] or {}).get("risers") or 0))
    up = upper_plan_count(cx, t, rise, own)
    if up is not None:
        return dict(base, risers=up["risers"], kind="numbers", source=up["source"], upper_stair=up["stair"], own_count=own)
    if got["numbers"] and got["numbers"]["risers"] > held:
        return dict(base, risers=got["numbers"]["risers"], kind="numbers", source=got["numbers"]["source"])
    if held:
        return dict(base, risers=held, kind="numbers",
                    source=f"the numbered treads (1 to {held}, {winders} winders and {lines} straight lines among them)")
    return dict(base, risers=draft, kind="draft",
                source=f"the draft's count ({lines} tread lines, {winders} winders, {len(flights)} flights)")


def riser_band(cx: Ctx, rise: float, tr: dict) -> tuple:
    """``(ok, riser_m, text)``: the storey's rise over the stair's risers lies in the riser band. A drawn count is divided as it
    stands; the draft's count has the tolerance ``riser_count_below`` / ``riser_count_above`` (a flight drawn with L lines has L-1 to
    L+2 risers, as ``levels.model.STAIR_RISERS_EXTRA``): it fits when any count in that range does."""
    p = cx.p
    n = int(tr["risers"])
    if n <= 0:
        return True, None, "no risers counted"
    h = rise / n
    if tr["kind"] != "draft":
        return p["riser_min_m"] <= h <= p["riser_max_m"], h, f"{rise:.2f} m over {n} risers ({tr['source']})"
    counts = [c for c in range(n - p["riser_count_below"], n + p["riser_count_above"] + 1) if c >= 1]
    fits = [c for c in counts if p["riser_min_m"] <= rise / c <= p["riser_max_m"]]
    return bool(fits), h, (f"{rise:.2f} m over {n} risers ({tr['source']}; any of {counts[0]} to {counts[-1]} would do)")


def elevation_drawn(cx: Ctx, lid: str) -> bool:
    """Round S18 (17 Dec 2026): whether a level's elevation is DRAWN (a level mark or a section's marks) and not inferred: it is not when the level
    records an elevation or storey inference, is built with ``reading_confidence: low`` or takes its elevation from a source in
    ``elevation_inferred_sources`` (the storey-height default)."""
    lv = cx.src.levels.get(lid) or {}
    if (lv.get("elevation_inference") or {}).get("inferred") or (lv.get("storey_inference") or {}).get("inferred") \
            or lv.get("reading_confidence") == "low":
        return False
    return lv.get("elevation_source") not in set(cx.p["elevation_inferred_sources"])


def note_elevation(cx: Ctx, fr: str, to: str, e0: float, e1: float, note_rise: float) -> Optional[dict]:
    """Round S18 (reader round on real03: a stair note of 20 risers of 16 cm = 3.20 m refused because the basement sat at the storey-height
    default, -4.00 m): a drawn stair note's rise is evidence for the elevation of a level that has no drawn mark. When at least one of the two
    storeys' elevations is inferred (``elevation_drawn``) the note does not contradict the drawing: it corrects the inferred end, ``{"level",
    "was", "now", "note_rise_m", "text"}``. One end inferred: that end. Both: the lowest storey of the building when it is the lower end, else
    the top storey when it is the upper end (nothing hangs on either), else none moves and the route stands (``level`` None). ``None``
    when both are drawn: then the note contradicts the drawing and the route is refused."""
    if not cx.p["note_sets_elevation"]:
        return None
    d0, d1 = elevation_drawn(cx, fr), elevation_drawn(cx, to)
    if d0 and d1:
        return None
    lid = None
    if not d0 and d1:
        lid, now = fr, e1 - note_rise
    elif d0 and not d1:
        lid, now = to, e0 + note_rise
    elif cx.src.level_below(fr) is None:
        lid, now = fr, e1 - note_rise
    elif cx.src.next_level(to) is None:
        lid, now = to, e0 + note_rise
    was = e0 if lid == fr else e1
    return {"level": lid, "was": r3(was) if lid else None, "now": r3(now) if lid else None, "note_rise_m": r3(note_rise),
            "ends_inferred": [x for x, d in ((fr, d0), (to, d1)) if not d],
            "text": (f"the stair note's rise {note_rise:.2f} m corrects the inferred elevation of {lid} ({was:+.2f} -> {now:+.2f} m)" if lid else
                     f"the stair note's rise {note_rise:.2f} m is the rise of {fr} to {to}, whose elevations are inferred (neither is moved)")}


def v_stair_route(cx: Ctx, rec: dict):
    p, src = cx.p, cx.src
    ref = rec["points_at"][0]
    t = cx.thing(ref, "stair")
    ans = rec["answer"]
    fr, to, side = ans["from"], ans["to"], ans["direction"]
    cx.level(fr)
    if ans.get("top_of") or to == "none":
        return v_stair_top_of(cx, rec, t)
    cx.level(to)
    st = t.data.get("stair") or {}
    own = t.level
    have_side = page_side(st.get("direction")) or None
    assumed = bool(st.get("direction_assumed"))
    effect = {"op": "stair_route", "stair": ref, "level": own, "from": fr, "to": to, "climbs_toward": side, "was": have_side,
              "was_assumed": assumed}
    effect["place"] = _place(t, "footprint")
    checks = [chk("draft_side", True, have_side, None, "assumed" if assumed else "read from the drawing")]
    same_storey = src.levels[fr].get("order") == (src.levels.get(own or "") or {}).get("order")
    checks.append(chk("from_is_the_stair_storey", same_storey, fr, own))
    if not same_storey:
        return REJECTED, f"{ref} stands on {own}; the proposal starts it on {fr}", checks, effect, True
    e0, e1 = src.levels[fr].get("elevation"), src.levels[to].get("elevation")
    if e0 is None or e1 is None:
        checks.append(chk("elevations_known", False, [e0, e1]))
        return REJECTED, f"{fr} or {to} has no elevation to measure the rise", checks, effect, True
    rise = float(e1) - float(e0)
    tr = drawn_treads(cx, t, rise)
    risers = int(tr["risers"])
    h = rise / risers if risers else None
    ignored = ("; not read (it fits no storey rise): " + "; ".join(tr["ignored_notes"])) if tr.get("ignored_notes") else ""
    effect["rise_m"] = r3(rise)
    effect["riser_m"] = r3(h)
    effect["risers"] = {k: tr.get(k) for k in ("risers", "kind", "source", "draft_count", "steps_drawn", "winders", "note_rise_m", "ignored_notes")}
    # a count the drawing gives (a note, numbered treads) above what the stair record holds corrects it (apply: ``steps_drawn``)
    held = int(tr.get("steps_drawn") or 0) or int(tr["draft_count"])
    corrected = tr["kind"] != "draft" and risers > held
    if corrected:
        effect["tread_count"] = {"was": tr.get("steps_drawn"), "draft_count": tr["draft_count"], "drawn": risers, "source": tr["source"]}
    checks.append(chk("goes_up", rise > 0, r3(rise), 0, f"{fr} {e0} m to {to} {e1} m"))
    if rise <= 0:
        return REJECTED, f"{to} stands {rise:.2f} m above {fr}: a stair must climb to a higher storey", checks, effect, True
    move = None
    if h is not None:
        # review S18 M6: a stair note that contradicts an INFERRED storey rise corrects it first; the riser band is measured on the corrected rise
        note_rise = float(tr["note_rise_m"]) if tr.get("note_rise_m") else None
        okn = note_rise is None or abs(note_rise - rise) <= p["rise_note_tol_m"]
        if not okn:
            move = note_elevation(cx, fr, to, float(e0), float(e1), note_rise)
        band_rise = note_rise if move and move.get("level") else rise
        okh, _, how = riser_band(cx, band_rise, tr)
        checks.append(chk("riser_height", okh, r3(band_rise / risers if risers else h), [p["riser_min_m"], p["riser_max_m"]], how))
        if not okh:
            return REJECTED, f"{how} is {band_rise / risers:.3f} m each; a riser is {p['riser_min_m']}-{p['riser_max_m']} m{ignored}", checks, effect, True
        if note_rise is not None:
            checks.append(chk("stair_note_rise_fits_the_storey", okn, r3(note_rise), r3(rise), f"tolerance {p['rise_note_tol_m']} m"))
            if not okn and move is None:
                return REJECTED, (f"the stair note rises {note_rise:.2f} m, the storey {fr} to {to} {rise:.2f} m "
                                  f"(more than {p['rise_note_tol_m']} m apart, and both elevations are drawn)"), checks, effect, True
            if move:
                checks.append(chk("stair_note_sets_the_inferred_elevation", True, move["note_rise_m"], r3(rise), move["text"]))
                effect["elevation_from_note"] = move
                if move.get("level"):
                    effect["rise_m"], effect["riser_m"] = r3(note_rise), r3(note_rise / risers) if risers else None
    from_documents_side = have_side is not None and not assumed
    if move and side == have_side and from_documents_side:
        return INFERRED, (f"{ref}: the drawing's numbered treads climb {side}; {move['text']} ({risers} risers: {tr['source']})"), \
            checks, effect, True
    if side == have_side and from_documents_side:
        return FROM_DOCUMENTS, (f"{ref}: the drawing's numbered treads climb {side}; {fr} to {to} fits {h:.3f} m risers ({risers} risers: "
                                f"{tr['source']}){ignored}" if h else f"{ref}: the drawing climbs {side}{ignored}"), \
            checks, effect, (fr, to) != (own, src.next_level(own or "")) or corrected
    if side != have_side and from_documents_side:
        checks.append(chk("direction_read_from_the_drawing", False, have_side, side))
        return REJECTED, f"the drawn tread numbering of {ref} climbs {have_side}, not {side}{ignored}", checks, effect, True
    return INFERRED, (f"{ref}: no up arrow or tread numbers are drawn; {side} is not contradicted"
                      + (f"; {fr} to {to} fits {h:.3f} m risers ({risers} risers: {tr['source']})" if h else "")
                      + (f"; {move['text']}" if move else "") + ignored), checks, effect, True


def stair_polygon(f: dict):
    """A stair piece's footprint as a polygon (building metres; the box turned by its rotation), None without one."""
    from shapely.affinity import rotate
    from shapely.geometry import box

    fp = f.get("footprint") or {}
    c, size = fp.get("center"), fp.get("size")
    if not c or not size:
        return None
    return rotate(box(c[0] - size[0] / 2.0, c[1] - size[1] / 2.0, c[0] + size[0] / 2.0, c[1] + size[1] / 2.0),
                  float(fp.get("rotation_deg") or 0.0), origin=tuple(c))


def drawn_flat_room(cx: Ctx, r: dict, level: str, cp: dict) -> bool:
    """Review of 10 Dec 2026 (B3): whether a room of the top storey is a room of a flat by what the drawing says: its type comes from a
    drawn label (no role name, no name inferred from a neighbour), the type is no hall, corridor, stair, shaft or outdoor type
    (``top_cover_excluded_room_types``), the room is not inferred (a floor made of the slab less the rooms), it is no open space, and it
    is not the common stair core, a room that holds the stairs of ``top_cover_core_levels`` or more other storeys."""
    from shapely.geometry import Polygon

    from wenart.blender import outdoor as OD
    from wenart.blender.complete import slabs as SL

    if len(r.get("polygon") or []) < 3 or not str(r.get("label") or "").strip() or r.get("label_role") or r.get("label_inferred"):
        return False
    if str(r.get("room_type") or "").lower() in {str(x).lower() for x in cx.p["top_cover_excluded_room_types"]} \
            or is_stair_room(r.get("room_type"), r.get("label")) or OD.open_air_room(r) or SL.is_open_to_floors(r, cp):
        return False
    ev = [e.get("method") for e in r.get("evidence") or [] if isinstance(e, dict)]
    if r.get("inferred") or (ev and all(m == "inferred" for m in ev)):
        return False
    g = Polygon(r["polygon"])
    g = g if g.is_valid else g.buffer(0)
    through = {f.get("level_id") for f in cx.src.stairs.values()
               if f.get("level_id") != level and f.get("level_id") in cx.src.levels and stair_polygon(f) is not None and stair_polygon(f).intersection(g).area > cx.p["top_cover_core_share"] * stair_polygon(f).area}
    return len(through) < cx.p["top_cover_core_levels"]


def roof_polygon(cx: Ctx, level: str):
    """The roof over a storey as a polygon, or None when the reading does not say where it lies (review of 10 Dec 2026, pass 2): the roof's
    own outline when the reading has one over this storey, else the outline a roof completion of this storey carries in its measures. Never
    the plan hull of the storey: the flat roof the planner completes has its outline derived at the build, so it is not measured here."""
    from shapely.geometry import Polygon

    roof = cx.src.building.get("roof")
    pts = (roof or {}).get("outline") if isinstance(roof, dict) and (roof.get("over_level_id") in (None, level)) else None
    if not (pts and len(pts) >= 3):
        for c in cx.completions:
            m = c.get("measured") if isinstance(c.get("measured"), dict) else {}
            got = m.get("outline") or m.get("polygon")
            if str(c.get("kind") or "").startswith("roof") and c.get("level") == level and isinstance(got, list) and len(got) >= 3:
                pts = got
                break
    if pts and len(pts) >= 3:
        g = Polygon(pts)
        return g if g.is_valid else g.buffer(0)
    return None


def roof_plan_stairs(cx: Ctx, level: str, area) -> list:
    """The stairs a roof-plan region draws over a footprint (ids): stairs of the reading whose own region is classed ``roof_plan`` and that
    lie over ``top_of_stair_above_share`` of it. A stair drawn on the roof goes on up, the stair below does not end."""
    out = []
    for f in cx.src.stairs.values():
        if f.get("level_id") == level:
            continue
        regions = {e.get("region_id") for e in f.get("evidence") or [] if isinstance(e, dict)}
        if not any((cx.src.regions.get(rid) or {}).get("class") == "roof_plan" for rid in regions if rid):
            continue
        g = stair_polygon(f)
        if g is not None and g.intersection(area).area > cx.p["top_of_stair_above_share"] * area.area:
            out.append(f["id"])
    return out


def top_storey_cover(cx: Ctx, level: str, area, why: Optional[list] = None) -> Optional[dict]:
    """Round R3 (item 4, review of 10 Dec 2026 B3): what ends a stair on the TOP storey (no storey above draws rooms over it): ``{"how": ...}``
    when a roof outline the reading holds (``roof_polygon``; a roof completion with no outline is not measured) covers
    ``top_cover_roof_share`` of the stair's footprint and no roof-plan region draws a stair over it, or the stair stands in the rooms of a flat on this
    storey (a duplex's upper floor: ``drawn_flat_room`` rooms cover ``top_of_room_share`` of its footprint), else ``None``; ``why`` collects
    what refused."""
    from shapely.geometry import Polygon

    from wenart.blender import complete as CO

    why = why if why is not None else []
    over = roof_plan_stairs(cx, level, area)
    if over:
        why.append(f"a roof-plan region draws the stair {over[0]} over it: the stair goes on up")
        return None
    roofs = [c.get("id") for c in cx.completions if str(c.get("kind") or "").startswith("roof") and c.get("level") == level]
    rp = roof_polygon(cx, level)
    if rp is not None:
        share = float(rp.intersection(area).area / area.area) if area.area > 0 else 0.0
        if share >= cx.p["top_cover_roof_share"]:
            return {"how": f"the roof's outline ({', '.join(roofs[:2]) or 'drawn'}) covers {share:.0%} of it", "roof": roofs, "roof_share": r3(share)}
        why.append(f"the roof's outline covers only {share:.0%} of it (at least {cx.p['top_cover_roof_share']:.0%})")
    elif roofs:
        why.append(f"the planner's roof ({roofs[0]}) has no outline in the reading (a flat roof takes its outline at the build): "
                   f"whether it covers the stair is not measured")
    cp = CO.params()
    flat = []
    cover = 0.0
    for r in cx.src.rooms.values():
        if r.get("level_id") != level or not drawn_flat_room(cx, r, level, cp):
            continue
        g = Polygon(r["polygon"])
        g = g if g.is_valid else g.buffer(0)
        a = g.intersection(area).area
        if a > 0.0:
            flat.append(r["id"])
            cover += a
    if area.area > 0 and cover / area.area >= cx.p["top_of_room_share"]:
        return {"how": f"it stands in the rooms of a flat ({', '.join(flat[:2])}): the upper floor of a duplex", "rooms": flat}
    return None


def v_stair_top_of(cx: Ctx, rec: dict, t: Thing):
    """Round R2 (item 3): a ``stair_route`` with ``"to": "none"`` and ``"top_of": "<stair id>"`` says that this stair, drawn on its own
    plan, is the top flight of the stair from the level below (the lower stair arrives where this one stands; the level above draws
    a room over it, no stair well). Code measures: the two stairs are on two storeys one apart (the lower one's level is the one
    below this stair's); they stand in the same place (their footprints share ``top_of_overlap_share`` of the smaller, or the lower
    stair's arrival lies within ``top_of_arrival_tol_m`` of this stair's foot); the level above has rooms (no stair, no void) over
    ``top_of_room_share`` of the footprint and no stair of its own over it; the lower stair's risers fit the rise between its level and
    this one. Applied (``agent_reading.top_flight``): the two records become one stair from the lower level to this level; this
    drawing is not built (``build: false``) and the slab above gets no stair opening for it."""
    from shapely.geometry import Point, Polygon

    p, src = cx.p, cx.src
    ref = rec["points_at"][0]
    ans = rec["answer"]
    fr, to, top = ans["from"], ans["to"], ans.get("top_of")
    own = t.level
    effect = {"op": "stair_route", "stair": ref, "level": own, "from": fr, "to": "none", "climbs_toward": ans["direction"], "top_of": top,
              "place": _place(t, "footprint")}
    checks = [chk("to_none_with_top_of", bool(top) and to == "none", [to, top], "to none and top_of together")]
    if not top or to != "none":
        return REJECTED, ("a stair that tops a lower stair names it: {\"to\": \"none\", \"top_of\": \"<stair id>\"}"
                          if not top else f"top_of goes with \"to\": \"none\", not {to!r}"), checks, effect, True
    low = cx.thing(top, "stair")
    same_storey = src.levels[fr].get("order") == (src.levels.get(own or "") or {}).get("order")
    checks.append(chk("from_is_the_stair_storey", same_storey, fr, own))
    if not same_storey:
        return REJECTED, f"{ref} stands on {own}; the proposal starts it on {fr}", checks, effect, True
    below = src.level_below(own or "")
    checks.append(chk("lower_stair_is_one_storey_below", low.level == below and below is not None, low.level, below))
    if low.level != below or below is None:
        return REJECTED, (f"{top} stands on {low.level}, the storey under {own} is {below or 'none'}: a stair tops the stair of the storey "
                          f"just below"), checks, effect, True
    fa, fb = src.stairs.get(ref) or t.data, src.stairs.get(top) or low.data
    pa, pb = stair_polygon(fa), stair_polygon(fb)
    if pa is None or pb is None or pa.area <= 0 or pb.area <= 0:
        checks.append(chk("both_have_a_footprint", False))
        return REJECTED, f"{ref} or {top} has no footprint to compare", checks, effect, True
    # round R3 (item 4): the two stairs are compared in the registration the file's verified anchors pin (``cx.pins``), the lower one laid
    # on this level as ``arrival_after_pin`` lays it; the unpinned numbers stay in the effect
    from shapely import affinity

    sa, sb = fa.get("stair") or {}, fb.get("stair") or {}
    flights_a, flights_b = sa.get("flights") or [], sb.get("flights") or []
    sx, sy = pin_between(cx, own or "", low.level or "")
    share0 = pa.intersection(pb).area / min(pa.area, pb.area)
    pb = pin_geom(cx, pb, low.level or "", own or "")                  # review 1.2: the pin of a mirrored storey reflects, it does not only shift
    share = pa.intersection(pb).area / min(pa.area, pb.area)
    gap = gap0 = None
    if flights_b and flights_a and sb.get("flights_ordered", True):
        arrival, foot = flights_b[-1].get("end"), flights_a[0].get("start")
        if arrival and foot:
            gap0 = math.hypot(arrival[0] - foot[0], arrival[1] - foot[1])
            ax, ay = pin_map(cx, low.level or "", own or "")(arrival)          # review pass 2: the arrival goes through the same pin as the footprint
            gap = math.hypot(ax - foot[0], ay - foot[1])
    here = share >= p["top_of_overlap_share"] or (gap is not None and gap <= p["top_of_arrival_tol_m"])
    effect["top_of_measured"] = {"stair": top, "level": low.level, "overlap_share": r3(share), "arrival_gap_m": r3(gap),
                                 "place": _place(low, "footprint"), "pinned_shift_m": [r3(sx), r3(sy)],
                                 "pinned": pin_text(cx, low.level or "", own or "") or None,
                                 "unpinned": {"overlap_share": r3(share0), "arrival_gap_m": r3(gap0)}}
    checks.append(chk("same_place", here, {"overlap_share": r3(share), "arrival_gap_m": r3(gap)},
                      {"overlap_share": p["top_of_overlap_share"], "arrival_gap_m": p["top_of_arrival_tol_m"]},
                      "measured with the pinned registration" if pin_text(cx, low.level or "", own or "") else "measured on the reading as it stands (no anchor pinned)"))
    if not here:
        return REJECTED, (f"{top} of {low.level} and {ref} of {own} do not stand in one place: their footprints share {share:.0%} (at least "
                          f"{p['top_of_overlap_share']:.0%}) and the arrival of {top} is "
                          + (f"{gap:.2f} m from the foot of {ref}" if gap is not None else "not known") + f" (at most {p['top_of_arrival_tol_m']:.1f} m)"), \
            checks, effect, True
    above = src.next_level(own or "")
    rooms = [r for r in src.rooms.values() if r.get("level_id") == above and len(r.get("polygon") or []) >= 3] if above else []
    from wenart.blender import complete as CO
    from wenart.blender.complete import slabs as SL

    cp = CO.params()
    cover, voids = 0.0, []
    for r in rooms:
        g = Polygon(r["polygon"])
        g = g if g.is_valid else g.buffer(0)
        if r.get("room_type") == "stair" or SL.is_open_to_floors(r, cp):
            if g.intersection(pa).area > 0.0:
                voids.append(r["id"])
            continue
        cover += g.intersection(pa).area
    room_share = cover / pa.area
    over = [g["id"] for g in src.stairs.values() if g.get("level_id") == above and stair_polygon(g) is not None
            and stair_polygon(g).intersection(pa).area > p["top_of_stair_above_share"] * pa.area]
    effect["top_of_measured"].update({"level_above": above, "room_share_above": r3(room_share), "stairs_above": over, "wells_above": voids})
    cover_why: list = []
    top_cover = top_storey_cover(cx, own, pa, cover_why) if above is None else None
    if top_cover:
        effect["top_of_measured"]["top_storey"] = top_cover
    checks += [chk("level_above_has_rooms_over_it", (above is not None and room_share >= p["top_of_room_share"]) or bool(top_cover),
                   r3(room_share), p["top_of_room_share"], f"rooms of {above} over the footprint" if above else
                   (f"{own} is the top storey: " + (top_cover["how"] if top_cover else "nothing covers the stair"))),
               chk("no_stair_well_above", not over and not voids, {"stairs": over, "wells": voids})]
    arrival = None
    if above is None and not top_cover and p["top_of_top_storey_arrival"] and not roof_plan_stairs(cx, own or "", pa):
        arrival = (f"{own} is the top storey: no level above can draw a room over it; {top} of {low.level} arrives where {ref} stands and no "
                   f"roof-plan region draws a stair going on up: {ref} is the arrival flight of that stair (a flight that goes up to nothing is not built)")
        effect["top_of_measured"]["top_storey_arrival"] = True
        checks[-2] = chk("level_above_has_rooms_over_it", True, r3(room_share), p["top_of_room_share"],
                         f"{own} is the top storey: the arrival of {top} (the stair continues nowhere)")
    if above is None and not top_cover and arrival is None:
        return REJECTED, (f"{own} is the top storey: no level above draws a room over {ref}, no roof of the planner covers it and it stands in "
                          f"no room of a flat drawn with its own label (a stair hall that goes on up)"
                          + (f"; {'; '.join(cover_why)}" if cover_why else "")), checks, effect, True
    if above is None:
        room_share = 1.0
    if over or voids:
        return REJECTED, (f"{above} has " + (f"the stair {over[0]} over {ref}" if over else f"the open space {voids[0]} over {ref}")
                          + f": the stair continues up, it does not end on {own}"), checks, effect, True
    if room_share < p["top_of_room_share"]:
        return REJECTED, (f"the rooms of {above} cover only {room_share:.0%} of {ref} (at least {p['top_of_room_share']:.0%}): no room "
                          f"closes the stair above"), checks, effect, True
    # the lower stair's own risers: its storey is the one below this stair's
    e0, e1 = src.levels[low.level].get("elevation"), src.levels[own].get("elevation")
    if e0 is not None and e1 is not None and float(e1) > float(e0):
        tr = drawn_treads(cx, low, float(e1) - float(e0))
        okh, h, how = riser_band(cx, float(e1) - float(e0), tr)
        checks.append(chk("lower_stair_risers_fit", okh, r3(h), [p["riser_min_m"], p["riser_max_m"]], how))
        effect["lower_riser_m"] = r3(h)
        if not okh:
            return REJECTED, f"the lower stair {top}: {how} is {h:.3f} m each; it cannot be the stair that arrives on {own}", checks, effect, True
    msg = (f"{top} of {low.level} arrives where {ref} stands ({share:.0%} of the footprints shared"
           + (f", {gap:.2f} m from the foot" if gap is not None else "")
           + ((f", measured with the pinned shift {effect['top_of_measured']['pinned_shift_m']} m" if effect["top_of_measured"]["pinned"].startswith("shift")
               else f", measured with the pinned registration ({effect['top_of_measured']['pinned']})") if effect["top_of_measured"]["pinned"] else "") + "); "
           + (f"{above} draws rooms over {room_share:.0%} of it and no stair" if above else
              (f"{own} is the top storey and {top_cover['how']}" if top_cover else f"{own} is the top storey: the stair has nothing above to go on to"))
           + f": {ref} is the top of the stair from {low.level}")
    return (INFERRED if arrival else FROM_DOCUMENTS), (f"{msg} ({arrival})" if arrival else msg), checks, effect, True


# ------------------------------------------------------------------------------------------------------ completion
def slab_obstacles(cx: Ctx, lid: Optional[str], room_id: Optional[str] = None) -> dict:
    """What a slab must not cover on a level (review of 9 Dec 2026, pass 2), measured on the reading: ``voids`` = rooms open to the
    floors (type or label: a void, a light well, double height; the slab plan's own ``is_open_to_floors``), ``wells`` = footprints of
    the stairs of the level BELOW over a room by at least ``slab_stair_overlap_m2`` (a stair stands on its own level's slab and opens
    the slab of the level above: ``shell.slab_plan``; the lowest level has no well, a ramp opens nothing); each well carries its
    area and its ``share`` of the room. ``room_id`` limits it to one room."""
    from shapely.affinity import rotate
    from shapely.geometry import Polygon, box

    from wenart.blender import complete as CO
    from wenart.blender.complete import slabs as SL

    cp = CO.params()
    src, p = cx.src, cx.p
    rooms = [r for r in src.rooms.values() if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3
             and (room_id is None or r.get("id") == room_id)]
    voids = [{"room": r["id"], "label": r.get("label"), "type": r.get("room_type")} for r in rooms if SL.is_open_to_floors(r, cp)]
    boxes = []
    below = src.level_below(lid) if lid else None
    for s in src.stairs.values():
        if below is None or s.get("level_id") != below or s.get("type") == "ramp" or RD.stair_kind_of(s) == "ramp":
            continue
        fp = s.get("footprint") or {}
        c, size = fp.get("center"), fp.get("size")
        if not c or not size:
            continue
        b = box(c[0] - size[0] / 2.0, c[1] - size[1] / 2.0, c[0] + size[0] / 2.0, c[1] + size[1] / 2.0)
        boxes.append((s["id"], rotate(b, float(fp.get("rotation_deg") or 0.0), origin=tuple(c))))
    wells = []
    for r in rooms:
        g = Polygon(r["polygon"])
        g = g if g.is_valid else g.buffer(0)
        for sid, b in boxes:
            a = g.intersection(b).area
            if a >= p["slab_stair_overlap_m2"]:
                wells.append({"room": r["id"], "stair": sid, "overlap_m2": r3(a), "share": r3(a / g.area) if g.area > 0 else None})
    return {"rooms": len(rooms), "voids": voids, "wells": wells}


from wenart.schema.contracts import STAIR_VETO_KINDS            # one definition (pass 2, S5): the contract's


def completion_named(cx: Ctx, ref: str) -> Optional[dict]:
    """The planner's completion a reference names: its own id (``cp_...``) or the id of the question that asks about it."""
    for c in cx.completions:
        if c.get("id") == ref:
            return c
    q = cx.questions.get(ref)
    if q and q.get("completion"):
        return next((c for c in cx.completions if c.get("id") == q["completion"]), None)
    return None


def completion_stair(c: dict) -> Optional[str]:
    """The stair a stair completion is about: its record's ``stair``, its measurement's, or the first id of its items / reason."""
    if c.get("stair") or (c.get("measured") or {}).get("stair"):
        return c.get("stair") or c["measured"]["stair"]
    if c.get("kind") in ("stair_own_floor", "stair_continues") and c.get("items"):
        return str(c["items"][0])
    m = re.match(r"stair (\S+?):", str(c.get("reason") or ""))
    return m.group(1) if m else None


def compose_pins(verdicts, p: Optional[dict] = None, src=None, used: Optional[dict] = None) -> dict:
    """``{level id: (dx, dy)}``: how far the file's verified stacking anchors move each level from where the registration put it, by the
    SAME rules ``agent_reading.pin_registration`` applies (a mirrored storey's entry is a ``register.Pin`` that carries the reflection, review 1.2) (review of 9 Dec 2026, pass 2, B1; ``register.anchor_state``): an anchor the
    drawn walls did not measure moves nothing, nor does one on the reference plan; the FIRST anchor of each region places it (not the first
    of its level); the move is the anchor's own shift PLUS what the plan it rests on moved (a plan laid on stairs, ``stair_layer``, rests
    on and moves with its target, a chain of them too); a move over ``anchor_shift_max_m`` or within ``anchor_confirm_m`` moves nothing;
    anchors that rest on each other leave their levels out. ``src`` (the Source) gives the reference plan and the followers. Round R9 (cause 3): an
    anchor whose effect says it is ``superseded`` moves nothing; ``used``, when given, is filled with ``{(level id, region id): [ids of the verdicts that place
    it]}`` (the anchor that moves the storey and, for a mirrored one, the second anchor of its pair; a variant region of a level has its own entry): the ids that supersede another anchor."""
    from wenart.sheets import register as RG

    p = p or params()
    src = src if isinstance(getattr(src, "regions", None), dict) else None
    first: dict = {}
    for v in verdicts:
        e = v.get("effect") or {}
        if not (e.get("op") == "stacking_anchor" and v.get("verdict") != REJECTED and e.get("shift_m") and len(e.get("levels") or []) == 2) \
                or e.get("superseded"):
            continue
        up = (e.get("anchor_b") or {}).get("region") or e["levels"][1]
        lo = (e.get("anchor_a") or {}).get("region") or e["levels"][0]
        is_ref = src is not None and (((src.regions.get(up) or {}).get("registration") or {}).get("method") == "reference")
        if RG.anchor_state(None, RG.anchor_measured(e, p), is_ref, p)[0] != "applied":
            continue
        pf = e.get("pair_flip") or {}
        flip = ((90.0 if pf["kind"] == "x" else 0.0), tuple(pf["pivot"])) if e.get("mirrored") and pf.get("applied") and pf.get("kind") in ("x", "y") \
            and pf.get("pivot") else None                     # review 1.2: a mirrored storey is pinned with its reflection, as ``pin_registration`` pins it
        if up not in first:
            first[up] = (lo, (float(e["shift_m"][0]), float(e["shift_m"][1])), e["levels"][1], flip)
            if used is not None:
                used[(e["levels"][1], up)] = sorted({str(v.get("id"))} | (set(map(str, pf.get("with") or [])) if flip else set()))
    follows: dict = {}
    if src is not None:
        for rid, r in src.regions.items():
            reg = r.get("registration") or {}
            if rid not in first and reg.get("method") == "stair_layer" and (reg.get("stair_layer") or {}).get("target"):
                follows[rid] = reg["stair_layer"]["target"]
    out: dict = {}

    def disp(key: str, seen: tuple = ()):
        if key in out:
            return out[key]
        if key in seen:
            return None
        if key in first:
            below, sh, _, flip = first[key]
            d0 = disp(below, seen + (key,))
            if d0 is None:
                return None
            tot = (sh[0] + d0[0], sh[1] + d0[1])
            if RG.anchor_state_flipped(tot, True, False, p, "the storey", bool(flip))[0] != "applied":
                out[key] = (0.0, 0.0)
            else:
                out[key] = RG.Pin(tot[0], tot[1], flip[0], flip[1]) if flip else tot
        elif key in follows:
            d0 = disp(follows[key], seen + (key,))
            if d0 is None:
                return None
            out[key] = d0
        else:
            return (0.0, 0.0)
        return out[key]

    levels: dict = {}
    for key in sorted(set(first) | set(follows)):
        d = disp(key)
        if d is None:
            continue
        lv = first[key][2] if key in first else (src.level_of_region(key) if src is not None else None)
        if lv:
            levels.setdefault(lv, d)
    return levels


def pin_between(cx: Ctx, upper: str, lower: str) -> tuple:
    """How far the pins move ``upper`` relative to ``lower`` (``cx.pins`` are absolute, composed along the chain): the SHIFT part only. A mirrored
    storey is not a shift: use ``pin_map``."""
    ux, uy = cx.pins.get(upper, (0.0, 0.0))[:2]
    lx, ly = cx.pins.get(lower, (0.0, 0.0))[:2]
    return (ux - lx, uy - ly)


def pin_map(cx: Ctx, frm: str, to: str):
    """``f(point) -> [x, y]``: a point of level ``frm`` (building metres of the unpinned frame) laid in the frame of level ``to`` as the file's anchors pin
    them, ``P_to^-1 (P_frm (p))`` (``cx.pins`` are absolute). With shifts alone this is the translation ``pin_between(frm, to)``; a mirrored storey's pin
    reflects (review 1.2). The identity when neither level is pinned."""
    from wenart.sheets import register as RG

    a, b = cx.pins.get(frm or "", (0.0, 0.0)), cx.pins.get(to or "", (0.0, 0.0))
    return lambda pt: RG.pin_unpoint(b, RG.pin_point(a, pt))


def pin_record(cx: Ctx, level: str) -> dict:
    """The pin applied to ``level`` as a record (review pass 2): ``{"shift_m": [dx, dy]}`` and, for a mirrored storey, ``flip_axis_deg`` and ``pivot`` (so
    the logged value describes the move: a reflection is no shift)."""
    from wenart.sheets import register as RG

    pin = cx.pins.get(level or "", (0.0, 0.0))
    return RG.Pin.to_record(pin)


def pin_text(cx: Ctx, frm: str, to: str) -> str:
    """The words that say how the pins lay ``frm`` on ``to`` (empty when nothing is pinned): the shift, or the mirror with its axis and pivot."""
    mirrored = [pin_record(cx, lv) for lv in (frm, to) if getattr(cx.pins.get(lv or ""), "flip_axis_deg", None) is not None]
    if mirrored:
        return "; ".join(f"mirrored about the axis at {m['flip_axis_deg']:.0f} degrees through {m['pivot']}, then moved {m['shift_m']}" for m in mirrored)
    sx, sy = pin_between(cx, to, frm)
    return f"shift {[r3(sx), r3(sy)]}" if (sx, sy) != (0.0, 0.0) else ""


def pin_geom(cx: Ctx, geom, frm: str, to: str):
    """A shapely geometry of level ``frm`` laid in the frame of level ``to`` (``pin_map``)."""
    from shapely.ops import transform

    f = pin_map(cx, frm, to)

    def each(xs, ys, zs=None):
        pts = [f([a, b]) for a, b in zip(xs, ys)]
        return tuple(q[0] for q in pts), tuple(q[1] for q in pts)

    return transform(each, geom)


def arrival_after_pin(cx: Ctx, pid: str) -> dict:
    """Round R2 (item 4): where the stair ``pid`` arrives and starts, measured on the walk graphs of its two floors with the level
    above moved by the shifts the verified stacking anchors of this file pin (``cx.pins``): ``{"judged", "arrival", "start",
    "continues", "shift_m", "up_level"}``; ``judged`` false with the ``note`` when the stair cannot be walked in this reading."""
    import copy

    from shapely import affinity

    from wenart.blender import stair_access as SA
    from wenart.blender.complete import stairs as CS

    b = copy.deepcopy(cx.src.building)
    piece = next((f for f in b.get("furniture") or [] if f.get("id") == pid), None)
    level = next((lv for lv in b.get("levels") or [] if lv.get("id") == (piece or {}).get("level_id")), None)
    if piece is None or level is None:
        return {"judged": False, "note": f"{pid} is no stair of this reading"}
    rec = SA.assess(b, piece, level)
    if not rec.get("judged"):
        return {"judged": False, "note": rec.get("note") or "not judged"}
    up = rec["up_level_id"]
    shift = pin_between(cx, up, level["id"])
    ends = {k: (pin_geom(cx, v, level["id"], up) if hasattr(v, "is_empty") else v) for k, v in rec["ends"].items()}      # review 1.2: a reflection too
    items = SA.planned(b, level)
    arrival = SA.reach(SA.walk_graph(b, SA.level_above(b, level), tops=SA._tops(items)), ends["arrival"])
    start = SA.reach(SA.walk_graph(b, level, items=items), ends["start"])
    moved = dict(rec, ends=ends)
    try:
        cont = CS.continues(SA, b, level, moved, CO_params())
    except Exception:  # noqa: BLE001 - a stair whose continuation cannot be measured has none here
        cont = None
    room = next((r for r in b.get("rooms") or [] if r.get("id") == arrival.get("room")), None)
    # round R3 (item 4): a landing room (the lift door and the flat entrance doors, or a stair hall) is the main floor of its storey even when
    # no interior door of it is drawn: the arrival lies where the visitor reaches the flats
    landing = FT.landing_reason(cx, room) if room is not None else None
    return {"judged": True, "arrival": arrival, "start": start, "continues": cont, "up_level": up,
            "shift_m": [r3(shift[0]), r3(shift[1])], "pin": pin_record(cx, up), "pin_low": pin_record(cx, level["id"]), "pin_text": pin_text(cx, level["id"], up) or None,
            "arrival_room_type": (room or {}).get("room_type"),
            "arrival_room_label": (room or {}).get("label"), "arrival_room_id": (room or {}).get("id"), "landing": landing}


def CO_params() -> dict:
    from wenart.blender import complete as CO
    return CO.params()


def is_stair_room(room_type, label) -> bool:
    """Review of 9 Dec 2026 (B5): a stair hall by the project's own vocabulary (``labels.room_type_for``, every language it knows), never
    by a word of one language: the room's type, else the type its label gives."""
    if str(room_type or "") == "stair":
        return True
    if not label:
        return False
    from wenart.ingest.generic import labels as LB

    try:
        return LB.room_type_for(str(label))[0] == "stair"
    except Exception:  # noqa: BLE001 - a label the vocabulary cannot type
        return False


def v_stair_veto(cx: Ctx, rec: dict, comps: list, ref: str, extra: Optional[dict] = None):
    """Round R2 (item 4): a ``completion`` answer ``none`` at a stair completion of the planner (``stair_own_floor``,
    ``stair_passage``, ``stair_continues``, ``stair_landing``), named by the completion's id, its question's id or the stair's id.
    Code measures the stair's two ends on the walk graphs with the registration the file's verified stacking anchors pin
    (``arrival_after_pin``): a veto of ``stair_own_floor`` or ``stair_passage`` holds when the arrival lies in a stair hall or in a
    room that reaches the main floor (and the start floor ok); a veto of ``stair_continues`` holds when the arrival no longer lies
    on the foot of the next stair. Applied: the build's completion is skipped with the reason in the build log
    (``agent_reading.keep_completions``, read by ``wenart.blender.complete.stairs``)."""
    sp = cx.p
    kinds = sorted({str(c.get("kind")) for c in comps})
    stairs = sorted({s for s in (completion_stair(c) for c in comps) if s})
    t = None
    level = comps[0].get("level")
    effect = {"op": "completion", "target": ref, "level": level, "completion": "none", "vetoes": [c.get("id") for c in comps],
              "veto_kinds": kinds, "veto_stairs": stairs}
    effect.update(extra or {})
    checks = [chk("planner_completions_here", True, [c.get("id") for c in comps]), chk("names_a_stair", bool(stairs), stairs)]
    if not stairs:
        return REJECTED, f"{ref}: the completion names no stair in this reading", checks, effect, True
    held, why, seen = [], [], {}
    for sid in stairs:
        m = arrival_after_pin(cx, sid)
        seen[sid] = {k: (v if k not in ("arrival", "start") else {kk: v[kk] for kk in ("ok", "floor_m2", "main", "room") if kk in v})
                     for k, v in m.items()} if m.get("judged") else m
        if not m.get("judged"):
            why.append(f"{sid} cannot be walked in this reading ({m.get('note')})")
            continue
        hall = is_stair_room(m.get("arrival_room_type"), m.get("arrival_room_label")) or bool(m.get("landing"))
        reaches = m["arrival"].get("ok") is True and m["start"].get("ok") is not False
        ok = True
        for c in comps:
            if completion_stair(c) != sid:
                continue
            if c["kind"] == "stair_continues":
                ok = ok and m.get("continues") is None
            else:
                ok = ok and (hall or reaches)
        shifted = m["shift_m"] != [0.0, 0.0] or bool(m.get("pin_text"))
        checks.append(chk(f"{sid}_arrival_is_walkable_after_the_pin" if "stair_continues" not in kinds else f"{sid}_no_longer_continues", ok,
                          {"arrival_room": m["arrival"].get("room"), "ok": m["arrival"].get("ok"), "floor_m2": m["arrival"].get("floor_m2"),
                           "hall": hall, "landing": m.get("landing"), "continues": m.get("continues"), "shift_m": m["shift_m"], "pin": m.get("pin")}, None,
                          "measured with the pinned registration" if shifted else "measured on the reading as it stands (no anchor pinned)"))
        (held if ok else why).append(sid if ok else
                                     f"{sid} arrives on {m['up_level']} in {m['arrival'].get('room') or 'no room'}"
                                     + (f", on the foot of {m['continues']}" if m.get("continues") else "")
                                     + (": a pocket" if m["arrival"].get("ok") is False else ""))
    effect["stair_measured"] = seen
    if why:
        return REJECTED, (f"a veto of {', '.join(kinds)} at {ref} is refused: " + "; ".join(why)
                          + " (the arrival does not reach the main floor, or still lies on the next stair, in the registration the file pins)"), \
            checks, effect, True
    return FROM_DOCUMENTS, (f"{', '.join(held)}: the arrival lies where the visitor reaches the main floor of the level above"
                            + _after_pin(seen[held[0]])
                            + f"; the completion {', '.join(kinds)} is not needed"), checks, effect, True


def _after_pin(m: dict) -> str:
    """The words for how a measured arrival was laid (review pass 3): the pin text of BOTH levels of the stair (``pin_text``), so a stair on a
    mirrored storey that arrives on an unmirrored one (or the other way round) says "mirrored", and a plain move says "shift"."""
    t = m.get("pin_text")
    if not t:
        return ""
    return f" after the pinned shift {m.get('shift_m')} m" if t.startswith("shift") else f" after the pinned registration ({t})"


def v_door_veto(cx: Ctx, rec: dict, t: Thing, ref: str):
    """Round R2 (item 4): ``completion`` ``none`` at a door: no landing (``door_landing``) outside it. Holds when the reading's own rule
    (``reading_check.structure.doors_into_air``) finds something to step onto outside the door."""
    from wenart.reading_check import structure as S

    effect = {"op": "completion", "target": ref, "level": t.level, "completion": "none", "vetoes": [], "veto_kinds": ["door_landing"],
              "veto_doors": [ref]}
    found = [f for f in S.doors_into_air(cx.src.building) if (f.get("element_ids") or [None])[0] == ref]
    checks = [chk("something_outside_the_door", not found, [f.get("message") for f in found][:1])]
    if found:
        return REJECTED, f"{ref} steps onto nothing in this reading: {found[0]['message']}", checks, effect, True
    return FROM_DOCUMENTS, f"{ref}: the reading has something outside the door to step onto (a balcony, a terrace or a roof): no landing", \
        checks, effect, True


def v_door_from_twin(cx: Ctx, rec: dict, t, checks: list, effect: dict):
    """Round R5 (cause 3): the reader points at a room of a plan that draws no interior door and says its way in is its twin's. Code measures all of it
    (``complete.doors.room_doors``): the room cannot be entered, its level draws no interior door or gap (entrance doors do not count), a room of a level that draws doors
    lies on it, and the twin's doors find a place in the walls. The reader gives no coordinate; ``effect.openings`` are the records
    ``apply`` cuts into the reading."""
    from wenart.blender.complete import doors as DO
    from wenart.blender.complete import params as cparams
    from wenart.reading_check import sense as SN

    from wenart.ingest import rule_guards as RG

    ref = rec["points_at"][0]
    b = cx.src.building
    off = RG.switched_off("r5_door_from_twin", b)
    checks.append(chk("rule_is_on", off is None, off))
    if off is not None:
        return REJECTED, f"the rule r5_door_from_twin is switched off for this reading ({off}): a proposal does not turn it on", checks, effect, True
    room = next((r for r in b.get("rooms") or [] if r.get("id") == t.id), None) if t.kind == "room" else None
    checks.append(chk("target_is_a_room", room is not None, t.kind))
    if room is None:
        return REJECTED, f"{ref} is a {t.kind}: a door is completed for a room (point at its id)", checks, effect, True
    lid = room["level_id"]
    cp = cparams()
    access = SN.room_access(b, lid, ways_in=True)[0]
    needs = DO._needs_door(b, lid, room, access)
    checks.append(chk("room_cannot_be_entered", needs, access.get(room["id"]) or []))
    if not needs:
        return REJECTED, f"{ref} has a way in already ({', '.join(access.get(room['id']) or []) or 'it needs none'}): no door is completed", checks, effect, True
    drawn = DO.level_draws_interior_doors(b, lid, cp)           # round R8 (cause 3): the entrance doors of the flats are no interior doors
    checks.append(chk("level_draws_no_interior_door", drawn == 0, drawn, 0, "never on a plan that draws its interior doors"))
    if drawn:
        return REJECTED, (f"{lid} draws {drawn} interior door(s) or gap(s): the drawing says where its doors are; a door is never completed on a "
                          f"plan that draws doors (its flats' interior doors: only the entrance doors do not count)"), checks, effect, True
    found = DO.room_doors(b, room, cp)
    checks.append(chk("a_twin_lies_on_the_room", found["twin"] is not None, found["twin"], f"overlap {cp['door_twin_iou_min']}"))
    checks.append(chk("the_twins_doors_find_a_place", bool(found["openings"]), len(found["openings"]), 1, "; ".join(found["skipped"][:3])))
    effect.update(room=room["id"], twin=found["twin"], frame=found["frame"], overlap=found["iou"], openings=found["openings"],
                  skipped=found["skipped"])
    if not found["openings"]:
        return REJECTED, found["why"], checks, effect, True
    return INFERRED, (f"{ref} on {lid}, which draws no interior door: {len(found['openings'])} door(s) of its twin {found['twin']} ({found['frame']}, overlap "
                      f"{found['iou']:.0%}) are completed (inferred)"), checks, effect, True


def hull_own_work(cx: Ctx, rec: dict, effect: dict, copy_without: bool = False):
    """Round S6 (review 1, B3, UL823): what a hull completion's own earlier work is in the reading, and the reading without it. The packet's reading
    holds the published decisions pinned, so the walls (``made_by``), the rooms and the completion records a standing hull decision made stand in it;
    the decision is measured on the draft, which holds none of them (the file is applied to the draft), so the same decision gives the same verdict, the
    same measured effect and ``changes_draft`` true in the next round. Returns ``(reading, dec, ids)``: ``reading`` a copy of the building without
    that work (the ``exterior`` flags it set on drawn walls undone: ``exterior_by``) when ``copy_without``, else None; ``dec`` the decision as
    ``agent_hull.apply_hull`` takes it; ``ids`` the ids of the walls it made."""
    from wenart.ingest import agent_build as AB

    dec = {"id": rec["id"], "kind": "completion", "label": INFERRED, "reason": rec.get("reason"), "model": None, "round": cx.round,
           "confidence": rec.get("confidence"), "inherited": rec.get("inherited"), "effect": effect}
    own = {k for k in (AB.maker_key(dec),) if k}
    own |= {str(a) for a in (rec.get("alias_of") or (rec.get("inherited") or {}).get("alias_of") or [])}
    b = cx.src.building
    mine = {w["id"] for w in b.get("walls") or [] if AB.made_by_keys(w) & own}
    if not copy_without:
        return None, dec, mine
    walls = [copy.deepcopy(w) for w in b.get("walls") or [] if w["id"] not in mine]
    for w in walls:
        if w.get("exterior_by") in own:
            w["exterior"] = False
            w.pop("exterior_by", None)
    rooms = [r for r in b.get("rooms") or [] if not (AB.made_by_keys(r) & own)]
    comps = [copy.deepcopy(c) for c in b.get("completions") or []
             if not (c.get("by") == "reading_agent" and (c.get("decision") in own | {rec["id"]} or set(c.get("items") or []) & mine))]
    return dict(b, walls=walls, rooms=rooms, completions=comps), dec, mine


def v_completion(cx: Ctx, rec: dict):
    src, p = cx.src, cx.p
    ref = rec["points_at"][0]
    kind = rec["answer"]["completion"]
    named = completion_named(cx, ref)
    if kind == "none" and named is not None and named.get("kind") in STAIR_VETO_KINDS:
        return v_stair_veto(cx, rec, [named], ref)
    if kind == "hull_wall":
        # round R3 (item 6): a hull wall the reader proposes where a line is drawn names that line (a line set, a picture box or a drawn
        # entity): the same code path as a wall decision, the wall is built from the drawn lines
        try:
            probe = cx.thing(ref)
        except Reject:
            probe = None
        if probe is not None and probe.kind in ("line_set", "image_box", "entity"):
            rec2 = dict(rec, answer={"role": "wall"})
            if probe.kind == "line_set":
                res = v_line_role(cx, rec2)
                res[3]["completion"] = "hull_wall"
                return res
            return v_line_role_box(cx, rec2, probe, completion="hull_wall")
    t = cx.thing(ref, "level", "room", "region", "stair", "opening", "wall")
    if kind == "none" and t.kind == "opening" and (t.data.get("type") == "door"):
        return v_door_veto(cx, rec, t, ref)
    lid = t.level
    effect = {"op": "completion", "target": ref, "level": lid, "completion": kind}
    here = [c for c in cx.completions if ref in (c.get("items") or []) or (c.get("level") == lid and t.kind in ("level", "region"))]
    if kind == "hull_wall":
        # round S6 (review 1, B3): a hull the reader's own decision closed is no completion of the planner: the packet's draft lists its records
        # (``by: reading_agent``) beside the planner's; this decision's own work never confirms it
        _, _, mine_ids = hull_own_work(cx, rec, effect)
        here = [c for c in here if not (set(c.get("items") or []) & mine_ids)]
    same = [c for c in here if c.get("kind") == kind]
    checks = [chk("planner_completions_here", True, [c.get("id") for c in here])]
    if kind == "none":
        effect["vetoes"] = [c.get("id") for c in here]
        effect["veto_kinds"] = sorted({str(c.get("kind")) for c in here})
        if not here:
            return INFERRED, f"the planner makes no completion at {ref}: nothing to veto", checks, effect, False
        stairy = [c for c in here if c.get("kind") in STAIR_VETO_KINDS]
        if stairy and len(stairy) == len(here):
            return v_stair_veto(cx, rec, stairy, ref)
        slabby = bool({"slab", "slab_piece"} & set(effect["veto_kinds"]))
        if slabby and t.kind != "room":
            # review of 9 Dec 2026: a veto of a level drops every slab of it; the drawing's evidence is a room's, so a veto is one room's
            ob = slab_obstacles(cx, lid)
            checks.append(chk("veto_is_one_room", False, t.kind, "a room",
                              f"{ob['rooms']} rooms, {len(ob['voids'])} open to the floors, {len(ob['wells'])} stair wells on {lid}"))
            return REJECTED, (f"{ref} is a {t.kind}: a veto of the slabs of a whole level drops every floor of {lid} ({ob['rooms']} rooms; "
                              f"{len(ob['voids'])} open to the floors, {len(ob['wells'])} stair wells); point at the one room that has none"), \
                checks, effect, True
        if slabby:
            ob = slab_obstacles(cx, lid, ref)
            big = [w for w in ob["wells"] if (w.get("share") or 0) >= p["slab_well_room_share"]]
            checks += [chk("room_open_to_the_floors", bool(ob["voids"]), [v["type"] or v["label"] for v in ob["voids"]]),
                       chk("stair_well_covers_the_room", bool(big), [w["share"] for w in ob["wells"]], p["slab_well_room_share"])]
            effect["evidence"] = ob
            if ob["voids"] or big:
                what = "open to the floors" if ob["voids"] else (f"a stair well ({big[0]['overlap_m2']} m2 = {big[0]['share']:.0%} of the room, "
                                                                  f"stair {big[0]['stair']} of the storey below)")
                return FROM_DOCUMENTS, f"{ref} is {what}: no slab under it is what the drawing shows", checks, effect, True
            if ob["wells"]:
                w = ob["wells"][0]
                return REJECTED, (f"the stair {w['stair']} opens only {w['share']:.0%} of {ref} ({w['overlap_m2']} m2; a well covers at least "
                                  f"{p['slab_well_room_share']:.0%}): the slab plan cuts that opening already; a veto would drop the floor "
                                  f"of the rest of the room"), checks, effect, True
            return INFERRED, (f"{ref} has no void mark and no stair well in the reading: its slab is vetoed for this one room only "
                              f"(inferred)"), checks, effect, True
        return INFERRED, (f"the planner makes {len(here)} completion(s) at {ref}: " + ", ".join(c.get("kind", "?") for c in here)
                          + "; they are vetoed"), checks, effect, True
    if kind == "door_from_twin":
        return v_door_from_twin(cx, rec, t, checks, effect)
    if same:
        return INFERRED, f"the planner makes this {kind} at {ref} already ({same[0].get('id')}): the proposal confirms it", \
            checks, effect | {"confirms": [c.get("id") for c in same]}, False
    order = src.levels.get(lid or "", {}).get("order")
    top = lid is not None and src.next_level(lid) is None
    if kind in ("slab", "slab_piece"):
        ok = t.kind in ("room", "level", "region") and lid is not None
        checks.append(chk("target_is_a_room_or_a_level", ok, t.kind))
        if not ok:
            return REJECTED, f"{ref} is a {t.kind}: a slab is completed under a room or a level", checks, effect, True
        if t.kind == "room":
            from shapely.geometry import Polygon

            room = Polygon(t.bpoints) if len(t.bpoints) >= 3 else None
            for s in (src.building.get("slabs") or []):
                if s.get("level_id") != lid:
                    continue
                for ring in ([s.get("outline")] if s.get("outline") else []) + list(s.get("extra_outlines") or []):
                    try:
                        sp = Polygon(ring)
                    except (TypeError, ValueError):
                        continue
                    if room is not None and sp.is_valid and room.is_valid and room.area > 0 and sp.intersection(room).area / room.area > 0.95:
                        checks.append(chk("not_covered_by_a_slab", False, s.get("id")))
                        return REJECTED, f"{ref} lies inside the slab {s.get('id')} of {lid} already", checks, effect, True
        ob = slab_obstacles(cx, lid, ref if t.kind == "room" else None)
        effect["obstacles"] = ob
        checks += [chk("no_void_covered", not ob["voids"], [v["type"] or v["label"] for v in ob["voids"]]),
                   chk("no_stair_well_covered", not ob["wells"], [w["overlap_m2"] for w in ob["wells"]], p["slab_stair_overlap_m2"],
                       f"the stairs of {src.level_below(lid) or 'no storey'} open the slab of {lid}")]
        if ob["voids"] or ob["wells"]:
            why = (f"{len(ob['voids'])} room(s) open to the floors ({', '.join(v['room'] for v in ob['voids'][:3])})" if ob["voids"]
                   else f"a stair well ({ob['wells'][0]['overlap_m2']} m2 of stair {ob['wells'][0]['stair']} in {ob['wells'][0]['room']})")
            return REJECTED, f"a slab at {ref} would cover {why}", checks, effect, True
        return INFERRED, (f"{ref} on {lid}: no slab covers it in the reading; no void and no stair well is in the way "
                          f"({ob['rooms']} room(s) measured); a slab is completed (inferred)"), checks, effect, True
    if kind.startswith("stair"):
        stairs = [s for s in src.stairs.values() if s.get("level_id") == lid]
        ok = t.kind == "stair" or bool(stairs)
        checks.append(chk("a_stair_here", ok, len(stairs)))
        if not ok:
            return REJECTED, f"{lid or ref} has no stair for a {kind}", checks, effect, True
        return INFERRED, f"{ref}: {kind} at a stair of {lid}", checks, effect, True
    if kind.startswith("roof"):
        checks.append(chk("top_storey", top, lid, "the top level"))
        if not top:
            return REJECTED, f"{lid} is not the top level (the storey above is {src.next_level(lid or '')}): no roof here", checks, effect, True
        return INFERRED, f"{lid} is the top storey: a roof is completed", checks, effect, True
    if kind == "hull_wall":
        n = len(src.reading.of_level("walls", lid)) if lid else 0
        checks.append(chk("walls_on_the_level", n > 0, n))
        if n == 0:
            return REJECTED, f"{lid} has no wall to close a hull from", checks, effect, True
        # round S6 (cause 1): the measure is the apply's own function on a copy of the reading (the lists it writes), so the same reading gives the same
        # verdict in the next round: what it would close, which labels get a closed face, what stays open and why
        from wenart.ingest import agent_hull as AH

        b2, dec, _ = hull_own_work(cx, rec, effect, copy_without=True)
        out = AH.apply_hull(b2, dec, p, {lid: src.decisions(lid)})
        ch = out.get("changed") or {}
        effect["hull"] = {"outcome": out["outcome"], "walls": ch.get("walls") or [], "rooms": ch.get("rooms") or [], "lines": wall_lines(b2, ch.get("walls") or []),
                          "left_open": ch.get("left_open") or [],
                          "labels_left": ch.get("labels_left") or []}
        checks.append(chk("hull_gap_or_label_face", out["outcome"] == "applied", {"walls": len(effect["hull"]["walls"]), "rooms": len(effect["hull"]["rooms"])}))
        if out["outcome"] == "applied":
            return INFERRED, f"{lid}: {n} walls; {out['message']}", checks, effect, True
        return INFERRED, f"{lid}: {n} walls; {out['message']}: the hull stands as the reading has it (nothing to apply)", checks, effect, False
    if kind == "door_landing":
        ok = t.kind == "opening" and t.data.get("type") == "door"
        checks.append(chk("a_door", ok, t.kind))
        if not ok:
            return REJECTED, f"{ref} is no door", checks, effect, True
        return INFERRED, f"{ref} is a door: a landing is completed outside it", checks, effect, True
    del order
    return INFERRED, f"{kind} at {ref}", checks, effect, True


# ------------------------------------------------------------------------------------------------------ storey_from_section
def v_storey_from_section(cx: Ctx, rec: dict):
    p, src = cx.p, cx.src
    ids = rec["points_at"]
    ans = rec["answer"]
    name, plan = ans["level_name"], ans["repeat_plan"]
    sec = cx.region(ids[0])
    effect = {"op": "storey_from_section", "section_region": ids[0], "level_name": name, "repeat_plan": plan,
              "pin": region_pin(cx, ids[0]), "plan_pin": region_pin(cx, plan)}
    checks = [chk("section_class", sec.get("class") == "section", sec.get("class"), "section")]
    if sec.get("class") != "section":
        return REJECTED, f"{ids[0]} is a {sec.get('class')}, not a section", checks, effect, True
    pr = cx.region(plan)
    checks.append(chk("repeats_a_plan", pr.get("class") in PLAN_CLASSES, pr.get("class"), "a floor plan"))
    plan_level = src.level_of_region(plan)
    if pr.get("class") not in PLAN_CLASSES or not plan_level:
        return REJECTED, f"{plan} is no floor plan of a level ({pr.get('class')})", checks, effect, True
    mine = LV.level_of(name)
    order = mine.order if mine else None
    checks.append(chk("level_name_has_an_order", order is not None and order >= 1, order, "a storey above the ground floor (order 1 or more)"))
    if order is None or order < 1:
        return REJECTED, (f"the level word {name!r} names no storey above the ground floor (order {order}): the pipeline cannot place it"), \
            checks, effect, True
    drawn = [lv for lv in src.levels.values() if (mine is not None and lv.get("order") == order and lv.get("label"))]
    checks.append(chk("no_plan_draws_it", not drawn, [lv["id"] for lv in drawn]))
    if drawn:
        return REJECTED, f"{drawn[0]['id']} ({drawn[0].get('label')}) is that storey and a plan draws it", checks, effect, True
    sec_texts = cx.texts_of_region(ids[0])
    in_section = {x["id"]: x for x in sec_texts}
    marks = []
    for ref in ids[1:]:
        if ref in src.marks:
            marks.append((float(src.marks[ref]["value"]), ref))
        elif ref in in_section:
            vals = TT.marks_of(in_section[ref]["text"]) or ([RD.mark_of(in_section[ref]["text"])] if RD.mark_of(in_section[ref]["text"]) is not None else [])
            if vals:
                marks.append((float(vals[0]), ref))
        else:
            checks.append(chk(f"{ref}_is_read_in_the_section", False, ref))
            return REJECTED, f"{ref} is neither a text of {ids[0]} nor a level mark of the reading", checks, effect, True
    names_it = any(mine is not None and (LV.level_of(x["text"]) is not None) and LV.level_of(x["text"]).order == order
                   for x in sec_texts) if mine is not None else False
    checks.append(chk("marks_read", len(marks) >= p["section_marks_min"], len(marks), p["section_marks_min"]))
    base = src.levels.get(plan_level) or {}
    value = None
    if marks:
        value = marks[0][0]
        for v, _ in marks:
            if order is not None and base.get("order") is not None and v > float(base.get("elevation") or 0):
                value = v
                break
        effect.update({"elevation": r3(value), "elevation_from": next(r for v, r in marks if v == value)})
        bad = elevation_problems(cx, None, order, value)
        checks += bad
        if bad:
            return REJECTED, f"elevation {value:+.2f} m: " + "; ".join(b["note"] for b in bad), checks, effect, True
        rise = value - float(base.get("elevation") or 0)
        okr = p["storey_min_m"] <= rise <= p["storey_max_m"] * (1 + max(0, (order or 1) - (base.get("order") or 0) - 1))
        checks.append(chk("storey_height", okr, r3(rise), [p["storey_min_m"], p["storey_max_m"]]))
        if not okr:
            return REJECTED, (f"the mark {value:+.2f} m is {rise:.2f} m above {plan_level} ({float(base.get('elevation') or 0):+.2f} m): a "
                              f"storey rises {p['storey_min_m']:.1f} to {p['storey_max_m']:.1f} m (check storey_height failed)"), checks, effect, True
    else:
        top = max((lv for lv in src.levels.values() if lv.get("elevation") is not None), key=lambda lv: lv["elevation"], default=None)
        ftf = float((base.get("floor_to_floor") or {}).get("value") or 0) if isinstance(base.get("floor_to_floor"), dict) else 0.0
        if top is not None and ftf:
            value = float(top["elevation"]) + ftf
            effect.update({"elevation": r3(value), "elevation_from": "storey_height"})
        effect["fallback"] = "default storey height"
    effect["typical_level"] = plan_level
    effect["order"] = order
    be, bo = base.get("elevation"), base.get("order")
    if value is not None and be is not None and order is not None and bo is not None and order != bo:
        pitch = (float(value) - float(be)) / (order - bo)
        if p["storey_min_m"] <= pitch <= p["storey_max_m"]:
            effect["pitch_m"] = r3(pitch)
    checks.append(chk("section_names_the_storey", names_it, name))
    msg = (f"{name!r} is named in {ids[0]}" if names_it else f"{name!r} is not written in {ids[0]}") + \
        (f"; elevation {value:+.2f} m" if value is not None else "; no elevation") + \
        ("; no mark is read (check marks_read failed), fallback: default storey height of the typical floor" if effect.get("fallback") else "")
    return INFERRED, msg + f"; no plan draws it: built from the typical floor {plan_level}", checks, effect, True


# ------------------------------------------------------------------------------------------------------ question_answer
_AREA_NUMBER_RE = re.compile(r"(?<![^\W_])\d+(?:[.,]\d+)?(?![^\W_])")


def room_name_of(text) -> Optional[tuple]:
    """Round R3 (item 5): ``(name, area_m2)`` of a drawn text that names a room, None when it names none. A name is a word of three letters or
    more; ``<letters> <area>`` labels count: a room name or a code (one letter and a number, ``K1``) with an area text beside it (``SALON
    24.5 m2``, ``K1 12.50``), the area text is taken off the name and read as its own number. An area, a size tag or a number alone is no
    name. The layer of the text is no part of the test (a label is a label on any text layer)."""
    raw = str(text or "")
    m = AREA_TEXT_RE.search(raw)
    s = AREA_TEXT_RE.sub(" ", raw)
    area = float(m.group(1).replace(",", ".")) if m else None
    bare = _AREA_NUMBER_RE.findall(s)
    if area is None and len(bare) == 1 and re.search(r"[^\W\d_]", s) and re.search(r"[.,]\d", bare[0]):
        area = float(bare[0].replace(",", "."))                  # '<letters> <area>' with no unit: the one decimal number
    s = _AREA_NUMBER_RE.sub(" ", s) if area is not None else s
    name = " ".join(s.split()).strip(" -:/,;")
    if re.search(r"[^\W\d_]{3,}", name) and not re.fullmatch(r"[\d\s./x*-]+", name):
        return name, area
    if area is not None and re.search(r"[^\W\d_]", name):
        return name, area                                        # a code beside its area
    return None


def drawn_dimension_texts(cx: Ctx, t: Thing) -> tuple:
    """``(ids, area_texts)`` of the texts inside a picture box that are dimensions (a length, a pair of lengths, an area): the evidence of a
    room's size where no label is drawn."""
    if not (t.file and t.box):
        return [], []
    ids, areas = [], []
    for x in cx.src.texts_in(t.file, t.box, limit=60):
        s = x["text"]
        m = AREA_TEXT_RE.search(s)
        if m:
            areas.append(float(m.group(1).replace(",", ".")))
            ids.append(x["id"])
        elif re.fullmatch(r"\s*\d+(?:[.,]\d+)?(?:\s*[xX*]\s*\d+(?:[.,]\d+)?)?\s*(?:m|cm|mm)?\s*", s):
            ids.append(x["id"])
    return ids, areas


def face_note(info: Optional[dict]) -> str:
    """Round R7 (cause 1): what the face closer did to the lines, in words (``"; 2 duplicate drawn lines recorded once, 1 hair bridge"``), empty when
    it did nothing."""
    dups = sum(len(d.get("duplicates") or []) for d in (info or {}).get("duplicates") or [])
    hair = int((info or {}).get("hair_bridges") or 0)
    jogs = (info or {}).get("jog_bridges") or []
    gaps_ = (info or {}).get("gap_bridges") or []
    only = (info or {}).get("built_walls_only")
    if not (dups or hair or jogs or gaps_ or only):
        return ""
    return "; " + ", ".join(x for x in (f"{dups} duplicate drawn line(s) recorded once with the line they repeat" if dups else "",
                                        f"{len(gaps_)} gap(s) of {', '.join(format(g['length_m'], 'g') for g in gaps_[:4])} m between two free wall ends bridged in the face only (the drawn ends are kept)" if gaps_ else "",
                                        str(only) if only else "",
                                        f"{hair} line end(s) within {(info or {}).get('snap_m', 0):g} m of the next line joined" if hair else "",
                                        f"{len(jogs)} jog bridge(s) of {', '.join(format(j['length_m'], 'g') for j in jogs[:4])} m close the face (a free end joined to the nearest line)" if jogs else "") if x)


def strip_strokes(cx: Ctx, t: Thing, at, any_layer: bool = False) -> list:
    """The drawn lines near a box that close a strip of the facade (round R7, cause 3): every LINE, LWPOLYLINE or POLYLINE of the box's file within
    ``strip_reach_m`` of its centre, on a layer that is a wall, railing, outline or unknown building layer and no dimension, hatch, text, door, window, furniture or site layer (``agent_build.strip_layer_ok``), one
    stroke per straight segment (``{"id": <entity id>, "pts", "layer"}``, building metres)."""
    from shapely.geometry import LineString, Point

    from wenart.ingest import agent_build as AB
    from wenart.levels import outdoor as OUT

    src, p = cx.src, cx.p
    if not (t.file and t.box and t.level):
        return []
    pad = float(p["strip_reach_m"]) / (t.mpu or 1.0)
    box = (t.box[0] - pad, t.box[1] - pad, t.box[2] + pad, t.box[3] + pad)
    pt = Point(at[0], at[1])
    out = []
    for e in src.entities_in(t.file, box):
        layer = str(getattr(e.dxf, "layer", "") or "")
        if not (AB.strip_layer_ok(layer) or (any_layer and not OUT.layer_annotation(layer) and not OUT.layer_object(layer))):
            continue
        handle = str(getattr(e.dxf, "handle", "") or "")
        for a, b in src.segments_of(e, t.level):
            if LineString([a, b]).distance(pt) <= p["strip_reach_m"]:
                out.append({"id": f"{e.dxftype()}:{handle}", "pts": [tuple(a), tuple(b)], "layer": layer})
    return out


def v_room_add_box(cx: Ctx, rec: dict, t: Thing):
    """Round R3 (item 5): ``room_add`` with ``{"type": <room type>}`` points at a picture box in a face that draws no label. Code takes the
    place of the box, refuses it when a drawn text of the box names a room (point at that text instead), closes the face of the level's
    built walls AND the walls the drawing shows that the reading did not build (``agent_build.drawn_wall_lines``) round the box's centre,
    checks its area against the type's range (``labels.AREA_RANGES``) and against an area text drawn in the box (``room_area_text_tol``), and
    that it overlaps no room. The name is the type's role name, marked inferred (``label_inferred``); the dimension texts of the box are the
    evidence. Applied: ``agent_build.add_room``."""
    from shapely.geometry import Point, Polygon

    from wenart.ingest import agent_build as AB
    from wenart.ingest import room_names as RNM
    from wenart.ingest.generic import labels as LB

    p, src = cx.p, cx.src
    ref = rec["points_at"][0]
    rtype = rec["answer"]["type"]
    effect = {"op": "room_add", "target": ref, "level": t.level, "type": rtype, "by_type": True, "label_inferred": True}
    checks = [chk("box_has_a_place", bool(t.level and t.bpoints), t.level)]
    if not (t.level and t.bpoints):
        return REJECTED, f"{ref} has no place in the building frame", checks, effect, True
    at = [(min(q[0] for q in t.bpoints) + max(q[0] for q in t.bpoints)) / 2.0, (min(q[1] for q in t.bpoints) + max(q[1] for q in t.bpoints)) / 2.0]
    effect["at"] = [r3(at[0]), r3(at[1])]
    named = [x for x in src.texts_in(t.file, t.box, limit=60) if room_name_of(x["text"])] if t.file and t.box else []
    checks.append(chk("box_holds_no_room_label", not named, [x["id"] for x in named]))
    if named:
        return REJECTED, (f"{ref} holds the label {named[0]['text']!r} ({named[0]['id']}): point at that text (area_range) instead of naming "
                          f"the room by type"), checks, effect, True
    for r in src.rooms.values():
        if r.get("level_id") == t.level and len(r.get("polygon") or []) >= 3 and not made_by_a_decision(r):
            g = Polygon(r["polygon"])
            if g.is_valid and g.contains(Point(at[0], at[1])):
                checks.append(chk("no_room_covers_it", False, r["id"]))
                return INFERRED, f"{r['id']} ({r.get('label')}) covers {ref} already: nothing to add", checks, effect, False
    lo, hi = (p["room_shop_m2"] if rtype in SC.COMMERCIAL_ROOM_TYPES else (LB.AREA_RANGES.get(rtype) or (p["room_small_m2"][0], p["room_large_m2"][1]))[:2])
    drawn = AB.drawn_wall_lines(src.decisions(t.level))
    face_info: dict = {}
    ring, area, why = AB.room_face(src.building, t.level, at, lo, hi, p, drawn, mpu=t.mpu, info=face_info)
    strip: dict = {}
    if ring is None and rtype in AB.OUTDOOR_ROOM_TYPES:
        # round R7 (cause 3): the box is the label place; an open strip of the facade that the drawing closes with its own lines is a closed face
        slo, shi = (p["strip_area_m2"].get(rtype) or (lo, hi))[:2]               # the strip has its own named range: the indoor one is no bound on it
        ring, area, why2 = AB.strip_face(src.building, t.level, at, slo, shi, p, strip_strokes(cx, t, at), info=strip)
        if ring is None:
            # round S15: no closed face of the drawn lines and the facade: the rectangle the drawing draws round the box (four sides drawn
            # on any layer that is no annotation, the printed area of the box within the tolerance), the facade the building's outline
            _ids, _areas = drawn_dimension_texts(cx, t)
            strip = {}
            ring, area, why3 = AB.rectangle_face(src.building, t.level, at, _areas[0] if _areas else None, rtype,
                                                 strip_strokes(cx, t, at, any_layer=True), info=strip, p=p)
            if ring is not None:
                why2 = None
            else:
                why2 = f"{why2}; {why3}"
        if ring is None:
            why = f"{why}; {why2}"
        else:
            why = None
            lo, hi = slo, shi
            effect["strip"] = strip
    checks.append(chk("closed_face_in_range", ring is not None, area, [lo, hi], why or (f"the drawn lines and the facade of {t.level}" if strip
                                                                                        else f"built walls and {len(drawn)} drawn wall lines")))
    if ring is None:
        return REJECTED, f"{ref}: {why}", checks, effect, True
    ids, areas = drawn_dimension_texts(cx, t)
    if areas:
        tol = p["room_area_text_tol"]
        ok = any(abs(area - a) <= tol * a for a in areas)
        checks.append(chk("face_matches_the_area_text", ok, r3(area), areas, f"within {tol:.0%}"))
        if not ok:
            return REJECTED, f"the face round {ref} is {area:.1f} m2, the area text in the box says {areas[0]:g} m2 (within {tol:.0%} wanted)", \
                checks, effect, True
    g = Polygon(ring)
    over = [r["id"] for r in src.rooms.values() if r.get("level_id") == t.level and len(r.get("polygon") or []) >= 3 and not made_by_a_decision(r)
            and Polygon(r["polygon"]).is_valid and g.intersection(Polygon(r["polygon"])).area > p["room_overlap_max"] * g.area]
    checks.append(chk("overlaps_no_room", not over, over, p["room_overlap_max"]))
    if over:
        return REJECTED, f"the face round {ref} overlaps {over[0]}", checks, effect, True
    lang = "en" if any(re.sub(r"\W", "", str(r.get("label") or "").lower()) == "room" for r in src.rooms.values() if r.get("level_id") == t.level) else "tr"
    size = "small" if area <= p["room_small_m2"][1] else ("medium" if area <= p["room_medium_m2"][1] else "large")
    effect.update(label=RNM.ROLE_NAMES[lang].get(rtype, RNM.ROLE_NAMES[lang]["unknown"]), size=size, area_m2=area, polygon=ring,
                  area_limits=[lo, hi], evidence_texts=ids[:6], drawn_wall_lines=len(drawn), face=face_info)
    if strip:
        return INFERRED, (f"{ref}: no label is drawn; {len(strip['strokes'])} drawn line(s) and the facade wall of {t.level} close an open strip of "
                          f"{area:.1f} m2 round the box ({rtype}: {lo:.0f} to {hi:.0f} m2, {strip['facade_m']} m along the facade)"
                          + (f"; the rectangle the drawing draws, four sides drawn on any non-annotation layer (round S15: {strip['reason']})"
                             if strip.get("rectangle") else "")
                          + (f"; dimension texts in the box: {', '.join(ids[:3])}" if ids else "") + "; the name is inferred"), checks, effect, True
    return INFERRED, (f"{ref}: no label is drawn; the built walls of {t.level}" + (f" and {len(drawn)} drawn wall lines" if drawn else "")
                      + f" close a face of {area:.1f} m2 round it ({rtype}: {lo:.0f} to {hi:.0f} m2)"
                      + (f"; dimension texts in the box: {', '.join(ids[:3])}" if ids else "") + "; the name is inferred" + face_note(face_info)), checks, effect, True


def v_room_add(cx: Ctx, rec: dict):
    """Round R2 (item 6): ``room_add`` points at the text that names a room no room of the reading covers. Code takes the label from the text,
    finds the closed face of the level's walls round it (``agent_build.room_face``), checks its area against the named size
    (``room_small_m2`` ... ``room_large_m2``) and that it overlaps no room of the level by more than ``room_overlap_max``. Applied:
    ``agent_build.add_room``."""
    from shapely.geometry import Point, Polygon

    from wenart.ingest import agent_build as AB

    p = cx.p
    ref = rec["points_at"][0]
    if "type" in rec["answer"]:
        return v_room_add_box(cx, rec, cx.thing(ref, "image_box"))
    size = rec["answer"]["area_range"]
    t = cx.thing(ref, "text")
    at = t.bcentre()
    label = (t.text or "").strip()
    effect = {"op": "room_add", "target": ref, "level": t.level, "label": label, "size": size, "at": [r3(at[0]), r3(at[1])] if at else None}
    checks = [chk("text_has_a_place", bool(t.level and at), t.level)]
    if not (t.level and at):
        return REJECTED, f"{ref} has no place in the building frame", checks, effect, True
    nm = room_name_of(label)                   # round R3 (item 5): '<letters> <area>' labels and every text layer count
    checks.append(chk("text_names_a_room", nm is not None, label, None, f"layer {(t.data or {}).get('layer')}" if (t.data or {}).get("layer") else ""))
    if nm is None:
        return REJECTED, f"{ref} ({label!r}) is no room name", checks, effect, True
    label = nm[0]
    effect["label"] = label
    if nm[1] is not None:
        effect["area_text_m2"] = nm[1]
    for r in cx.src.rooms.values():
        if r.get("level_id") == t.level and len(r.get("polygon") or []) >= 3 and not made_by_a_decision(r):
            g = Polygon(r["polygon"])
            if g.is_valid and g.contains(Point(at[0], at[1])):
                checks.append(chk("no_room_covers_it", False, r["id"]))
                return INFERRED, f"{r['id']} ({r.get('label')}) covers {ref} already: nothing to add", checks, effect, False
    lo, hi = p[f"room_{size}_m2"]
    drawn = AB.drawn_wall_lines(cx.src.decisions(t.level))             # round R4 (cause 3): the text variant counts the drawn wall lines like the box variant
    face_info: dict = {}
    ring, area, why = AB.room_face(cx.src.building, t.level, at, lo, hi, p, drawn, mpu=t.mpu, info=face_info)
    checks.append(chk("closed_face_in_range", ring is not None, area, [lo, hi], why or (f"built walls and {len(drawn)} drawn wall lines" if drawn else "")))
    if ring is None:
        return REJECTED, f"{ref}: {why}", checks, effect, True
    g = Polygon(ring)
    over = [r["id"] for r in cx.src.rooms.values() if r.get("level_id") == t.level and len(r.get("polygon") or []) >= 3 and not made_by_a_decision(r)
            and Polygon(r["polygon"]).is_valid and g.intersection(Polygon(r["polygon"])).area > p["room_overlap_max"] * g.area]
    checks.append(chk("overlaps_no_room", not over, over, p["room_overlap_max"]))
    if over:
        return REJECTED, f"the face round {ref} overlaps {over[0]}", checks, effect, True
    if nm[1] is not None:                       # the label carries its own area: the face must be that room
        tol = p["room_area_text_tol"]
        ok = abs(area - nm[1]) <= tol * nm[1]
        checks.append(chk("face_matches_the_area_text", ok, r3(area), nm[1], f"within {tol:.0%}"))
        if not ok:
            return REJECTED, f"the face round {ref} is {area:.1f} m2, its label says {nm[1]:g} m2 (within {tol:.0%} wanted)", checks, effect, True
    effect.update(area_m2=area, polygon=ring, face=face_info)
    return INFERRED, f"{ref} ({label!r}): the walls of {t.level} close a face of {area:.1f} m2 round it ({size}: {lo:.0f} to {hi:.0f} m2), no room covers it" \
        + face_note(face_info), checks, effect, True


def tag_heights_m() -> tuple:
    """``(door_min, window_max)`` in metres: a drawn size tag at least ``core.DOOR_TAG_MIN_H_CM`` high is a door's, one under
    ``core.DOOR_TAG_LOW_H_CM`` a window's or a vent's: the ingest's own numbers, read from it (review of 10 Dec 2026, pass 2)."""
    from wenart.ingest.generic import core as GC

    return GC.DOOR_TAG_MIN_H_CM / 100.0, GC.DOOR_TAG_LOW_H_CM / 100.0


def tag_kind(tag: dict, opening: dict, p: Optional[dict] = None) -> Optional[str]:
    """The kind a drawn size tag speaks of: ``door`` at the ingest's door tag height or higher, ``window`` under its lower bound, else None
    (a height between the two says neither). The height is the tag's own, else the opening's."""
    door_min, window_max = tag_heights_m()
    h = float(tag.get("h") or opening.get("height") or 0)
    if h >= door_min:
        return "door"
    return "window" if 0 < h < window_max else None


def v_opening_merge(cx: Ctx, rec: dict):
    """Round R3 (item 5): ``opening_add`` with the ids of TWO openings: two leaves side by side in one wall that the drawing tags as one door
    (100/220 and 50/220: one 1.5 m double door). Code checks that both are openings of one level, one wall and the answered type, that the gap
    between them is at most ``opening_merge_gap_m``, that each carries a drawn size tag and that the tags sum to a width inside
    ``opening_merge_width_m``, and that the heights agree. Applied (``agent_build.merge_openings``): one opening of that type and width."""
    p, src = cx.p, cx.src
    ids = list(dict.fromkeys(rec["points_at"]))
    want = rec["answer"]["type"]
    effect = {"op": "opening_merge", "target": ids[0], "targets": ids, "type": want}
    checks = [chk("two_openings", len(ids) == 2, ids)]
    if len(ids) != 2:
        return REJECTED, "a merge points at two different openings", checks, effect, True
    a, b = cx.thing(ids[0], "opening"), cx.thing(ids[1], "opening")
    da, db = a.data, b.data
    effect["level"] = a.level
    same = a.level == b.level and da.get("wall_id") and da.get("wall_id") == db.get("wall_id")
    checks.append(chk("one_wall", bool(same), [da.get("wall_id"), db.get("wall_id")]))
    if not same:
        return REJECTED, f"{ids[0]} stands in {da.get('wall_id')} and {ids[1]} in {db.get('wall_id')}: two openings in one wall are merged", checks, effect, True
    wall = src.walls.get(da["wall_id"]) or {}
    if not (wall.get("start") and wall.get("end")):
        return REJECTED, f"{da['wall_id']} is no wall of this reading", checks, effect, True
    (x0, y0), (x1, y1) = wall["start"], wall["end"]
    ln = math.hypot(x1 - x0, y1 - y0)

    def along(o):
        return ((o["center"][0] - x0) * (x1 - x0) + (o["center"][1] - y0) * (y1 - y0)) / ln

    wa, wb = float(da.get("width") or 0), float(db.get("width") or 0)
    gap = abs(along(da) - along(db)) - (wa + wb) / 2.0
    checks.append(chk("side_by_side", -p["opening_merge_gap_m"] <= gap <= p["opening_merge_gap_m"], r3(gap), p["opening_merge_gap_m"],
                      "the gap between the two (negative: they overlap)"))
    if not -p["opening_merge_gap_m"] <= gap <= p["opening_merge_gap_m"]:
        return REJECTED, f"{ids[0]} and {ids[1]} are {gap:.2f} m apart (at most {p['opening_merge_gap_m']:.2f} m): not side by side", checks, effect, True
    tags = [(o.get("size_tag") or {}) for o in (da, db)]
    have = all(isinstance(t_.get("w"), (int, float)) and t_.get("w") for t_ in tags)
    checks.append(chk("both_have_a_drawn_size_tag", have, [t_.get("text") for t_ in tags]))
    if not have:
        return REJECTED, f"{ids[0]} or {ids[1]} carries no drawn size tag: two built widths are no drawn width", checks, effect, True
    # review of 10 Dec 2026 (M2): the type is the DRAWN tags' kind (a size tag as high as a door is a door's, one lower than ``core.DOOR_TAG_LOW_H_CM``
    # a window's), not what the two openings were typed as: a leaf the reading made a window beside a door leaf, both tagged 50/220, is one door
    kinds = [tag_kind(t_, o, p) for t_, o in zip(tags, (da, db))]
    checks.append(chk("tags_are_of_the_answered_type", kinds == [want, want], kinds, want,
                      f"{tags[0].get('text')}, {tags[1].get('text')}; the openings are typed {da.get('type')} and {db.get('type')}"))
    if kinds != [want, want]:
        return REJECTED, (f"the drawn size tags {tags[0].get('text')} and {tags[1].get('text')} are of {kinds[0] or 'no kind'} and "
                          f"{kinds[1] or 'no kind'} (a tag as high as {tag_heights_m()[0]:.1f} m is a door's, one under "
                          f"{tag_heights_m()[1]:.1f} m a window's): the merge is of {want}s only"), checks, effect, True
    effect["was_types"] = [da.get("type"), db.get("type")]
    total = float(tags[0]["w"]) + float(tags[1]["w"])
    lo, hi = p["opening_merge_width_m"]
    checks.append(chk("tags_sum_to_one_opening", lo <= total <= hi, r3(total), [lo, hi], f"{tags[0].get('text')} + {tags[1].get('text')}"))
    if not lo <= total <= hi:
        return REJECTED, f"the size tags {tags[0].get('text')} and {tags[1].get('text')} sum to {total:.2f} m, no double {want} ({lo:.1f} to {hi:.1f} m)", \
            checks, effect, True
    ha, hb = float(tags[0].get("h") or da.get("height") or 0), float(tags[1].get("h") or db.get("height") or 0)
    checks.append(chk("heights_agree", not (ha and hb) or abs(ha - hb) <= 0.1, [ha, hb], 0.1))
    if ha and hb and abs(ha - hb) > 0.1:
        return REJECTED, f"the tags give heights of {ha:.2f} and {hb:.2f} m: two openings of different heights are no one door", checks, effect, True
    effect.update(width=r3(total), height=r3(max(ha, hb)) or None, tags=[t_.get("text") for t_ in tags], was=[wa, wb], wall=da["wall_id"],
                  place=_place(a, "center"))
    return FROM_DOCUMENTS, (f"{ids[0]} and {ids[1]} stand side by side in {da['wall_id']} ({gap:+.2f} m apart) and their drawn size tags "
                            f"{tags[0].get('text')} + {tags[1].get('text')} are one {want} of {total:.2f} m"), checks, effect, True


def v_opening_add_frame(cx: Ctx, rec: dict, t: Thing):
    """Round R7 (cause 2): ``opening_add`` on a drawn door or window line (a line set on a door or window frame layer, ``is_frame_layer``): a size tag that
    stands within ``frame_tag_reach_m`` of the line and has no opening of the reading at its place is the opening of that line (real13: the tag 120/150 stood
    0.05 m from the window line, no opening was cut). Code finds the built wall that hosts the line (parallel, within the wall's half thickness plus
    ``opening_wall_reach_m``), reads every size tag beside the wall (``glazed_openings``: type, width, height from the tag, the place projected on the wall),
    keeps those near the line and of the answered type, and leaves out those an opening stands at. No wall, no tag, a tag of the other type: rejected with the
    measurement. ``inferred`` always (the tag is the evidence). Applied: ``agent_build.add_opening`` cuts them (``effect.openings``)."""
    from wenart.ingest import agent_build as AB

    p, src = cx.p, cx.src
    ref = rec["points_at"][0]
    want = rec["answer"]["type"]
    lid = t.level
    layer = layer_of(cx, t)
    pts = [tuple(q) for q in t.bpoints or []]
    effect = {"op": "opening_add", "target": ref, "level": lid, "type": want}
    checks = [chk("on_a_door_or_window_layer", AB.is_frame_layer(layer), layer, None, "the line is a drawn door or window line")]
    if not (lid and len(pts) >= 2):
        return REJECTED, f"{ref} has no line in the building frame", checks, effect, True
    if not AB.is_frame_layer(layer):
        return REJECTED, f"{ref} lies on the layer {layer or '?'}, not a door or window layer: point at the gap or the symbol of the opening instead", checks, effect, True
    from shapely.geometry import LineString, Point

    frame = LineString([pts[0], pts[-1]])
    effect["frame_line"] = [[round(q[0], 4), round(q[1], 4)] for q in (pts[0], pts[-1])]
    best = None
    for w in src.reading.of_level("walls", lid):
        if not (w.get("start") and w.get("end")):
            continue
        wg = LineString([tuple(w["start"][:2]), tuple(w["end"][:2])])
        if wg.length <= 0:
            continue
        d = abs(math.atan2(wg.coords[-1][1] - wg.coords[0][1], wg.coords[-1][0] - wg.coords[0][0]) - math.atan2(frame.coords[-1][1] - frame.coords[0][1], frame.coords[-1][0] - frame.coords[0][0])) % math.pi
        if math.degrees(min(d, math.pi - d)) > p["line_pair_angle_deg"]:
            continue
        dist = frame.distance(wg)
        if dist > float(w.get("thickness") or 0.0) / 2.0 + p["opening_wall_reach_m"]:
            continue
        key = (round(dist, 3), -wg.length)
        if best is None or key < best[0]:
            best = (key, w)
    checks.append(chk("a_built_wall_hosts_the_line", best is not None, best[1]["id"] if best else None, p["opening_wall_reach_m"]))
    if best is None:
        return REJECTED, (f"{ref}: no built wall of {lid} runs along the line within {p['opening_wall_reach_m']:.1f} m: nothing to cut the opening in "
                          f"(build the wall first: line_role wall or glazed_wall)"), checks, effect, True
    host = best[1]
    host_line = [list(host["start"][:2]), list(host["end"][:2])]
    tags, _ = glazed_tags(cx, t, host_line)
    near = {g["id"] for g in tags if frame.distance(Point(g["at"])) <= p["frame_tag_reach_m"]}
    ops, notes = glazed_openings(cx, t, host_line, lid)
    standing = [n for n in notes if "stands there already" in n]
    ops = [o for o in ops if o["tag_id"] in near]
    checks.append(chk("a_size_tag_beside_the_line_has_no_opening", bool(ops), [o["tag"] for o in ops], p["frame_tag_reach_m"],
                      "; ".join(notes[:3]) or "a size tag within frame_tag_reach_m of the line with no opening at its place"))
    effect.update(wall=host["id"])
    AB.made_wall_record(host, effect)                   # round R7 x R10 (merge): a host a decision made is found again by its maker (``agent_build.host_wall_id``)
    if not ops:
        if standing and near:
            return INFERRED, f"{ref}: an opening of the reading stands at every size tag beside the line already: nothing to add", checks, effect, False
        return REJECTED, (f"{ref}: no size tag within {p['frame_tag_reach_m']:.2f} m of the line is without an opening" + (f" ({'; '.join(notes[:3])})" if notes else "")
                          + ": nothing to cut"), checks, effect, True
    wrong = [o for o in ops if o["type"] != want]
    checks.append(chk("the_tag_says_the_answered_type", not wrong, [f"{o['tag']}: {o['type']}" for o in wrong]))
    if wrong:
        return REJECTED, f"{ref}: the tag {wrong[0]['tag']} says a {wrong[0]['type']}, the answer is {want}", checks, effect, True
    effect.update(place=ops[0]["place"], width=ops[0]["width"], openings=ops)
    names = ", ".join(f"{o['tag']} ({o['type']} {o['width']:.2f} x {o['height']:.2f} m)" for o in ops[:6])
    return INFERRED, (f"{ref} is a drawn {want} line (layer {layer}) in {host['id']}; the size tag(s) beside it have no opening: {names}; the opening(s) are "
                      f"inferred, the tag is the evidence"), checks, effect, True


def v_opening_add(cx: Ctx, rec: dict):
    """Round R2 (item 6): ``opening_add`` points at a gap decision (``gp_...``) or a pixel box on a gap or its door or window symbol, and says
    ``door`` or ``window``. Code needs a gap decision in the box (within ``opening_box_reach_m``) or the gap itself: none, and no opening
    built in the box, is a rejection (nothing is there to cut). The gap's own drawn evidence (swing arcs, leaves, glass lines, names) must not
    contradict the type. Applied: ``agent_build.add_opening`` (the nearest wall within ``opening_wall_reach_m``)."""
    p, src = cx.p, cx.src
    if len(rec["points_at"]) == 2:
        return v_opening_merge(cx, rec)
    ref = rec["points_at"][0]
    want = rec["answer"]["type"]
    t = cx.thing(ref, "gap", "image_box", "line_set")
    if t.kind == "line_set":
        return v_opening_add_frame(cx, rec, t)
    effect = {"op": "opening_add", "target": ref, "level": t.level, "type": want}
    checks = []
    gaps = []
    if t.kind == "gap":
        gaps = [t.data]
    elif t.level and t.bpoints:
        r = p["opening_box_reach_m"]
        lo = (min(q[0] for q in t.bpoints) - r, min(q[1] for q in t.bpoints) - r)
        hi = (max(q[0] for q in t.bpoints) + r, max(q[1] for q in t.bpoints) + r)
        gaps = [g for g in src.gap_decisions(t.level) if g.get("place") and lo[0] <= g["place"][0] <= hi[0] and lo[1] <= g["place"][1] <= hi[1]]
    built = [x["id"] for x in src.things_in(t, p["opening_box_reach_m"]) if x["kind"] == "opening" and not made_by_a_decision(src.openings.get(x["id"]))] \
        if t.kind == "image_box" else []
    checks.append(chk("a_gap_or_symbol_is_there", bool(gaps or built), [g["id"] for g in gaps] or built))
    if not gaps and not built:
        return REJECTED, f"{ref}: no gap decision and no opening of the reading lies in the box: no gap or symbol to cut a {want} at", checks, effect, True
    if built and not gaps:
        effect.update(place=_place(cx.thing(built[0]), "center"))
        return INFERRED, f"{built[0]} stands in the box already: the opening exists", checks, effect, False
    g = gaps[0]
    rec_g = gap_record(cx, g["id"]) or {}
    f = rec_g.get("features") or {}
    door_ev = bool(f.get("arcs_swing") or f.get("arcs_door_like") or f.get("named_door") or f.get("open_leaves") or f.get("sliding_leaves"))
    win_ev = bool(f.get("named_window") or f.get("glass_lines") or f.get("role_window"))
    effect.update(place=[r3(g["place"][0]), r3(g["place"][1])], gap=g["id"], width=r3(g.get("width")), was=g.get("final_answer"))
    checks += [chk("door_evidence", True, door_ev), chk("window_evidence", True, win_ev)]
    if want == "door" and win_ev and not door_ev:
        return REJECTED, f"{g['id']} has window evidence and no door evidence", checks, effect, True
    if want == "window" and door_ev and not win_ev:
        return REJECTED, f"{g['id']} has door evidence and no window evidence", checks, effect, True
    ok = (want == "door" and door_ev) or (want == "window" and win_ev)
    return (FROM_DOCUMENTS if ok else INFERRED), f"{g['id']} (draft: {g.get('final_answer')}): " + ("the drawn evidence agrees" if ok else "no evidence either way"), \
        checks, effect, True


def finding_of(cx: Ctx, fid: str) -> Optional[tuple]:
    """``(source, row)`` of a finding of the packet, else None. A finding is named by its packet id (the self-check's ``sc<nnn>``, the loop's
    ``lf_<nnn>``) or by the id of the question that asks about it (``q<nnn>``, a ``self_check`` or ``loop_finding`` question); round R3
    (item 2): the loop's own id holds ``/``, ``#`` and ``|`` and is never written by the reader, code maps the packet id to it (``row["loop_id"]``)."""
    q = cx.questions.get(fid)
    if q is not None:
        name = q.get("finding") or q.get("loop_id")             # a packet made before round R3 has the loop's own id only
        if q.get("kind") not in ("self_check", "loop_finding") or not name:
            raise Reject(f"{fid} is a {q.get('kind')} question, not a finding (the question of a finding is a self_check or loop_finding one)")
        fid = name
    for r in (cx.draft.get("self_check") or {}).get("findings") or []:
        if r.get("id") == fid:
            return "self_check", r
    for r in (cx.draft.get("loop_findings") or {}).get("rows") or []:
        if r.get("id") == fid or (r.get("loop_id") and r.get("loop_id") == fid):
            return "loop", r
    return None


def finding_print(source: str, row: dict) -> dict:
    """What identifies a finding across readings (the self-check's ``sc`` ids follow the sort order, they are not stable): its check,
    level, message and place; ``reading_check`` matches the same on the new reading (``agent_verdicts``)."""
    from wenart import reading_check as RCK

    out = {"source": source, "id": row.get("loop_id") or row.get("id"), "check": row.get("check"), "level": row.get("level"),
           "message": RCK.unnumbered_message(row.get("message") or row.get("description"), row.get("place")),
           "element_ids": list(row.get("element_ids") or [])[:12], "place": row.get("place")}
    if row.get("loop_id"):
        out["packet_id"] = row.get("id")
    return out


def v_finding_verdict(cx: Ctx, rec: dict):
    """Round R2 (item 5): ``finding_verdict`` says a finding of the self-check or the loop is ``false`` (the reading holds what the
    finding says is missing, or the drawing says otherwise) or ``by_design`` (a rule of the reader decided it). The EVIDENCE is
    ``points_at``: ids of drawn or read things. Code checks that every id resolves, that enough of them FIT the claim (they are one of
    the finding's own element ids, or lie within ``finding_evidence_reach_m`` of its place on its level; ``finding_evidence_min``,
    ``finding_critical_evidence_min`` for a critical one) and that a pixel box holds drawn things. A verdict without evidence never
    gets here (the format needs one id); one whose evidence does not fit is rejected. Applied: the finding's status becomes
    ``refuted_by_agent`` (``reading_check``, ``loop``), with the evidence ids and the reason."""
    p = cx.p
    a = rec["answer"]
    asked, verdict, because = a["finding"], a["verdict"], a["because"]
    got = finding_of(cx, asked)
    points = list(dict.fromkeys(rec["points_at"]))                # pass 2 (S1): one id twice is one piece of evidence
    if got is None:
        raise Reject(f"{asked} is no finding of this packet (self-check {len((cx.draft.get('self_check') or {}).get('findings') or [])}, "
                     f"loop {len((cx.draft.get('loop_findings') or {}).get('rows') or [])}; name it by its sc or lf_ id, or by its question id)")
    source, row = got
    fid = row.get("id") or asked                                   # the packet's id, whichever way the reader named it
    effect = {"op": "finding_verdict", "target": fid, "finding": fid, "verdict": verdict, "because": because, "evidence": points}
    if asked != fid:
        effect["asked_as"] = asked
    if row.get("loop_id"):
        effect["loop_id"] = row["loop_id"]
    effect.update(source=source, level=row.get("level"), fingerprint=finding_print(source, row))
    checks = [chk("finding_exists", True, fid, None, source)]
    status = row.get("status") or "open"
    if status == "refuted_by_agent":
        # review pass 2, C8-2: the stored status is the mark an earlier verdict left, not evidence. A verdict on it (the reader's, or a standing
        # one) is measured by its fit rule against this packet as on an open finding: one that no longer fits is rejected (a refutation accepted
        # under a rule that was narrowed or withdrawn must not be carried on for ever), one that fits keeps it refuted (``changes_draft``)
        checks.append(chk("stored_refutation_is_no_evidence", True, status, None, str(row.get("status_reason") or "")[:120]))
        effect["was_refuted_by_agent"] = True
    elif status != "open":
        return INFERRED, f"{fid} is {status} already ({row.get('status_reason') or 'no reason kept'}): nothing to change", checks, effect, False
    key = FT.rule_key(source, row, FIT_RULES)           # round R3 (item 3): the kind, or check:claim
    rule = FIT_RULES.get(str(key))
    if rule is fit_elevation_mark and row.get("section_floor_m") is None:
        rule = None                  # a finding that does not carry the section's value cannot be compared with a mark (review B2: no other RC9 claim has the rule)
    circular = FT.storey_height_circular(cx, row) if rule is FT.fit_storey_height else None
    if circular:
        rule = None                  # review pass 2 (smaller 4): the elevation IS the mark, so the mark cannot be evidence about the storey's height
    effect["fit_rule"] = key if rule else None
    checks.append(chk("a_fit_rule_exists", rule is not None, key, None, circular or ""))
    if rule is None:
        # review of 9 Dec 2026 (B4): a kind with no fit rule has nothing that says what is evidence against it: the verdict is
        # recorded, it refutes nothing
        return INFERRED, (f"{fid} is of kind {key}, which has no fit rule for evidence" + (f" here ({circular})" if circular else "")
                          + f": the verdict is recorded only, it refutes nothing (rules: {', '.join(sorted(FIT_RULES))})"), checks, effect, False
    ids = set(row.get("element_ids") or [])
    place = FT.point_of(row)
    waived = None
    if source == "loop" and key in FT.PLACE_WAIVER:
        # round R3 (item 3): a loop point the plan does not hold (the R2 ``place_check``, off_plan) has nothing near it: the finding's claim
        # is about a point off the drawing, so the evidence is the plan itself, a drawn thing of the level, wherever it lies
        waived = Q.place_check(cx.src, row, p)
        if not (waived and waived.get("state") == "off_plan"):
            waived = None
        else:
            effect["place_check"] = waived
            checks.append(chk("place_off_plan", True, waived.get("distance_m"), waived.get("reach_m"),
                              "questions.place_check" + (f" ({waived['basis']})" if waived.get("basis") else "")))
    fit, why = [], []
    for ref in points:
        t = cx.thing(ref)
        effect.setdefault("evidence_kinds", {})[ref] = t.kind
        c = t.bcentre()
        near = None
        if isinstance(place, (list, tuple)) and len(place) == 2:
            poly = t.data.get("polygon") if t.kind == "room" else None
            if poly and len(poly) >= 3:                # pass 2 (S3): a room is as near as its outline, not its centre
                from shapely.geometry import Point, Polygon

                g = Polygon(poly)
                near = float((g if g.is_valid else g.buffer(0)).distance(Point(float(place[0]), float(place[1]))))
            elif c is not None:
                near = math.hypot(c[0] - float(place[0]), c[1] - float(place[1]))
        here = FT.level_ok(row, key, t)
        located = place is None     # a finding of a whole level: the level is its place
        own = key in FT.SELF_MEASURED       # review of 10 Dec 2026 (B1): the rule measures it, the finding's own element is no shortcut
        if not ((ref in ids and not own) or (here and (own or waived is not None or (located and not ids)
                                                         or (near is not None and near <= FT.size_reach(p, p["finding_evidence_reach_m"], FT.thing_diag(t)))))):
            why.append(f"{ref} is " + (f"{near:.1f} m from the finding" if near is not None else "not at the finding")
                       + ("" if here else f" and on {t.level}, not {FT.evidence_level(row, key)}"))
            continue
        bad = run_rule(rule, cx, row, t)         # review of 10 Dec 2026: off the plan only the REACH test is waived (``questions.place_check`` measured it); the evidence must still be the thing
        (why if bad else fit).append(f"{ref}: {bad}" if bad else ref)
    need = p["finding_critical_evidence_min"] if row.get("severity") == "critical" else p["finding_evidence_min"]
    checks.append(chk("evidence_fits_the_finding", len(fit) >= need, fit, need,
                      f"the fit rule of {key}, and within {p['finding_evidence_reach_m']:.1f} m of the finding's place or one of its element ids"))
    if len(fit) < need:
        head = ""
        if key in FT.ROUTE_COMPLETION and any(FT._twin_of_thing(cx, row, cx.thing(r)) is not None for r in points):             # the evidence IS the room and it needs a window: review of R8 (finding 2, P2-3): no rule explains the missing window: the completion stage left it; said FIRST
            effect["route"] = "completion"
            head = f"[route: {effect['route']}: no window drawn or inferred; the completion stage missed it] "
        return REJECTED, (head + f"{len(fit)} of the evidence ids fit {fid} ({key}; it needs {need}"
                          + (", it is critical" if row.get("severity") == "critical" else "") + "): " + "; ".join(why[:3])), checks, effect, True
    drawn = any(effect["evidence_kinds"].get(r) in ("text", "entity", "level_mark", "opening") for r in fit)
    waiver = FT.waiver_of(rule, cx, row, [cx.thing(r) for r in fit])     # round R8 (cause 1): the plan's convention, not a drawn thing, explains the finding
    if waiver:
        effect["waived"] = waiver
        effect["because"] = f"{because} [waived: {waiver['reason']}]"      # the status reason of the finding says it is a waiver
        drawn = False
    msg = f"{fid} ({key}) is {verdict}: {len(fit)} evidence id(s) fit its rule ({', '.join(fit[:3])}); {because}"
    if waiver:
        msg += f" [waived: {waiver['reason']}]"
    if waived is not None:                                         # round R4 (cause 5): said, so the reader and the user can see the waiver
        msg += (f" [the finding's point lies {waived.get('distance_m')} m off the plan"
                + (f" ({waived['basis']})" if waived.get("basis") else "") + f", beyond {waived.get('reach_m')} m: the reach test is waived, the evidence still fits the rule]")
    return (FROM_DOCUMENTS if drawn else INFERRED), msg, checks, effect, True


# ---- the fit rules of finding_verdict (review of 9 Dec 2026, B4): per finding kind, what makes a thing evidence AGAINST it. A rule returns
# ---- None when the thing fits, else why not. A kind with no rule is recorded only. Names of rooms are matched by their words, never by
# ---- a project's spelling.
def _label_words(text) -> frozenset:
    from wenart.textfold import fold_ascii

    return frozenset(w for w in re.sub(r"[^a-z0-9]+", " ", fold_ascii(str(text or "")).lower()).split() if not re.search(r"\d", w) and w != "m")


def _finding_label(row: dict) -> Optional[str]:
    m = re.search(r"'([^']{1,60})'", str(row.get("description") or row.get("message") or ""))
    return m.group(1) if m else None


def _rooms_with_label(cx: Ctx, level, label: str) -> list:
    want = _label_words(label)
    return [rm for rm in cx.src.reading.of_level("rooms", level) if want and want in (_label_words(rm.get("label")), _label_words(rm.get("label_raw")))]


def _room_holding(rooms: list, t: Thing, reach: float):
    from shapely.geometry import Point, Polygon

    c = t.bcentre()
    if c is None:
        return None
    for rm in rooms:
        if len(rm.get("polygon") or []) >= 3:
            g = Polygon(rm["polygon"])
            g = g if g.is_valid else g.buffer(0)
            if g.distance(Point(c)) <= reach:
                return rm
    return None


def fit_room_label(cx: Ctx, row: dict, t: Thing) -> Optional[str]:
    """``room_missing``, ``plan_not_read``, ``mirror_twin_missing``: the evidence is a room or a drawn text that carries the label the
    finding names, on the finding's level, and the reading has a room of that label there that HOLDS the finding's place (or whose
    outline lies within ``finding_evidence_reach_m`` of it): the room itself, or the room that holds the text."""
    label = _finding_label(row)
    if not label:
        return "the finding names no room label"
    if t.kind not in ("room", "text") or _label_words(t.text) != _label_words(label):
        return f"it is a {t.kind}{' ' + repr(t.text) if t.text else ''}, not the label {label!r}"
    rooms = _rooms_with_label(cx, row.get("level"), label)
    if not rooms:
        return f"the reading has no room labelled {label!r} on {row.get('level')}"
    holder = next((rm for rm in rooms if rm.get("id") == t.id), None) if t.kind == "room" else _room_holding(rooms, t, 0.0)
    if holder is None or len(holder.get("polygon") or []) < 3:
        return f"no room labelled {label!r} holds it"
    place = row.get("place")
    if isinstance(place, (list, tuple)) and len(place) == 2:
        from shapely.geometry import Point, Polygon

        g = Polygon(holder["polygon"])
        d = float((g if g.is_valid else g.buffer(0)).distance(Point(float(place[0]), float(place[1]))))
        reach = FT.size_reach(cx.p, cx.p["finding_evidence_reach_m"], FT.thing_diag(t) if t.kind == "room" else FT.thing_diag(cx.thing(holder["id"])))   # round R8 (cause 2)
        if d > reach:
            return (f"the room {holder.get('id')} labelled {label!r} lies {d:.1f} m from the finding's place (it must hold it or lie within "
                    f"{reach:.1f} m, the room's size counted)")
    return None


def fit_landing_door(cx: Ctx, row: dict, t: Thing) -> Optional[str]:
    """``lift_door_into_flat``, ``stair_no_landing_door``: the evidence is an opening of the type door on the finding's level that
    belongs to a landing room (a room of ``finding_landing_room_types``: its outline within ``opening_wall_reach_m`` of the door)."""
    from shapely.geometry import Point, Polygon

    if t.kind != "opening" or str(t.data.get("type") or "") != "door":
        return f"it is a {t.kind}{' of type ' + str(t.data.get('type')) if t.kind == 'opening' else ''}, not a door"
    c = t.bcentre()
    types = set(cx.p["finding_landing_room_types"])
    for rm in cx.src.reading.of_level("rooms", row.get("level")):
        if rm.get("room_type") in types and len(rm.get("polygon") or []) >= 3 and c is not None \
                and Polygon(rm["polygon"]).buffer(0).distance(Point(c)) <= cx.p["opening_wall_reach_m"]:
            return None
    return f"no room of type {'/'.join(sorted(types))} has this door"


def fit_elevation_mark(cx: Ctx, row: dict, t: Thing) -> Optional[str]:
    """``RC9`` of a finding that carries a section value (the section's floor against the model's level, the section's storey mark
    against the model's level): the evidence is a floor mark of the finding's level whose ``z`` (the MODEL frame; never the printed
    value, which a relative zero or a ground datum puts off the model) gives the model's elevation within ``finding_mark_tol_m`` and lies
    nearer to it than the value the finding used (its own field ``section_floor_m``, in the same frame)."""
    if t.kind != "level_mark":
        return f"it is a {t.kind}, not a level mark"
    lv = cx.src.levels.get(row.get("level") or "") or {}
    gap = FT.mark_gap_m(cx, t.data, row.get("level"))
    if gap is None:
        return "it is no floor mark with a z in the model frame, or the level has no elevation"
    if gap > cx.p["finding_mark_tol_m"]:
        return f"the mark's z {float(t.data['z']):+.2f} m is {gap:.2f} m from the model's {float(lv['elevation']):+.2f} m"
    sec = row.get("section_floor_m")
    if sec is None:
        return "the finding carries no section value to compare the mark with"
    if abs(float(sec) - float(lv["elevation"])) <= gap:
        return f"the section's {float(sec):+.2f} m the finding used is not farther from the model than this mark"
    return None


def run_rule(rule, cx: Ctx, row: dict, t: Thing) -> Optional[str]:
    """A fit rule, or a tuple of them (the thing fits when one passes; else every reason)."""
    if not isinstance(rule, tuple):
        return rule(cx, row, t)
    reasons = []
    for r in rule:
        bad = r(cx, row, t)
        if bad is None:
            return None
        reasons.append(bad)
    return " | ".join(dict.fromkeys(reasons))


FIT_RULES = {"RC9": fit_elevation_mark}
FIT_RULES.update(FT.rules())            # round R3 (item 3): the rules of ``reading_agent.fit`` (the room, landing and elevation rules of round R2 stay here)


def v_question_answer(cx: Ctx, rec: dict):
    a = rec["answer"]
    q = cx.questions.get(a["question"])
    if q is None:
        raise Reject(f"{a['question']} is no question of this packet ({len(cx.questions)} questions)")
    inner = a["as"]
    if q.get("answer_kind") and inner not in ("keep", q["answer_kind"]):
        raise Reject(f"{q['id']} asks for a {q['answer_kind']}, not a {inner}")
    if inner == "keep":
        return INFERRED, f"the draft's answer to {q['id']} stands ({q.get('why', '')[:80]})", [chk("question_exists", True, q["id"])], \
            {"op": "keep", "question": q["id"]}, False
    sub = {"id": rec["id"], "kind": inner, "points_at": rec["points_at"], "answer": a["answer"]}
    verdict, msg, checks, effect, changes = DISPATCH[inner](cx, sub)
    effect = dict(effect, question=q["id"])
    return verdict, msg, [chk("question_exists", True, q["id"])] + checks, effect, changes


def v_standing_veto(cx: Ctx, rec: dict):
    """Round R4 (cause 8): the reader withdraws a decision of the published file. Code checks that the item is one of the packet's standing items
    and that the veto says why. The veto is taken on the reader's word HERE; it is safe only because the gate measures what the withdrawal does
    (review pass 2, smaller 2): the applied reading is compared with the published file's own reading BY IDENTITY, and a critical or a major
    self-check finding that the published state does not have (a stack that breaks, RC4 open again) makes the round fall. Its strength is that of
    the identity (review pass 3, smaller 3): findings are told apart by ``gate._fkey`` and counted per key by ``gate._diff``, so a new finding of a
    key the published state also has (five RC5 majors on one level) is not hidden by an old one."""
    sid = rec["points_at"][0]
    it = cx.standing.get(sid)
    if it is None:
        raise Reject(f"{sid} is no standing item of this packet ({len(cx.standing)} items: {', '.join(sorted(cx.standing)[:6])})")
    return INFERRED, (f"{sid} ({it['kind']}, {it['from']} of round {it['round']}) is withdrawn by the reader: {rec['answer']['because']}"), \
        [chk("standing_exists", True, sid)], {"op": "standing_veto", "target": it["from"], "standing": sid, "because": rec["answer"]["because"],
                                              "round": it["round"], "kind": it["kind"]}, True


# ------------------------------------------------------------------------------------------------------ elevation_feature (round S13)
def _site_area_params() -> tuple:
    """``(classes_min, texts_min)`` of the block-area table, the one named copy (``sheets.elevation_shape.params``)."""
    from wenart.sheets import elevation_shape as ES

    q = ES.params()
    return q["site_area_classes_min"], q["site_area_texts_min"]


def v_elevation_feature(cx: Ctx, rec: dict):
    """A line or band of a drawn elevation, measured against the drawing's own lines and level marks (``reading_agent.shape``). The reader names
    the feature (``schemas.ELEVATION_FEATURES``) and the level; code resolves the id (or the box) to the drawn thing and checks:

    storey_line  the line, read at the building's z through the view's datum, against the level's built floor: within ``elevation_line_tol_m``
                 it is that floor (from_documents); a level whose floor a drawing measured and that differs is a contradiction (rejected);
                 a level whose floor is only assumed takes the line (inferred, or from_documents when a level mark prints the height) and
                 pins the storey heights (``agent_reading.elevation_pitch``); the order of the storeys must hold against every measured level.
    ground_line  the ground line against the building (review S13 pass 1 R1): a drawn line stands at it, it is within ``elevation_ground_plinth_tol_m``
                 of the plinth top, no ground mark of the view contradicts it; from_documents only when a ground mark, a level mark that is
                 not the pointed text or a plan ground point stands at its height, else inferred; the effect carries the built plinth top.
    roof_line    the roof type of the reader against the rule reader's (a flat roof read as curved is rejected with the measurement).
    parapet, balcony, setback, band  the drawn item the rule reader measured (or the drawn lines in the box): recorded as a shape delta."""
    from wenart.reading_agent import shape as SH

    p, src = cx.p, cx.src
    ans = rec["answer"]
    feature, lid = ans["feature"], ans["level"]
    refs = rec["points_at"]
    try:
        loc = SH.locate(src, refs[0], p)
    except ResolveError as exc:
        raise Reject(str(exc)) from None
    view = loc["rec"]
    d, how = SH.datum(src, view)
    checks = [chk("view_read", True, view["id"], note=f"{view['class']} {view.get('side')}, body {view['body']['width_m']} m"),
              chk("datum", d is not None, d, note=how)]
    if loc["how"] == "id" and loc["feature"] != feature:
        checks.append(chk("item_is_the_feature", False, loc["feature"], feature))
        return REJECTED, f"{refs[0]} is a {loc['feature']} of {view['id']}, not a {feature}", checks, None, True
    second_mark = None
    if len(refs) > 1:                              # the second id: the level mark that prints the line's height (a storey line) or a second line of a band
        second_mark = SH.mark_view(src, refs[1]) if refs[1].split(":")[0].upper() in ("TEXT", "MTEXT", "ATTRIB") else None
        if second_mark is None:
            try:
                second = src.resolve(refs[1])
            except ResolveError as exc:
                raise Reject(str(exc)) from None
            checks.append(chk("second_ref", True, second.kind, note=refs[1]))
        else:
            checks.append(chk("second_ref", True, "level_mark", note=refs[1]))
    z = None
    item = loc["item"]
    if loc["how"] == "mark":                      # round S13: a level mark text (a roof spring, a cornice top, a ground mark)
        if feature not in ("roof_spring", "ground_line", "band", "storey_line"):
            return REJECTED, f"{refs[0]} is a level mark text: it can name a roof_spring, ground_line, band or storey_line, not a {feature}", checks, None, True
        z = float(item["value"])
        item = {"id": None, "z": z, "evidence": [{"entity": item["id"], "method": "vector", "rule": "level_mark"}]}
        checks.append(chk("level_mark_text", True, loc["thing"].text, note=f"printed height {z:+.2f} of {view['id']}"))
        lns = SH.lines_at(src, view, z, p)
        checks.append(chk("drawn_line_at_the_mark", bool(lns), len(lns), p["elevation_line_min_m"],
                          note=(f"the longest is {lns[0]['len_m']} m at printed z {lns[0]['z']}" if lns else "no horizontal line of the view stands at the mark's height")))
        if not lns:
            return REJECTED, f"no drawn horizontal line of {view['id']} stands at the height of {refs[0]} ({loc['thing'].text!r}, printed {z:+.2f})", checks, None, True
        item["evidence"] += [{"entity": i, "method": "vector"} for i in lns[0]["ids"]]
    elif loc["how"] == "box":
        if not loc["lines"]:
            checks.append(chk("drawn_line_in_box", False, 0, p["elevation_line_min_m"]))
            return REJECTED, f"the box on {view['id']} holds no horizontal drawn line of {p['elevation_line_min_m']} m or more", checks, None, True
        ln = loc["lines"][0]
        z = ln["z"]
        item = {"id": None, "z": z, "evidence": [{"entity": i, "method": "vector"} for i in ln["ids"]]}
        checks.append(chk("drawn_line_in_box", True, len(loc["lines"]), note=f"the longest is {ln['len_m']} m at printed z {z}"))
    elif isinstance(item.get("z"), (int, float)):
        z = float(item["z"])
    elif feature == "band":
        z = float(item["z0"])
    elif feature == "parapet":
        z = float(item["top_z"])
    elif feature == "balcony":
        z = float(item["z"])
    elif feature == "setback":
        z = float(item["z0"])
    base = {"op": "elevation_feature", "feature": feature, "level": lid if lid != "none" else None, "view": view["id"], "region": view["region"],
            "side": view.get("side"), "item": refs[0], "how": loc["how"], "datum": d, "z_printed": None if z is None else round(z, 3),
            "evidence": [{"entity": e.get("entity"), "method": "vector", "region_id": view["region"]} for e in (item or {}).get("evidence") or []][:4]}
    zb = None if (z is None or d is None) else round(z - d, 3)
    base["z_building"] = zb
    mark = SH.mark_near(view, z, p["elevation_mark_reach_m"]) if z is not None else None
    if mark:
        checks.append(chk("level_mark_prints_it", True, mark["text"], note=mark["id"]))
        base["mark"] = mark["id"]

    if second_mark is not None and z is not None:           # a level mark text beside the line: it must print the line's height
        ok = abs(second_mark[1]["value"] - z) <= p["elevation_line_tol_m"]
        checks.append(chk("second_mark_prints_the_height", ok, second_mark[1]["value"], round(z, 3), note=refs[1]))
        if not ok:
            return REJECTED, f"{refs[1]} prints {second_mark[1]['value']:+.2f}, the drawn line of {refs[0]} stands at {z:+.2f}", checks, None, True
        base["mark"] = second_mark[1]["id"]
        mark = second_mark[1]
    if feature == "storey_line":
        lv = cx.level(lid) if lid != "none" else None
        if lv is None:
            raise Reject("a storey_line names the level it is the floor of, not none")
        if zb is None:
            return REJECTED, f"no datum is known for {view['id']} ({how}): the line cannot be read as a building height", checks, None, True
        built = float(lv.get("elevation") or 0.0)
        delta = round(zb - built, 3)
        base.update(order=lv.get("order"), was=built, delta_m=delta)
        floors = [s for s in view["storey_lines"] if s["id"] in (view.get("floors") or [])]
        on_chain = loc["how"] == "box" or item.get("id") in (view.get("floors") or [])
        checks.append(chk("on_a_floor_chain_note", True, on_chain, note=f"a note, not a test: " + (f"the line is one of the {len(floors)} floors of the view that stand at a storey pitch"
                                                                                                    if on_chain else "the line is no floor of the view's storey chain (the rule reader's chain may miss it)")))
        for other in cx.src.levels.values():                      # the order of the storeys against every level a drawing measured
            if other["id"] == lid or not SH.is_measured(other) or other.get("order") is None or lv.get("order") is None:
                continue
            up = (lv["order"] - other["order"]) * (zb - float(other["elevation"]))
            if up <= 0:
                checks.append(chk(f"above_{other['id']}", False, zb, float(other["elevation"]),
                                  note=f"{lid} (order {lv['order']}) against the measured {other['id']} (order {other['order']})"))
                return REJECTED, (f"the line at z {zb:.2f} m puts {lid} (order {lv['order']}) the wrong way round the measured {other['id']} "
                                  f"(order {other['order']}, z {float(other['elevation']):.2f} m)"), checks, None, True
        if abs(delta) <= p["elevation_line_tol_m"]:
            checks.append(chk("matches_built_floor", True, delta, p["elevation_line_tol_m"]))
            return FROM_DOCUMENTS, f"the drawn line at z {zb:.2f} m is the built floor of {lid} ({built:.2f} m) within {abs(delta):.2f} m", checks, base, False
        if SH.is_measured(lv):
            checks.append(chk("matches_measured_floor", False, delta, p["elevation_line_tol_m"],
                              note=f"{lid}'s floor is measured ({lv.get('elevation_source')})"))
            return REJECTED, (f"{lid}'s floor is measured at {built:.2f} m ({lv.get('elevation_source')}); the drawn line is at {zb:.2f} m "
                              f"({delta:+.2f} m)"), checks, None, True
        checks.append(chk("level_floor_is_assumed", True, lv.get("elevation_source"), note="the drawn line replaces the assumed height"))
        label = FROM_DOCUMENTS if mark else INFERRED
        return label, (f"{lid}'s floor is assumed at {built:.2f} m; the drawn line"
                       + (f" with the level mark {mark['text']!r}" if mark else "") + f" stands at {zb:.2f} m ({delta:+.2f} m)"), checks, base, True

    if feature == "ground_line":
        # round S13, review pass 1 R1: the ground line is measured against the BUILDING, not only against the view's marks. A drawn horizontal
        # line stands at it (the id, the box or the mark's own line check above), the plinth top (or the lowest above-ground floor) is within
        # ``elevation_ground_plinth_tol_m``, no ground mark of the view contradicts it, and only a mark or a plan ground point that is not the
        # pointed text confirms it (``from_documents``); else it is the reader's inference.
        if z is None or zb is None:
            return REJECTED, f"no datum is known for {view['id']} ({how}): the ground line cannot be read as a building height", checks, None, True
        gm = [m for m in view.get("marks") or [] if m.get("kind") == "ground"]
        rng = [m["value"] for m in view.get("marks") or [] if m.get("value") is not None]
        if rng:
            pad = p["elevation_ground_range_pad_m"]
            ok = min(rng) - pad <= z <= max(rng)
            checks.append(chk("inside_the_marks_range", ok, round(z, 3), [min(rng), max(rng)]))
            if not ok:
                return REJECTED, f"the ground line at printed z {z:.2f} m lies outside the level marks of the view ({min(rng):.2f} to {max(rng):.2f})", \
                    checks, None, True
        plinth = ((src.building.get("site") or {}).get("plinth") or {}).get("top_z")
        base["plinth_top"] = plinth
        ref, ref_name = plinth, "plinth top"
        if ref is None:                                         # no plinth: the lowest floor of the reading that is at or above the ground (z >= 0)
            above = [float(l.get("elevation") or 0.0) for l in cx.src.levels.values() if float(l.get("elevation") or 0.0) >= 0.0]
            ref, ref_name = (min(above) if above else None), "lowest above-ground floor"
        if ref is not None:
            dist = round(zb - float(ref), 3)
            ok = abs(dist) <= p["elevation_ground_plinth_tol_m"]
            checks.append(chk("near_the_plinth", ok, dist, p["elevation_ground_plinth_tol_m"], note=f"the ground against the {ref_name} {float(ref):+.2f} m"))
            if not ok:
                return REJECTED, (f"the ground line at z {zb:.2f} m is {dist:+.2f} m from the reading's {ref_name} ({float(ref):+.2f} m), more than "
                                  f"{p['elevation_ground_plinth_tol_m']} m: a ground line stands near the plinth"), checks, None, True
        if gm:
            near_g = [m for m in gm if abs(m["value"] - z) <= p["elevation_ground_tol_m"]]
            checks.append(chk("no_ground_mark_contradicts", bool(near_g), len(gm), p["elevation_ground_tol_m"],
                              note=f"the ground marks of the view print {sorted(m['value'] for m in gm)}"))
            if not near_g:
                return REJECTED, (f"the ground line at printed z {z:.2f} m is not at any ground mark of {view['id']} "
                                  f"({sorted(m['value'] for m in gm)}, within {p['elevation_ground_tol_m']} m)"), checks, None, True
        prof = (view.get("ground") or {}).get("profile_z") or []
        if d is not None and len(prof) > 1:             # the profile keeps the heights near the ground line; the rest (a roof, a terrace) are not its grade
            band = p["elevation_ground_profile_band_m"]
            kept = [q for q in prof if abs(q - z) <= band]
            checks.append(chk("profile_near_the_ground", len(kept) == len(prof), len(kept), len(prof), note=f"profile heights within {band} m of the line"))
            if len(kept) > 1:
                base["item_row"] = {"profile_z": [round(q - d, 2) for q in kept], "falls_m": round(max(kept) - min(kept), 2)}
        plan = [float(q["z"]) for q in ((src.building.get("site") or {}).get("ground") or {}).get("points") or []
                if isinstance(q, dict) and isinstance(q.get("z"), (int, float))]
        near_plan = [q for q in plan if abs(q - zb) <= p["elevation_ground_tol_m"]]
        confirm = [m for m in gm if abs(m["value"] - z) <= p["elevation_ground_tol_m"]]
        if mark and mark["id"] != (refs[0] if loc["how"] == "mark" else None):
            confirm.append(mark)
        checks.append(chk("ground_mark_confirms", bool(confirm) or bool(near_plan), len(confirm) + len(near_plan), p["elevation_ground_tol_m"],
                          note="a ground mark of the view, a level mark that is not the pointed text, or a plan ground point stands at the height"))
        prefer = ans.get("prefer")
        if prefer not in (None, "elevation", "marks"):
            raise Reject(f"prefer {prefer!r} of a ground_line is elevation or marks (section is for a roof_spring)")
        from wenart.blender import site as SITE

        row = SITE.measure_ground_side(src.building, view.get("side") or "", zb)         # review pass 2 R2: measured once, in the terrain's frame, stored in the effect
        if row is not None:
            base["marks_check"] = row
            base["prefer"] = prefer
            checks.append(chk("agrees_with_the_plan_marks", row["agrees"], row["worst_m"], row["tol_m"],
                              note=(f"{len(row['marks'])} plan mark(s) on the {row['axis']} side within {row['reach_m']} m" if row["marks"]
                                    else f"no plan mark on the {row['axis']} side within {row['reach_m']} m: nothing contradicts the line")))
        msg = f"the ground of {view['id']} is at z {zb} m"
        if row is not None and not row["agrees"]:
            msg += (f"; the plan's marks {[m.get('id') or (round(m['x'], 1), round(m['y'], 1)) for m in row['marks']]} differ by up to {row['worst_m']:.2f} m: "
                    + ("the reader decides for the elevation" if prefer == "elevation" else "a conflict, the marks stay unless the reader decides for the elevation (`prefer`)"))
        if ref is not None:
            msg += f"; the reading's {ref_name} is {float(ref):.2f} m ({zb - float(ref):+.2f} m)"
        if row is not None and row["state"] == "no_marks":
            return INFERRED, msg + "; no drawn mark within reach; from the elevation's ground line only (inferred, it confirms no side)", checks, base, True
        return (FROM_DOCUMENTS if (confirm or near_plan) else INFERRED), msg, checks, base, True

    if feature == "roof_spring":
        if loc["how"] != "mark":
            raise Reject("a roof_spring points at the level mark text of the spring, the eaves or the cornice (TEXT:<handle>)")
        part = ans.get("part") or "spring"
        roof = view.get("roof") or {}
        chain = [s["z"] for s in view["storey_lines"] if s["id"] in (view.get("floors") or [])]
        top = max(chain) if chain else None
        hi = roof.get("ridge_z")
        ok = (top is None or z >= top - p["elevation_roof_tol_m"]) and (hi is None or z <= hi + p["elevation_roof_tol_m"])
        checks.append(chk("on_the_roof_profile", ok, round(z, 3), [top, hi], note=f"between the top floor line and the ridge of {view['id']}"))
        if not ok:
            return REJECTED, (f"the mark {refs[0]} at printed {z:+.2f} lies outside the roof profile of {view['id']} (top floor {top}, ridge {hi})"), \
                checks, None, True
        base.update(part=part, roof_type=roof.get("type"), mark_text=loc["thing"].text,
                    top_floor_z=None if top is None or d is None else round(top - d, 3))
        drawn = SH.drawn_eaves(src.building)                 # review S13 pass 1 R3: a section's or plan's drawn eaves are not silently overridden
        if drawn is not None and zb is not None and part in ("spring", "eaves") and abs(zb - drawn["value"]) > p["elevation_roof_tol_m"]:
            if ans.get("prefer") == "marks":
                raise Reject("prefer marks is for a ground_line; a roof_spring is decided for section or elevation")
            decided = ans.get("prefer") == "elevation"
            checks.append(chk("agrees_with_the_drawn_eaves", False, zb, drawn["value"], note=f"the roof's {drawn['source']} ({', '.join(drawn['ids']) or 'no id'})"))
            base["conflict"] = {"section_z": drawn["value"], "section_ids": drawn["ids"], "section_source": drawn["source"], "elevation_z": zb,
                                "elevation_id": refs[0], "decided": decided, "difference_m": round(zb - drawn["value"], 3)}
            return INFERRED, (f"the {part} mark {refs[0]} stands at z {zb} m, the roof's drawn eaves ({drawn['source']}, {', '.join(drawn['ids']) or 'no id'}) at "
                              f"{drawn['value']:.2f} m ({zb - drawn['value']:+.2f} m, more than {p['elevation_roof_tol_m']} m): "
                              + ("the reader decides for the elevation" if decided else "a conflict, the section's eaves are kept unless the reader decides for the "
                                 "elevation (`prefer`)")), checks, base, True
        return FROM_DOCUMENTS, (f"the {part} of {view['id']} is at z {zb} m: the level mark {loc['thing'].text!r} stands at a drawn horizontal line"
                                + (f", {z - top:+.2f} m over the top floor line" if top is not None else "")), checks, base, True

    if feature == "roof_line":
        want = ans.get("roof_type")
        roof = view.get("roof") or {}
        if want is not None:
            ok = roof.get("type") == want
            checks.append(chk("roof_type_agrees", ok, roof.get("type"), want))
            if not ok:
                bz = lambda v: None if v is None or d is None else round(v - d, 3)       # building heights, as the accepted messages (review M6)
                return REJECTED, f"the drawn roof of {view['id']} reads {roof.get('type')} (eaves {bz(roof.get('eaves_z'))}, ridge {bz(roof.get('ridge_z'))}), not {want}", \
                    checks, None, True
        base.update(roof_type=roof.get("type"), eaves_z=None if roof.get("eaves_z") is None or d is None else round(roof["eaves_z"] - d, 3),
                    ridge_z=None if roof.get("ridge_z") is None or d is None else round(roof["ridge_z"] - d, 3))
        bm = SH.mark_near(view, roof.get("ridge_z"), p["elevation_mark_reach_m"]) if roof.get("ridge_z") is not None else None
        return (FROM_DOCUMENTS if bm else INFERRED), (f"the drawn roof of {view['id']} is {roof.get('type')}, eaves {base['eaves_z']} m, ridge "
                                                       f"{base['ridge_z']} m" + (f"; the level mark {bm['text']!r} prints the ridge" if bm else "")), \
            checks, base, True

    # parapet, balcony, setback, band: the drawn thing is measured by the rule reader (an id) or by its lines (a box); recorded as a shape delta
    if loc["how"] == "id":
        base["item_row"] = {k: v for k, v in (item or {}).items() if k != "evidence"}
        checks.append(chk("drawn_item_measured", True, refs[0], note=f"measured by the rule reader on the drawing's lines of {view['id']}"))
        return FROM_DOCUMENTS, f"{feature} {refs[0]} is measured on the drawn lines of {view['id']}", checks, base, True
    lines = loc["lines"]
    base["item_row"] = {"z0": min(l["z"] for l in lines), "z1": max(l["z"] for l in lines), "lines": len(lines)}
    return INFERRED, f"{len(lines)} drawn lines in the box on {view['id']} read as a {feature} (the rule reader found none there)", checks, base, True
# ------------------------------------------------------------------------------------------------------ outdoor_outline (round S15, R5)
def v_outdoor_outline(cx: Ctx, rec: dict):
    """Round S15 (17 Dec 2026): the reader chooses, for an outdoor space whose built outline and printed area disagree, one of the
    rectangles the drawing draws round its label (``outline_candidates`` of the space: four sides drawn on any layer that is no annotation,
    leaning on the facade, code's own candidates; the reader never types a coordinate). Code measures the candidate against the printed area:
    within ``outdoor_outline_tol`` it is the outline from the documents; within ``outdoor_outline_off_max`` it is the outline, inferred, with
    the disagreement as a finding (a drawn outline is never scaled to a number); beyond it, or with no printed area, the proposal is refused.
    ``keep`` says the built outline is right (recorded). Applied: ``ingest.agent_outdoor.apply``."""
    p = cx.p
    ref, cand = rec["points_at"][0], rec["answer"]["candidate"]
    t = cx.thing(ref, "outdoor_space")
    sp = t.data or {}
    effect = {"op": "outdoor_outline", "space": sp.get("id") or ref, "level": t.level, "candidate": cand}
    stated = sp.get("stated_area_m2")
    checks = [chk("space_has_a_printed_area", isinstance(stated, (int, float)) and stated > 0, stated)]
    if cand == "keep":
        return INFERRED, f"{ref}: the built outline ({sp.get('method')}, {sp.get('area_m2')} m2) stays", checks, {"op": "keep", "target": ref}, False
    rows = {c.get("candidate_id"): c for c in sp.get("outline_candidates") or [] if isinstance(c, dict)}
    checks.append(chk("candidate_is_listed", cand in rows, cand, sorted(rows)))
    if cand not in rows:
        return REJECTED, f"{ref} lists no candidate {cand!r} (candidates: {', '.join(sorted(rows)) or 'none'})", checks, effect, True
    c = rows[cand]
    dr = c.get("drawn_rectangle") or {}
    if not (isinstance(stated, (int, float)) and stated > 0):
        return REJECTED, f"{ref}: the plan prints no area for it; a candidate is chosen against a printed area", checks, effect, True
    off = abs(float(c["area_m2"]) - float(stated)) / float(stated)
    tol, wide = float(p["outdoor_outline_tol"]), float(p["outdoor_outline_off_max"])
    checks += [chk("four_sides_drawn", dr.get("sides_drawn") == 4, dr.get("sides_drawn"), dr.get("sides")),
               chk("leans_on_the_facade", float(dr.get("facade_m") or 0.0) > 0, dr.get("facade_m")),
               chk("area_against_the_printed_area", off <= wide, r3(off), wide, f"printed {stated:g} m2, candidate {c['area_m2']} m2")]
    effect.update(area_id=sp.get("area_id"), polygon=c["polygon"], area_m2=c["area_m2"], stated_m2=float(stated), off=r3(off),
                  edge_ids=list(dr.get("edge_ids") or [])[:40], layers=list(c.get("layers") or []), facade_m=dr.get("facade_m"),
                  was={"area_m2": sp.get("area_m2"), "method": sp.get("method")}, within_tol=off <= tol)
    failed = [k["name"] for k in checks if k["name"] in ("four_sides_drawn", "leans_on_the_facade") and not k.get("ok", k.get("passed"))]
    if failed:
        return REJECTED, (f"{ref}: candidate {cand} fails {', '.join(failed)} (sides drawn {dr.get('sides_drawn')}, open sides {dr.get('open_sides')}): "
                          f"an outline with an open side is never built, its fourth side would be fitted to the number"), checks, effect, True
    if off > wide:
        return REJECTED, (f"{ref}: candidate {cand} is {c['area_m2']:.2f} m2, {off:.0%} off the printed {stated:g} m2 (more than {wide:.0%}): "
                          f"not the outline this label means"), checks, effect, True
    same = abs(float(sp.get("area_m2") or 0.0) - float(c["area_m2"])) <= 0.01 and sp.get("method") == "strokes"
    msg = (f"{ref}: candidate {cand}, the rectangle of {len(effect['edge_ids'])} drawn stroke(s) round the label, {c['area_m2']:.2f} m2 against the "
           f"printed {stated:g} m2 ({off:.1%} off)")
    if same:
        return FROM_DOCUMENTS if off <= tol else INFERRED, msg + " (the built outline is this one already)", checks, effect, False
    if off <= tol:
        return FROM_DOCUMENTS, msg + f"; within {tol:.0%}: the drawn outline replaces the built one ({sp.get('method')}, {sp.get('area_m2')} m2)", checks, effect, True
    return INFERRED, (msg + f"; beyond {tol:.0%} but within {wide:.0%}: the drawn outline replaces the built one and the disagreement is a finding "
                      f"(the drawn outline is never scaled to the number)"), checks, effect, True


# ------------------------------------------------------------------------------------------------------ outdoor_kind (round S21, R5)
def v_outdoor_kind(cx: Ctx, rec: dict):
    """Round S21 (18 Dec 2026): the reader names what an unlabelled strip outside a glazing wall is (``loggia``, ``balcony``, ``terrace``,
    ``not_outdoor``, or ``keep``). The code built it (``levels.outdoor.strip_record``: loggia when the storey above spans it, else balcony) or
    listed it (no outdoor furniture, no label). Code checks the answer against what it measured: a loggia needs the storey above to cover at least
    ``strip_above_cover_min`` of the strip; a balcony or a terrace needs it not to (a roof over it is a loggia); ``not_outdoor`` withdraws a built
    strip; a listed strip answered with a kind is built by the next levels run (``decided_by agent``). The guard stays the drawn outer line's.
    Applied: ``ingest.agent_outdoor.apply_kind``."""
    from wenart.ingest.outdoor_strips import strip_params

    ref, want = rec["points_at"][0], rec["answer"]["kind"]
    t = cx.thing(ref, "outdoor_space", "site_item")
    sp = t.data or {}
    listed = t.kind == "site_item"
    built = t.kind == "outdoor_space"
    st = sp.get("strip") if built else None
    checks = [chk("is_an_unlabelled_strip", (built and isinstance(st, dict)) or (listed and bool(sp.get("why_not"))), ref)]
    effect = {"op": "outdoor_kind", "space": ref, "kind": want, "level": t.level, "listed": listed}
    if not checks[0]["ok"]:
        return REJECTED, f"{ref} is no unlabelled outdoor strip (a space the code built from one, or a strip it listed)", checks, effect, True
    dec = (st or {}).get("decision") if built else sp.get("decision")
    dec = dec or {}
    need = float(strip_params()["strip_above_cover_min"])
    cover = dec.get("above_cover")
    now = sp.get("kind") if built else None
    effect.update(was=now, above=dec.get("above"), above_cover=cover)
    if want == "keep":
        if built:      # review pass 1, M3: the reader looked and the code's kind stays: recorded as the reader's confirmation (not asked again)
            return INFERRED, f"{ref}: the draft ({now}) stays, confirmed by the reader", checks, dict(effect, kind=now), True
        return INFERRED, f"{ref}: the draft ({now or 'listed, not built'}) stays", checks, {"op": "keep", "target": ref}, False
    if want == "not_outdoor":
        if listed:
            return INFERRED, f"{ref}: the strip stays listed, not built (the reader says it is not outdoor)", checks, {"op": "keep", "target": ref}, False
        return INFERRED, f"{ref}: the {now} built from this strip is withdrawn: not outdoor (the reader's reason is kept)", checks, effect, True
    if not isinstance(cover, (int, float)):
        return REJECTED, f"{ref}: the storey above was not measured for this strip: its kind cannot be checked", checks, effect, True
    spanned = cover >= need
    checks.append(chk("storey_above_spans_it", spanned if want == "loggia" else not spanned, r3(cover), need,
                      f"the storey above covers {cover * 100:.0f} % of the strip"))
    if want == "loggia" and not spanned:
        return REJECTED, f"{ref}: the storey above covers {cover * 100:.0f} % of the strip, under {need * 100:.0f} %: not a loggia", checks, effect, True
    if want != "loggia" and spanned:
        return REJECTED, (f"{ref}: the storey above spans {cover * 100:.0f} % of the strip: a {want} has nothing over it (a covered strip is a loggia)"), \
            checks, effect, True
    if built and want == now:      # the reader agrees with the code: applied as a confirmation (``decided_by agent``, ``confirmed``)
        return INFERRED, f"{ref}: already a {now}, confirmed by the reader", checks, effect, True
    return INFERRED, (f"{ref}: {want} (the storey above covers {cover * 100:.0f} % of it)"
                      + (f"; the {now} becomes a {want}" if built else "; the listed strip is built as a " + want + " by the next levels run")), \
        checks, effect, True


# ------------------------------------------------------------------------------------------------------ region_block (round S15, R4)
def v_region_block(cx: Ctx, rec: dict):
    """Round S15 (17 Dec 2026): the reader names the block (a tag of the project's block table, ``sheets.json`` ``blocks``) a plan region belongs
    to. Code measures the region's outline area against the block's table entries (``region_block_tol``) and the titles the block reading
    found: an area within the tolerance, or a title that names that block, confirms it (from the documents); a block the table does not hold,
    or a plan whose area and title both name another block, is refused. Applied by the sheets stage: ``blocks.resolve(decisions=...)``
    decides a plan the code left undecided; a plan of another block than the one built is listed, never stacked."""
    p = cx.p
    rid, tag = rec["points_at"][0], str(rec["answer"]["block"]).strip()
    region = cx.region(rid)
    blocks = (cx.src.sheets or {}).get("blocks")
    effect = {"op": "region_block", "region": rid, "block": tag, "pin": region_pin(cx, rid)}
    checks = [chk("project_has_a_block_table", isinstance(blocks, dict), None)]
    if not isinstance(blocks, dict):
        return REJECTED, "the drawing names fewer than two blocks: this project has no block table", checks, effect, True
    tags = list(blocks.get("tags") or [])
    checks.append(chk("block_is_in_the_table", tag in tags, tag, tags))
    if tag not in tags:
        return REJECTED, f"block {tag!r} is none of the project's blocks ({', '.join(tags)})", checks, effect, True
    row = next((x for x in blocks.get("plans") or [] if x.get("region") == rid), None)
    checks.append(chk("region_is_a_plan_of_the_block_reading", row is not None, rid))
    if row is None:
        return REJECTED, f"{rid} is no plan the block reading saw (class {region.get('class')}, use {region.get('use')})", checks, effect, True
    tab = next((b.get("table") for b in blocks.get("blocks") or [] if b.get("tag") == tag), None) or {}
    gross = row.get("gross_m2")
    tol = float(p["region_block_tol"])
    hits = [(k, v, abs(gross - v) / v) for k, v in tab.items() if isinstance(v, (int, float)) and v and gross and abs(gross - v) / v <= tol + 1e-9]
    titled = row.get("decided_by") == "title" and row.get("block") == tag
    checks += [chk("outline_area_is_a_table_entry", bool(hits), gross, tab, f"within {tol:.0%}"), chk("title_names_the_block", titled, row.get("block"))]
    effect.update(gross_m2=gross, table=tab, was=row.get("block"), decided_by_was=row.get("decided_by"))
    if hits:
        k, v, o = min(hits, key=lambda h: h[2])
        effect.update(role=k, table_m2=v, off=r3(o), margin=r3(1.0 - o / tol) if tol else 1.0)
    elif titled:
        effect.update(margin=1.0)
    other = row.get("outline_table") or {}
    if not hits and not titled:
        why = (f"{rid}: outline area {gross} m2 is none of block {tag}'s table entries ({tab})" if gross else f"{rid} has no measured outline area")
        if other.get("block") and other["block"] != tag:
            why += f"; it is block {other['block']}'s {other.get('role')} area {other.get('table_m2')} m2"
        return REJECTED, why, checks, effect, True
    if hits and row.get("decided_by") == "title" and row.get("block") not in (None, tag):
        return REJECTED, (f"{rid}: its title names block {row['block']} and its outline area is block {tag}'s table entry: the title and the area "
                          f"disagree; the title stands (a finding of the block reading)"), checks, effect, True
    changes = row.get("block") != tag
    msg = (f"{rid} belongs to block {tag}: its outline area {gross} m2 is the table's {effect.get('role')} area {effect.get('table_m2')} m2 "
           f"({effect.get('off', 0):.1%} off)" if hits else f"{rid} belongs to block {tag}: its title names it")
    return FROM_DOCUMENTS, msg + ("" if changes else " (the block reading says the same)"), checks, effect, changes
# ------------------------------------------------------------------------------------------------------ tag_binding (round S14)
def v_tag_binding(cx: Ctx, rec: dict):
    """A size tag labels the opening the reader points at, or no opening (module ``questions``, kind ``size_tag``). Code measures: the
    tag must lie within ``size_tags.bind_reach_m`` of the opening's span along its wall (``tag_binding.facing_distance``, the tag's numbers or
    its mark), the opening must be of a kind the tag may label (``tag_binding.kind_agrees``) on the tag's level, and the tag's width over
    the opening's drawn width must lie within ``size_tags.conflict_ratio``. A notation is refused while an opening of the tag's width stands
    within reach of it. The binding the code made, confirmed, is ``from_documents``; any other that passes is ``inferred``."""
    from wenart.ingest import tag_binding as TBN
    from wenart.ingest import tag_grammar as TG

    from wenart.ingest import size_tag_stacks as SS

    sp = SS.params()
    tag = cx.thing(rec["points_at"][0], "size_tag")
    row = tag.data
    binds = rec["answer"]["binds"]
    tg = TG.parse(row.get("text"))
    effect = {"op": "tag_binding", "target": tag.id, "level": tag.level, "tag": tag.id, "entity": row.get("entity"), "text": row.get("text"),
              "binds": binds, "was": row.get("opening"), "place": [round(float(row["at"][0]), 3), round(float(row["at"][1]), 3)]}
    if tg is None or not row.get("entity"):
        raise Reject(f"{tag.id}: the tag's text {row.get('text')!r} reads as no size tag")
    at = (float(row["at"][0]), float(row["at"][1]))
    reach = float(sp["bind_reach_m"])

    def near(o):
        w = cx.src.walls.get(o.get("wall_id"))
        return TBN.facing_distance(at, o, w, reach) if w is not None else None

    if binds == "notation":
        if len(rec["points_at"]) != 1:
            raise Reject("a notation points at the size tag only")
        tol = float(sp["conflict_tol_m"])
        fits = [o["id"] for o in cx.src.openings.values() if o.get("level_id") == tag.level and o.get("type") in ("window", "door", "opening")
                and near(o) is not None and TBN.kind_agrees(tg, o) and min(abs(float(o.get("width") or 0) - x) for x in tg.widths) <= tol]
        effect["opening"] = None
        checks = [chk("opening_of_the_tags_width_within_reach", not fits, fits)]
        if fits:
            return REJECTED, f"{tag.id} '{row.get('text')}': {', '.join(fits)} stands within {reach:.2f} m of the tag with its width: it labels that opening", checks, effect, False
        if not row.get("candidates"):
            return FROM_DOCUMENTS, f"{tag.id} '{row.get('text')}' stands within reach of no opening: nothing for it to label", checks, effect, False
        return INFERRED, f"{tag.id} '{row.get('text')}': no opening within reach has its width; the reader takes it for a notation", checks, effect, False
    if len(rec["points_at"]) != 2:
        raise Reject("an `opening` binding points at the size tag, then the opening")
    ot = cx.thing(rec["points_at"][1], "opening")
    o = ot.data
    effect["opening"] = ot.id
    if ot.level != tag.level:
        raise Reject(f"{ot.id} is on {ot.level}, the tag on {tag.level}")
    d = near(o)
    wd = min(abs(float(o.get("width") or 0) - x) for x in tg.widths)
    ratio = (tg.w / float(o["width"])) if o.get("width") else None
    lo, hi = (float(x) for x in sp["conflict_ratio"])
    checks = [chk("within_reach_m", d is not None, None if d is None else r3(d), reach), chk("kind_agrees", TBN.kind_agrees(tg, o), o.get("type")),
              chk("width_ratio", ratio is not None and lo <= ratio <= hi, None if ratio is None else r3(ratio), [lo, hi])]
    bad = [c for c in checks if not c["ok"]]
    if bad:
        return REJECTED, f"{tag.id} '{row.get('text')}' does not label {ot.id}: " + "; ".join(
            f"{c['name']} {c.get('value', 'none')} (limit {c.get('limit', '-')})" for c in bad), checks, effect, False
    if row.get("opening") == ot.id:
        return FROM_DOCUMENTS, f"{tag.id} '{row.get('text')}' stands {r3(d)} m from {ot.id}, the opening the code bound it to", checks, effect, False
    return INFERRED, f"{tag.id} '{row.get('text')}' stands {r3(d)} m from {ot.id} (width difference {r3(wd)} m)", checks, effect, False


DISPATCH = {"region_class": v_region_class, "storey": v_storey, "repeat_of": v_repeat_of, "stacking_anchor": v_stacking_anchor,
            "line_role": v_line_role, "opening_type": v_opening_type, "stair_route": v_stair_route, "completion": v_completion,
            "storey_from_section": v_storey_from_section, "finding_verdict": v_finding_verdict,
            "room_add": v_room_add, "opening_add": v_opening_add, "tag_binding": v_tag_binding, "question_answer": v_question_answer, "standing_veto": v_standing_veto,
            "elevation_feature": v_elevation_feature, "outdoor_outline": v_outdoor_outline, "region_block": v_region_block, "outdoor_kind": v_outdoor_kind}


# ------------------------------------------------------------------------------------------------------ the run
# the kinds the pipeline only records in this round (``ingest.agent_reading.RECORDED_OPS``; a test keeps the two equal)
RECORDED_OPS = ("keep",)
NOT_APPLIED = "accepted, not applied in this round (recorded)"


def recorded_only(effect: dict) -> bool:
    """A decision of a kind the pipeline reads, but a value of it it only records in this round (``agent_reading.keep_completions``
    and ``retype_opening``): a completion other than a slab or a veto of a slab (a roof, terrain, stair, hull: the build planner
    decides) and an opening turned to ``closed``."""
    if effect.get("op") == "completion":
        kind = effect.get("completion")
        if kind in ("slab", "slab_piece", "hull_wall"):         # round S6 (cause 1): a hull_wall at a level is applied (``agent_hull``), no longer only recorded
            return False
        return not (kind == "none" and ({"slab", "slab_piece"} | set(STAIR_VETO_KINDS)) & set(effect.get("veto_kinds") or []))
    return effect.get("op") == "opening_type" and effect.get("type") == "closed"


def accepted_note(msg: str, effect: Optional[dict]) -> str:
    """What the verdict message must not hide (review of 9 Dec 2026): a kind the pipeline only records is accepted but changes
    nothing yet; a storey's measured elevation is not pinned (the pipeline takes the level word only)."""
    op = (effect or {}).get("op")
    if op in RECORDED_OPS or recorded_only(effect or {}):
        return f"{msg} [{NOT_APPLIED}]"
    if op == "storey" and (effect or {}).get("elevation") is not None:
        return f"{msg} [the verified elevation {effect['elevation']:+.2f} m is recorded, not pinned: the level word is taken]"
    return msg


def verdict_of(cx: Ctx, rec: dict) -> dict:
    """The verdict record of one proposal (every ``Reject`` and every unexpected fault of a check is a rejection with the cause)."""
    base = {"id": rec["id"], "kind": rec["kind"], "points_at": rec["points_at"], "answer": rec["answer"], "reason_given": rec["reason"],
            "confidence": rec["confidence"]}
    try:
        verdict, msg, checks, effect, changes = DISPATCH[rec["kind"]](cx, rec)
    except Reject as exc:
        return dict(base, verdict=REJECTED, label=None, message=str(exc), checks=[chk("points_at_resolves", False, None, None, str(exc))],
                    effect=None, changes_draft=True)
    except Exception as exc:  # noqa: BLE001 - a check that cannot run is no acceptance: the proposal is refused with the cause
        msg = f"the check could not run: {type(exc).__name__}: {str(exc)[:160]}"
        return dict(base, verdict=REJECTED, label=None, message=msg, checks=[chk("check_runs", False, None, None, msg)], effect=None,
                    changes_draft=True)
    label = {FROM_DOCUMENTS: "from_documents", INFERRED: "inferred", REJECTED: None}[verdict]
    if verdict != REJECTED:
        msg = accepted_note(msg, effect)
        if isinstance(effect, dict) and rec["kind"] != "standing_veto":
            effect["pointed"] = PT.pointed(cx.src, rec["points_at"])        # review pass 2, C8-1: what each thing pointed at was (kind, place, extent), so a later round finds it again
            if rec.get("alias_of"):
                effect["alias_of"] = list(rec["alias_of"])          # round R10 review (S1): this decision answers a standing one again: it takes over its maker key
    return dict(base, verdict=verdict, label=label, message=msg, checks=checks, effect=None if verdict == REJECTED else effect,
                changes_draft=bool(changes), rejected_effect=effect if verdict == REJECTED else None)


def feedback_md(project: str, round_n: int, doc: Optional[dict], verdicts: list, rejected_whole: list, draft: dict, questions: list,
                answered: set) -> str:
    out = [f"# Feedback after round {round_n}: {project}", ""]
    if rejected_whole:
        out += ["## The file was rejected whole", "", "Nothing was measured. Write it again; every fault with its line:", ""]
        out += [f"- {x}" for x in rejected_whole] + [""]
        return "\n".join(out) + "\n"
    counts = Counter(v["verdict"] for v in verdicts)
    out += [f"{len(verdicts)} proposals: {counts[FROM_DOCUMENTS]} accepted from the documents, {counts[INFERRED]} accepted inferred, "
            f"{counts[REJECTED]} rejected.", ""]
    rej = [v for v in verdicts if v["verdict"] == REJECTED]
    out += [f"## Rejected ({len(rej)})", ""]
    if rej:
        out += ["| proposal | kind | points at | the measurement |", "|---|---|---|---|"]
        out += [f"| {v['id']} | {v['kind']} | {', '.join(v['points_at'])[:50]} | {v['message'].replace('|', '/')} |" for v in rej]
        out += ["", "A rejected proposal may be written again with the evidence the measurement asks for (a text id, a level mark, "
                "another region); it is not an error of the format."]
    else:
        out += ["None."]
    routed = [v for v in rej if (v.get("rejected_effect") or {}).get("route")]
    if routed:       # review of R8 (P2-3): a finding no rule explains goes to the stage that should have answered it; it stays open
        out += ["", f"## Left to the completion stage ({len(routed)})", "",
                "These findings stay open: no drawing and no measurement explains them, so the stage that completes the building missed something. "
                "Do not argue them again; point at the room or the missing element in a proposal of that stage.", ""]
        out += [f"- {v['id']} ({(v.get('rejected_effect') or {}).get('route')}): {', '.join(v['points_at'])[:60]}: {v['message'].replace('|', '/')[:200]}"
                for v in routed]
    acc = [v for v in verdicts if v["verdict"] != REJECTED]
    out += ["", f"## Accepted ({len(acc)})", ""]
    if acc:
        out += ["| proposal | kind | verdict | changes the draft | what the drawing says |", "|---|---|---|---|---|"]
        out += [f"| {v['id']} | {v['kind']} | {v['verdict']} | {'yes' if v['changes_draft'] else 'no'} | {v['message'].replace('|', '/')[:260]} |"
                for v in acc]
        rec = [v for v in acc if (v.get("effect") or {}).get("op") in RECORDED_OPS or recorded_only(v.get("effect") or {})]
        if rec:
            out += ["", f"{len(rec)} of these ({', '.join(v['id'] for v in rec)}) are {NOT_APPLIED}: the pipeline keeps them as findings "
                    f"and does not act on them yet."]
    sc = draft.get("self_check") or {}
    findings = sc.get("findings") or []
    out += ["", f"## What the self-check of the draft still finds ({len(findings)}, verdict {sc.get('verdict')})", ""]
    for f in findings[:15]:
        out.append(f"- `{f.get('id')}` {f.get('check')} {f.get('severity')}"
                   f"{' (' + f['level'] + ')' if f.get('level') else ''}: {str(f.get('message'))[:170]}")
    if len(findings) > 15:
        out.append(f"- ... {len(findings) - 15} more in `draft.json`")
    open_q = [q for q in questions if q["id"] not in answered and not (set(q.get("points_at") or []) & answered)]
    out += ["", f"## Questions nobody answered ({len(open_q)} of {len(questions)})", ""]
    for q in open_q[:20]:
        out.append(f"- `{q['id']}` {q['kind']} {q.get('level') or ''}: {str(q.get('why'))[:140]}")
    if len(open_q) > 20:
        out.append(f"- ... {len(open_q) - 20} more in `questions.json`")
    return "\n".join(out) + "\n"


def standing_feedback_md(rec: dict, verdicts: list) -> str:
    """The section of ``feedback.md`` on the standing decisions (round R4, cause 8): what the round inherited and what it left out."""
    inh = [v for v in verdicts if v.get("inherited") and v["verdict"] != REJECTED]
    out = ["", f"## Standing decisions ({rec['items']} of the published file of round {rec.get('published_round')})", "",
           f"{len(inh)} inherited (measured again against this packet, carried into this round's `accepted.json`): "
           + (", ".join(f"{v['inherited']['standing']}" for v in inh[:30]) or "none") + ".", ""]
    if rec["skipped"]:
        out += ["| standing | from | how | why |", "|---|---|---|---|"]
        out += [f"| {x['standing']} | {x['from']} (round {x['round']}) | {x['how']} | {str(x['why']).replace('|', '/')[:200]} |" for x in rec["skipped"]]
        out += ["", "A decision that is dropped is gone from the next published file; a veto that you meant stays a veto."]
    return "\n".join(out) + "\n"


def write_log(out: Path, project: str, doc: dict, verdicts: list, round_n: int) -> None:
    from wenart.agent.log import AgentLog

    log = AgentLog(out, project=project, model=str(doc.get("model") or ""), revision="reading_agent.verify")
    counts = Counter(v["verdict"] for v in verdicts)
    for v in verdicts:
        accepted = v["verdict"] != REJECTED
        log.event("edit" if accepted else "rejected_edit", round_n, source="judge", tool=f"reading_agent.{v['kind']}",
                  args={"points_at": v["points_at"], "answer": v["answer"]}, reason=v["reason_given"], model=str(doc.get("model") or "reader"),
                  validation={"accepted": accepted, "failed_checks": [c["name"] for c in v["checks"] if not c["ok"]],
                              "score_before": None, "score_after": None},
                  label=v["label"], target=",".join(v["points_at"])[:80], note=v["message"][:300], status=v["verdict"])
    log.event("round", round_n, counts=dict(counts), note=f"{len(verdicts)} proposals measured against the drawing")
    log.save(final=True)


def is_anchor_rec(rec: dict) -> bool:
    """A proposal that is a stacking anchor, as its own kind or as a ``question_answer`` that answers a question as one."""
    return rec.get("kind") == "stacking_anchor" or (rec.get("kind") == "question_answer" and (rec.get("answer") or {}).get("as") == "stacking_anchor")


def tier_of(rec: dict, cx: Optional["Ctx"] = None) -> int:
    """The dependency order of a file's proposals (round R4, cause 2): ``order.tier_of_rec``, the one function ``agent_reading.apply_building``
    sorts by too (``order.tier_of_effect``): 0 the stacking anchors, 1 the walls the reader builds, 2 everything else in the file's order. Round R5
    (cause 1): with ``cx`` a ``hull_wall`` completion that points at a drawn line is a wall too (tier 1, as ``apply`` builds it)."""
    return OD.tier_of_rec(rec, (lambda ref: _drawn_line_ref(cx, ref)) if cx is not None else None)


def _drawn_line_ref(cx: "Ctx", ref: str) -> bool:
    try:
        return cx.thing(ref).kind in ("line_set", "image_box", "entity")
    except Reject:
        return False


DRY_KINDS = ("room_add", "opening_add", "line_role", "opening_type", "completion", "finding_verdict")    # kinds whose verdict can rest on a wall of the file
DRY_OPS = ("line_role", "room_add", "opening_add", "completion")        # the accepted decisions that change what the next measurement sees (the structural ones; of the completions only a hull_wall)
DRY_LISTS = ("walls", "openings", "rooms", "agent_removed_walls", "completions")     # what ``AB.set_line_role``, ``add_room``, ``add_opening`` and ``agent_hull.apply_hull`` write


def _dry_sync(cx: Ctx) -> None:
    """The source's id maps and its plan-footprint cache follow the building's lists again (they are caches of them)."""
    b, src = cx.src.building, cx.src
    src.walls = {w["id"]: w for w in b.get("walls") or [] if w.get("id")}
    src.openings = {o["id"]: o for o in b.get("openings") or [] if o.get("id")}
    src.rooms = {r["id"]: r for r in b.get("rooms") or [] if r.get("id")}
    src.__dict__.pop("_footprints", None)


def _dry_state(cx: Ctx) -> dict:
    return {k: cx.src.building.get(k) for k in DRY_LISTS}


def _dry_put(cx: Ctx, state: dict) -> None:
    for k, v in state.items():
        if v is None:
            cx.src.building.pop(k, None)
        else:
            cx.src.building[k] = v
    _dry_sync(cx)


def dry_apply(cx: Ctx, v: dict) -> list:
    """An accepted proposal that builds, removes or adds is applied to the in-memory reading, by the function ``apply`` will use for it (round R4,
    cause 2, review fix B1): a wall, a removal of a wall, a room, an opening; so the proposals that follow are measured against the building
    the file makes, in the order it makes it. Returns the dry entries added (also in ``cx.dry``: ``{proposal, wall, level, op}``). The packet's
    files are never written; ``undry`` puts the reading back, whatever the dry run wrote."""
    from wenart.ingest import agent_build as AB

    e = v.get("effect") or {}
    if v["verdict"] == REJECTED or e.get("op") not in DRY_OPS or not v.get("changes_draft") or not e.get("level"):
        return []
    if e["op"] == "completion" and e.get("completion") != "hull_wall":
        return []
    b = cx.src.building
    if cx.dry_snap is None:
        cx.dry_snap = copy.deepcopy(_dry_state(cx))
    walls_before = {w["id"] for w in b.setdefault("walls", [])}
    rooms_before = {r["id"] for r in b.get("rooms") or []}
    dec = {"id": v["id"], "kind": v["kind"], "label": v.get("label"), "reason": v.get("message"), "message": v.get("message"), "effect": e,
           "model": None, "round": cx.round, "confidence": v.get("confidence")}
    lid = e["level"]
    if e["op"] == "line_role":
        out = AB.set_line_role(b, dec, cx.p, {lid: cx.src.decisions(lid)}, None)
    elif e["op"] == "room_add":
        out = AB.add_room(b, dec, cx.p, {lid: cx.src.decisions(lid)}, None)
    elif e["op"] == "completion":
        from wenart.ingest import agent_hull as AH

        out = AH.apply_hull(b, dec, cx.p, {lid: cx.src.decisions(lid)})
    else:
        out = AB.add_opening(b, dec, cx.p)
    if out.get("outcome") != "applied":
        _dry_sync(cx)
        return []
    _dry_sync(cx)
    now = {w["id"] for w in b["walls"]}
    entries = [{"proposal": v["id"], "wall": i, "level": lid, "op": "added"} for i in sorted(now - walls_before)]
    entries += [{"proposal": v["id"], "wall": i, "level": lid, "op": "removed"} for i in sorted(walls_before - now)]
    entries += [{"proposal": v["id"], "wall": r["id"], "level": lid, "op": "room"} for r in b.get("rooms") or [] if r["id"] not in rooms_before]
    if not entries:
        entries = [{"proposal": v["id"], "wall": e.get("target"), "level": lid, "op": e["op"]}]
    cx.dry += entries
    return entries


def hull_second_pass(cx: Ctx, done: dict) -> None:
    """Round S6 (review 3): the hull of a level is applied once more after the rest of the file, as ``apply_building`` does (``agent_hull.merge_passes``):
    a room a ``room_add`` of the file built is a room behind a line no label or room held at the first pass. Measured on the dry reading (the first
    pass and the rest stand in it), the two passes are the one effect the verdict carries (``effect.hull``); a verdict that had nothing to apply is
    ``changes_draft`` true when the second pass builds."""
    from wenart.ingest import agent_hull as AH

    for i in sorted(done):
        v = done[i]
        e = v.get("effect") or {}
        if v["verdict"] == REJECTED or e.get("op") != "completion" or e.get("completion") != "hull_wall" or not e.get("level") or "hull" not in e:
            continue
        lid = e["level"]
        dec = {"id": v["id"], "kind": v["kind"], "label": v.get("label"), "reason": v.get("message"), "message": v.get("message"), "effect": e,
               "model": None, "round": cx.round, "confidence": v.get("confidence")}
        h = e["hull"]
        first = {"outcome": h.get("outcome"), "message": v["message"], "changed": {k: list(h.get(k) or []) for k in ("walls", "rooms", "left_open", "labels_left")}}
        second = AH.apply_hull(cx.src.building, dec, cx.p, {lid: cx.src.decisions(lid)})
        _dry_sync(cx)
        merged = AH.merge_passes(first, second)
        ch = merged.get("changed") or {}
        e["hull"] = {"outcome": merged["outcome"], "walls": ch.get("walls") or [], "rooms": ch.get("rooms") or [],
                     "lines": list(h.get("lines") or []) + wall_lines(cx.src.building, (second.get("changed") or {}).get("walls") or []),
                     "left_open": ch.get("left_open") or [],
                     "labels_left": ch.get("labels_left") or []}
        if second.get("outcome") == "applied":
            v["changes_draft"] = True
            v["message"] += f"; after the rooms of the file, once more: {second['message']}"
            for c in v.get("checks") or []:
                if c.get("name") == "hull_gap_or_label_face":
                    c["ok"], c["value"] = True, {"walls": len(e["hull"]["walls"]), "rooms": len(e["hull"]["rooms"])}


def undry(cx: Ctx) -> None:
    """Put the reading back as the packet holds it: every list the dry run wrote is the snapshot taken before the first dry decision."""
    if cx.dry_snap is not None:
        _dry_put(cx, cx.dry_snap)
    cx.dry_snap = None
    cx.dry = []


def rests_on(cx: Ctx, rec: dict, v: dict) -> list:
    """The accepted proposals a verdict rests on: ``[{"proposal", "wall", "clean": <what the same check says without them>}]`` (round R4,
    cause 2). Measured, not assumed: the check runs again on the clean reading (everything the dry run wrote taken out) and the verdict rests on
    the dry decisions when it is then refused or another verdict; the walls named are those of its level that its geometry touches (a room's
    outline, an opening's place, a wall's end), else every dry wall of the level."""
    e = v.get("effect") or {}
    lvl = e.get("level")
    mine = [d for d in cx.dry if d["level"] == lvl and d["proposal"] != v["id"]] if lvl else \
        [d for d in cx.dry if d["proposal"] != v["id"]]
    if v["verdict"] == REJECTED or e.get("op") not in DRY_KINDS or not mine or cx.dry_snap is None:
        return []
    hold_state, hold_dry = _dry_state(cx), list(cx.dry)
    removed = {r["wall"]["id"]: r["wall"] for r in (cx.dry_snap.get("agent_removed_walls") or []) + (hold_state.get("agent_removed_walls") or [])
               if isinstance(r.get("wall"), dict)}
    walls = {d["wall"]: cx.src.walls.get(d["wall"]) or removed.get(d["wall"]) for d in hold_dry}
    _dry_put(cx, copy.deepcopy(cx.dry_snap))
    cx.dry = []
    try:
        clean = verdict_of(cx, rec)
    finally:
        _dry_put(cx, hold_state)                         # the dry reading back, the same records
        cx.dry = hold_dry
    if clean["verdict"] != REJECTED and (clean.get("effect") or {}).get("polygon") == e.get("polygon") and clean["verdict"] == v["verdict"]:
        return []
    from shapely.geometry import LineString, Point, Polygon

    geom = None
    if e.get("polygon"):
        geom = Polygon(e["polygon"]).buffer(0.0)
    elif e.get("place"):
        geom = Point(e["place"]).buffer(cx.p["opening_wall_reach_m"])
    elif e.get("line"):
        geom = LineString([tuple(q) for q in e["line"]]).buffer(cx.p["line_box_meet_reach_m"])
    out = []
    for d in mine:
        w = walls.get(d["wall"]) or {}
        line = LineString([tuple(w["start"]), tuple(w["end"])]) if w.get("start") and w.get("end") else None
        if line is not None and (geom is None or geom.buffer(float(w.get("thickness") or 0.2) / 2.0 + cx.p["line_wall_pad_m"]).intersects(line)):
            out.append({"proposal": d["proposal"], "wall": d["wall"], "op": d.get("op")})
    out = out or [{"proposal": d["proposal"], "wall": d["wall"], "op": d.get("op")} for d in mine]
    return [dict(x, clean=(clean["message"] if clean["verdict"] == REJECTED else "another verdict")) for x in out]


def verify_all(cx: Ctx, proposals: list, unpinned: Optional[Ctx] = None, unpinned_ids=()) -> dict:
    """The verdict of every proposal, ``{index: verdict}``, in the build order (``order``, ``tier_of``): the stacking anchors first (the stair vetoes
    see the registration they pin), then the walls, then the rest in the file's order. Round R4, cause 2: an accepted decision that builds,
    removes or adds (``dry_apply``) is applied to the reading in memory before the next proposal is measured, so a room, an opening or a
    later wall that rests on it is measured against the building the file makes, in the order ``apply`` makes it; the verdict says which accepted
    proposal it rested on (``effect.rests_on``, a line in the message) and what the check says without it. Nothing is written; ``undry`` puts
    the reading back before the anchors' turns are measured and at the end. Review pass 2 (smaller 3): a proposal whose id is in ``unpinned_ids`` (a
    stacking anchor inherited from the published file) is measured on ``unpinned``, the reading of this commit WITHOUT any agent decision: the packet's
    reading has the published pins applied, so the walls overlap there already and "does the move lift the overlap" is vacuous. Its effect says
    ``frame: unpinned``; it moves nothing in ``cx.pins`` (the packet's reading holds it already) and gives no turn (``pair_rotations``)."""
    done: dict = {}
    cx.dry, cx.dry_snap = [], None
    mirrored = False
    # (an anchor may come as a ``question_answer`` that answers a question as a stacking_anchor: the effect's op says what it is)
    for i, rec in sorted(enumerate(proposals), key=lambda x: tier_of(x[1], cx)):
        if not mirrored and tier_of(rec, cx) > 0:
            mirrored = True
            mirror_pairs(cx, done)                  # round R5 (cause 2): every anchor is measured; the pairs that say "a mirrored storey" are read now
            repin(cx, done)                         # review 1.2: the anchors it accepted pin their storeys for the proposals that follow
        on_unpinned = unpinned is not None and rec.get("id") in unpinned_ids
        done[i] = v = verdict_of(unpinned if on_unpinned else cx, rec)
        if on_unpinned and isinstance(v.get("effect"), dict):
            v["effect"]["frame"] = "unpinned"
            # what the packet's own reading calls these things (a thing the published file consumed is named by the reading without the decisions)
            v["effect"]["pointed"] = dict(PT.pointed(unpinned.src, rec["points_at"]), **PT.pointed(cx.src, rec["points_at"]))
        elif (v.get("effect") or {}).get("op") == "stacking_anchor" and v["verdict"] != REJECTED:
            cx.pins = compose_pins([done[k] for k in sorted(done) if (done[k].get("effect") or {}).get("frame") != "unpinned"], cx.p, cx.src)
        if tier_of(rec, cx) >= 1 and v["verdict"] != REJECTED and not on_unpinned:
            rest = rests_on(cx, rec, v)
            if rest:
                v["effect"]["rests_on"] = rest
                ids = sorted({x["proposal"] for x in rest})
                v["message"] += (f" [rests on the accepted proposal(s) {', '.join(ids)}: the wall(s) {', '.join(sorted({x['wall'] for x in rest if x['wall']}))} "
                                 f"they build or remove; without them: {rest[0]['clean']}]")
            dry_apply(cx, v)
    hull_second_pass(cx, done)
    elevation_changes_pass(cx, done)
    undry(cx)
    if not mirrored:
        mirror_pairs(cx, done)
        repin(cx, done)
    pair_rotations(cx, done)
    supersede_inherited(cx, done)                   # round R9 (cause 3): a shift-only anchor of two upper storeys that the mirrors to the lower storey contradict
    return done


def elevation_changes_pass(cx: Ctx, done: dict) -> None:
    """Review S13 pass 6: ``changes_draft`` of an accepted ``elevation_feature`` is True only for a decision that changes the reading (apply's own
    function builds it: outcome ``applied``); one that apply only records (a band, a balcony, a roof line, a ground or a spring that is written but
    not built) leaves the draft as it is. Measured on a copy of the packet's reading with the elevation decisions of this file, in the file's order."""
    from wenart.ingest import agent_reading as AR
    from wenart.reading_agent import apply as AP
    from wenart.reading_agent import shape as SH

    todo = [v for _i, v in sorted(done.items()) if v.get("kind") == "elevation_feature" and v.get("verdict") != REJECTED and isinstance(v.get("effect"), dict)]
    if not todo:
        return
    rows = AP.decisions_of({"verdicts": todo, "round": getattr(cx, "round", 0) or 0, "model": "reader"})
    pins = {"decisions": rows, "model": "reader", "round": getattr(cx, "round", 0) or 0}
    outs = {o["id"]: o for o in AR.apply_building(copy.deepcopy(cx.src.building), pins, None, None)}
    # review S13 pass 8 M1: the sheets stage takes the pitch only when EVERY floor is assumed (``agent_reading.storeys_all_assumed``, its own test)
    all_assumed = AR.storeys_all_assumed(("section" if SH.is_measured(lv) else None) for lv in cx.src.building.get("levels") or [])
    pitch = AR.elevation_pitch(pins) if all_assumed else None       # review S13 pass 7: a storey line is applied by the sheets stage, not by apply_building: it changes the draft
    for v in todo:                         # when the stage's own pitch takes it (assumed floors, not drawn ones) and its own verdict says the floor moves
        if (v.get("effect") or {}).get("feature") == "storey_line":
            v["changes_draft"] = bool(v.get("changes_draft")) and bool(pitch) and v["id"] in pitch["decisions"]
            continue
        o = outs.get(v["id"])
        v["changes_draft"] = bool(o is not None and o["outcome"] == "applied")


def repin(cx: Ctx, done: dict) -> None:
    """``cx.pins`` from every accepted anchor of ``done`` (the pins are composed again after ``mirror_pairs`` turned rejected anchors into inferred ones)."""
    cx.pins = compose_pins([done[k] for k in sorted(done) if (done[k].get("effect") or {}).get("frame") != "unpinned"], cx.p, cx.src)


def is_reference_level(cx: Ctx, level: str) -> bool:
    """The level whose region is the reading's reference plan (it is not moved by any anchor)."""
    rid = cx.src.level_region(level)
    return ((cx.src.regions.get(rid or "") or {}).get("registration") or {}).get("method") == "reference"


def packet_centre(cx: Ctx, e: dict, side: str, level: str):
    """Where the thing of an anchor's ``side`` (``a`` or ``b``) lies in the frame of THIS packet's reading (``cx``: the published pins applied), from
    the place the anchor records in the drawing (``anchor_<side>.at``, source units) and the level's transform in ``cx``; None without one. The centres
    of an inherited anchor (``effect.centres_m``) are measured on the reading WITHOUT the agent's decisions (``frame: unpinned``): the pins of this
    round are composed on the packet's frames, so the two must not be mixed (review of 12 Dec 2026, finding 1)."""
    at = (e.get("anchor_" + side) or {}).get("at")
    c = cx.src.to_building(level, at) if at else None
    return tuple(c) if c else None


def supersede_inherited(cx: Ctx, done: dict) -> None:
    """Round R9 (cause 3): an inherited stacking anchor (``frame: unpinned``: measured on the reading without the agent's decisions) between two
    storeys that the pins of this file place by OTHER anchors (each one pinned, or the reference plan), where at least one of the two is placed
    MIRRORED. Its two things are laid in ONE frame, the packet's (``packet_centre``), and moved by the composed pins (``compose_pins``: each storey on
    the lower storey, the mirror included). When they lie over ``anchor_supersede_m`` apart the anchor, a shift only, disagrees with the placement the
    pins give: it is SUPERSEDED, recorded and not applied (``effect.superseded``: the ids of the anchors whose pins supersede it, the gap, the reason;
    ``changes_draft`` false; the message says so). An anchor that is a storey's only placement is never superseded (nothing else places that storey),
    nor one the pins confirm. A record of an earlier run is measured again, and what it changed is undone first."""
    from wenart.sheets import register as RG

    used: dict = {}
    compose_pins([done[k] for k in sorted(done) if (done[k].get("effect") or {}).get("frame") != "unpinned"], cx.p, cx.src, used=used)
    for i in sorted(done):
        v = done[i]
        e = v.get("effect") or {}
        if e.get("op") != "stacking_anchor" or e.get("frame") != "unpinned":
            continue
        old = e.pop("superseded", None)
        if old:                                                      # undo what the earlier run did before measuring again
            v["changes_draft"] = bool(old.get("changes_draft_was", v.get("changes_draft")))
            if old.get("note") and old["note"] in (v.get("message") or ""):
                v["message"] = v["message"].replace(old["note"], "")
        if v.get("verdict") == REJECTED or len(e.get("levels") or []) != 2:
            continue
        la, lb = e["levels"]
        keys = [(lv, (e.get("anchor_" + sd) or {}).get("region") or lv) for sd, lv in (("a", la), ("b", lb))]
        # a variant region of a level is placed by its own anchors and has its own transform (``Source.frame`` is the level's main region only):
        # an anchor on one is never measured in the wrong frame, and it counts as placed only by an anchor of that region
        if any(rg != lv and rg != cx.src.level_region(lv) for lv, rg in keys):
            continue
        if not all(k in used or is_reference_level(cx, k[0]) for k in keys):
            continue
        pa_, pb_ = cx.pins.get(la), cx.pins.get(lb)
        if not any(getattr(x, "flip_axis_deg", None) is not None for x in (pa_, pb_)):
            continue
        ca, cb = packet_centre(cx, e, "a", la), packet_centre(cx, e, "b", lb)
        if ca is None or cb is None:
            continue
        a = RG.pin_point(pa_ if pa_ is not None else (0.0, 0.0), ca)
        b = RG.pin_point(pb_ if pb_ is not None else (0.0, 0.0), cb)
        gap = math.hypot(a[0] - b[0], a[1] - b[1])
        if gap <= cx.p["anchor_supersede_m"]:
            continue
        by = sorted({x for k in keys for x in used.get(k, [])})
        why = (f"its two things lie {gap:.2f} m apart under the pins that {', '.join(by)} give {la} and {lb} on the lower storey "
               f"(over {cx.p['anchor_supersede_m']:.2f} m; a mirror is no shift): it is a shift only")
        note = f"; superseded by {', '.join(by)}: {why}; recorded, not applied"
        e["superseded"] = {"by": by, "gap_m": r3(gap), "why": why, "note": note, "changes_draft_was": bool(v.get("changes_draft"))}
        v["changes_draft"] = False
        v["message"] = (v.get("message") or "") + note


def anchor_ids_agree(cx: Ctx, unp: Ctx, recs: list) -> dict:
    """``{rec id: why}`` of the inherited anchors whose ids are not the same thing in the two readings: the ids were mapped on the packet's reading
    (pinned), the anchor is measured on the unpinned one by the same ids, and that a stair is ``f_L1_004`` in both is no given. Each id must resolve in
    both to a thing of the same kind and level at the same place in the drawing's frame (``pointed.agrees``)."""
    out = {}
    for r in recs:
        for ref in r["points_at"]:
            a, b = PT.signature(cx.src, ref), PT.signature(unp.src, ref)
            if a and b and PT.agrees(a, b, cx.p) is True:
                continue
            out[r["id"]] = (f"{ref} is not the same thing in the reading without the agent's decisions ("
                            + ("no such thing there" if not b else "no such thing in this reading" if not a else
                               f"a {a.get('kind')} at {a.get('at')} here, a {b.get('kind')} at {b.get('at')} there") + "): the anchor cannot be measured there")
            break
    return out


def _head():
    """The code's commit (short, 8 characters), None when git cannot say. A few lines of ``subprocess`` and nothing else: ``verify`` is imported by
    the fingerprinted stages' closure, and a heavier import here grew it (review pass 2, finding C)."""
    import subprocess

    try:
        out = subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], cwd=str(REPO), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return (out.stdout.strip() or None) if out.returncode == 0 else None


def _same_commit(a, b) -> bool:
    """Two short commit ids name one commit (one is the prefix of the other; an unknown one never matches)."""
    a, b = str(a or "").strip(), str(b or "").strip()
    return bool(a) and bool(b) and a != "unknown" and b != "unknown" and (a.startswith(b) or b.startswith(a))


def baseline_feedback_md(rec: dict) -> str:
    """The lines of ``feedback.md`` (and of ``apply.md``) that say the baseline of the anchors could not be made (review pass 1 of round R6, finding 3)."""
    lines = ["", "## The reading without the agent's decisions could not be made", "",
             f"- why: {rec.get('why')}",
             f"- the packet's reading is of commit {rec.get('packet_commit') or 'unknown'}, this code is {rec.get('code_commit') or 'unknown'}"
             + ("" if rec.get("same_commit") else " (NOT the same code: make the packet again at this commit)"),
             f"- anchors kept as the published file measured them, NOT measured again on this packet and labelled inferred: "
             f"{', '.join(k['standing'] + ' (round ' + str(k['measured_round']) + ')' for k in rec.get('anchors_kept_not_measured_again') or []) or 'none'}",
             f"- anchors recorded only (never measured): {', '.join(rec.get('anchors_recorded_only') or []) or 'none'}", ""]
    return "\n".join(lines) + "\n"


def consumed_ids_agree(unp: Ctx, recs: list, known: dict, p: dict) -> dict:
    """``{rec id: why}`` of the inherited decisions on consumed things whose ids are not the same thing in the reading without the agent's decisions: each
    id must resolve there, and where the published file recorded the place it had (``effect.pointed``) agree with it (``pointed.agrees``)."""
    out = {}
    for r in recs:
        for ref in r["points_at"]:
            b, old = PT.signature(unp.src, ref), known.get(ref)
            if b and (not old or PT.agrees(old, b, p) is not False):
                continue
            out[r["id"]] = (f"{ref} is " + ("no thing of the reading without the agent's decisions" if not b else
                                          f"not where the decision saw it (a {b.get('kind')} at {b.get('at')} there, {old.get('at')} then)") + ": it is not measured again")
            break
    return out


def unpinned_ctx(packet, project: str, projects_dir, cx: Ctx, questions: list) -> tuple:
    """``(Ctx, how)`` over the reading of this commit WITHOUT any agent decision (``<packet>/unpinned/``, the very baseline ``gate`` compares
    with, reused while its commit equals the packet reading's; made by the ingest when it is not there), or ``(None, why)`` when it cannot be
    made (the packet's reading is of another commit than this code, no converter): the anchors are then measured on the packet's reading as
    before and say so."""
    from wenart.reading_agent import gate as GT

    try:
        folder, how = GT.unpinned_reading(Path(packet), project, Path(packet) / "reading", projects_dir)
        src = Source.open(project, folder, projects_dir)
        src.images, src.packet = cx.src.images, cx.src.packet
        src.ensure_converted()
    except Exception as exc:  # noqa: BLE001 - no baseline, no measurement against it: said in the verdict, never an acceptance in silence
        return None, f"the reading without the agent's decisions could not be made: {type(exc).__name__}: {str(exc)[:160]}"
    return Ctx(src, cx.draft, questions, cx.p), f"{how}: {Path(folder).name}"


def wall_lines(building: dict, ids) -> list:
    """``[[[x, y], [x, y]], ...]``: the end points of the walls ``ids`` of ``building`` (what a hull closure stands on, the place and not the counter id)."""
    byid = {w.get("id"): w for w in building.get("walls") or []}
    return [[[round(float(q), 3) for q in byid[i]["start"][:2]], [round(float(q), 3) for q in byid[i]["end"][:2]]] for i in ids if i in byid]


def same_lines(a: list, b: list, tol: float) -> bool:
    """Two lists of wall lines hold the same closures: as many, and each of one has one of the other with both ends within ``tol`` (either way round)."""
    if len(a) != len(b):
        return False
    rest = list(b)
    for (p0, p1) in a:
        hit = next((k for k, (q0, q1) in enumerate(rest)
                    if (math.dist(p0, q0) <= tol and math.dist(p1, q1) <= tol) or (math.dist(p0, q1) <= tol and math.dist(p1, q0) <= tol)), None)
        if hit is None:
            return False
        rest.pop(hit)
    return True


def _compare_hull(v: dict, out: dict, lines: Optional[list] = None, tol: float = 0.05) -> Optional[dict]:
    """The hull verdict ``v`` against the outcome ``out`` that apply's own function gave the same decision on the draft: ``None`` when they agree
    (the same closures: by their places within ``tol``, the counter ids are no evidence; the same rooms), else the hull effect as apply builds it
    (with the end points of its walls in ``lines``)."""
    ch = out.get("changed") or {}
    mine = {"outcome": out["outcome"], "walls": sorted(ch.get("walls") or []), "rooms": sorted(ch.get("rooms") or []), "left_open": ch.get("left_open") or [],
            "labels_left": ch.get("labels_left") or [], "lines": lines or []}
    was = (v.get("effect") or {}).get("hull") or {}
    here = was.get("lines")
    walls_agree = same_lines(here, mine["lines"], tol) if here is not None and lines is not None else sorted(was.get("walls") or []) == mine["walls"]
    if walls_agree and len(was.get("rooms") or []) == len(mine["rooms"]):
        return None
    return mine


APPLY_CHECKS = {"completion": _compare_hull}      # the ops of ``DRY_OPS`` that have a measure against apply's own build, the hull first (the others follow, one by one)


def apply_check(cx: Ctx, unp: Optional[Ctx], verdicts: list, n: int, model=None, note: str = "") -> list:
    """Review 4 (UL823): a dry apply on the packet's reading cannot see what apply builds on the DRAFT (this commit's reading without any decision of the
    agent plus the file in tier order): the packet's reading holds the published run's walls, joined end to end where the draft's stand apart, so a hull
    that closes two slits there 'has nothing to apply'. ``apply_building`` (apply's own function) runs on a copy of the unpinned reading ``unp`` with this
    file's accepted decisions of the levels measured, and each verdict whose op is in ``APPLY_CHECKS`` is compared with the outcome of its decision; on a
    difference the verdict takes apply's measurement (the effect, the message, ``changes_draft``). A level a pin of the file moves by more than
    ``apply_check_pin_m`` is not checked (the unpinned frame is not the frame the effects hold). Returns the ids of the verdicts that changed. With no
    unpinned reading (``unp`` None) a verdict that would say 'nothing to apply' says that it was not measured against apply's build (``note``)."""
    from wenart.blender import complete as C
    from wenart.ingest import agent_reading as AR
    from wenart.reading_agent import apply as AP

    p = cx.p
    todo = [v for v in verdicts if v["verdict"] != REJECTED and (v.get("effect") or {}).get("op") in APPLY_CHECKS and (v.get("effect") or {}).get("level")
            and ((v["effect"].get("op") != "completion") or v["effect"].get("completion") == "hull_wall")]
    if not todo:
        return []
    # the levels the file's anchors actually move (``compose_pins``: the upper plan of an anchor, a plan on the stairs of it): the unpinned reading is not their frame
    moved = {lv for lv, sh in compose_pins(verdicts, p, cx.src).items()
             if not isinstance(sh, tuple) or math.hypot(float(sh[0]), float(sh[1])) > p["apply_check_pin_m"]}
    levels = {v["effect"]["level"] for v in todo} - moved
    for v in todo:
        if v["effect"]["level"] in moved:
            v["checks"] = list(v.get("checks") or []) + [chk("measured_as_apply_builds_it", False, v["effect"]["level"], None, "the level is moved by a pin of this file")]
    if not levels or unp is None:
        if unp is None:
            for v in todo:
                if v["effect"]["level"] in levels:
                    v["message"] += f" [not measured as apply builds it on the draft: {note or 'the reading without the agent decisions is not available'}]"
        return []
    rows = AP.decisions_of({"verdicts": [v for v in verdicts if (v.get("effect") or {}).get("level") in levels], "round": n, "model": model})
    ub = copy.deepcopy(unp.src.building)
    decisions = {lv: unp.src.decisions(lv) for lv in levels}
    outs = {o["id"]: o for o in AR.apply_building(ub, {"decisions": rows, "model": model, "round": n}, None, None, decisions)}
    changed = []
    for v in todo:
        o = outs.get(v["id"])
        if o is None or v["effect"]["level"] not in levels or o["outcome"] not in ("applied", "confirmed"):
            continue
        mine = APPLY_CHECKS[v["effect"]["op"]](v, o, wall_lines(ub, (o.get("changed") or {}).get("walls") or []), float(C.params()["hull_join_m"]))
        if mine is None:
            continue
        v["effect"]["hull_packet_reading"] = v["effect"].get("hull")
        v["effect"]["hull"] = mine
        v["changes_draft"] = bool(mine["walls"] or mine["rooms"]) or bool(v.get("changes_draft"))
        lead = re.match(r"^\[inherited from [^\]]*\] ", v["message"])           # the prefix of a decision of the published file stays
        v["message"] = ((lead.group(0) if lead else "") + f"{v['effect']['level']}: {o['message']} [measured as apply builds it on this commit's draft; the packet's reading differs there: "
                        f"the dry measure on it found {len((v['effect'].get('hull_packet_reading') or {}).get('walls') or [])} wall(s) to close]")
        if o.get("carried_detail"):            # round S19: the levels that copy this one take the same hull (``agent_carry``)
            from wenart.ingest import agent_carry as AC

            v["message"] += f" [levels reached: {AC.reached_text(o)}]"
        v["checks"] = list(v.get("checks") or []) + [chk("measured_as_apply_builds_it", True, {"walls": len(mine["walls"]), "rooms": len(mine["rooms"])}, None,
                                                         "apply's own function on the draft built what this verdict says")]
        changed.append(v["id"])
    return changed


def verify(project: str, packet, proposals, out, projects_dir=None, round_n: Optional[int] = None, reader_packet=None,
           allow_unnamed_packet: bool = True, published=None, commit_mismatch: Optional[dict] = None) -> dict:
    """Measure ``proposals`` (a path) against the packet; write ``verdicts.json``, ``feedback.md`` and the log into ``out``. Review of
    10 Dec 2026 (B4): the file is bound to the packet by its fingerprint (``ident.bind``): a file written for another packet is refused
    whole, unless ``reader_packet`` (the folder of the packet the reader looked at) lets the question and finding ids be mapped by print.
    A file with no ``packet`` field is refused when ``allow_unnamed_packet`` is False (the command line's default, pass 2)."""
    packet, out = Path(packet), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    src = Source.from_packet(packet, projects_dir)
    draft = read_json(packet / "draft.json")
    qs = (read_json(packet / "questions.json") or {}).get("questions") or []
    p = params()
    rejected_whole: list = []
    doc = None
    try:
        doc = SC.load(proposals)
    except SC.Rejected as exc:
        rejected_whole = exc.problems
    if doc is not None and doc["project"] != project:
        rejected_whole = [f"line 1: project is {doc['project']!r}, this packet is of {project}"]
        doc = None
    identity_rec = None
    if doc is not None:
        old = IDENT.of_folder(reader_packet) if reader_packet else None
        doc, identity_rec, bad = IDENT.bind(doc, IDENT.of_folder(packet), old, p, allow_unnamed_packet)
        if bad:
            rejected_whole, doc = bad, None
    n = round_n or (doc or {}).get("round") or 1
    verdicts: list = []
    baseline_unavailable = None
    if doc is not None:
        src.ensure_converted()
        cx = Ctx(src, draft, qs, p)
        cx.round = n
        standing = ST.load(packet, project, published)
        cx.standing = {it["id"]: it for it in standing.get("standing") or []}
        vetoes = {r["points_at"][0]: r for r in doc["proposals"] if r.get("kind") == "standing_veto" and r.get("points_at")}
        inh_recs, inh_metas, skipped = ST.inheritable(cx, standing, doc["proposals"], vetoes)
        anchors = {r["id"] for r in inh_recs if r["kind"] == "stacking_anchor"}
        # review pass 1 of round R6 (finding 9): a decision whose target the published file consumed (a merge, a wall taken out) is no thing of the
        # packet's reading; it is measured on the reading without the agent's decisions like the anchors, not carried as it stands
        consumed = {m["rid"] for m in inh_metas if m.get("consumed") and m["rec"] is not None and m["rid"] not in anchors}
        unp, unp_note = (unpinned_ctx(packet, project, projects_dir, cx, qs) if anchors or consumed else (None, None))
        kept_unmeasured: list = []
        packet_commit = draft.get("reading_commit")
        if unp is not None:
            lost = anchor_ids_agree(cx, unp, [r for r in inh_recs if r["id"] in anchors])       # review pass 3, smaller 4: the ids name the same things in both readings
            lost.update(consumed_ids_agree(unp, [r for r in inh_recs if r["id"] in consumed], PT.known_places([it["decision"] for it in standing.get("standing") or []]), cx.p))
            for m in inh_metas:
                if m["rid"] in lost:
                    skipped.append({"standing": m["standing"], "from": m["from"], "round": m["round"], "how": "dropped", "why": lost[m["rid"]]})
            inh_recs = [r for r in inh_recs if r["id"] not in lost]
            inh_metas = [m for m in inh_metas if m["rid"] not in lost]
            anchors -= set(lost)
            consumed -= set(lost)
        consumed_all = set(consumed)
        done = verify_all(cx, list(doc["proposals"]) + inh_recs, unp, anchors | consumed)
        verdicts = [done[i] for i in range(len(doc["proposals"]))]
        by_rec = {r["id"]: done[len(doc["proposals"]) + k] for k, r in enumerate(inh_recs)}
        for meta in inh_metas:
            v = ST.mark(by_rec[meta["rid"]] if meta["rec"] is not None else ST.kept_verdict(meta), meta)
            if meta["rec"] is not None and meta["rec"]["kind"] == "stacking_anchor":
                if unp is None:
                    # review pass 3, smaller 2: an anchor nobody could measure at this commit is RECORDED ONLY (the pipeline pins an anchor only when
                    # the drawn walls measured it: ``effect.measured``), whatever the pinned reading says about walls that already overlap.
                    # Round R6 (cause 2, real13 round 5: the baseline ran at another commit, so the two published L3-L4 anchors, measured on 66 and 42
                    # drawn walls in round 4, were turned into records and L4 stood 2.95 m off): a decision the published file MEASURED is not turned
                    # into a record by a failure to measure it again. Its own record stands, in the frame it was measured in (the unpinned reading of
                    # its round: shift, centres, overlap, ``measured``), and says that it was not measured again; the pinned frames of this packet
                    # say nothing of it (the shift there is 0 m, the pin is in them already)
                    old = meta["decision"].get("effect") or {}
                    if (old.get("op") == "stacking_anchor" and old.get("measured") is True and old.get("shift_m") and old.get("centres_m")
                            and v["verdict"] != REJECTED):
                        # review pass 1 of round R6 (finding 1): only a decision this packet does not refute keeps its record; a refuted anchor stays
                        # refused. Finding 3: the kept measure is a measure of ANOTHER packet, so it is labelled inferred (not measured on this
                        # packet) and carries the round and the commit it was made at
                        v["effect"] = dict(old, frame="unpinned", unpinned_unavailable=str(unp_note), measured_round=meta["round"],
                                           measured_commit=standing.get("published_commit"), measured_on_this_packet=False)
                        v["verdict"], v["label"] = INFERRED, "inferred"
                        v["changes_draft"] = bool(meta["decision"].get("changes_draft", True))
                        v["message"] += (f" [not measured again against the reading without the agent's decisions ({unp_note}): the measure of round "
                                         f"{meta['round']} (published file of round {standing.get('published_round')}, commit "
                                         f"{standing.get('published_commit') or 'unknown'}) stands, in the frame it was made in; labelled inferred]")
                        v["checks"] = list(v.get("checks") or []) + [chk("measured_on_the_unpinned_reading", True, None, None,
                                                                        f"the published measure stands, not measured on this packet: {unp_note}")]
                        kept_unmeasured.append({"id": v["id"], "standing": meta["standing"], "measured_round": meta["round"]})
                    else:
                        v["message"] += f" [not measured against the reading without the agent's decisions, so recorded only: {unp_note}]"
                        if isinstance(v.get("effect"), dict):
                            # one effect shape for both branches (review pass 2, finding A): what the contract of an anchor kept without a new measure asks
                            v["effect"].update(measured=False, unpinned_unavailable=str(unp_note), frame="unpinned", measured_on_this_packet=False)
                        v["checks"] = list(v.get("checks") or []) + [chk("measured_on_the_unpinned_reading", False, None, None, str(unp_note))]
                else:
                    v["checks"] = list(v.get("checks") or []) + [chk("measured_on_the_unpinned_reading", True, None, None, str(unp_note))]
            if meta.get("consumed") and meta["rid"] in consumed_all:
                if unp is None:
                    # no baseline: the published decision stands as it was, labelled inferred (not measured on this packet), and the file says so
                    v = ST.mark(ST.kept_verdict(meta), meta)
                    v["verdict"], v["label"] = (INFERRED, "inferred") if meta["decision"].get("verdict") != REJECTED else (REJECTED, None)
                    v["message"] += (f" [not measured again: the reading without the agent's decisions could not be made ({unp_note}); the decision of round "
                                     f"{meta['round']} stands as it was, labelled inferred; it consumed {', '.join(meta['consumed'])}]")
                    v["effect"] = dict(v["effect"], frame="unpinned", unpinned_unavailable=str(unp_note), measured_on_this_packet=False)
                    kept_unmeasured.append({"id": v["id"], "standing": meta["standing"], "measured_round": meta["round"], "kind": meta["kind"]})
                else:
                    v["checks"] = list(v.get("checks") or []) + [chk("measured_on_the_unpinned_reading", True, None, None, str(unp_note))]
            if meta["rec"] is None and isinstance(v.get("effect"), dict):
                v["effect"] = dict(v["effect"], pointed=PT.pointed(cx.src, v["points_at"]))
            verdicts.append(v)
            if v["verdict"] == REJECTED:
                skipped.append({"standing": meta["standing"], "from": meta["from"], "round": meta["round"], "how": "dropped",
                                "why": "it no longer fits the drawing: " + v["message"][:240]})
        supersede_inherited(cx, dict(enumerate(verdicts)))        # round R9 (cause 3): after the standing marks (they set ``changes_draft``) and for the anchors kept as they were
        # review 4 (UL823): what a hull would build is also measured as apply builds it, on the draft (no decision of the agent) with this file
        if any(v["verdict"] != REJECTED and (v.get("effect") or {}).get("op") in APPLY_CHECKS for v in verdicts):
            apply_unp, apply_note = (unp, unp_note) if unp is not None else unpinned_ctx(packet, project, projects_dir, cx, qs)
            apply_check(cx, apply_unp, verdicts, n, (doc or {}).get("model"), str(apply_note or ""))
        if (anchors or consumed_all) and unp is None:
            baseline_unavailable = {"why": str(unp_note), "packet_commit": packet_commit, "code_commit": _head(),
                                    "same_commit": _same_commit(packet_commit, _head()),
                                    "anchors_kept_not_measured_again": kept_unmeasured,
                                    "anchors_recorded_only": [m["standing"] for m in inh_metas if m["rec"] is not None
                                                              and m["rec"]["kind"] == "stacking_anchor"
                                                              and m["standing"] not in {k["standing"] for k in kept_unmeasured}]}
        standing_rec = {"published_round": standing.get("published_round"), "items": len(cx.standing),
                        "inherited": sum(1 for v in verdicts if v.get("inherited") and v["verdict"] != REJECTED), "skipped": skipped}
    counts = Counter(v["verdict"] for v in verdicts if not v.get("inherited"))
    answered = {ref for v in verdicts if not v.get("inherited") for ref in v["points_at"]} | {(v.get("effect") or {}).get("question") for v in verdicts
                                                                    if v["verdict"] != REJECTED and not v.get("inherited")}
    result = {"version": VERDICTS_VERSION, "project": project, "round": n, "model": (doc or {}).get("model"),
              "reading_commit": draft.get("reading_commit"), "packet_source": draft.get("source"), "packet_identity": identity_rec,
              "documents": draft.get("documents") or {}, "rejected_whole": rejected_whole, "counts": {k: counts.get(k, 0) for k in VERDICTS}, "verdicts": verdicts,
              "standing": standing_rec if doc is not None else None,
              "baseline_unavailable": baseline_unavailable, "commit_mismatch_allowed": commit_mismatch}
    write_json(out / VERDICTS_NAME, result)
    fb = feedback_md(project, n, doc, [v for v in verdicts if not v.get("inherited")], rejected_whole, draft, qs, answered)
    if baseline_unavailable:
        fb += baseline_feedback_md(baseline_unavailable)
    if doc is not None and standing_rec["items"]:
        fb += standing_feedback_md(standing_rec, verdicts)
    if identity_rec and not rejected_whole:
        fb += ("\n## Packet identity\n\n" + (identity_rec.get("why") or (
            "the file's packet fingerprint matches this packet" if identity_rec.get("match") else
            f"the file was written for another packet: {len(identity_rec['remapped'])} id(s) mapped by their text "
            f"({', '.join(f'{a} -> {b}' for a, b in list(identity_rec['remapped'].items())[:8])}), {len(identity_rec['gone'])} with no counterpart")) + "\n")
    (out / FEEDBACK_NAME).write_text(fb, encoding="utf-8")
    if doc is not None:
        write_log(out, project, doc, verdicts, n)
    return result
