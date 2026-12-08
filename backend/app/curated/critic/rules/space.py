"""The rules about space: where a page's boxes are, and what a gap there means.

Page kit §8 and §11 rewrite four of `check.mjs`'s rows for columns: a hole is any empty
rectangle over 160 by 120 inside the content area, slack is lawful only at the foot, in one
piece and up to one sixth, two columns end within a line, and only the cover, the lead
opener and a back cover may breathe. The rest are `check.mjs`'s own rows: nothing leaves
the content area, two texts do not collide, two on one line are not under 8 px apart, no
text sits on a rule, and the fit record agrees with the page it describes. One rule is the
page kit's and not the judge's: nothing but the running head prints in the head band and
nothing but the folio in the foot band (§2), which `check.mjs` never had a row for.
"""

from __future__ import annotations

from app.curated.contracts.page_plan import Page

from ..geometry import (
    END_MARK,
    FOLIO_ROLE,
    GRID_PX,
    HOLE_MAX,
    OUTSIDE_PX,
    TOLERANCE_PX,
    Box,
    column_bottoms,
    folio_band,
    furniture_area,
    head_band,
    is_mark,
    largest_hole,
    measured_slack,
    page_content,
)
from ..reading import LIST_GROUPS
from .base import Context, RuleRow, _row

#: Page kit §9: two texts on one line closer than this read as one word.
TOUCH_PX = 8
#: Two boxes must collide by more than this to be an overlap: a browser rounds by a pixel.
OVERLAP_PX = 2

#: Page kit §9: at most two pages breathe for design — the cover and the lead opener.
AIR_PAGES = 2

#: Page kit §9's `air` row: a void at the foot is this tall before it counts.
AIR_VOID_PX = 160

#: Page kit §7.6's back cover: the end panel may take a page of its own, on the stock
#: colour. It breathes like the cover it closes the edition with.
BACK_COVER_SECTION = "end"

#: The plan states boxes, not the glue after them, so the pour's own foot can differ from
#: the drawn one by the glue it hangs under its last part. One line is the smallest gap
#: the paper may leave by design (page kit §7.1), so a record within a line is the same
#: foot and a record further off is a real disagreement.
SLACK_RECORD_TOLERANCE_PX = 24


#: What may print in a band: the running head's words and its rule, and the folio.
HEAD_INK = frozenset({"label", "rule"})
FOOT_INK = frozenset({"folio"})


def frame(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `frame`: nothing may leave the page's content area (page kit §2).

    One exception, and it is the page kit's own: the page foot has its own band (§2, "nothing
    else may enter this band"), so the folio prints outside the content area on purpose. It
    is judged against the page's width instead, where a folio off the page or out of the
    margins is still a defect.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        content = page_content(ctx.frame, page)
        for box in ctx.boxes(page):
            role = box.primitive.role if box.primitive is not None else None
            area = furniture_area(ctx.frame) if role == "folio" else content
            escaped = (
                box.x < area.x - OUTSIDE_PX
                or box.y < area.y - OUTSIDE_PX
                or box.right > area.right + OUTSIDE_PX
                or box.bottom > area.bottom + OUTSIDE_PX
            )
            if escaped:
                rows.append(_row("frame.outside", page.n, x=box.x, y=box.y, w=box.w, h=box.h))
    return rows


def overlap(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `overlap`: two texts cannot occupy one rectangle and both be read.

    Every primitive is a leaf, so a box inside another is a text printed over a text, not
    a parent and its child.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        boxes = ctx.texts(page)
        for index, one in enumerate(boxes):
            for other in boxes[index + 1 :]:
                x_px, y_px = one.overlap_px(other)
                if x_px > OVERLAP_PX and y_px > OVERLAP_PX:
                    rows.append(
                        _row("overlap.two_boxes", page.n, x=one.x, y=one.y, by=x_px, bx=y_px)
                    )
    return rows


def touch(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `touch`: two texts on one line closer than 8 px read as one word."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        boxes = ctx.texts(page)
        for index, one in enumerate(boxes):
            for other in boxes[index + 1 :]:
                shared = min(one.bottom, other.bottom) - max(one.y, other.y)
                if shared < min(one.h, other.h) * 0.5:
                    continue
                gap = max(one.x, other.x) - min(one.right, other.right)
                if 0 < gap < TOUCH_PX:
                    rows.append(_row("touch.too_close", page.n, gap_px=gap, y=one.y))
    return rows


def rule(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `rule`: a rule through a line of text is not a rule (page kit §9)."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        marks = [
            box
            for box in ctx.boxes(page)
            if box.primitive is not None and box.primitive.type == "rule"
        ]
        for box in ctx.texts(page):
            for mark in marks:
                x_px, y_px = box.overlap_px(mark)
                if x_px > 0.5 and y_px > 0.5:
                    rows.append(_row("rule.under_text", page.n, y=mark.y))
    return rows


def hole(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `hole`, rewritten for columns: an empty rectangle over 160 by 120 (§8).

    The lawfully recorded foot slack is taken off the search, so the rule finds the voids
    the *page* has rather than the one the pour accounted for. A page that breathes, a
    page with a recorded finding and the last page — which the end panel fills — are
    excused, and `slack` judges the last page's foot instead.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        if page.air or page.finding is not None or page.n == ctx.last_page:
            continue
        content = page_content(ctx.frame, page)
        floor = content.bottom - max(0, page.slack_px)
        found = largest_hole(ctx.boxes(page), content, floor)
        if found.w > HOLE_MAX.w and found.h > HOLE_MAX.h:
            rows.append(_row("hole.too_large", page.n, w=found.w, h=found.h))
    return rows


def air(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `air`: the cover, the lead opener and a back cover may breathe (§9, §7.6).

    A page that breathes is never a page that ran short, so the void at its foot is what
    this rule forbids: air is space *above* the last line, not below it.
    """
    breathing = [page for page in ctx.plan.pages if page.air]
    designed = [page for page in breathing if page.role in LIST_GROUPS or page.section == "lead"]
    rows: list[RuleRow] = []
    if len(designed) > AIR_PAGES:
        rows.append(_row("air.too_many", None, pages=len(designed)))
    for page in breathing:
        allowed = page.role in LIST_GROUPS or page.section in ("lead", BACK_COVER_SECTION)
        if not allowed:
            rows.append(_row("air.not_allowed", page.n, role=page.role, section=page.section))
        content = page_content(ctx.frame, page)
        found = largest_hole(ctx.boxes(page), content, content.bottom)
        at_foot = (
            found.bottom >= content.bottom - GRID_PX
            and found.w >= content.w - GRID_PX
            and found.h > AIR_VOID_PX
        )
        if at_foot:
            rows.append(_row("air.void_at_foot", page.n, w=found.w, h=found.h))
    return rows


def slack(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `slack` and `fit`, rewritten for columns: the foot, in one piece.

    Page kit §8: slack is lawful up to one sixth of a page, and the plan carries the
    number the pour recorded, so the record must also agree with what the page shows —
    that is `check.mjs`'s `fit` row. Two pages are not the flow's: a page that breathes
    (the cover, the lead opener) records 0 by design and `air` owns its void, and the last
    page's room is the end panel's, where `slack.last_page` says what is left. Checking the
    record on either charges one defect twice — 63 `slack.record` findings of noise on the
    tree, every one on a cover or a last page.
    """
    limit = ctx.style.fit.slack_max_px
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        measured = measured_slack(ctx.frame, page)
        last = page.n == ctx.last_page
        if not page.air and not last and abs(page.slack_px - measured) > SLACK_RECORD_TOLERANCE_PX:
            rows.append(_row("slack.record", page.n, recorded=page.slack_px, measured=measured))
        if page.air:
            continue
        if last:
            # The colophon is the paper's last page (decision 33) and its foot is a
            # composed field, not the end panel's. It states that field in its fit
            # record; a page that claims a field the ink does not show still fails.
            stated = [
                move.params.get("field_px") for move in page.fit if move.code == "fit.colophon_page"
            ]
            declared = (
                len(stated) == 1
                and isinstance(stated[0], int)
                and abs(stated[0] - measured) <= SLACK_RECORD_TOLERANCE_PX
            )
            if measured > TOLERANCE_PX and not declared:
                rows.append(_row("slack.last_page", page.n, measured=measured))
        elif measured > limit:
            rows.append(_row("slack.over_limit", page.n, measured=measured, limit_px=limit))
    return rows


def furniture(ctx: Context) -> list[RuleRow]:
    """Page kit §2: "Nothing else may enter this band."

    A page has two bands of its own furniture: the running head's, at the top of a body page
    and of the contents, and the folio's, at the foot of every page. Words or art from the
    flow that reach into one of them print on top of it, and a page number under a line of
    the cover cannot be read. No other rule looks there — each judges the flow — which is why
    a cover printed over its own folio could be seen on a screenshot and caught by no test.

    A product rule: `check.mjs` has no row for the bands, because the mockup drew them by
    hand. `tests/test_curated_critic_mapping.py` names it as one.

    The band's own promise also runs the other way (owner decision 13): a page that prints
    the printer's mark `- 30 -` and the folio's number slot prints two page numbers, and one
    page has one. Whichever number the close keeps, the other is furniture that lied.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        head = head_band(ctx.frame, page)
        if head is not None:
            rows.extend(_overprints(ctx, page, head, HEAD_INK, "head"))
        foot = folio_band(ctx.frame, page)
        if foot is not None:
            rows.extend(_overprints(ctx, page, foot, FOOT_INK, "foot"))
        rows.extend(_two_numbers(page))
    return rows


def _two_numbers(page: Page) -> list[RuleRow]:
    """Owner decision 13: the close's mark and the folio's number cannot both print.

    The folio names its page in its middle slot (the `foot` block's `page.n`), so the check
    reads the slot's own words rather than guessing which text is a number: a slot that
    prints the page's number is a page number, whatever else the folio says.
    """
    if not any(is_mark(one) for one in page.primitives):
        return []
    numbered = any(
        one.role == FOLIO_ROLE
        and bool(one.lines)
        and "".join(line.text for line in one.lines).strip() == str(page.n)
        for one in page.primitives
    )
    if not numbered:
        return []
    return [_row("furniture.two_numbers", page.n, folio=page.n, mark=END_MARK)]


def _overprints(
    ctx: Context, page: Page, band: Box, allowed: frozenset[str], which: str
) -> list[RuleRow]:
    """Every box on `page` that reaches into `band` and is not furniture of it."""
    rows: list[RuleRow] = []
    for box in ctx.boxes(page):
        role = box.primitive.role if box.primitive is not None else None
        if role in allowed:
            continue
        across, down = band.overlap_px(box)
        if across > OUTSIDE_PX and down > OUTSIDE_PX:
            rows.append(
                _row(
                    "furniture.overprint",
                    page.n,
                    band=which,
                    x=box.x,
                    y=box.y,
                    w=box.w,
                    h=box.h,
                )
            )
    return rows


def balance(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `balance`, rewritten for columns: two columns end within one line.

    Page kit §11.1 and §11.2 are this rule: a column that stops beside a full one, and the
    words that stop early beside a tall picture. A page whose stream ends, the last page
    and a page with a recorded finding are the pour's business, not a defect.
    """
    if len(ctx.frame.columns_px) < 2:
        return []
    rows: list[RuleRow] = []
    line = ctx.frame.line_px
    for page in ctx.plan.pages:
        if (
            page.air
            or page.finding is not None
            or page.n == ctx.last_page
            or page.role in LIST_GROUPS
        ):
            continue
        if not page.primitives:
            continue
        bottoms = column_bottoms(ctx.frame, page)
        differ = max(bottoms) - min(bottoms)
        if differ > line + TOLERANCE_PX:
            rows.append(_row("balance.columns", page.n, differ=differ))
    return rows
