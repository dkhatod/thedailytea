"""The critic's rules: what a page plan gets wrong, said as structured findings.

`docs/mockups/curated-edition/check.mjs` is the reference judge, and it reads a browser.
The critic reads the plan instead — one function a rule, each returning
`{kind, code, params}` rows — so the engine can say a page is wrong before anything is
drawn, and so a regression shows up as a number (`badness.py`).

Two things differ from the reference on purpose:

- **`slack`, `balance`, `hole` and `air` are rewritten for columns.** `check.mjs` measured
  the strip model's strips, which a two-column page does not have. Page kit §8 and §11
  state the rule for columns, and these rules follow the page kit.
- **Nothing here imports `flow`.** The composer is what the critic judges, so it can never
  be what explains it; the plan and the style are the critic's whole input. The one
  geometric number the plan does not carry — a drawn row's per-line x — is why `edge` is
  the browser's row and not a rule (see the mapping test).

A rule fails on a defect and says nothing on a good page: no rule reports a pass, because
a pass is not evidence and an empty list is.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame, Style

from .geometry import (
    GRID_PX,
    HOLE_MAX,
    OUTSIDE_PX,
    TOLERANCE_PX,
    Box,
    boxes_of,
    cell_px,
    column_bottoms,
    column_index,
    content_area,
    largest_hole,
    measured_slack,
)
from .reading import (
    LIST_GROUPS,
    NUMBER_KEYS,
    colour_choice,
    computed_numbers,
    edition_items,
    group_of,
    neutral,
    printed,
    sentences,
    words_of,
)

#: Page kit §9: two texts on one line closer than this read as one word.
TOUCH_PX = 8

#: Two boxes must collide by more than this to be an overlap: a browser rounds by a pixel.
OVERLAP_PX = 2

#: A heading keeps the lines after it, and the plan draws them within this many pixels
#: (page kit §7.3: two lines of 24).
HEADING_KEEP_PX = 120

#: Page kit §5a: a picture in a column is the column's width, and narrower than this share
#: of it is only lawful when words share its lines.
PICFILL_SHARE = 0.95

#: Page kit §9: air is the cover and the lead opener, and no third page.
AIR_PAGES = 2

#: Page kit §9's `air` row: a void at the foot is this tall before it counts.
AIR_VOID_PX = 160

#: What a stray value looks like in printed text (`check.mjs`'s `junk`).
JUNK = re.compile(r"null|undefined|NaN|\[object|<[a-zA-Z]|data-")

#: A name printed twice in a row: `check.mjs`'s `dup`.
REPEAT = re.compile(r"([A-Z][^,.;:()\n]{2,40}), \1")


@dataclass(frozen=True)
class RuleRow:
    """One finding: which rule, which page, and why — as a structured reason.

    `page` is `None` for a finding about the edition rather than one page. The rule's
    name is the code's first segment, so a row can never say it came from one rule and
    carry another's code.
    """

    finding: Reason
    page: int | None = None

    @property
    def code(self) -> str:
        """The finding's code, e.g. `hole.too_large`."""
        return self.finding.code

    @property
    def rule(self) -> str:
        """The `check.mjs` row this finding ports, e.g. `hole`."""
        return self.finding.code.split(".", 1)[0]

    @property
    def params(self) -> dict[str, Any]:
        """The values the report prints: counts and names, never a page's prose."""
        return dict(self.finding.params)


def _row(code: str, page: int | None = None, **params: Any) -> RuleRow:
    """One finding, with the reason the contract wants (`kind` = a recorded limit)."""
    return RuleRow(Reason(kind="limit", code=code, params=params), page)


@dataclass(frozen=True)
class Context:
    """The four documents one rule reads, and the frame they were composed for."""

    plan: PagePlan
    editorial: EditorialPlan
    facts: Mapping[str, ItemFacts]
    style: Style
    frame: Frame

    @classmethod
    def of(
        cls,
        plan: PagePlan,
        editorial: EditorialPlan,
        facts: Mapping[str, ItemFacts],
        style: Style,
    ) -> Context:
        """The context for a plan, with the frame the style composed it for."""
        frame = next((f for f in style.frames if f.frame_id == plan.frame_id), None)
        if frame is None:
            raise KeyError(f"the style `{style.name}` has no frame `{plan.frame_id}`")
        return cls(plan, editorial, facts, style, frame)

    @property
    def content(self) -> Box:
        """The content area: the frame less its margins (page kit §2)."""
        return content_area(self.frame)

    @property
    def last_page(self) -> int:
        """The edition's last page number."""
        return self.plan.pages[-1].n

    def boxes(self, page: Page) -> list[Box]:
        """One page's primitives, as rectangles."""
        return boxes_of(page)

    def texts(self, page: Page) -> list[Box]:
        """The boxes that print text, which is what overlaps, touches and sits on rules."""
        return [
            box
            for box in boxes_of(page)
            if box.primitive is not None and box.primitive.type in ("text", "rows")
        ]


# --- the rules, one a `check.mjs` row ------------------------------------------------


def _frame(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `frame`: nothing may leave the content area (page kit §2)."""
    content = ctx.content
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            escaped = (
                box.x < content.x - OUTSIDE_PX
                or box.y < content.y - OUTSIDE_PX
                or box.right > content.right + OUTSIDE_PX
                or box.bottom > content.bottom + OUTSIDE_PX
            )
            if escaped:
                rows.append(_row("frame.outside", page.n, x=box.x, y=box.y, w=box.w, h=box.h))
    return rows


def _overlap(ctx: Context) -> list[RuleRow]:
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


def _touch(ctx: Context) -> list[RuleRow]:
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


def _rule(ctx: Context) -> list[RuleRow]:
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


def _type(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `type`: nothing a reader reads is under the style's floor (§9)."""
    floor = ctx.style.tokens.floor_px
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in ctx.texts(page):
            size = box.primitive.size_px if box.primitive is not None else None
            if size is not None and size < floor:
                rows.append(_row("type.below_floor", page.n, size_px=size, floor_px=floor))
    return rows


def _junk(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `junk`: `null`, `undefined`, raw markup or an attribute printed as text."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            if box.primitive is None:
                continue
            found = JUNK.findall(words_of(box.primitive))
            if found:
                rows.append(
                    _row(
                        "junk.stray_value",
                        page.n,
                        count=len(found),
                        kinds=",".join(sorted(set(found))),
                    )
                )
    return rows


def _dup(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `dup`: a name printed twice in a row (page kit §9)."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        words = "\n".join(
            words_of(box.primitive) for box in ctx.texts(page) if box.primitive is not None
        )
        found = REPEAT.findall(words)
        if found:
            rows.append(_row("dup.repeat", page.n, count=len(found)))
    return rows


def _once(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `once`: each item is a feature, a pairing line or a row, once (§9)."""
    seen = printed(ctx.plan)
    required = edition_items(ctx.editorial)
    rows: list[RuleRow] = []
    for item, mark in sorted(seen.items()):
        if len(mark.groups) > 1:
            rows.append(_row("once.twice", None, item=item, groups=",".join(sorted(mark.groups))))
    missing = sorted(required - set(seen))
    if missing:
        rows.append(_row("once.missing", None, count=len(missing), item=missing[0]))
    foreign = sorted(set(seen) - required)
    if foreign:
        rows.append(_row("once.foreign", None, count=len(foreign), item=foreign[0]))
    return rows


def _refs(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `refs`: a printed page number is the page the item is on (§9)."""
    where = {item: mark.page for item, mark in printed(ctx.plan).items()}
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for item, target in sorted(page.refs.items()):
            if item not in where:
                rows.append(_row("refs.unknown_item", page.n, item=item, says=target))
            elif where[item] != target:
                rows.append(
                    _row("refs.wrong_page", page.n, item=item, says=target, is_on=where[item])
                )
    by_number = {page.n: page for page in ctx.plan.pages}
    for page in ctx.plan.pages:
        if page.continued_on is not None:
            following = by_number.get(page.continued_on)
            if following is None or following.continued_from != page.n:
                rows.append(_row("refs.continuation", page.n, on=page.continued_on))
        if page.continued_from is not None:
            previous = by_number.get(page.n - 1)
            if previous is None or previous.continued_on != page.n:
                rows.append(_row("refs.continuation", page.n, came_from=page.continued_from))
    return rows


def _whole(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `whole`: a full article prints every block once, in order (§9).

    A quote may wait for the next column while the text runs on (page kit §7.3), so the
    quote is checked for presence and the other blocks for order.
    """
    rows: list[RuleRow] = []
    for feature in ctx.editorial.features:
        if feature.mode != "full":
            continue
        facts = ctx.facts.get(feature.item_id)
        if facts is None or not facts.body:
            continue
        marks: list[tuple[int, int, int, int]] = []
        for page in ctx.plan.pages:
            for box in ctx.boxes(page):
                primitive = box.primitive
                if primitive is None or primitive.item_id != feature.item_id:
                    continue
                if primitive.block_index is not None:
                    marks.append(
                        (page.n, column_index(ctx.frame, box), box.y, primitive.block_index)
                    )
        if not marks:
            continue
        here = min(page_n for page_n, _, _, _ in marks)
        printed = list(dict.fromkeys(index for _, _, _, index in sorted(marks)))
        missing = set(range(len(facts.body))) - set(printed)
        if missing:
            rows.append(_row("whole.missing_block", here, item=feature.item_id, count=len(missing)))
        quotes = {index for index, block in enumerate(facts.body) if block.kind == "quote"}
        wanted = [index for index in range(len(facts.body)) if index not in quotes]
        if [index for index in printed if index not in quotes] != wanted:
            rows.append(_row("whole.out_of_order", here, item=feature.item_id))
    return rows


def _reasons(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `reasons`: one note for each reason, and only its item's reasons (§9)."""
    rows: list[RuleRow] = []
    said = {feature.item_id: sentences(ctx.style, feature) for feature in ctx.editorial.features}
    notes = _notes(ctx)
    for (item, number), (page_n, said_here) in sorted(notes.items(), key=lambda pair: pair[1][0]):
        own = said.get(item or "")
        if not own:
            rows.append(_row("reasons.not_a_feature", page_n, note=number))
            continue
        hits = sum(1 for sentence in own if sentence and sentence in said_here)
        if hits != 1:
            rows.append(_row("reasons.wrong_owner", page_n, note=number, own=hits))
    for feature in ctx.editorial.features:
        wanted = len(feature.reasons)
        got = sum(1 for item, _ in notes if item == feature.item_id)
        if wanted != got:
            rows.append(_row("reasons.count", None, item=feature.item_id, want=wanted, got=got))
        if len(said[feature.item_id]) != wanted:
            rows.append(_row("reasons.no_sentence", None, item=feature.item_id))
    return rows


def _notes(ctx: Context) -> dict[tuple[str | None, int], tuple[int, str]]:
    """Each note once, by the item and the number the plan gives it, as its own words.

    One note is one finding, but it can print as several primitives — its number, its
    sentence, its `Set by:` line — so counting primitives would report one bad note twice.
    """
    grouped: dict[tuple[str | None, int], tuple[int, list[str]]] = {}
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            primitive = box.primitive
            if primitive is None or primitive.note_n is None:
                continue
            key = (primitive.item_id, primitive.note_n)
            seen = grouped.get(key)
            if seen is None:
                grouped[key] = (page.n, [words_of(primitive)])
            else:
                seen[1].append(words_of(primitive))
    return {key: (page_n, " ".join(parts)) for key, (page_n, parts) in grouped.items()}


def _orphan(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `orphan`: a heading may not end its column (page kit §7.3)."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        if page.role in LIST_GROUPS:
            continue
        boxes = ctx.texts(page)
        for box in boxes:
            primitive = box.primitive
            if primitive is None or primitive.role != "heading":
                continue
            kept = any(
                other.y >= box.bottom - TOLERANCE_PX
                and other.y <= box.bottom + HEADING_KEEP_PX
                and min(other.right, box.right) - max(other.x, box.x) > min(box.w, other.w) * 0.5
                for other in boxes
                if other is not box
            )
            if not kept:
                rows.append(_row("orphan.heading", page.n, y=box.y))
    return rows


def _leadrepeat(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `leadrepeat`: the cover prints the lead once, and not in its list (§5)."""
    cover = next((page for page in ctx.plan.pages if page.role == "cover"), None)
    if cover is None:
        return [_row("leadrepeat.no_cover")]
    lead = ctx.editorial.lead
    rows: list[RuleRow] = []
    marked = any(
        box.primitive is not None
        and box.primitive.item_id == lead
        and group_of(box.primitive) in ("cover", "contents", "")
        for box in ctx.boxes(cover)
    )
    if not marked:
        rows.append(_row("leadrepeat.not_marked", cover.n, lead=lead))
    if lead in cover.refs:
        rows.append(_row("leadrepeat.listed", cover.n, lead=lead))
    return rows


def _numbers(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `numbers`: a counted fact is computed from the pool, never typed (§5).

    The three lines name themselves with the plan's group convention,
    `numbers:longest`, `numbers:shortest` and `numbers:in_all`. A style that prints none
    of them is not an end panel yet, and the rule stays quiet rather than inventing a
    failure; once an `end` section is on the plan, all three must be there and right.
    """
    lines: dict[str, str] = {}
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            if box.primitive is None or group_of(box.primitive) != "numbers":
                continue
            key = (box.primitive.group_id or "").split(":", 1)[1]
            lines[key] = f"{lines.get(key, '')} {words_of(box.primitive)}".strip()
    ends = any(page.section == "end" for page in ctx.plan.pages)
    if not lines and not ends:
        return []
    wanted = computed_numbers(ctx.editorial, ctx.facts)
    rows: list[RuleRow] = []
    for key in NUMBER_KEYS:
        if key not in lines:
            rows.append(_row("numbers.missing", None, key=key))
        elif wanted[key] and wanted[key] not in lines[key]:
            rows.append(_row("numbers.wrong", None, key=key))
    return rows


def _colour(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `colour`: with the colour off a page prints white, black or a grey (§6).

    Print always uses None, whatever the reader chose, so every tone must resolve to a
    neutral in the print palette. The other half is the reader's own choice: when the
    style's default is None, no page may draw a tint.
    """
    none_chosen = colour_choice(ctx.style) == "none"
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            if box.primitive is None:
                continue
            tone = box.primitive.tone
            if not neutral(getattr(ctx.plan.print_palette, tone)):
                rows.append(_row("colour.print_not_neutral", page.n, tone=tone))
            if none_chosen and not neutral(getattr(ctx.plan.palette, tone)):
                rows.append(_row("colour.tinted", page.n, tone=tone))
    return rows


def _picfill(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `picfill`: a picture fills its cell, unless it is beside words (§5a).

    Page kit §5a gives a picture two lawful widths. In a column it is the column's width
    and it does not change size; beside the words in a pair it is its own width. So a
    picture narrower than its column is a defect unless words share its lines to the
    right — and a picture that spans columns is a head's, which starts at its own set
    width by design and is not narrow, it is a head.

    A placeholder's own label is not the reason page kit §9 asks for, so it does not
    excuse a narrow picture: a label says what the picture is, not why it may be small.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        boxes = ctx.boxes(page)
        for box in boxes:
            primitive = box.primitive
            if primitive is None or primitive.type != "picture":
                continue
            cell = cell_px(ctx.frame, box)
            if cell is None or box.w >= cell * PICFILL_SHARE:
                continue
            if any(
                _beside(box, other) for other in boxes if other is not box and _prints_words(other)
            ):
                continue
            rows.append(_row("picfill.narrow", page.n, w=box.w, cell_px=cell))
    return rows


def _prints_words(box: Box) -> bool:
    """Does this box print text a reader reads?"""
    return box.primitive is not None and box.primitive.type in ("text", "rows")


def _beside(picture: Box, other: Box) -> bool:
    """Do two boxes share lines, with one to the right of the other?"""
    shared = min(picture.bottom, other.bottom) - max(picture.y, other.y)
    if shared < min(picture.h, other.h) * 0.5:
        return False
    return other.x >= picture.right - TOLERANCE_PX


def _hole(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `hole`, rewritten for columns: an empty rectangle over 160 by 120 (§8).

    The lawfully recorded foot slack is taken off the search, so the rule finds the voids
    the *page* has rather than the one the pour accounted for. A page that breathes, a
    page with a recorded finding and the last page — which the end panel fills — are
    excused, and `slack` judges the last page's foot instead.
    """
    content = ctx.content
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        if page.air or page.finding is not None or page.n == ctx.last_page:
            continue
        floor = content.bottom - max(0, page.slack_px)
        found = largest_hole(ctx.boxes(page), content, floor)
        if found.w > HOLE_MAX.w and found.h > HOLE_MAX.h:
            rows.append(_row("hole.too_large", page.n, w=found.w, h=found.h))
    return rows


def _slack(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `slack` and `fit`, rewritten for columns: the foot, in one piece.

    Page kit §8: slack is lawful up to one sixth of a page, and the plan carries the
    number the pour recorded, so the record must also agree with what the page shows —
    that is `check.mjs`'s `fit` row. The last page is never allowed slack: the end panel
    takes whatever is left (§7.6). A page that breathes is judged by `air`: its foot is a
    breathing space by design, not a page that ran short, so the limit does not apply to
    it — though the record must still agree.
    """
    limit = ctx.style.fit.slack_max_px
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        measured = measured_slack(ctx.frame, page)
        if abs(page.slack_px - measured) > TOLERANCE_PX:
            rows.append(_row("slack.record", page.n, recorded=page.slack_px, measured=measured))
        if page.air:
            continue
        if page.n == ctx.last_page:
            if measured > TOLERANCE_PX:
                rows.append(_row("slack.last_page", page.n, measured=measured))
        elif measured > limit:
            rows.append(_row("slack.over_limit", page.n, measured=measured, limit_px=limit))
    return rows


def _balance(ctx: Context) -> list[RuleRow]:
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


def _air(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `air`: only the cover and the lead opener breathe, and never a void (§9)."""
    content = ctx.content
    breathing = [page for page in ctx.plan.pages if page.air]
    rows: list[RuleRow] = []
    if len(breathing) > AIR_PAGES:
        rows.append(_row("air.too_many", None, pages=len(breathing)))
    for page in breathing:
        if page.role not in LIST_GROUPS and page.section != "lead":
            rows.append(_row("air.not_allowed", page.n, role=page.role, section=page.section))
        found = largest_hole(ctx.boxes(page), content, content.bottom)
        at_foot = (
            found.bottom >= content.bottom - GRID_PX
            and found.w >= content.w - GRID_PX
            and found.h > AIR_VOID_PX
        )
        if at_foot:
            rows.append(_row("air.void_at_foot", page.n, w=found.w, h=found.h))
    return rows


#: Every rule the critic runs, in the reference judge's own order. The key is the
#: `check.mjs` row the rule ports, and `tests/test_curated_critic_mapping.py` proves that
#: every row the reference prints is either here or named there as the browser's.
RULES: dict[str, Callable[[Context], list[RuleRow]]] = {
    "frame": _frame,
    "overlap": _overlap,
    "type": _type,
    "junk": _junk,
    "refs": _refs,
    "whole": _whole,
    "reasons": _reasons,
    "orphan": _orphan,
    "air": _air,
    "dup": _dup,
    "rule": _rule,
    "numbers": _numbers,
    "touch": _touch,
    "leadrepeat": _leadrepeat,
    "once": _once,
    "colour": _colour,
    "picfill": _picfill,
    "slack": _slack,
    "balance": _balance,
    "hole": _hole,
}


def check(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> list[RuleRow]:
    """Every finding this plan earns, in the reference judge's order.

    The plan and the style are the whole input. `editorial` and `facts` are there for the
    rules that ask whether the page prints what the edition decided — never for geometry.
    """
    ctx = Context.of(plan, editorial, facts, style)
    return [row for rule in RULES.values() for row in rule(ctx)]
