"""Red tests for keyed numbers on every reader surface (TASK-DK0449).

An unkeyed minute token is itself a refusal (ADR amendment 10 §1, ruling 5): the critic
reports `number_unkeyed` on the page that prints it. These tests prove that rule on each of
the five surfaces a reader meets a number on, and prove that a number built at the source
keeps the value it prints, in `Keyed` and in the story head's byline.

All material is synthetic; no corpus text is used.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.critic.rules.printed_ledger import number_disagrees
from app.curated.critic.rules.rule_finding import Context
from app.curated.flow import cuts_for
from app.curated.flow.block_parts import fill
from app.curated.flow.exhibit import FRAMES, Exhibit, story_head
from app.curated.flow.keyed import Keyed, joined, keyed
from app.curated.styles import load_style
from tests.curated_critic_fixture import page as page_of
from tests.curated_critic_fixture import plan_of, text
from tests.curated_editor_fixtures import edition, facts, make_plan
from tests.curated_picture_fixtures import stated_picture

ITEM = facts("keyed-i1", minutes=12, words=714, source="keyed-src", outlet="Keyed Notes")
SHORT = facts("keyed-i2", minutes=2, words=120, source="keyed-src", outlet="Keyed Notes")
STYLE = load_style()


def _ledger() -> Ledger:
    """One small edition's built ledger: the authority every printed number answers to."""
    ledger = make_plan(edition(ITEM, SHORT, source_desks={"keyed-src": "news"})).ledger
    assert ledger is not None
    return ledger


#: The five surfaces a reader meets a printed minute on: its page role and its group.
SURFACES = {
    "cover": ("cover", None),
    "contents": ("contents", None),
    "desk head": ("body", "desk:news"),
    "piece credit": ("body", "body:0"),
    "end page": ("back-cover", "numbers"),
}


def _one_page_plan(surface: str, numbers: list[LedgerNumber] | None = None) -> PagePlan:
    """A one-page plan on one surface, printing `12 min read` with the numbers it is given."""
    role, group = SURFACES[surface]
    primitive = text(
        0,
        0,
        306,
        role="credit",
        words="12 min read",
        item_id=None,
        group_id=group,
        numbers=numbers or [],
    )
    return plan_of([page_of(1, [primitive], role=role)]).model_copy(update={"ledger": _ledger()})


@pytest.mark.parametrize("surface", SURFACES)
def test_an_unkeyed_number_is_refused_on_every_surface(surface: str) -> None:
    """A minute token with no ledger key is a refusal where the reader reads it."""
    rows = number_disagrees(Context.of(_one_page_plan(surface), _ledger_editorial(), {}, STYLE))
    assert [row.code for row in rows] == ["number_unkeyed"], surface
    assert rows[0].params == {"printed": 12.0}
    assert rows[0].page == 1


@pytest.mark.parametrize("surface", SURFACES)
def test_the_same_number_passes_when_it_carries_its_key(surface: str) -> None:
    """The falsifier's control: the one thing that changed is the key."""
    ledger = _ledger()
    keyed_plan = _one_page_plan(surface, [ledger.number("item.keyed-i1.source")])
    assert number_disagrees(Context.of(keyed_plan, _ledger_editorial(), {}, STYLE)) == []


def _ledger_editorial():
    """The editorial plan the surfaces' ledger was built from."""
    return make_plan(edition(ITEM, SHORT, source_desks={"keyed-src": "news"}))


def test_a_keyed_value_carries_the_value_its_words_print() -> None:
    """`Keyed` moves one ledger value into the words and into the part's numbers."""
    number = LedgerNumber(
        key="item.keyed-i1.source", value=12.0, unit="minutes", sitting_minutes=60
    )
    length = keyed(number, f"{number.value:g} min read")
    assert isinstance(length, Keyed)
    assert str(length) == "12 min read"

    buffer: list[LedgerNumber] = []
    values = {"item.creator": "A Creator", "item.length": length}
    words = fill("{item.creator}  {item.length}", values, numbers=buffer)
    assert words == "A Creator 12 min read"
    assert buffer == [number]
    assert f"{buffer[0].value:g} min" in words

    both = joined([keyed(number, "12 min read"), keyed(number, "1 min")])
    assert str(both) == "12 min read · 1 min"
    assert both.numbers == (number, number)


def test_the_story_heads_byline_carries_its_ledger_key() -> None:
    """The head prints the item's stated length, so the byline and the register carry its key.

    The head is written by `pour.head_primitives`, which names no item: a byline number
    without its key could not be matched to one later, and the critic refuses it.
    """
    ledger = _ledger()
    exhibit = Exhibit(
        "story",
        (ITEM.item_id,) * FRAMES,
        tuple(
            stated_picture(
                url=f"https://example.test/keyed-{index}.jpg",
                kind="photograph",
                capacity=PictureCapacity(aspect_label="3:2"),
            )
            for index in range(FRAMES)
        ),
    )
    frame = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
    parts = story_head(
        STYLE,
        cuts_for(STYLE),
        ITEM,
        exhibit,
        block_name="article-head",
        width_px=frame.content_px,
        gutter_px=frame.gutter_px,
        scale=0.0,
        type_scale=None,
        mode="article",
        ledger=ledger,
    )
    minutes = [
        part
        for part in parts
        if part.type == "text" and any("min read" in line.text for line in part.lines)
    ]
    # The byline is the one place the head prices minutes: 9820078f retired the keyed
    # register under the plate (the headline already stands there, and the pictures keep
    # their own names), so this reads the surface the paper still prints.
    assert minutes, [part.lines[0].text for part in parts if part.lines]
    for part in minutes:
        text = " ".join(line.text for line in part.lines)
        assert part.numbers, text
        for number in part.numbers:
            assert number.key == "item.keyed-i1.source"
            assert number.value == 12
            assert f"{number.value:g} min" in text
        # A source that states no display name credits its creator, and the paper prints
        # that name once: `Ana Ruiz · Ana Ruiz 12 min read` is no byline.
        assert text.count(ITEM.creator.name) == 1, text
