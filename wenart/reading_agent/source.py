"""One project's reading with its drawings: what the reader may point at and what code resolves it to.

What: ``Source`` loads a reading (a stored one of ``results/readings`` or a fresh pipeline output folder: ``building.json``,
``sheets.json``, ``reading_check/``, ``converted/``) and the drawings it was made from. ``Source.resolve(ref)`` turns an id
the reader names into a ``Thing`` in the drawing's own frame (DXF units, metres per unit, the building's metres where the
level has a frame): a region id, a level id, a wall id, an opening id, a stair id, a room id, a level-mark id, a line-set id
(``ls_<level>_<n>``, the reader's wall-or-notation decisions of a level), a gap decision id (``gp_<level>_<n>``), a text or
entity handle of the drawing (``TEXT:C476E`` or ``C476E``) and a pixel box on a named packet image
(``image:<name>:x0,y0,x1,y1``). The reader never types a coordinate: it points, code resolves.

Why: the model decides and the code measures (docs/roadmap_structure.md §3): vision models are good at what a sheet means
and bad at coordinates. Every proposal, every measurement and every crop of the harness goes through this one resolver.

How: pure reading of the files; the drawings are read by ``wenart.read_bakeoff.render.DxfDoc`` (``ezdxf``), loaded once,
with its model space indexed by bounding box. No model API, no HTTP, no key.
"""
from __future__ import annotations

import gzip
import json
import math
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional, Sequence

from wenart.read_bakeoff import readings as RD
from wenart.read_bakeoff import render as RN

REPO = Path(__file__).resolve().parents[2]
TEXT_TYPES = ("TEXT", "MTEXT", "ATTRIB", "ATTDEF")
SITE_LISTS = ("areas", "platforms", "paving", "grass", "parking", "pools", "boundary_walls", "decor", "outdoor_strips_listed")   # round R3: the site's lists of drawn items
LINE_KINDS = ("wall_or_notation", "wall_fill", "thin_wall", "wall_join", "wall_part", "opening_wall")
IMAGE_RE = re.compile(r"^image:([^:]+):(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)$")
HANDLE_ID_RE = re.compile(r"^(?:[A-Z]+:)?([0-9A-Fa-f]{1,12})$")


class ResolveError(KeyError):
    """The reader named something that is not in the reading or the drawing."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else "unresolved"


@dataclass
class Thing:
    """A drawn thing the reader pointed at, in the drawing's own frame."""
    id: str
    kind: str                                   # region level wall opening stair room level_mark line_set gap text entity image_box
    level: Optional[str] = None
    region: Optional[str] = None
    file: Optional[str] = None
    mpu: Optional[float] = None                 # metres per DXF unit
    points: list = field(default_factory=list)  # DXF points: one = a place, several = a line or an outline
    bpoints: list = field(default_factory=list)  # the same in the building's metres (where the level has a frame)
    box: Optional[tuple] = None                 # DXF box
    handles: list = field(default_factory=list)
    text: Optional[str] = None
    closed: bool = False
    data: dict = field(default_factory=dict)    # the record the thing was made from

    def centre(self) -> Optional[tuple]:
        pts = self.points or ([((self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2)] if self.box else [])
        if not pts:
            return None
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def bcentre(self) -> Optional[tuple]:
        if not self.bpoints:
            return None
        return (sum(p[0] for p in self.bpoints) / len(self.bpoints), sum(p[1] for p in self.bpoints) / len(self.bpoints))

    def brief(self) -> dict:
        out = {"id": self.id, "kind": self.kind}
        for key in ("level", "region", "file"):
            if getattr(self, key):
                out[key] = getattr(self, key)
        if self.text is not None:
            out["text"] = self.text
        if self.bpoints:
            out["at_m"] = [round(self.bpoints[0][0], 3), round(self.bpoints[0][1], 3)] if len(self.bpoints) == 1 \
                else [[round(p[0], 3), round(p[1], 3)] for p in self.bpoints[:6]]
        return out


def read_json(path: Path):
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    return json.loads(path.read_text(encoding="utf-8"))


def read_json_or_none(path: Path):
    """``read_json`` that answers None for a file that is not there or not JSON (a record a stage may not have written)."""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def write_json(path: Path, data, sort_keys: bool = False) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=sort_keys) + "\n", encoding="utf-8")
    return path


def box_of(points: Sequence[Sequence[float]]) -> Optional[tuple]:
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def box_contains(box: Sequence[float], p: Sequence[float]) -> bool:
    return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]


def seg_point_dist(p, a, b) -> float:
    return RD.dist_to_segment(p, a, b)


def poly_area(poly: Sequence[Sequence[float]]) -> float:
    s = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


# ------------------------------------------------------------------------------------------------------ the source
class Source:
    """One project's reading and drawings (the module docstring)."""

    def __init__(self, project: str, building: dict, sheets: dict, reading_dir: Optional[Path] = None,
                 projects_dir: Optional[Path] = None, images: Optional[dict] = None):
        self.project = project
        self.building = building
        self.sheets = sheets or {}
        self.reading_dir = Path(reading_dir) if reading_dir else None
        self.projects_dir = Path(projects_dir) if projects_dir else REPO / "projects"
        self.images = images or {}                          # name -> {file, window, size, banner_px, region, level}
        self.reading = RD.Reading(project, building, self.sheets)
        self.regions = {r["id"]: r for r in self.sheets.get("regions") or []}
        self.levels = {lv["id"]: lv for lv in building.get("levels") or []}
        self.sheet_levels = {lv["id"]: lv for lv in self.sheets.get("levels") or []}
        self.walls = {w["id"]: w for w in building.get("walls") or [] if w.get("id")}
        self.openings = {o["id"]: o for o in building.get("openings") or [] if o.get("id")}
        self.rooms = {r["id"]: r for r in building.get("rooms") or [] if r.get("id")}
        self.marks = {m["id"]: m for m in building.get("level_marks") or [] if m.get("id")}
        self.stairs = {f["id"]: f for f in building.get("furniture") or []
                       if f.get("id") and f.get("type") in ("stair", "ramp")}
        # round R3 (item 3): the site's outdoor spaces and its other drawn areas have ids the loop and the self-check name
        site = building.get("site") if isinstance(building.get("site"), dict) else {}
        self.spaces = {x["id"]: x for x in site.get("outdoor_spaces") or [] if isinstance(x, dict) and x.get("id")}
        self.site_items = {x["id"]: x for key in SITE_LISTS for x in site.get(key) or []
                           if isinstance(x, dict) and x.get("id") and x["id"] not in self.spaces}
        # round R6 (cause 3): the slabs the build planner's completions make (``sl_L4``): a thing a decision (a kept answer, a completion) points at
        self.slabs = {x["id"]: x for x in building.get("slabs") or [] if isinstance(x, dict) and x.get("id")}
        # round S14: the size tags the binding step bound, doubted or left over (``tag_binding.bind``: ``level_inference.size_tag_bindings``)
        self.tag_rows = {r["id"]: r for r in ((building.get("level_inference") or {}).get("size_tag_bindings") or [])
                         if isinstance(r, dict) and r.get("id")}
        self._docs: dict = {}
        self._decisions: dict = {}
        self._line_sets: dict = {}
        self._elev: Optional[dict] = None
        self._elev_regions: dict = {}

    # ------------------------------------------------------------------------------------------------ opening
    @classmethod
    def open(cls, project: str, reading: Optional[Path] = None, projects_dir: Optional[Path] = None) -> "Source":
        """``reading`` None: the stored reading ``results/readings/<project>``; a folder with ``building.json`` (a fresh pipeline
        output or a packet's ``reading/``); a folder with ``<project>.json.gz`` (a corpus)."""
        folder = Path(reading) if reading else REPO / "results" / "readings"
        if (folder / "building.json").is_file():
            building = read_json(folder / "building.json")
            sp = folder / "sheets.json"
            sheets = read_json(sp) if sp.is_file() else {}
            return cls(project, building, sheets, folder, projects_dir)
        gz = folder / f"{project}.json.gz"
        if not gz.is_file():
            raise FileNotFoundError(f"no reading of {project} in {folder} (building.json or {project}.json.gz)")
        building = read_json(gz)
        sg = folder / f"{project}.sheets.json.gz"
        sheets = read_json(sg) if sg.is_file() else {}
        return cls(project, building, sheets, None, projects_dir)

    @classmethod
    def from_packet(cls, packet: Path, projects_dir: Optional[Path] = None) -> "Source":
        packet = Path(packet)
        manifest = read_json(packet / "packet.json")
        src = cls.open(manifest["project"], packet / "reading", projects_dir)
        ip = packet / "images.json"
        src.images = read_json(ip) if ip.is_file() else {}
        src.packet = packet
        return src

    packet: Optional[Path] = None

    # ------------------------------------------------------------------------------------------------ drawings
    def files(self) -> list:
        out = []
        for d in self.building.get("documents") or []:
            if d.get("file") and d["file"] not in out:
                out.append(d["file"])
        for d in self.sheets.get("documents") or []:
            if d.get("file") and d["file"] not in out:
                out.append(d["file"])
        return out

    def dxf_path(self, file: Optional[str]) -> Optional[Path]:
        """The DXF of a document: ``converted/<stem>.dxf`` of the reading folder, else the project's own DXF, else the DWG converted
        once into the reading folder (LibreDWG, as the pipeline does)."""
        if not file:
            return None
        stem = Path(file).stem
        if self.reading_dir is not None:
            cand = self.reading_dir / "converted" / f"{stem}.dxf"
            if cand.is_file():
                return cand
        own = self.projects_dir / self.project / file
        if own.suffix.lower() == ".dxf" and own.is_file():
            return own
        if own.suffix.lower() == ".dwg" and own.is_file() and self.reading_dir is not None:
            from wenart.ingest import dwg
            try:
                return dwg.convert(own, self.reading_dir / "converted").dxf_path
            except Exception:  # noqa: BLE001 - the converter is missing or fails: the drawing is not available, said by the caller
                return None
        return None

    def ensure_converted(self) -> list:
        """Convert every DWG of the project into the reading folder (before the self-check, which looks for ``converted/``);
        returns the files that have no drawing."""
        return [f for f in self.files() if self.dxf_path(f) is None]

    def doc(self, file: Optional[str]) -> Optional[RN.DxfDoc]:
        key = file or ""
        if key not in self._docs:
            path = self.dxf_path(file)
            self._docs[key] = RN.DxfDoc(path) if path else None
        return self._docs[key]

    def docs(self) -> list:
        return [(f, self.doc(f)) for f in self.files() if self.doc(f) is not None]

    # ------------------------------------------------------------------------------------------------ frames
    def frame(self, level_id: Optional[str]):
        return self.reading.frame(level_id) if level_id else None

    def to_dxf(self, level_id: str, bp: Sequence[float]) -> Optional[tuple]:
        fr = self.frame(level_id)
        return fr.to_dxf(bp) if fr else None

    def to_building(self, level_id: str, p: Sequence[float]) -> Optional[tuple]:
        fr = self.frame(level_id)
        return fr.to_building(p) if fr else None

    def level_region(self, level_id: str) -> Optional[str]:
        fr = self.frame(level_id)
        if fr and fr.region_id:
            return fr.region_id
        lv = self.levels.get(level_id) or {}
        return lv.get("region_id")

    def mpu_of(self, region_id: Optional[str], level_id: Optional[str] = None) -> Optional[float]:
        r = self.regions.get(region_id or "") or {}
        if r.get("metres_per_unit"):
            return float(r["metres_per_unit"])
        fr = self.frame(level_id)
        return fr.metres_per_unit if fr else None

    def region_at(self, file: Optional[str], p: Sequence[float]) -> Optional[str]:
        """The smallest region of ``file`` whose box holds the DXF point."""
        best = None
        for rid, r in self.regions.items():
            if file and r.get("file") != file or not r.get("box") or not box_contains(r["box"], p):
                continue
            area = (r["box"][2] - r["box"][0]) * (r["box"][3] - r["box"][1])
            if best is None or area < best[0]:
                best = (area, rid)
        return best[1] if best else None

    def level_of_region(self, region_id: Optional[str]) -> Optional[str]:
        r = self.regions.get(region_id or "") or {}
        lid = (r.get("level") or {}).get("id")
        if lid:
            return lid
        for lv in self.levels.values():
            if lv.get("region_id") == region_id:
                return lv["id"]
        return None

    def next_level(self, level_id: str) -> Optional[str]:
        """The storey above: the level of the next higher ``order`` (an alternative of the same order is no storey above; the
        base variant is preferred)."""
        mine = (self.levels.get(level_id) or {}).get("order")
        if mine is None:
            return None
        above = [lv for lv in self.levels.values() if lv.get("order", 0) > mine]
        if not above:
            return None
        nxt = min(lv.get("order", 0) for lv in above)
        same = sorted((lv for lv in above if lv.get("order", 0) == nxt), key=lambda lv: (lv.get("variant") not in (None, "base"), lv["id"]))
        return same[0]["id"]

    def level_below(self, level_id: str) -> Optional[str]:
        """The storey under: the level of the next lower ``order`` (the base variant preferred); None for the lowest."""
        mine = (self.levels.get(level_id) or {}).get("order")
        if mine is None:
            return None
        below = [lv for lv in self.levels.values() if lv.get("order", 0) < mine]
        if not below:
            return None
        nxt = max(lv.get("order", 0) for lv in below)
        same = sorted((lv for lv in below if lv.get("order", 0) == nxt), key=lambda lv: (lv.get("variant") not in (None, "base"), lv["id"]))
        return same[0]["id"]

    # ------------------------------------------------------------------------------------------------ decisions
    def decisions(self, level_id: str) -> list:
        """The reader's decision records of a level (``reading_check/decisions_<level>.json``: a fresh reading), [] for a stored one."""
        if level_id not in self._decisions:
            recs: list = []
            if self.reading_dir is not None:
                p = self.reading_dir / "reading_check" / f"decisions_{level_id}.json"
                if p.is_file():
                    try:
                        recs = list(read_json(p).get("records") or [])
                    except (OSError, ValueError):
                        recs = []
            self._decisions[level_id] = recs
        return self._decisions[level_id]

    def line_sets(self, level_id: str) -> list:
        """The wall-or-notation decisions of a level as line sets: ``[{id, level, entity, layer, role, rule, rule_answer,
        decided_by, margin, rule_confidence, line, place, kind}]`` (ids ``ls_<level>_<n>``, in the file's order)."""
        if level_id not in self._line_sets:
            out = []
            n = 0
            for rec in self.decisions(level_id):
                if rec.get("kind") not in LINE_KINDS or not (rec.get("line") or rec.get("place")):
                    continue
                n += 1
                out.append({"id": f"ls_{level_id}_{n:03d}", "level": level_id, "entity": rec.get("id"),
                            "layer": rec.get("layer"), "role": rec.get("final_answer"), "kind": rec.get("kind"),
                            "rule": rec.get("rule"), "rule_answer": rec.get("rule_answer"),
                            "decided_by": rec.get("decided_by"), "margin": rec.get("margin"),
                            "rule_confidence": rec.get("rule_confidence"), "line": rec.get("line"),
                            "place": rec.get("place"), "length": (rec.get("features") or {}).get("length")})
            self._line_sets[level_id] = out
        return self._line_sets[level_id]

    def gap_decisions(self, level_id: str) -> list:
        out = []
        n = 0
        for rec in self.decisions(level_id):
            if rec.get("kind") != "gap_kind" or not rec.get("place"):
                continue
            n += 1
            out.append({"id": f"gp_{level_id}_{n:03d}", "level": level_id, "place": rec.get("place"),
                        "rule": rec.get("rule"), "rule_answer": rec.get("rule_answer"),
                        "final_answer": rec.get("final_answer"), "decided_by": rec.get("decided_by"),
                        "margin": rec.get("margin"), "rule_confidence": rec.get("rule_confidence"),
                        "width": (rec.get("features") or {}).get("width")})
        return out

    def covering_wall(self, level_id: str, bp: Sequence[float], reach: float = 0.3) -> Optional[str]:
        best = None
        for w in self.reading.of_level("walls", level_id):
            if not (w.get("start") and w.get("end")):
                continue
            d = seg_point_dist(bp, w["start"], w["end"])
            if d <= max(reach, float(w.get("thickness") or 0) / 2) and (best is None or d < best[0]):
                best = (d, w["id"])
        return best[1] if best else None

    # ------------------------------------------------------------------------------------------------ texts and layers
    def texts_in(self, file: Optional[str], box: Sequence[float], limit: int = 200) -> list:
        """The text entities whose centre lies in the DXF box: ``[{id, text, at, layer, height}]``, ids ``TEXT:<handle>``."""
        doc = self.doc(file)
        if doc is None:
            return []
        out = []
        for e, b in doc.index:
            if e.dxftype() not in TEXT_TYPES:
                continue
            c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
            if not box_contains(box, c):
                continue
            s = RN._text_of(e)
            if not s:
                continue
            try:
                layer = str(e.dxf.layer)
            except Exception:  # noqa: BLE001
                layer = ""
            h = float(e.dxf.get("char_height", 0) or 0) if e.dxftype() == "MTEXT" else float(e.dxf.get("height", 0) or 0)
            out.append({"id": f"{e.dxftype()}:{e.dxf.handle}", "text": s, "at": [round(c[0], 3), round(c[1], 3)],
                        "layer": layer, "height": round(h, 3)})
        out.sort(key=lambda t: (-t["at"][1], t["at"][0]))
        return out[:limit]

    def plan_footprint(self, level_id: str):
        """``(hull, n_walls)``: the convex hull (shapely, building metres) of the level's walls, rooms and outdoor spaces, and
        the number of its walls; ``(None, n)`` when the level holds under three points. Cached."""
        cache = self.__dict__.setdefault("_footprints", {})
        if level_id in cache:
            return cache[level_id]
        pts = []
        nw = 0
        for w in self.walls.values():
            if w.get("level_id") == level_id and w.get("start") and w.get("end"):
                nw += 1
                pts += [tuple(w["start"][:2]), tuple(w["end"][:2])]
        for r in self.rooms.values():
            if r.get("level_id") == level_id:
                pts += [tuple(q[:2]) for q in r.get("polygon") or [] if len(q) >= 2]
        for o in ((self.building.get("site") or {}).get("outdoor_spaces") or []):
            if isinstance(o, dict) and o.get("level_id") == level_id:
                pts += [tuple(q[:2]) for q in o.get("polygon") or [] if len(q) >= 2]
        hull = None
        if len(set(pts)) >= 3:
            from shapely.geometry import MultiPoint

            hull = MultiPoint(pts).convex_hull
        cache[level_id] = (hull, nw)
        return cache[level_id]

    def entities_in(self, file: Optional[str], box: Sequence[float]) -> list:
        doc = self.doc(file)
        return doc.entities_in(box) if doc is not None else []

    def entity_thing(self, ref: str) -> Optional[Thing]:
        m = HANDLE_ID_RE.match(ref)
        if not m:
            return None
        handle = m.group(1).upper()
        for file, doc in self.docs():
            e = doc.doc.entitydb.get(handle)
            if e is None:
                continue
            box = RN._bbox_of(e, None)
            if box is None:
                continue
            c = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
            rid = self.region_at(file, c)
            lid = self.level_of_region(rid)
            mpu = self.mpu_of(rid, lid)
            t = Thing(id=f"{e.dxftype()}:{handle}", kind="text" if e.dxftype() in TEXT_TYPES else "entity", level=lid,
                      region=rid, file=file, mpu=mpu, points=[c], box=tuple(box), handles=[handle],
                      text=RN._text_of(e) or None)
            if lid:
                bp = self.to_building(lid, c)
                if bp:
                    t.bpoints = [bp]
            try:
                t.data = {"layer": str(e.dxf.layer), "dxftype": e.dxftype()}
            except Exception:  # noqa: BLE001
                t.data = {"dxftype": e.dxftype()}
            return t
        return None

    def segments_of(self, e, level_id: str) -> list:
        """The straight segments of a LINE, LWPOLYLINE or POLYLINE entity in the building's metres of a level (``[]`` for another type)."""
        typ = e.dxftype()
        try:
            if typ == "LINE":
                pts, closed = [tuple(e.dxf.start)[:2], tuple(e.dxf.end)[:2]], False
            elif typ == "LWPOLYLINE":
                pts, closed = [tuple(q) for q in e.get_points("xy")], bool(e.closed)
            elif typ == "POLYLINE":
                pts, closed = [tuple(v.dxf.location)[:2] for v in e.vertices], bool(e.is_closed)
            else:
                return []
        except Exception:  # noqa: BLE001 - a malformed entity has no segments
            return []
        bps = [self.to_building(level_id, q) for q in pts]
        if not bps or not all(bps):
            return []
        bps = [tuple(q) for q in bps]
        segs = list(zip(bps, bps[1:])) + ([(bps[-1], bps[0])] if closed and len(bps) > 2 else [])
        return [(a, b) for a, b in segs if math.dist(a, b) > 0]

    def text_outline(self, t: Thing):
        """The drawn extent of a text as a polygon in the building's metres of its level, or None. Computed from the entity's own height, its
        letters (``finding_text_width_per_height`` of a character height each, times the entity's width factor), its alignment point and its
        rotation, then every corner moved to the building: so a level that is turned swaps width and height with it. Never
        ``read_bakeoff.render._bbox_of``, which is a crop square round a TEXT's insertion point, no extent (review of 10 Dec 2026)."""
        from shapely.geometry import Polygon

        from wenart.reading_agent import params

        doc = self.doc(t.file) if (t.file and t.handles and t.level) else None
        e = doc.doc.entitydb.get(t.handles[0]) if doc is not None else None
        if e is None:
            return None
        try:
            typ = e.dxftype()
            p = params()
            per = p["finding_text_width_per_height"]
            rot = math.radians(float(e.dxf.get("rotation", 0.0) or 0.0))
            if typ == "MTEXT":
                lines = (e.plain_text() or "").split("\n") or [""]          # its own lines (RN._text_of joins them with spaces)
                if e.dxf.hasattr("text_direction"):                         # the direction vector wins over the rotation
                    td = e.dxf.text_direction
                    if abs(td[0]) + abs(td[1]) > 1e-12:
                        rot = math.atan2(td[1], td[0])
            else:
                lines = (RN._text_of(e) or "").splitlines() or [""]
            n = max(len(x) for x in lines)
            if typ == "MTEXT":
                h = float(e.dxf.get("char_height", 0) or 0)
                w = float(e.dxf.get("width", 0) or 0) or n * h * per
                hh = h + (len(lines) - 1) * h * p["finding_mtext_line_pitch"] * float(e.dxf.get("line_spacing_factor", 1.0) or 1.0)
                ax, ay = (int(e.dxf.get("attachment_point", 1) or 1) - 1) % 3, (int(e.dxf.get("attachment_point", 1) or 1) - 1) // 3
                x0, y0 = -w * ax / 2.0, -hh * (1 - ay / 2.0)         # left/centre/right; top/middle/bottom
                ref = tuple(e.dxf.insert)[:2]
            elif typ in ("TEXT", "ATTRIB", "ATTDEF"):
                h = float(e.dxf.get("height", 0) or 0)
                hh = h
                halign, valign = int(e.dxf.get("halign", 0) or 0), int(e.dxf.get("valign", 0) or 0)
                ref = tuple(e.dxf.align_point)[:2] if (halign or valign) and e.dxf.hasattr("align_point") else tuple(e.dxf.insert)[:2]
                w = n * h * per * float(e.dxf.get("width", 1.0) or 1.0)
                if halign in (3, 5) and e.dxf.hasattr("align_point"):                  # aligned / fit: from the insertion point to the alignment point
                    ins = tuple(e.dxf.insert)[:2]
                    w, ref, rot = math.hypot(ref[0] - ins[0], ref[1] - ins[1]), ins, math.atan2(ref[1] - ins[1], ref[0] - ins[0])
                    halign = 0
                x0 = {0: 0.0, 1: -w / 2.0, 2: -w, 4: -w / 2.0}.get(halign, 0.0)
                y0 = -h / 2.0 if (valign == 2 or int(e.dxf.get("halign", 0) or 0) == 4) else (-h if valign == 3 else 0.0)   # baseline and bottom 0, middle, top
            else:
                return None
            if h <= 0 or w <= 0:
                return None
            c, sn = math.cos(rot), math.sin(rot)
            corners = []
            for lx, ly in ((x0, y0), (x0 + w, y0), (x0 + w, y0 + hh), (x0, y0 + hh)):
                bp = self.to_building(t.level, (ref[0] + lx * c - ly * sn, ref[1] + lx * sn + ly * c))
                if not bp:
                    return None
                corners.append(tuple(bp))
            g = Polygon(corners)
            return g if g.is_valid else g.buffer(0)
        except Exception:  # noqa: BLE001 - a malformed text has no extent: the anchor alone is compared
            return None

    def entity_segments(self, t: Thing) -> list:
        """The segments of the entity a thing stands for (``segments_of``), ``[]`` when it is none or its drawing is not open."""
        doc = self.doc(t.file) if (t.file and t.handles and t.level) else None
        e = doc.doc.entitydb.get(t.handles[0]) if doc is not None else None
        return self.segments_of(e, t.level) if e is not None else []

    # ------------------------------------------------------------------------------------------------ resolve
    def _dxf_pts(self, level_id: str, bpts: Iterable[Sequence[float]]) -> list:
        out = []
        for bp in bpts:
            p = self.to_dxf(level_id, bp)
            if p is not None:
                out.append(tuple(p))
        return out

    def _level_thing(self, tid: str, kind: str, level: str, bpts: list, data: dict, closed: bool = False,
                     handles: Optional[list] = None, text: Optional[str] = None) -> Thing:
        fr = self.frame(level)
        pts = self._dxf_pts(level, bpts)
        rid = fr.region_id if fr else None
        return Thing(id=tid, kind=kind, level=level, region=rid, file=fr.file if fr else None,
                     mpu=fr.metres_per_unit if fr else None, points=pts, bpoints=[tuple(p) for p in bpts],
                     box=box_of(pts), closed=closed, handles=handles or [], text=text, data=data)

    # ------------------------------------------------------------------------------------------------ elevations (round S13)
    ELEVATION_ITEMS = (("storey", "storey_line", "storey_lines"), ("ground", "ground_line", "ground"), ("roof", "roof_line", "roof"),
                       ("parapet", "parapet", "parapet"), ("balcony", "balcony", "balconies"), ("sil", "setback", "silhouette"),
                       ("band", "band", "bands"))

    def elevations(self) -> dict:
        """``{view id: drawn_elevation record}`` of the project's section and elevation regions (and ``other`` regions that
        ``sheets.elevation_shape.classify_region`` takes for a view), read once from the converted drawings; ``{}`` where there are none."""
        if self._elev is None:
            self._elev = {}
            try:
                from wenart.reading_check import elevation as EL

                notes: list = []
                recs = EL.drawn_records(self.reading_dir or Path("."), self.building, self.sheets, notes, dxf_of=self.dxf_path,
                                        regions_out=self._elev_regions)
                self._elev = {r["id"]: r for r in recs}
                self.elevation_notes = notes
            except Exception as exc:  # noqa: BLE001 - a project without readable drawings has no elevations
                self.elevation_notes = [f"elevations not read: {type(exc).__name__}: {str(exc)[:160]}"]
        return self._elev

    def elevation_item(self, ref: str):
        """``(record, feature, item)`` of an elevation id (``es_<region>_<side>[_<kind>_<nnn>]``), or None. ``feature`` is the proposal's
        feature of that item (``schemas.ELEVATION_FEATURES``), ``view`` for the record itself."""
        recs = self.elevations()
        if ref in recs:
            return recs[ref], "view", recs[ref]
        for rec in recs.values():
            if not ref.startswith(rec["id"] + "_"):
                continue
            tail = ref[len(rec["id"]) + 1:]
            for token, feature, key in self.ELEVATION_ITEMS:
                if not tail.startswith(token + "_"):
                    continue
                rows = rec.get(key)
                for row in (rows if isinstance(rows, list) else [rows]):
                    if isinstance(row, dict) and row.get("id") == ref:
                        return rec, feature, row
        return None

    def elevation_region(self, rid: str):
        self.elevations()
        return self._elev_regions.get(rid)

    def resolve(self, ref: str) -> Thing:
        """The drawn thing a reference names (the module docstring); ``ResolveError`` says what is wrong with a bad one."""
        ref = str(ref).strip()
        if not ref:
            raise ResolveError("empty reference")
        if ref.startswith("es_"):
            hit = self.elevation_item(ref)
            if hit is None:
                raise ResolveError(f"{ref}: no view or item of the drawn elevations of {self.project} has this id")
            rec, feature, row = hit
            return Thing(id=ref, kind="elevation_item", region=rec["region"], file=rec.get("file"), mpu=rec.get("mpu"),
                         text=f"{feature} of {rec['id']}", data={"view": rec["id"], "feature": feature, "item": row})
        if ref.startswith("image:"):
            return self.image_box(ref)
        if ref in self.regions:
            r = self.regions[ref]
            box = tuple(r["box"]) if r.get("box") else None
            return Thing(id=ref, kind="region", level=self.level_of_region(ref), region=ref, file=r.get("file"),
                         mpu=r.get("metres_per_unit"), box=box,
                         points=[((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)] if box else [], data=r)
        if ref in self.levels:
            lv = self.levels[ref]
            rid = self.level_region(ref)
            r = self.regions.get(rid or "") or {}
            box = tuple(r["box"]) if r.get("box") else None
            return Thing(id=ref, kind="level", level=ref, region=rid, file=r.get("file"),
                         mpu=self.mpu_of(rid, ref), box=box,
                         points=[((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)] if box else [], data=lv)
        if ref in self.walls:
            w = self.walls[ref]
            hs: list = []
            for ev in w.get("evidence") or []:
                hs += RN.parse_handles(str(ev.get("entity") or ""))
            return self._level_thing(ref, "wall", w.get("level_id"), [tuple(w["start"]), tuple(w["end"])], w,
                                     handles=hs[:RN.MAX_HIGHLIGHT_HANDLES])
        if ref in self.openings:
            o = self.openings[ref]
            hs = []
            for ev in o.get("evidence") or []:
                hs += RN.parse_handles(str(ev.get("entity") or ""))
            return self._level_thing(ref, "opening", o.get("level_id"), [tuple(o["center"])], o,
                                     handles=hs[:RN.MAX_HIGHLIGHT_HANDLES])
        if ref in self.tag_rows:
            r = self.tag_rows[ref]
            if r.get("level_id") in self.levels and r.get("at"):
                return self._level_thing(ref, "size_tag", r["level_id"], [tuple(r["at"])], r, text=r.get("text"))
            raise ResolveError(f"{ref} is a size tag with no level or no place: it cannot be pointed at")
        if ref in self.stairs:
            f = self.stairs[ref]
            fp = f.get("footprint") or {}
            c = fp.get("center") or [0, 0]
            sx, sy = (fp.get("size") or [0, 0])[:2]
            hs = []
            for ev in f.get("evidence") or []:
                hs += RN.parse_handles(str(ev.get("entity") or ""))
            half = max(sx, sy) / 2.0
            return self._level_thing(ref, "stair", f.get("level_id"),
                                     [(c[0] - half, c[1] - half), (c[0] + half, c[1] + half)], f,
                                     handles=hs[:RN.MAX_HIGHLIGHT_HANDLES])
        if ref in self.rooms:
            rm = self.rooms[ref]
            return self._level_thing(ref, "room", rm.get("level_id"), [tuple(p) for p in rm.get("polygon") or []], rm,
                                     closed=True, text=rm.get("label"))
        if ref in self.marks:
            m = self.marks[ref]
            hs = []
            for ev in m.get("evidence") or []:
                hs += RN.parse_handles(str(ev.get("entity") or ""))
            return self._level_thing(ref, "level_mark", m.get("level_id"), [tuple(m["point"])] if m.get("point") else [],
                                     m, handles=hs, text=m.get("raw"))
        for pool, kind in ((self.spaces, "outdoor_space"), (self.site_items, "site_item")):
            if ref in pool:
                x = pool[ref]
                lid = x.get("level_id")
                poly = [tuple(q[:2]) for q in x.get("polygon") or [] if len(q) >= 2]
                if not poly and x.get("start") and x.get("end"):
                    poly = [tuple(x["start"][:2]), tuple(x["end"][:2])]
                if lid in self.levels and poly:
                    return self._level_thing(ref, kind, lid, poly, x, closed=len(poly) >= 3, text=x.get("label"))
                # round R6 (cause 3): a drawn area with no outline (a label on an open terrace: ``sa_L3_gezilemeyen_teras``) is still a thing of
                # its level: it stands where its label's anchor is
                if lid in self.levels and isinstance(x.get("anchor"), (list, tuple)) and len(x["anchor"]) >= 2:
                    return self._level_thing(ref, kind, lid, [tuple(x["anchor"][:2])], x, text=x.get("label"))
                raise ResolveError(f"{ref} is a {kind} of the site with no level or no outline: it cannot be pointed at")
        if ref in self.slabs:                                 # round R6 (cause 3): a slab is a thing of the level above it, at its outline
            x = self.slabs[ref]
            lid = x.get("above_level_id") or x.get("below_level_id")
            poly = [tuple(q[:2]) for q in x.get("outline") or [] if isinstance(q, (list, tuple)) and len(q) >= 2]
            if lid in self.levels and poly:
                return self._level_thing(ref, "slab", lid, poly, x, closed=len(poly) >= 3)
            raise ResolveError(f"{ref} is a slab with no level or no outline: it cannot be pointed at")
        m = re.match(r"^ls_(.+)_(\d{3,})$", ref)
        if m and m.group(1) in self.levels:
            for ls in self.line_sets(m.group(1)):
                if ls["id"] == ref:
                    pts = [tuple(p) for p in (ls.get("line") or [])] or ([tuple(ls["place"])] if ls.get("place") else [])
                    return self._level_thing(ref, "line_set", ls["level"], pts, ls, text=ls.get("layer"))
            raise ResolveError(f"line set {ref}: the reading of {m.group(1)} has no such decision (a stored reading holds none; "
                               f"point at a wall id instead)")
        m = re.match(r"^gp_(.+)_(\d{3,})$", ref)
        if m and m.group(1) in self.levels:
            for gp in self.gap_decisions(m.group(1)):
                if gp["id"] == ref:
                    return self._level_thing(ref, "gap", gp["level"], [tuple(gp["place"])], gp)
            raise ResolveError(f"gap {ref}: the reading of {m.group(1)} has no such decision")
        t = self.entity_thing(ref)
        if t is not None:
            return t
        raise ResolveError(f"{ref}: no region, level, wall, opening, stair, room, outdoor space, site item, level mark, line set, gap, text or entity of "
                           f"{self.project} has this id")

    def exists(self, ref: str) -> bool:
        try:
            self.resolve(ref)
            return True
        except ResolveError:
            return False

    # ------------------------------------------------------------------------------------------------ image boxes
    def image_box(self, ref: str) -> Thing:
        m = IMAGE_RE.match(ref)
        if not m:
            raise ResolveError(f"{ref}: a pixel box is image:<name>:x0,y0,x1,y1 (pixels of the packet image)")
        name = m.group(1)
        info = self.images.get(name)
        if info is None:
            raise ResolveError(f"{ref}: the packet has no image named {name} (see images.json)")
        x0, y0, x1, y1 = (float(v) for v in m.groups()[1:])
        w, h = info["size"]
        banner = info.get("banner_px", 0)
        if not (0 <= min(x0, x1) and max(x0, x1) <= w and 0 <= min(y0, y1) and max(y0, y1) <= h):
            raise ResolveError(f"{ref}: the box lies outside the image ({w} x {h} px)")
        wx0, wy0, wx1, wy1 = info["window"]
        ph = h - banner

        def px(xp, yp):
            return (wx0 + xp / w * (wx1 - wx0), wy1 - (yp - banner) / ph * (wy1 - wy0))
        a, b = px(min(x0, x1), max(y0, y1)), px(max(x0, x1), min(y0, y1))
        box = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
        rid = info.get("region") or self.region_at(info.get("file"), ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2))
        lid = info.get("level") or self.level_of_region(rid)
        t = Thing(id=ref, kind="image_box", level=lid, region=rid, file=info.get("file"), mpu=self.mpu_of(rid, lid),
                  box=box, points=[((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)])
        if lid:
            bps = [self.to_building(lid, (box[0], box[1])), self.to_building(lid, (box[2], box[3]))]
            if all(bps):
                t.bpoints = [tuple(p) for p in bps]
        return t

    # ------------------------------------------------------------------------------------------------ what lies at a thing
    def things_in(self, thing: Thing, reach_m: float = 0.0, limit: int = 40) -> list:
        """The reading's own items (walls, openings, stairs, rooms, line sets, level marks) near a thing, by id, nearest first,
        and the texts and layers of the drawing in its box: how a pixel box is resolved to drawn things."""
        from shapely.geometry import LineString, Point, Polygon
        from shapely.geometry import box as sbox

        out: list = []
        lid = thing.level
        if thing.bpoints and lid:
            lo = (min(p[0] for p in thing.bpoints) - reach_m, min(p[1] for p in thing.bpoints) - reach_m)
            hi = (max(p[0] for p in thing.bpoints) + reach_m, max(p[1] for p in thing.bpoints) + reach_m)
            win = sbox(lo[0], lo[1], hi[0], hi[1])
            cen = Point((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)

            def hit(pts):
                if not pts:
                    return None
                g = Point(pts[0]) if len(pts) == 1 else LineString(pts)
                return round(g.distance(cen), 3) if g.intersects(win) else None
            for w in self.reading.of_level("walls", lid):
                d = hit([tuple(w["start"]), tuple(w["end"])]) if w.get("start") and w.get("end") else None
                if d is not None:
                    out.append((d, w["id"], "wall"))
            for o in self.reading.of_level("openings", lid):
                d = hit([tuple(o["center"])]) if o.get("center") else None
                if d is not None:
                    out.append((d, o["id"], "opening"))
            for f in self.reading.of_level("furniture", lid):
                if f.get("type") in ("stair", "ramp"):
                    c = (f.get("footprint") or {}).get("center")
                    d = hit([tuple(c)]) if c else None
                    if d is not None:
                        out.append((d, f["id"], "stair"))
            for ls in self.line_sets(lid):
                pts = [tuple(p) for p in (ls.get("line") or [])] or ([tuple(ls["place"])] if ls.get("place") else [])
                d = hit(pts)
                if d is not None:
                    out.append((d, ls["id"], "line_set"))
            for rm in self.reading.of_level("rooms", lid):
                poly = rm.get("polygon")
                if poly and len(poly) >= 3:
                    pg = Polygon(poly)
                    if pg.is_valid and pg.intersects(win):
                        out.append((round(pg.distance(cen), 3), rm["id"], "room"))
            for m in self.marks.values():
                if m.get("level_id") == lid and m.get("point"):
                    d = hit([tuple(m["point"])])
                    if d is not None:
                        out.append((d, m["id"], "level_mark"))
        out.sort(key=lambda t: (t[0], t[1]))
        return [{"id": i, "kind": k, "distance_m": round(d, 3)} for d, i, k in out[:limit]]

    # ------------------------------------------------------------------------------------------------ distances
    def metres_between(self, a: Thing, b: Thing) -> Optional[float]:
        """The distance of two things' centres in metres: in the building's metres where both have them, else in DXF units times
        the metres per unit when they share a drawing file; None when they are not comparable."""
        ca, cb = a.bcentre(), b.bcentre()
        if ca and cb:
            return math.hypot(ca[0] - cb[0], ca[1] - cb[1])
        pa, pb = a.centre(), b.centre()
        if pa and pb and a.file == b.file and (a.mpu or b.mpu):
            return math.hypot(pa[0] - pb[0], pa[1] - pb[1]) * float(a.mpu or b.mpu)
        return None


# ------------------------------------------------------------------------------------------------------ the reading dir
def copy_reading(src_dir: Path, dest: Path) -> None:
    """A fresh pipeline output into a packet's ``reading/``: ``building.json``, ``sheets.json``, the reading check's files and
    the converted drawings (a link where the file is large)."""
    src_dir, dest = Path(src_dir), Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("building.json", "sheets.json"):
        if (src_dir / name).is_file():
            shutil.copy2(src_dir / name, dest / name)
    rc = src_dir / "reading_check"
    if rc.is_dir():
        (dest / "reading_check").mkdir(exist_ok=True)
        for f in sorted(rc.glob("*.json")):
            if f.name.startswith("decisions_") or f.name in ("reading_check.json", "conventions.json"):
                shutil.copy2(f, dest / "reading_check" / f.name)
    conv = src_dir / "converted"
    if conv.is_dir():
        (dest / "converted").mkdir(exist_ok=True)
        for f in sorted(conv.glob("*.dxf")):
            target = dest / "converted" / f.name
            if not target.exists():
                shutil.copy2(f, target)
