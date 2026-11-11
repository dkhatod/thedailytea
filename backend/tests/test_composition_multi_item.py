"""DK0291 phase 1: the invariants a multi-item edition must not break.

The edition prints one item today (`long-read` holds three of four). Before the sequence can place
more, the two rules that make one-item composition safe must be pinned, because they are the ones
an edition of several stories is most likely to break:

* a **fold never merges two stories** — the page would print one story under another's head, which
  is the reason the fold is restricted to one piece in the first place;
* a page's **identity is its own piece's**, so a height measured for one page cannot be filed under
  a page that prints two.

The last test records today's behaviour — one item printed, the rest held with a reason — so the
change that prints them is visible in the suite rather than assumed.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.folding import candidate_key, earn_pages
from app.composition.intent.geometry import A4
from tests._fold_support import fit_with, folded, stated, thin

FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"


def two_stories() -> dict[int, tuple[str, str, str | None]]:
    """Page 1 holds story A's two blocks, page 2 the thin first block of story B."""
    return {
        0: ("A", "section", "Story A"),
        1: ("A", "section", "Story A"),
        2: ("B", "section", "Story B"),
    }


def test_a_fold_never_merges_two_stories():
    """The invariant: a fold across stories is refused, and the record says why."""
    earned = earn_pages(fit_with((30.0,)), owner=two_stories(), box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)], "two stories stay two pages"
    assert folded(earned) == [], "no page may merge two stories"
    record = thin(earned)[0]
    assert record.params["why"] == (
        "its piece was opened on another page: a fold moves a break mid-story"
    )
    assert record.params["page"] == 2


def test_a_merged_page_of_two_stories_is_not_the_page_either_story_printed():
    """A height filed for one page cannot verify a page that prints two: the keys differ."""
    first = stated((0, 1), head=("A", "", ""))
    second = stated((2,), head=("B", "", ""))

    merged = candidate_key(first.merged_with(second))
    assert merged != candidate_key(first), "the merge is not the page story A printed"
    assert merged != candidate_key(second), "and it is not the page story B printed"



def item(ident: str, *, blocks: int) -> dict:
    return {
        "id": f"item-{ident}",
        "title": f"Story {ident}",
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            {"kind": "paragraph", "text": f"Paragraph {n} of {ident}. " * 12} for n in range(blocks)
        ],
        "image": None,
    }


def test_today_the_edition_prints_one_item_and_holds_the_rest():
    """The baseline phase 1 changes: one item prints, the others are held with a reason.

    When the loop lands this test's assertion changes to "both print"; it is here so that change is
    visible in the suite. The loop cannot land in this round: a page's blocks are indices into the
    *lead's* body and `plan.py` resolves them there, so a second item's page would print the lead's
    blocks under its own head (measured: page headed "Story a" drawing item b's first paragraph).
    """
    material = {
        "schema": 1,
        "name": "multi",
        "blurb": "",
        "sections": [],
        "items": [item(ident, blocks=3) for ident in ("a", "b", "c")],
    }
    contract = build_intent(material)

    assert [held.reason.code for held in contract.held] == ["held.not-in-this-edition"] * 2
    assert all(held.reason.params["order"] != 0 for held in contract.held)


#: One-item plans as they printed before `Page.item` existed (baseline at 1bd07a9, in-process from
#: `harness-local/freeze`, estimate heights). A page now carries the item it belongs to; a one-item
#: edition must print byte for byte what it printed, so any change to these hashes is a regression
#: or a deliberate change to what a page says — never a refactor.
BASELINE = {
    ("long-read", "a4"): "d1563f11d1f16f06",
    ("long-read", "phone"): "2086b92dff88d382",
    ("image-heavy", "a4"): "b1454d2cdf1f14a9",
    ("image-heavy", "phone"): "cc837ae802c3e897",
    ("sparse", "a4"): "eeb7723ec1922c13",
    ("sparse", "phone"): "73fd6466de372699",
}


def test_a_one_item_plan_prints_byte_for_byte_what_it_printed():
    """The refactor's proof: `Page.item` changes what a reader resolves, not what a page says."""
    import hashlib

    for (snapshot, shape), digest in BASELINE.items():
        path = FREEZE / snapshot / "material.json"
        if not path.exists():
            pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
        frozen = json.loads(path.read_text())
        contract = build_intent({**frozen, "items": [frozen["items"][0]]}, shape=shape)
        plan = surface_plan(contract, shape=shape)
        printed = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:16]
        assert printed == digest, f"{snapshot} {shape}: the plan changed by more than the item name"
        assert {page.item for page in contract.pages} == {contract.lead.item}, (
            "every page of a one-item edition belongs to that item"
        )
