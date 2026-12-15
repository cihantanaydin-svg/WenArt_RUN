"""The corpus of stored readings (round P2, 7 Dec 2026): ``results/readings/<project>.json.gz`` is the reading stage's
``building.json`` of a project (after ``wenart.ingest.pipeline`` and the committed answers, before the fit), ``<project>.sheets.json.gz``
its ``sheets.json`` (only when it is under ``SHEETS_MAX_GZ`` bytes gzipped), ``index.json`` the list with the commit and
the date the readings were made at.

``python -m wenart.replay corpus --work W [--update]`` collects them from a pre-flight work folder
(``W/outputs/<p>/building.json``): without ``--update`` it reports which projects differ from the committed corpus (a
canonical comparison: the volatile keys of ``wenart.canonical`` do not count) and writes nothing; with ``--update`` it
rewrites the committed files and the index.

One normalisation: ``project.source_folder`` (an absolute path of the machine that read the project) is stored as
``projects/<id>``; the replay puts the repository's own folder back (``wenart.replay.corpus.load``).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import time
from pathlib import Path
from typing import Optional

from wenart.canonical import canonical_json_bytes

REPO = Path(__file__).resolve().parents[2]
CORPUS_DIR = REPO / "results" / "readings"
INDEX = "index.json"
SHEETS_MAX_GZ = 100 * 1024          # a sheets.json over this (gzipped) stays out of the corpus (said in the index)


def building_path(project: str, corpus: Path = CORPUS_DIR) -> Path:
    return Path(corpus) / f"{project}.json.gz"


def sheets_path(project: str, corpus: Path = CORPUS_DIR) -> Path:
    return Path(corpus) / f"{project}.sheets.json.gz"


def write_gz(path: Path, data: dict) -> int:
    """Compact JSON, gzip level 9, no file name and time stamp in the header (the bytes depend on the content only).
    Returns the size on disk."""
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=fh, compresslevel=9, mtime=0) as gz:
            gz.write(raw)
    return path.stat().st_size


def read_gz(path: Path) -> dict:
    with gzip.open(path, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def normalised(building: dict) -> dict:
    """The reading as the corpus keeps it: ``project.source_folder`` is ``projects/<id>``."""
    out = dict(building)
    project = dict(out.get("project") or {})
    if project.get("id"):
        project["source_folder"] = f"projects/{project['id']}"
    out["project"] = project
    if isinstance(out.get("roof"), dict) and "legacy" in out["roof"]:
        out["roof"] = {k: v for k, v in out["roof"].items() if k != "legacy"}      # the loader's mark (``mark_legacy``) is no stored data
    return out


def digest(data: dict) -> str:
    """The canonical hash of a stored JSON (volatile keys such as ``created_utc`` ignored)."""
    return hashlib.sha256(canonical_json_bytes(data)).hexdigest()


def load_index(corpus: Path = CORPUS_DIR) -> dict:
    path = Path(corpus) / INDEX
    if not path.is_file():
        return {"projects": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def projects(corpus: Path = CORPUS_DIR) -> list:
    """The corpus projects (the files that exist), sorted."""
    return sorted(p.name[:-len(".json.gz")] for p in Path(corpus).glob("*.json.gz")
                  if not p.name.endswith(".sheets.json.gz"))


def mark_legacy(building: dict) -> dict:
    """The loader of a stored reading marks a roof the code made up before the roof contract (round S8 pass 2, S3: no ``inference``
    record, only an inferred evidence entry) ``legacy`` True, in place: the contract (``check_roof_decision``) accepts the old form
    only with this mark, and a writer never sets it. A roof that carries the full record is left as it is."""
    roof = building.get("roof")
    if isinstance(roof, dict) and not roof.get("legacy"):
        inf = roof.get("inference")
        made_up = roof.get("inferred") is True or (roof.get("type_source") == "assumed" and roof.get("type") not in (None, "other"))
        if made_up and not (isinstance(inf, dict) and inf.get("rule") and inf.get("reason")):
            roof["legacy"] = True
    return building


def load(project: str, repo: Path = REPO, corpus: Path = CORPUS_DIR) -> tuple:
    """``(building, sheets)`` of a corpus project (sheets None when not stored); ``project.source_folder`` points at
    ``<repo>/projects/<id>`` so the stages find the brief and the photos."""
    building = mark_legacy(read_gz(building_path(project, corpus)))
    project_rec = dict(building.get("project") or {})
    project_rec["source_folder"] = str(Path(repo) / "projects" / project)
    building["project"] = project_rec
    sheets = read_gz(sheets_path(project, corpus)) if sheets_path(project, corpus).is_file() else None
    return building, sheets


def git_head(repo: Path = REPO) -> Optional[str]:
    try:
        out = subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], cwd=str(repo), capture_output=True,
                             text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None if out.returncode == 0 else None


def collect(work: Path) -> dict:
    """``{project: (building, sheets or None)}`` of a pre-flight work folder (``W/outputs/<p>/building.json``); a
    project folder without a readable ``building.json`` is left out."""
    found: dict = {}
    for d in sorted((Path(work) / "outputs").glob("*")):
        f = d / "building.json"
        if not f.is_file():
            continue
        try:
            building = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(building, dict):
            continue
        sheets = None
        sf = d / "sheets.json"
        if sf.is_file():
            try:
                sheets = json.loads(sf.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                sheets = None
        found[d.name] = (normalised(building), sheets)
    return found


def compare(found: dict, corpus: Path = CORPUS_DIR) -> dict:
    """``{"same": [...], "differs": [...], "new": [...], "missing": [...]}``: the collected projects against the
    committed corpus (``missing``: in the corpus, not in the work folder; informational)."""
    have = set(projects(corpus))
    res = {"same": [], "differs": [], "new": [], "missing": sorted(have - set(found))}
    for name, (building, sheets) in sorted(found.items()):
        if name not in have:
            res["new"].append(name)
            continue
        old = read_gz(building_path(name, corpus))
        old_sheets = read_gz(sheets_path(name, corpus)) if sheets_path(name, corpus).is_file() else None
        same = digest(old) == digest(building)
        if sheets is not None and old_sheets is not None:
            same = same and digest(old_sheets) == digest(sheets)
        (res["same"] if same else res["differs"]).append(name)
    return res


def update(found: dict, corpus: Path = CORPUS_DIR, repo: Path = REPO, left_out: tuple = (), note: str = "") -> dict:
    """Rewrite the corpus files of ``found`` (projects not in ``found`` stay) and the index; returns the index."""
    corpus = Path(corpus)
    index = load_index(corpus)
    entries = dict(index.get("projects") or {})
    for name, (building, sheets) in sorted(found.items()):
        size = write_gz(building_path(name, corpus), building)
        entry = {"status": building.get("status"), "bytes_gz": size,
                 "levels": len(building.get("levels") or []), "walls": len(building.get("walls") or []),
                 "rooms": len(building.get("rooms") or []), "furniture": len(building.get("furniture") or []),
                 "pipeline_commit": (building.get("project") or {}).get("pipeline_commit"),
                 "sheets": None}
        sp = sheets_path(name, corpus)
        if sheets is not None:
            sheet_size = write_gz(sp, sheets)
            if sheet_size <= SHEETS_MAX_GZ:
                entry["sheets"] = sheet_size
            else:
                sp.unlink()
                entry["sheets"] = f"left out: {sheet_size} bytes gzipped, over {SHEETS_MAX_GZ}"
        elif sp.is_file():
            sp.unlink()
        entries[name] = entry
    index = {"made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "repo_commit": git_head(repo),
             "pipeline_commits": sorted({e["pipeline_commit"] for e in entries.values() if e.get("pipeline_commit")}),
             "left_out": list(left_out), "note": note, "projects": dict(sorted(entries.items()))}
    (corpus / INDEX).write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return index


def total_bytes(corpus: Path = CORPUS_DIR) -> int:
    return sum(p.stat().st_size for p in Path(corpus).glob("*.gz"))
