"""The beat negotiation: the steep's laws as tests, each failing first by construction.

The falsifier is the mock's own defect: one file under two names must offer one
placement (GAP-11). The laws: the preview law refuses the mid-story full-page
form, the cap refuses the second full-page leaf, the uniqueness law spends a
still once. The parameter test changes only `beat.json`'s data and the decision
changes. The second consumer runs a second story through the same core on data
alone, and the pool it reads is the first story's spent pool.
"""

from __future__ import annotations

from typing import Any, cast

from app.curated.contracts.beat import BeatFormRow, BeatStyle
from app.curated.contracts.picture_facts import PictureFacts
from app.curated.flow.beat import (
    BeatPool,
    BeatStill,
    Frame,
    negotiate_beat,
    scene_quality,
)
from tests.beat_style import with_beat
from tests.curated_picture_fixtures import drawn_picture


def measured(**capacity: object) -> PictureFacts:
    """A measured still through the shared scene fixture, with any stated scene facts."""
    values: dict[str, Any] = dict(capacity)
    width = int(cast(int, values.pop("px_w", 1000)))
    height = int(cast(int, values.pop("px_h", 667)))
    aspect = cast(str, values.pop("aspect_label", "3:2"))
    if "baked_text" in values:
        values["lettering"] = values.pop("baked_text")
    return drawn_picture(
        url="https://example.test/scene.jpg", aspect=aspect, size=(width, height), **values
    ).facts


def still(
    url: str,
    *,
    item: str = "s1",
    block: int = 0,
    salience: float = 1.0,
    facts: PictureFacts | None = None,
) -> BeatStill:
    if facts is None:
        picture = drawn_picture(url=url, aspect="3:2")
        facts = picture.facts
    return BeatStill(item_id=item, block_index=block, url=url, facts=facts, salience=salience)


def beat_style(**overrides: object) -> BeatStyle:
    """The style's beat row as `beat.json` states it, one test's copy to break."""
    from app.curated.styles import load_style

    style = load_style("magazine")
    assert style.beat is not None, "styles/magazine/beat.json must load onto Style.beat"
    base = style.beat
    if not overrides:
        return base
    return base.model_copy(update=dict(overrides))


def frame(**overrides: float | str) -> Frame:
    one = {
        "content_px": 646.0,
        "content_height_px": 900.0,
        "lead_picture_share": 0.5,
        "reserved_room_share": 0.4,
        **overrides,
    }
    return cast(Frame, one)


def test_one_file_under_two_names_offers_one_placement() -> None:
    """The falsifier: the mock's E/F defect, one md5 under two names."""
    first = still("https://a.test/poster.jpg")
    twin = still("https://b.test/mo-songs-2.jpg", block=5)  # same measured file
    pool = BeatPool([first, twin], dedupe=True)
    assert pool.offers == [first]
    assert len(pool.refusals) == 1
    refusal = pool.refusals[0]
    assert refusal.code == "beat.duplicate_source"
    assert refusal.params["first_item"] == "s1" and refusal.params["block"] == 5


def test_the_digest_keys_the_dedupe() -> None:
    """GAP-11 closed: ingest states the digest, and the pool keys on it.

    Two stills with the same digest are one still, even where their fingerprints
    differ; and a digested still and its twin under another name offer once.
    """
    digest = "cafe" * 16
    twin = still(
        "https://b.test/mo-songs-2.jpg",
        block=5,
        facts=measured(px_w=800, px_h=600).model_copy(update={"content_hash": digest}),
    )
    first = still(
        "https://a.test/poster.jpg",
        facts=measured(px_w=1000, px_h=667).model_copy(update={"content_hash": digest}),
    )
    pool = BeatPool([first, twin], dedupe=True)
    assert pool.offers == [first]
    assert pool.refusals[0].code == "beat.duplicate_source"


def test_two_different_files_both_offer() -> None:
    a = still("https://a.test/one.jpg", facts=measured(px_w=1000, px_h=667))
    b = still("https://a.test/two.jpg", block=1, facts=measured(px_w=800, px_h=600))
    pool = BeatPool([a, b], dedupe=True)
    assert pool.offers == [a, b] and not pool.refusals


def test_the_price_never_exceeds_the_stories_salience() -> None:
    """A picture never buys rank: even a perfect scene prices at or below salience."""
    quiet = still(
        "https://a.test/quiet.jpg",
        facts=measured(quiet_region={"share": 1.0, "box": [0.0, 0.0, 1.0, 1.0]}),
    )
    pool = BeatPool([quiet])
    decision = negotiate_beat(
        item_id="s1", pool=pool, beat=beat_style(), frame=frame(), salience=0.4, ends_page=True
    )
    assert decision is not None and decision.price <= 0.4


def test_a_refused_scene_does_not_price() -> None:
    """The scene gate: a picture the engine cannot see is not a scene."""
    blind = still(
        "https://a.test/blind.jpg",
        facts=drawn_picture(url="https://a.test/blind.jpg", aspect="3:2", measured=False).facts,
    )
    assert blind.facts.affordance.measured is False
    assert blind.facts.capacity.quiet_region is None
    pool = BeatPool([blind])
    assert (
        negotiate_beat(
            item_id="s1", pool=pool, beat=beat_style(), frame=frame(), salience=1.0, ends_page=True
        )
        is None
    )


def test_baked_text_lowers_the_scene_quality() -> None:
    """The scene test: lettering on the picture pulls the eye; it subtracts."""
    plain = scene_quality(measured())
    lettered = scene_quality(measured(baked_text=[[0.1, 0.1, 0.9, 0.35]]))
    assert lettered < plain


def test_the_preview_law_refuses_the_mid_story_full_page_form() -> None:
    """A full-page form may not stop the reader mid-story; the end page is its ground."""
    from app.curated.flow.beat.gates import boundary_gate

    full_page = BeatFormRow(form_id="dark_room", full_page=True, may_mid_story=False)
    refused = boundary_gate(full_page, ends_page=False)
    assert refused is not None and refused.code == "beat.preview.law"
    assert boundary_gate(full_page, ends_page=True) is None


def test_the_cap_refuses_the_second_full_page_leaf() -> None:
    """The owner's cap: news maximum one full-page picture; the slot is taken.

    The cap reads the fit: a leaf that takes a dedicated page spends the slot, a leaf
    that shares the page in the room does not — the cap counts pages, not pictures.
    """
    from app.curated.flow.beat.gates import cap_gate

    full_page = BeatFormRow(form_id="dark_room", full_page=True)
    base_still = still("https://a.test/scene.jpg")
    refused = cap_gate(
        full_page, base_still, spent_full_page=1, beat=beat_style(leaf_cap=1), frame=frame()
    )
    assert refused is not None and refused.code == "beat.leaf_cap"
    assert (
        cap_gate(
            full_page, base_still, spent_full_page=0, beat=beat_style(leaf_cap=1), frame=frame()
        )
        is None
    )
    leaf = BeatFormRow(form_id="leaf_room", full_page=False)
    # A wide still (3:2) shares the page: the cap does not see it.
    assert (
        cap_gate(leaf, base_still, spent_full_page=1, beat=beat_style(leaf_cap=1), frame=frame())
        is None
    )
    # A tall still (2:3) fills the page: the cap spends its slot.
    tall = still("https://a.test/door.jpg", facts=measured(px_w=667, px_h=1000, aspect_label="2:3"))
    refused_leaf = cap_gate(
        leaf, tall, spent_full_page=1, beat=beat_style(leaf_cap=1), frame=frame()
    )
    assert refused_leaf is not None and refused_leaf.code == "beat.leaf_cap"


def _palette(night: str = "#0a1420", **values: object) -> object:
    """A measured palette: the still's own night tone, the room's one vote."""
    from app.curated.contracts.picture_facts import PicturePalette

    base: dict[str, object] = {"night": night, "accent": "#e0b26a", "ink": "#1b221f", "chroma": 0.3}
    base.update(values)
    return PicturePalette.model_validate(base)


def room_still(url: str, *, night: str = "#0a1420") -> BeatStill:
    """A tall still that fills the page, whose palette votes the room's night tone."""
    facts = measured(px_w=667, px_h=1000, aspect_label="2:3", palette=_palette(night))
    return still(url, facts=facts)


def test_the_dark_room_is_the_leafs_home_page() -> None:
    """The room rides the leaf: a dedicated leaf whose palette votes prints on the room's ground.

    The owner's placement law: the room is not a rival of the leaf, it is the leaf's own
    page when the still's palette votes and the measured mix reads the reader's ink. A
    still whose palette the engine did not measure earns the leaf without the room (the
    honest answer, not a guess); a measured night tone too light for the reader's ink
    earns the leaf and refuses the room; a night tone that clears the reader's contrast
    floor earns both, and the geometry states the ground and the measurement beside the
    leaf's reason. Falsifiers first: the room must not print where the law does not reach.
    """
    frame_px = frame(paper="#f2eee4")

    # Falsifier 1: no palette -> the dedicated leaf prints on the paper, not the room.
    blind = still(
        "https://a.test/no-palette.jpg",
        facts=measured(px_w=667, px_h=1000, aspect_label="2:3"),
    )
    assert blind.facts.palette is None
    leaf = negotiate_beat(
        item_id="s1",
        pool=BeatPool([blind]),
        beat=beat_style(),
        frame=frame_px,
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    assert leaf is not None and leaf.form_id == "leaf_room"
    assert leaf.geometry.params["slot_kind"] == "dedicated"
    assert "room" not in leaf.geometry.params

    # Falsifier 2: a night tone too light for the reader's ink -> the leaf, not the room.
    washed = room_still("https://a.test/pale-room.jpg", night="#9aa5b5")
    pale = negotiate_beat(
        item_id="s1",
        pool=BeatPool([washed]),
        beat=beat_style(),
        frame=frame_px,
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    assert pale is not None and pale.form_id == "leaf_room"
    assert "room" not in pale.geometry.params

    # The earn: a dedicated leaf whose night tone clears the reader's floor prints the room.
    decision = negotiate_beat(
        item_id="s1",
        pool=BeatPool([room_still("https://a.test/room.jpg")]),
        beat=beat_style(),
        frame=frame_px,
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    assert decision is not None and decision.form_id == "leaf_room"
    assert decision.geometry.params["slot_kind"] == "dedicated"
    assert decision.geometry.params["room"].startswith("#")
    assert decision.geometry.params["contrast"] >= 4.5

    # The room's own row states itself as the leaf's decision, not a rival bid.
    pointer = next(r for r in decision.refusals if r.code == "beat.room.leaf_home")
    assert pointer.params["decision"] == "leaf_room"

    # the preview law stands for the row itself: a form that may not stop the reader is
    # refused mid-story, and the end page is its ground — the row states the law.
    from app.curated.flow.beat.gates import boundary_gate

    leaf_row = next(r for r in beat_style().forms if r.form_id == "leaf_room")
    assert boundary_gate(leaf_row, ends_page=False) is not None
    assert boundary_gate(leaf_row, ends_page=True) is None

    # the parameter: the contrast floor is the reader's number, stated by the frame; raise it
    # past the still's own measurement and the room does not earn, on data alone.
    raised = frame(paper="#f2eee4", contrast_floor=20.0)
    strict = negotiate_beat(
        item_id="s1",
        pool=BeatPool([room_still("https://a.test/room3.jpg")]),
        beat=beat_style(),
        frame=raised,
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    assert strict is not None and "room" not in strict.geometry.params


def test_the_wash_follows_the_room_at_the_styles_own_share() -> None:
    """The wash is the room's own colour at the style's share: one measurement, a second share.

    The page after a room takes the wash; the next page is the paper's again. Changing
    only the style's `wash_mix` moves the tint — data, not code.
    """
    from app.curated.contracts.common import mix
    from app.curated.contracts.page_plan import Page
    from app.curated.flow.beat.dark_room import room_page_palette, wash_pages
    from app.curated.styles import load_style

    style = load_style("magazine")
    paper = style.tokens.colours["paper"]
    room_ground = "#16233f"
    room_palette = room_page_palette(style, room_ground)
    room = Page(n=2, role="body", slack_px=0, stock=True, palette=room_palette)
    after = Page(n=3, role="body", slack_px=0)
    last = Page(n=4, role="body", slack_px=0)
    assert style.beat is not None
    washed = wash_pages(style, [room, after, last])
    assert washed[1].palette is not None
    assert washed[1].palette.paper == mix(paper, room_ground, style.beat.wash_mix)
    # the linger fades: one page, then the paper's own ground again.
    assert washed[2].palette is None or washed[2].palette.paper == paper
    # the parameter: 0.0 flips the wash off and the page keeps the paper.
    off = with_beat(style, wash_mix=0.0)
    washed_off = wash_pages(off, [room, after])
    assert washed_off[1].palette is None or washed_off[1].palette.paper == paper


def test_an_enabled_row_without_geometry_refuses_to_compose() -> None:
    """A style may not promise a form the paper cannot draw: the failure names the row."""
    row = BeatFormRow(form_id="mosaic", full_page=True, enabled=True, slot="page")
    pool = BeatPool([still("https://a.test/m.jpg")])
    try:
        negotiate_beat(
            item_id="s1",
            pool=pool,
            beat=beat_style(forms=(row,)),
            frame=frame(),
            salience=1.0,
            ends_page=True,
            slot="page",
        )
    except ValueError as refusal:
        assert "mosaic" in str(refusal)
    else:
        raise AssertionError("an enabled form without geometry must refuse loudly")


def test_changing_only_the_style_row_changes_the_decision() -> None:
    """The parameter test: `lead_picture_share` is data; the geometry follows the data."""
    pool = BeatPool([still("https://a.test/lead.jpg")])
    half = negotiate_beat(
        item_id="s1",
        pool=BeatPool([still("https://a.test/lead.jpg")]),
        beat=beat_style(),
        frame=frame(lead_picture_share=0.5),
        salience=1.0,
        ends_page=True,
    )
    tall = negotiate_beat(
        item_id="s1",
        pool=pool,
        beat=beat_style(lead_picture_share=0.7),
        frame=frame(lead_picture_share=0.7),
        salience=1.0,
        ends_page=True,
    )
    assert half is not None and tall is not None
    assert half.geometry.params["picture_share"] == 0.5
    assert tall.geometry.params["picture_share"] == 0.7
    assert tall.geometry.params["picture_height_px"] > half.geometry.params["picture_height_px"]


def test_a_second_story_negotiates_on_data_alone() -> None:
    """The second consumer: one pool, two stories; the spend is the composition."""
    a = still("https://a.test/a.jpg", item="story-a", facts=measured(px_w=1000, px_h=667))
    b = still("https://b.test/b.jpg", item="story-b", facts=measured(px_w=800, px_h=600))
    pool = BeatPool([a, b])
    first = negotiate_beat(
        item_id="story-a", pool=pool, beat=beat_style(), frame=frame(), salience=0.9, ends_page=True
    )
    second = negotiate_beat(
        item_id="story-b", pool=pool, beat=beat_style(), frame=frame(), salience=0.7, ends_page=True
    )
    assert first is not None and second is not None
    assert pool.offers == []  # the pool spent through: one placement each, nothing repeated
    assert first.price > second.price  # salience ordered them; the scene never lifted
    # the second past the first


def test_the_decision_states_its_reason_and_its_parameter() -> None:
    """Every choice states its reason; the colophon reads the parameter from params."""
    pool = BeatPool([still("https://a.test/lead.jpg")])
    decision = negotiate_beat(
        item_id="s1", pool=pool, beat=beat_style(), frame=frame(), salience=1.0, ends_page=True
    )
    assert decision is not None
    assert decision.reason.kind == "layout"
    assert decision.reason.code == f"beat.{decision.form_id}"
    assert decision.reason.params["cap"] == 1  # the parameter the choice ran under


# ---------------------------------------------------------------- the flow --


def _flow_edition(
    picture_url: str,
    *,
    share: float = 0.5,
    twin: str | None = None,
    twin_size: tuple[int, int] | None = None,
    leaf: str | None = None,
    leaf_aspect: str = "2:3",
    leaf_size: tuple[int, int] | None = None,
):
    """The morning edition, measured pictures in the stories' bodies.

    `twin` states a measured picture in a later story, when one is named. `leaf`
    states a second picture in that same story: the first offers the story's own
    over-lead, the second answers the flow's question (the leaf). The lead keeps
    its stream picture: three of its pictures would become the lead's exhibit,
    and an exhibit is the lead's own picture form, not a leaf's.
    """
    from app.curated.contracts.facts import BodyBlock
    from app.curated.flow import book
    from tests.curated_fixture import EDITIONS, load_editions
    from tests.test_curated_scale import facts as fixture_facts
    from tests.test_curated_scale import frame as scale_frame
    from tests.test_curated_scale import style as scale_style

    editorial = next(e for e in load_editions() if e.edition_id == EDITIONS["morning"])
    story = fixture_facts()[editorial.lead]
    # The first image the lead states is the cover's opener, the second stays in the
    # stream: the pool must never offer the one the cover took.
    opener = BodyBlock(
        kind="image", picture=drawn_picture(url=f"{picture_url}.opener", aspect="3:2")
    )
    image = BodyBlock(kind="image", picture=drawn_picture(url=picture_url, aspect="3:2"))
    item = story.model_copy(update={"body": (*story.body[:4], opener, image, *story.body[4:])})
    source = {**fixture_facts(), item.item_id: item}
    if twin is not None:
        later_id = next(one for one in editorial.order if one != editorial.lead)
        later = fixture_facts()[later_id]
        twin_image = BodyBlock(
            kind="image",
            picture=drawn_picture(url=twin, aspect="3:2", size=twin_size),
        )
        later_body = (*later.body[:2], twin_image)
        if leaf is not None:
            later_body = (
                *later_body,
                BodyBlock(
                    kind="image",
                    picture=drawn_picture(url=leaf, aspect=leaf_aspect, size=leaf_size),
                ),
            )
        later_item = later.model_copy(update={"body": (*later_body, *later.body[2:])})
        source[later_item.item_id] = later_item
    style = scale_style().model_copy(update={"beat": beat_style(lead_picture_share=share)})
    plan = book._compose_at(style, editorial, source, book.cuts_for(style), scale_frame(), 0)
    return plan, item, editorial


def test_the_over_lead_rides_a_reason_into_the_colophon() -> None:
    """The first form in production: the head's over-lead, explained by a reason."""
    plan, item, _ = _flow_edition("https://a.test/lead.jpg")
    lead = [one for one in plan.findings if one.code == "beat.lead"]
    assert len(lead) == 1
    assert lead[0].params["item"] == item.item_id
    assert lead[0].params["block"] == 5
    # The cover's opener is not an offer: no decision may name its block.
    assert not [one for one in plan.findings if "beat" in one.code and one.params.get("block") == 4]


def test_a_picture_past_the_share_is_refused_not_silenced() -> None:
    """With `lead_picture_share` at 0.1 the same picture is refused, with a reason.

    Together with the previous test this is the flow's parameter test: the paper is
    unchanged and only the style's data moves, and the outcome flips.
    """
    plan, item, _ = _flow_edition("https://a.test/tall.jpg", share=0.1)
    refused = [one for one in plan.findings if one.code == "layout.immersive_beat"]
    assert len(refused) == 1
    assert refused[0].params["item"] == item.item_id
    assert refused[0].params["block"] == 5
    assert refused[0].params["outcome"] == "refused"
    assert not [one for one in plan.findings if one.code == "beat.lead"]


def test_the_lead_prices_above_the_later_story() -> None:
    """GAP-12 in the flow: salience comes from the plan's order, and the price shows it."""
    plan, lead_item, _ = _flow_edition(
        "https://a.test/lead.jpg",
        twin="https://a.test/second.jpg",
        twin_size=(800, 533),
    )
    lead = [one for one in plan.findings if one.code == "beat.lead"]
    assert len(lead) == 2
    first = next(one for one in lead if one.params["item"] == lead_item.item_id)
    later = next(one for one in lead if one.params["item"] != lead_item.item_id)
    assert float(first.params["price"]) > float(later.params["price"])


def test_one_file_in_two_stories_places_once() -> None:
    """The uniqueness law in the flow: one source still, one placement per edition."""
    plan, lead_item, _ = _flow_edition(
        "https://a.test/shared.jpg", twin="https://a.test/shared.jpg"
    )
    lead = [one for one in plan.findings if one.code == "beat.lead"]
    assert len(lead) == 1
    assert lead[0].params["item"] == lead_item.item_id


def _tall(url: str, *, item: str = "s1", salience: float = 1.0) -> BeatStill:
    """A door leaf: a tall still whose height at the content width fills the page."""
    return still(
        url,
        item=item,
        salience=salience,
        facts=measured(px_w=667, px_h=1000, aspect_label="2:3"),
    )


def test_the_fit_chooses_the_leafs_slot() -> None:
    """The falsifier: the page answers the leaf's question by measured fit.

    A still that fills the page it takes takes a page (the dedicated leaf, v11 F);
    a still that does not shares the page in the room the text leaves (v11 D). Same
    story, same flow slot, one measurement apart — the decision carries the kind.
    """
    tall = _tall("https://a.test/door.jpg")
    decision = negotiate_beat(
        item_id="s1",
        pool=BeatPool([tall]),
        beat=beat_style(),
        frame=frame(),
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    assert decision is not None and decision.form_id == "leaf_room"
    assert decision.geometry.params["slot_kind"] == "dedicated"

    wide = still("https://a.test/scene.jpg")
    inline = negotiate_beat(
        item_id="s1",
        pool=BeatPool([wide]),
        beat=beat_style(),
        frame=frame(),
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    assert inline is not None and inline.form_id == "leaf_room"
    assert inline.geometry.params["slot_kind"] == "inline"


def test_the_leafs_fit_is_a_parameter_in_the_style_data() -> None:
    """The parameter test: change only the style's data and the slot's kind flips.

    A 3:4 still fills 0.94 of the page at the test frame: above the style's
    0.85 it takes a page, above a 0.99 it shares it — code untouched, data only.
    """
    three_by_four = still(
        "https://a.test/arch.jpg", facts=measured(px_w=750, px_h=1000, aspect_label="3:4")
    )
    for fill_min, kind in ((0.85, "dedicated"), (0.99, "inline")):
        decision = negotiate_beat(
            item_id="s1",
            pool=BeatPool([three_by_four]),
            beat=beat_style(page_fill_min=fill_min),
            frame=frame(page_fill_min=fill_min),
            salience=1.0,
            ends_page=True,
            slot="flow",
        )
        assert decision is not None, f"the leaf must offer at page_fill_min={fill_min}"
        assert decision.geometry.params["slot_kind"] == kind


def test_the_dedicated_leaf_spends_the_caps_slot_and_the_inline_does_not() -> None:
    """The cap counts pages, not pictures, in the negotiation itself.

    The first tall still takes the edition's one full-page slot; the second tall
    still is refused by the cap. A wide still shares the page beside it: the cap
    never sees it, so the edition may carry a dedicated leaf and inline leaves.
    """
    first = _tall("https://a.test/door.jpg", item="s1")
    second = _tall("https://a.test/gate.jpg", item="s2", salience=0.5)
    wide = still("https://a.test/scene.jpg", item="s3", salience=0.5)
    pool = BeatPool([first, second, wide])
    taken = negotiate_beat(
        item_id="s1",
        pool=pool,
        beat=beat_style(),
        frame=frame(),
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    assert taken is not None and taken.geometry.params["slot_kind"] == "dedicated"
    refused = negotiate_beat(
        item_id="s2",
        pool=pool,
        beat=beat_style(),
        frame=frame(),
        salience=0.5,
        ends_page=True,
        slot="flow",
        spent_full_page=1,
    )
    assert refused is None
    inline = negotiate_beat(
        item_id="s3",
        pool=pool,
        beat=beat_style(),
        frame=frame(),
        salience=0.5,
        ends_page=True,
        slot="flow",
        spent_full_page=1,
    )
    assert inline is not None and inline.geometry.params["slot_kind"] == "inline"


def test_any_story_negotiates_a_leaf_priced_by_its_salience() -> None:
    """All stories offer, and the price carries the plan's reading order (GAP-12).

    A later story runs the same core on the first story's spent pool: same form,
    same scene class, half the salience — its price is the lower one.
    """
    lead = still("https://a.test/lead-scene.jpg", item="s1")
    later = still("https://a.test/later-scene.jpg", item="s2", salience=0.5)
    later = BeatStill(
        item_id=later.item_id,
        block_index=later.block_index,
        url=later.url,
        facts=measured(px_w=900, px_h=600, aspect_label="3:2"),
        salience=0.5,
    )
    pool = BeatPool([lead, later])
    lead_decision = negotiate_beat(
        item_id="s1",
        pool=pool,
        beat=beat_style(),
        frame=frame(),
        salience=1.0,
        ends_page=True,
        slot="flow",
    )
    later_decision = negotiate_beat(
        item_id="s2",
        pool=pool,
        beat=beat_style(),
        frame=frame(),
        salience=0.5,
        ends_page=True,
        slot="flow",
    )
    assert lead_decision is not None and later_decision is not None
    assert lead_decision.geometry.params["slot_kind"] == "inline"
    assert later_decision.geometry.params["slot_kind"] == "inline"
    assert later_decision.price < lead_decision.price


def test_the_dedicated_leaf_splits_the_stream_like_the_plate() -> None:
    """The stream operation: text before, a page of the picture, the continuation after.

    The split is the plate's shape — the pour owns pages, the offer states the slot.
    """
    from app.curated.contracts.facts import BodyBlock
    from app.curated.flow.beat.stream import apply_leaf
    from app.curated.flow.column_items import body_items
    from app.curated.flow.section_types import Section
    from tests.test_curated_page_end import CUTS, STYLE, _tail_after_a_break

    facts, _ = _tail_after_a_break()
    facts = facts.model_copy(
        update={
            "item_id": "turn",
            "body": (*facts.body, BodyBlock(kind="paragraph", text="The final turn.", words=3)),
        }
    )
    items = tuple(body_items(STYLE, facts, CUTS, 306))
    section = Section(name="read", section_id="news", items=items, features=("turn",))
    image_index = next(i for i, item in enumerate(items) if item.block_index == 4)
    sections = apply_leaf(
        (section,), {"turn": facts}, STYLE, CUTS, "turn", 4, 646, slot_kind="dedicated"
    )
    assert sections is not None and len(sections) == 3
    before, leaf, after = sections
    assert before.items == items[:image_index]
    assert leaf.width_px == 646 and leaf.air and leaf.starts_page
    assert len(leaf.items) == 1 and leaf.items[0].block_index == 4
    assert leaf.items[0].parts[0].w_px == 646
    assert after.items == items[image_index + 1 :]
    assert all(item.block_index != 4 for item in (*before.items, *after.items))


def test_the_inline_leaf_spans_the_content_in_place() -> None:
    """The inline leaf: the author's picture, edge to edge, in the author's place.

    No split — the stream keeps its shape; the picture is re-measured at the
    content width, so the pour sets it in the room the text run leaves.
    """
    from dataclasses import replace

    from app.curated.flow.beat.stream import apply_leaf
    from app.curated.flow.column_items import body_items
    from app.curated.flow.section_types import Section
    from tests.test_curated_page_end import CUTS, STYLE, _tail_after_a_break

    facts, _ = _tail_after_a_break()
    items = tuple(body_items(STYLE, facts, CUTS, 306))
    section = Section(name="read", section_id="news", items=items, features=(facts.item_id,))
    image_index = next(i for i, item in enumerate(items) if item.block_index == 4)
    sections = apply_leaf(
        (section,), {facts.item_id: facts}, STYLE, CUTS, facts.item_id, 4, 646, slot_kind="inline"
    )
    assert sections is not None and len(sections) == 1
    updated = sections[0]
    assert len(updated.items) == len(items)
    replaced = updated.items[image_index]
    assert replaced.block_index == 4
    assert replaced.parts[0].w_px == 646
    # The author's order is untouched: every other item, in place.
    assert updated.items[:image_index] == items[:image_index]
    assert updated.items[image_index + 1 :] == items[image_index + 1 :]
    # A picture that is not in the stream is left as authored.
    assert (
        apply_leaf(
            (replace(section, items=items[: image_index - 1]),),
            {facts.item_id: facts},
            STYLE,
            CUTS,
            facts.item_id,
            4,
            646,
            slot_kind="inline",
        )
        is None
    )


def test_the_dedicated_leaf_lands_a_page_in_the_flow() -> None:
    """The flow's leaf: a door still in a later story fills the page it takes.

    The second consumer earns the slot on the same core: its over-lead takes the
    first picture, its leaf the second, and the colophon states the kind. The
    stream operation splits the story before the pour (proved at the stream
    level); the flow proves the decision, the spend and the explanation.
    """
    plan, _, _ = _flow_edition(
        "https://a.test/lead.jpg",
        twin="https://a.test/court.jpg",
        twin_size=(800, 533),
        leaf="https://a.test/door.jpg",
        leaf_aspect="2:3",
        leaf_size=(667, 1000),
    )
    leaves = [one for one in plan.findings if one.code == "beat.leaf_room"]
    assert len(leaves) == 1
    assert leaves[0].params["item"] == "m-e1"
    assert leaves[0].params["block"] == 1
    assert leaves[0].params["slot_kind"] == "dedicated"
    assert float(leaves[0].params["price"]) <= 1.0  # the picture never buys rank


def test_the_inline_leaf_shares_the_page_in_the_flow() -> None:
    """A still below the fit shares the page: the flow states the kind, the pour places it."""
    plan, _, _ = _flow_edition(
        "https://a.test/lead.jpg",
        twin="https://a.test/court.jpg",
        twin_size=(800, 533),
        leaf="https://a.test/hall.jpg",
        leaf_aspect="3:2",
        leaf_size=(900, 600),
    )
    leaves = [one for one in plan.findings if one.code == "beat.leaf_room"]
    assert len(leaves) == 1
    assert leaves[0].params["item"] == "m-e1"
    assert leaves[0].params["block"] == 1
    assert leaves[0].params["slot_kind"] == "inline"
