"""Port falsifiers: cover inheritance, the dark-plane continuation and numeral art.

Split from the release-page fact tests so each file stays inside its size budget.
Real data: the AniList grab, the pinned corpus days and the designed v2 states.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import BatchRange, Entry, Length, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import Primitive as PlanPrimitive
from app.curated.editor.desks import desk_for
from app.curated.facts.adapters import anilist
from app.curated.facts.types import StoredVersion
from app.curated.flow.composition_facts import entries_for, has_aired
from app.curated.flow.form_primitives import _desk, _meta
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_form_fixtures import DIRECTION

STYLE = load_style()


def test_the_rest_of_the_watching_desk_continues_on_the_dark_plane() -> None:
    from app.curated.contracts.page_plan import Page
    from app.curated.flow.watch_continuation import with_watch_list
    from tests.test_curated_anime_look import _compose

    videos = [
        facts(
            "v1", kind="video", title="NASA launch", minutes=29, source="src1", creator="NASA"
        ).model_copy(update={"length": Length(value=29, unit="watch", source="stated")}),
        facts(
            "v2",
            kind="video",
            title="Vox explainer",
            minutes=12,
            source="src1",
            creator="Vox",
            published=datetime(2026, 11, 29, 12, tzinfo=UTC),
        ).model_copy(update={"length": Length(value=12, unit="watch", source="stated")}),
    ]
    editorial = edit(edition(*videos, source_desks={"src1": "watching"}))
    base = _compose().page_plans["a4"]
    plan = base.model_copy(
        update={
            "pages": [
                Page(
                    n=1,
                    role="body",
                    section="watch_grid",
                    stock=False,
                    slack_px=0,
                    primitives=[],
                )
            ]
        }
    )
    frame = next(one for one in STYLE.frames if one.frame_id == "a4")
    drawn = with_watch_list(plan, editorial, {item.item_id: item for item in videos}, STYLE, frame)
    page = drawn.pages[0]
    lines = [line.text for part in page.primitives for line in part.lines or ()]
    assert page.stock is True and page.palette is not None
    assert "NASA launch" in lines and "Vox explainer" in lines
    assert "NASA" in lines and "29 min" in lines
    assert "01" in lines and "02" in lines


def test_the_count_line_counts_typed_batches_and_uses_words() -> None:
    def band(number: int, count: int) -> Entry:
        return Entry(
            entry_id=f"anilist:{number}",
            series=f"Show {number}",
            series_id=f"anilist:{number}",
            episode=number,
            batch=BatchRange(
                first=number - count + 1,
                last=number,
                count=count,
                item_ids=tuple(str(index) for index in range(count)),
            ),
        )

    route = _band_route().model_copy(update={"desk_label": "watch.desk"})
    assert _desk([band(9, 3), band(8, 3)], 2, route=route, style=STYLE) == (
        "Watching · Anime · 2 shows · 6 episodes"
    )
    assert _desk([band(9, 1)], 1, route=route, style=STYLE) == (
        "Watching · Anime · 1 show · 1 episode"
    )


def _contrast_picture(
    url: str, colour: str, lightness: float, *, accent: str | None = None
) -> Picture:
    from app.curated.contracts.picture_facts import (
        PaletteCluster,
        PictureCapacity,
        PicturePalette,
        facts_for,
    )

    palette = PicturePalette(
        night=colour,
        accent=accent or colour,
        ink=colour,
        chroma=0.1,
        clusters=(PaletteCluster(hex=colour, share=1.0, L=lightness, C=0.0, H=0.0),),
    )
    return Picture(
        kind="key art",
        url=url,
        facts=facts_for(
            url=url,
            capacity=PictureCapacity(px_w=460, px_h=652),
            palette=palette,
            measured=True,
        ),
    )


def _numeral_layer() -> StylePrimitive:
    return StylePrimitive.model_validate(
        {
            "type": "layer",
            "style": "numeral.cut",
            "source": "entry.banner",
            "effects": ["numeral.clip"],
            "children": [{"type": "text", "text": "{entry.episode}"}],
        }
    )


def _compile_numeral(
    cover: Picture | None,
    banner: Picture | None,
    *,
    direction: dict[str, object] | None = None,
) -> PlanPrimitive:
    """The numeral's plan primitive for one show's art, through the real effect step."""
    from app.curated.flow.composition_effects import compile_effects
    from app.curated.flow.form_primitives import _text

    entry = Entry(
        entry_id="anilist:195604:8",
        series="Black Clover Season 2",
        series_id="anilist:195604",
        episode=8,
        picture=cover,
        banner=banner,
    )
    part = _text("numeral", "08", x=0, y=0, w=100, h=100, size=48, cut="fraunces-600-opsz96")
    return compile_effects(
        _numeral_layer(),
        part,
        style=STYLE,
        direction=FormDirection.model_validate(direction or DIRECTION),
        frame=STYLE.frames[0],
        entry=entry,
    )


def test_the_numeral_takes_the_same_shows_art_with_more_contrast() -> None:
    """Fill stays inside one franchise; its cover or banner wins by measured contrast.

    A dark cover must not win over that same show's bright banner, and vice versa.
    """
    dark = _contrast_picture("https://example.test/dark-cover.jpg", "#262626", 0.15)
    bright = _contrast_picture("https://example.test/bright-banner.jpg", "#f2eee4", 0.92)
    chosen = _compile_numeral(dark, bright)
    assert chosen.src == bright.url
    assert chosen.form is not None and chosen.form.fill_src == "entry.banner"

    chosen = _compile_numeral(bright, dark)
    assert chosen.src == bright.url
    assert chosen.form is not None and chosen.form.fill_src == "entry.picture"


def test_a_dark_fill_is_refused_and_the_numeral_prints_in_its_fallback_ink() -> None:
    """RULING-LAND item 4: the `0` vanished, so a fill under the floor is no fill.

    The composer measures the show's own art against the page's plane, at the form's
    contrast floor. Under the floor the glyphs take the stated fallback ink and its
    stated edge (the stroke is data, never a reader constant), and the page states
    `numeral.contrast_low` with the measured ratio so the decision explains itself.
    """
    direction = {
        **DIRECTION,
        "fill": {**DIRECTION["fill"], "fallback": {"tone": "ink", "edge_px": 0.8}},
    }
    dark_cover = _contrast_picture("https://example.test/dark-cover.jpg", "#262626", 0.15)
    dark_banner = _contrast_picture("https://example.test/dark-banner.jpg", "#1d1d1d", 0.1)
    cut = _compile_numeral(dark_cover, dark_banner, direction=direction)
    assert cut.src is None and cut.form is not None
    assert cut.form.fill_src is None
    assert cut.tone == "ink"
    assert cut.form.fill_fallback is not None
    assert cut.form.fill_fallback.edge_px == 0.8
    assert cut.form.fill_reason is not None
    assert cut.form.fill_reason.code == "numeral.contrast_low"
    assert set(cut.form.fill_reason.params) == {"ratio", "floor", "item", "ink", "ink_source"}
    assert cut.form.fill_reason.params["floor"] == 4.5
    measured = cut.form.fill_reason.params["ratio"]
    assert isinstance(measured, (int, float)) and measured < 4.5


def test_a_refused_fill_prints_the_shows_own_colour_that_clears_the_plane() -> None:
    """The fallback is the show's own identity, not a cream slab (RULING-CHECKPOINT).

    r7's rule is that the numeral is cut from the show's art. When the art cannot fill
    it, the row states an ink order ("accent", "paper") in style data, and the first
    colour of the show's own measured palette that clears the plane's floor is printed.
    Cream is the last resort, not the default.
    """
    dark = _contrast_picture("https://example.test/dark.jpg", "#262626", 0.15, accent="#778cc6")
    cut = _compile_numeral(dark, None)
    assert cut.form is not None and cut.form.fill_src is None  # type: ignore[union-attr]
    assert cut.form.fill_ink == "#778cc6"  # type: ignore[union-attr]
    reason = cut.form.fill_reason  # type: ignore[union-attr]
    assert reason is not None and reason.code == "numeral.contrast_low"
    assert reason.params["ink"] == "#778cc6"
    assert reason.params["ink_source"] == "picture.accent"


def test_a_refused_fill_lifts_the_shows_own_accent_until_it_clears_the_plane() -> None:
    """Black Clover's fire accent is 4.21:1 on the watch plane — under, not useless.

    The row's second entry lifts that same hue only as far as the floor needs (the
    capability the lead's chord already uses), so the numeral prints a fire orange that
    clears 4.5:1 instead of a cream slab or a neighbour's blue.
    """
    from app.curated.contracts.common import contrast_ratio

    dark = _contrast_picture("https://example.test/fire.jpg", "#262626", 0.15, accent="#cb6427")
    cut = _compile_numeral(dark, None)
    assert cut.form is not None and cut.form.fill_src is None  # type: ignore[union-attr]
    ink = cut.form.fill_ink  # type: ignore[union-attr]
    assert ink is not None and ink != "#cb6427"
    assert contrast_ratio(ink, "#1b211c") >= 4.5
    assert int(ink[1:3], 16) > int(ink[5:7], 16)  # still the show's warm hue
    reason = cut.form.fill_reason  # type: ignore[union-attr]
    assert reason is not None and reason.params["ink_source"] == "picture.light"


def test_the_fallback_ink_falls_back_to_paper_when_no_show_colour_clears_it() -> None:
    """The last resort is stated, and reachable: paper is tried, never assumed.

    On a plane where neither the accent nor its lifted form can clear the floor, the
    page's own paper is the answer the row names last.
    """
    from app.curated.contracts.common import contrast_ratio
    from app.curated.contracts.page_plan import Palette
    from app.curated.flow.composition_effects import _fallback_ink

    pale_show = _contrast_picture("https://example.test/x.jpg", "#eeeeee", 0.9, accent="#eeeeee")
    page = Palette(
        stock="#ffffff",
        accent="#000000",
        accent_paper="#000000",
        paper="#111111",
        ink="#111111",
        chalk="#111111",
        soft="#111111",
    )
    ink, source = _fallback_ink(
        [(0.5, pale_show, "entry.picture")],
        ink_order=("accent", "light", "paper"),
        page=page,
        plane="#ffffff",
        floor=4.5,
    )
    assert source == "paper" and ink == "#111111"
    assert contrast_ratio("#111111", "#ffffff") >= 4.5


def test_the_fallback_ink_order_is_style_data() -> None:
    """The order is a row a designer reads, never a constant in the composer."""
    token = STYLE.tokens.form.root["fill.display"]
    assert token.fallback is not None
    assert token.fallback.ink == ("accent", "light", "paper")


def test_a_bright_fill_keeps_the_art_and_states_its_edge() -> None:
    """The art numerals the owner keeps (r7) stay art: a legible fill keeps its art.

    The edge is drawn on the plan either way, so a numeral never depends on the
    reader's own bolded `1px` to stay legible.
    """
    bright = _contrast_picture("https://example.test/bright.jpg", "#f2eee4", 0.92)
    cut = _compile_numeral(bright, None)
    assert cut.src == bright.url
    assert cut.form is not None and cut.form.fill_src == "entry.picture"
    assert cut.form.fill_fallback is not None
    assert cut.form.fill_fallback.edge_px > 0
    assert cut.form.fill_reason is not None
    assert cut.form.fill_reason.code == "numeral.art_contrast"


def test_the_phone_title_sits_below_the_cover_not_on_it() -> None:
    from tests.test_curated_anime_look import _compose

    plans = _compose()
    primitives = plans.page_plans["phone"].pages[0].primitives
    hero = next(one for one in primitives if one.type == "picture" and one.role == "picture")
    numeral = next(one for one in primitives if one.role == "numeral" and one.slot == "lead")
    titles = [one for one in primitives if one.role == "title" and one.slot == "lead"]
    band = next(one for one in primitives if one.slot == "follower" and one.type == "picture")
    assert titles
    assert min(one.y_px for one in titles) >= hero.y_px + hero.h_px
    assert min(one.y_px for one in titles) >= numeral.y_px + numeral.h_px
    assert max(one.y_px + one.h_px for one in titles) <= band.y_px


def test_the_watching_look_is_a_dark_page_palette() -> None:
    from app.curated.flow.plan import palette_for_look

    look = STYLE.look("watch")
    assert look is not None
    page_palette = palette_for_look(STYLE, look)
    assert page_palette.stock == "#1b211c"
    assert page_palette.chalk == "#f2eee4"


def test_the_watching_desk_row_is_style_data() -> None:
    import json
    from pathlib import Path

    desks = json.loads(
        (Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/desks.json").read_text()
    )
    assert desks["desk_rules"] == [
        {"source_name": "AniList", "shape": "ranking", "desk": "watching", "code": "desk.shape"},
        {"source_name": "AniList", "shape": "story", "desk": "watching", "code": "desk.shape"},
    ]


def test_an_aired_story_card_goes_to_watching_too() -> None:
    item = facts(kind="article", source="src-AniList", series="Aoashi Season 2")
    item = item.model_copy(update={"source_name": "AniList", "shape": "story"})
    style = load_style()
    assert desk_for(item, {"src-AniList": "news"}, HOUSE_RULE, style)[0] == "watching"


def test_a_next_airing_episode_is_not_aired_before_the_edition_morning() -> None:
    future = Entry(
        entry_id="anilist:195516:10",
        series="The Apothecary Diaries",
        episode=10,
        airs_at=datetime(2026, 12, 4, 14, tzinfo=UTC),
    )
    aired = Entry(
        entry_id="anilist:195516:9",
        series="The Apothecary Diaries",
        episode=9,
        airs_at=datetime(2026, 11, 27, 14, tzinfo=UTC),
    )
    day = date(2026, 11, 28)
    assert not has_aired(future, day)
    assert has_aired(aired, day)


def test_the_release_route_never_hands_a_future_row_to_the_drawer() -> None:
    future = Entry(
        entry_id="anilist:195516:10",
        series="The Apothecary Diaries",
        episode=10,
        airs_at=datetime(2026, 12, 4, 14, tzinfo=UTC),
    )
    item = facts(kind="article", source="src-anilist")
    item = item.model_copy(
        update={"entries": (future,), "shape": "programme", "source_name": "AniList"}
    )
    plan = edit(edition(item, day=date(2026, 11, 28)))
    route = RouteSelection.model_validate(
        {
            "route_id": "anime.grid",
            "desk_id": "watching",
            "shape": "programme",
            "form": "anime.poster",
            "rung": 0,
            "entries": 1,
            "min_entries": 1,
            "max_entries": 4,
            "head_block": "watch-hero",
            "slots": [],
            "band_sort": [],
            "floor_px": {"band": 150},
            "reasons": [
                {"kind": "editor", "code": "route.selected", "params": {}},
                {"kind": "editor", "code": "route.rung", "params": {}},
            ],
        }
    )
    assert entries_for(plan, {item.item_id: item}, route) == []


def test_the_editor_route_counts_only_episodes_already_out() -> None:
    from app.curated.editor.form_direction import printed_items

    future = Entry(
        entry_id="anilist:195516:10",
        series="The Apothecary Diaries",
        episode=10,
        airs_at=datetime(2026, 12, 4, 14, tzinfo=UTC),
    )
    item = facts(
        "ep10",
        kind="episode",
        source="src-anilist",
        series="The Apothecary Diaries",
        series_id="anilist:195516",
        episode=10,
        published=datetime(2026, 11, 28, 5, tzinfo=UTC),
    )
    item = item.model_copy(update={"entries": (future,), "shape": "programme"})
    plan = edit(edition(item, day=date(2026, 11, 28)))
    _, entries = printed_items(plan, {item.item_id: item})
    morning = datetime(2026, 11, 28, 6, 30, tzinfo=UTC)
    assert all(entry.airs_at is None or entry.airs_at <= morning for entry in entries)


def test_the_editor_aired_batch_reaches_the_drawer() -> None:
    """A band the editor grouped from aired episodes must not be lost at the flow seam."""
    item = facts(
        "ep9",
        kind="episode",
        series="Fool Night",
        series_id="anilist:213457",
        episode=9,
        published=datetime(2026, 11, 27, 14, tzinfo=UTC),
    )
    plan = edit(edition(item, day=date(2026, 11, 28)))
    route = RouteSelection.model_validate(
        {
            "route_id": "anime.grid",
            "desk_id": "watching",
            "shape": "programme",
            "form": "anime.poster",
            "rung": 0,
            "entries": 1,
            "min_entries": 1,
            "max_entries": 4,
            "head_block": "watch-hero",
            "slots": [],
            "band_sort": [],
            "floor_px": {"band": 150},
            "franchise_bands": (("anilist:213457", ("anilist:213457",)),),
            "reasons": [
                {"kind": "editor", "code": "route.selected", "params": {}},
                {"kind": "editor", "code": "route.rung", "params": {}},
            ],
        }
    )
    rows = entries_for(plan, {item.item_id: item}, route)
    assert len(rows) == 1
    assert rows[0].series == "Fool Night"
    assert rows[0].episode == 9


def test_eligibility_does_not_refuse_an_aired_anime_lead() -> None:
    from app.curated.editor.eligibility import eligibility_of

    item = facts(kind="episode", series="Fool Night", series_id="anilist:213457", episode=8)
    verdict = eligibility_of(item)
    assert verdict.eligible is True
    assert verdict.reason is None


def _band_route() -> RouteSelection:
    """One aired franchise band, as the route states it."""
    return RouteSelection.model_validate(
        {
            "route_id": "anime.grid",
            "desk_id": "watching",
            "shape": "programme",
            "form": "anime.poster",
            "rung": 0,
            "entries": 1,
            "min_entries": 1,
            "max_entries": 4,
            "head_block": "watch-hero",
            "slots": [],
            "band_sort": [],
            "floor_px": {"band": 150},
            "franchise_bands": (("anilist:195604", ("anilist:195604",)),),
            "reasons": [
                {"kind": "editor", "code": "route.selected", "params": {}},
                {"kind": "editor", "code": "route.rung", "params": {}},
            ],
        }
    )


def test_a_series_cover_reaches_the_band_whose_episode_states_none() -> None:
    """The cover belongs to the show; an episode row without one must not empty the hero."""
    from tests.curated_editor_fixtures import legacy_picture

    series = "Black Clover Season 2"
    cover = legacy_picture(
        url="https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195604-tSZcfKbVqSEG.jpg",
        credit="AniList",
        px_w=460,
        px_h=652,
    )
    banner = legacy_picture(
        url="https://s4.anilist.co/file/anilistcdn/media/anime/banner/195604-lQpCzTziSA17.jpg",
        credit="AniList",
        px_w=1900,
        px_h=400,
    )
    episode = facts(
        "ep8",
        kind="episode",
        title=f"{series}: Episode 8",
        series=series,
        series_id="anilist:195604",
        episode=8,
        published=datetime(2026, 11, 21, 14, tzinfo=UTC),
        picture=False,
    )
    episode = episode.model_copy(
        update={
            "shape": "programme",
            "entries": (
                Entry(
                    entry_id="anilist:195604:8",
                    series=series,
                    series_id="anilist:195604",
                    episode=8,
                    airs_at=datetime(2026, 11, 21, 14, tzinfo=UTC),
                    banner=banner,
                ),
            ),
        }
    )
    card = facts(
        "card",
        source="src-card",
        series=series,
        series_id="anilist:195604",
        published=datetime(2026, 11, 28, 5, tzinfo=UTC),
        picture=False,
    )
    card = card.model_copy(update={"source_name": "AniList", "shape": "ranking", "picture": cover})
    plan = edit(edition(episode, card, day=date(2026, 11, 28)))
    rows = entries_for(plan, {episode.item_id: episode, card.item_id: card}, _band_route())
    band = rows[0]
    assert band.picture is not None and band.picture.url == cover.url
    assert any(
        reason.code == "picture.inherited" and reason.params.get("from") == "series"
        for reason in band.limits
    )


def test_an_anilist_item_uses_the_largest_cover_url_it_states() -> None:
    version = StoredVersion(
        item_id="card",
        version_id="card@1",
        source_id="src-anilist",
        plugin_id="anilist",
        type="article",
        payload={
            "media_id": 195604,
            "title": "Black Clover Season 2",
            "url": "https://anilist.co/anime/195604",
            "shape": "ranking",
            "image": {
                "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx195604-tSZcfKbVqSEG.jpg"
            },
            "image_extra_large": {
                "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195604-tSZcfKbVqSEG.jpg"
            },
        },
    )
    picture = anilist.draft(version).picture
    assert picture is not None and picture.url is not None and "/cover/large/" in picture.url


@pytest.mark.asyncio()
async def test_the_ingest_picture_desk_measures_the_extra_large_cover() -> None:
    """The nightly must carry the hero's own pixels through facts_for."""
    from io import BytesIO

    from PIL import Image

    from app.services.picture_sizes import Decoded, record_quality

    url = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195604-tSZcfKbVqSEG.jpg"
    output = BytesIO()
    Image.new("RGB", (460, 652), (90, 130, 170)).save(output, format="PNG")

    async def fetch(address: str) -> Decoded:
        assert address == url
        return Decoded(body=output.getvalue())

    updated, filled = await record_quality({"image_extra_large": {"url": url}}, fetch)
    assert filled == 1
    facts_payload = updated["image_extra_large"]["picture_facts"]
    assert facts_payload["capacity"]["px_w"] == 460
    assert facts_payload["capacity"]["px_h"] == 652


def test_the_poster_layer_bleeds_as_style_data() -> None:
    import json
    from pathlib import Path

    blocks = json.loads(
        (
            Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/blocks.json"
        ).read_text()
    )
    plate = next(
        primitive
        for primitive in blocks["blocks"]["watch.p1"]["primitives"][0]["children"]
        if primitive.get("style") == "poster.plate"
    )
    assert "bleed" in plate["effects"]


def test_two_aired_episodes_of_one_show_reach_the_drawer_as_one_band() -> None:
    """A repeated franchise must not print twice or pair its numeral with an older band."""
    series = "The Apothecary Diaries Season 3"
    item = facts(
        "ep7-8",
        kind="episode",
        title=series,
        series=series,
        series_id="anilist:195516",
        episode=8,
        published=datetime(2026, 11, 20, 14, tzinfo=UTC),
        picture=False,
    )
    item = item.model_copy(
        update={
            "shape": "programme",
            "entries": (
                Entry(
                    entry_id="anilist:195516:7",
                    series=series,
                    series_id="anilist:195516",
                    episode=7,
                    airs_at=datetime(2026, 11, 13, 14, tzinfo=UTC),
                ),
                Entry(
                    entry_id="anilist:195516:8",
                    series=series,
                    series_id="anilist:195516",
                    episode=8,
                    airs_at=datetime(2026, 11, 20, 14, tzinfo=UTC),
                ),
            ),
        }
    )
    plan = edit(edition(item, day=date(2026, 11, 21)))
    route = _band_route().model_copy(
        update={"franchise_bands": (("anilist:195516", ("anilist:195516:8", "anilist:195516:7")),)}
    )
    rows = entries_for(plan, {item.item_id: item}, route)
    assert len(rows) == 1
    assert rows[0].episode == 8
    assert rows[0].batch is not None and (rows[0].batch.first, rows[0].batch.last) == (7, 8)
    assert _meta([rows[0]], style=STYLE) == "Ep 07\u201308 \u00b7 Fri 20 Nov \u00b7 14:00"


def test_a_show_without_any_cover_prints_band_art_at_its_own_size() -> None:
    """No cover anywhere means honest band art, not an empty half page or a stand-in."""
    from app.curated.editor.plan import make_plan
    from app.services.curated_compose import compose_plans
    from tests.test_curated_anime_look import TITLE, _entries

    rows = tuple(entry.model_copy(update={"picture": None}) for entry in _entries())
    item = facts("i1", kind="video", title=TITLE, minutes=10, picture=False)
    item = item.model_copy(update={"shape": "programme", "entries": rows, "lead_colour": "#e4a128"})
    editorial = make_plan(
        edition(item, source_desks={"src1": "watching"}),
        cut_rule=HOUSE_RULE,
        style=STYLE,
    )
    plans = compose_plans(style=STYLE, editorial=editorial, facts={"i1": item}, frames=("a4",))
    primitives = plans.page_plans["a4"].pages[0].primitives
    hero = [
        primitive
        for primitive in primitives
        if primitive.type == "picture" and primitive.role == "picture" and primitive.slot == "lead"
    ]
    assert hero, "the page printed no hero art"
    assert hero[0].src is not None and "banner" in hero[0].src
    native = hero[0].picture_scale.native_px if hero[0].picture_scale else None
    assert native is not None and hero[0].w_px <= native[0]


def test_the_two_show_rung_names_a_diptych_block() -> None:
    """Aired show count selects the block; Python does not branch on the number."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app/curated/styles/magazine"
    forms = json.loads((root / "forms.json").read_text())
    route = next(one for one in forms["form_routes"] if one["route_id"] == "anime.grid")
    two = next(one for one in route["rungs"] if one["min_entries"] == 2)
    assert two["composition"] == "watch.diptych"
    blocks = json.loads((root / "blocks.json").read_text())
    layers = blocks["blocks"]["watch.diptych"]["primitives"][0]["children"]
    posters = [one for one in layers if one.get("style") == "diptych.poster"]
    assert {one["slot"] for one in posters} == {"left", "right"}


def test_a_bad_rung_block_name_fails_as_a_typed_style_error() -> None:
    import pytest
    from pydantic import ValidationError

    from app.curated.contracts.style import Style
    from app.curated.styles import style_document

    document = style_document()
    route = next(one for one in document["form_routes"] if one["route_id"] == "anime.grid")
    route["rungs"][1]["composition"] = "watch.missing_block"
    with pytest.raises(ValidationError, match=r"blocks\.json"):
        Style.model_validate(document)


def test_recompose_by_count_is_a_forms_row_not_a_python_branch() -> None:
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app/curated/styles/magazine"
    forms = json.loads((root / "forms.json").read_text())
    route = next(one for one in forms["form_routes"] if one["route_id"] == "anime.grid")
    assert route["count_from"] == "franchises"
    assert [
        (rung["min_entries"], rung["max_entries"], rung["composition"])
        for rung in route["rungs"][:3]
    ] == [
        (1, 1, "watch.p1"),
        (2, 2, "watch.diptych"),
        (3, 5, "watch.p1"),
    ]
    tokens = json.loads((root / "tokens.json").read_text())
    floors = tokens["form"]["plane.watch"]["floor_px"]
    assert floors["diptych_numeral_y"] and floors["diptych_title_y"]
