"""The item records of the bake-off and the code that makes one project's items (images included).

What: ``Items`` collects the records (``items.json``: question, schema, images, evidence; ``truth.json``: the label of an
item where one exists; ``reading.json``: what the stored reading answers for the item, the rules arm's answers) and
``make_project_items`` renders and records every pick of one project from its stored reading and its DXF.

An item (``items.json``): ``{id, kind, number, source (sheets | loop | revision | synthetic), project, level, images (paths
relative to the output folder), labels (one caption per image), prompt, schema, evidence}``. The truth entry of an item:
``{truth: {field: value}, truth_not: {field: [values]}, truth_source, anchor_check}``; none when the item is unlabelled.
Nothing that reveals a label or the reader's answer is in ``items.json`` (the session arm and the pod read it).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Optional, Sequence

from wenart.read_bakeoff import readings as RD
from wenart.read_bakeoff import render as RN
from wenart.read_bakeoff import schemas as S
from wenart.read_bakeoff import selection as SEL

# Half-size of the crop window (metres) and radius of the ring per question kind.
WINDOW_M = {S.Q5: 3.0, S.Q6: 2.5, S.Q7: 5.0, S.Q8: 6.0, S.Q9: 5.5}
RING_M = {S.Q6: 0.7, S.Q7: 2.0, S.Q8: 1.5, S.Q9: 2.5}
MAX_LINE_SET_M = 15.0
CONTEXT = {
    S.Q5: "Image 1: a crop of a plan; the highlighted line set is drawn in red.",
    S.Q6: "Image 1: a crop of a plan; the red ring marks the place.",
    S.Q7: "Image 1: a crop of a plan; the red ring marks the place.",
    S.Q8: "Image 1: a crop of a plan; the red ring marks the place.",
    S.Q9: "Image 1: a crop of a plan; the red mark shows the area.",
}


def short(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")[:48]


class Items:
    """The three tables of a build."""

    def __init__(self) -> None:
        self.items: dict = {}
        self.truth: dict = {}
        self.reading: dict = {}
        self.skipped: list = []

    def add(self, item: dict, truth: Optional[dict] = None, reading: Optional[dict] = None) -> bool:
        iid = item["id"]
        if iid in self.items:
            return False
        kind = item["kind"]
        item.setdefault("number", S.KIND_NUMBER[kind])
        item.setdefault("schema", S.SCHEMAS[kind])
        if "prompt" not in item:
            item["prompt"] = S.prompt_of(kind, item.pop("context", None))
        self.items[iid] = item
        if truth:
            self.truth[iid] = truth
        answer, abstained = None, False
        if reading is None:
            answer, abstained = dict(S.EMPTY_ANSWERS[kind]), True
        else:
            answer = reading
        self.reading[iid] = {"answer": answer, "abstained": abstained}
        return True

    def skip(self, why: str, **ident) -> None:
        self.skipped.append(dict(ident, reason=why))

    def sorted_items(self) -> list:
        return sorted(self.items.values(), key=lambda it: (S.KINDS.index(it["kind"]), it["id"]))


# ----------------------------------------------------------------------------------------------------- one project
class ProjectJob:
    """The picks of one project and the code that renders them."""

    def __init__(self, items: Items, out: Path, reading: RD.Reading, doc_path_of, log=print):
        self.items = items
        self.out = Path(out)
        self.r = reading
        self.doc_path_of = doc_path_of                # file name -> DXF path or None
        self.docs: dict = {}
        self.region_images: dict = {}
        self.log = log

    # ------------------------------------------------------------------------------------------------------ docs
    def doc(self, file: Optional[str]):
        key = file or ""
        if key not in self.docs:
            path = self.doc_path_of(file)
            self.docs[key] = RN.DxfDoc(path) if path else None
            if path:
                self.log(f"  {self.r.project}: {Path(path).name} indexed ({len(self.docs[key].index)} entities)")
        return self.docs[key]

    def rel(self, path: Path) -> str:
        return Path(path).relative_to(self.out).as_posix()

    def image_dir(self) -> Path:
        d = self.out / "images" / self.r.project
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ---------------------------------------------------------------------------------------------- region images
    def region_image(self, region: dict) -> Optional[str]:
        rid = region["id"]
        if rid in self.region_images:
            return self.region_images[rid]
        doc = self.doc(region.get("file"))
        path = None
        if doc is not None and region.get("box"):
            p = self.image_dir() / f"region-{rid}.jpg"
            try:
                doc.render(region["box"], p)
                path = self.rel(p)
            except Exception as exc:                       # a region that cannot be drawn is skipped and listed
                self.items.skip(f"region render failed: {type(exc).__name__}: {exc}"[:160], project=self.r.project,
                                region=rid)
        self.region_images[rid] = path
        return path

    def region_by_id(self) -> dict:
        return {r["id"]: r for r in self.r.sheets.get("regions") or []}

    def plan_regions_of_sheet(self, region: dict) -> list:
        mine = [r for r in self.r.sheets.get("regions") or []
                if r.get("class") == "floor_plan" and r.get("sheet") == region.get("sheet") and r["id"] != region["id"]
                and r.get("box")]
        cx, cy = _centre(region["box"])
        mine.sort(key=lambda r: (RD.dist(_centre(r["box"]), (cx, cy)), r["id"]))
        return mine[:8]

    # ---------------------------------------------------------------------------------------------- Q1 .. Q4
    def q1(self, region: dict) -> None:
        img = self.region_image(region)
        if not img:
            return
        iid = f"q1-{self.r.project}-{region['id']}"
        self.items.add({"id": iid, "kind": S.Q1, "source": "sheets", "project": self.r.project, "level": None,
                        "images": [img], "labels": ["Image 1:"],
                        "context": "Image 1: one region of a sheet, drawn from the DXF.",
                        "evidence": {"project": self.r.project, "region": region["id"], "file": region.get("file"),
                                     "sheet": region.get("sheet"), "box": region.get("box")}},
                       reading=RD.rules_region_class(region))

    def q2(self, region: dict) -> None:
        cands = self.plan_regions_of_sheet(region)
        img = self.region_image(region)
        thumbs = [self.region_image(c) for c in cands]
        thumbs = [(c, t) for c, t in zip(cands, thumbs) if t]
        if not img or not thumbs:
            return
        iid = f"q2-{self.r.project}-{region['id']}"
        sheet_path = self.image_dir() / f"thumbs-{region['id']}.jpg"
        RN.contact_sheet([self.out / t for _c, t in thumbs], sheet_path)
        ids = [c["id"] for c, _t in thumbs]
        self.items.add({"id": iid, "kind": S.Q2, "source": "sheets", "project": self.r.project, "level": None,
                        "images": [img, self.rel(sheet_path)],
                        "labels": ["Image 1: the plan region.", "Image 2: the other plan regions of the sheet, numbered:"],
                        "context": f"Image 2 numbers 1 to {len(ids)}.",
                        "evidence": {"project": self.r.project, "region": region["id"], "candidates": ids,
                                     "file": region.get("file")}},
                       reading=RD.rules_storey(self.r.sheets, region, ids))

    def q3(self, a: dict, b: dict, why: str) -> None:
        ia, ib = self.region_image(a), self.region_image(b)
        if not ia or not ib:
            return
        iid = f"q3-{self.r.project}-{a['id']}-{b['id']}"
        self.items.add({"id": iid, "kind": S.Q3, "source": "sheets", "project": self.r.project, "level": None,
                        "images": [ia, ib], "labels": ["Image 1:", "Image 2:"],
                        "context": "Image 1 and image 2 are the two plan regions.",
                        "evidence": {"project": self.r.project, "regions": [a["id"], b["id"]], "flagged_by": why}},
                       reading=RD.rules_same_or_two(self.r.sheets, a["id"], b["id"]))

    def q4(self, lower: dict, upper: dict, lower_level: str, upper_level: str) -> None:
        il, iu = self.region_image(lower), self.region_image(upper)
        if not il or not iu:
            return
        iid = f"q4-{self.r.project}-{lower['id']}-{upper['id']}"
        texts: set = set()
        for reg in (lower, upper):
            doc = self.doc(reg.get("file"))
            if doc is not None:
                texts.update(doc.texts_in(reg["box"]))
        rooms = sorted({str(x.get("label") or "").upper() for lv in (lower_level, upper_level)
                        for x in self.r.of_level("rooms", lv) if x.get("label")})
        stair = all(any(f.get("type") == "stair" for f in self.r.of_level("furniture", lv))
                    for lv in (lower_level, upper_level))
        lift_words = ("LIFT", "ASANS", "ELEV")
        lift = all(any(w in str(x.get("label") or "").upper() or w in str(x.get("room_type") or "").upper()
                       for x in self.r.of_level("rooms", lv) for w in lift_words) for lv in (lower_level, upper_level))
        check = {"texts": sorted(texts)[:1500], "room_labels": rooms, "stair": stair, "lift": lift}
        self.items.add({"id": iid, "kind": S.Q4, "source": "sheets", "project": self.r.project, "level": upper_level,
                        "images": [il, iu], "labels": ["Image 1: the lower storey.", "Image 2: the upper storey."],
                        "context": "Image 1 is the lower storey's plan, image 2 the upper storey's.",
                        "evidence": {"project": self.r.project, "regions": [lower["id"], upper["id"]],
                                     "levels": [lower_level, upper_level]}},
                       truth={"truth": {}, "truth_not": {}, "truth_source": "anchor check against the drawing's texts "
                              "and the stored reading", "anchor_check": check},
                       reading=RD.rules_stacking(self.r.sheets, upper, lower))

    # ---------------------------------------------------------------------------------------------- crops
    def crop(self, *, kind: str, tag: str, level: str, place: Sequence[float], source: str, reading: dict,
             truth: Optional[dict] = None, handles: Sequence[str] = (), segments_m: Sequence = (), ring: bool = True,
             half_m: Optional[float] = None, window_dxf: Optional[Sequence[float]] = None, extra: Optional[dict] = None
             ) -> bool:
        """One crop item: the window around ``place`` (building metres) of ``level``, the ring, handles and segments
        highlighted; ``reading`` the stored reading's answer."""
        fr = self.r.frame(level)
        if fr is None:
            self.items.skip("no frame for the level", project=self.r.project, level=level, kind=kind)
            return False
        doc = self.doc(fr.file)
        if doc is None:
            self.items.skip("no DXF for the file", project=self.r.project, file=fr.file, kind=kind)
            return False
        iid = f"{S.KIND_NUMBER[kind].lower()}-{self.r.project}-{level}-{tag}"
        if iid in self.items.items:
            return False
        win = window_dxf or fr.window(place, half_m or WINDOW_M[kind])
        if win is None:
            return False
        rings, segs = [], []
        mpu = fr.metres_per_unit
        if ring:
            c = fr.to_dxf(place)
            rings.append((c[0], c[1], RING_M[kind] / mpu))
        for (p0, p1) in segments_m:
            a, b = fr.to_dxf(p0), fr.to_dxf(p1)
            if a and b:
                segs.append((a, b))
        p = self.image_dir() / f"{iid}.jpg"
        try:
            doc.render(win, p, handles=handles, rings=rings, segments=segs)
        except Exception as exc:
            self.items.skip(f"crop render failed: {type(exc).__name__}: {exc}"[:160], project=self.r.project,
                            level=level, kind=kind)
            return False
        ev = {"project": self.r.project, "level": level, "place_m": [round(place[0], 3), round(place[1], 3)],
              "region": fr.region_id, "file": fr.file, "window_dxf": [round(v, 3) for v in win],
              "handles": list(handles)}
        ev.update(extra or {})
        return self.items.add({"id": iid, "kind": kind, "source": source, "project": self.r.project, "level": level,
                               "images": [self.rel(p)], "labels": ["Image 1:"], "context": CONTEXT[kind],
                               "evidence": ev}, truth=truth, reading=reading)

    # ------------------------------------------------------------------------------------------ loop findings
    def loop_item(self, kind: str, f: dict) -> bool:
        place, level = f["place"], f["level"]
        dec = f.get("decision") or {}
        tag = SEL.slug(f["id"])
        extra = {"finding": f["id"], "cause": f.get("cause"), "finding_kind": f.get("kind"),
                 "decision": {k: dec.get(k) for k in ("kind", "rule", "decided_by", "margin", "final_answer")} if dec else None}
        if kind == S.Q5:
            fr = self.r.frame(level)
            doc = self.doc(fr.file) if fr else None
            if doc is None:
                self.items.skip("no DXF or frame", project=self.r.project, level=level, kind=kind)
                return False
            handles = [h for h in RN.parse_handles(dec.get("id")) if doc.has_handle(h)]
            box = doc.entity_bbox(handles)
            if not handles or box is None:
                self.items.skip("decision names no resolvable handle", project=self.r.project, level=level, kind=kind)
                return False
            mpu = fr.metres_per_unit
            bw, bh = box[2] - box[0], box[3] - box[1]
            if max(bw, bh) * mpu > MAX_LINE_SET_M:
                self.items.skip("line set longer than the crop limit", project=self.r.project, level=level, kind=kind)
                return False
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            half = max(WINDOW_M[S.Q5] / mpu, 0.75 * max(bw, bh))
            reading = RD.rules_line(self.r, level, place, dec.get("final_answer"))
            return self.crop(kind=kind, tag=tag, level=level, place=place, source="loop", reading=reading,
                             handles=handles, ring=False, window_dxf=(cx - half, cy - half, cx + half, cy + half),
                             extra=extra)
        if kind == S.Q6:
            reading = RD.rules_opening(self.r, level, place)
            if reading is None and dec.get("final_answer") in RD.OPENING_MAP:
                reading = {"opening_type": RD.OPENING_MAP[dec["final_answer"]], "reason": "reader: the gap decision"}
            if reading is None:
                reading = {"opening_type": "closed_wall", "reason": "reader: no opening within 1.2 m"}
        elif kind == S.Q7:
            reading = RD.rules_stair(self.r, level, place) or dict(S.EMPTY_ANSWERS[S.Q7], reason="reader: no stair within 4 m")
        elif kind == S.Q8:
            reading = RD.rules_completion(self.r, level, place)
        else:
            reading = RD.rules_rooms(self.r, level, place, RING_M[S.Q9])
        return self.crop(kind=kind, tag=tag, level=level, place=place, source="loop", reading=reading, extra=extra)

    # ----------------------------------------------------------------------------------------- user truth entries
    def truth_item(self, kind: str, rec: dict) -> bool:
        e, level, present = rec["entry"], rec["level"], rec["present"]
        tag = SEL.slug(str(e.get("id")))
        src = f"the user's revision {e.get('correction')} ({'present' if present else 'removed'})"
        extra = {"truth_entry": e.get("id"), "correction": e.get("correction")}
        if kind == S.Q6:
            place = e["center"]
            etype = str(e.get("type") or {"doors": "door", "windows": "window", "openings": "opening"}[rec["kind"]])
            reading = RD.rules_opening(self.r, level, place) or {"opening_type": "closed_wall",
                                                                  "reason": "reader: no opening within 1.2 m"}
            truth = ({"truth": {"opening_type": etype}, "truth_not": {}, "truth_source": src} if present else
                     {"truth": {}, "truth_not": {"opening_type": [etype]}, "truth_source": src})
            return self.crop(kind=kind, tag=tag, level=level, place=place, source="revision", reading=reading,
                             truth=truth, extra=extra)
        if kind == S.Q7:
            place = e["center"]
            turn = str(e["turn"]).upper()
            reading = RD.rules_stair(self.r, level, place) or dict(S.EMPTY_ANSWERS[S.Q7], reason="reader: no stair within 4 m")
            return self.crop(kind=kind, tag=tag, level=level, place=place, source="revision", reading=reading,
                             truth={"truth": {"stair_kind": turn}, "truth_not": {}, "truth_source": src}, extra=extra)
        if kind == S.Q9:
            poly = e["polygon"]
            segs = [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]
            xs, ys = [p[0] for p in poly], [p[1] for p in poly]
            place = (sum(xs) / len(xs), sum(ys) / len(ys))
            fr = self.r.frame(level)
            if fr is None:
                return False
            lo, hi = fr.to_dxf((min(xs), min(ys))), fr.to_dxf((max(xs), max(ys)))
            if lo is None or hi is None:
                return False
            pad = 1.5 / fr.metres_per_unit
            x0, x1 = sorted((lo[0], hi[0]))
            y0, y1 = sorted((lo[1], hi[1]))
            half = max(x1 - x0, y1 - y0) / 2 + pad
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            reading = RD.rules_rooms(self.r, level, place, max(1.0, 0.5 * max(max(xs) - min(xs), max(ys) - min(ys))))
            return self.crop(kind=kind, tag=tag, level=level, place=place, source="revision", reading=reading,
                             segments_m=segs, ring=False, window_dxf=(cx - half, cy - half, cx + half, cy + half),
                             truth={"truth": {"room_count": 1, "room_names": [str(e["label"])]}, "truth_not": {},
                                    "truth_source": src}, extra=extra)
        # Q5: a wall segment of the revision
        p0, p1 = e["start"], e["end"]
        place = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        length = RD.dist(p0, p1)
        reading = RD.rules_line(self.r, level, place, None)
        truth = ({"truth": {"line_class": "wall"}, "truth_not": {}, "truth_source": src} if present else
                 {"truth": {}, "truth_not": {"line_class": ["wall"]}, "truth_source": src})
        return self.crop(kind=kind, tag=tag, level=level, place=place, source="revision", reading=reading, truth=truth,
                         segments_m=[(p0, p1)], ring=False, half_m=max(WINDOW_M[S.Q5], 0.9 * length), extra=extra)


def _centre(box: Sequence[float]) -> tuple:
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def registration_weakness(region: dict) -> float:
    """How weakly a plan region was placed on its neighbour (for the choice of the Q4 pair): no method is the weakest."""
    reg = region.get("registration") or {}
    if str(reg.get("method") or "none") in ("none", ""):
        return 1000.0
    shift = reg.get("shift_m") or [0.0, 0.0]
    return float(reg.get("residual_m") or 0.0) + math.hypot(shift[0], shift[1])
