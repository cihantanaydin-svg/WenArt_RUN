"""Download CC0 texture sets and HDRIs into the assets folder with a manifest.

What: ``fetch_texture(asset_id, out_dir, size)`` and ``fetch_hdri(...)`` get
one asset from Poly Haven or ambientCG and record it in
``<out_dir>/manifest.json``; ``fetch_for_style(style, out_dir)`` fetches
everything a ``style.json`` needs plus the furniture texture maps of
``vocabulary.FURNITURE_MATERIALS`` (Milestone 6); ``verify_vocabulary()`` only
lists (no download) and reports whether every id in the vocabulary exists.

Shared interface (both the asset code and the Blender code follow it): a
texture set is ``{"id", "source", "licence": "CC0", "size_m": [w, h],
"files": {"albedo", "normal", "roughness"[, "displacement"]}}`` with paths
relative to the assets dir; the manifest keeps them under ``"textures"``
and HDRIs under ``"hdris": {id: {"file", "licence", "source"}}``. Models
(Milestone 4, ``wenart/assets/models.py``) live under ``"models": {id:
{"files", "sha256", "licence", "bbox_m", ...}}``.

Licence rule: only CC0 is accepted. Neither API carries a per-asset licence
field; the site-wide CC0 statements are recorded in ``LICENCES`` and anything
from another source, with another licence string, or a manifest entry that
is not CC0, is refused with ``LicenceError``.

Milestone 7 (docs/milestone7.md §6.3): the rule is per kind
(``check_licence(..., kind=...)``): textures and HDRIs stay CC0 only, from
the CC0 sources; models may also come from Objaverse with the object's own
licence, CC0 or CC BY 4.0 (``MODEL_SOURCE_LICENCES``; NC, ND, SA and
anything else refused), and a CC BY 4.0 model needs its credit fields
(``CC_BY_FIELDS``). ``load_manifest`` checks every entry against the rule
of its section.

Milestone 8 (docs/milestone8.md §1, §2; user decisions 3 and 4: any licence
for now, recorded and flagged): models may also come from ABO (CC BY 4.0)
and from the generated library (licence ``generated (...)``); an Objaverse
model may carry any licence of ``wenart.furniture.catalog.LICENCE_FLAGS``
(an entry's ``licence_flag``, when given, must be that licence's flag). Every
non-CC0 model of Objaverse or ABO needs its credit fields. Textures and
HDRIs stay CC0 only.

Milestone 10 (docs/milestone10.md §4.3, §4.8, §4.9; track C): the vocabulary also holds ``procedural`` entries
(``source: "procedural"``, ``asset: None``: tiles, wallpaper patterns, slats, a standing-seam roof, flat window-frame
metals). They have nothing to download: every function below skips an entry whose ``asset`` is empty.
``check_assets`` / ``python -m wenart.assets.fetch check`` verify every textured slug of the vocabulary and every HDRI
against the live APIs (id exists, map names, real-world size, download sizes) and may measure the mean colour of the
Poly Haven Diffuse maps; ``wenart/style/asset_checks_m10.json`` is the committed result and ``tests/test_assets.py``
keeps it equal to the vocabulary. Fetching the new ids needs no new code: ``fetch_texture`` already reads any Poly
Haven or ambientCG id (ambientCG downloads need ``acg-download.struffelproductions.com`` on the proxy list).

Milestone 13 round 4 (docs/milestone13.md §14.8, the CPU pre-flight of pod P3): ``fetch_for_style`` also fetches
every texture set the shell slots of the build can use (``shell_texture_rows``: the ids of
``wenart/blender/materials.py`` ``SHELL_SLOTS``, read from that module, the one source of truth), at the same size
as the style's sets; ``texture_plan`` is the whole list in fetch order (pure). The result's ``shell`` list says per
slot which set it uses and whether it is ready.

Fix round after P3 (16-17 Oct 2026; docs/milestone13.md §14.8 attempt 2): the same for the finishes the outside
build puts on by itself (``site_texture_rows``: ``wenart/blender/exterior.py`` ``build_finish_slugs``): P3's retaining,
terrace and pool walls were flat boxes because concrete_wall_001 (``concrete_exposed``) was never fetched. The
result's ``site`` list says per part which set it uses and whether it is ready.

Idempotent: an asset whose manifest entry and files are present with the
recorded sha256 is returned without any network call.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from wenart.assets import ambientcg, polyhaven, web
from wenart.style import vocabulary as V

MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = "0.1"
LICENCE = "CC0"
# Source -> licence of everything it serves (checked 2026-10-01):
# https://polyhaven.com/license and the ambientcg.com footer / asset pages ("CC0 1.0 Universal").
LICENCES = {"polyhaven": "CC0", "ambientcg": "CC0"}
LICENCE_URLS = {"polyhaven": "https://polyhaven.com/license", "ambientcg": "https://ambientcg.com/"}
CC_BY = "CC-BY-4.0"
# Model sources whose objects carry their own licence (Milestone 7; Milestone 8 adds ABO, generated models and every
# Objaverse licence, flagged): these licences are taken. Generated models: any licence starting with "generated".
# = wenart.furniture.catalog.LICENCE_TEXT_FLAGS (Milestone 13: ``none`` instead of None for CC0 / CC BY 4.0, and
# CC BY-NC-ND is ``no_derivatives``, the stricter of its two limits; an entry written before Milestone 13 may still
# carry None for ``none``, ``_entry_flag`` reads both).
NO_FLAG = "none"
_FLAGS = {"CC0": NO_FLAG, "CC-BY-4.0": NO_FLAG, "CC-BY-NC-4.0": "non_commercial", "CC-BY-NC-SA-4.0": "non_commercial",
          "CC-BY-NC-ND-4.0": "no_derivatives", "CC-BY-SA-4.0": "share_alike", "CC-BY-ND-4.0": "no_derivatives",
          "Sketchfab-Editorial": "non_commercial", "Sketchfab-Standard": "unknown",
          "Sketchfab-Free-Standard": "unknown", "unknown": "unknown"}
# Flags an audit may set on a CC0 / CC BY entry (a dataset's own limit the licence text cannot show; Milestone 13,
# = wenart.furniture.catalog.AUDIT_ONLY_FLAGS).
_AUDIT_ONLY_FLAGS = ("research_only", "regional")


def _entry_flag(entry: dict) -> str:
    """The flag an entry carries: ``none`` for None / missing (files written before Milestone 13)."""
    return entry.get("licence_flag") or NO_FLAG
# A source's own licence text -> its flag (= wenart.furniture.catalog.SOURCE_TEXT_FLAGS): the 3D Warehouse models of
# the user's zip, licences not reviewed (user decision of 23 Oct 2026), relaxed licence mode only.
_SOURCE_FLAGS = {"3DWH-UNREVIEWED": "non_commercial", "SYNCRONIA-UNREVIEWED": "non_commercial"}
MODEL_SOURCE_LICENCES = {"objaverse": tuple(_FLAGS), "abo": (CC_BY,), "gso": (CC_BY,),
                         "hssd": ("CC-BY-NC-4.0",),   # gso: M12 pod P4; hssd: M13 (relaxed licence mode only)
                         "3dwh": ("3DWH-UNREVIEWED",), "syncronia": ("SYNCRONIA-UNREVIEWED",)}
GENERATED = "generated"                     # model source; its licence starts with this word
# Manifest sections; the licence rule depends on the kind.
KINDS = ("textures", "hdris", "models")
# The credit line of a CC BY 4.0 model (CC BY 4.0 §3(a)(1)): every field must be non-empty.
CC_BY_FIELDS = ("title", "author", "source_url", "licence_url", "via", "attribution")


class LicenceError(RuntimeError):
    """The asset is not CC0 (or comes from a source with no CC0 guarantee)."""


class AssetNotFound(RuntimeError):
    """The source API does not know the asset id."""


# --------------------------------------------------------------------------
# Licence and manifest
# --------------------------------------------------------------------------

def check_licence(source: str, licence: Optional[str] = None, kind: str = "textures",
                  entry: Optional[dict] = None) -> str:
    """Return the licence (``"CC0"``, ``"CC-BY-4.0"``, a flagged licence name or a generated licence) or raise
    ``LicenceError``.

    Every kind: a CC0 source (``LICENCES``) with no licence string or exactly
    ``CC0``. Kind ``models`` only: an Objaverse object whose ``licence`` (required)
    is one of ``MODEL_SOURCE_LICENCES`` (CC0 / CC BY 4.0, or a flagged one: then an
    ``entry`` that has ``licence_flag`` must carry that licence's flag), an ABO object
    (CC BY 4.0) or a generated model (licence ``generated ...``); a non-CC0 Objaverse
    or ABO model with ``entry`` given must carry every ``CC_BY_FIELDS`` field.
    Textures and HDRIs are CC0 only.
    """
    if kind not in KINDS:
        raise ValueError(f"unknown asset kind {kind!r} (expected one of {KINDS})")
    expected = LICENCES.get(source)
    if expected is not None:
        if licence is not None and str(licence).strip().upper() != LICENCE:
            raise LicenceError(f"{source}: licence '{licence}' is not {LICENCE}; refused")
        return expected
    if kind == "models" and source == GENERATED:
        text = str(licence or "").strip()
        if not text.startswith(GENERATED):
            raise LicenceError(f"{source}: licence '{licence}' does not start with '{GENERATED}'; refused")
        return text
    allowed = MODEL_SOURCE_LICENCES.get(source) if kind == "models" else None
    if allowed is None:
        sources = sorted(LICENCES) + (sorted(MODEL_SOURCE_LICENCES) + [GENERATED] if kind == "models" else [])
        raise LicenceError(f"source '{source}' is not a {kind} source {sources}; refused")
    if licence is None:
        raise LicenceError(f"{source}: no per-object licence given; refused")
    text = str(licence).strip()
    text = {a.upper(): a for a in allowed}.get(text.upper(), text)
    if text not in allowed:
        raise LicenceError(f"{source}: licence '{licence}' is not one of {', '.join(allowed)}; refused")
    flag = _FLAGS.get(text, _SOURCE_FLAGS.get(text))
    if entry is not None and "licence_flag" in entry and _entry_flag(entry) != flag \
            and not (flag == NO_FLAG and _entry_flag(entry) in _AUDIT_ONLY_FLAGS):
        raise LicenceError(f"{source}: model {entry.get('id', '?')!r} with licence {text} has licence_flag "
                           f"{entry.get('licence_flag')!r}, not {flag!r}; refused")
    if text != LICENCE and entry is not None:
        missing = [k for k in CC_BY_FIELDS if not str(entry.get(k) or "").strip()]
        if missing:
            raise LicenceError(f"{source}: {text} model {entry.get('id', '?')!r} without {', '.join(missing)} "
                               f"(no credit line); refused")
    return text


def manifest_path(assets_dir: Path) -> Path:
    return Path(assets_dir) / MANIFEST_NAME


def empty_manifest() -> dict:
    return {"schema_version": MANIFEST_VERSION, "textures": {}, "hdris": {}, "models": {}}


def load_manifest(assets_dir: Path) -> dict:
    """The manifest (empty when missing). Every entry's licence is checked by the rule of its kind
    (``check_licence``); a refused entry -> LicenceError."""
    path = manifest_path(assets_dir)
    if not path.is_file():
        return empty_manifest()
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.setdefault("textures", {})
    manifest.setdefault("hdris", {})
    manifest.setdefault("models", {})
    for kind in KINDS:
        for asset_id, entry in manifest[kind].items():
            check_licence(entry.get("source", "?"), entry.get("licence"), kind=kind, entry=entry)
    return manifest


def save_manifest(assets_dir: Path, manifest: dict) -> Path:
    path = manifest_path(assets_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _files_ok(assets_dir: Path, entry: dict, size: str) -> bool:
    """True when the entry was fetched at ``size`` and every file is present with the recorded sha256."""
    if entry.get("resolution") != size:
        return False
    files = entry["files"] if "files" in entry else {"file": entry["file"]}
    for key, rel in files.items():
        path = Path(assets_dir) / rel
        if not path.is_file() or web.sha256_file(path) != entry.get("sha256", {}).get(key):
            return False
    return True


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------
# Source inference
# --------------------------------------------------------------------------

def source_of_texture(asset_id: str) -> str:
    """The source of a texture id: the vocabulary (style and furniture tables) first, then the id shape."""
    for entry in list(V.MATERIALS.values()) + list(V.FURNITURE_MATERIALS.values()):
        if entry.get("asset") == asset_id:
            return entry["source"]
    return ambientcg.SOURCE if ambientcg.looks_like_id(asset_id) else polyhaven.SOURCE


# --------------------------------------------------------------------------
# Textures
# --------------------------------------------------------------------------

def fetch_texture(asset_id: str, out_dir: Path, size: str = "2k", source: Optional[str] = None,
                  licence: Optional[str] = None) -> dict:
    """Fetch a PBR texture set (albedo, normal GL, roughness, optional displacement).

    ``size`` is ``1k`` / ``2k`` / ``4k`` (JPG maps). The returned dict is the
    manifest entry (paths relative to ``out_dir``).
    """
    out_dir = Path(out_dir)
    source = source or source_of_texture(asset_id)
    check_licence(source, licence)
    manifest = load_manifest(out_dir)
    cached = manifest["textures"].get(asset_id)
    if cached and cached.get("source") == source and _files_ok(out_dir, cached, size):
        return cached

    if source == polyhaven.SOURCE:
        entry = _fetch_polyhaven_texture(asset_id, out_dir, size)
    else:
        entry = _fetch_ambientcg_texture(asset_id, out_dir, size)
    manifest = load_manifest(out_dir)  # re-read: another fetch may have written meanwhile
    manifest["textures"][asset_id] = entry
    save_manifest(out_dir, manifest)
    return entry


def _fetch_polyhaven_texture(asset_id: str, out_dir: Path, size: str) -> dict:
    try:
        record = polyhaven.info(asset_id)
        table = polyhaven.files(asset_id)
    except web.HTTPStatusError as exc:
        if exc.status == 404:
            raise AssetNotFound(f"polyhaven: no asset '{asset_id}'") from exc
        raise
    urls = polyhaven.texture_urls(table, size=size, fmt="jpg")
    size_m = polyhaven.size_m(record)
    size_assumed = size_m is None
    if size_assumed:
        size_m = [ambientcg.DEFAULT_SIZE_M, ambientcg.DEFAULT_SIZE_M]
    folder = out_dir / "textures" / asset_id
    files, shas, src_urls = {}, {}, {}
    for name, item in urls.items():
        target = folder / item["url"].rsplit("/", 1)[-1]
        if not (target.is_file() and _md5_matches(target, item.get("md5"))):
            web.download(item["url"], target, expected_md5=item.get("md5"))
        files[name] = target.relative_to(out_dir).as_posix()
        shas[name] = web.sha256_file(target)
        src_urls[name] = item["url"]
    return _texture_entry(asset_id, polyhaven.SOURCE, size, size_m, size_assumed, files, shas,
                          api_url=f"{polyhaven.API}/files/{asset_id}", urls=src_urls,
                          name=record.get("name"), fetched=_now())


def _md5_matches(path: Path, md5: Optional[str]) -> bool:
    if not md5:
        return False
    digest = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest() == md5


def _fetch_ambientcg_texture(asset_id: str, out_dir: Path, size: str) -> dict:
    record = ambientcg.info(asset_id)
    if record is None:
        raise AssetNotFound(f"ambientcg: no asset '{asset_id}'")
    item = ambientcg.zip_download(record, size=size, fmt="JPG")
    size_m, size_assumed = ambientcg.size_m(record)
    folder = out_dir / "textures" / asset_id
    zip_path = out_dir / "downloads" / item["fileName"]
    # Milestone 13 round 3 (pod P2: cut ambientCG answers): web.download retries a body shorter than its
    # Content-Length; a zip cut without that header (chunked) is caught here as BadZipFile and fetched once more.
    for attempt in (1, 2):
        try:
            web.download(item["downloadLink"], zip_path)
        except web.NetworkError as exc:
            # The get?file= link redirects to the download host; a proxy allow-list must include it.
            raise web.NetworkError(f"{exc} (ambientCG downloads redirect to {ambientcg.DOWNLOAD_HOST}; "
                                   f"that host must be reachable)") from exc
        try:
            paths = ambientcg.extract_set(zip_path, folder)
            break
        except zipfile.BadZipFile as exc:
            if attempt == 2:
                raise web.IncompleteBody(f"{item['downloadLink']}: not a whole zip after 2 downloads: {exc}") from exc
        finally:
            zip_path.unlink(missing_ok=True)  # the maps are what we keep; the manifest makes this idempotent
    files = {name: p.relative_to(out_dir).as_posix() for name, p in paths.items()}
    shas = {name: web.sha256_file(p) for name, p in paths.items()}
    return _texture_entry(asset_id, ambientcg.SOURCE, size, size_m, size_assumed, files, shas,
                          api_url=f"{ambientcg.API}?id={asset_id}&include={ambientcg.INCLUDE}",
                          urls={"zip": item["downloadLink"]}, name=record.get("displayName"), fetched=_now())


def _texture_entry(asset_id, source, size, size_m, size_assumed, files, shas, *, api_url, urls, name, fetched) -> dict:
    entry = {
        "id": asset_id, "source": source, "licence": LICENCE, "licence_url": LICENCE_URLS[source],
        "size_m": size_m, "files": files, "sha256": shas, "resolution": size, "name": name,
        "url": api_url, "download_urls": urls, "fetched_utc": fetched,
    }
    if size_assumed:
        entry["size_assumed"] = True  # no real-world size on the API; 1 m x 1 m assumed
    return entry


# --------------------------------------------------------------------------
# HDRIs
# --------------------------------------------------------------------------

def fetch_hdri(asset_id: str, out_dir: Path, size: str = "2k", source: str = polyhaven.SOURCE,
               licence: Optional[str] = None) -> dict:
    """Fetch an HDRI (``.hdr``) from Poly Haven and record it in the manifest."""
    out_dir = Path(out_dir)
    check_licence(source, licence)
    if source != polyhaven.SOURCE:
        raise AssetNotFound(f"HDRIs come from Poly Haven only, not '{source}'")
    manifest = load_manifest(out_dir)
    cached = manifest["hdris"].get(asset_id)
    if cached and _files_ok(out_dir, cached, size):
        return cached

    try:
        record = polyhaven.info(asset_id)
        table = polyhaven.files(asset_id)
    except web.HTTPStatusError as exc:
        if exc.status == 404:
            raise AssetNotFound(f"polyhaven: no HDRI '{asset_id}'") from exc
        raise
    item = polyhaven.hdri_url(table, size=size, fmt="hdr")
    target = out_dir / "hdris" / item["url"].rsplit("/", 1)[-1]
    if not (target.is_file() and _md5_matches(target, item.get("md5"))):
        web.download(item["url"], target, expected_md5=item.get("md5"))
    entry = {
        "id": asset_id, "source": polyhaven.SOURCE, "licence": LICENCE, "licence_url": LICENCE_URLS[polyhaven.SOURCE],
        "file": target.relative_to(out_dir).as_posix(), "sha256": {"file": web.sha256_file(target)},
        "resolution": size, "name": record.get("name"), "whitebalance_k": record.get("whitebalance"),
        "url": f"{polyhaven.API}/files/{asset_id}", "download_urls": {"file": item["url"]}, "fetched_utc": _now(),
    }
    manifest = load_manifest(out_dir)
    manifest["hdris"][asset_id] = entry
    save_manifest(out_dir, manifest)
    return entry


# --------------------------------------------------------------------------
# Whole style, vocabulary check
# --------------------------------------------------------------------------

SHELL_LABEL = "shell:"          # label prefix of a shell slot's row (``shell:worktop``)


def shell_texture_rows(style: Optional[dict] = None) -> list[tuple[str, str, str]]:
    """``[(source, asset_id, "shell:<slot>")]``: every texture set a shell slot of the build can use (pure, no
    download), one row per (slot, set) in ``SHELL_SLOT_NAMES`` order.

    Why (Milestone 13 round 4; the CPU pre-flight of pod P3, docs/milestone13.md §14.8): in production the build
    routes the shell slugs through ``wenart/blender/materials.py`` ``SHELL_SLOTS`` (the ``shell`` lever is on in
    ``lighting.LEVER_DEFAULTS``), and a slot puts its own set on a slug the style names without one: the worktop's
    ``stone_worktop`` gets ``marble_01``, the handles' ``steel_brushed`` gets ``Metal032``. This stage fetched only the
    sets the style names, so they were never on the volume: pod P1's worktop record says ``textured false`` (kitchen
    worktops flat grey) and P3's real04 style names neither set (the pre-flight's ``shell_asset_missing`` records).

    One source of truth: the ids come from ``materials.SHELL_SLOTS`` itself (the module imports without bpy; it
    imports ``bpy`` only inside its Blender functions). Per slot: the table's own set (a build with another style,
    the A/B variants and ``shell_material(slot, None, ...)`` use it) and, with ``style``, the set
    ``materials.shell_slot_spec`` puts in its place (the profile's ``ceiling.asset`` / ``trim.asset``). Slots without
    a set (ceramic, tile, plaster) give no row. The source is the vocabulary's (``source_of_texture``; the tests keep
    every table id a vocabulary id checked in ``asset_checks_m10.json``)."""
    from wenart.blender import materials as M

    rows, seen = [], set()
    for slot in M.SHELL_SLOT_NAMES:
        ids = [M.SHELL_SLOTS[slot].get("asset")]
        if style:
            ids.append(M.shell_slot_spec(slot, style).get("asset"))
        for asset_id in ids:
            if asset_id and (slot, asset_id) not in seen:
                seen.add((slot, asset_id))
                rows.append((source_of_texture(str(asset_id)), str(asset_id), f"{SHELL_LABEL}{slot}"))
    return rows


SITE_LABEL = "site:"           # label prefix of a site finish's row (``site:platform_wall``)


def site_texture_rows(style: Optional[dict] = None) -> list[tuple[str, str, str]]:
    """``[(source, asset_id, "site:<part>")]``: the texture sets of the finishes the outside build puts on by itself
    (pure, no download), one row per set, in ``exterior.build_finish_slugs`` order.

    What (fix round after P3, 16-17 Oct 2026): the slugs of ``wenart.blender.exterior.build_finish_slugs(style)`` (the
    retaining walls and kerbs of the platforms, the site's fallback railing / fence / concrete, the style family's
    plinth and window surrounds, the facade kit, the build's details) that carry a texture set in the vocabulary
    (``MATERIALS`` / ``FURNITURE_MATERIALS``; procedural and flat slugs give no row).
    Why: P3's real04 scene manifest said ``concrete_exposed: textured false, asset concrete_wall_001 not in the assets
    manifest`` for 29 objects (retaining, terrace and pool walls, kerbs): the style names none of these slugs, so
    this stage fetched their sets never (the round-4 fix covered the shell slots only).
    How: one source of truth: the slugs are read from the build's own tables (exterior.py, site.py and facade.py
    import without bpy); ``build.referenced_asset_ids`` lists the same ids, so a build cached before a set reached
    the volume is redone once it is there."""
    from wenart.blender import exterior as E

    rows, seen = [], set()
    for slug, part in E.build_finish_slugs(style):
        entry = V.MATERIALS.get(slug) or V.FURNITURE_MATERIALS.get(slug) or {}
        asset_id = entry.get("asset")
        if asset_id and asset_id not in seen:
            seen.add(asset_id)
            rows.append((entry.get("source") or source_of_texture(str(asset_id)), str(asset_id), f"{SITE_LABEL}{part}"))
    return rows


DESIGN_LABEL = "design:"


def design_texture_rows() -> list[tuple[str, str, str]]:
    """``[(source, asset_id, "design:<slug>")]``: the texture set of every finish of the vocabulary (``MATERIALS``),
    one row per set (pure, no download).

    Why (29 Oct 2026, real04 run 20261029-201533-full): the design rules after this stage lay finishes the style
    names nowhere (the professional bar's herringbone parquet ``wood_herringbone_mid``, the feature walls, the room
    schemes, the bathroom and kitchen sets); their sets were never fetched, so 37 floors rendered flat ("asset
    WoodFloor034 not in the assets manifest"). Every finish a rule may choose is ready on the volume (a set is fetched
    once and cached)."""
    rows, seen = [], set()
    for slug, entry in sorted(V.MATERIALS.items()):
        asset_id = (entry or {}).get("asset") if isinstance(entry, dict) else None
        if asset_id and asset_id not in seen:
            seen.add(asset_id)
            rows.append((entry.get("source") or source_of_texture(str(asset_id)), str(asset_id),
                         f"{DESIGN_LABEL}{slug}"))
    return rows


def texture_plan(style: dict, shell_rows: Optional[list] = None,
                 site_rows: Optional[list] = None) -> list[tuple[str, str, str]]:
    """The texture sets ``fetch_for_style`` fetches, in fetch order, one row ``(source, asset_id, label)`` per asset
    id (pure): the style's sets (``assets_in_profile``, label the slug), the furniture texture maps
    (``vocabulary.furniture_textures``, label the slug), then the shell slots' sets (``shell_texture_rows(style)``
    unless ``shell_rows`` is given, label ``shell:<slot>``), then (fix round after P3) the site finishes' sets
    (``site_texture_rows(style)`` unless ``site_rows`` is given, label ``site:<part>``), then (29 Oct 2026) every
    finish of the vocabulary (``design_texture_rows``, label ``design:<slug>``). An id already in the list keeps its
    first label."""
    from wenart.style.profile import assets_in_profile

    shell = shell_texture_rows(style) if shell_rows is None else shell_rows
    site = site_texture_rows(style) if site_rows is None else site_rows
    rows, seen = [], set()
    for row in list(assets_in_profile(style)["textures"]) + list(V.furniture_textures()) + list(shell) + list(site) \
            + design_texture_rows():                        # 29 Oct 2026: every finish a design rule may lay
        if row[1] not in seen:
            seen.add(row[1])
            rows.append(tuple(row))
    return rows


SKY_LABEL = "sky:exterior"     # the label of the exterior views' pure sky (2 Nov 2026)


def hdri_plan(style: dict) -> list[tuple[str, str, str]]:
    """The HDRIs ``fetch_for_style`` fetches, one row ``(source, hdri_id, label)`` per id (pure): the style's own
    (``assets_in_profile``, label ``style``), then (2 Nov 2026) the pure sky of the exterior views' cloud layer
    (``materials.exterior_cloud_sky`` of the style's lighting, label ``SKY_LABEL``; none for a sunless mood). An id
    already in the list keeps its first label."""
    from wenart.blender import materials as M
    from wenart.style.profile import assets_in_profile

    rows, seen = [], set()
    for source, hdri_id in assets_in_profile(style)["hdris"]:
        if hdri_id and hdri_id not in seen:
            seen.add(hdri_id)
            rows.append((source, str(hdri_id), "style"))
    # looks round L5 (review pass 1, item 2): the build may move the lamp (a default mood's elevation into the sunny band) or
    # keep an agent's, so the fetch takes the sky of every lamp elevation the build can reach (``exterior_sky_candidates``)
    for cloud in M.exterior_sky_candidates((style or {}).get("lighting") or {}):
        if cloud and cloud not in seen:
            seen.add(cloud)
            rows.append((polyhaven.SOURCE, str(cloud), SKY_LABEL))
    return rows


def fetch_for_style(style: dict, out_dir: Path, size: str = "2k", hdri_size: Optional[str] = None,
                    log=print) -> dict:
    """Fetch every texture set and the HDRI a style profile uses, plus the
    furniture texture maps (``vocabulary.furniture_textures``: the veneers and
    the linen weave every parametric piece and wood door uses, docs/milestone6.md
    §5 row 8), (Milestone 13 round 4) every set the shell slots can use
    (``shell_texture_rows``) and (fix round after P3) the sets of the site
    finishes the build puts on by itself (``site_texture_rows``: retaining
    walls, kerbs, plinth), all at ``size``; ``texture_plan`` is the list.
    2 Nov 2026: the HDRIs are ``hdri_plan``: the style's and the pure sky of
    the exterior views' cloud layer (``materials.exterior_cloud_sky``).

    Failures (blocked host, unknown id, licence) do not stop the run: they are
    returned under ``"failed"`` so the scene builder can fall back to flat
    colours and record that in its manifest. ``"shell"``: ``[{"slot", "asset",
    "source", "ready"}]`` (``ready``: the set is in the manifest after this run);
    ``"site"``: ``[{"part", "asset", "source", "ready"}]`` the same way.
    """
    from wenart.style.profile import assets_in_profile

    wanted = assets_in_profile(style)
    try:
        shell_rows, shell_error = shell_texture_rows(style), None
    except Exception as exc:  # noqa: BLE001 - the style's own sets are still fetched; the failure is recorded
        shell_rows, shell_error = [], f"{type(exc).__name__}: {exc}"
    try:                      # fix round after P3: the site finishes (retaining walls, kerbs, plinth, ...)
        site_rows, site_error = site_texture_rows(style), None
    except Exception as exc:  # noqa: BLE001 - as the shell rows: recorded, the other sets still come
        site_rows, site_error = [], f"{type(exc).__name__}: {exc}"
    textures = texture_plan(style, shell_rows, site_rows)
    result = {"textures": {}, "hdris": {}, "failed": {}, "shell": [], "site": []}
    if shell_error:
        result["failed"]["shell_slots"] = f"the shell slot table could not be read: {shell_error}"
        log(f"texture {'(shell slot table)':<28} {'':<10} {'':<20} FAILED: {shell_error}")
    if site_error:
        result["failed"]["site_finishes"] = f"the site finish tables could not be read: {site_error}"
        log(f"texture {'(site finish tables)':<28} {'':<10} {'':<20} FAILED: {site_error}")
    for source, asset_id, slug in textures:
        try:
            entry = fetch_texture(asset_id, out_dir, size=size, source=source)
            result["textures"][asset_id] = entry
            log(f"texture {asset_id:<28} {source:<10} {slug:<20} {entry['size_m'][0]} x {entry['size_m'][1]} m  ok")
        except (web.NetworkError, web.HTTPStatusError, AssetNotFound, LicenceError, KeyError, RuntimeError) as exc:
            result["failed"][asset_id] = f"{type(exc).__name__}: {exc}"
            log(f"texture {asset_id:<28} {source:<10} {slug:<20} FAILED: {exc}")
    try:                      # 2 Nov 2026: the style's HDRI and the exterior views' pure sky (hdri_plan)
        hdris, hdri_error = hdri_plan(style), None
    except Exception as exc:  # noqa: BLE001 - the style's own HDRI still comes; the failure is recorded
        hdris, hdri_error = [(source, hdri_id, "style") for source, hdri_id in wanted["hdris"]], \
            f"{type(exc).__name__}: {exc}"
        result["failed"]["exterior_sky"] = f"the exterior sky could not be chosen: {hdri_error}"
    for source, hdri_id, label in hdris:
        try:
            entry = fetch_hdri(hdri_id, out_dir, size=hdri_size or size, source=source)
            result["hdris"][hdri_id] = entry
            log(f"hdri    {hdri_id:<28} {source:<10} {label:<20} {entry['file']}  ok")
        except (web.NetworkError, web.HTTPStatusError, AssetNotFound, LicenceError, KeyError, RuntimeError) as exc:
            result["failed"][hdri_id] = f"{type(exc).__name__}: {exc}"
            log(f"hdri    {hdri_id:<28} {source:<10} {label:<20} FAILED: {exc}")
    for source, asset_id, label in shell_rows:
        result["shell"].append({"slot": label[len(SHELL_LABEL):], "asset": asset_id, "source": source,
                                "ready": asset_id in result["textures"]})
    for source, asset_id, label in site_rows:
        result["site"].append({"part": label[len(SITE_LABEL):], "asset": asset_id, "source": source,
                               "ready": asset_id in result["textures"]})
    return result


def verify_vocabulary() -> list[dict]:
    """Check every asset id of the vocabulary against the APIs without downloading.

    Three API calls in total (Poly Haven textures, Poly Haven HDRIs, one
    ambientCG query with all ids). Rows: ``{"slug", "source", "id", "kind",
    "exists", "size_m"}``; kind ``texture`` (style materials), ``furniture_texture``
    (``vocabulary.FURNITURE_MATERIALS`` with an asset; ``size_m`` must equal the
    vocabulary's ``size_m``, ``size_ok``) or ``hdri``. Procedural entries (no asset id)
    have nothing to check and are left out; a style material with a recorded ``size_m``
    (Milestone 10) is size-checked like a furniture texture.
    """
    ph_textures = polyhaven.list_assets("textures")
    ph_hdris = polyhaven.list_assets("hdris")
    entries = [(slug, e, "texture") for slug, e in V.MATERIALS.items() if e.get("asset")]
    entries += [(slug, e, "furniture_texture") for slug, e in V.FURNITURE_MATERIALS.items() if e.get("asset")]
    acg_ids = sorted({e["asset"] for _, e, _ in entries if e["source"] == ambientcg.SOURCE})
    acg = ambientcg.infos(acg_ids)
    rows = []
    for slug, entry, kind in entries:
        asset_id, source = entry["asset"], entry["source"]
        if source == polyhaven.SOURCE:
            record = ph_textures.get(asset_id)
            size = polyhaven.size_m(record) if record else None
        else:
            record = acg.get(asset_id)
            size = ambientcg.size_m(record)[0] if record else None
        row = {"slug": slug, "source": source, "id": asset_id, "kind": kind, "exists": record is not None,
               "size_m": size}
        if entry.get("size_m"):
            row["size_ok"] = size is not None and [round(v, 4) for v in size] == [round(v, 4) for v in entry["size_m"]]
        rows.append(row)
    for hdri_id, entry in V.HDRIS.items():
        record = ph_hdris.get(hdri_id)
        rows.append({"slug": entry["mood"], "source": entry["source"], "id": hdri_id, "kind": "hdri",
                     "exists": record is not None, "size_m": None})
    return rows


# --------------------------------------------------------------------------
# Milestone 10: the committed record of what was checked (wenart/style/asset_checks_m10.json)
# --------------------------------------------------------------------------

CHECKS_PATH = Path(__file__).resolve().parents[1] / "style" / "asset_checks_m10.json"
CHECKS_SCHEMA = "wenart-asset-checks-m10/1"
PH_MAPS = ("Diffuse", "nor_gl", "Rough", "Displacement", "AO", "arm")
PH_TEXTURE_TYPE = polyhaven.TYPE_TEXTURE
REQUIRED_PH_MAPS = ("Diffuse", "nor_gl", "Rough")
REQUIRED_ACG_MAPS = ("color", "normal", "roughness")
MEASURE_SIDE = 64


def texture_rows() -> list[dict]:
    """One row per (source, asset id) the vocabulary references: ``{"source", "asset", "slugs": [...], "size_m"}``
    (``size_m``: the vocabulary's own value or None). Procedural entries (no ``asset``) are left out."""
    rows: dict[tuple, dict] = {}
    for table in (V.MATERIALS, V.FURNITURE_MATERIALS):
        for slug, entry in table.items():
            if not entry.get("asset"):
                continue
            row = rows.setdefault((entry["source"], entry["asset"]),
                                  {"source": entry["source"], "asset": entry["asset"], "slugs": [],
                                   "size_m": entry.get("size_m")})
            row["slugs"].append(slug)
            row["size_m"] = row["size_m"] or entry.get("size_m")
    return sorted(rows.values(), key=lambda r: (r["source"], r["asset"]))


def mean_linear_rgb(path: Path, side: int = MEASURE_SIDE) -> list[float]:
    """Mean linear RGB of an sRGB image (box-filtered to ``side`` x ``side`` first; 3 decimals)."""
    import numpy as np
    from PIL import Image

    with Image.open(path) as img:
        small = np.asarray(img.convert("RGB").resize((side, side), Image.BOX), dtype=np.float64) / 255.0
    lin = np.where(small <= 0.04045, small / 12.92, ((small + 0.055) / 1.055) ** 2.4)
    return [round(float(v), 3) for v in lin.reshape(-1, 3).mean(axis=0)]


def _check_polyhaven_texture(asset_id: str, measure: bool, cache: Optional[Path]) -> dict:
    out: dict = {"source": polyhaven.SOURCE, "asset": asset_id, "licence": LICENCE}
    try:
        record = polyhaven.info(asset_id)
        table = polyhaven.files(asset_id)
    except web.HTTPStatusError as exc:
        if exc.status == 404:
            return {**out, "exists": False}
        raise
    maps = {key: sorted(table[key], key=lambda k: int(k.rstrip("k"))) for key in PH_MAPS if key in table}
    size = polyhaven.size_m(record)
    out.update({"exists": True, "name": record.get("name"), "api_type": record.get("type"),
                "categories": record.get("categories"), "size_m": size,
                "size_note": "dimensions of /info (millimetres) / 1000" if size else "the API gives no size",
                "maps": maps,
                "has_required_maps": all(k in table and "1k" in table[k] and "2k" in table[k] for k in REQUIRED_PH_MAPS),
                "jpg_1k_2k": all("jpg" in table[k].get("1k", {}) and "jpg" in table[k].get("2k", {})
                                 for k in REQUIRED_PH_MAPS if k in table),
                "max_resolution": record.get("max_resolution"), "measured_flat_linear": None})
    if measure and "Diffuse" in table:
        item = table["Diffuse"]["1k"]["jpg"]
        target = Path(cache or Path.cwd()) / f"{asset_id}_diff_1k.jpg"
        if not (target.is_file() and _md5_matches(target, item.get("md5"))):
            web.download(item["url"], target, expected_md5=item.get("md5"))
        out["measured_flat_linear"] = mean_linear_rgb(target)
        out["measure_note"] = (f"mean of the linear values of the 1k Diffuse jpg, box-filtered to "
                               f"{MEASURE_SIDE} x {MEASURE_SIDE}")
    return out


def _check_ambientcg_textures(asset_ids: list[str]) -> dict:
    records = ambientcg.infos(asset_ids) if asset_ids else {}
    out = {}
    for asset_id in asset_ids:
        record = records.get(asset_id)
        if record is None:
            out[asset_id] = {"source": ambientcg.SOURCE, "asset": asset_id, "licence": LICENCE, "exists": False}
            continue
        size, assumed = ambientcg.size_m(record)
        try:
            downloads = [d.get("attribute") for d in
                         record["downloadFolders"]["default"]["downloadFiletypeCategories"]["zip"]["downloads"]]
        except KeyError:
            downloads = []
        maps = sorted(record.get("maps") or [])
        out[asset_id] = {
            "source": ambientcg.SOURCE, "asset": asset_id, "licence": LICENCE, "exists": True,
            "name": record.get("displayName"), "category": record.get("displayCategory"),
            "size_m": None if assumed else size,
            "size_note": ("dimensionX / dimensionY of the API (centimetres) / 100" if not assumed else
                          "the API gives 0 x 0: the fetcher assumes 1 x 1 m and flags the entry size_assumed"),
            "maps": maps, "has_required_maps": all(m in maps for m in REQUIRED_ACG_MAPS),
            "downloads": downloads, "jpg_1k_2k": all(a in downloads for a in ("1K-JPG", "2K-JPG")),
            "measured_flat_linear": None,
            "measure_note": f"not measured: the download host {ambientcg.DOWNLOAD_HOST} is not reachable from the "
                            f"cloud session; the vocabulary's flat colour is an estimate (flat_source in the entry)"}
    return out


def check_assets(rows: Optional[list[dict]] = None, measure: bool = False, cache: Optional[Path] = None,
                 log=print) -> dict:
    """Verify every textured slug and every HDRI of the vocabulary against the live APIs (no texture download unless
    ``measure``: the Poly Haven 1k Diffuse maps are fetched into ``cache`` and their mean linear colour recorded).

    Returns the document of ``wenart/style/asset_checks_m10.json``: ``{"schema", "checked", "textures":
    {"<source>:<id>": record}, "hdris": {id: record}, "problems": [...]}``; ``problems`` lists every id that does
    not exist or lacks a required map or whose size differs from the vocabulary's ``size_m``."""
    rows = rows if rows is not None else texture_rows()
    by_key = {f"{r['source']}:{r['asset']}": r for r in rows}
    textures: dict[str, dict] = {}
    for row in rows:
        if row["source"] == polyhaven.SOURCE:
            record = _check_polyhaven_texture(row["asset"], measure, cache)
            textures[f"{row['source']}:{row['asset']}"] = record
            log(f"polyhaven {row['asset']:<32} {'ok' if record.get('exists') else 'MISSING'}")
    acg_ids = [r["asset"] for r in rows if r["source"] == ambientcg.SOURCE]
    for asset_id, record in _check_ambientcg_textures(acg_ids).items():
        textures[f"{ambientcg.SOURCE}:{asset_id}"] = record
        log(f"ambientcg {asset_id:<32} {'ok' if record.get('exists') else 'MISSING'}")
    for key, record in textures.items():
        record["slugs"] = by_key[key]["slugs"]
    hdris: dict[str, dict] = {}
    for hdri_id, entry in V.HDRIS.items():
        try:
            record, table = polyhaven.info(hdri_id), polyhaven.files(hdri_id)
        except web.HTTPStatusError as exc:
            if exc.status != 404:
                raise
            hdris[hdri_id] = {"source": polyhaven.SOURCE, "asset": hdri_id, "exists": False, "moods": [entry["mood"]]}
            continue
        sizes = sorted(table.get("hdri", {}), key=lambda k: int(k.rstrip("k")))
        hdris[hdri_id] = {"source": polyhaven.SOURCE, "asset": hdri_id, "licence": LICENCE, "exists": True,
                          "name": record.get("name"), "moods": [entry["mood"]], "sizes": sizes,
                          "hdr_1k_2k": all("hdr" in table["hdri"].get(s, {}) for s in ("1k", "2k")),
                          "whitebalance_k": record.get("whitebalance"), "attributes": record.get("attributes"),
                          "max_resolution": record.get("max_resolution")}
    problems = []
    for key, record in textures.items():
        want = by_key[key].get("size_m")
        if not record.get("exists"):
            problems.append(f"{key}: not found")
        elif record["source"] == polyhaven.SOURCE and record.get("api_type") != PH_TEXTURE_TYPE:
            problems.append(f"{key}: Poly Haven lists it as type {record.get('api_type')}, not a texture ({PH_TEXTURE_TYPE})")
        elif not (record.get("has_required_maps") and record.get("jpg_1k_2k")):
            problems.append(f"{key}: missing map or jpg size")
        elif want and (record.get("size_m") is None or
                       [round(v, 4) for v in record["size_m"]] != [round(v, 4) for v in want]):
            problems.append(f"{key}: API size {record.get('size_m')} differs from the vocabulary's {want}")
    for hdri_id, record in hdris.items():
        if not record.get("exists") or not record.get("hdr_1k_2k"):
            problems.append(f"polyhaven:{hdri_id} (hdri): not found or no 1k/2k hdr")
    return {"schema": CHECKS_SCHEMA, "checked": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "apis": {"polyhaven": "https://api.polyhaven.com/assets?type=textures, /info/<id>, /files/<id>",
                     "ambientcg": f"{ambientcg.API}?id=<ids>&include={ambientcg.INCLUDE}"},
            "textures": textures, "hdris": hdris, "problems": problems}


def write_checks(checks: dict, path: Path = CHECKS_PATH) -> Path:
    """Write the check record (sorted keys, 2-space indent, trailing newline)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(checks, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def load_checks(path: Path = CHECKS_PATH) -> dict:
    """The committed check record (``{}`` when the file is missing)."""
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def main(argv=None) -> int:
    """``python -m wenart.assets.fetch check [--out PATH] [--measure] [--cache DIR]``: write the check record."""
    import argparse
    import tempfile

    parser = argparse.ArgumentParser(description="verify the vocabulary's texture and HDRI ids against the live APIs")
    parser.add_argument("action", choices=["check"])
    parser.add_argument("--out", default=str(CHECKS_PATH), help="where to write the record")
    parser.add_argument("--measure", action="store_true", help="also measure the mean colour of the Poly Haven maps")
    parser.add_argument("--cache", default=None, help="folder for the measured 1k Diffuse maps (default: a temp folder)")
    args = parser.parse_args(argv)
    cache = Path(args.cache) if args.cache else Path(tempfile.mkdtemp(prefix="wenart_checks_"))
    checks = check_assets(measure=args.measure, cache=cache)
    path = write_checks(checks, Path(args.out))
    print(f"{len(checks['textures'])} textures, {len(checks['hdris'])} HDRIs checked, "
          f"{len(checks['problems'])} problems -> {path}")
    for problem in checks["problems"]:
        print(f"  problem: {problem}")
    return 1 if checks["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
