"""What an item can carry, and the look it may print in (TASK-DK0234).

A look is a claim about required content (`Look.needs`). The claim is checked
against the fields an item actually fills, so a Spotify track is never a story
and a recipe's headline-only item is never an article. The rule is derived, not
enumerated: no table of kinds exists, and a plugin that fills a new field prints
in every look that field carries with no change to the catalogue.

Every item below goes through `facets.facets_of`, the one module that reads an
item's payload into the strings, pictures and times a look draws, so these tests
cover the payload a plugin or a recipe really produces.

Both production call sites are held here as well: the page (`walk`) and the
solver (`arrange.look_at`) must resolve the same look, and `presented_as` must
freeze the refusal, or the gate is a rule only the tests obey.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast

import pytest

from app.composition.arrange import look_at, resolve_block
from app.composition.capability import fields_of, look_fields, unmet
from app.composition.facets import facets_of
from app.composition.items import block_item
from app.composition.layout import Block, BlockItem, PageGeometry, Section, solve
from app.composition.looks import DEFAULT_LOOKS, LOOKS, resolve_look
from app.composition.pipeline import ItemRef
from app.composition.typography import TypeSpec

SPEC = TypeSpec()

# The fields each known kind can ever fill, read off the adapters in `facets.py`
# and the documented plugin conventions (design §4.2). This is the test's oracle
# for the derivation, not a second author: the composer derives the fields of
# each *item* from its payload, and nothing at runtime is keyed by a kind.
_KIND_FIELDS: dict[str, frozenset[str]] = {
    "article": frozenset({"title", "body", "art", "when", "subtitle", "summary"}),
    "newsletter": frozenset({"title", "body", "art", "when", "subtitle", "summary"}),
    "track": frozenset({"title", "art", "when", "subtitle", "duration_s"}),
    "album": frozenset({"title", "art", "when", "subtitle"}),
    "podcast": frozenset({"title", "art", "when", "subtitle", "duration_s", "badge"}),
    "audio": frozenset({"title", "art", "when", "subtitle", "duration_s", "badge"}),
    "video": frozenset({"title", "art", "when", "subtitle", "duration_s"}),
    "anime_episode": frozenset({"title", "art", "when", "subtitle", "duration_s", "badge"}),
    "event": frozenset({"title", "art", "when", "place"}),
    "release": frozenset({"title", "when", "subtitle", "badge"}),
    "status_event": frozenset({"title", "when", "subtitle", "badge"}),
    "photo": frozenset({"title", "art", "when"}),
    "some_plugin_type": frozenset(
        {"title", "body", "art", "when", "subtitle", "summary", "badge", "place", "duration_s"}
    ),
}

_TEXT = frozenset({"story", "brief", "line", "row", "tile", "agenda", "contents"})
_LISTED = _TEXT - {"story", "brief"}
_NO_ART = _LISTED - {"tile"}


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        # Only a kind that fills a body can be set as text. Everything else is
        # limited by what its own payload carries, never by a table of kinds.
        ("article", _TEXT),
        ("newsletter", _TEXT),
        ("track", _LISTED),
        ("album", _LISTED),
        ("podcast", _LISTED),
        ("audio", _LISTED),
        ("video", _LISTED),
        ("anime_episode", _LISTED),
        ("event", _LISTED),
        # No art to draw, so no grid and no tile: a list, a calendar or a line.
        ("release", _NO_ART),
        ("status_event", _NO_ART),
        ("photo", _LISTED),
        ("some_plugin_type", _TEXT),
    ],
)
def test_each_known_kind_is_judged_by_the_fields_it_can_fill(
    kind: str, expected: frozenset[str]
) -> None:
    fields = _KIND_FIELDS[kind]
    assert {name for name in LOOKS if not unmet(LOOKS[name].needs, fields)} == expected
    # The refusal names the field, so the gradient has somewhere to say why.
    if "body" not in fields:
        assert unmet(LOOKS["story"].needs, fields) == ("body",)


def test_every_default_look_exists() -> None:
    assert set(DEFAULT_LOOKS.values()) <= set(LOOKS)
    # Every default can be carried by every field a kind fills, or the default
    # would be refused on the day the kind prints.
    for kind, default in DEFAULT_LOOKS.items():
        fields = _KIND_FIELDS.get(kind, _KIND_FIELDS["some_plugin_type"])
        assert not unmet(LOOKS[default].needs, fields)


# --- What an item can carry ------------------------------------------------
#
# A look is a claim about required content (design §5). The claim is checked
# against the fields the item actually fills, so a Spotify track is never a
# story and a recipe's headline-only item is never an article: the same rule
# covers both, and a new plugin needs no catalogue entry.
#
def _item(
    kind: str,
    *,
    title: str | None = "A headline",
    body: str | None = None,
    blocks: tuple[Mapping[str, object], ...] = (),
    payload: Mapping[str, object] | None = None,
) -> BlockItem:
    """One item as the composer holds it: the payload, its typed view, its text."""
    body_blocks = blocks or (({"kind": "paragraph", "text": body},) if body else ())
    text = "\n".join(part for part in (title, body) if part)
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text=text,
        blocks=body_blocks,
        title=title,
        item_type=kind,
        facets=facets_of(kind, title, dict(payload or {})),
    )


def _track(*, art: bool = False) -> BlockItem:
    """A music track: a date, a length, and no body to set. Art when it arrived."""
    payload: dict[str, object] = {
        "published_at": "2026-11-01T00:00:00+00:00",
        "length_hint": {"duration": 214},
    }
    if art:
        payload["image"] = {"url": "https://cover.example/colours.jpg"}
    return _item("track", title="Colours", payload=payload)


def test_a_track_cannot_be_a_story_and_the_refusal_names_the_body() -> None:
    """The owner's example: a Spotify track is air under a headline, not a story."""
    track = _track(art=True)
    fields = fields_of(track)
    assert "body" not in fields
    assert unmet(LOOKS["story"].needs, fields) == ("body",)

    resolved = resolve_look(12, ["track"], look="story", fields=fields)
    assert resolved.look == "line"
    assert resolved.because == "unmet"
    assert resolved.missing == ("body",)
    assert resolved.adjusted_from == "story"


def test_a_title_only_recipe_item_cannot_be_a_story() -> None:
    """`web_recipe` stores `body: []` when its body selector matched nothing.

    A declared field the item leaves empty is missing, and it is named: no
    recipe-specific branch, because the recipe's capability is the payload it
    actually filled.
    """
    headline_only = _item("article", title="A headline and no text", body=None)
    assert headline_only.blocks == ()
    fields = fields_of(headline_only)
    assert fields == frozenset({"title"})

    resolved = resolve_look(12, ["article"], look="story", fields=fields)
    assert resolved.look == "line"
    assert resolved.because == "unmet"
    assert resolved.missing == ("body",)
    # The article's own default look is refused for the same reason.
    assert resolve_look(12, ["article"], fields=fields).look == "line"


def test_a_video_with_art_and_no_body_may_be_a_tile_but_never_a_story() -> None:
    fields = fields_of(
        _item(
            "video",
            title="A talk",
            payload={
                "channel": "A channel",
                "image": {"url": "https://i.example/talk.jpg"},
                "published_at": "2026-11-01T00:00:00+00:00",
            },
        )
    )
    assert not unmet(LOOKS["tile"].needs, fields)
    assert unmet(LOOKS["story"].needs, fields) == ("body",)
    assert resolve_look(12, ["video"], look="tile", fields=fields).look == "tile"
    assert resolve_look(12, ["video"], look="story", fields=fields).look != "story"


def test_a_look_the_item_can_carry_is_left_alone() -> None:
    """The guardrail does not overrule a choice the material can honour."""
    fields = fields_of(_item("article", title="A story", body="Three paragraphs."))
    kept = resolve_look(12, ["article"], look="story", fields=fields)
    assert (kept.look, kept.chosen_by, kept.because, kept.adjusted_from) == (
        "story",
        "reader",
        None,
        None,
    )
    assert kept.missing == ()
    assert resolve_look(12, ["article"], look="brief", fields=fields).look == "brief"


def test_a_missing_field_grades_and_takes_the_next_look_that_can_carry_it() -> None:
    """A refusal is a gradient: story→brief→line, never the fallback, never wider."""
    fields = frozenset({"title", "art", "when"})
    resolved = resolve_look(12, ["track"], look="story", fields=fields)
    assert (resolved.look, resolved.because, resolved.missing) == ("line", "unmet", ("body",))
    # Art not arrived: a tile cannot be drawn, and a row can (its thumbnail
    # falls back to a plate, design §5.4).
    assert resolve_look(12, ["track"], look="tile", fields=frozenset({"title"})).look == "row"
    assert (
        resolve_look(12, ["track"], look="tile", fields=frozenset({"title", "art"})).look == "tile"
    )


def test_the_refusal_names_every_field_the_look_wants() -> None:
    fields = frozenset({"when"})
    assert unmet(LOOKS["story"].needs, fields) == ("body", "title")
    resolved = resolve_look(12, ["event"], look="story", fields=fields)
    assert resolved.missing == ("body", "title")


def test_a_new_kind_needs_no_catalogue_entry_to_print() -> None:
    """Capability, not enumeration: a kind the catalogue has never seen is judged
    by what it carries, and no table of kinds is consulted."""
    assert "book" not in DEFAULT_LOOKS
    with_a_body = frozenset({"title", "body"})
    assert resolve_look(12, ["book"], look="story", fields=with_a_body).look == "story"
    resolved = resolve_look(12, ["book"], look="tile", fields=with_a_body)
    assert (resolved.look, resolved.because, resolved.missing) == ("row", "unmet", ("art",))


def test_fields_of_reads_the_payload_and_not_the_kind() -> None:
    with_art = fields_of(_track(art=True))
    without_art = fields_of(_track())
    assert "art" in with_art
    assert "art" not in without_art
    assert without_art == frozenset({"title", "when", "duration_s"})
    # An empty body list is no body; a paragraph is one.
    assert "body" not in fields_of(_item("article", blocks=()))
    assert "body" in fields_of(_item("article", body="A paragraph."))


def test_blank_text_is_no_body() -> None:
    """Empty or blank text is a headline and air, whatever the string differs from.

    The measurement text begins with the headline, so "the text is not the title"
    is true of an *empty* text and would grant a story to an item with nothing to
    set: the check is on what follows the headline.
    """
    for text in ("", "   ", "\n\n"):
        headline_only = BlockItem(
            item_version_id=uuid.uuid4(), text=text, title="A headline", item_type="article"
        )
        assert "body" not in fields_of(headline_only), text
        assert unmet(LOOKS["story"].needs, fields_of(headline_only)) == ("body",), text
        refused = resolve_look(12, ["article"], look="story", fields=fields_of(headline_only))
        assert (refused.look, refused.because, refused.missing) == ("line", "unmet", ("body",))


def test_a_headline_only_item_with_a_picture_has_art_and_no_body() -> None:
    """A cover is not content to set: the track case, with the art present."""
    headline_only = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="A headline",
        item_type="track",
        image_url="https://cover.example/one.jpg",
    )
    fields = fields_of(headline_only)
    assert fields == frozenset({"title", "art"})
    assert not unmet(LOOKS["tile"].needs, fields)
    assert unmet(LOOKS["story"].needs, fields) == ("body",)


def test_a_paragraph_block_with_text_is_a_body() -> None:
    """A hand-built item may carry its body as blocks and no measurement text."""
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="A headline",
        blocks=({"kind": "paragraph", "text": "Three sentences of news."},),
        item_type="article",
    )
    assert "body" in fields_of(item)
    assert not unmet(LOOKS["story"].needs, fields_of(item))


def test_a_blocks_only_picture_item_is_art_and_not_a_body() -> None:
    """A photo essay's blocks are pictures: that is `art`, a different field."""
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="A headline",
        blocks=({"kind": "image", "url": "https://i.example/one.jpg"},),
        image_url="https://i.example/one.jpg",
        item_type="article",
    )
    fields = fields_of(item)
    assert fields == frozenset({"title", "art"})
    refused = resolve_look(12, ["article"], look="story", fields=fields)
    assert (refused.look, refused.because, refused.missing) == ("line", "unmet", ("body",))


def test_a_block_carries_only_what_every_item_carries() -> None:
    """A block draws one look for all its items (design §8.1)."""
    with_art = _track(art=True)
    without_art = _track()
    both = look_fields([with_art, with_art], one_unit=True)
    mixed = look_fields([with_art, without_art], one_unit=True)
    assert both is not None and "art" in both
    assert mixed is not None and "art" not in mixed
    # No items is not the empty set: a caller with no material has said nothing.
    assert look_fields([], one_unit=True) is None


def test_an_unknown_block_is_not_refused_for_lack_of_evidence() -> None:
    """`fields=None` means "not known", so nothing is missing (Q74)."""
    assert unmet(LOOKS["story"].needs, None) == ()
    kept = resolve_look(12, ["article"], look="story")
    assert (kept.look, kept.chosen_by, kept.because) == ("story", "reader", None)


# --- The call sites, so the gate is not a rule only the tests obey ----------


def _solve(*blocks: Block):  # type: ignore[no-untyped-def]
    return solve(
        sections=[Section(key="front", pages=1, blocks=blocks)],
        geometry=PageGeometry(),
        type_spec=SPEC,
        masthead=False,
    )


def _video() -> BlockItem:
    """A video link: a channel, a picture and a date, and no body to set."""
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="A talk about grids",
        title="A talk about grids",
        item_type="video",
        image_url="https://i.example/talk.jpg",
    )


def test_a_refused_look_is_frozen_with_the_field_it_lacked() -> None:
    """A video is not a story, and the page says which field it wanted.

    Three of the four call sites in one test: the walk prints it, the solver
    (`look_at`) prices the same look, and `presented_as` freezes the refusal so a
    past edition can say *wanted a story; lacking a body; had a title and a
    picture* without re-deciding it.
    """
    video = _video()
    block = Block(key="one", items=(video,), look="story")
    plan = _solve(block)
    (placement,) = plan.placements
    presented = cast(dict[str, Any], placement.display["presented_as"])
    assert presented["look"] == "line"
    assert presented["look_adjusted_from"] == "story"
    assert presented["look_because"] == "unmet"
    assert presented["look_refused"] == {
        "kind": "device",
        "code": "look.unmet",
        # The candidate that was checked, what was asked for, what it lacked and carried, and who
        # was checked: a reviewer re-derives the decision without reading the code (TASK-DK0266).
        "params": {
            "requested": "story",
            "look": "story",
            "adjusted_from": "story",
            "missing": ["body"],
            "has": ["art", "title"],
            "subject": {"scope": "item", "block": "one", "item": str(video.item_version_id)},
        },
    }
    # The solver and the page resolve the same pair, so a width is never priced
    # for a look the block does not print.
    assert look_at(block, placement.col_span) == presented["look"]


def test_a_tile_is_not_priced_for_an_item_with_no_picture() -> None:
    """The gradient on the tile branch: no art, so a row prints and says why."""
    silent = BlockItem(
        item_version_id=uuid.uuid4(), text="A talk", title="A talk", item_type="video"
    )
    plan = _solve(Block(key="one", items=(silent,), media="video"))
    (placement,) = plan.placements
    presented = cast(dict[str, Any], placement.display["presented_as"])
    assert presented["look"] == "row"
    assert presented["look_because"] == "unmet"
    refused = cast(dict[str, Any], presented["look_refused"])
    assert cast(dict[str, Any], refused["params"])["missing"] == ["art"]


# --- A block per item, and a block as a unit (Q97) --------------------------


def _fields_of_placements(plan) -> list[str]:  # type: ignore[no-untyped-def]
    """The look each printed unit froze, in reading order."""
    printed: list[str] = []
    for placement in plan.placements:
        facts = cast(dict[str, Any], placement.display["presented_as"])
        printed.append(str(facts["look"]))
    return printed


def _story(title: str, body: str | None) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="\n".join(part for part in (title, body) if part),
        blocks=(({"kind": "paragraph", "text": body},) if body else ()),
        title=title,
        item_type="article",
    )


def test_one_bodyless_item_does_not_demote_a_block_of_stories() -> None:
    """The rule per item: the block keeps its look and the thin item narrows.

    One bodyless item in a briefs block once demoted every item in it to a
    headline line (the intersection). A stacked look places each item on its own
    rows, so the block's look is the widest any item can carry and the item that
    cannot carry it prints narrower — with its own reason frozen on its own
    placement.
    """
    items = (
        _story("With a body", "Three sentences of news."),
        _story("Thin one", None),
        _story("Thin two", None),
        _story("Thin three", None),
    )
    plan = _solve(Block(key="one", items=items))
    assert _fields_of_placements(plan) == ["story", "line", "line", "line"]
    frozen = [cast(dict[str, Any], p.display["presented_as"]) for p in plan.placements[1:]]
    for facts in frozen:
        assert facts["look_because"] == "unmet"
        assert facts["look_adjusted_from"] == "story"
        refused = cast(dict[str, Any], facts["look_refused"])
        assert cast(dict[str, Any], refused["params"])["missing"] == ["body"]


def test_a_grid_look_is_still_refused_for_the_whole_block() -> None:
    """The other half of the rule: a grid cell cannot be narrowed item by item.

    One art-less item in a covers block takes the grid with it — the block falls
    to a list rather than printing a plate where the others print covers — so the
    per-item rule did not silently reach the grid.
    """
    tiles = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="A video",
            title=f"Video {n}",
            item_type="video",
            image_url=None if n == 3 else f"https://i.example/{n}.jpg",
        )
        for n in range(4)
    )
    plan = _solve(Block(key="one", items=tiles, media="video"))
    # The whole block falls to a list: the three items that could be covers do
    # not become a grid beside a plate. A row draws a thumbnail, and a row
    # without one prints a plate (design §5.4), so all four stay rows.
    assert _fields_of_placements(plan) == ["row"] * 4


# --- Reading order survives the split --------------------------------------
#
# A block that prints in two looks still reads in source order: an item's
# headline never jumps ahead of the part of the item before it, and a story's
# tail finishes before the next item of the same block starts. A block *beside*
# it may share the band with that tail: that is the sheet's business.


def _long_story(paragraphs: int = 7, title: str = "Long one") -> BlockItem:
    """A story long enough to run onto a second page, whose tail is short.

    Seven paragraphs puts 37 rows on the first page and a 7-row tail on the
    second, so the tail's page has room for one more item: the case where a
    block that splits must *not* open a page for its next run.
    """
    blocks = tuple({"kind": "paragraph", "text": "Sentence. " * 40} for _ in range(paragraphs))
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="\n".join([title, *[str(block["text"]) for block in blocks]]),
        blocks=blocks,
        title=title,
        item_type="article",
    )


def _split_block_plan(thin: BlockItem, text: BlockItem):  # type: ignore[no-untyped-def]
    return solve(
        sections=[Section(key="front", pages=None, blocks=(Block(key="one", items=(text, thin)),))],
        geometry=PageGeometry(),
        type_spec=SPEC,
        masthead=False,
    )


def test_a_deferred_tail_finishes_before_the_next_item_of_the_same_block() -> None:
    """Order *and* economy: the tail first, and the next item in the room it left.

    The rule Q104 decided has two halves and a test that checks only the first
    (order) passes while the paper spends a page it did not need. Both are
    asserted here, with the row numbers, so a future change cannot satisfy one
    and quietly break the other.
    """
    text = _long_story()
    thin = _story("Thin one", None)
    plan = _split_block_plan(thin, text)
    printed = [
        (
            placement.page,
            "long" if placement.item_version_id == text.item_version_id else "thin",
            placement.row,
            placement.row_span,
        )
        for placement in plan.placements
    ]
    parts = [index for index, one in enumerate(printed) if one[1] == "long"]
    thin_parts = [index for index, one in enumerate(printed) if one[1] == "thin"]
    assert len(parts) > 1, f"the long story continued, which is the case under test: {printed}"
    assert thin_parts, f"the thin item printed: {printed}"
    assert max(parts) < min(thin_parts), (
        f"a later item's headline printed above the tail: {printed}"
    )
    tail = printed[parts[-1]]
    thin_at = printed[min(thin_parts)]
    assert thin_at[0] == tail[0], (
        f"the thin item was sent to another page although the tail's page had room: {printed}"
    )
    assert thin_at[2] == tail[2] + tail[3], (
        f"the thin item did not take the room directly under the tail: {printed}"
    )
    assert thin_at[2] + thin_at[3] <= _page_rows(), f"the thin item overran its page: {printed}"
    # And each unit keeps its own frozen facts: a past edition says which is which.
    for placement in plan.placements:
        facts = cast(dict[str, Any], placement.display["presented_as"])
        if placement.item_version_id == text.item_version_id:
            assert facts["look"] == "story"
        else:
            assert facts["look"] == "line"
            assert facts["look_adjusted_from"] == "story"
            assert facts["look_because"] == "unmet"


def _page_rows() -> int:
    return int(PageGeometry().rows_per_page(SPEC.leading_px))


def test_the_editions_page_ceiling_says_why_the_tail_stopped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """At the ceiling the ledger names the item and the reason, and nothing overruns.

    A deferred tail that cannot reach another page is a *ceiling* cut. The item
    is named (by its id, on the cut), the reason travels with it, and no
    placement crosses its page's last row — a run that continued as if a page had
    opened would be the silent overrun this binds.
    """
    import app.composition.sheet as sheet

    text = _long_story(13)
    thin = _story("Thin one", None)
    monkeypatch.setattr(sheet, "edition_pages_max", lambda: 2)
    plan = solve(
        sections=[Section(key="front", pages=None, blocks=(Block(key="one", items=(text, thin)),))],
        geometry=PageGeometry(),
        type_spec=SPEC,
        masthead=False,
        allow_ceiling_loss=True,
    )
    cut = [one for one in plan.cuts if one.item_version_id == text.item_version_id]
    assert cut, f"the tail that did not print is named: {plan.cuts}"
    assert cut[0].code == "cut_moved_for_space", cut[0]
    assert cut[0].params.get("reason") == "ceiling", (
        f"the ceiling is not recorded as the reason: {cut[0].params}"
    )
    assert cut[0].params.get("partial") is True
    # No continuation on a full page: every placement ends inside its page.
    printed = [(placement.page, placement.row, placement.row_span) for placement in plan.placements]
    per_page: dict[str, int] = {}
    for page, row, span in printed:
        per_page[page] = max(per_page.get(page, 0), row + span)
    assert all(rows <= _page_rows() for rows in per_page.values()), (printed, per_page)


def _page_rows() -> int:
    return int(PageGeometry().rows_per_page(SPEC.leading_px))


class _Row:
    """A read row as the read API hands one over (`items.Candidate`)."""

    def __init__(self, kind: str, title: str, payload: dict[str, object]) -> None:
        self.ref = ItemRef(
            item_id=uuid.uuid4(),
            item_version_id=uuid.uuid4(),
            canonical_url=f"https://a.example/{uuid.uuid4()}",
            published_at=datetime(2026, 11, 1, tzinfo=UTC),
            first_seen_at=datetime(2026, 11, 1, tzinfo=UTC),
            source_alias="alpha",
            kind=kind,
        )
        self.title = title
        self.payload = payload
        self.item_type = kind
        self.source_id = uuid.uuid4()


def _item_read(kind: str, title: str, payload: dict[str, object]) -> BlockItem:
    """The production conversion: `items.block_item` from a read row."""
    return block_item(_Row(kind, title, payload), {})


def test_the_production_path_refuses_a_story_for_an_item_with_no_body() -> None:
    """The real conversion, on a payload with a headline and no text at all.

    A separate test from the fixtures this task corrected: those carry the
    material their names claim, so only this one proves the fallback still
    happens where no fixture was touched.
    """
    item = _item_read("article", "A headline", {"summary": "Preview.", "author": "Ada"})
    assert "body" not in fields_of(item)
    block = Block(key="one", items=(item,))
    resolved = resolve_block(block, 12, style=None)[0]
    assert (resolved.look, resolved.because, resolved.missing) == ("line", "unmet", ("body",))
    assert _fields_of_placements(_solve(block)) == ["line"]


def test_the_production_path_refuses_a_tile_for_an_item_with_no_art() -> None:
    item = _item_read("video", "A talk", {"channel": "A channel"})
    assert "art" not in fields_of(item)
    block = Block(key="one", items=(item,), media="video")
    resolved, runs = resolve_block(block, 12, style=None)
    assert (resolved.look, resolved.because, resolved.missing) == ("row", "unmet", ("art",))
    assert [run.look for run in runs] == ["row"]
    assert _fields_of_placements(_solve(block)) == ["row"]
