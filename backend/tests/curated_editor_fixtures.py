"""The facts and the edition a curated-editor test is handed, at the size it needs.

One factory per shape, so a test names a rule rather than a payload. Five test modules
import these, which is why they live here and not inside one of them
(`test_curated_editor.py` re-exports the names it already imported for its own tests).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan, Preset
from app.curated.contracts.facts import (
    BodyBlock,
    Creator,
    ItemFacts,
    Length,
    LengthUnit,
    Picture,
    When,
)
from app.curated.editor import DEFAULT_PRESET, PRESETS, Edition, History
from app.curated.editor import make_plan as _make_plan

DAY = date(2026, 11, 15)
WHEN = datetime(2026, 11, 15, 7, 0, tzinfo=UTC)

#: Fixture summaries that survive the deck rule (M2, 30 Nov 2026: a standfirst is twelve
#: words or more, and says what neither the title nor the copy's opening says).
STANDFIRST = "The crew adds a second sailing and keeps every ticket at the winter price."
VIDEO_STANDFIRST = "The shop grinds a plane iron flat and hones its edge by hand, start to finish."


def house_bids():
    """The house style's priced terms: what the paper pays for each measured capability.

    A test that scores an item asks the style what a bid is worth, the same way the
    editor does; no test keeps its own price table.
    """
    from app.curated.styles import load_style

    return load_style().bid_terms.priced()


def unit_for(kind: str) -> LengthUnit:
    """How the time for this kind is spent, so a length is measured in the right unit."""
    if kind == "video":
        return "watch"
    if kind in ("album", "track", "podcast"):
        return "listen"
    return "read"


def legacy_picture(**values: Any) -> Picture:
    """A picture stated with pre-facts flat keys, lifted through the constructor boundary."""
    return Picture.model_validate(values)


def drawn_picture(
    *,
    unsized: bool = False,
    aspect: str | None = "3:2",
    size: tuple[int, int] | None = None,
    **values: Any,
) -> Picture:
    """A stand-in picture the layout will print, measured as a fetched file would be.

    A mockup's stand-in photograph has no file behind it, so the contract's default reads
    `missing_file`, and a picture the paper does not have is not drawn. A test that asks
    *where* a picture lands means a picture the paper has: this states the aspect it was drawn
    at, and one size for it unless `unsized` says the source stated none (a real day's body
    carries both kinds; 1 Dec 2026, the lead-head family).
    """
    wide, tall = (int(part) for part in (aspect or "3:2").split(":"))
    short = 1000
    capacity: dict[str, Any] = {"aspect_label": aspect}
    if size is not None:
        # The file's own pixels, stated: two pictures of one aspect then measure
        # differently, and the pool's content identity sees two stills.
        capacity["px_w"] = size[0]
        capacity["px_h"] = size[1]
    elif not unsized:
        capacity["px_w"] = short if wide >= tall else short * wide // tall
        capacity["px_h"] = short * tall // wide if wide >= tall else short
    return Picture.model_validate(
        {
            **values,
            "facts": {
                "capacity": capacity,
                "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
            },
        }
    )


#: The words a source prints in one paragraph. The cut rule needs three paragraphs to cut,
#: so a fixture body at this size is the smallest one a real article's shape allows.
PARAGRAPH_WORDS = 150


def _sentence(words: int) -> str:
    """A paragraph of `words` that closes a thought, as a source prints one.

    The break scorer reads the closing stop (`break.ends_thought`); a run of bare
    words offers no legal ending, so a fixture body could never be cut.
    """
    return " ".join(["word"] * words) + "."


def body_of(words: int, *, blocks: int = 12) -> list[BodyBlock]:
    """A body of `words` in `blocks` paragraphs, each closing its thought.

    One body builder for the whole suite: a fixture paragraph that does not end a sentence has
    no legal cut (`contracts/breaks.py::ends_thought`), so the editor refuses the item and the
    feature silently becomes a row. That cost six reds in one test file that grew its own
    builder (1 Dec 2026); this is the one place that decides how a fixture paragraph ends.
    """
    # Round the share UP and let the last paragraph carry the remainder: a body that silently
    # drops a few words breaks every `body_words` a test states (14 words cost six arc reds).
    share = max(1, -(-words // blocks))
    made: list[BodyBlock] = []
    left = words
    for _ in range(blocks):
        size = min(share, left)
        if size <= 0:
            break
        made.append(BodyBlock(kind="paragraph", text=_sentence(size), words=size))
        left -= size
    return made


def _body_blocks(words: int, ways: int | None) -> list[BodyBlock]:
    """A body of `words`, split the way a source prints it.

    `ways` states the paragraph count a test needs, with a subhead between; a test that
    states none gets the paragraphs a real article has, so the cut rule can cut it.
    """
    if ways is None:
        # The paragraphs a real article has, so the cut rule can cut it.
        return body_of(words, blocks=max(1, -(-words // PARAGRAPH_WORDS)))
    blocks: list[BodyBlock] = []
    left = words
    while left > 0:
        chunk = max(1, words // max(ways, 1))
        size = min(chunk, left)
        blocks.append(BodyBlock(kind="paragraph", text=_sentence(size), words=size))
        left -= size
        if len(blocks) < ways:
            blocks.append(BodyBlock(kind="heading", text="A subhead", level=3, words=2))
    return blocks


def facts(
    item_id: str = "i1",
    *,
    kind: str = "article",
    title: str | None = None,
    minutes: int | None = 10,
    words: int = 200,
    ways: int | None = None,
    source: str = "src1",
    creator: str = "Ana Ruiz",
    outlet: str = "Harbour Notes",
    series: str | None = None,
    series_id: str | None = None,
    episode: int | None = None,
    extent: str = "full",
    picture: bool = False,
    published: datetime | None = WHEN,
    issue: str | None = None,
    generic: bool = False,
    group_rows: bool = False,
    native_title: str | None = None,
) -> ItemFacts:
    """One item as the facts builder would state it, at the size a test needs."""
    blocks = _body_blocks(words, ways)
    return ItemFacts(
        schema_version=SCHEMA_VERSION,
        item_id=item_id,
        version_id=f"{item_id}@1",
        source_id=source,
        kind=kind,  # type: ignore[arg-type]
        title=title or f"A title for {item_id}",
        creator=Creator(
            creator_id=f"{source}:{creator.casefold().replace(' ', '-')}", name=creator
        ),
        outlet=outlet,
        when=When(at=published, kind="published") if published else None,
        language="en",
        text_extent=extent,  # type: ignore[arg-type]
        length=Length(value=minutes, unit=unit_for(kind), source="counted") if minutes else None,
        tracks=["One"] if kind == "album" else [],
        series=series,
        series_id=series_id,
        episode=episode,
        of=30 if episode else None,
        body=blocks,
        length_issue=issue,  # type: ignore[arg-type]
        generic=generic,
        group_rows=group_rows,
        native_title=native_title,
        picture={
            "url": "https://example.test/p.jpg",
            "kind": "photograph",
            "aspect": "3:2",
            # Measured pixels: a picture without them is absent from the facts the
            # editor and the composer see (design §13, 30 Nov), so a fixture that
            # states a picture states what was measured from it.
            "px_w": 2400,
            "px_h": 1600,
        }
        if picture
        else None,  # type: ignore[arg-type]
    )


def with_a_stated_break(item: ItemFacts, paragraph_words: int = 100) -> ItemFacts:
    """Six paragraphs and one author heading: one good ending after paragraph three.

    The cut-truth rule refuses an unstated break; this fixture states one in the
    body, as a real source does, so a test may assert the rule without a corpus.
    """
    blocks: list[BodyBlock] = []
    for number in range(6):
        blocks.append(
            BodyBlock(
                kind="paragraph",
                text=" ".join(f"word{number}" for _ in range(paragraph_words)),
                words=paragraph_words,
            )
        )
        if number == 2:
            blocks.append(BodyBlock(kind="heading", text="A turn", level=3, words=2))
    return item.model_copy(update={"body": tuple(blocks)})


def edition(
    *items: ItemFacts,
    preset: Preset | None = None,
    favourites: tuple[list[str], list[str]] | None = None,
    history: History | None = None,
    day: date = DAY,
    source_desks: dict[str, str | None] | None = None,
    source_treatment: dict[str, str | None] | None = None,
    desk_rooms: dict[str, str] | None = None,
) -> Edition:
    """One cut of one day, with the reader's choices.

    `desk_rooms` states the reader's per-desk choice: the only way an opt-in desk (the style's
    `hidden` row, today Long reads) is opened (ruling D131).
    """
    favourites = favourites or ([], [])
    return Edition(
        edition_id="ed-1",
        date=day,
        preset=preset or PRESETS[DEFAULT_PRESET],
        pool=list(items),
        reader_name="Dhruv",
        facts_version="test-1",
        favourites={"creator_ids": favourites[0], "series_ids": favourites[1]},  # type: ignore[arg-type]
        history=history or History(),
        source_desks=source_desks,
        source_treatment=source_treatment or {},
        desk_rooms=desk_rooms or {},
    )


def edit(edition: Edition, **kwargs: Any) -> EditorialPlan:
    """The editor with the house style's cut rule; a test may still pass its own."""
    kwargs.setdefault("cut_rule", HOUSE_RULE)
    from app.curated.styles import load_style

    kwargs.setdefault("style", load_style())
    return _make_plan(edition, **kwargs)


#: Tests that name the pass by its contract name use the same house-style entry.
make_plan = edit


def styled_direction(
    plan: EditorialPlan,
    by_id: Mapping[str, ItemFacts],
    style: Any = None,
) -> Any:
    """One editor record with the style-order seed the plan maker would supply."""
    from app.curated.editor.direction import build_direction, printed_items
    from app.curated.editor.route import seed_decision, select_routes
    from app.curated.styles import load_style

    chosen = style if style is not None else load_style()
    items, entries = printed_items(plan, by_id)
    seed = seed_decision(
        select_routes(
            items,
            entries,
            style=chosen,
            desk_ids=(style or load_style()).desk_ids(),
            desks={desk.desk_id for desk in plan.desks if desk.item_ids},
        ),
        style=chosen,
        lead_desk=next((desk.desk_id for desk in plan.desks if desk.lead == plan.lead), None),
        printed_by_desk={desk.desk_id: len(desk.item_ids) for desk in plan.desks},
        departments=sum(1 for desk in plan.desks if desk.item_ids),
    )
    return build_direction(plan, by_id, style=chosen, route_override=seed)


def featured(plan: EditorialPlan) -> list[str]:
    """The ids the plan features, in the plan's own order."""
    return [feature.item_id for feature in plan.features]


def picture_of(item: ItemFacts) -> Picture:
    """The picture a fixture states, named so a test can update it without a None check."""
    picture = item.picture
    assert picture is not None, f"{item.item_id} was built to state a picture"
    return picture
