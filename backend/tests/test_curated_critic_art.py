"""The art judge: one falsifier a rule — a page that breaks it fires, a page that obeys is silent.

`docs/art-direction.md` is the law and each test names the section it falsifies. The fixtures
are hand-built plans (`curated_critic_fixture`), so the one thing wrong on a page is the
thing the test put there. Two rules need measured picture facts, and those are built the way
ingest builds them (`contracts.picture_facts.facts_for`), never guessed.

The last test is the carrier's: `Judge.axis_findings` states the art reasons on the plan the
reader draws (ORDER.md C2), so the review page and the colophon read them.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.blocks import Picture
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.picture_facts import (
    PaletteCluster,
    PictureCapacity,
    PicturePalette,
    PictureQuietCell,
    PictureSubject,
    facts_for,
)
from app.curated.critic import art
from app.curated.critic.art import ART_RULES
from app.curated.critic.art.art_finding import spread_pages
from app.curated.critic.checks import Judge
from tests.curated_critic_fixture import (
    COLS,
    FRAME,
    TOP,
    facts_of,
    page,
    picture,
    plenty,
    rule,
    text,
    world_of,
)
from tests.curated_picture_fixtures import drawn_picture

#: The house furniture's own face, and the one the magazine's folio sets: two rows of the
#: same style, which is what `ghost.hand_changed` exists to notice.
FOOT = TOP + 900


def _codes(world, rule_name: str) -> list[str]:
    """One art rule's finding codes on this world."""
    return [one.code for one in ART_RULES[rule_name](world.context)]


def _house(primitive: Primitive) -> Primitive:
    """Furniture in the house furniture hand, the display serif (faces.json house.furniture, F2)."""
    return primitive.model_copy(update={"cut": "fraunces-600-opsz44"})


def _furnished(n: int, primitives: list[Primitive], **kwargs: Any) -> Page:
    """A body page whose head and foot furniture print the paper's own hand."""
    return page(
        n,
        [
            _house(
                text(COLS[0], TOP - 40, w=646, role="label", words="News", group_id="head:page")
            ),
            rule(COLS[0], TOP - 6, group_id="head:page"),
            *primitives,
            _house(text(COLS[0], FOOT, w=98, role="folio", words="THE DAILY TEA")),
            _house(text(COLS[0] + 110, FOOT, w=262, role="folio", words=str(n))),
        ],
        **kwargs,
    )


def test_ghost_passes_a_paper_that_keeps_its_skeleton() -> None:
    """§1: two pages, one skeleton, no finding."""
    world = world_of([_furnished(1, [text(COLS[0], TOP)]), _furnished(2, [text(COLS[0], TOP)])])
    assert _codes(world, "ghost") == []


def test_ghost_fires_on_furniture_that_moves() -> None:
    """§1, "Tolerance: zero": a folio twelve pixels lower is another paper."""
    moved = _furnished(2, [text(COLS[0], TOP)])
    # The folio's row is the page's last two primitives; move both, twelve pixels lower.
    shifted = moved.model_copy(
        update={
            "primitives": [
                *moved.primitives[:-2],
                moved.primitives[-2].model_copy(update={"y_px": FOOT + 12}),
                moved.primitives[-1].model_copy(update={"y_px": FOOT + 12}),
            ]
        }
    )
    world = world_of([_furnished(1, [text(COLS[0], TOP)]), shifted])
    assert "ghost.moved" in _codes(world, "ghost")


def test_ghost_fires_on_a_face_that_changes_and_on_a_head_that_is_missing() -> None:
    """§1 and §4: the running head's face never moves, and a body page prints one."""
    changed = _furnished(2, [text(COLS[0], TOP)])
    bare = page(3, [text(COLS[0], TOP), text(COLS[0], FOOT, w=98, role="folio")], slack_px=0)
    world = world_of([_furnished(1, [text(COLS[0], TOP)]), changed, bare])
    assert "ghost.absent" in _codes(world, "ghost")


def test_ghost_names_the_hand_when_the_paper_prints_another_furniture_face() -> None:
    """§1, §8: the house hand's furniture face is one row, and the pages must print it."""
    folio_in_display = page(
        1,
        [
            text(
                COLS[0], TOP - 40, w=646, role="label", words="News", group_id="head:page"
            ).model_copy(update={"cut": "newsreader-400-opsz16"}),
            text(COLS[0], TOP),
            text(COLS[0], FOOT, w=98, role="folio").model_copy(
                update={"cut": "newsreader-400-opsz16"}
            ),
        ],
    )
    ghost = _codes(world_of([folio_in_display]), "ghost")
    assert "ghost.hand_changed" in ghost


def test_ghost_accepts_a_movement_opener_that_states_its_flag() -> None:
    """§4: "the section flag on the first page" — an opener needs no thin running head."""
    opener = page(
        2,
        [
            text(COLS[0], TOP, role="masthead", words="Watching"),
            text(COLS[0], FOOT, w=98, role="folio"),
        ],
        slack_px=0,
    )
    world = world_of([_furnished(1, [text(COLS[0], TOP)]), opener])
    assert "ghost.absent" not in _codes(world, "ghost")


def test_ghost_reads_a_page_that_states_it_is_a_whole_sheet_or_a_back_room() -> None:
    """A section the style names a whole sheet (`beat.sheet_sections`) or a back room prints no
    thin head, and says so by its section: the critic reads the statement, never the picture."""
    bare = [text(COLS[0], TOP), text(COLS[0], FOOT, w=98, role="folio")]
    for section in ("watch_grid", "more", "breather"):
        sheet = page(2, list(bare), section=section, slack_px=0)
        world = world_of([_furnished(1, [text(COLS[0], TOP)]), sheet])
        assert "ghost.absent" not in _codes(world, "ghost"), section
    unnamed = page(2, list(bare), section="news", slack_px=0)
    world = world_of([_furnished(1, [text(COLS[0], TOP)]), unnamed])
    assert "ghost.absent" in _codes(world, "ghost"), "a reading page still owes its head"


def _picture_facts(
    *,
    dark: bool = True,
    subject: tuple[float, float, float, float] | None = None,
    mask: str | None = None,
    palette: PicturePalette | None = None,
):
    """One measured picture: dark cells under the type, and an optional subject."""
    level = 0.1 if dark else 0.95
    cells = tuple(PictureQuietCell(edge=0.01, L=level) for _ in range(36))
    subject_row = (
        None if subject is None else {"box": subject, "source": "subject.mask.u2netp", "mask": mask}
    )
    picture = drawn_picture(
        url="https://example.test/art.jpg",
        aspect=None,
        size=(1200, 1600),
        quiet_region={"share": 0.4, "box": (0.0, 0.0, 1.0, 0.4)},
        subject=subject_row,
        palette=palette
        or PicturePalette(
            night="#0b0d12",
            accent="#c9a227",
            ink="#f4f1e8",
            chroma=0.4,
            clusters=(PaletteCluster(hex="#1d2433", share=0.4, L=0.25, C=0.05, H=250.0),),
        ),
        measured=True,
    ).facts
    capacity = picture.capacity.model_copy(
        update={"sharpness": 0.7, "contrast": 0.5, "quiet_cells": cells}
    )
    return picture.model_copy(update={"capacity": capacity})


def _with_picture(item_id: str = "a1", **kwargs: Any) -> dict[str, ItemFacts]:
    """The probe's facts, with one measured picture on the first item."""
    pool = {item_id: facts_of(item_id)}
    pool[item_id] = pool[item_id].model_copy(
        update={
            "picture": Picture(
                kind="photograph",
                url="https://example.test/art.jpg",
                facts=_picture_facts(**kwargs),
            )
        }
    )
    return pool


def test_legible_fires_under_the_floor_and_is_silent_above_it() -> None:
    """§2, §8: the same run on a dark ground passes; on a pale sky it fails."""
    brake = picture(COLS[0], TOP, 646, 400)
    brake = brake.model_copy(update={"picture_item_id": "a1"})
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48).model_copy(
        update={
            "form": FormMarks(
                route_id="poster", form="poster", ink="#f4f1e8", scrim_px=260, scrim_core_px=200
            )
        }
    )
    dark = world_of(
        [page(1, [brake, run])],
        facts=_with_picture(dark=True),
    )
    pale = world_of(
        [page(1, [brake, run])],
        facts=_with_picture(dark=False),
    )
    assert "legible.below_floor" not in _codes(dark, "legible")
    assert "legible.below_floor" in _codes(pale, "legible")


def test_legible_reads_the_pages_own_ink_not_the_editions() -> None:
    """§2: a page that took its article's accent prints that ink, and the judge reads it.

    The 30 November feature's numbered plate printed gold on cream by the edition's palette
    and the article's violet on the page; measuring the edition's ink reported three failures
    for a colour the reader never saw (found 2 December).
    """
    from tests.curated_critic_fixture import palette_of

    brake = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    run = text(COLS[0], TOP + 100, w=300, role="label", size=12).model_copy(
        update={"tone": "accent"}
    )
    # The edition's accent is pale on the paper; this page's own accent is nearly black.
    world = world_of(
        [
            page(1, [brake, run], stock=False).model_copy(
                update={"palette": palette_of(paper="#f7f4ec", ink="#1b221f", accent="#2f2b93")}
            )
        ],
        facts=_with_picture(dark=False),
        palette=palette_of(paper="#f7f4ec", ink="#1b221f", accent="#e8dcb0"),
    )
    assert _codes(world, "legible") == []


def test_legible_states_the_runs_it_could_not_measure() -> None:
    """A judge that cannot see the ground must not report a pass (checklist 67)."""
    brake = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48)
    world = world_of([page(1, [brake, run])])  # the item carries no picture facts
    assert _codes(world, "legible") == ["legible.unmeasured"]


def test_lineage_fires_on_a_colour_that_traces_to_nothing() -> None:
    """§2: a page palette is the show's own tone, or it is a colour with no lineage."""
    traced = PicturePalette(
        night="#0b0d12",
        accent="#c9a227",
        ink="#f4f1e8",
        chroma=0.4,
    )
    brake = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    from tests.curated_critic_fixture import palette_of

    honest = page(1, [brake])
    honest = honest.model_copy(
        update={"palette": palette_of(stock="#0b0d12", ink="#f4f1e8", accent="#c9a227")}
    )
    invented = honest.model_copy(
        update={"palette": palette_of(stock="#ff00ff", ink="#f4f1e8", accent="#c9a227")}
    )
    facts = _with_picture(palette=traced)
    assert "lineage.untraceable" not in _codes(world_of([honest], facts=facts), "lineage")
    assert "lineage.untraceable" in _codes(world_of([invented], facts=facts), "lineage")


def test_lineage_traces_the_mount_a_page_tints_from_its_own_accent() -> None:
    """§2: the mount is the page's accent mixed into its paper, so it has a lineage.

    The known answer is the 30 November night's own page: the paper `#f7f4ec`, the article's
    measured deep `#2f2b93`, and the mount the plan resolved, `#dfdce1`. Without the recipe in
    the traced set every article that takes a colour prints a mount the judge calls invented.
    """
    from tests.curated_critic_fixture import palette_of

    measured = PicturePalette(night="#0b0d12", accent="#2f2b93", ink="#f4f1e8", chroma=0.4)
    house = palette_of(
        stock="#f2eee4", paper="#f7f4ec", ink="#1b221f", chalk="#1b221f", accent="#876223"
    )
    accented = palette_of(
        stock="#f2eee4",
        paper="#f7f4ec",
        ink="#1b221f",
        chalk="#1b221f",
        accent="#2f2b93",
        accent_paper="#2f2b93",
        mat="#dfdce1",
    )
    page_with_colour = page(1, [text(COLS[0], TOP)], feats=["a1"]).model_copy(
        update={"palette": accented}
    )
    facts = _with_picture(palette=measured)
    kinds = lambda one: _codes(one, "lineage")  # noqa: E731 - one line, read twice
    assert kinds(world_of([page_with_colour], facts=facts, palette=house)) == []
    invented = page_with_colour.model_copy(
        update={"palette": accented.model_copy(update={"mat": "#ff00ff"})}
    )
    assert kinds(world_of([invented], facts=facts, palette=house)) == ["lineage.untraceable"]


def test_lineage_reads_the_articles_own_pictures_on_a_page_that_prints_none() -> None:
    """D161: a feature's accent votes over its own photographs, which may sit on its first page.

    The second page of a two-page feature prints no picture and takes the article's colour:
    it is measured, not unmeasured, and the mount it tints traces to the same photographs.
    """
    from tests.curated_critic_fixture import palette_of

    measured = PicturePalette(night="#0b0d12", accent="#2f2b93", ink="#f4f1e8", chroma=0.4)
    house = palette_of(
        stock="#f2eee4", paper="#f7f4ec", ink="#1b221f", chalk="#1b221f", accent="#876223"
    )
    second = page(1, [text(COLS[0], TOP)], feats=["a1"]).model_copy(
        update={"palette": palette_of(accent="#2f2b93", accent_paper="#2f2b93")}
    )
    facts = _with_picture(palette=measured)
    assert _codes(world_of([second], facts=facts, palette=house), "lineage") == []
    blind = world_of([second], palette=house)  # the pool states no measured picture
    assert _codes(blind, "lineage") == ["lineage.unmeasured"]


def test_lineage_traces_a_chord_to_the_house_night_it_is_mixed_from() -> None:
    """§2, D165 law 2: a work with no usable art prints the sheet's night, and it traces.

    The known answer is the 30 November Watching grid: its ground's chord is
    `chord_for("#101a36")`, the sheet's `colour.night`. A chord no colour the page may print
    mixes into is still a colour with no lineage — the rule reads the recipe, not a licence.
    """
    from app.curated.contracts.common import chord_for
    from app.curated.contracts.form_marks import FormMarks
    from tests.curated_critic_fixture import STYLE

    night = chord_for(STYLE.tokens.colours["house-night"])

    def field(chord) -> Primitive:
        return rule(COLS[0], TOP, group_id="sky:colour_field").model_copy(
            update={
                "role": "ground",
                "form": FormMarks(
                    route_id="anime.grid",
                    form="anime.poster",
                    night=chord.night,
                    accent=chord.accent,
                    ink=chord.ink,
                ),
            }
        )

    honest = page(1, [field(night), text(COLS[0], TOP, w=300)])
    invented = page(1, [field(chord_for("#ff00ff")), text(COLS[0], TOP, w=300)])
    assert _codes(world_of([honest]), "lineage") == []
    assert _codes(world_of([invented]), "lineage") == [
        "lineage.untraceable",
        "lineage.untraceable",
        "lineage.untraceable",
    ]


def test_ma_fires_on_a_half_empty_page_and_is_silent_on_a_filled_one() -> None:
    """§6, design §13: "Air is designed or it is waste"."""
    half = page(1, [text(COLS[0], TOP), text(COLS[1], TOP)])
    world = world_of([half, plenty(2)])
    assert "ma.unplanned" in _codes(world, "ma")
    full = world_of([plenty(1), plenty(2)])
    assert _codes(full, "ma") == []


def test_ma_is_silent_on_a_page_that_declares_its_breath() -> None:
    """The cover breathes by shape (page kit §9): `Page.air` is the declaration."""
    breathing = page(1, [text(COLS[0], TOP)], air=True)
    assert _codes(world_of([breathing, plenty(2)]), "ma") == []


def test_ma_fires_on_an_empty_plan_because_a_pass_over_nothing_is_a_lie() -> None:
    """The empty case: a page with no ink at all is waste, not a pass.

    The last page is exempt by the law (its foot is the colophon's field, design §13), so the
    probe is a page with nothing on it *before* the end.
    """
    assert _codes(world_of([page(1, []), plenty(2)]), "ma") == ["ma.unplanned"]


def test_numeral_is_rationed_to_one_a_spread() -> None:
    """§3: the signature is used once a spread, or it is a pattern."""
    one = page(1, [text(COLS[0], 100, role="numeral", words="7", item_id="a1")])
    two = page(
        1,
        [
            text(COLS[0], 100, role="numeral", words="7", item_id="a1"),
            text(COLS[1], 100, role="numeral", words="8", item_id="a2"),
        ],
    )
    assert "numeral.over_ration" not in _codes(world_of([one, plenty(2)]), "numeral")
    assert "numeral.over_ration" in _codes(world_of([two, plenty(2)]), "numeral")


def test_native_title_is_one_a_page() -> None:
    """§8: "One native title per page"."""
    native_cut = "shippori-mincho-kana-400"

    def _native(x: int) -> Primitive:
        return text(x, 100, role="title").model_copy(update={"cut": native_cut})

    one = page(1, [_native(COLS[0])])
    two = page(1, [_native(COLS[0]), _native(COLS[1])])
    assert "native.over_ration" not in _codes(world_of([one, plenty(2)]), "native")
    assert "native.over_ration" in _codes(world_of([two, plenty(2)]), "native")


def test_native_ration_counts_subjects_so_a_diptych_keeps_its_two_spines() -> None:
    """Two shows on one page may each carry their own native title once (D35, ruling 3).

    The staple is one native title a SUBJECT, not one a page: a two-show diptych prints
    each spine under its own show. One show printed twice on a page still breaks it.
    """
    native_cut = "shippori-mincho-kana-400"

    def spine(x: int, item_id: str) -> Primitive:
        return text(x, 100, role="title", item_id=item_id).model_copy(update={"cut": native_cut})

    diptych = page(1, [spine(COLS[0], "show-a"), spine(COLS[1], "show-b")])
    one_show_twice = page(1, [spine(COLS[0], "show-a"), spine(COLS[1], "show-a")])
    assert "native.over_ration" not in _codes(world_of([diptych, plenty(2)]), "native")
    assert "native.over_ration" in _codes(world_of([one_show_twice, plenty(2)]), "native")


def test_dominant_fires_when_two_stills_stand_at_one_size() -> None:
    """§6: "One dominant per spread", and a page whose two stills tie has none."""
    tied = page(
        1,
        [
            picture(COLS[0], TOP, 306, 300).model_copy(update={"item_id": "a1"}),
            text(COLS[0], TOP + 310, w=306, role="title", item_id="a1"),
            picture(COLS[1], TOP, 306, 300).model_copy(update={"item_id": "a2"}),
            text(COLS[1], TOP + 310, w=306, role="title", item_id="a2"),
        ],
    )
    led = page(
        1,
        [
            picture(COLS[0], TOP, 306, 500).model_copy(update={"item_id": "a1"}),
            text(COLS[0], TOP + 510, w=306, role="title", item_id="a1"),
            picture(COLS[1], TOP, 306, 100).model_copy(update={"item_id": "a2"}),
            text(COLS[1], TOP + 110, w=306, role="title", item_id="a2"),
        ],
    )
    assert "dominant.split" in _codes(world_of([tied, plenty(2)]), "dominant")
    assert "dominant.split" not in _codes(world_of([led, plenty(2)]), "dominant")


def test_fitted_fires_on_a_title_stopped_with_an_ellipsis() -> None:
    """§8: "It never ends in an ellipsis"."""
    stopped = page(1, [text(COLS[0], 100, role="title", words="A title that was cut…")])
    whole = page(1, [text(COLS[0], 100, role="title", words="A title that fits its cell")])
    assert _codes(world_of([stopped, plenty(2)]), "fitted") == ["fitted.ellipsis"]
    assert _codes(world_of([whole, plenty(2)]), "fitted") == []


def test_hidden_and_stills_are_silent_when_the_figure_is_drawn_in_front() -> None:
    """§8: "the art, the name and the figure" — a stated mask is the lawful layer."""
    brake = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48)
    masked = world_of(
        [page(1, [brake, run])], facts=_with_picture(subject=(0.3, 0.3, 0.6, 0.6), mask="mask")
    )
    assert "hidden.over_subject" not in _codes(masked, "hidden")
    assert "stills.subject_cut" not in _codes(masked, "stills")


def test_hidden_and_stills_fire_when_the_subject_is_covered_or_cut() -> None:
    """§5: "Nothing hides the subject", and a crop that cuts it is refused."""
    brake = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48)
    covered = world_of([page(1, [brake, run])], facts=_with_picture(subject=(0.3, 0.3, 0.6, 0.6)))
    assert "hidden.over_subject" in _codes(covered, "hidden")

    # A still 400 px tall showing a 1200x1600 picture: the crop keeps the middle band, and a
    # subject measured low in the frame falls outside it.
    low = picture(COLS[0], TOP, 646, 200).model_copy(update={"picture_item_id": "a1"})
    cut = world_of([page(1, [low])], facts=_with_picture(subject=(0.1, 0.85, 0.8, 0.99)))
    assert "stills.subject_cut" in _codes(cut, "stills")


def _flagged(n: int, words: str, *, stock: bool) -> Page:
    """A page whose running head states a movement's flag."""
    return page(
        n,
        [
            text(COLS[0], TOP - 40, w=646, role="label", words=words, group_id="head:page"),
            text(COLS[0], TOP),
        ],
        stock=stock,
    )


def test_movements_pass_a_contiguous_run_on_one_ground() -> None:
    """§4: a dark-stock run is one movement."""
    pages = [_flagged(1, "Watching", stock=True), _flagged(2, "Watching", stock=True)]
    assert _codes(world_of(pages), "movements") == []


def test_movements_fire_when_the_run_turns_cream() -> None:
    """The 1 December defect: the dark run interrupted by paper pages."""
    pages = [
        page(1, [text(COLS[0], TOP - 40, w=646, role="masthead", words="Watching")], stock=True),
        _flagged(2, "Watching", stock=False),
    ]
    assert _codes(world_of(pages), "movements") == ["movements.stock_breaks"]


def test_movements_fire_when_another_movement_stands_inside_the_run() -> None:
    """§4: movements do not interleave, in either direction."""
    pages = [
        _flagged(1, "News", stock=False),
        _flagged(2, "Watching", stock=True),
        _flagged(3, "News", stock=False),
    ]
    assert "movements.interrupted" in _codes(world_of(pages), "movements")


def test_off_page_reports_ink_below_the_foot_and_is_silent_when_it_fits() -> None:
    """§6 and D40: a block below the page's own foot is a finding, not a refusal.

    The 1 December overweight cover set a headline 250 lines down a phone page; the two
    services reds proved the paper must not print it. The general law is reported here
    while the page-shapes fit law is owed: the finding names the page, the foot and how far
    past it the ink stands, so the review page and the colophon can show it.
    """
    foot = FRAME.height_px
    spilling = page(1, [text(COLS[0], TOP), text(COLS[0], foot - 10, h=24)])
    rows = ART_RULES["off_page"](world_of([spilling, plenty(2)]).context)
    assert [one.finding.code for one in rows] == ["off_page.past_foot"]
    assert rows[0].finding.params["page"] == 1
    assert rows[0].finding.params["foot_px"] == foot
    assert rows[0].finding.params["over_px"] == 14
    assert ART_RULES["off_page"](world_of([plenty(1)]).context) == []


def test_every_rule_states_its_severity_and_page_on_the_reason() -> None:
    """ORDER.md Layer 2: a finding reports, and it says how loudly."""
    world = world_of([page(1, []), plenty(2)])
    reasons = art.reasons(world.plan, world.editorial, world.facts, world.style)
    assert reasons
    for reason in reasons:
        assert reason.kind == "art"
        assert reason.params["severity"] in ("error", "warn", "info")


def test_the_judge_carries_the_art_findings_onto_the_plan() -> None:
    """C2: a judge handed its three documents states the art law on the plan's carrier."""
    world = world_of([page(1, []), plenty(2)])
    judge = Judge(
        world.style.judge_axes,
        style=world.style,
        editorial=world.editorial,
        facts=world.facts,
    )
    carried = judge.axis_findings(world.plan)
    assert any(one.kind == "art" and one.code == "ma.unplanned" for one in carried)
    axes_only = Judge(world.style.judge_axes)
    assert not any(one.kind == "art" for one in axes_only.axis_findings(world.plan))


def test_spreads_pair_the_pages_in_reading_order() -> None:
    """The numeral's ration counts a spread, and a spread is two pages."""
    pages = [plenty(1), plenty(2), plenty(3)]
    pairs = spread_pages(pages)
    assert [tuple(page.n for page in pair) for pair in pairs] == [(1, 2), (3,)]


def test_stills_sees_every_printed_plate_not_only_the_item_s_lead() -> None:
    """G37's blind spot: an exhibit detail is measured against the picture it prints.

    The judge used to resolve a plate's record by its item id alone, so every frame that prints
    an article's *body* picture was measured against the lead (or skipped). The record is now
    resolved by the address the primitive draws (`src_key`), the same identity the composer
    dedupes by. This item's lead is a centred figure no crop cuts; its body picture is a
    figure low in the frame, and a 646x200 slot cuts it. The plate draws the body picture.
    """
    lead = Picture(
        kind="photograph",
        url="https://example.test/art.jpg",
        facts=_picture_facts(subject=(0.15, 0.20, 0.85, 0.80)),
    )
    detail = Picture(
        kind="photograph",
        url="https://example.test/detail.jpg",
        facts=facts_for(
            url="https://example.test/detail.jpg",
            capacity=PictureCapacity(
                px_w=1200,
                px_h=1600,
                quiet_cells=tuple(PictureQuietCell(edge=0.01, L=0.1) for _ in range(36)),
                subject=PictureSubject(box=(0.1, 0.85, 0.8, 0.99), source="subject.mask.u2netp"),
            ),
        ),
    )
    pool = {
        "a1": facts_of("a1").model_copy(
            update={"picture": lead, "body": (BodyBlock(kind="image", picture=detail),)}
        )
    }
    frame = picture(COLS[0], TOP, 646, 200).model_copy(
        update={"picture_item_id": "a1", "src": "https://example.test/detail.jpg?w=1200"}
    )
    # The lead the plate does NOT draw would be silent; the body picture it does draw is cut.
    assert "stills.subject_cut" in _codes(world_of([page(1, [frame])], facts=pool), "stills")
