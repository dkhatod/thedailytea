"""An identity excluded as sponsor art is excluded wherever it appears in the same item.

The owner's Q26 (`harness-local/answers.md`). The measurement that opened it: in `long-read`,
block 0 and block 63 are one asset (`Plaid-Mock--1100x100---21-.png`). Block 0 is the head banner,
excluded as `excluded.sponsor`. Block 63 is the advertiser's strip at the end of the article, and it
**printed** on A4 p10, because Q25's divider rule needs a name or a repeat and this asset is unnamed
and its first occurrence never printed. `image-heavy` block 64 is the same case. The ad came back
through the gap between two rules.

The rule: a sponsor identity — the identity of a block the **existing** sponsor detection already
excluded, as the head banner or inside a paid run — is excluded wherever it appears in the same
item, recorded `excluded.sponsor-repeat` with the block that was excluded first. It is not a
divider: the reader does not see it because we do not print advertisements, not because it is a
rule. Sponsor
identity is evidence from the first exclusion, exactly as a divider's name is evidence from the
asset, so this rule invents no second notion of "sponsor".

Counterexamples the tests carry: a banner that appears once is unchanged; a non-sponsor picture that
repeats is judged by Q25's rule and not by this one; and the first exclusion is the one that is
named, whatever its own reason was.

Classes at risk: 2 (an unbound claim — the recorded `first_excluded_at_block` must name the block
that really was excluded first), 6 (a boundary off-by-one — the neighbour the space closes up to),
9 (a silent omission — the dropped strip must be in the ledger with a reason, and the accounting
must still balance).
"""

from __future__ import annotations

import pytest

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.segments import segment
from app.composition.intent.terms import asset_identity

#: `long-read` block 0 and block 63: the advertiser's strip, head banner and tail strip.
PLAID = "https://storage.ghost.io/c/a0/4c/a04c7225-d919-4d78-9b7c-a3fdd071349b/content/images/2026/10/Plaid-Mock--1100x100---21-.png"
#: `image-heavy` block 0 and block 64: the same artwork, a separate upload.
PLAID_SECOND = "https://storage.ghost.io/c/a0/4c/a04c7225-d919-4d78-9b7c-a3fdd071349b/content/images/2026/10/Plaid-Mock--1100x100---21--1.png"
PLAID_SHAPE = (2000, 182)  # 10.99:1 — the strip as the corpus measured it
PICTURE = "https://example.invalid/screenshot-2026-10-14-at-5.41.40-pm.png"
SCREENSHOT = (600, 144)  # 4.17:1, drawn 157.8px: content, and wide enough to be a rule's shape
SQUARE = (600, 600)  # 1:1: content, and nowhere near a rule

TITLE = "The states come for OpenAI"


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def image(url: str, alt: str = "") -> dict:
    return {"kind": "image", "url": url, "alt": alt}


def material(body: list[dict], *, title: str = TITLE) -> dict:
    return {
        "schema": 1,
        "name": "sponsor-repeat",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": title,
                "source": "Platformer",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": None,
            }
        ],
    }


def story(pictures: dict[int, dict], total: int = 22) -> list[dict]:
    """One story of `total` blocks with the named pictures put in the named places."""
    body = [
        paragraph(f"Paragraph {n} of the piece, long enough to be a sentence on the page.")
        for n in range(total)
    ]
    for index, block in pictures.items():
        body[index] = block
    return body


def identity_of(url: str) -> str:
    return asset_identity(url)


def exclusions_by_block(contract) -> dict[int, object]:
    return {row.start: row for row in contract.segmentation.excluded()}


def drawn_blocks(plan: dict) -> list[dict]:
    return [
        block
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]


def drawn_numbers(plan: dict) -> list[int]:
    return [block["block"] for block in drawn_blocks(plan)]


def head_banner_material(url: str, tail_at: int, total: int = 22) -> dict:
    """The corpus shape: the strip heads the item, and the same asset closes it."""
    return material(story({0: image(url, alt=TITLE), tail_at: image(url, alt=TITLE)}, total))


# 1. The strip at the end does not print -------------------------------------


@pytest.mark.parametrize("url", [PLAID, PLAID_SECOND])
def test_a_sponsor_identity_excluded_at_the_head_is_excluded_where_it_appears_again(url):
    """`long-read` block 63 and `image-heavy` block 64, as a test."""
    contract = build_intent(head_banner_material(url, 19), image_shapes={0: PLAID_SHAPE})
    rows = exclusions_by_block(contract)
    assert rows[0].reason.code == "excluded.sponsor", "the head banner is excluded as it always was"
    assert 19 in rows, "the strip at the end is excluded"
    assert rows[19].reason.code == "excluded.sponsor-repeat"
    assert rows[19].reason.params == {
        "identity": identity_of(url),
        "block": 19,
        "first_excluded_at_block": 0,
    }, "the evidence is the first exclusion, not a new heuristic"
    assert 19 not in drawn_numbers(surface_plan(contract)), "nothing is drawn where the strip was"
    assert reconcile(emission_ledger(contract), plan=surface_plan(contract)) == []


def test_a_sponsor_repeat_is_not_a_divider_and_claims_no_seam():
    """The reason the reader does not see it is that we do not print advertisements."""
    contract = build_intent(head_banner_material(PLAID, 19), image_shapes={0: PLAID_SHAPE})
    assert contract.segmentation.separators == (), "it is not a divider (Q25's rule did not fire)"
    codes = {row.reason.code for row in contract.segmentation.excluded()}
    assert "separator.divider" not in codes
    rows = exclusions_by_block(contract)
    assert rows[19].evidence is None, "an exclusion that claims no boundary heads no piece"
    assert [row.code for row in contract.findings if row.code.startswith("break.")] == []


def test_the_space_of_a_sponsor_repeat_closes_with_no_mark():
    """Class 6: the paragraphs either side become neighbours, as they do for a divider."""
    contract = build_intent(head_banner_material(PLAID, 19), image_shapes={0: PLAID_SHAPE})
    printed = drawn_numbers(surface_plan(contract))
    assert 19 not in printed
    assert printed.index(20) == printed.index(18) + 1, "no mark is printed in its place"


# 2. The counterexamples -----------------------------------------------------


def test_a_sponsor_banner_that_appears_once_is_unchanged():
    """The existing behaviour, asserted here so the new rule cannot quietly widen it."""
    contract = build_intent(
        material(story({0: image(PLAID, alt=TITLE)})), image_shapes={0: PLAID_SHAPE}
    )
    reasons = [row.reason for row in contract.segmentation.excluded()]
    assert [row.code for row in reasons] == ["excluded.sponsor"]
    assert reasons[0].params["label_source"] == "first-block-banner"


def test_a_non_sponsor_picture_that_repeats_is_judged_by_the_divider_rule():
    """Q25 still owns a content repeat: nothing here is sponsor art."""
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    kept = build_intent(material(body), image_shapes={4: SQUARE, 11: SQUARE})
    assert kept.segmentation.repeats_kept[0].params["block"] == 11
    removed = build_intent(material(body), image_shapes={4: SCREENSHOT, 11: SCREENSHOT})
    rows = [row.reason for row in removed.segmentation.excluded()]
    assert [row.code for row in rows] == ["separator.divider"], "a shape repeat, not a sponsor"
    assert rows[0].params["evidence"] == "shape-repeat"


def test_the_publishers_own_divider_inside_a_paid_run_is_still_a_divider():
    """`long-read` as it really is: the paid run carries the publisher's `linebreak` asset.

    The run's copy of it is excluded by the run, so that asset's identity is sponsor evidence too.
    The name still decides: the copies outside the run are `separator.divider`, with the numbers
    and the signal, rather than "the advertiser's artwork, met again". Class 2: a record that named
    the sponsor code would state a reason that is not true
    """
    linebreak = "https://example.invalid/content/images/2024/05/floating_linebreak_600px-1.png"
    body = [
        paragraph("A MESSAGE FROM OUR SPONSOR"),
        paragraph("The paid copy mentions infrastructure, a chart and a discount code besides."),
        image(linebreak),
        paragraph("A link line follows | the paid copy | and it ends the run here."),
        *[
            paragraph(f"Paragraph {n} of the story, long enough to be a sentence of the piece.")
            for n in range(12)
        ],
    ]
    body[14] = image(linebreak)
    contract = build_intent(material(body), image_shapes={2: (600, 157), 14: (600, 157)})
    rows = exclusions_by_block(contract)
    assert rows[0].reason.code == "exclude.sponsor-copy", "the run is excluded as a run"
    assert rows[14].reason.code == "separator.divider", (
        "the source named this asset, and a name outranks where it was excluded before"
    )
    assert rows[14].reason.params["evidence"] == "name"
    assert "excluded.sponsor-repeat" not in {row.reason.code for row in rows.values()}


# 3. The record names the first exclusion ------------------------------------


def test_three_occurrences_exclude_the_second_and_third_and_name_the_first():
    body = story(
        {0: image(PLAID, alt=TITLE), 9: image(PLAID, alt=TITLE), 19: image(PLAID, alt=TITLE)}
    )
    contract = build_intent(material(body), image_shapes={0: PLAID_SHAPE})
    rows = exclusions_by_block(contract)
    assert [row.reason.code for row in rows.values()] == [
        "excluded.sponsor",
        "excluded.sponsor-repeat",
        "excluded.sponsor-repeat",
    ]
    assert [rows[block].reason.params["first_excluded_at_block"] for block in (9, 19)] == [0, 0], (
        "both name the iteration that was excluded first, not the one before it"
    )
    assert [
        row["block"] for row in drawn_blocks(surface_plan(contract)) if 0 < row["block"] < 21
    ] == [block for block in range(1, 21) if block not in (9, 19)]


def test_a_sponsor_asset_inside_a_paid_run_is_evidence_too():
    """Q26 covers anything the sponsor detection excludes, not only the head banner."""
    body = [
        paragraph("The opening run of the story, long enough to be a paragraph on the page."),
        paragraph("A MESSAGE FROM OUR SPONSOR"),
        image(PLAID),
        paragraph("The paid copy mentions infrastructure, scale and a discount code besides."),
        {"kind": "heading", "text": "What happens next"},
        *[
            paragraph(f"Paragraph {n} of the piece, long enough to be a sentence of the story.")
            for n in range(14)
        ],
    ]
    body[14] = image(PLAID)
    contract = build_intent(material(body), image_shapes={2: PLAID_SHAPE, 14: PLAID_SHAPE})
    rows = exclusions_by_block(contract)
    assert rows[1].reason.code == "exclude.sponsor-copy", "the run is the exclusion that carries it"
    assert rows[14].reason.code == "excluded.sponsor-repeat"
    assert rows[14].reason.params == {
        "identity": identity_of(PLAID),
        "block": 14,
        "first_excluded_at_block": 2,
    }
    assert 14 not in drawn_numbers(surface_plan(contract))


# 4. Accounting and coverage -------------------------------------------------


def test_the_accounting_still_balances_with_a_sponsor_repeat():
    contract = build_intent(head_banner_material(PLAID, 19), image_shapes={0: PLAID_SHAPE})
    accounting = contract.accounting
    assert accounting, "the page's accounting is recorded"
    for kind, row in accounting.items():
        assert row["printed"] + row["excluded"] == row["source"], kind
    assert not [row for row in contract.findings if row.code == "body.omitted"], (
        "class 9: the dropped strip is in the ledger with a reason, not silently gone"
    )
    ledger = emission_ledger(contract)
    assert [row.block for row in ledger.excluded] == [0, 19], (
        "one occurrence per dropped block, and the tail strip is named"
    )


def test_the_rule_changes_nothing_in_the_source():
    body = story({0: image(PLAID, alt=TITLE), 19: image(PLAID, alt=TITLE)})
    source = material(body)
    before = repr(source)
    build_intent(source, image_shapes={0: PLAID_SHAPE})
    assert repr(source) == before, "recorded at build time; the payload is immutable"


def test_the_rule_is_per_item():
    """Two items, each with its own banner: the second item's banner is excluded on its own
    evidence, and one item's sponsor identity does not reach into another."""
    first = segment(
        story({0: image(PLAID, alt="First"), 8: image(PLAID, alt="First")}),
        item_title="First",
        image_shapes={0: PLAID_SHAPE},
    )
    second = segment(
        story({0: image(PLAID, alt="Second")}), item_title="Second", image_shapes={0: PLAID_SHAPE}
    )
    assert [row.reason.code for row in first.excluded()] == [
        "excluded.sponsor",
        "excluded.sponsor-repeat",
    ]
    assert [row.reason.code for row in second.excluded()] == ["excluded.sponsor"]
