"""DK0287: a hold is decided from the pages that print.

`folding.earn_pages` writes `segment.held` mid-fold; the record then outlives the page. When a page
keeps the material a hold removed, the block is printed and held at once and the accounting claims
it twice (`long-read` phone block 49). `holds` reads the record again against the finished pages.
"""

from __future__ import annotations

from app.composition.intent.holds import held_blocks_of, holds, settled
from app.composition.intent.pagination import Fitted
from app.composition.intent.segments import Exclusion, Gap
from app.composition.intent.terms import Finding, Reason


def page(number: int, blocks: tuple[int, ...]) -> Fitted:
    return Fitted(number, blocks, 0.0, 0.0, Reason("break", "break.capacity", {}))


def held(blocks: tuple[int, ...], at: int = 9) -> Finding:
    return Finding(
        "segment.held",
        {
            "page": at,
            "blocks": list(blocks),
            "kinds": ["closing"],
            "px": 64.0,
            "share": 0.08,
            "why": "furniture thinner than a page, and it does not fit elsewhere",
        },
    )


def test_a_hold_whose_blocks_print_is_not_a_hold():
    """The measured case: block 49 printed on page 9 while the record still held it."""
    findings = (held((49,), at=17),)
    kept, held_blocks = holds(findings, [page(9, (41, 42, 46, 47, 48, 49))])

    assert kept == (), "a block that prints cannot be held as well"
    assert held_blocks == frozenset(), "the accounting must not exclude a printed block"


def test_a_hold_whose_blocks_print_nowhere_stands():
    """The genuine case: a furniture page the fold dropped, and nothing prints its blocks."""
    findings = (held((43, 44, 45), at=11),)
    kept, held_blocks = holds(findings, [page(1, (0, 1)), page(2, (2, 3))])

    assert kept == findings, "the hold stands unchanged, with its page and blocks"
    assert held_blocks == frozenset({43, 44, 45})


def test_a_partial_hold_is_dropped_rather_than_narrowed():
    """Half printed is not a hold: the unprinted half must surface as a finding, not a claim."""
    findings = (held((43, 44), at=11),)
    kept, held_blocks = holds(findings, [page(2, (44,))])

    assert kept == (), "narrowing the record would state a hold the page no longer supports"
    assert held_blocks == frozenset()


def test_every_other_record_is_passed_through_untouched():
    other = Finding("page.folded", {"page": 2, "into": 1})
    kept, held_blocks = holds((other, held((49,), at=17)), [page(9, (49,))])

    assert kept == (other,)
    assert held_blocks == frozenset()


def test_a_held_block_leaves_no_unresolved_seam():
    """DK0290: one block, one disposition. A held block is excluded, so its seam does not stand."""
    gap = Gap(at=49, reason=Reason("exclusion", "exclusion.unresolved", {"confused": "marker"}))
    kept = Gap(at=46, reason=Reason("exclusion", "exclusion.unresolved", {}))

    assert settled((kept, gap), frozenset({49})) == (kept,), "the held block's seam is dropped"
    assert settled((kept, gap), frozenset()) == (kept, gap), "no hold, nothing dropped"


def test_the_exclusions_a_hold_made_are_the_blocks_it_took():
    exclusions = (
        Exclusion("closing", 49, 50, Reason("exclusion", "segment.held", {"block": 49})),
        Exclusion("closing", 43, 44, Reason("exclusion", "excluded.closing-furniture", {})),
    )

    assert held_blocks_of(exclusions) == frozenset({49})
