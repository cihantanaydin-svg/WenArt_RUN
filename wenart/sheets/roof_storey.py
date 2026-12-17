"""The roof storey the drawings name (round S17, 17 Dec 2026; diagnosis D21 row 26-2 / R2: real26's sections print a roof storey at
its floor mark on the mark line with its name beside it, and the model had no such storey: about 3.5 m of a 17.9 m building).

What: ``read(detail, storey_el, heights, levels, plans, file_rel) -> dict | None``: the ``roof_storey`` record of the storeys
block of ``sheets.json`` (``storeys.roof_storey``; the building carries it in ``level_inference.storeys``).

A roof storey is read when

- a section names it: a text of the roof-storey class (``levels.level_of`` kind attic: 'ÇATI KATI', 'Ç.A.P.', 'ÇATI A. PİYESİ',
  attic ...) stands on the section's mark line and ``levels.storey_elevations`` gave it a floor mark (``detail["top"]``), and
- that mark is a storey's: it stands on a floor line of the section or is printed in both columns of the section, and at least
  ``roof_storey_min_rise_m`` over the floor of the top storey the plans draw.

A mark above the top storey that fails either test (a parapet, a tower's top, a ridge: no name, no floor line) is no storey:
the record is not written (the marks stay roof marks: ``roof.roof_top.marks_above``). A name without a floor line or
repeated mark is written as ``status: rejected`` with the reason; the name of a roof space's floor ('ÇATI ARASI DÖŞEMESİ') is
written as ``status: roof_space`` (listed, never built); a name of the roof-terrace class ('TERAS KATI', 'DACHTERRASSE': the open top
of the building) is ``status: roof_terrace`` (listed, never built; a plan that draws it is its level). A plan of the storey is
checked first (``from_plan``): a drawn plan needs no floor line and no rise.

``status`` is ``from_plan`` when a plan of the roof storey is read (its level is a plan's level: nothing is inferred),
``inferred`` when no plan is read: the ingest stage (``wenart.ingest.roof_storey``) builds the level as the top storey's outline,
cut to the roof's footprint where a roof plan gives one, with its core, no windows and one attic space; every element is
``inferred`` with this record as its evidence.

Why: the sections and elevations draw and name the storey; reading it as a flat slab with a parapet over the storey below
removed the attic's volume, its walls and its roof.

How: pure on the readings the sheets stage already made; thresholds ``ROOF_STOREY_BUILTIN`` over the ``roof:`` block of
``defaults.yaml`` (``params()``, pinned by a test). No word of any language here: the class of the name is
``levels.level_of`` (the label table).
"""
from __future__ import annotations

from typing import Optional

from wenart import building as B

ROOF_STOREY_BUILTIN = {
    "roof_storey_min_rise_m": 1.5,       # the roof storey's floor mark stands at least this far over the top drawn storey's (levels.SECTION_STOREY_MIN_M)
}


def params() -> dict:
    """``ROOF_STOREY_BUILTIN`` over the ``roof:`` block of ``defaults.yaml`` where PyYAML and the file are there."""
    out = dict(ROOF_STOREY_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        block = (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("roof") or {}
        out.update({k: type(ROOF_STOREY_BUILTIN[k])(v) for k, v in block.items() if k in ROOF_STOREY_BUILTIN})
    except (ImportError, OSError, ValueError, TypeError):
        pass
    return out


def _ev(file_rel: str, region_id, entity, rule: str, text: Optional[str] = None, method: str = "vector",
        confidence: float = 1.0) -> dict:
    ev = {"file": file_rel or "", "page": 1, "layer": None, "entity": entity, "method": method, "confidence": confidence,
          "rule": rule, "region_id": region_id}
    if text is not None:
        ev["text"] = text
    return ev


def _floor_z_of(heights: Optional[dict], level_id: str) -> Optional[float]:
    for h in (heights or {}).get("levels") or []:
        if h.get("level_id") == level_id and isinstance(h.get("floor_z"), dict) and h["floor_z"].get("value") is not None:
            return float(h["floor_z"]["value"])
    return None


def read(detail: Optional[dict], storey_el: Optional[dict], heights: dict, levels: list, plans: list,
         file_rel: Optional[str] = None, params_: Optional[dict] = None) -> Optional[dict]:
    """The module docstring. ``detail``: what ``levels.storey_elevations`` recorded for the roof storey (None: no section names
    one); ``storey_el``: its ``{order | "top": printed floor mark}``; ``heights``: the ``heights`` block; ``levels``: ``[{"id",
    "order", "kind"}]`` of the plan levels; ``plans``: the read plan regions (with ``level``)."""
    from wenart.sheets import levels as LV

    p = params_ or params()
    top = (detail or {}).get("top")
    if not top or not storey_el or "top" not in storey_el:
        return None
    mark = float(storey_el["top"])
    named = LV.storey_name_of(top["text"])
    base_levels = [lv for lv in levels or [] if not lv.get("base_level_id")]
    drawn_attic = [r for r in plans or [] if (getattr(r, "level", None) or {}).get("kind") in ("attic", "roof_terrace")]
    nums = {o: float(e) for o, e in storey_el.items() if o != "top"}
    # the storey under it is the top plan level of the stack (a drawn terrace level counts), never only a level a section names
    top_order = max((lv["order"] for lv in base_levels if lv.get("order") is not None and lv.get("kind") != "attic"), default=None)
    ev_name = _ev(file_rel, top["region_id"], top["entity"], "roof_storey_name", text=top["text"])
    rec = {"kind": "roof_storey", "status": None, "level_id": None, "order": None, "label": None,
           "below_level_id": None, "floor_mark": round(mark, 3), "floor_z": None, "rise_m": None,
           "named_by": {"region_id": top["region_id"], "text": top["text"], "entity": top["entity"]},
           "floor_line": {"on_line": bool(top.get("on_line")), "repeated": bool(top.get("repeated"))},
           "plan_region": None, "evidence": [ev_name], "reason": None}
    if named is None:
        # the section's name is the floor of a roof space ('ÇATI ARASI DÖŞEMESİ'), not a storey's name: listed, never built
        rec.update(status="roof_space", reason=f"'{top['text']}' names the floor of a roof space, not a storey: listed, no level is built")
        return rec
    rec["label"] = named.label
    if drawn_attic:
        # a plan that draws the roof storey is that storey (checked before the lone-mark and rise tests, which judge a section's
        # mark alone: a drawn plan needs neither; round S17 review R4, real09 whose L3 is a drawn attic plan)
        r = drawn_attic[0]
        lvl = r.level or {}
        base0 = nums[0] if 0 in nums else ((heights or {}).get("datum") or {}).get("relative")
        rec["evidence"].append(_ev(file_rel, top["region_id"], None, "roof_storey_floor_mark", text=f"{mark:+.2f}"))
        if base0 is not None:
            rec["floor_z"] = round(mark - float(base0), 3) + 0.0
        below = next((lv for lv in base_levels if lv.get("order") is not None and lvl.get("order") is not None
                      and lv["order"] == lvl["order"] - 1), None)
        if below is not None:
            rec["below_level_id"] = below["id"]
            bz = nums[below["order"]] - float(base0) if (base0 is not None and below["order"] in nums) else None
            if bz is not None and rec["floor_z"] is not None:
                rec["rise_m"] = round(rec["floor_z"] - bz, 3)
        rec.update(status="from_plan", plan_region=r.id, level_id=lvl.get("id"), order=lvl.get("order"),
                   reason=f"the plan {r.id} draws the roof storey ('{lvl.get('label')}'): its level is the plan's, nothing is inferred; "
                          f"the section's mark {mark:+.2f}" + (f" (z {rec['floor_z']:+.2f})" if rec["floor_z"] is not None else "")
                          + " is its floor")
        return rec
    if named.kind != "attic":
        # a roof terrace is the open top of the building (a slab with a parapet or a stair house), never a storey: listed, not built
        rec.update(status="roof_terrace", reason=f"'{top['text']}' names a {named.kind.replace('_', ' ')} at {mark:+.2f}: the open top of "
                                                 f"the building, not a storey; listed, no level is built (a plan that draws it is its level)")
        return rec
    if not (top.get("on_line") or top.get("repeated")):
        rec.update(status="rejected", reason=f"'{top['text']}' names a storey at {mark:+.2f}, but no floor line of the section is "
                                             f"drawn there and the mark is printed once: a lone mark, no storey")
        return rec
    ev_mark = _ev(file_rel, top["region_id"], None, "roof_storey_floor_mark", text=f"{mark:+.2f}")
    rec["evidence"].append(ev_mark)
    if top_order is None:
        rec.update(status="rejected", reason="no plan storey of the section's frame stands under the roof storey's mark")
        return rec
    base = nums[0] if 0 in nums else (min(nums.values()) if nums else 0.0)
    below = next(lv for lv in base_levels if lv["order"] == top_order)
    if top_order in nums:
        below_z = nums[top_order] - base                 # the section's own frame: its marks against its own ground mark
    else:
        # a level the section names no mark for (a drawn terrace level): the heights block's floor, in the frame of its datum
        below_z = _floor_z_of(heights, below["id"])
        rel = ((heights or {}).get("datum") or {}).get("relative")
        if rel is not None:
            base = float(rel)
    if below_z is None:
        rec.update(status="rejected", reason=f"the floor of {below['id']}, the storey under the roof storey's mark, has no height in the "
                                             f"section's frame")
        return rec
    rise = (mark - base) - below_z
    rec.update(below_level_id=below["id"], rise_m=round(rise, 3))
    if rise < float(p["roof_storey_min_rise_m"]):
        rec.update(status="rejected", reason=f"the mark {mark:+.2f} stands {rise:.2f} m over the floor of {below['id']} (a storey "
                                             f"needs at least {float(p['roof_storey_min_rise_m']):.2f} m)")
        return rec
    rec["floor_z"] = round(mark - base, 3) + 0.0
    order = int(top_order) + 1
    rec.update(status="inferred", order=order, level_id=B.level_id(order),
               reason=(f"section {top['region_id']} prints '{top['text']}' at the floor mark {mark:+.2f} "
                       f"({'on a floor line' if top.get('on_line') else 'in both columns'}), {rise:.2f} m over the floor of "
                       f"{below['id']}, and no plan of it is read: the storey is built from the typical outline of {below['id']} "
                       f"(inferred; a plan of it replaces it)"))
    return rec


def check(rec, where: str = "roof_storey") -> list:
    """The contract of the record (``wenart.schema.contracts.check_roof_storey`` calls this): the problems, empty = holds."""
    if rec is None:
        return []
    if not isinstance(rec, dict):
        return [f"{where}: a roof storey is {type(rec).__name__}, not a record"]
    out = []
    status = rec.get("status")
    if status not in ("inferred", "from_plan", "rejected", "roof_space", "roof_terrace"):
        out.append(f"{where}: status {status!r} is none of inferred, from_plan, rejected, roof_space, roof_terrace")
    if not (isinstance(rec.get("reason"), str) and rec["reason"].strip()):
        out.append(f"{where}: carries a reason")
    ev = rec.get("evidence")
    if not (isinstance(ev, list) and ev and all(isinstance(e, dict) and e.get("rule") and e.get("method") for e in ev)):
        out.append(f"{where}: evidence is a list of entries with a rule and a method")
    if not (isinstance(rec.get("floor_mark"), (int, float)) and not isinstance(rec.get("floor_mark"), bool)):
        out.append(f"{where}: floor_mark is a number")
    if status == "inferred":
        for k in ("floor_z", "rise_m"):
            if not isinstance(rec.get(k), (int, float)) or isinstance(rec.get(k), bool):
                out.append(f"{where}: {k} is a number for status {status}")
        if not (isinstance(rec.get("below_level_id"), str) and rec["below_level_id"]):
            out.append(f"{where}: below_level_id names the storey under it")
    if status in ("inferred", "from_plan"):
        if not (isinstance(rec.get("level_id"), str) and rec["level_id"]):
            out.append(f"{where}: level_id names the level for status {status}")
        for k in ("floor_z", "rise_m"):                      # a plan's record may lack them (no frame to measure in), never a non-number
            if rec.get(k) is not None and (not isinstance(rec[k], (int, float)) or isinstance(rec[k], bool)):
                out.append(f"{where}: {k} is a number when given")
    if status == "from_plan" and not rec.get("plan_region"):
        out.append(f"{where}: a roof storey from a plan names the plan's region")
    if status == "inferred" and rec.get("plan_region"):
        out.append(f"{where}: an inferred roof storey has no plan region")
    return out
