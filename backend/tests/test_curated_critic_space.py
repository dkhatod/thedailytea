"""The space rules, one at a time: a plan that must fail and one that must pass.

Where the boxes are: nothing leaves the content area, two texts do not collide or touch, no
text sits on a rule, no empty rectangle is over 160 by 120, the foot slack is one sixth and
in one piece, two columns end within a line, and only a page that may breathe leaves a void.
"""

from __future__ import annotations

from app.curated.contracts.common import FitCode, Reason
from tests.test_curated_critic_fixture import (
    BOTTOM,
    COLS,
    FRAME,
    LEFT,
    PLENTY,
    STYLE,
    TOP,
    World,
    content,
    filled,
    page,
    picture,
    plan_of,
    plenty,
    rule,
    text,
    world_of,
)


def test_frame_reports_a_box_outside_the_content_area() -> None:
    """A box past the margin is off the page's content."""
    bad = world_of([page(1, [text(10, TOP)]), plenty(2)])
    assert bad.codes("frame") == ["frame.outside"]
    good = world_of(PLENTY)
    assert good.codes("frame") == []


def test_overlap_reports_two_texts_that_collide() -> None:
    """Two boxes occupying the same pixels cannot both be read."""
    bad = world_of([page(1, [text(LEFT, TOP), text(LEFT, TOP, w=200)]), plenty(2)])
    assert bad.codes("overlap") == ["overlap.two_boxes"]
    good = world_of(PLENTY)
    assert good.codes("overlap") == []


def test_touch_reports_two_texts_under_eight_pixels_apart_on_one_line() -> None:
    """Page kit §9: two texts on one line closer than 8 px read as one word."""
    apart = [text(LEFT, TOP, w=100), text(LEFT + 104, TOP, w=100)]
    bad = world_of([page(1, apart), plenty(2)])
    assert bad.codes("touch") == ["touch.too_close"]
    roomy = [text(LEFT, TOP, w=100), text(LEFT + 120, TOP, w=100)]
    assert world_of([page(1, roomy), plenty(2)]).codes("touch") == []


def test_rule_reports_a_text_that_sits_on_a_rule() -> None:
    """A rule through a line of text is not a rule."""
    bad = world_of([page(1, [text(LEFT, TOP, w=306), rule(LEFT, TOP + 10)]), plenty(2)])
    assert bad.codes("rule") == ["rule.under_text"]
    good = world_of([page(1, [text(LEFT, TOP, w=306), rule(LEFT, TOP + 40)]), plenty(2)])
    assert good.codes("rule") == []


def test_hole_reports_an_empty_rectangle_over_160_by_120() -> None:
    """Page kit §8: any other empty rectangle inside the content area is a defect."""
    sparse = [page(1, [text(LEFT, TOP)]), plenty(2)]
    rows = world_of(sparse).rows("hole")
    assert [row.code for row in rows] == ["hole.too_large"]
    assert rows[0].page == 1
    assert world_of(PLENTY).codes("hole") == []


def test_hole_excuses_a_page_that_breaches_and_says_so() -> None:
    """`Page.finding` is a recorded limit, not a pass (page kit §9)."""
    sparse = [
        page(1, [text(LEFT, TOP)], finding=Reason(kind="limit", code="fit.quiet_day")),
        plenty(2),
    ]
    assert world_of(sparse).codes("hole") == []


def test_hole_excuses_an_air_page_and_the_last_page() -> None:
    """The cover may breathe, and the end panel fills the last page."""
    cover = page(1, [text(LEFT, TOP)], role="cover", air=True)
    assert world_of([cover, plenty(2)]).codes("hole") == []
    short_last = [plenty(1), page(2, [text(LEFT, TOP)])]
    assert world_of(short_last).codes("hole") == []


def test_slack_reports_a_foot_over_one_sixth_of_the_page() -> None:
    """Page kit §8: slack is lawful up to one sixth of a page and no more."""
    shallow = filled(1, left=TOP + 24 * 25, right=TOP + 24 * 25)
    assert world_of([shallow, plenty(2)]).codes("slack") == ["slack.over_limit"]


def floor_px() -> int:
    """The room the style says a reader notices: above it, a gap and not air (§7.5)."""
    return int(STYLE.labels["pour.max_trailing_slack_px"])


def measured_slack(page_one) -> int:
    """The critic's own foot measure, so a test asserts what the rule measures."""
    from app.curated.critic.geometry import measured_slack as measure

    return measure(FRAME, page_one)


def test_the_paper_s_floor_is_one_number_and_it_is_the_style_s() -> None:
    """The pour chooses with this number and the critic judges with it: one owner, the style.

    A threshold the flow reads from a `.get(..., "220")` default and the critic reads from
    nowhere is a number with no owner; the label is the owner, and both fallbacks are held to
    it here so neither can drift from the data that decides a page's shape.
    """
    from app.curated.critic.rules import space as space_rules
    from app.curated.flow.pour.pour_section import ROOM_FLOOR_PX as flow_floor

    assert STYLE.labels["pour.max_trailing_slack_px"] == str(flow_floor)
    assert flow_floor == space_rules.ROOM_FLOOR_PX


def test_the_paper_s_floor_is_narrower_than_the_one_sixth_law() -> None:
    """Two numbers, two jobs: the law is the widest a foot may be, the floor is the widest
    a foot may be *unexplained*. A floor at or under the law would name nothing."""
    assert STYLE.fit.slack_max_px < floor_px()


def test_room_names_a_foot_past_the_paper_s_own_floor() -> None:
    """§7.5's own words: a room above the style's floor is a gap the reader sees, not air.

    The one-sixth law (`slack.over_limit`) is the widest a foot may lawfully be; the floor is
    the paper's own statement about the room a reader notices, so a page past it owes an
    account, and this rule is the one that asks for it.
    """
    gap = filled(1, left=TOP + 24 * 25, right=TOP + 24 * 25)
    assert floor_px() < gap.slack_px, "the probe stands above the floor"
    rows = world_of([gap, plenty(2)]).rows("room")
    assert [row.code for row in rows] == ["room.unexplained"]
    assert rows[0].page == 1
    assert rows[0].params["slack_px"] == gap.slack_px
    assert rows[0].params["floor_px"] == floor_px()
    assert rows[0].params["cause"] == "foot"


def test_room_names_a_hole_down_one_column_under_a_full_foot() -> None:
    """The owner's A/B ruling (14 December): foot slack alone cannot judge a page.

    The pane the owner rejected had a **smaller** foot than the one he kept and an 83 px hole
    down one column, 46 % more interior air. So a page whose foot is full is still named when
    one column stops for 700 px and the other runs on: material exists that the page could
    have carried, and the foot measure alone says nothing is wrong.
    """
    stack = [text(LEFT, TOP, h=24)]
    stack += [text(LEFT, TOP + 24 * n, h=24) for n in range(30, 37)]
    stack += [text(COLS[1], TOP + 24 * n, h=24) for n in range(0, 37)]
    short = page(1, stack)
    short = short.model_copy(update={"slack_px": measured_slack(short)})
    world = world_of([short, plenty(2)])
    assert world.rows("slack") == [], "the foot is full: the one-sixth law has nothing to say"
    rows = world.rows("room")
    assert [row.code for row in rows] == ["room.unexplained"]
    assert rows[0].params["cause"] == "hole"
    assert rows[0].params["hole_px"] > floor_px()
    assert rows[0].params["slack_px"] == measured_slack(short)


def test_room_excuses_the_page_that_reserved_a_frame_the_run_cannot_serve() -> None:
    """The owner's ruling on absent material: a gap the cache caused is not the paper's.

    `contracts/absence` states `material.picture.absent` per *source*, and a plan composed
    without that pass still holds the frame it reserved: the page's gap is the run's capability,
    not a page that ran short. Read by source identity, never by item — the item's own body
    prints on such a page with no frame at all, so an item-level exemption would excuse the
    page's real room (the 1 Dec paper's pages 22 and 28, both of which print an item whose
    picture the cold cache lacked and neither of which holds a picture).
    """
    from app.curated.contracts.common import Reason
    from tests.test_curated_critic_fixture import picture, plan_of

    url = "https://example.test/p.jpg"
    frame = picture(COLS[0], TOP + 24, 306, 300).model_copy(update={"src": url})
    framed = page(1, [text(LEFT, TOP), frame])
    framed = framed.model_copy(update={"slack_px": measured_slack(framed)})
    world = world_of([framed, plenty(2)])
    assert world.codes("room") == ["room.unexplained"], "the frame is not the offence"
    absent = plan_of([framed, plenty(2)]).model_copy(
        update={
            "findings": [
                Reason(
                    kind="material",
                    code="material.picture.absent",
                    params={"item": "a1", "url": url},
                )
            ]
        }
    )
    assert World(absent, world.editorial, world.facts).codes("room") == [], (
        "a frame the run could not fill is the run's fault, not the page's"
    )


def test_room_excuses_a_page_that_states_what_the_room_is_for() -> None:
    """A page that names its account is not a page that ran short.

    The pour, the end panel and the colophon all leave room on purpose and say so in the
    page's fit record; a page that breathes owns its void; and the edition's own findings
    name a page whose air is designed (`page_end.designed_air`).
    """
    gap = filled(1, left=TOP + 24 * 25, right=TOP + 24 * 25)
    stated = gap.model_copy(
        update={"fit": [FitCode(step=5, code="fit.more_last_page", params={"rows": 6})]}
    )
    assert world_of([stated, plenty(2)]).codes("room") == []
    assert world_of([gap.model_copy(update={"air": True}), plenty(2)]).codes("room") == []
    last = gap.model_copy(update={"n": 2})
    assert world_of([plenty(1), last]).codes("room") == [], "the last page owns its room"
    designed = plan_of([gap, plenty(2)]).model_copy(
        update={
            "findings": [
                Reason(
                    kind="layout",
                    code="page_end.designed_air",
                    params={"item": "a1", "page": 1, "air_share": 0.32, "mark": "end"},
                )
            ]
        }
    )
    world = world_of([gap, plenty(2)])
    assert World(designed, world.editorial, world.facts).codes("room") == []


def test_slack_passes_a_lawful_foot() -> None:
    """A sixth of a page, in one piece, recorded: lawful."""
    lawful = filled(1, left=TOP + 24 * 37, right=TOP + 24 * 37)
    assert lawful.slack_px == 24
    assert world_of([lawful, plenty(2)]).codes("slack") == []


def test_slack_reports_a_record_that_disagrees_with_the_page() -> None:
    """`check.mjs`'s `fit`: the record and the page must say the same thing."""
    page_one = filled(1, left=TOP + 24 * 36, right=TOP + 24 * 36).model_copy(update={"slack_px": 0})
    world = world_of([page_one, plenty(2)])
    assert world.codes("slack") == ["slack.record"]


def test_slack_leaves_a_breathing_page_to_the_air_rule() -> None:
    """A breathing page's foot is `air`'s business, so the one-sixth limit is not its."""
    top, foot = content("cover")
    cover = page(1, [text(LEFT, top)], role="cover", air=True, slack_px=foot - top - 24)
    assert world_of([cover, plenty(2)]).codes("slack") == []


def test_slack_reports_a_short_last_page() -> None:
    """Page kit §8: slack is never lawful on the last page; the panel fills it."""
    assert world_of([plenty(1), filled(2, left=TOP + 24 * 30, right=TOP + 24 * 30)]).codes(
        "slack"
    ) == ["slack.last_page"]


def test_balance_reports_two_columns_that_end_far_apart() -> None:
    """Page kit §11.1: a column that ends early beside a full one leaves a hole."""
    lopsided = filled(1, right=TOP + 24 * 25)
    rows = world_of([lopsided, plenty(2)]).rows("balance")
    assert [row.code for row in rows] == ["balance.columns"]
    assert rows[0].params["differ"] == 13 * 24
    assert world_of(PLENTY).codes("balance") == []


def test_balance_lets_a_column_differ_by_one_line() -> None:
    """The line the pour holds for `Continued on page N` is not an imbalance."""
    held = filled(2, left=BOTTOM - 24)
    held = held.model_copy(update={"continued_on": 3, "slack_px": BOTTOM - (BOTTOM - 24) - 24})
    assert world_of([plenty(1), held, plenty(3)]).codes("balance") == []


def test_air_reports_more_than_two_breathing_pages() -> None:
    """Page kit §9: only the cover and the lead opener may breathe."""
    pages = [
        plenty(1, air=True, section="lead"),
        plenty(2, air=True, section="lead"),
        plenty(3, air=True, section="lead"),
    ]
    assert world_of(pages).codes("air") == ["air.too_many"]


def test_air_reports_a_void_at_the_foot_of_a_breathing_page() -> None:
    """Page kit §9: air is never a gap left at the foot."""
    cover = page(1, [text(LEFT, TOP)], role="cover", air=True)
    assert world_of([cover, plenty(2)]).codes("air") == ["air.void_at_foot"]


def test_air_reports_a_body_page_that_breathes() -> None:
    """`air` is the cover and the lead opener, not a page that ran short."""
    assert world_of([plenty(1, air=True, section="article"), plenty(2)]).codes("air") == [
        "air.not_allowed"
    ]


def test_slack_leaves_the_last_pages_record_to_the_panel() -> None:
    """The last page's room is the end panel's: `slack.last_page` already judges it.
    The pour records 0 there because the panel fills what is left, so comparing that record
    with the ink charges one defect twice.
    """
    short = page(2, [text(LEFT, TOP, w=306, words="the end panel's last line")], slack_px=0)
    assert world_of([plenty(1), short]).codes("slack") == ["slack.last_page"]


def test_slack_leaves_a_breathing_pages_record_to_the_air_rule() -> None:
    """A page that breathes records 0 by design, and its void is `air`'s business."""
    cover = page(
        1,
        [text(LEFT, TOP - 51, w=646, role="masthead", words="The Daily Tea")],
        role="cover",
        air=True,
        slack_px=0,
    )
    assert world_of([cover, plenty(2)]).codes("slack") == []


def test_slack_measures_the_flow_not_the_page_foot_band() -> None:
    """The folio prints in the page foot's band, so it is not flow and cannot fill the foot.

    Every composed page carries a folio at ~34 px above the foot. A page whose flow stops
    87 px short records 87; the measure must agree with that record, and seeing the folio at
    the foot made it report 0 on every such page — 64 findings of noise on the tree.
    """
    _, foot = content("body")
    flow_end = foot - 87
    page_one = page(
        1,
        [
            text(LEFT, TOP, w=306, words="a first line"),
            text(LEFT, flow_end - 24, w=306, words="a last line"),
            text(LEFT, foot - 11, w=306, role="folio", words="1"),
        ],
        slack_px=87,
    )
    assert world_of([page_one, plenty(2)]).codes("slack") == []


def test_slack_treats_a_record_within_a_line_as_the_same_foot() -> None:
    """The plan cannot see the glue after its last part, so a record within a line agrees."""
    lawful = filled(1, left=TOP + 24 * 37, right=TOP + 24 * 37)
    assert lawful.slack_px == 24
    glued = lawful.model_copy(update={"slack_px": 33})
    assert world_of([glued, plenty(2)]).codes("slack") == []
    far = lawful.model_copy(update={"slack_px": 80})
    assert world_of([far, plenty(2)]).codes("slack") == ["slack.record"]


def test_the_folio_prints_in_the_page_foots_own_band() -> None:
    """Page kit §2 gives the page foot its own band, and the folio is allowed in it.
    The critic charges the flow's box for everything else, so a folio under the flow is not
    an escape; a folio off the page or past the margins still is.
    """
    _, foot = content("body")
    folio = text(LEFT, foot + 40, role="folio", words="The Daily Tea")
    assert world_of([page(1, [folio, text(LEFT, TOP)]), plenty(2)]).codes("frame") == []
    off_page = text(LEFT, FRAME.height_px - 4, role="folio", words="The Daily Tea")
    assert world_of([page(1, [off_page]), plenty(2)]).codes("frame") == ["frame.outside"]
    in_the_margin = text(4, foot + 40, role="folio", words="The Daily Tea")
    assert world_of([page(1, [in_the_margin]), plenty(2)]).codes("frame") == ["frame.outside"]


def test_a_body_text_in_the_foot_band_is_still_outside_the_content() -> None:
    """The band is the folio's, not anyone's: prose under the flow is the defect it was."""
    _, foot = content("body")
    prose = text(LEFT, foot + 40, words="a line under the flow")
    assert world_of([page(1, [prose]), plenty(2)]).codes("frame") == ["frame.outside"]


def test_furniture_reports_a_cover_line_over_its_folio() -> None:
    """Page kit §2: "Nothing else may enter this band."
    A cover's last line laid on its page number is the defect a screenshot showed and no
    test caught: every other rule judges the flow, and the cover's line is inside the
    cover's own box.
    """
    _, foot = content("cover")
    folio = [
        text(LEFT, foot - 11, role="folio", words="The Daily Tea"),
        text(COLS[1], foot - 11, role="folio", words="1"),
    ]
    cover = page(
        1, [*folio, text(LEFT, foot - 14, w=306, words="31 minutes to read now")], role="cover"
    )
    assert world_of([cover, plenty(2)]).codes("furniture") == ["furniture.overprint"]
    clean = page(
        1, [*folio, text(LEFT, foot - 40, w=306, words="31 minutes to read now")], role="cover"
    )
    assert world_of([clean, plenty(2)]).codes("furniture") == []


def test_furniture_reports_a_body_line_in_the_running_heads_band() -> None:
    """The head's band is the head's: a line of the flow printed into it covers the head."""
    head = [
        text(LEFT, TOP - 51, w=323, role="label", words="To read"),
        text(COLS[1], TOP - 51, w=323, role="label", words="14 min read"),
        rule(LEFT, TOP - 16, w=FRAME.content_px),
    ]
    over = page(1, [*head, text(LEFT, TOP - 40, words="a line of the flow")])
    assert world_of([over, plenty(2)]).codes("furniture") == ["furniture.overprint"]
    under = page(1, [*head, text(LEFT, TOP, words="a line of the flow")])
    assert world_of([under, plenty(2)]).codes("furniture") == []


def test_furniture_leaves_the_covers_own_top_alone() -> None:
    """The cover prints no running head, so the top of its page is its own (page kit §7.6)."""
    masthead = page(
        1, [text(LEFT, TOP - 51, w=646, role="masthead", words="The Daily Tea")], role="cover"
    )
    assert masthead.primitives  # the masthead stands in the band a body page's head uses
    assert world_of([masthead, plenty(2)]).codes("furniture") == []


def test_furniture_finds_a_picture_laid_over_the_folio() -> None:
    """Art is not exempt: a picture that reaches the foot band is over the page number."""
    _, foot = content("body")
    folio = [text(LEFT, foot - 11, role="folio", words="1")]
    page_one = page(1, [*folio, picture(LEFT, foot - 60, w=306, h=80)])
    assert world_of([page_one, plenty(2)]).codes("furniture") == ["furniture.overprint"]


def test_air_lets_a_back_cover_breathe() -> None:
    """Page kit §7.6: the end panel may take a page of its own, and that page may breathe."""
    pages = [
        plenty(1, role="cover", air=True),
        plenty(2, section="lead", air=True),
        plenty(3, section="end", air=True),
    ]
    assert world_of(pages).codes("air") == []
    pages[2] = plenty(3, section="lead", air=True)
    assert "air.too_many" in world_of(pages).codes("air")


def test_frame_judges_a_cover_against_its_own_inset() -> None:
    """Page kit §7.6: the cover prints no running head, so its content starts higher.
    The inset is the style's data (`Frame.insets`, keys = page roles), so the critic reads
    the same number the pour does and no cover primitive is charged to the margins.
    """
    cover = page(1, [text(LEFT, 56)], role="cover", air=True)
    assert world_of([cover, plenty(2)]).codes("frame") == []
    higher = page(1, [text(LEFT, 50)], role="cover", air=True)
    assert world_of([higher, plenty(2)]).codes("frame") == ["frame.outside"]
    bare = STYLE.model_copy(
        update={
            "frames": [
                frame.model_copy(update={"insets": {}})
                if frame.frame_id == FRAME.frame_id
                else frame
                for frame in STYLE.frames
            ]
        }
    )
    assert world_of([cover, plenty(2)], style=bare).codes("frame") == ["frame.outside"]


def test_the_end_panel_is_judged_inside_the_back_covers_box() -> None:
    """The plan calls the back cover a body page and names its section `end`.
    The style's back-cover inset is the box it prints in (page kit §7.6), so the end
    panel's deeper foot is not charged to the body's margins.
    """
    _, foot = content("body", "end")
    deep = foot - 30  # below the body's foot, inside the back cover's
    back = page(2, [text(LEFT, deep)], role="body", section="end")
    assert world_of([plenty(1), back]).codes("frame") == []
    body = page(2, [text(LEFT, deep)], role="body", section="lead")
    assert world_of([plenty(1), body]).codes("frame") == ["frame.outside"]


def test_the_plan_names_the_back_cover_as_a_role_too() -> None:
    """`PageRole` has `back-cover`, so the newer plan needs no section heuristic."""
    _, foot = content("body")
    deep = foot + 20  # below the body's foot, inside the back cover's
    back = page(2, [text(LEFT, deep)], role="back-cover")
    assert world_of([plenty(1), back]).codes("frame") == []
    body = page(2, [text(LEFT, deep)], role="body")
    assert world_of([plenty(1), body]).codes("frame") == ["frame.outside"]
