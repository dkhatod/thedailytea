"""The page between two owners of "a page with room": who classifies an orphan, and by what.

`day-2026-12-01-refetched` p29 (and `day-2026-11-30-refetched` p30) closes a run of briefing
rows with no body words, no end mark, `air: false`, `reasons: []` and `finding: null` — and
637 px of trailing slack, 2.9x the style's own `pour.max_trailing_slack_px` of 220 px, which the
pour recorded (`Page.slack_px`) and never spent. Two owners could have taken the page and one
did not:

- **the ladder could not.** `page_end_hole.page_holes` offers a band only on a page one desk
  owns, because a band spends *that page's own desk's* material; a cross-desk rundown page has
  an empty `Page.desk`, so there is nothing it is entitled to be offered. `unserved` is that
  refusal made data, so the silence is a rule a reader can check rather than an oversight.
- **the critic did, and this test holds it to it.** `critic.rules.space.room` names the page
  `room.unexplained` with the slack px it measured and the floor it measured against, so the
  orphan is a finding by page and by slack today. Nothing in the plan said so, which is why a
  lane reading the record saw silence.

The law (`app.curated.flow.pages.page_air`) reads the same room off the sheet, names the same page.
The three arms below are the ones that cannot be forged: a page built by hand with the defect
and nothing else, the two real nights, and the style row alone moving the answer.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import EndMark, Page, PagePlan, Primitive, TextLine
from app.curated.contracts.style import Style
from app.curated.critic.rules.rule_finding import Context
from app.curated.critic.rules.space import room
from app.curated.flow.pages.page_air import law_share, unstated_air
from app.curated.flow.pages.page_end_hole import page_holes, unserved
from app.curated.styles import load_style, style_document

STYLE = load_style()
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")
FOOT = FRAME.height_px - FRAME.margin_bottom_px

#: The orphan's two numbers, and the two the ladder reads: 637 px of slack under the last row
#: puts the ink's bottom 382 px down a 1123 px sheet, which is 0.66 of the sheet standing empty.
ORPHAN_SLACK_PX = 637
ORPHAN_BOTTOM_PX = FOOT - ORPHAN_SLACK_PX


def _row(bottom: int, group: str = "rundown:desk::027cedc1") -> Primitive:
    """One rundown row: a title and its minutes, a story's id, and no body word under it."""
    return Primitive(
        type="text",
        role="label",
        x_px=74,
        y_px=bottom - 18,
        w_px=306,
        h_px=18,
        cut=STYLE.fonts[STYLE.types["body"].cut].metrics_id,
        size_px=9.0,
        line_px=18.0,
        lines=[TextLine(text="a briefing's last row", width_px=306)],
        item_id="027cedc1-ea8e-4bd6-9613-071920b74269",
        group_id=group,
    )


def _orphan_page(n: int = 5) -> Page:
    """A page whose run has ended, that prints no body word and declares nothing."""
    return Page(
        n=n,
        role="body",
        slack_px=ORPHAN_SLACK_PX,
        desk="",
        air=False,
        primitives=[
            _row(240, "head:page"),
            _row(275),
            Primitive(type="rule", role="rule", x_px=74, y_px=340, w_px=646, h_px=1),
            _row(ORPHAN_BOTTOM_PX),
            Primitive(
                type="text",
                role="folio",
                x_px=340,
                y_px=FOOT + 40,
                w_px=20,
                h_px=14,
                cut=STYLE.fonts[STYLE.types["body"].cut].metrics_id,
                size_px=9.0,
                line_px=14.0,
                lines=[TextLine(text="7", width_px=20)],
            ),
        ],
    )


def _filled_page(n: int = 6) -> Page:
    """The paper's last page, so the law judges the orphan and not the page after it."""
    return Page(
        n=n,
        role="body",
        slack_px=0,
        desk="news",
        primitives=[
            _row(ORPHAN_BOTTOM_PX, "body:0"),
            Primitive(type="rule", role="rule", x_px=74, y_px=FOOT - 2, w_px=646, h_px=1),
            Primitive(
                type="text",
                role="body",
                x_px=74,
                y_px=FOOT - 40,
                w_px=306,
                h_px=40,
                cut=STYLE.fonts[STYLE.types["body"].cut].metrics_id,
                size_px=9.0,
                line_px=20.0,
                lines=[TextLine(text="the last words of the paper", width_px=306)],
                item_id="fff953fb-ee56-4ae2-98ac-aa12adb9fd6f",
                group_id="body:9",
                end_mark=EndMark(size_px=11.0),
            ),
        ],
    )


def _paper(*pages: Page) -> PagePlan:
    return PagePlan.model_construct(
        edition_id="orphan",
        frame_id="a4",
        pages=list(pages),
        printed_bodies={},
        findings=[],
    )


def _context(paper: PagePlan) -> Context:
    editorial = EditorialPlan.model_construct(edition_id="orphan", findings=[], desks=[])
    return Context(plan=paper, editorial=editorial, facts={}, style=STYLE, frame=FRAME)


def _orphan() -> PagePlan:
    return _paper(_orphan_page(), _filled_page())


def test_the_orphan_reds_by_page_and_by_slack_through_the_critic_and_the_ladder_says_why() -> None:
    """One page, three answers, and the numbers that make them checkable.

    The critic names page 5 at 637 px over a 220 px floor — the page and the slack, so a measure
    that read a constant, reported the wrong page or rounded the gap away cannot pass. The
    ladder refuses the page and says so in its own vocabulary, and the law reads the same page
    off the sheet. If `unserved` were reverted to silence (the desk gate folded back into the
    hole predicate) the second assertion fails; if `room` stopped naming the page the first does.
    """
    paper = _orphan()
    rows = room(_context(paper))
    named = {(row.page, row.finding.params["slack_px"]) for row in rows}
    assert named == {(5, ORPHAN_SLACK_PX)}, f"the critic named {named}"
    assert rows[0].finding.code == "room.unexplained"
    assert rows[0].finding.params["floor_px"] == int(STYLE.labels["pour.max_trailing_slack_px"])

    assert page_holes(paper, FRAME, 0.18) == {}, "the ladder served a page nobody owns"
    assert unserved(paper, FRAME, 0.18) == {5: ORPHAN_BOTTOM_PX}

    law = unstated_air(paper.model_dump(mode="json")["pages"], FRAME.height_px, law_share(STYLE))
    assert law == {5: (0.66, ORPHAN_SLACK_PX)}, f"the law reads {law}"


def test_a_page_that_states_its_air_is_the_one_the_critic_lets_go() -> None:
    """The other direction, on the same page: an account is what the rule asks for.

    `page_end.designed_air` is the pour's own statement that the room was kept on purpose, and a
    page that carries it is not a finding — so the rule is reading the account, not the page's
    role or its ink.
    """
    paper = _orphan()
    paper.pages[0].fit.append(FitCode(step=5, code="page_end.designed_air", params={}))
    assert room(_context(paper)) == []


def test_the_style_row_alone_moves_the_law() -> None:
    """Data, not code: moving `page.slack_max_share` moves which pages the law names.

    At the stock 0.25 the orphan's 0.66 of the sheet is over it. Raise the row to 0.70 and the
    same page, with the same ink, is under it — the check reads the row, so a designer who
    accepts a quieter page moves one number.
    """
    pages = _orphan().model_dump(mode="json")["pages"]
    assert law_share(STYLE) == 0.25
    assert set(unstated_air(pages, FRAME.height_px, law_share(STYLE))) == {5}

    document: dict[str, Any] = style_document()
    document["labels"]["page.slack_max_share"] = "0.70"
    quiet = Style.model_validate(document)
    assert law_share(quiet) == 0.70
    assert unstated_air(pages, FRAME.height_px, law_share(quiet)) == {}


def test_the_laws_floor_is_narrower_than_the_pours_trigger_and_the_band_is_43_px() -> None:
    """The docstring's own number, kept mechanical: the two guards disagree by 43 px.

    The law reads a share of the sheet, so its floor at the a4 frame is 0.25 x 1123 = 281 px from
    the page's bottom, which is 281 - 104 = 177 px below the foot. The pour pulls the next
    section in at 220 px. A page between them is over the law with the pour silent, which is the
    one-page disagreement `day-2026-12-01-refetched` p14 records (208 px, 0.278 of the sheet). A
    style that moves either number moves this assertion, and the page it names is the check.
    """
    law_px = round(law_share(STYLE) * FRAME.height_px) - FRAME.margin_bottom_px
    pour_px = int(STYLE.labels["pour.max_trailing_slack_px"])
    assert (law_px, pour_px) == (177, 220)
    assert pour_px - law_px == 43
