"""The space rules, one at a time: a plan that must fail and one that must pass.

Where the boxes are: nothing leaves the content area, two texts do not collide or touch, no
text sits on a rule, no empty rectangle is over 160 by 120, the foot slack is one sixth and
in one piece, two columns end within a line, and only a page that may breathe leaves a void.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from tests.test_curated_critic_fixture import (
    BOTTOM,
    COLS,
    FRAME,
    LEFT,
    PLENTY,
    STYLE,
    TOP,
    content,
    filled,
    page,
    picture,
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
