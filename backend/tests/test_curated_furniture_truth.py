"""The paper's furniture tells the truth (ADR-0088 amendment 10 §1, §8; TASK-DK0454).

Every count and every minute a furniture page prints reads the edition's ledger and carries
its key, so the critic can compare the words with the number. The contents numbers only the
desks that print; a desk with no sitting minutes prints no minutes row; a desk that spent more
than its share says so and does not claim a transfer; the contents' day count and the cover's
statement are keyed; a singular count reads "1 item"; the folio names the page's section, the
cover prints the day's own movement word or nothing, and the phone's folio does not wrap the
paper's name.

These tests read the composed page plan, not the model that was supposed to produce it.
"""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import LedgerNumber
from app.curated.flow import cuts_for
from app.curated.flow.furniture.contents import contents_pages
from app.curated.flow.furniture.desk_contents import ROOM_WHY, why
from app.curated.flow.furniture.head import folio
from app.curated.flow.furniture.page_build import render
from app.curated.flow.furniture.page_words import count, edition_words, sitting_words
from app.curated.flow.keyed import Keyed
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)

#: A count a furniture page prints: a number and the noun it counts.
COUNT = re.compile(
    r"(?<![\d.])(\d+)\s+(stories|story|items?|features?|briefs?|desks?|videos?)\b", re.I
)
MINUTE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*min\b", re.I)


def _pool():
    return [
        facts("lead", minutes=12, source="src1"),
        facts("brief", minutes=3, source="src1"),
        facts("watch", kind="video", minutes=20, source="src2"),
        facts("long", minutes=30, source="src3"),
    ]


def _plan():
    return edit(
        replace(
            edition(
                *_pool(),
                source_desks={"src1": "news", "src2": "watching", "src3": "long_reads"},
                # Long reads is opt-in (ruling D131): this is the two-reading-desk day.
                desk_rooms={"long_reads": "usual"},
            )
        )
    )


def _frame(frame_id: str = "a4"):
    return next(one for one in STYLE.frames if one.frame_id == frame_id)


def _pages(plan=None, frame_id: str = "a4"):
    chosen = plan or _plan()
    by_id = {item.item_id: item for item in _pool()}
    return contents_pages(STYLE, chosen, by_id, CUTS, _frame(frame_id), refs={})


def _text(row) -> str:
    return " ".join(line.text for line in row.lines)


def _furniture_numbers(pages):
    """(text, numbers) for every furniture text on the pages: not an item's own title."""
    for page in pages:
        for primitive in page.primitives:
            if primitive.type != "text" or primitive.item_id is not None:
                continue
            yield page, primitive, _text(primitive)


def test_the_contents_numbers_only_the_desks_that_print() -> None:
    """ADR §8: the contents number only the desks that print — 1, 2, 3, not 1, 3, 5."""
    plan = _plan()
    printed = [desk for desk in plan.desks if desk.empty is None]
    assert len(printed) >= 2, "the fixture day prints several desks"
    assert any(desk.empty is not None for desk in plan.desks), "and leaves one quiet"
    pages = _pages(plan)
    rows = [
        primitive
        for page in pages
        for primitive in page.primitives
        if primitive.group_id == "contents:list"
        and primitive.role == "label"
        and primitive.x_px == _frame().margin_left_px
        and _text(primitive).isdigit()
    ]
    assert [int(_text(row)) for row in rows] == list(range(1, len(printed) + 1)), rows


def test_a_desk_with_no_sitting_minutes_prints_no_minutes_row() -> None:
    """A watch grid spends page room, not sitting minutes: the line is absent, not "none"."""
    texts = [text for _page, _primitive, text in _furniture_numbers(_pages())]
    assert not any("no sitting minutes" in text for text in texts), texts


def test_a_desk_over_its_share_says_so_and_claims_no_transfer() -> None:
    """The pooled reason states the extra minutes; it never invents a desk that gave them."""
    reason = Reason(kind="room", code="pooled", params={"minutes": 6})
    words = ROOM_WHY["pooled"]
    # Cover3 (24 Nov): decision 36 forbids a planned-share number in reader English.
    # The room's extra minutes still carry their structured reason and ledger key
    # (asserted below); the sentence now says only what the reader can see.
    assert "pooled from other desks" not in words
    assert "{minutes}" not in words
    assert "busy day" in words
    desk = _plan().desks[0]
    ledger = _plan().ledger
    assert ledger is not None
    LedgerNumber(key=f"desk.{desk.desk_id}.pooled", value=6, unit="minutes", sitting_minutes=60)
    planned = desk.model_copy(update={"reasons": [reason]})
    said = why(STYLE, planned, ledger)
    assert said.numbers, "the printed extra minutes carry their key"
    # Cover3 (24 Nov): decision 26 gives the printed desk minutes ONE owner,
    # `desk.<id>.read`; the pooled reason names the cause, not a second number.
    assert said.numbers[0].key == f"desk.{desk.desk_id}.read"


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_every_printed_furniture_count_carries_its_ledger_key(frame_id: str) -> None:
    """The invariant: a count with no keyed items number is a refusal waiting to happen."""
    missing: list[tuple[int, str]] = []
    for page, primitive, text in _furniture_numbers(_pages(frame_id=frame_id)):
        keyed = {f"{number.value:g}" for number in primitive.numbers if number.unit == "items"}
        for match in COUNT.finditer(text):
            if match.group(1) not in keyed:
                missing.append((page.n, text))
    assert not missing, missing


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_every_printed_furniture_minute_carries_its_ledger_key(frame_id: str) -> None:
    missing: list[tuple[int, str]] = []
    for page, primitive, text in _furniture_numbers(_pages(frame_id=frame_id)):
        keyed = {f"{number.value:g}" for number in primitive.numbers if number.unit == "minutes"}
        for match in MINUTE.finditer(text):
            if match.group(1) not in keyed:
                missing.append((page.n, text))
    assert not missing, missing


def test_the_contents_states_its_desks_and_minutes_with_their_keys() -> None:
    """`3 desks · 32 min to read` carries `edition.desks` and `edition.read`."""
    shapes = [
        primitive
        for page, primitive, text in _furniture_numbers(_pages())
        if "In this edition" in text and "desk" in text
    ]
    assert shapes, "the desk paper states the day's shape in its head"
    keys = {number.key for number in shapes[0].numbers}
    assert "edition.desks" in keys, keys
    assert "edition.read" in keys, keys


def test_a_singular_count_reads_one_item() -> None:
    """Counts agree in number (ADR §8): `1 feature`, `1 item`, never `1 features/items`."""
    plan = _plan()
    one = plan.model_copy(
        update={"counts": plan.counts.model_copy(update={"features": 1, "rundown": 1})}
    )
    words = edition_words(STYLE, one)
    assert "1 feature" in str(words["edition.statement"]), words["edition.statement"]
    assert "1 item" in str(words["edition.statement"]), words["edition.statement"]
    assert str(words["rundown.more"]) == "1 more item", words["rundown.more"]
    assert count(STYLE, 1) == "1 item", count(STYLE, 1)
    assert not re.search(
        r"(?<![\d.])1\s+(items|features|stories|briefs|desks)\b",
        " ".join(str(value) for value in words.values()),
    )


def _folio_texts(frame_id: str, *, cover: bool, section: str) -> list[str]:
    frame = _frame(frame_id)
    plan = _plan()
    primitives = folio(STYLE, plan, frame, 3, cuts=CUTS, cover=cover, section=section)
    return [_text(primitive) for primitive in primitives if primitive.lines]


def test_the_folio_names_the_section_and_the_cover_prints_only_the_day_s_own_word() -> None:
    """ADR §8 / D132: a page prints its section; the cover prints the day's movement, or nothing.

    A preset is the reader's setting, so its name is not the day's label: the plan states a
    movement word or states none, and an empty one leaves the cover's folio with the paper's
    name and the number only.
    """
    page = [text.upper() for text in _folio_texts("a4", cover=False, section="Long reads")]
    assert "LONG READS" in page, page
    assert plan_label().upper() not in page, page

    quiet = [text.upper() for text in _folio_texts("a4", cover=True, section="")]
    assert quiet == ["THE DAILY TEA", "3"], quiet

    frame = _frame("a4")
    stated = _plan().model_copy(update={"label": "The quiet week"})
    primitives = folio(STYLE, stated, frame, 3, cuts=CUTS, cover=True, section="")
    texts = [text.upper() for text in (_text(one) for one in primitives) if text]
    assert "THE QUIET WEEK" in texts, texts


def plan_label() -> str:
    return _plan().label


def test_the_internal_cover_shape_never_prints_in_the_folio() -> None:
    texts = _folio_texts("a4", cover=True, section="") + _folio_texts(
        "a4", cover=False, section="Long reads"
    )
    assert not any("COVER ·" in text.upper() for text in texts), texts


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_the_folio_prints_the_paper_s_name_on_one_line(frame_id: str) -> None:
    """The phone folio's name wrapped at 85 px and printed 'THE DAILY / TEA' (r11 shots)."""
    frame = _frame(frame_id)
    plan = _plan()
    primitives = folio(STYLE, plan, frame, 3, cuts=CUTS, cover=False, section="Long reads")
    names = [one for one in primitives if one.lines and "DAILY" in _text(one).upper()]
    assert names, [_text(one) for one in primitives]
    assert len(names[0].lines) == 1, _text(names[0])


def _with_numbers(plan, values: dict[str, float]):
    """One plan whose ledger states the given values; every other field stays put."""
    ledger = plan.ledger
    assert ledger is not None
    replaced = {}
    for key, value in values.items():
        old = ledger.numbers.get(key)
        unit = old.unit if old else ("items" if key == "edition.items" else "minutes")
        replaced[key] = LedgerNumber(
            key=key,
            value=value,
            unit=unit,  # type: ignore[arg-type]
            sitting_minutes=old.sitting_minutes if old else 60,
            item_ids=old.item_ids if old else (),
        )
    return plan.model_copy(
        update={"ledger": ledger.model_copy(update={"numbers": {**ledger.numbers, **replaced}})}
    )


def test_a_day_with_no_reading_minutes_makes_no_masthead_claim() -> None:
    """A watch day is not an empty day; the masthead must not say 'No minutes' (Judge1 a)."""
    plan = _with_numbers(_plan(), {"edition.read": 0, "edition.watch": 6})
    assert str(sitting_words(plan)) == "", sitting_words(plan)


def test_the_masthead_spells_the_same_minutes_the_footer_prints() -> None:
    """One number, one precision: 11.75 is 'eleven and three-quarters' in both places."""
    plan = _with_numbers(_plan(), {"edition.read": 11.75})
    said = sitting_words(plan)
    assert str(said) == "Eleven and three-quarters minutes for Dhruv", said
    assert isinstance(said, Keyed)
    assert any(number.key == "edition.read" and number.value == 11.75 for number in said.numbers)
    footer = str(edition_words(STYLE, plan)["edition.minutes"])
    assert footer.startswith("11¾ min to read"), footer


def test_a_whole_masthead_minute_stays_spelled() -> None:
    """ADR §6d keeps its spelled whole-minute form when the ledger has no fraction."""
    plan = _with_numbers(_plan(), {"edition.read": 30})
    assert str(sitting_words(plan)) == "Thirty minutes for Dhruv"


def _cover_items_parts(plan) -> list:
    """The cover block that states the edition's count, rendered (96b835c2, 30 Nov 2026).

    The rundown front's `cover-rundown-more` line states the page its rows continue on; the
    count itself moved to the briefing front's meta line, so the test reads the block that
    prints the number rather than a sentence the style no longer states.
    """
    words = edition_words(STYLE, plan)
    return [
        part
        for part in render(
            STYLE, "cover:briefing", {**words, "contents.page": "2"}, _frame().content_px, CUTS
        )
        if part.lines
    ]


def _cover_items_line(plan) -> str:
    """The cover's own count line, as the reader meets it."""
    return " / ".join(_text(part) for part in _cover_items_parts(plan))


def test_the_cover_count_reads_the_ledger_not_the_planned_pool() -> None:
    """Judge1 b: the pool said 1, the ledger said 12; only the keyed figure may print."""
    plan = _with_numbers(_plan(), {"edition.items": 12})
    words = edition_words(STYLE, plan)
    assert str(words["edition.items"]) == "12 items", words["edition.items"]
    assert isinstance(words["edition.items"], Keyed)
    assert any(number.key == "edition.items" for number in words["edition.items"].numbers)
    parts = _cover_items_parts(plan)
    assert "12 items" in _cover_items_line(plan)
    assert any(number.key == "edition.items" for part in parts for number in part.numbers), [
        [number.key for number in part.numbers] for part in parts
    ]


def test_a_single_edition_item_reads_one_item_on_the_cover() -> None:
    """ADR §8: the noun agrees with the ledger value, even in the cover's own sentence."""
    plan = _with_numbers(_plan(), {"edition.items": 1})
    line = _cover_items_line(plan)
    assert "1 item" in line, line
    assert "1 items" not in line, line
