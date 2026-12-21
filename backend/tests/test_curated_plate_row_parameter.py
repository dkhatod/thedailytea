"""Two rows that earn their own proof: a plate's feather, and a picture's stated focal.

`land.sh` asks a new capability for a parameter and a second consumer. Both are fast units here, on
the composer's own `render` and `compile_effects`:

- **parameter**: state `feather_px` 0 then 24 on a plate row, nothing else — the plan's mark
  changes, so a designer moves a foot with a number;
- **second consumer**: state `picture_focal` on a *second host*'s picture (a news plate) and the
  plan carries it for the reader's `object-position`; state none and nothing is emitted, which is
  what keeps every older plan's bytes.

No engine file changes between the two halves of either test: the rows are the only difference.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from app.curated.contracts.block_language import Primitive as Row
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry, EntryTitles, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.composition_effects import compile_effects
from app.curated.flow.measure.block_layout import render
from app.curated.styles import load_style, style_document
from tests.curated_editor_fixtures import edition, facts, styled_direction

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _style_with(rows: list[Row], name: str = "probe") -> Style:
    """The shipped style plus one fixture block stating these rows: data only."""
    document = style_document("magazine")
    document["blocks"] = {
        **document["blocks"],
        name: {"needs": [], "primitives": [one.model_dump() for one in rows]},
    }
    return Style.model_validate(document)


def _compose(style: Style, name: str = "probe", width: int = 300) -> list[Primitive]:
    """The block's parts, measured and compiled exactly as the composer does it."""
    parts = render(
        style, name, BlockContext(values={}, item=_item(), picture=_item().picture), width, CUTS
    )
    return [
        compile_effects(
            part.source,  # type: ignore[arg-type]
            part,
            style=style,
            direction=_direction(style),
            frame=style.frames[0],
            entry=_entry(),
        )
        for part in parts
        if part.source is not None
    ]


def test_parameter_a_plates_feather_row_changes_its_foot() -> None:
    """One number on a plate's row (`feather_px` 0 -> 24) moves the foot's dissolve."""
    plate = lambda feather: Row(  # noqa: E731 - one row, stated twice
        type="picture",
        source="picture",
        effects=("scrim",),
        feather_px=feather,
        min_px=300,
        max_px=300,
    )
    hard = _compose(_style_with([plate(0)]))[0]
    soft = _compose(_style_with([plate(24)]))[0]
    assert hard.form is not None and soft.form is not None
    assert hard.form.feather_px == 0, "a plate states no feather: the art runs to the edge"
    assert soft.form.feather_px == 24, "the row states the dissolve, and the plan carries it"
    assert hard.model_dump() != soft.model_dump(), "the page's drawing changed with one number"


def test_second_consumer_picture_focal_moves_a_second_hosts_window() -> None:
    """A news plate states `picture_focal`: its crop window moves, with data only.

    The second host is a news item (a different source and kind from the Watching fixture); the
    row is the same field. Stated, the plan carries the focal for the reader's `object-position`;
    absent, the plan states nothing, which is what keeps every older plan's bytes.
    """
    news = _news_item()
    row = Row(type="picture", source="picture", min_px=300, max_px=300)
    centred = _compose_news(_style_with([row]), news)[0]
    off_centre = _compose_news(
        _style_with(
            [
                Row(
                    type="picture",
                    source="picture",
                    min_px=300,
                    max_px=300,
                    picture_focal=(0.18, 0.32),
                )
            ]
        ),
        news,
    )[0]
    assert centred.picture_focal is None, "absent: nothing is emitted, the crop stays centred"
    assert off_centre.picture_focal == (0.18, 0.32), "stated: the window moves"
    assert off_centre.model_dump() != centred.model_dump()


def _compose_news(style: Style, item: ItemFacts) -> list[Primitive]:
    """The same composer call, on the second host's own facts."""
    parts = render(
        style, "probe", BlockContext(values={}, item=item, picture=item.picture), 300, CUTS
    )
    direction = _direction(style, item=item, desk="news")
    return [
        compile_effects(
            part.source,  # type: ignore[arg-type]
            part,
            style=style,
            direction=direction,
            frame=style.frames[0],
            entry=None,
        )
        for part in parts
        if part.source is not None
    ]


def _entry() -> Entry:
    return Entry(
        entry_id="anilist:195516:09",
        series="The Apothecary Diaries Season 3",
        series_id="anilist:195516",
        episode=9,
        airs_at=datetime(2026, 11, 27, 9, 0, tzinfo=UTC),
        titles=EntryTitles(),
    )


def _item() -> ItemFacts:
    item = facts("i1", kind="video", title="Watching · Anime", minutes=10, picture=True)
    return item.model_copy(
        update={"shape": "programme", "entries": (_entry(),), "lead_colour": "#e4a128"}
    )


def _news_item() -> ItemFacts:
    item = facts("n1", kind="article", title="A news story", minutes=4, picture=True)
    return item.model_copy(update={"shape": "story", "entries": ()})


def _direction(style: Style, item: ItemFacts | None = None, desk: str = "anime") -> FormDirection:
    """The route direction the probe's own material earns (the Anime desk holds the shows)."""
    chosen = item if item is not None else _item()
    by_id = {chosen.item_id: chosen}
    plan = make_plan(
        edition(chosen, source_desks={"src1": desk}, day=date(2026, 11, 28)),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    art = styled_direction(plan, by_id, style)
    assert art.forms
    return art.forms[0]
