#!/usr/bin/env python3
"""Measure the pure skies of a directory of Poly Haven ``*_puresky.hdr`` files (looks round L5, review pass 1 item 5).

Prints, per file, the row of ``wenart.blender.materials.PURESKY_HDRIS`` it supports: the sun's elevation (the brightest
pixel) and the cloud share (``materials.puresky_cloud_share``), with the class the share gives
(``materials.EXTERIOR_SKY_LOOK["cloud_share_max"]``) and whether the stored row agrees. Usage:

    python scripts/measure_puresky.py <dir> [--check]       # --check: exit 1 when a stored row disagrees

The files are the 1k .hdr of the Poly Haven API (CC0): https://api.polyhaven.com/files/<id> -> hdri -> 1k -> hdr. OpenCV reads
them (``pip install opencv-python-headless``); the measurement itself is pure numpy.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def read_hdr(path: Path):
    """The pixels of a Radiance .hdr as H x W x 3 float32 in the order ``puresky_cloud_share`` reads (row 0 straight down)."""
    import cv2

    im = cv2.imread(str(path), cv2.IMREAD_ANYDEPTH | cv2.IMREAD_COLOR)
    if im is None:
        raise OSError(f"cannot read {path}")
    return im[:, :, ::-1][::-1].astype("float32")             # BGR -> RGB; the file's row 0 is up, ours is down


def class_of(share: float) -> str:
    from wenart.blender import materials as M

    for cls, top in sorted(M.EXTERIOR_SKY_LOOK["cloud_share_max"].items(), key=lambda kv: kv[1]):
        if share <= top + 1e-9:
            return cls
    return "broken"


def main(argv=None) -> int:
    from wenart.blender import materials as M

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("directory", type=Path)
    ap.add_argument("--check", action="store_true", help="exit 1 when a stored PURESKY_HDRIS row disagrees")
    args = ap.parse_args(argv)
    bad = 0
    for f in sorted(args.directory.glob("*.hdr")):
        hid = f.stem
        for suffix in ("_1k", "_2k", "_4k"):
            hid = hid[:-len(suffix)] if hid.endswith(suffix) else hid
        got = M.puresky_cloud_share(read_hdr(f))
        stored = M.PURESKY_HDRIS.get(hid)
        note = ""
        if stored is not None and stored.get("sun_deg") is not None:
            ok = abs(float(stored["sun_deg"]) - got["sun_elevation_deg"]) <= 1.0 and \
                abs(float(stored["cloud_share"]) - got["cloud_share"]) <= 0.02
            note = "stored row agrees" if ok else f"STORED ROW DISAGREES: {stored['sun_deg']} / {stored['cloud_share']}"
            bad += 0 if ok else 1
        print(f"{hid}: sun {got['sun_elevation_deg']} deg, cloud share {got['cloud_share']}, class "
              f"{class_of(got['cloud_share'])}  {note}")
    return 1 if (args.check and bad) else 0


if __name__ == "__main__":
    raise SystemExit(main())
