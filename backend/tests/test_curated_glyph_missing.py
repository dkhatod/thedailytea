"""A character the typeface lacks: substituted in the plan's text, and recorded once per edition.

The owner's rule (16 November): a missing glyph must never refuse a paper. `break_lines` and the
row part substitute what the face can draw, so the plan's text is what the reader draws, and the
book merges every substitution into **one** `typeset.glyph_missing` reason on the plan — the
codepoints and their counts, never the words (a paper may not leak an item's text into a reason).

The seam is tested here because it crosses three modules (typeset, blocks/pieces, book); each
owns its own half elsewhere.
"""

from __future__ import annotations

from app.curated.contracts.facts import BodyBlock
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.styles import load_style
from app.curated.typeset import GLYPH_MISSING
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()

#: Printable, uncovered by every table in the chain, and in the real corpus (a return key).
ARROW = "\u21a9"


def edition_named(key: str):
    """The fixture's edition for one baseline name."""
    return next(edition for edition in load_editions() if edition.edition_id == EDITIONS[key])


def composed_with_the_arrow():
    """The reading day, its lead's title and body carrying the unmeasurable character."""
    edition = edition_named("reading")
    facts = dict(load_facts())
    lead = edition.features[0].item_id
    item = facts[lead]
    facts[lead] = item.model_copy(
        update={
            "title": f"Sent from a phone {ARROW}",
            "body": [
                *item.body,
                BodyBlock(kind="list", items=[f"a reply {ARROW}", f"another {ARROW}"]),
            ],
        }
    )
    return compose(style=STYLE, plan=edition, facts=facts, cuts=cuts_for(STYLE), frame_id="a4")


def test_a_missing_glyph_never_refuses_the_edition() -> None:
    """The whole paper composes, and the page that prints the text still has its own finding."""
    plan = composed_with_the_arrow()
    assert plan.pages
    assert all(page.finding is None or page.finding.code != GLYPH_MISSING for page in plan.pages)


def test_the_plan_prints_the_substitution_the_measure_used() -> None:
    """The reader draws the line it was given: no unmeasurable character survives into a line."""
    plan = composed_with_the_arrow()
    drawn = [line.text for page in plan.pages for prim in page.primitives for line in prim.lines]
    assert not [text for text in drawn if ARROW in text], "a substituted character was left in"
    assert [text for text in drawn if "<-" in text], "the substitution is not in the plan"


def test_one_glyph_reason_is_recorded_for_the_whole_edition() -> None:
    """One reason, the codepoint and its count: three substitutions, one finding."""
    plan = composed_with_the_arrow()
    glyphs = [reason for reason in plan.findings if reason.code == GLYPH_MISSING]
    assert len(glyphs) == 1
    assert glyphs[0].kind == "limit"
    assert glyphs[0].params == {"U+21A9": 3}
    assert set(glyphs[0].params) == {"U+21A9"}, "a reason names codepoints, never the words"


def test_an_edition_with_no_missing_glyph_records_none() -> None:
    """The common case stays silent, so the reason means something when it appears."""
    edition = edition_named("quiet")
    plan = compose(
        style=STYLE, plan=edition, facts=load_facts(), cuts=cuts_for(STYLE), frame_id="a4"
    )
    # The quiet day states one designed reason — its lead carries no picture, so the front
    # says why it is text-led (`cover_cast`) — and no glyph reason. Pinning the whole set
    # keeps this as sharp as the old `findings == []`: any new reason fails here.
    assert [reason.code for reason in plan.findings] == ["cover.picture_absent_on_lead"]
