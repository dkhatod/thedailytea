"""A story's opening is its own opening (TASK-DK0314).

The reviewer's page 1: *"the material given that prominent position is publisher promotion, not
the story promised by the headline."* `long-read` opened with the story's first paragraph and then
handed the rest of the front to three "… is here." guide lines and a subscriber pitch, all before
the story's first section mark.

The rule is a **position** rule, and that is what these tests pin: the block's shape must be a
promotion *and* it must sit between the story's opening and its first section. Neither fact alone
excludes anything, and a sentence with a link inside it is still a sentence.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, check_contract, furniture, surface_plan
from app.composition.intent.contract import Contract, reconciled
from app.composition.intent.trailer import promo_evidence

ROOT = Path(__file__).resolve().parents[2]
FREEZE = ROOT / "harness-local" / "freeze"
SENTENCE = "A sentence of the story that the reader meets in the order it was written. "


def paragraph(text: str) -> dict[str, str]:
    return {"kind": "paragraph", "text": text}


def payload(body: list[dict[str, str]], *, title: str = "A story") -> dict:
    return {
        "schema": 1,
        "name": "promos",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": title,
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/promos",
                "body": body,
                "image": None,
            }
        ],
    }


def frozen(snapshot: str) -> dict:
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
    return json.loads(path.read_text())


def promos(contract, item: str = "item-00") -> list:
    return [
        row
        for row in contract.exclusions
        if row.reason.code == "excluded.promo-run" and row.item == item
    ]


def printed(contract, item: str = "item-00") -> set[int]:
    """The blocks one story prints. A block index is only meaningful inside its own body."""
    return {block for page in contract.pages if page.item == item for block in page.blocks}


def excluded(contract, item: str = "item-00") -> set[int]:
    return {index for row in contract.exclusions if row.item == item for index in row.blocks}


def planned() -> tuple[dict, Contract]:
    """The reviewer's edition: `long-read`, A4, planned the way the paper plans it."""
    from app.composition.intent.voice import plan_shapes

    material = frozen("long-read")
    sequence = plan_shapes(material, ("a4",))["a4"]
    return material, build_intent(material, shape="a4", sequence=sequence)


def test_the_front_opens_with_the_story_not_the_publishers_promos():
    """Falsifier 1, on the reviewer's page: the opening, then the story's own text.

    `long-read`'s front held blocks 0-4 and ended at 37% of its room. Blocks 1-4 are the three
    guide lines and the subscriber pitch; they sit before the first section mark, which is the
    story's own evidence of where it starts.
    """
    _, contract = planned()
    front = contract.pages[0]
    assert front.role == "front"

    # The story's opening prints, and none of the promotional run does.
    assert 0 in front.blocks, "the story's own opening is still the front's first block"
    assert not {1, 2, 3, 4} & printed(contract), "the promo run prints nowhere"
    (run,) = promos(contract)
    assert run.item == "item-00" and run.blocks == (1, 2, 3, 4), run.blocks

    # The position is the evidence, and it is stated.
    assert run.reason.params["position"] == "before-first-section"
    assert run.reason.params["run"] == [1, 5]
    # And the page is fuller for it: the room the promos were taking goes to the story.
    room = furniture.room(contract.box, 1)
    assert front.used_px / room >= 0.9, f"{front.used_px:.1f} of {room:.1f}"


def test_every_block_of_the_run_is_still_accounted():
    """Falsifier 2: holding is not deleting. The ledger closes with no omitted block."""
    material, contract = planned()
    assert check_contract(contract, material) == []
    assert reconciled(contract, plan=surface_plan(contract, shape="a4")) == []
    assert {1, 2, 3, 4} <= excluded(contract), "every block of the run is named by a record"


def test_an_in_line_link_inside_a_sentence_is_a_sentence():
    """Falsifier 3: a link inside a paragraph does not make it a promotion.

    The shape never looks inside a sentence: `promo_evidence` requires the *whole block* to be the
    idiom, so a paragraph that mentions the guide mid-sentence prints where the writer put it.
    """
    body = [
        paragraph(SENTENCE * 3),
        paragraph(
            "Our interviews with the people who make the city work are in this issue, and the "
            "guide to the archives is linked in the middle of this sentence, not at its end. "
            + SENTENCE
        ),
        {"kind": "heading", "text": "1 — Sacred margins"},
        paragraph(SENTENCE * 4),
        paragraph(SENTENCE * 4),
    ]
    assert not promo_evidence(body[1]["text"]), "a sentence is not a promotion"
    contract = build_intent(payload(body))
    assert 1 in printed(contract), "the sentence prints"
    assert not promos(contract), "nothing was held for its position"


def test_a_promotion_after_the_first_section_prints_where_the_writer_put_it():
    """The rule reads a position, not a word: inside a section it is the writer's sentence."""
    body = [
        paragraph(SENTENCE * 3),
        {"kind": "heading", "text": "1 — Sacred margins"},
        paragraph(SENTENCE * 4),
        paragraph("Our guide to the best natural-fiber activewear is here."),
        paragraph(SENTENCE * 4),
    ]
    assert promo_evidence(body[3]["text"])
    contract = build_intent(payload(body))
    assert 3 in printed(contract), "a promotion inside a section is the section's own material"
    assert not promos(contract)


def test_a_story_that_opens_on_a_pointer_is_not_emptied():
    """Falsifier 5: the opening block is never claimed, whatever its shape.

    A story may open with a pointer to its own guide. Emptying the page to keep a promotion out
    would be the same error pointing the other way, so the first block is the story's by position.
    """
    body = [
        paragraph("Our guide to the best natural-fiber activewear is here."),
        {"kind": "heading", "text": "1 — Sacred margins"},
        paragraph(SENTENCE * 4),
        paragraph(SENTENCE * 4),
    ]
    contract = build_intent(payload(body))
    assert 0 in printed(contract), "the story's first block prints"
    assert not promos(contract), "the opening is not a promotional run"
