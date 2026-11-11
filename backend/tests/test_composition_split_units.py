"""The split offset is stated in the renderer's unit, and converted in one place.

`sliceAtLines` finds a cut with a JavaScript string index, so the offset it writes into
`data-split-offset-utf16` counts **UTF-16 code units**. The ledger slices a Python string, which
counts **characters**, and it used to slice at the bare number. Emoji are ordinary source material:

    source   Hello 😀 world after
    first    Hello 😀            the renderer's offset is 9 code units
                                 Python's character index is 8

so both halves of a faithful split were refused as `ledger.drawn.split-mismatch` while they joined
back into the source exactly. The offset is now named for its unit and converted once, in
`ledger.cut_in_characters`; these cases put a wide character on each side of the cut, on it, and
check that the check did not weaken.

What these tests exercise: the real ledger, on a drawn document shaped as
`scripts/slice/probe-dom.mjs` writes one (`pages[].blocks[]` with `part`, `text` and
`split_offset_utf16`), with the cut produced by the renderer's own rule — a word boundary with the
offset stated in code units. What they do not exercise: the browser's height search that chooses
which word boundary; `make verify-fast` runs no browser, and the conversion is the whole of the
code that was wrong.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.ledger import cut_in_characters
from tests.test_composition_ledger_boundaries import material, paragraph, utf16_units

ROOT = Path(__file__).resolve().parents[2]

#: Enough plain words that the paragraph is taller than a page **at the drawn body** and the
#: paginator continues it. At 15px in a 22.5px line the box holds 87.7 characters a line, the
#: fixture charges the paragraph 500px of measured height (22 lines), and the Q10 floor refuses
#: to split one under 7 lines: 70 words (479 characters, 6 lines) put the whole block on the next
#: page instead of continuing it (TASK-DK0326).
FILLER = " ".join(f"word{n}" for n in range(280))


def continued(text: str):
    """A plan in which the paginator continued this paragraph across a page break."""
    body = [paragraph("A short opening paragraph, long enough to be a line."), paragraph(text)]
    contract = build_intent(material(body), heights={0: 300.0, 1: 500.0})
    record = next(row for row in contract.findings if row.code == "paragraph.continued")
    return contract, surface_plan(contract), int(record.params["block"])


def cut_before(text: str, marker: str) -> tuple[str, str, int]:
    """The two halves and the stated offset for a cut just before `marker`.

    This is the renderer's rule: the cut falls at the start of a word (`/\\S+/`), and the offset is
    that position counted in UTF-16 code units — which is what a JavaScript string index is, and
    what `text.slice` takes. The halves are the same characters either way; only the number that
    states where they meet changes unit.
    """
    start = text.index(marker)
    assert not text[start].isspace(), f"{marker!r} starts with whitespace: not a word start"
    assert start == 0 or text[start - 1].isspace(), f"{marker!r} does not start a word"
    first = text[:start]
    return first, text[start:], utf16_units(first)


def drawn(plan, block: int, halves: tuple[str, str, int]) -> dict[str, Any]:
    """The drawn document the probe would write, with `block` cut where `halves` says."""
    first, second, offset = halves
    pages = []
    for page in plan["pages"]:
        rows = []
        for region in page.get("regions") or ():
            for row in region.get("blocks", {}).get("body") or ():
                piece = dict(row)
                part = row.get("part")
                if part and int(row["block"]) == block:
                    piece["text"] = first if part["index"] == 1 else second
                    piece["part"] = part["index"]
                    piece["split_offset_utf16"] = offset
                    piece["lines"] = 4
                rows.append(piece)
        pages.append({"id": f"page-{page['number']}", "blocks": rows})
    return {"pages": pages}


def halves_of(document: dict[str, Any], block: int) -> list[dict[str, Any]]:
    rows = [row for page in document["pages"] for row in page["blocks"]]
    pieces = [row for row in rows if row.get("block") == block and row.get("part")]
    return sorted(pieces, key=lambda row: row["part"])


def split_codes(contract, document: dict[str, Any]) -> list[str]:
    return [
        finding.code
        for finding in reconcile(emission_ledger(contract), drawn=document)
        if "split" in finding.code
    ]


def test_one_sentence_explains_the_two_units():
    """The counterexample, as arithmetic: the same position is 9 in one unit and 8 in the other."""
    source = "Hello 😀 world after"
    first, second, offset = cut_before(source, "world")
    assert offset == 9, "six code units, two for the emoji, one for the space"
    assert cut_in_characters(source, offset) == 8, "Python counts characters: the emoji is one"
    assert first == source[:8] and second == source[8:], "either unit names one position"
    assert first + second == source


def test_an_offset_that_falls_inside_a_surrogate_pair_is_not_a_position():
    """The other half of the unit question: a cut may not land between the two halves of a pair."""
    source = "Hello 😀 world after"
    inside = utf16_units("Hello ")
    assert inside == 6
    assert cut_in_characters(source, 6 + 1) is None, "code unit 7 is the low half of the emoji"
    assert cut_in_characters(source, 6) == 6, "code unit 6 is the position just before it"


def test_an_emoji_before_the_cut_reconciles():
    text = f"{FILLER} a 😀 before the cut and the words after it carry on for a while"
    contract, plan, block = continued(text)
    document = drawn(plan, block, cut_before(text, "and"))
    assert split_codes(contract, document) == []


def test_an_emoji_after_the_cut_reconciles():
    """A wide character past the cut must not move it: the conversion counts only what precedes.

    A conversion that counted the whole paragraph (or the drawn half's length) would pass the case
    above and fail this one.
    """
    text = f"{FILLER} the cut falls here and 😀 sits after it in the second half of the paragraph"
    contract, plan, block = continued(text)
    document = drawn(plan, block, cut_before(text, "the"))
    assert split_codes(contract, document) == []


@pytest.mark.parametrize("side", ["before", "after"])
def test_an_emoji_on_the_cut_is_not_split(side: str):
    """The pair stays whole: once in the first half, once in the second."""
    text = f"{FILLER} the words run up to 😀 and then carry on after it for a while"
    contract, plan, block = continued(text)
    marker = "😀" if side == "before" else "and"
    document = drawn(plan, block, cut_before(text, marker))
    assert split_codes(contract, document) == []
    first, second = halves_of(document, block)
    assert ("😀" in first["text"]) != ("😀" in second["text"]), "the pair is on one side, whole"


def test_a_cut_inside_a_surrogate_pair_is_refused_by_name():
    """A number that names no character is a finding, not a slice that happens to differ."""
    text = f"{FILLER} the words run up to 😀 and then carry on after it for a while"
    contract, plan, block = continued(text)
    first, second, offset = cut_before(text, "😀")
    snapped = drawn(plan, block, (first, second, offset + 1))
    assert split_codes(contract, snapped) == ["ledger.drawn.split-unit-boundary"]
    finding = next(
        row
        for row in reconcile(emission_ledger(contract), drawn=snapped)
        if row.code == "ledger.drawn.split-unit-boundary"
    )
    assert finding.params["block"] == block
    assert finding.params["offset_utf16"] == offset + 1


def test_a_combining_mark_and_an_astral_character_in_one_paragraph():
    """A decomposed accent must survive beside a wide character, in the same cut."""
    composed = "café"
    decomposed = "cafe\u0301"
    assert decomposed != composed, "the source is decomposed, and the check may not recompose it"
    text = f"{FILLER} a {decomposed} and an \U0001d11e sit in the second half of this paragraph"
    contract, plan, block = continued(text)
    document = drawn(plan, block, cut_before(text, "a"))
    assert split_codes(contract, document) == []
    assert decomposed in "".join(row["text"] for row in halves_of(document, block))

    _, second = halves_of(document, block)
    second["text"] = second["text"].replace(decomposed, composed)
    assert split_codes(contract, document) == ["ledger.drawn.split-mismatch"], (
        "normalising the combining sequence is a change to the source, not a match"
    )


@pytest.mark.parametrize("where", ["first", "second"])
def test_a_no_break_space_that_became_a_space_is_still_refused(where: str):
    """The check that existed before the unit fix, on each side of the cut: it must not weaken."""
    text = f"{FILLER} a\u00a0first half the\u00a0second half and the words after it carry on"
    contract, plan, block = continued(text)
    document = drawn(plan, block, cut_before(text, "the\u00a0second"))
    assert split_codes(contract, document) == [], "the fixture must reconcile before it is broken"
    first, second = halves_of(document, block)
    half = first if where == "first" else second
    assert "\u00a0" in half["text"], f"the {where} half carries one, or the case tests nothing"
    half["text"] = half["text"].replace("\u00a0", " ")
    assert split_codes(contract, document) == ["ledger.drawn.split-mismatch"]


def test_the_artifacts_state_the_unit_they_count_in():
    """The field name is the record. A bare `split_offset` is how the two units were confused."""
    script = (ROOT / "scripts" / "slice" / "surface" / "slice.js").read_text()
    probe = (ROOT / "scripts" / "slice" / "probe-dom.mjs").read_text()
    assert "dataset.splitOffsetUtf16" in script, "the renderer writes the unit into the attribute"
    assert "dataset.splitOffsetUtf16" in probe, "the probe reads the attribute the renderer wrote"
    assert "split_offset_utf16:" in probe, "and the artifact states it under the same name"
    for name, source in (("slice.js", script), ("probe-dom.mjs", probe)):
        assert "dataset.splitOffset " not in source, (
            f"{name} keeps the old, unitless spelling beside the new one"
        )
