"""Splitting a story between blocks (docs/composer-design.md §8, §12).

**Written before the implementation** (TDD, TASK-DK0019).

The composer never rewrites text. When a story does not fit, it is cut into
parts *between* blocks — a paragraph, a list item, a heading — and never inside
a sentence. The split is expressed as a range of blocks, not as a string,
because the row that prints part 2 has to be able to say **which blocks it
shows**. A part that could not name its own text would be a row the renderer
cannot draw.

These tests hold the line: the head fits its capacity (title included), it is a
prefix of whole blocks, and head plus tail is the original story.
"""

from __future__ import annotations

import pytest

from app.composition.split import split_blocks
from app.composition.typography import TypeSpec, lines_of

SPEC = TypeSpec()


def _blocks(count: int, words: int = 12) -> list[str]:
    return [f"Block {i} " + " ".join(["word"] * words) + "." for i in range(count)]


def _lines(text: str, spec: TypeSpec = SPEC) -> int:
    return lines_of(text, spec)


def test_everything_fits_and_nothing_continues() -> None:
    blocks = _blocks(3)
    split = split_blocks(blocks, title=None, capacity_lines=200, spec=SPEC)
    assert split.head == tuple(blocks)
    assert split.tail == ()


def test_empty_story_splits_into_nothing() -> None:
    split = split_blocks([], title=None, capacity_lines=10, spec=SPEC)
    assert split.head == ()
    assert split.tail == ()


def test_the_head_fits_its_capacity() -> None:
    blocks = _blocks(8, words=20)
    split = split_blocks(blocks, title=None, capacity_lines=20, spec=SPEC)
    assert split.head
    assert _lines("\n".join(split.head)) <= 20


def test_the_head_is_a_prefix_of_whole_blocks() -> None:
    blocks = _blocks(8, words=20)
    split = split_blocks(blocks, title=None, capacity_lines=20, spec=SPEC)
    assert split.head == tuple(blocks[: len(split.head)])
    assert split.head + split.tail == tuple(blocks)


def test_the_next_block_would_not_have_fit() -> None:
    blocks = _blocks(8, words=20)
    split = split_blocks(blocks, title=None, capacity_lines=20, spec=SPEC)
    with_next = (*split.head, split.tail[0])
    assert _lines("\n".join(with_next)) > 20


def test_one_block_too_long_yields_no_head() -> None:
    # A single block that cannot fit is not cut mid-sentence: the story cannot
    # start here at all. Its caller decides where it goes instead.
    long_block = " ".join(["word"] * 400)
    split = split_blocks([long_block], title=None, capacity_lines=5, spec=SPEC)
    assert split.head == ()
    assert split.tail == (long_block,)


def test_the_title_is_charged_to_the_first_part() -> None:
    blocks = _blocks(6, words=20)
    without_title = split_blocks(blocks, title=None, capacity_lines=12, spec=SPEC)
    with_title = split_blocks(
        blocks, title="A headline of several words", capacity_lines=12, spec=SPEC
    )
    assert len(with_title.head) < len(without_title.head)


def test_a_narrow_column_fits_fewer_blocks() -> None:
    blocks = _blocks(10, words=30)
    wide = split_blocks(blocks, title=None, capacity_lines=20, spec=SPEC)
    narrow = split_blocks(blocks, title=None, capacity_lines=20, spec=TypeSpec(column_px=160))
    assert len(narrow.head) < len(wide.head)
    assert _lines("\n".join(narrow.head), TypeSpec(column_px=160)) <= 20


def test_no_word_is_lost_or_invented() -> None:
    blocks = _blocks(6, words=25)
    split = split_blocks(blocks, title=None, capacity_lines=14, spec=SPEC)
    rejoined = " ".join(split.head + split.tail).split()
    assert rejoined == " ".join(blocks).split()


def test_a_capacity_of_zero_is_rejected() -> None:
    with pytest.raises(ValueError):
        split_blocks(["Some text."], title=None, capacity_lines=0, spec=SPEC)


def test_an_empty_block_still_costs_a_line() -> None:
    # A blank line is a line on the page. `item_text` drops empty blocks, but a
    # split must be honest about the ones it is given.
    split = split_blocks(["First.", "", "Second."], title=None, capacity_lines=2, spec=SPEC)
    assert split.head == ("First.", "")
    assert split.tail == ("Second.",)
