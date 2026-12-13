"""Structure round S6 (reader round R11, 13 Dec 2026): hull completions apply, a gap is snapped, a tagged frame line is glazed.
Generated cases only (no project, layer, block or language word)."""
from __future__ import annotations


def _parts(*specs, layer="TAGS", h=0.15):
    return [{"id": f"TEXT:{t}", "text": t, "at": [x, y], "layer": layer, "height": h} for t, x, y in specs]


def _join(rows, **kw):
    from wenart.ingest import tag_grammar as TG

    return TG.join_split(rows, lambda r: r["text"], lambda r: r["at"], lambda r: r["height"], lambda r: r["layer"], **kw)


def test_s6_cause1_a_tag_whose_code_stands_under_its_numbers_is_one_tag():
    from wenart.ingest import tag_grammar as TG

    # the numbers side by side, the code under them: the same tag as the code over them
    under = _join(_parts(("470", 3.0, 0.9), ("205", 3.45, 0.9), ("P10", 3.2, 0.6), h=0.15))
    over = _join(_parts(("P10", 3.2, 0.9), ("470", 3.0, 0.6), ("205", 3.45, 0.6), h=0.15))
    assert [j["text"] for j in under] == ["P10 470/205"] == [j["text"] for j in over], (under, over)
    tag = TG.parse(under[0]["text"])
    assert (tag.w_cm, tag.h_cm) == (470, 205)
    # the old rules stay: two bare numbers are no tag, and a code with one number is no size
    assert _join(_parts(("470", 3.0, 0.9), ("205", 3.45, 0.9))) == []
    assert _join(_parts(("470", 3.0, 0.9), ("P10", 3.2, 0.6))) == []
