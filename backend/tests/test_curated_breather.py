"""The rest page: what it prints, and where it sits (amendment 11 §2c, Judge1 #10)."""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import ArtDirection, ArtMove, Reason
from app.curated.contracts.facts import BodyBlock
from app.curated.editor import PRESETS
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.breather import SECTION, breather, with_rest
from app.curated.flow.section_types import Section
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

FULL = PRESETS["Print"]
ON = ArtMove(
    code="breathing_page",
    on=True,
    params={"because": "text_run", "slot": "i1", "articles": 2, "words": 3800},
    reason=Reason(kind="art", code="art.breathing_page", params={}),
)


def plan_of(*sizes: int, quoted: str | None = None):
    """Two consecutive full articles the editor prints, in the order the test states."""
    pool = [
        facts(f"i{n}", words=words, minutes=max(1, words // 200)) for n, words in enumerate(sizes)
    ]
    if quoted is not None:
        block = BodyBlock(kind="quote", text=" ".join(["word"] * 20), words=20, by="Ana Ruiz")
        pool = [
            item.model_copy(update={"body": [block, *item.body]})
            if item.item_id == quoted
            else item
            for item in pool
        ]
    plan = edit(edition(*pool, preset=FULL))
    plan = plan.model_copy(
        update={
            "order": ["i1", "i2", "i0"],
            "lead": "i0",
            "art": ArtDirection(moves=[ON]),
        }
    )
    return plan, {item.item_id: item for item in pool}


STYLE = load_style("magazine")
A4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
WIDTH = A4.columns_px[0]


def rest_of(plan, by_id):
    return breather(STYLE, plan, by_id, cuts_for(STYLE), width_px=WIDTH, drawn=set())


def test_the_rest_prints_the_run_s_own_quote_when_it_has_no_still() -> None:
    plan, by_id = plan_of(900, 1900, 1900, quoted="i1")
    rest = rest_of(plan, by_id)
    assert rest is not None
    assert rest.name == SECTION
    assert len(rest.items) == 1
    assert rest.starts_page is True
    assert rest.air is True
    assert all(part.type in ("text", "rule") for part in rest.items[0].parts)


def test_a_rest_with_no_still_and_no_quote_prints_nothing() -> None:
    plan, by_id = plan_of(900, 1900, 1900)
    assert rest_of(plan, by_id) is None


def test_no_art_record_means_no_rest() -> None:
    plan, by_id = plan_of(900, 1900, 1900, quoted="i1")
    plan = plan.model_copy(update={"art": ArtDirection()})
    assert rest_of(plan, by_id) is None


def test_the_rest_sits_after_the_section_it_answers_and_closes_its_page() -> None:
    rest = Section(name=SECTION, section_id=SECTION, items=(), air=True)
    sections = [
        Section(name="cover", section_id="cover", items=()),
        Section(name="article", section_id="a", items=(), features=("i1",)),
        Section(name="article", section_id="b", items=(), features=("i2",)),
    ]
    placed = with_rest(sections, rest, "i1")
    assert [section.section_id for section in placed] == ["cover", "a", SECTION, "b"]
    # The rest is the whole of its page: the article after it opens a fresh one.
    assert placed[-1].starts_page is True


def test_a_rest_is_never_the_last_section() -> None:
    rest = Section(name=SECTION, section_id=SECTION, items=(), air=True)
    sections = [
        Section(name="cover", section_id="cover", items=()),
        Section(name="article", section_id="a", items=(), features=("i1",)),
    ]
    assert with_rest(sections, rest, "i1") == sections


def test_a_slot_no_section_answers_drops_the_rest_rather_than_guessing() -> None:
    rest = Section(name=SECTION, section_id=SECTION, items=(), air=True)
    sections = [
        Section(name="cover", section_id="cover", items=()),
        Section(name="article", section_id="a", items=(), features=("i1",)),
        Section(name="article", section_id="b", items=(), features=("i2",)),
    ]
    assert with_rest(sections, rest, "elsewhere") == sections


@pytest.mark.parametrize("slot", ["i1", "i2"])
def test_either_article_of_the_run_places_the_rest_before_the_last_section(slot: str) -> None:
    rest = Section(name=SECTION, section_id=SECTION, items=(), air=True)
    sections = [
        Section(name="cover", section_id="cover", items=()),
        Section(name="article", section_id="a", items=(), features=("i1",)),
        Section(name="article", section_id="b", items=(), features=("i2",)),
        Section(name="end", section_id="end", items=()),
    ]
    placed = with_rest(sections, rest, slot)
    assert SECTION in [section.section_id for section in placed]
    assert placed[-1].section_id == "end"
