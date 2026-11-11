"""A story too long to print still reaches the reader, as one brief (`TASK-DK0297`).

The owner's ruling: *"if a story is that long and will never be shown otherwise, it can be shown in
a brief to showcase it - and can be clicked and opened in the reader."* Before this, an edition that
could not fit the day's biggest story held it with a reason and printed nothing: the reader never
learned it existed.

Five falsifiers, and the one that keeps the feature honest is the first: every word a brief carries
is a word the source already stated.
"""

from __future__ import annotations

import html

from app.composition.intent import build_intent, surface_plan, voice
from app.composition.intent.briefs import LENGTH_HELD, held_briefs, held_rows
from app.composition.intent.contract import Held

#: The sentence the enormous story repeats: enough material to spend the edition's whole budget.
SENTENCE = "A sentence of the enormous story, and it keeps going for a while after that."


def _item(item_id: str, title: str, paragraphs: int) -> dict[str, object]:
    """One item as the frozen material states one: its own title, deck, link and body."""
    return {
        "id": item_id,
        "title": title,
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": f"The deck of {title}.",
        "kind": "article",
        "url": f"https://example.invalid/{item_id}",
        "body": [{"kind": "paragraph", "text": f"{n}: " + SENTENCE * 2} for n in range(paragraphs)],
        "image": None,
    }


def _held_witness():
    """The condition the brief exists for, created rather than hoped for.

    `long-read` used to hold stories for length by the accident of its size: at the drawn 15px
    body the edition prints them, and a premise that depended on the paper being short enough is
    not a witness. This material states the shape: one item needs 31 pages of the 16 the edition
    has, so it is held whole with a reason and the reader gets a brief with its own words
    (TASK-DK0297, TASK-DK0326).

    `item-lead` exists because the paper has to **print** something for the head and ledger tests to
    observe: the sequence plans one content page per sheet and spends one on the close, so a day of
    two stories leaves one of them placed on no page (`TASK-DK0347`). It is named third and the day
    leaves it out, which is the record those tests read.
    """
    material = {
        "schema": 1,
        "name": "held-witness",
        "blurb": "",
        "sections": [],
        "items": [
            _item("item-huge", "The enormous story", 420),
            _item("item-ordinary", "An ordinary story", 3),
            _item("item-lead", "The story the day leaves out", 20),
        ],
    }
    schedule = voice.plan_shapes(material, ("a4",))["a4"]
    contract = build_intent(material, shape="a4", sequence=schedule)
    return material, contract, surface_plan(contract, shape="a4")


def _briefs_of(plan) -> dict[str, dict]:
    return {brief["item"]: brief for page in plan["pages"] for brief in page.get("briefs", [])}


def _items(frozen) -> dict[str, dict]:
    return {row["id"]: row for row in frozen["items"]}


# --- 1. exactly one brief, its own title and the source's own words ---------------------------


def test_a_story_held_for_length_is_one_brief_with_its_own_words() -> None:
    built = _held_witness()
    frozen, contract, plan = built
    items = _items(frozen)
    held = [row for row in contract.held if row.reason.code in LENGTH_HELD]
    assert held, "the premise: this snapshot holds stories for length"

    briefs = _briefs_of(plan)
    assert sorted(briefs) == sorted(row.item for row in held), "one brief per held-for-length story"
    for row in held:
        brief = briefs[row.item]
        item = items[row.item]
        assert brief["title"] == item["title"], "the source's own title"
        # Verbatim: the only transformation is the feed's HTML-entity decoding.
        assert brief["summary"] == html.unescape(item["deck"]).strip()
        assert brief["summary"] in html.unescape(item["deck"]), "a substring of the source"


def test_a_story_the_source_does_not_summarise_says_so() -> None:
    held = [Held(item="item-x", title="A story", reason=_length_reason())]
    material = {"items": [{"id": "item-x", "title": "A story", "url": "https://example.invalid/x"}]}
    (brief,) = held_briefs(held, material)
    assert brief["summary"] is None and brief["summary_absent"] is True
    assert brief["url"] == "https://example.invalid/x", "the door still opens"


# --- 2. the link is the item's own, and the plan states it -----------------------------------


def test_the_brief_carries_the_items_own_link() -> None:
    built = _held_witness()
    frozen, _contract, plan = built
    items = _items(frozen)
    for item, brief in _briefs_of(plan).items():
        assert brief["url"] == items[item]["url"], "the item's own URL, nothing invented"
        assert brief["url"].startswith("https://")


# --- 3. printing a brief is not printing the story -------------------------------------------


def test_the_held_record_is_unchanged_by_its_brief() -> None:
    built = _held_witness()
    _frozen, contract, plan = built
    stated = {row["item"]: row for row in plan["held"]}
    for row in contract.held:
        assert stated[row.item]["reason"] == row.reason.as_dict(), "the hold stands"
    # The story the brief is for is the one held for length; a story the day placed on no page is
    # held beside it, with the code that says so (`TASK-DK0347`).
    for row in contract.held:
        assert row.reason.code in LENGTH_HELD | {"held.not-in-this-edition"}
    assert [row.item for row in contract.held if row.reason.code in LENGTH_HELD] == ["item-huge"]
    # And no page prints the item: a brief is a door, not a print. The held story's title appears
    # nowhere in a page's own furniture, and the block count the ledger states is the pages'.
    heads = [
        (region.get("blocks") or {}).get("title")
        for page in plan["pages"]
        for region in page.get("regions", ())
    ]
    assert any(heads), "the premise: pages state heads"
    for item, brief in _briefs_of(plan).items():
        assert brief["title"] not in heads, f"{item} is briefed and also printed as a page"


# --- 4. the close page still says what it says, and a head still names its piece -------------


def test_the_close_page_keeps_its_ledger_and_its_counts() -> None:
    built = _held_witness()
    _frozen, contract, plan = built
    close = next(page for page in plan["pages"] if page["role"] == "close")
    assert close["list"] == held_rows(contract.held), "the ledger line per held story"
    assert close["counts"]["held"] == len(contract.held)
    # A brief is for the story **held for length**: a story the day placed on no page was never on
    # the paper, so there is nothing to showcase (`briefs.held_briefs`, TASK-DK0297).
    assert [brief["item"] for brief in close["briefs"]] == [
        row.item for row in contract.held if row.reason.code in LENGTH_HELD
    ]


def test_a_page_head_still_names_the_piece_it_opens() -> None:
    built = _held_witness()
    _frozen, contract, plan = built
    opening = [
        page
        for page, source in zip(plan["pages"], contract.pages, strict=False)
        if source.opens and page.get("regions")
    ]
    assert opening, "the premise: some page opens a piece"
    for page in opening:
        title = page["regions"][0]["blocks"]["title"]
        assert title, f"page {page['number']} opens a piece and states no head"


# --- The cost: no new page, and the close page still fits -----------------------------------


def test_the_briefs_cost_no_page() -> None:
    built = _held_witness()
    _frozen, contract, plan = built
    assert len(plan["pages"]) == len(contract.pages), "a brief is a row, not a page"
    close = next(page for page in plan["pages"] if page["role"] == "close")
    assert len(close["briefs"]) == len(
        [row for row in contract.held if row.reason.code in LENGTH_HELD]
    )


def _length_reason():
    """The reason a story held for length carries, as the contract states it."""
    from app.composition.intent.contract import Reason

    return Reason(kind="held", code="held.needs-block", params={"pages": 11, "budget": 16})
