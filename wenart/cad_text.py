"""One place that reads a DXF with its texts decoded (round S10, 14 Dec 2026; the user's real13: the shop's label 'DÜKKAN 127.00 m²' stands
in the DXF as ``D\\U+00DCKKAN 127.00m\\U+00B2``).

Why: ``ezdxf.recover.readfile`` decodes the ``\\U+XXXX`` escapes of an R2000 file while ``ezdxf.readfile`` does not, and neither decodes the
``%%c`` family in the text the readers take from ``dxf.text``. A reader that opened a file by the other way (the self-check's drawing
panels, the critic, the raster opinion) showed and compared the labels as written, and a word table ("dükkan", "küche") never saw them.

What: ``read_dxf(path, strict=False)`` is the one reader (``(doc, auditor)``; ``strict`` reads with ``ezdxf.readfile`` and returns the
auditor as None); ``decode_document(doc)`` decodes every TEXT, MTEXT, ATTRIB, ATTDEF and DIMENSION text of the model space, the
paper-space layouts and the block definitions in memory (``wenart.textfold.decode_cad_text``) and returns how many it changed. Decoding
twice is harmless (nothing is left to decode).
"""
from __future__ import annotations

from pathlib import Path

from wenart.textfold import decode_cad_text

TEXT_TYPES = ("TEXT", "ATTRIB", "ATTDEF", "DIMENSION")


def _decode_entity(e) -> int:
    kind = e.dxftype()
    n = 0
    try:
        if kind == "MTEXT":
            old = e.text
            new = decode_cad_text(old)
            if new != old:
                e.text = new
                n += 1
        elif kind in TEXT_TYPES:
            old = e.dxf.get("text", "")
            new = decode_cad_text(old)
            if new != old:
                e.dxf.text = new
                n += 1
        if kind == "INSERT":
            for a in getattr(e, "attribs", []) or []:
                n += _decode_entity(a)
    except Exception:  # noqa: BLE001 - one entity that cannot be decoded keeps its text as it is
        return n
    return n


def decode_document(doc) -> int:
    """The texts of ``doc`` decoded in place (module docstring); returns how many entities changed."""
    n = 0
    try:
        for layout in doc.layouts:
            for e in layout:
                n += _decode_entity(e)
        for block in doc.blocks:
            if block.name.startswith("*") and block.name.upper().startswith(("*MODEL_SPACE", "*PAPER_SPACE")):
                continue                                    # the layouts' own blocks were read above
            for e in block:
                n += _decode_entity(e)
    except Exception:  # noqa: BLE001 - a damaged table: what was decoded stays
        pass
    return n


def read_dxf(path, strict: bool = False):
    """``(doc, auditor)`` of the DXF at ``path`` with its texts decoded; ``strict`` is ``ezdxf.readfile`` (raises on a damaged file, the auditor
    is None), else ``ezdxf.recover.readfile`` (tolerant, with the audit)."""
    if strict:
        import ezdxf

        doc, auditor = ezdxf.readfile(str(Path(path))), None
    else:
        from ezdxf import recover

        doc, auditor = recover.readfile(str(Path(path)))
    decode_document(doc)
    return doc, auditor
