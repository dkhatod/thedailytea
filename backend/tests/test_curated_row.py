"""A row holds the grid: one title box, one brief box, one foot (DK0404, plan §8.0).

The owner's make-up rules: every cell in a row shares the title box (the longest title, never
cut), a brief cuts at a sentence or clause and keeps at least two lines, the meta line is
pinned to the cell's foot (the minutes are never cut), and a row is full — an odd last item
spans the row with its picture.
"""

from __future__ import annotations

from app.curated.flow.book import cuts_for
from app.curated.flow.makeup_row import BRIEF_LINES, fit_brief, length, meta_words, row
from app.curated.styles import load_style
from tests.test_curated_editor import facts

STYLE = load_style()
CUTS = cuts_for(STYLE)
WIDTHS = STYLE.frames[0].columns_px


def _titles(item) -> list[str]:
    """The row's title parts, one string a title: they stand on the row's first line."""
    return [
        " ".join(line.text for line in part.lines)
        for part in item.parts
        if part.type == "text" and part.y_px == 0
    ]


def test_a_row_shares_one_title_box_and_one_meta_foot() -> None:
    short = facts("short", words=60).model_copy(
        update={"deck": "A brief for the short cell. It ends on a full stop."}
    )
    long = facts("long", words=300).model_copy(
        update={
            "title": "A considerably longer title that needs more lines",
            "deck": "A brief for the long cell. It has two sentences as well.",
        }
    )
    item = row(STYLE, CUTS, {"short": short, "long": long}, ["short", "long"], WIDTHS)
    written = [part for part in item.parts if part.type == "text"]
    first_line = [part for part in written if part.y_px == 0]
    assert len(first_line) == 2, "both titles start on the row's first line"
    foot = max(part.y_px for part in written)
    feet = [part for part in written if part.y_px == foot]
    assert len(feet) == 2, "every cell's foot stands on the row's foot"
    between = {part.y_px for part in written} - {0, foot}
    assert len(between) == 1, "the briefs begin on one line, under the shared title box"


def test_a_row_never_cuts_a_title() -> None:
    long = facts("long").model_copy(
        update={"title": "A title with enough words that it cannot fit on one line of a column"}
    )
    item = row(STYLE, CUTS, {"long": long}, ["long"], WIDTHS)
    printed = " ".join(_titles(item))
    assert "…" not in printed, printed
    assert printed.split() == long.title.split()


def test_a_brief_is_cut_at_a_sentence_and_keeps_two_lines() -> None:
    item = facts("brief", words=200).model_copy(
        update={
            "deck": (
                "First sentence here. Second sentence follows it. Third one is far too long "
                "to print in the room a cell gives a brief in this paper."
            )
        }
    )
    cut = fit_brief(STYLE, CUTS, item, WIDTHS[0], None, 2)
    assert cut.startswith("First sentence here."), cut
    assert cut != item.deck
    assert cut.rstrip().endswith("."), "a brief ends on a full stop, never an ellipsis"
    lines = max(
        len(part.lines)
        for part in row(STYLE, CUTS, {"brief": item}, ["brief"], WIDTHS).parts
        if part.type == "text"
    )
    assert lines >= BRIEF_LINES


def test_a_cell_names_its_outlet_and_its_minutes_never_the_author() -> None:
    item = facts("brief", creator="Ana Ruiz", outlet="Harbour Notes", minutes=4)
    assert meta_words(item) == "Harbour Notes · 4 min"
    assert length(item) == "4 min"
    bare = facts("bare", minutes=None)
    assert meta_words(bare) == "Harbour Notes", "no length, no invented number"


def test_the_odd_last_item_takes_the_whole_row() -> None:
    one = facts("one", words=120)
    item = row(STYLE, CUTS, {"one": one}, ["one"], WIDTHS, picture=True)
    widest = max(part.w_px for part in item.parts)
    assert widest >= sum(WIDTHS) - 2, "a lone cell spans the frame's columns"
