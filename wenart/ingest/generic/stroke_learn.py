"""Round A2 (4 Dec 2026): stroke roles learned from real drawings' own layer names (user: "train the rules on real
layer names").

What: the evidence the stroke-role pass (``generic.stroke_roles``) adds on top of round A's geometric motifs, for the
strokes of layers that say nothing:

- **the block vote** (``sr_block_vote``): a block keeps its name when a drawing is flattened onto one layer. The
  strokes of an INSERT whose block name says door, window, stair, sanitary ware or furniture (the words of
  ``layer_names`` and ``BLOCK_WORDS``, the innermost named block of a nested chain deciding) take that role
  (``block_role``; view and building-part words are qualifiers, round A2b), unless the block is larger than its
  object (``ROLE_CAP_M``; a run, short side up to ``RUN_SHORT_M``, may be long: ``RUN_CAP_M``) or the stroke is a
  wall's face in its context (``_wall_faces``: both faces of the pair meet a wall); one block definition inserted
  ``REPEAT_MIN`` times or more whose name says nothing is a symbol
  (role ``symbol``: never wall faces, nothing else; ``sr_block_symbol``), unless it is a column (a filled or bare box up
  to ``COLUMN_MAX_M``) or a definition as big as a building part (``SYMBOL_MAX_M``).
- **the learned verifier** (``sr_verifier``, staged): every candidate a motif detector makes (round A's window bundles,
  tread runs, fixture boxes and door leaves, decided or not) and the relaxed generators' (``extra_candidates``: bundles
  of two to eight nearly equal lines with what their box holds, runs at an uneven pitch, closed outlines of any shape)
  is scored by a logistic model (the Milestone 14 ranker's numerics, kind ``stroke_role``,
  ``wenart/reading_check/models/stroke_role.json``; one model per proposed role, form ``BINARY``) from metric,
  scale-free features of the group (``group_features``, ``derived_features``: counts, lengths and spacings in metres and
  in wall thicknesses, end closure, a swing at an end, nearby swings, hatch, texts and dimensions, blocks, the
  neighbourhood); a role is given only when the model has it ON (``model["on"]``) and the probability reaches the
  role's threshold (chosen on the training folds for precision .90). Hard constraints stay rules (a swing arc with its
  leaf is a door; a fixture box holding a swing, a hatch or a comb is no fixture: those candidates are never made).

The reader's own guard of the round (``openings._no_fixture_roles``, ``sr_fixture_no_window``): a stroke this pass made
furniture, sanitary or symbol is no line of a window in a wall gap.

The training table comes from the named strokes of the real projects (their layer names as labels, the names stripped
for the detectors), never from the synthetic projects or the bench (our own generator: test only). Each stroke's label
is its layer name's role (``label_of``); layers whose name gives two roles of different kinds are left out (listed).

Why: round A's motifs held on the bench (precision .96 - 1.0) but not on the named strokes of real drawings (window
.65, stair .55, sanitary .39, furniture .17): door frames, thresholds and piers drawn in plaster and masonry lines,
furniture, hatch and dimension lines, door blocks and text frames look like the bench's windows, treads and boxes.

How: pure functions of the stroke-role pass's canonical view (``stroke_roles._View``) and the page's texts and
dimensions; the model is plain JSON read once per process (``ranker.load_model``). No geometry is made.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Optional

KIND = "stroke_role"
CLASSES = ("window", "door", "stair", "sanitary", "furniture", "other")
PROPOSED = ("window", "door", "stair", "sanitary", "furniture")
REPEAT_MIN = 3                 # a block definition inserted this many times on a page is a symbol
SYMBOL_MAX_M = 3.2             # ... up to this size (a bigger repeated block is a building part: a flat, a core)
COLUMN_MAX_M = 1.0             # a repeated block of one closed squat box this small (or a filled hatch) is a column
SYMBOL = "symbol"
BINARY = "binary per role"     # the verifier model form: one logistic model per proposed role
# fix round (review of 4 Dec 2026): a voted block no bigger than its object (long side, short side; metres): a block
# over the cap is a room or a building part drawn with its walls (a 'WC-TRAKT', a floor 'PIANO TERRA'): no vote,
# logged. Round A2b: decided by shape too: a run (short side up to ``RUN_SHORT_M``) may be long (a kitchen or wardrobe
# run, a vanity or urinal row: ``RUN_CAP_M``)
ROLE_CAP_M = {"door": (3.5, 2.5), "window": (6.0, 1.5), "stair": (8.0, 5.0), "sanitary": (3.2, 3.2),
              "furniture": (5.0, 3.2)}
RUN_SHORT_M = 1.0
RUN_CAP_M = {"sanitary": 6.0, "furniture": 8.0}
# round A2b: a wall's faces drawn in a voted block are decided in context (``_wall_faces``)
FACE_RUN_M = 1.5               # a voted stroke with a parallel partner overlapping this long ...
WALL_PAIR_M = (0.08, 0.6)      # ... at a wall's thickness (up to 1.5 page wall thicknesses) is a wall face: no vote,
FACE_ROLES = ("stair", "sanitary", "furniture")   # ... in a block of these roles (an opening's block holds no wall),
TOUCH_M = 0.01                 # ... when both its faces meet a wall (a wall face outside the block, or another wall
                               # pair of the block) within this, end to end or as a T
COMB_BAND_M = 1.0              # a line with two more parallels of its block within this across is a run (treads,
                               # shelves, a sofa's layers, a wardrobe's rail): no wall face unless both its ends are
                               # corners (a ring's wall beside a flight)

# block words beyond ``layer_names.ROLES`` (a block is a symbol: its name names the object, a layer's names the trade)
BLOCK_WORDS: dict = {
    "door": ("KAPI", "DOOR", "DOORS", "TUER", "TUEREN", "PORTE", "PUERTA", "PORTA", "DOOR-SINGLE", "DOOR-DOUBLE"),
    "window": ("PENCERE", "PENC", "WINDOW", "WIN", "WDW", "FENSTER", "FENETRE", "VENTANA", "FINESTRA", "DOGRAMA"),
    "stair": ("MERDIVEN", "STAIR", "STAIRS", "TREPPE", "ESCALIER", "ESCALERA", "SCALA", "BASAMAK", "RAMPA"),
    "sanitary": ("WC", "KLOZET", "KLOSET", "LAVABO", "DUS", "DUSA", "KUVET", "PISUAR", "TOILET", "TOILETTE",
                 "BASIN", "SHOWER", "BATH", "BATHTUB", "TUB", "URINAL", "BIDET", "WASCHBECKEN", "DUSCHE", "KLZ",
                 "BADEWANNE", "LAVABOS", "DOUCHE", "BAIGNOIRE", "INODORO", "DUCHA", "BANERA", "WASHBASIN", "VITRIFIYE",
                 "SANITARY", "ALATURKA", "TAHARET", "HELA"),
    "furniture": ("MOBILYA", "FURNITURE", "FURN", "BED", "YATAK", "SOFA", "KOLTUK", "KANEPE", "MASA", "TABLE",
                  "SANDALYE", "CHAIR", "DOLAP", "WARDROBE", "KOMODIN", "TV", "SEHPA", "BUZDOLABI", "FRIDGE", "OCAK",
                  "FIRIN", "OVEN", "STOVE", "BULASIK", "CAMASIR", "WASHER", "DESK", "EVYE", "SINK", "KITCHEN",
                  "MUTFAK", "BETT", "TISCH", "STUHL", "SCHRANK", "LIT", "CHAISE", "CANAPE", "ARMOIRE", "CAMA", "MESA",
                  "SILLA", "ARMARIO", "TEFRIS", "ESYA", "PIYANO", "KITAPLIK", "BENCH", "ARMCHAIR", "BERJER", "PUF",
                  "HALI", "RUG", "LETTO", "DIVANO", "TAVOLO", "SEDIA", "ARMADIO", "BOOKCASE", "SHELF", "SHELVES"),
}
# fix round (review of 4 Dec 2026): words that never vote: 'TASI' (Turkish 'stone of'), 'BANK', 'DR', and the
# operation words of a sash or a leaf ('SURME', 'SLIDING', 'KAYAR': 'SURME DOLAP', 'SLIDING-WARDROBE' are wardrobes)
BLOCK_IGNORE = frozenset({"TASI", "BANK", "DR", "SURME", "SLIDING", "KAYAR", "FOLDING"})
# round A2b: view and building-part words are qualifiers, stripped before the object words are read ('WC PLAN', 'Sofa -
# Plan', 'Badewanne Grundriss', 'WC pianta', 'Floor-standing WC', 'KAT MERDIVENI', 'WING CHAIR', 'DAIRE MASA'); a name
# left with no object word names none ('PIANO TERRA', 'A KANAT', 'STAIR-CORE' keeps its stair: the caps and the wall
# faces guard a building part)
BLOCK_QUALIFIERS = frozenset({"PLAN", "PLANI", "PIANTA", "GRUNDRISS", "FLOOR", "KAT", "ETAGE", "PIANO", "PISO", "VIEW",
                              "TOP", "STANDING", "MOUNTED", "LEVEL", "ELEVATION", "CEPHE", "SECTION", "KESIT", "DETAIL",
                              "DETAY", "DAIRE", "FLAT", "APARTMENT", "WOHNUNG", "CORE", "CEKIRDEK", "WING", "KANAT",
                              "TRAKT"})
# ... and a name that holds one of these is a drawing's annotation, never one object: a scale bar ('SCALA GRAFICA',
# 'ESCALA GRAFICA'), a table of areas, a title block, a north arrow, a legend, notes, a level mark, a benchmark; a
# drawing scale in the name ('1:100') is a qualifier, but then 'SCALA' is the Italian scale, no stair
BLOCK_VETO = frozenset({"GRAFICA", "GRAPHIC", "GRAFIK", "SCALE", "SCALEBAR", "OLCEK", "MASSSTAB", "ECHELLE", "NORTH",
                        "NORD", "KUZEY", "TITLE", "ANTET", "CARTOUCHE", "LEGEND", "LEJANT", "AREA", "AREAS", "ALAN",
                        "SCHEDULE", "CIZELGE", "NOTES", "NOTLAR", "KOT", "BENCHMARK"})
SCALE_AMBIGUOUS = frozenset({"SCALA", "ESCALA"})
# the words that count inside a run-together name ('ebeveynlavabo': a parents' basin): object words only, never a
# building word ('OUTDOORS', 'PORTAL', 'TABLETTE', 'ESCALA' are no door, table or stair)
BLOCK_SUBWORDS: dict = {
    "window": ("PENCERE", "FENSTER", "FENETRE", "VENTANA", "FINESTRA"),
    "stair": ("MERDIVEN", "ESCALIER", "ESCALERA"),
    "sanitary": ("LAVABO", "KLOZET", "KLOSET", "TOILET", "BATHTUB", "WASHBASIN", "PISUAR", "URINAL", "DUSCHE",
                 "BADEWANNE", "WASCHBECKEN", "INODORO", "BAIGNOIRE"),
    "furniture": ("YATAK", "KOLTUK", "KANEPE", "SANDALYE", "KOMODIN", "BUZDOLABI", "BULASIK", "CAMASIR", "WARDROBE",
                  "DOLAP", "GARDIROP", "WASHER"),
}
RATIO_RE = None                # a drawing scale in a block's name ('1:100', '1/50', '1-200'): compiled on first use
import re as _re  # noqa: E402
ANON_RE = _re.compile(r"^(?:\*|[A-Za-z]?\$C[0-9A-Fa-f]{4,})")   # an anonymous ('*U12') or pasted ('A$C1BED2F3A') block
WALL_BLOCK_ROLES = ("wall", "plaster", "structure")
OBJECT_ROLES = ("door", "window", "stair", "sanitary", "furniture")


def _words(name: str) -> set:
    from wenart.ingest.generic import layer_names as LN
    return LN._words(name)


def block_role(name: Optional[str]) -> Optional[str]:
    """The role a block's name gives (``door``, ``window``, ``stair``, ``sanitary``, ``furniture``, a wall role), None
    when it says nothing or more than one thing. Every word of the name is read: the words of ``layer_names`` (glass
    and sill as window, the wall heads as a prefix: 'DUVARI') and of ``BLOCK_WORDS`` (words of two letters or more; a
    single letter is never read: real13's furniture block 'd3' is no door), and the object words of
    ``BLOCK_SUBWORDS`` inside a run-together name; a word of ``BLOCK_IGNORE`` is not read, and the view and
    building-part words of ``BLOCK_QUALIFIERS`` ('PLAN', 'Grundriss', 'pianta', 'floor-standing', 'KAT', 'WING') are
    stripped first (round A2b): a name left with no object word names none. A name holding a word of ``BLOCK_VETO``
    names a drawing's annotation: None; a drawing scale in the name is a qualifier ('LAVABO 1-50'), but then 'SCALA' is
    the scale. German 'Tür' folds to 'TUR', a door word of ``layer_names`` (the door's size cap guards the Turkish
    'tür', a type). Two object roles (a stair and a wall: 'MERDIVEN DUVARI'; a door and a window) give None, sanitary
    ware and furniture together sanitary ware ('LAVABO DOLABI')."""
    import re
    from wenart.ingest.generic import layer_names as LN
    from wenart.textfold import fold_ascii

    global RATIO_RE
    if not name:
        return None
    # a block bound from an external reference keeps its drawing's name in front ('xref_1+1_B_PLAN$0$klozet1',
    # 'XREF|DOOR'): the block's own name is the last part
    name = str(name).split("$0$")[-1].split("|")[-1]
    if not name or ANON_RE.match(name):
        return None                        # an anonymous or pasted block ('*U12', 'A$C1BED2F3A'): its name is a code
    if RATIO_RE is None:
        RATIO_RE = re.compile(r"(?<!\d)1\s*[:/\-]\s*(?:20|25|50|100|200|250|500|1000)(?!\d)")
    words = _words(name) - BLOCK_IGNORE - BLOCK_QUALIFIERS
    if words & BLOCK_VETO:
        return None
    if RATIO_RE.search(fold_ascii(str(name))):
        words -= SCALE_AMBIGUOUS           # 'SCALA 1:100' is a scale; 'LAVABO 1-50', 'KAPI 1/50' keep their object
    roles = set()
    for role, vocab in LN.ROLES.items():
        if words & set(vocab):
            roles.add("window" if role in ("glass", "sill") else role)
    for w in words:
        if any(len(w) > len(head) and w.startswith(head) for head in LN.ROLES["wall"]):
            roles.add("wall")
    for role, vocab in BLOCK_WORDS.items():
        if words & {v for v in vocab if len(v) > 1}:
            roles.add(role)
    for role, vocab in BLOCK_SUBWORDS.items():
        if any(v in w for w in words for v in vocab):
            roles.add(role)
    if not roles:
        return None
    if roles - set(OBJECT_ROLES) - set(WALL_BLOCK_ROLES):
        return None                        # a dimension, text, axis, hatch ... block: none of the plan's objects
    walls = roles & set(WALL_BLOCK_ROLES)
    objects = roles & set(OBJECT_ROLES)
    if walls:
        return None if objects else sorted(walls)[0]
    if len(objects) == 1:
        return objects.pop()
    if objects == {"sanitary", "furniture"}:
        return "sanitary"
    return None


def insert_levels(st) -> list:
    """``[(insert key, block name)]`` of a stroke's INSERT chain, outermost first (``INSERT:4B/3/0`` in blocks
    ``A/B``: ``[("INSERT:4B", "A"), ("INSERT:4B/3", "B")]``); [] for a stroke drawn in model space."""
    if not st.block:
        return []
    sid = str(st.id)
    if not sid.startswith("INSERT:"):
        return []
    parts = sid.split("/")
    names = str(st.block).split("/")
    out = []
    for k, name in enumerate(names):
        if k + 1 > len(parts) - 1 and k > 0:
            break
        out.append(("/".join(parts[:k + 1]), name))
    return out


def block_index(strokes) -> tuple:
    """``(levels, inserts)``: each block stroke's INSERT chain (``insert_levels``, by stroke index) and, per block
    definition name, the insert keys it is drawn by (one definition inserted many times is a symbol)."""
    inserts = defaultdict(set)
    levels = {}
    for i, st in enumerate(strokes):
        lv = insert_levels(st)
        if lv:
            levels[i] = lv
            for key, name in lv:
                inserts[name].add(key)
    return levels, inserts


class BlockIndex:
    """The light context of the block vote (no texts or swings; the page's wall thickness only when asked)."""

    def __init__(self, strokes, view=None):
        self.levels, self.inserts = block_index(strokes)
        self.view = view
        self._wall_t = None

    @property
    def wall_t(self) -> float:
        if self._wall_t is None:
            self._wall_t = wall_thickness(self.view) if self.view is not None else 0.2
        return self._wall_t


# --------------------------------------------------------------------------------------------------- page context
class PageContext:
    """What the features look at around a group, in metres: swing arcs, texts, dimension ends, hatch boxes, block
    inserts per definition and the page's wall thickness."""

    def __init__(self, view, page=None):
        from wenart.ingest.generic import stroke_roles as SR

        self.view = view
        unit = view.unit
        self.cell = 0.5
        self.swings = defaultdict(list)        # cell -> [(centre, r)]
        self.texts = defaultdict(list)         # cell -> [(x0, y0, x1, y1)]
        self.dims = defaultdict(list)          # cell -> [point]
        self.hatch = []                        # [(x0, y0, x1, y1)]
        for i, st in enumerate(view.strokes):
            if st.arc is not None and SR._swing_size(st.arc, unit):
                c = (st.arc["center"][0] * unit, st.arc["center"][1] * unit)
                self.swings[self._key(c)].append((c, float(st.arc["radius"]) * unit))
            if "#" in str(st.id) and st.closed:
                x0, y0, x1, y1 = st.bbox()
                self.hatch.append((x0 * unit, y0 * unit, x1 * unit, y1 * unit))
        for t in (getattr(page, "texts", None) or []) if page is not None else []:
            x0, y0, x1, y1 = t.box
            b = (x0 * unit, y0 * unit, x1 * unit, y1 * unit)
            self.texts[self._key(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))].append(b)
        for d in (getattr(page, "dimensions", None) or []) if page is not None else []:
            for p in (d.p1, d.p2):
                q = (p[0] * unit, p[1] * unit)
                self.dims[self._key(q)].append(q)
        self.hatch_tree = None
        if self.hatch:
            from shapely.strtree import STRtree
            self.hatch_tree = STRtree([SR._bbox_geom(b) for b in self.hatch])
        self.levels, self.inserts = block_index(view.strokes)
        self.wall_t = wall_thickness(view)

    def _key(self, p):
        return (int(math.floor(p[0] / self.cell)), int(math.floor(p[1] / self.cell)))

    def _cells(self, bb, pad):
        x0, y0, x1, y1 = bb
        for gx in range(int(math.floor((x0 - pad) / self.cell)), int(math.floor((x1 + pad) / self.cell)) + 1):
            for gy in range(int(math.floor((y0 - pad) / self.cell)), int(math.floor((y1 + pad) / self.cell)) + 1):
                yield (gx, gy)

    def swings_near(self, bb, pad) -> int:
        n = 0
        for k in self._cells(bb, pad + 1.2):
            for c, r in self.swings.get(k, ()):
                if bb[0] - pad - r <= c[0] <= bb[2] + pad + r and bb[1] - pad - r <= c[1] <= bb[3] + pad + r:
                    # the swing's own box (centre +- r) meets the grown group box
                    n += 1
        return n

    def texts_near(self, bb, pad) -> int:
        n = 0
        for k in self._cells(bb, pad + 1.0):
            for t in self.texts.get(k, ()):
                if t[0] <= bb[2] + pad and t[2] >= bb[0] - pad and t[1] <= bb[3] + pad and t[3] >= bb[1] - pad:
                    n += 1
        return n

    def dims_near(self, bb, pad) -> int:
        n = 0
        for k in self._cells(bb, pad):
            for q in self.dims.get(k, ()):
                if bb[0] - pad <= q[0] <= bb[2] + pad and bb[1] - pad <= q[1] <= bb[3] + pad:
                    n += 1
        return n

    def hatch_cover(self, bb) -> float:
        """The share of the group box's area inside hatch boxes (the largest one)."""
        if self.hatch_tree is None:
            return 0.0
        from wenart.ingest.generic import stroke_roles as SR
        g = SR._bbox_geom(bb)
        area = max(g.area, 1e-9)
        best = 0.0
        for k in self.hatch_tree.query(g):
            h = self.hatch[int(k)]
            ix = max(0.0, min(h[2], bb[2]) - max(h[0], bb[0]))
            iy = max(0.0, min(h[3], bb[3]) - max(h[1], bb[1]))
            if bb[2] - bb[0] < 1e-6 or bb[3] - bb[1] < 1e-6:     # a line's box: its length inside
                inside = ix if bb[2] - bb[0] >= bb[3] - bb[1] else iy
                full = max(bb[2] - bb[0], bb[3] - bb[1], 1e-9)
                best = max(best, inside / full if (ix > 0 or iy > 0) and h[0] <= bb[2] and h[1] <= bb[3] else 0.0)
            else:
                best = max(best, ix * iy / area)
        return min(1.0, best)


def wall_thickness(view) -> float:
    """The page's typical wall thickness in metres: the median distance between long parallel segments (1.5 m or more)
    that overlap along half their length 0.05 - 0.6 m apart (a face pair); 0.2 when none."""
    longs = [j for j, s in enumerate(view.segs) if s[2] >= 1.5]
    if len(longs) > 4000:
        longs = longs[::max(1, len(longs) // 4000)]
    found = []
    for j in longs:
        a, b, L, t = view.segs[j]
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (-u[1], u[0])
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        s0, s1 = sorted((a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]))
        best = None
        for k in view.near(mid, min(L / 2.0, 3.0) + 0.6):
            if k == j:
                continue
            c, d, L2, t2 = view.segs[k]
            dt = abs(t - t2)
            if min(dt, math.pi - dt) > math.radians(1.0) or L2 < 0.5:
                continue
            off = abs((c[0] - a[0]) * n[0] + (c[1] - a[1]) * n[1])
            if not (0.05 <= off <= 0.6):
                continue
            k0, k1 = sorted((c[0] * u[0] + c[1] * u[1], d[0] * u[0] + d[1] * u[1]))
            if min(s1, k1) - max(s0, k0) < 0.5 * min(L, L2):
                continue
            best = off if best is None else min(best, off)
        if best is not None:
            found.append(best)
    if not found:
        return 0.2
    found.sort()
    return found[len(found) // 2]


# --------------------------------------------------------------------------------------------------- features
def derived_features(f: dict) -> dict:
    """The features a linear model cannot make from the others (pure, added in place and returned): how far the band
    is from the page's wall thickness (a window's lines fill its wall's band), a band of a wall's thickness, three to
    eight parallels, both ends closed by the wall's faces."""
    band_t = float(f.get("band_t") or 0.0)
    n_par = float(f.get("n_par") or 0.0)
    f["band_dev"] = abs(math.log(max(band_t, 0.05)))
    f["wall_band"] = 1.0 if 0.5 <= band_t <= 1.6 else 0.0
    f["par_3_8"] = 1.0 if 3 <= n_par <= 8 else 0.0
    f["faces_both"] = 1.0 if float(f.get("ends_faces") or 0.0) >= 2 else 0.0
    f["jamb_both"] = 1.0 if float(f.get("ends_jamb") or 0.0) >= 2 else 0.0
    f["no_swing"] = 1.0 if not f.get("swings_near") and not f.get("door_at_end") else 0.0
    return f


def group_features(ctx: PageContext, idx, role: str, rec: Optional[dict] = None, source: str = "motif") -> dict:
    """Metric, scale-free features of a candidate group (stroke indices ``idx``) proposed as ``role`` (never a project,
    a coordinate or a colour)."""
    view = ctx.view
    unit = view.unit
    sts = [view.strokes[i] for i in idx]
    t = max(ctx.wall_t, 0.05)
    xs0, ys0, xs1, ys1 = [], [], [], []
    for st in sts:
        x0, y0, x1, y1 = st.bbox()
        xs0.append(x0 * unit)
        ys0.append(y0 * unit)
        xs1.append(x1 * unit)
        ys1.append(y1 * unit)
    bb = (min(xs0), min(ys0), max(xs1), max(ys1)) if sts else (0, 0, 0, 0)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    long_, short = max(w, h), min(w, h)
    segs = sorted({j for i in idx for j in view.of_stroke.get(i, ())})
    lens = sorted(view.segs[j][2] for j in segs)
    total = sum(lens)
    dirs = []
    for j in segs:
        a = view.segs[j][3]
        if not any(min(abs(a - d), math.pi - abs(a - d)) <= math.radians(2.0) for d in dirs):
            dirs.append(a)
    n_arc = sum(1 for st in sts if st.arc is not None)
    n_circ = sum(1 for st in sts if st.kind == "circle")
    n_closed = sum(1 for st in sts if st.closed and "#" not in str(st.id))
    n_hatch = sum(1 for st in sts if "#" in str(st.id))
    n_open = sum(1 for st in sts if not st.closed and st.arc is None and st.kind in ("line", "polyline"))
    in_blk = sum(1 for st in sts if st.block)
    blk_roles = defaultdict(int)
    max_ins = 0
    for i in idx:
        lv = ctx.levels.get(i)
        if not lv:
            continue
        r = None
        for key, name in reversed(lv):
            r = block_role(name)
            if r:
                break
        blk_roles[r or "none"] += 1
        max_ins = max(max_ins, max(len(ctx.inserts.get(name, ())) for _k, name in lv))
    # the neighbourhood: segments near the box, long ones (walls) touching it
    near = set()
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    reach = max(long_ / 2.0, 0.25) + 0.3
    near |= view.near((cx, cy), reach)
    own = set(segs)
    near_n = 0
    long_touch = 0
    par_long = 0
    main = view.segs[max(segs, key=lambda j: view.segs[j][2])][3] if segs else 0.0
    for j in near:
        if j in own:
            continue
        a, b, L, ang = view.segs[j]
        if not (min(a[0], b[0]) <= bb[2] + 0.3 and max(a[0], b[0]) >= bb[0] - 0.3 and
                min(a[1], b[1]) <= bb[3] + 0.3 and max(a[1], b[1]) >= bb[1] - 0.3):
            continue
        near_n += 1
        if L >= 1.5:
            if (min(a[0], b[0]) <= bb[2] + 0.03 and max(a[0], b[0]) >= bb[0] - 0.03 and
                    min(a[1], b[1]) <= bb[3] + 0.03 and max(a[1], b[1]) >= bb[1] - 0.03):
                long_touch += 1
            d = abs(ang - main)
            if min(d, math.pi - d) <= math.radians(2.0):
                par_long += 1
    f = {
        "n_strokes": math.log1p(len(sts)), "n_segs": math.log1p(len(segs)), "n_dirs": min(len(dirs), 6),
        "n_arc": min(n_arc, 6), "n_circle": min(n_circ, 6), "share_closed": n_closed / max(1, len(sts)),
        "share_hatch": n_hatch / max(1, len(sts)), "share_open": n_open / max(1, len(sts)),
        "long_m": long_, "short_m": short, "long_t": long_ / t, "short_t": short / t,
        "aspect": short / long_ if long_ > 1e-9 else 0.0, "total_m": math.log1p(total),
        "seg_med_m": lens[len(lens) // 2] if lens else 0.0, "seg_max_m": lens[-1] if lens else 0.0,
        "seg_min_m": lens[0] if lens else 0.0,
        "swings_near": min(ctx.swings_near(bb, 0.15), 4), "texts_near": min(ctx.texts_near(bb, 0.15), 6),
        "texts_in": min(ctx.texts_near(bb, 0.0), 6), "dims_near": min(ctx.dims_near(bb, 0.1), 6),
        "hatch_cover": ctx.hatch_cover(bb),
        "share_block": in_blk / max(1, len(sts)), "block_inserts": math.log1p(max_ins),
        "near_segs": math.log1p(near_n), "long_touch": min(long_touch, 8), "par_long": min(par_long, 8),
        "wall_t": t,
    }
    for r in ("door", "window", "stair", "sanitary", "furniture", "none"):
        f[f"blk_{r}"] = blk_roles.get(r, 0) / max(1, len(sts))
    f["blk_wall"] = sum(v for k, v in blk_roles.items() if k in WALL_BLOCK_ROLES) / max(1, len(sts))
    for r in PROPOSED:
        f[f"prop_{r}"] = 1.0 if role == r else 0.0
    f["src_block"] = 1.0 if source == "block" else 0.0
    if rec is not None:
        f["det_score"] = float(rec.get("score") or 0.0)
        f["det_margin"] = float(rec.get("margin") or 0.0)
        f["det_decided"] = 1.0 if rec.get("role") else 0.0
        for k, v in (rec.get("rivals") or {}).items():
            f[f"riv_{k}"] = float(v)
    # line-group structure (bundles and runs): the offsets of the parallel members across their direction
    # (round A2: the main lines are the members 0.25 m or longer along the longest member's direction; a window's frame
    # profile drawn in many tiny pieces does not hide its lines)
    mains = [j for j in segs if view.segs[j][2] >= 0.25 and
             min(abs(view.segs[j][3] - main), math.pi - abs(view.segs[j][3] - main)) <= math.radians(2.0)]
    f["share_small"] = sum(1 for j in segs if view.segs[j][2] < 0.1) / max(1, len(segs))
    if len(mains) >= 2:
        from wenart.ingest.generic import stroke_roles as SR
        u = (math.cos(main), math.sin(main))
        n = (-u[1], u[0])
        rows = []
        for j in mains:
            a, b, _L, _t = view.segs[j]
            sa, sb = a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]
            rows.append((min(sa, sb), max(sa, sb), ((a[0] + b[0]) * n[0] + (a[1] + b[1]) * n[1]) / 2.0))
        offs = sorted({round(r[2], 3) for r in rows})
        gaps = [b - a for a, b in zip(offs, offs[1:]) if b - a > 0.002]
        s0 = sorted(r[0] for r in rows)[len(rows) // 2]
        s1 = sorted(r[1] for r in rows)[len(rows) // 2]
        f["n_par"] = min(len(offs), 30)
        f["band_m"] = (offs[-1] - offs[0]) if len(offs) > 1 else 0.0
        f["band_t"] = f["band_m"] / t
        f["gap_med_m"] = sorted(gaps)[len(gaps) // 2] if gaps else 0.0
        f["gap_even"] = (min(gaps) / max(gaps)) if gaps and max(gaps) > 0 else 0.0
        f["end_spread_m"] = (max(r[0] for r in rows) - min(r[0] for r in rows) +
                             max(r[1] for r in rows) - min(r[1] for r in rows)) / 2.0
        f["run_m"] = s1 - s0
        f["run_t"] = (s1 - s0) / t
        if f["band_m"] > 0.005:
            mem = set(segs)
            ends = [SR._end_closed(view, u, n, s0, offs[0], offs[-1], mem, -1.0),
                    SR._end_closed(view, u, n, s1, offs[0], offs[-1], mem, 1.0)]
            f["ends_faces"] = sum(1 for e in ends if e and "faces" in e)
            f["ends_jamb"] = sum(1 for e in ends if e and "jamb" in e)
            f["door_at_end"] = 1.0 if SR._door_at_ends(view, u, n, s0, s1, offs[0], offs[-1]) else 0.0
    return derived_features(f)


# --------------------------------------------------------------------------------------------------- candidates
def _seg_tree(view):
    """An STRtree of the view's straight segments (built once per view): what passes near a point, ends or not."""
    tree = getattr(view, "_a2_seg_tree", None)
    if tree is None:
        from shapely.geometry import LineString
        from shapely.strtree import STRtree
        tree = STRtree([LineString([a, b]) for a, b, _L, _t in view.segs])
        view._a2_seg_tree = tree
    return tree


def _parallel(t1: float, t2: float, tol_deg: float = 1.0) -> bool:
    d = abs(t1 - t2)
    return min(d, math.pi - d) <= math.radians(tol_deg)


def _pair_partners(view, j, cands, lo, hi, run) -> list:
    """The segments of ``cands`` parallel to segment ``j`` at ``lo`` - ``hi`` across, overlapping it ``run`` or more."""
    a, b, L, ang = view.segs[j]
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (-u[1], u[0])
    s0, s1 = sorted((a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]))
    out = []
    for k in cands:
        if k == j:
            continue
        c, d, L2, ang2 = view.segs[k]
        if L2 < run or not _parallel(ang, ang2):
            continue
        off = abs((c[0] - a[0]) * n[0] + (c[1] - a[1]) * n[1])
        if not (lo <= off <= hi):
            continue
        k0, k1 = sorted((c[0] * u[0] + c[1] * u[1], d[0] * u[0] + d[1] * u[1]))
        if min(s1, k1) - max(s0, k0) >= run:
            out.append(k)
    return out


def _wall_faces(view, idx, wall_t: float) -> set:
    """Round A2b: the strokes of ``idx`` that are a wall's faces in their context, left out of a stair, sanitary or
    furniture vote: a pair of the block's straight pieces ``FACE_RUN_M`` or longer at a wall's thickness
    (``WALL_PAIR_M``, at most 1.5 page wall thicknesses) overlapping ``FACE_RUN_M`` or more, BOTH of which meet a wall
    face outside the block or another such wall pair of the block (end to end or as a T within ``TOUCH_M``; a wall face
    outside: a piece with its own partner at a wall's thickness), neither of them one of a run of three or more
    parallels of the block within ``COMB_BAND_M`` (treads, shelves, a sofa's layers, a wardrobe's rail) unless both its
    ends are corners (a ring's wall beside a flight); then the shorter pieces of the same walls joined end to end to
    such a face. A stair core or a toilet wing drawn with its walls keeps them; a sofa, a bed, a bookcase, a wardrobe,
    a window's glass lines and a flight's treads, whose lines meet nothing outside or come in runs, keep their vote."""
    from shapely.geometry import Point

    hi = min(WALL_PAIR_M[1], max(1.5 * wall_t, 0.3))
    lo = WALL_PAIR_M[0]
    idx_set = set(idx)
    block = {j for i in idx for j in view.of_stroke.get(i, ())}
    tree = _seg_tree(view)

    def near_segs(p, reach):
        return [int(k) for k in tree.query(Point(p).buffer(reach))]

    def comb(j):
        a, b, L, _t = view.segs[j]
        cands = [k for k in near_segs(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), L / 2.0 + COMB_BAND_M) if k in block]
        offs = set()
        for k in _pair_partners(view, j, cands, 0.002, COMB_BAND_M, min(0.5, 0.5 * L)):
            c, d, _L2, _t2 = view.segs[k]
            n = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L)
            offs.add(round((c[0] - a[0]) * n[0] + (c[1] - a[1]) * n[1], 2))
        return len(offs) >= 2

    face_memo: dict = {}

    def wall_face(k):
        """An outside piece with its own partner at a wall's thickness (outside the block)."""
        if k not in face_memo:
            c, d, L2, _t = view.segs[k]
            cands = [m for m in near_segs(((c[0] + d[0]) / 2, (c[1] + d[1]) / 2), L2 / 2.0 + hi) if m not in block]
            face_memo[k] = bool(_pair_partners(view, k, cands, lo, hi, min(0.5, L2)))
        return face_memo[k]

    pair_lines: dict = {}            # a line of a candidate wall pair of the block -> its partners

    def meets_outside(j):
        a, b, L, ang = view.segs[j]
        for p, q in ((a, b), (b, a)):
            for k in near_segs(p, TOUCH_M):
                if k in block and (k not in pair_lines or k in pair_lines.get(j, ())):
                    continue                 # a line of the block counts only as a line of another wall pair
                c, d, L2, ang2 = view.segs[k]
                if L2 < 0.3:
                    continue
                vx, vy = d[0] - c[0], d[1] - c[1]
                t = max(0.0, min(1.0, ((p[0] - c[0]) * vx + (p[1] - c[1]) * vy) / (L2 * L2)))
                if math.dist(p, (c[0] + t * vx, c[1] + t * vy)) > TOUCH_M:
                    continue
                if _parallel(ang, ang2):
                    # end to end: the outside piece starts at this end and runs away from the piece
                    ux, uy = (p[0] - q[0]) / L, (p[1] - q[1]) / L
                    far = max(((c[0] - p[0]) * ux + (c[1] - p[1]) * uy), ((d[0] - p[0]) * ux + (d[1] - p[1]) * uy))
                    near_end = min(math.dist(p, c), math.dist(p, d)) <= TOUCH_M
                    if not (near_end and far > TOUCH_M):
                        continue
                elif _parallel(ang, ang2, 30.0):
                    continue                 # neither parallel nor a T or a corner (30 degrees or more apart)
                if k in pair_lines or wall_face(k):
                    return True
        return False

    out_segs: set = set()
    long_ = [j for j in block if view.segs[j][2] >= FACE_RUN_M]
    combs = {j: comb(j) for j in long_}
    meets: dict = {}

    def met(j):
        if j not in meets:
            meets[j] = meets_outside(j)
        return meets[j]

    pairs = []
    for j in long_:
        a, b, L, _t = view.segs[j]
        cands = [k for k in near_segs(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), L / 2.0 + hi) if k in combs]
        for k in _pair_partners(view, j, cands, lo, hi, FACE_RUN_M):
            if j < k:
                pairs.append((j, k))
            pair_lines.setdefault(j, set()).add(k)
            pair_lines.setdefault(k, set()).add(j)

    def corner(j):
        """Both ends of the piece are corners: each meets the end of a piece at an angle (a ring of walls; a tread, a
        shelf or a wardrobe's line meets a wall or a side as a T)."""
        a, b, L, ang = view.segs[j]
        for p in (a, b):
            if not any(not _parallel(ang, view.segs[k][3], 30.0) and
                       min(math.dist(p, view.segs[k][0]), math.dist(p, view.segs[k][1])) <= TOUCH_M
                       for k in near_segs(p, TOUCH_M) if k != j):
                return False
        return True

    # a pair is a wall when both its lines meet a wall (one outside the block, or another wall pair of the block: a
    # core drawn as a closed ring of walls) and neither is one of a run of parallels (treads, shelves, a sofa's layers,
    # a wardrobe's rail), unless its ends are both corners (a ring's wall beside a flight)
    for j, k in pairs:
        if met(j) and met(k) and not any(combs[m] and not corner(m) for m in (j, k)):
            out_segs |= {j, k}
    # ... and the shorter pieces of the same walls: joined end to end (within ``TOUCH_M``) to a face found, with a
    # partner of the block at a wall's thickness overlapping 0.3 m or more, never in a run, until nothing more joins
    grown = bool(out_segs)
    while grown:
        grown = False
        ends = [p for j in out_segs for p in view.segs[j][:2]]
        for j in block - out_segs:
            a, b, L, _t = view.segs[j]
            if L < 0.3 or not any(min(math.dist(a, e), math.dist(b, e)) <= TOUCH_M for e in ends):
                continue
            cands = [k for k in near_segs(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), L / 2.0 + hi) if k in block]
            if _pair_partners(view, j, cands, lo, hi, 0.3) and (not comb(j) or corner(j)):
                out_segs.add(j)
                grown = True
    return {i for j in out_segs for i in view.owners[j] if i in idx_set}


def _structural(sts, unit: float, wall_t: float) -> bool:
    """A repeated block that is structure, never a symbol: a filled or hatched outline (a column, a shear wall, at any
    size up to ``SYMBOL_MAX_M``), a bare single closed box up to ``COLUMN_MAX_M``, or a closed outline that is a band
    one wall thickness wide (its width 0.5 - 1.6 page wall thicknesses, at most 0.6 m, three times as long: an
    L-column, a shear wall drawn bare)."""
    from shapely.geometry import Polygon

    if any("#" in str(s.id) or s.fill is not None for s in sts):
        return True
    for s in sts:
        if not s.closed or len(s.pts) < 3 or s.arc is not None:
            continue
        try:
            poly = Polygon([(p[0] * unit, p[1] * unit) for p in s.pts])
            if not poly.is_valid:
                poly = poly.buffer(0)
        except Exception:  # noqa: BLE001 - a degenerate outline: no band
            continue
        if poly.is_empty or poly.length <= 0:
            continue
        x0, y0, x1, y1 = poly.bounds
        size = max(x1 - x0, y1 - y0)
        if len(sts) == 1 and size <= COLUMN_MAX_M:
            return True
        # the band's width and length from its area and half perimeter (l + w = P/2, l w = A; an L-column's arms too)
        half = poly.length / 2.0
        width = (half - math.sqrt(max(0.0, half * half - 4.0 * poly.area))) / 2.0
        length = half - width
        if 0.5 * wall_t <= width <= min(1.6 * wall_t, 0.6) and length >= 3.0 * width:
            return True
    return False


def block_candidates(view, ctx: PageContext, mask: list) -> list:
    """``[{"role", "idx", "source": "block", "why"}]``: the strokes of each INSERT (the innermost named level of its
    chain) whose block name gives a role, and of each unnamed definition inserted ``REPEAT_MIN`` times or more (role
    ``symbol``, never structure (``_structural``) or a building-size block). Fix round (review of 4 Dec 2026): a named
    block over its role's cap (``ROLE_CAP_M``) is skipped (``"skipped"``, logged), and its strokes that are a wall's
    faces (``_wall_faces``) are left out of a vote."""
    groups: dict = {}
    for i, lv in ctx.levels.items():
        if not mask[i]:
            continue
        hit = None
        for key, name in reversed(lv):
            r = block_role(name)
            if r:
                hit = (key, name, r)
                break
        if hit is None:
            for key, name in reversed(lv):
                if len(ctx.inserts.get(name, ())) >= REPEAT_MIN:
                    hit = (key, name, SYMBOL)
                    break
        if hit is not None:
            groups.setdefault(hit, []).append(i)
    out = []
    unit = view.unit
    for (key, name, role), idx in sorted(groups.items(), key=lambda kv: kv[0][0]):
        bbs = [view.strokes[i].bbox() for i in idx]
        x0 = min(b[0] for b in bbs) * unit
        y0 = min(b[1] for b in bbs) * unit
        x1 = max(b[2] for b in bbs) * unit
        y1 = max(b[3] for b in bbs) * unit
        size = max(x1 - x0, y1 - y0)
        short = min(x1 - x0, y1 - y0)
        n_ins = len(ctx.inserts.get(name, ()))
        why = f"the block '{name}' ({n_ins} insert(s), {size:.2f} x {short:.2f} m)"
        if role in WALL_BLOCK_ROLES:
            continue
        if role == SYMBOL:
            if size > SYMBOL_MAX_M or size < 0.05:
                continue
            if _structural([view.strokes[i] for i in idx], unit, ctx.wall_t):
                continue                          # a column's or a shear wall's block: structure, never a symbol
        else:
            cap = ROLE_CAP_M.get(role)
            if cap is not None and short <= RUN_SHORT_M and role in RUN_CAP_M:
                cap = (max(cap[0], RUN_CAP_M[role]), cap[1])     # a run (a kitchen or wardrobe run, a vanity row)
            if cap is not None and (size > cap[0] or short > cap[1]):
                out.append({"role": role, "idx": sorted(idx), "source": "block", "key": key, "skipped": True,
                            "why": why + f": larger than a {role} ({cap[0]:.1f} x {cap[1]:.1f} m), a room or a "
                                         f"building part drawn with its walls: no vote"})
                continue
            if role in FACE_ROLES and any(view.segs[j][2] >= FACE_RUN_M for i in idx
                                          for j in view.of_stroke.get(i, ())):
                faces = _wall_faces(view, idx, ctx.wall_t)
                if faces:
                    why += f"; {len(faces)} stroke(s) that are a wall's faces left out"
                    idx = [i for i in idx if i not in faces]
                    if not idx:
                        continue
        out.append({"role": role, "idx": sorted(idx), "source": "block", "key": key, "why": why})
    return out


def motif_candidates(records: list) -> list:
    """The motif detectors' records (decided or not) as candidates: ``[{"role", "idx", "source": "motif", "rec"}]``."""
    out = []
    for rec in records:
        role = rec.get("role") or rec.get("undecided")
        if role not in PROPOSED or not rec.get("_idx"):
            continue
        out.append({"role": role, "idx": list(rec["_idx"]), "source": "motif", "rec": rec})
    return out


# --------------------------------------------------------------------------------------------------- labels
def label_of(layer: Optional[str]) -> tuple:
    """``(class, why)``: the training label a stroke's layer name gives (``CLASSES``), None for a layer whose name says
    nothing or gives two roles of different kinds (``why`` names them)."""
    from wenart.ingest.generic import layer_names as LN

    rs = LN.layer_roles(layer)
    if not rs:
        return None, "silent"
    fam = set()
    for r in rs:
        if r in ("window", "glass", "sill"):
            fam.add("window")
        elif r in ("door", "stair", "sanitary", "furniture"):
            fam.add(r)
        else:
            fam.add("other")
    if len(fam) == 1:
        got = fam.pop()
        if got == "other":
            walls = rs & {"wall", "plaster", "structure"}
            # the wall roles kept apart (a symbol may never take a wall's strokes): "other:wall", "other:dimension"
            return "other:" + ("wall" if walls else sorted(rs)[0]), "ok"
        return got, "ok"
    return None, "two roles: " + "+".join(sorted(rs))


# --------------------------------------------------------------------------------------------------- the verifier
def model():
    from wenart.reading_check import ranker as RK
    return RK.load_model(KIND)


def verdict(m: Optional[dict], role: str, features: dict) -> tuple:
    """``(accepted, score, margin)`` of a candidate under the model: its share for the proposed role, the margin over
    the best other class, accepted when the role is ON in the model and the share reaches the role's threshold."""
    if m is None:
        return False, 0.0, 0.0
    if m.get("form") == BINARY:
        # one logistic model per role (the candidates proposing it): its probability against the role's threshold
        rm = (m.get("roles") or {}).get(role)
        if not rm:
            return False, 0.0, 0.0
        z = sum(float(c) * ((float(features.get(n) or 0.0) - float(mu)) / float(sd))
                for n, mu, sd, c in zip(rm["features"], rm["mean"], rm["std"], rm["coef"])) + float(rm["intercept"])
        p = 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, z))))
        thr = rm.get("threshold")
        on = role in (m.get("on") or ())
        return bool(on and thr is not None and p >= float(thr)), p, p - (float(thr) if thr is not None else 1.0)
    from wenart.reading_check import ranker as RK
    sc = RK.scores_of(m, features)
    s = float(sc.get(role, 0.0))
    other = max((v for k, v in sc.items() if k != role), default=0.0)
    thr = (m.get("thresholds") or {}).get(role)
    on = role in (m.get("on") or ())
    return bool(on and thr is not None and s >= float(thr)), s, s - other


# --------------------------------------------------------------------------------------------------- new generators
# Round A2: how named real windows, stairs and fixtures are drawn (the census of 12 real projects): windows as two to
# eight parallel lines of nearly equal extent (frame, glass and sill lines of unequal length), flights as runs of three
# or more lines at an uneven pitch, fixtures and furniture as closed outlines of any shape (and their contents). The
# generators propose; only the verifier gives a role.
REL_END_M = 0.15               # relaxed bundle: both ends within this of the group's first line
REL_SPACING_M = 0.35           # neighbouring lines at most this far apart
REL_BAND_M = (0.03, 0.70)      # across a band this wide
REL_LINES = (2, 8)
RUN_END_M = 0.20               # relaxed tread run: ends within this
RUN_PITCH_M = (0.15, 0.50)
RUN_EVEN = 0.3                 # every step within this share of the median step
RUN_MIN = 3
SHAPE_M = (0.25, 3.2)          # a closed outline of a fixture's or a piece's size
GEN_CAP = 4000                 # candidates per generator and page at most (a hatch comb page stops here)
HOLD_M = 0.03                  # a bundle or a run holds the strokes inside its box grown by this


def _bundle_like(view, cand, len_rng, end_tol, spacing, accept) -> list:
    from wenart.ingest.generic import stroke_roles as SR

    out = []
    idx = [j for j in cand if len_rng[0] <= view.segs[j][2] <= len_rng[1] and view.open_seg(j)]
    for u, n, g in SR._direction_groups(view, idx):
        view.tick()
        if len(g) < 2:
            continue
        for same in SR._equal_extent_groups(SR._rows(view, u, n, g), end_tol):
            if len(same) < 2:
                continue
            lines = SR._collapse(same)
            for ch in SR._chains(lines, spacing):
                out.extend(accept(ch))
                if len(out) >= GEN_CAP:
                    return out
    return out


def _bundles(ch) -> list:
    """Consecutive windows of ``REL_LINES`` lines of a chain across at most ``REL_BAND_M``."""
    res = []
    k = 0
    while k < len(ch):
        m = k
        while m + 1 < len(ch) and ch[m + 1][0] - ch[k][0] <= REL_BAND_M[1] and m + 1 - k < REL_LINES[1]:
            m += 1
        if m - k + 1 >= REL_LINES[0] and ch[m][0] - ch[k][0] >= REL_BAND_M[0]:
            res.append(("window", "bundle2", {r[3] for x in ch[k:m + 1] for r in x[1]}))
        k = m + 1
    return res


def _runs(ch) -> list:
    """Runs of ``RUN_MIN`` or more lines of a chain at a pitch within ``RUN_PITCH_M``, even within ``RUN_EVEN``."""
    if len(ch) < RUN_MIN:
        return []
    offs = [x[0] for x in ch]
    steps = [b - a for a, b in zip(offs, offs[1:])]
    res = []
    k = 0
    while k < len(steps):
        if not (RUN_PITCH_M[0] <= steps[k] <= RUN_PITCH_M[1]):
            k += 1
            continue
        m = k
        while m + 1 < len(steps) and abs(steps[m + 1] - steps[k]) <= RUN_EVEN * steps[k]:
            m += 1
        if m - k + 2 >= RUN_MIN:
            res.append(("stair", "run2", {r[3] for x in ch[k:m + 2] for r in x[1]}))
        k = m + 1
    return res


def extra_candidates(view, ctx: PageContext, mask: list, records: list) -> list:
    """The relaxed generators' candidates (``[{"role", "idx", "source": "gen", "gen"}]``), without a group a motif
    record already holds."""
    from shapely.strtree import STRtree
    from wenart.ingest.generic import stroke_roles as SR

    seen = {frozenset(r["_idx"]) for r in records if r.get("_idx")}
    cand = [j for j in range(len(view.segs)) if view.silent_seg(j)]
    out = []
    unit = view.unit
    bbs = []
    for st in view.strokes:
        x0, y0, x1, y1 = st.bbox()
        bbs.append((x0 * unit, y0 * unit, x1 * unit, y1 * unit))
    tree = None
    for found in (_bundle_like(view, cand, (0.3, 6.0), REL_END_M, REL_SPACING_M, _bundles),
                  _bundle_like(view, cand, (0.5, 4.0), RUN_END_M, RUN_PITCH_M[1] * 1.05, _runs)):
        for role, gen, segs in found:
            idx = {i for j in segs for i in view.owners[j] if mask[i]}
            if not idx:
                continue
            # what the bundle's or the run's box holds (a frame profile in tiny pieces, the jamb ticks, a nosing)
            if tree is None:
                tree = STRtree([SR._bbox_geom(x) for x in bbs])
            gb = (min(bbs[i][0] for i in idx) - HOLD_M, min(bbs[i][1] for i in idx) - HOLD_M,
                  max(bbs[i][2] for i in idx) + HOLD_M, max(bbs[i][3] for i in idx) + HOLD_M)
            for k in tree.query(SR._bbox_geom(gb)):
                k = int(k)
                c = bbs[k]
                if mask[k] and c[0] >= gb[0] and c[1] >= gb[1] and c[2] <= gb[2] and c[3] <= gb[3]:
                    idx.add(k)
            idx = sorted(idx)
            key = frozenset(idx)
            if key not in seen:
                seen.add(key)
                out.append({"role": role, "idx": idx, "source": "gen", "gen": gen})
    # closed outlines of a fixture's size with what they hold
    n_shape = 0
    for i, st in enumerate(view.strokes):
        if not mask[i] or "#" in str(st.id) or st.arc is not None:
            continue
        closed = st.closed or (len(st.pts) > 3 and math.dist(st.pts[0], st.pts[-1]) * unit < 0.002)
        if not closed and st.kind != "circle":
            continue
        b = bbs[i]
        size = max(b[2] - b[0], b[3] - b[1])
        if not (SHAPE_M[0] <= size <= SHAPE_M[1]) or min(b[2] - b[0], b[3] - b[1]) < 0.05:
            continue
        view.tick()
        if tree is None:
            tree = STRtree([SR._bbox_geom(x) for x in bbs])
        inside = []
        for k in tree.query(SR._bbox_geom(b)):
            k = int(k)
            if k == i or not mask[k]:
                continue
            c = bbs[k]
            if c[0] >= b[0] - 0.005 and c[1] >= b[1] - 0.005 and c[2] <= b[2] + 0.005 and c[3] <= b[3] + 0.005:
                inside.append(k)
        idx = sorted([i] + inside)
        key = frozenset(idx)
        if key in seen:
            continue
        seen.add(key)
        out.append({"role": "furniture", "idx": idx, "source": "gen", "gen": "shape"})
        n_shape += 1
        if n_shape >= GEN_CAP:
            break
    return out
