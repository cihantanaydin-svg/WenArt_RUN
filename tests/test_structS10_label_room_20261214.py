"""Round S10 (14 Dec 2026): a labelled floor area is a room, never an empty basement (real13's DÜKKAN 127 m2); shopfront glazing.

One test file for the round; each cause has its own group.
"""
from __future__ import annotations

import pytest

from wenart import textfold as TF


# ---------------------------------------------------------------------------------------------- 1. one decoder for CAD texts
@pytest.mark.parametrize("raw,want", [
    ("D\\U+00DCKKAN 127.00m\\U+00B2", "DÜKKAN 127.00m²"),                     # Turkish (real13)
    ("9. NOLU D\\U+00DCKKAN G\\U+0130R\\U+0130\\U+015E\\U+0130", "9. NOLU DÜKKAN GİRİŞİ"),
    ("K\\U+00DCCHE 12,5 m\\U+00B2", "KÜCHE 12,5 m²"),                          # German
    ("Stra\\U+00DFe", "Straße"),
    ("R\\U+00C9CEPTION \\U+00C0 c\\U+00F4t\\U+00E9", "RÉCEPTION À côté"),     # French
    ("%%c20 %%p0.5 45%%d", "Ø20 ±0.5 45°"),
    ("%%uLOCAL%%u 100%%%", "LOCAL 100%"),
    ("A%%065B", "AAB"),
])
def test_decode_cad_text(raw, want):
    assert TF.decode_cad_text(raw) == want
    assert TF.decode_cad_text(want) == want                                    # decoding twice changes nothing


def test_decode_cad_text_leaves_plain_text_and_non_strings():
    s = "SALON 18.00 m2"
    assert TF.decode_cad_text(s) is s
    assert TF.decode_cad_text(None) is None
    assert TF.decode_cad_text("\\Pline") == "\\Pline"                          # MTEXT formatting is the reader's plain_text


def _dxf_with_escaped_labels(path):
    import ezdxf

    doc = ezdxf.new("R2000")
    msp = doc.modelspace()
    msp.add_text("D\\U+00DCKKAN", dxfattribs={"height": 0.2}).set_placement((1, 1))
    msp.add_mtext("K\\U+00DCCHE \\P{\\H0.75x; 12.00m\\U+00B2}", dxfattribs={"insert": (2, 2)})
    msp.add_text("%%c20", dxfattribs={"height": 0.2}).set_placement((3, 3))
    blk = doc.blocks.new("LBL")
    blk.add_text("R\\U+00C9CEPTION")
    msp.add_blockref("LBL", (4, 4))
    doc.saveas(str(path))


def _texts(doc):
    out = []
    for e in doc.modelspace():
        if e.dxftype() == "TEXT":
            out.append(e.dxf.text)
        elif e.dxftype() == "MTEXT":
            out.append(e.text)
    for b in doc.blocks:
        for e in b:
            if e.dxftype() == "TEXT":
                out.append(e.dxf.text)
    return out


def test_read_dxf_decodes_every_text_entity_both_readers(tmp_path):
    from wenart.cad_text import read_dxf

    p = tmp_path / "x.dxf"
    _dxf_with_escaped_labels(p)
    for strict in (False, True):                                               # ezdxf.readfile alone leaves the escapes: the one reader does not
        doc, _aud = read_dxf(p, strict=strict)
        got = _texts(doc)
        assert "DÜKKAN" in got and "Ø20" in got and "RÉCEPTION" in got
        assert any(t.startswith("KÜCHE") and "12.00m²" in t for t in got)
        assert not any("\\U+" in t or "%%" in t for t in got)


def test_every_reader_of_a_dxf_goes_through_the_one_reader():
    """No module opens a DXF with ezdxf's own readfile any more (the dataset converters of datasets/ read other people's files for benchmarks)."""
    import pathlib
    import re

    root = pathlib.Path(__file__).resolve().parents[1] / "wenart"
    bad = []
    for f in root.rglob("*.py"):
        rel = f.relative_to(root).as_posix()
        if rel.startswith(("datasets/", "synthetic/")) or rel == "cad_text.py":
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\bezdxf\.(?:recover\.)?readfile\(|\brecover\.readfile\(", line) and not line.lstrip().startswith("#"):
                bad.append(f"{rel}:{n}")
    assert not bad, bad
