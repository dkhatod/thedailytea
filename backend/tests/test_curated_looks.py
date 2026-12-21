"""The Look contract: six named Looks, the palette resolved once, and the lead family.

The v5 gallery (`docs/mockups/curated-edition/settings-v5.html`, `STYLES`) is the owner's
spec. These tests hold three promises: the six Looks are the gallery's rows exactly; the
whole paper's palette resolves once from the reader's Look, so House and Daylight differ on
a composed plan; and the Look's lead family shapes the cover chooser with a structured
reason. The Phone cover's list also stops above the folio the folio actually prints.
"""

from __future__ import annotations

from app.curated.contracts.common import contrast_ratio, luminance
from app.curated.critic import critique
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.furniture.cover import cover_page
from app.curated.flow.furniture.covers import (
    cover_shape,
    family_reason,
    lead_family,
)
from app.curated.flow.furniture.head import folio
from app.curated.flow.plan_assemble import muted_ink, palette
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts
from tests.test_curated_covers import _lead, _with_lead, first_cover

STYLE = load_style()

#: The gallery's rows, field for field (`settings-v5.html`, `STYLES`): id, group, name,
#: sentence, stock (`bg`), ink, accent (`ac`), second (`pc2`), lead family and weight.
GALLERY = [
    (
        "paper",
        "Page",
        "Paper",
        "House style",
        "#f2eee4",
        "#1b221f",
        "#876223",
        "#5b6e57",
        "cover",
        600,
    ),
    (
        # ADR-0088 §6c/§6d: a light sand stock, distinct from the sheet, and a text-safe gold.
        "daylight",
        "Page",
        "Daylight",
        "Light stock",
        "#e6d8b6",
        "#1b221f",
        "#70551a",
        "#c9b27a",
        "cover",
        600,
    ),
    (
        "quiet",
        "Page",
        "Quiet",
        "Type only",
        "#f7f4ec",
        "#222222",
        "#6b6b6b",
        "#cccccc",
        "type",
        400,
    ),
    (
        "vivid",
        "Page",
        "Vivid",
        "Colour and big pictures",
        "#f2eee4",
        "#1b221f",
        "#876223",
        "#37605b",
        "full",
        600,
    ),
    (
        "cover",
        "Magazine",
        "Cover story",
        "Full-bleed cover",
        "#f2eee4",
        "#1b221f",
        "#876223",
        "#6b4a63",
        "full",
        600,
    ),
    (
        "grid",
        "Magazine",
        "Split",
        "Title left, picture right",
        "#f2eee4",
        "#1b221f",
        "#876223",
        "#b9c8e0",
        "split",
        600,
    ),
    (
        "watch",
        "Watching",
        "Watch",
        "The lights go down",
        "#1b211c",
        "#f2eee4",
        "#c9b27a",
        "#5b6e57",
        "full",
        600,
    ),
    # The showroom is a theme a reader may choose (ADR-0134 §1.6): a room after dark, whose ground
    # is the day's own picture laid faint, and whose boards are a flat wall.
    (
        "showroom",
        "Showroom",
        "Showroom",
        "A room after dark: the day's own picture, and a wall of work.",
        "#161c19",
        "#f2ecdc",
        "#d9b451",
        "#8ea294",
        "full",
        600,
    ),
]


def _plan(edition: str = "reading"):
    return next(p for p in load_editions() if p.edition_id == EDITIONS[edition])


def _with_look(look_id: str):
    """The magazine style with the reader's `look` option set to another Look."""
    options = [
        option.model_copy(update={"default": look_id}) if option.option_id == "look" else option
        for option in STYLE.options
    ]
    return STYLE.model_copy(update={"options": options})


def test_the_looks_are_the_gallery_rows() -> None:
    """The owner's spec, exactly: six Looks, their colours, their family and their weight."""
    rows = [
        (
            look.look_id,
            look.group,
            look.name,
            look.sentence,
            look.stock,
            look.ink,
            look.accent,
            look.second,
            look.lead,
            look.weight,
        )
        for look in STYLE.looks
    ]
    assert rows == GALLERY


def test_the_style_states_its_version_and_the_reader_chooses_the_look() -> None:
    """A Look is data, so the style's own version moves; the choice is a StyleOption."""
    assert STYLE.version == "3"
    option = next(one for one in STYLE.options if one.option_id == "look")
    assert option.default == "paper"
    # Watch is a department plane named by `labels['plane.watch.look']`, not a reader choice.
    assert option.values == [look.look_id for look in STYLE.looks if look.look_id != "watch"]


def test_gold_furniture_reads_on_both_stocks() -> None:
    """The labels' size and weight rose one step, and the House accent is tuned to its stock."""
    assert STYLE.types["cover-date"].size_px >= 13
    assert STYLE.types["label"].size_px >= 12
    assert STYLE.types["label"].cut == "newsreader-600-opsz16", "the label's weight rose to 600"
    paper, daylight = STYLE.look("paper"), STYLE.look("daylight")
    assert paper is not None and paper.accent == "#876223"
    assert paper.accent_paper == "#876223"
    assert daylight is not None and daylight.accent == "#70551a"


def test_a_style_without_looks_keeps_its_token_palette() -> None:
    """The field is additive: an older style still loads and resolves its old colours."""
    legacy = STYLE.model_copy(update={"looks": []})
    assert legacy.chosen_look() is None
    resolved = palette(legacy)
    assert resolved.stock == "#ffffff"
    assert resolved.accent == "#000000"
    assert resolved.paper == STYLE.tokens.colours["paper"]
    assert resolved.chalk == STYLE.tokens.colours["chalk"]


def test_the_stated_muted_ink_clears_the_floor_on_both_grounds() -> None:
    """The plan states the mute, so it must read wherever the paper prints it (§6c)."""
    grounds = [
        ("#1b221f", "#f2eee4"),  # House ink on the cream sheet
        ("#1b221f", "#e6d8b6"),  # Daylight ink on the sand stock
        ("#1b221f", "#f9f6ef"),  # Daylight ink on its alabaster paper
        ("#f2eee4", "#1b211c"),  # Watch ink on the one designed dark plane
    ]
    for ink, ground in grounds:
        assert contrast_ratio(muted_ink(ink, ground), ground) >= 4.5


def test_the_mat_is_a_pale_mount_and_not_a_dark_slab() -> None:
    """B1: the mockup's tint is light paper furniture, not the muted ink.

    The composed mat prints as a `rule` primitive; its tone must resolve to a
    pale step of the ground on both grounds, else a whole picture looks mounted
    on a slab (picture-shapes.html `.mat`, DK0471 eye review).
    """
    house = palette(STYLE)
    assert house.mat is not None and house.mat_stock is not None
    assert house.mat != house.soft, "a mat is not the muted ink"
    # The cream sheet's own pale tint, not the old dark house's #e7dfc9.
    tint = [int(house.mat[at : at + 2], 16) for at in (1, 3, 5)]
    target = [int("eae2d4"[at : at + 2], 16) for at in (0, 2, 4)]
    assert all(abs(one - other) <= 8 for one, other in zip(tint, target, strict=True))
    assert 1.0 < contrast_ratio(house.mat, house.paper) < 1.35
    # On the cream cover the mount is the same pale step as on the sheet; only the
    # one designed dark plane (Watching) takes a lighter mount.
    assert 1.0 < contrast_ratio(house.mat_stock, house.stock) < 1.35
    watch = palette(_with_look("watch"))
    assert watch.mat_stock is not None
    assert luminance(watch.mat_stock) > luminance(watch.stock)
    assert 2.5 <= contrast_ratio(watch.mat_stock, watch.stock) <= 8.0


def test_every_look_states_both_mat_slots() -> None:
    """Each Look has two grounds; the mat is resolved for both, never hard-coded."""
    for look in STYLE.looks:
        resolved = palette(_with_look(look.look_id))
        assert resolved.mat is not None and resolved.mat_stock is not None
        assert resolved.mat != resolved.soft
        # A dark stock needs a visible light step; a light stock, like the sheet, needs a
        # quiet tint (Daylight's sand is already 0.69 luminance).
        stock_step = contrast_ratio(resolved.mat_stock, resolved.stock)
        if luminance(resolved.stock) < 0.5:
            assert stock_step >= 2.5
        else:
            assert 1.0 < stock_step < 1.5
        assert contrast_ratio(resolved.mat, resolved.paper) < 1.5


def test_a_style_without_looks_still_states_a_mat() -> None:
    """An older style keeps its token palette and gets the same pale mat."""
    resolved = palette(STYLE.model_copy(update={"looks": []}))
    assert resolved.mat is not None and resolved.mat_stock is not None
    assert contrast_ratio(resolved.mat, resolved.paper) < 1.5


def test_house_is_today_s_palette() -> None:
    """The Paper Look is the House the paper prints today: cream paper, ink and deep gold."""
    resolved = palette(STYLE)
    assert resolved.stock == "#f2eee4"
    assert resolved.chalk == "#1b221f"
    assert resolved.paper == "#f7f4ec"
    assert resolved.ink == "#1b221f"
    assert resolved.accent == "#876223"
    assert resolved.accent_paper == "#876223"


def test_the_watch_plane_is_one_dark_look_named_by_style_data() -> None:
    """Watching owns the one dark ground; the paper names its Look in its labels."""
    look_id = STYLE.labels["plane.watch.look"]
    watch = STYLE.look(look_id)
    assert watch is not None
    assert watch.group == "Watching"
    assert watch.stock == "#1b211c"
    assert contrast_ratio(watch.accent, watch.stock) >= 4.5
    resolved = palette(_with_look(look_id))
    assert resolved.stock == watch.stock
    assert resolved.chalk == watch.ink


def test_daylight_changes_the_resolved_palette_on_a_composed_edition() -> None:
    """One corpus day under House and Daylight: the plans differ, the pages do not."""
    plan = _plan("reading")
    facts = load_facts()
    cuts = cuts_for(STYLE)
    house = compose(style=_with_look("paper"), plan=plan, facts=facts, cuts=cuts)
    daylight = compose(style=_with_look("daylight"), plan=plan, facts=facts, cuts=cuts)
    assert house.palette != daylight.palette
    # ADR-0088 §6d: every Look has two grounds, so the sheet differs from the sand stock.
    assert daylight.palette.paper == "#f9f6ef"
    assert daylight.palette.paper != daylight.palette.stock
    assert house.palette.stock != daylight.palette.stock
    assert house.palette.accent != daylight.palette.accent
    assert len(house.pages) == len(daylight.pages)


def test_the_plan_carries_the_resolved_look_and_no_style() -> None:
    """The palette is resolved once at compose, so a reader loads no Look to draw it."""
    plan = _plan("reading")
    composed = compose(style=_with_look("daylight"), plan=plan, facts=load_facts())
    assert composed.palette == palette(_with_look("daylight"))


def test_the_critic_judges_house_and_daylight_alike() -> None:
    """The Look changes the ink, not the page: the same day earns the same findings."""
    plan = _plan("reading")
    facts = load_facts()
    cuts = cuts_for(STYLE)
    reports = {
        look: critique(
            compose(style=_with_look(look), plan=plan, facts=facts, cuts=cuts),
            plan,
            facts,
            _with_look(look),
        )
        for look in ("paper", "daylight")
    }
    assert reports["paper"].total == reports["daylight"].total
    assert reports["paper"].rules_failed == reports["daylight"].rules_failed


def test_the_type_family_keeps_a_picture_day_on_a_type_cover() -> None:
    """A type Look narrows the chooser: the day still chooses, inside the type covers."""
    plan = _with_lead()
    facts = _lead(picture=True)
    assert first_cover(plan, facts).name == "picture-lead", "the day's own cover is a picture"
    chosen = first_cover(plan, facts, "type")
    assert chosen.name in STYLE.look_families["type"]
    assert chosen.name == "type-only"
    assert cover_shape(plan, facts, "type", STYLE) == "Cover · type only"


def test_a_family_the_day_cannot_draw_falls_back_with_a_reason() -> None:
    """A full Look on a day with no dominating picture cannot draw its family: it says so."""
    style = _with_look("vivid")
    plan = _with_lead()
    facts = _lead(picture=False)
    assert lead_family(style) == "full"
    reason = family_reason(style, plan, facts)
    assert reason is not None
    assert reason.code == "cover.family_fallback"
    assert reason.params["family"] == "full"


def test_house_s_cover_family_states_no_reason() -> None:
    """The House family is the whole paper: it constrains nothing, so it says nothing."""
    assert lead_family(STYLE) == "cover"
    assert family_reason(STYLE, _with_lead(), _lead(picture=True)) is None


def test_the_phone_cover_ends_above_the_folio_it_actually_prints() -> None:
    """The phone's folio wraps to two lines; the cover's list must stop above them.

    Luna's r6 shots caught the list and the extent line running into the folio band. The
    reserved band was one line, so the cover's room must be measured from the folio's real
    height, not its nominal one.
    """
    facts = load_facts()
    phone = next(frame for frame in STYLE.frames if frame.frame_id == "phone")
    cuts = cuts_for(STYLE)
    for edition in EDITIONS:
        plan = _plan(edition)
        page = cover_page(STYLE, plan, facts, cuts, phone, refs={})
        # The folio prints the preset on a cover and the section on a page (ADR §8); the
        # internal shape name is no longer one of its slots.
        foot = folio(STYLE, plan, phone, 1, cuts=cuts, cover=True)
        folio_top = min(p.y_px for p in foot) if foot else phone.height_px
        body = [p for p in page.primitives if p.role != "folio"]
        deepest = max((p.y_px + p.h_px for p in body), default=0)
        assert deepest <= folio_top, (edition, deepest, folio_top)


def test_the_rundown_cover_also_stops_above_the_wrapped_folio() -> None:
    """The no-lead cover is the phone's densest page, and it keeps the same promise."""
    from app.curated.contracts.editorial import Extent

    facts = load_facts()
    phone = next(frame for frame in STYLE.frames if frame.frame_id == "phone")
    cuts = cuts_for(STYLE)
    plan = _plan("heavy").model_copy(
        update={"lead": None, "features": [], "extent": Extent(read=11, watch=0, listen=34)}
    )
    page = cover_page(STYLE, plan, facts, cuts, phone, refs={})
    foot = folio(STYLE, plan, phone, 1, cuts=cuts, cover=True)
    folio_top = min(p.y_px for p in foot) if foot else phone.height_px
    deepest = max(p.y_px + p.h_px for p in page.primitives)
    assert deepest <= folio_top, (deepest, folio_top)
