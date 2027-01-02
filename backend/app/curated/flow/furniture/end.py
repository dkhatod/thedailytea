"""The end panel: the edition's last page, in the form the room allows (page kit §5, §7.6).

Three forms, chosen by the room under the last row: `band` (two columns), `stack` (its parts
one under another, spread over the height), `back` (the parts at the top and the paper's
name at the foot). The panel is composed of parts, not one block, because its "Coming up"
group is a run: nothing is printed when the edition has no item still to come, and each row
is the Coming up row's own block.

The numbers it prints are computed from the whole pool; the three computed lines are named
`numbers:<key>` so the critic can tell them apart.

The close also states the paper's own forward look: `goodbye_words` composes the closing
sentence from the schedule the service hands in, so the words live with the page that
prints them and neither the service nor the review station has a second copy.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from ..block_parts import Part
from ..column_items import item_words, part_words
from ..source_lines import merged_more_entries, printed_source_name
from .page_build import Owner, render, side_by_side, stack, written
from .page_words import NUMBER_KEYS, edition_words, number_words

#: The closing sentence's default words: the next edition's day, and the opening time when
#: the schedule states one (owner's ruling, 18 November 2026: "See you Sunday. The desks open
#: at six."). A style may word them its own way; the day and the time are the paper's data.
GOODBYE_DAY = "See you {day}."
GOODBYE_TIME = "The desks open at {time}."

#: The hours as a reader says them when the schedule opens on the hour: midnight to noon.
#: A later hour has no word the paper could print without inventing one, so the sentence
#: states its clock time instead (`_opening_words`).
HOUR_WORDS = (
    "midnight",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "noon",
)


def goodbye_words(schedule: object, now: datetime) -> str:
    """The paper's forward-looking close, composed from its own schedule (round 10).

    The day comes from the next slot the schedule really fires; the opening time from the
    same schedule. A missing or malformed schedule, or a time the sentence cannot state in
    the reader's words, is said honestly and never guessed: no schedule means no sentence, a
    half-hour opens as `06:30`, and the sentence drops the opening clause when the schedule
    cannot state it. The schedule is read with the paper's own calendar (`app.core.schedule`,
    a leaf module), never re-validated here.
    """
    from app.core.schedule import next_slot, parse_schedule

    if not isinstance(schedule, Mapping):
        return ""
    try:
        parsed = parse_schedule(schedule)
        local_now = now.astimezone(parsed.timezone)
        slot = next_slot(parsed, local_now).astimezone(parsed.timezone)
        # The close looks one edition ahead: a paper made at 06:30 for desks that open at
        # seven names the same day, and an evening's paper names tomorrow. A schedule whose
        # next slot is further away names no day a reader would read as the next one, so the
        # page says nothing rather than something false.
        if slot.date() - local_now.date() > timedelta(days=1):
            return ""
        said = GOODBYE_DAY.replace("{day}", slot.strftime("%A"))
        opening = _opening_words(parsed.time)
    except (ValueError, AssertionError):
        # The whole composition sits inside the guard: a schedule the paper cannot read in
        # full prints nothing, never a half-true sentence.
        return ""
    return f"{said} {GOODBYE_TIME.replace('{time}', opening)}" if opening else said


def _opening_words(at: object) -> str:
    """The schedule's opening time in the reader's words, or its own clock when it must be."""
    from datetime import time

    if not isinstance(at, time):
        return ""
    # `HOUR_WORDS` speaks midnight-to-noon; other hours and minutes state the clock.
    if at.minute or at.hour >= len(HOUR_WORDS):
        return at.strftime("%H:%M")
    return HOUR_WORDS[at.hour]


@dataclass(frozen=True)
class Panel:
    """The end panel as drawn: which form, its primitives, and how tall it came out.

    `field_px` is the measured band between the panel's last row and the mark: the closing
    page's deliberate air, stated in the page's fit record (§12.4, round 9).
    """

    form: str
    primitives: tuple[Primitive, ...]
    height_px: int
    field_px: int = 0
    #: Index ranges into `primitives`, one per block of the back form. The closer pours
    #: one range at a time, so a block that will not fit moves to the next page whole.
    groups: tuple[tuple[int, int], ...] = ()
    #: Where the closing sentence and the printer's mark start in `primitives`.
    close_start: int = 0


#: The mark a finished edition prints under its last row: a printer's tombstone.
#:
#: It is furniture, not content: no item owns it, and every edition in every style closes on
#: it (DK0411). Owner decision 34: "■", not "- 30 -" (a second folio) and not "‡". The
#: shipped faces have no U+25A0; a tombstone is a drawn form, like a print shop's rule
#: box, sized from the style's cap height. No font binary or glyph finding is involved.
END_MARK = "■"

#: The room the mark keeps above itself, so it never touches the panel's last row: three
#: body lines of air, the least the page kit gives two blocks that must read apart (§9).
END_MARK_GAP_PX = 36

#: The closing page's foot margin: the printer's mark stands this far above the box's foot, so
#: the edition closes on a deliberate sign at the page's edge, not on whatever room was left
#: (§12.4, round 9). The field above it is the page's measured closing band.
END_FOOT_AIR_PX = 48


def _mark(style: Style, frame: Frame, width: int, cuts: Mapping[str, Cut]) -> list[Part]:
    """The tombstone, centred on the panel's measure (page kit §7.6).

    A printer sets a tombstone as a box of ink, not as a character: the style's cap height
    sizes it, the reader draws it as a rule, and the plan names it with `alt`. It never
    enters the line breaker, so no face is asked for a glyph it does not ship.
    """
    del cuts, frame  # the mark is drawn from the token, not measured from a cut
    size = style.tokens.cap_height_px
    part = Part(
        type="rule",
        role="rule",
        tone="accent",
        cut=style.fonts[style.types["body"].cut].metrics_id,
        size_px=size,
        line_px=size,
        w_px=size,
        height_px=size,
        alt=END_MARK,
    )
    return [replace(part, x_px=max((width - size) // 2, 0))]


#: One part and the owner the plan knows it by. Remainder rows carry the source id from
#: the moment they print, so a name change cannot detach a row from its source (§8).
Owned = tuple[Part, Owner]


def _own(parts: Sequence[Part]) -> list[Owned]:
    """Parts with no owner yet."""
    return [(part, (None, None, None)) for part in parts]


def _glue_owned(owned: Sequence[Owned], gap_px: int) -> list[Owned]:
    """One owned group, moved down by the space the form leaves above it."""
    return [(replace(part, y_px=part.y_px + gap_px), owner) for part, owner in owned]


def _stack_owned(groups: Sequence[Sequence[Owned]]) -> tuple[list[Part], list[Owner]]:
    """Owned groups laid out as one run, with their owners still in the same order."""
    parts = stack([[part for part, _ in group] for group in groups])
    return parts, [owner for group in groups for _, owner in group]


def end_panel(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    room_px: int,
    w_px: int | None = None,
    goodbye: str = "",
) -> Panel:
    """The end panel in the form the room left allows (§7.6).

    A page with no room for even the band takes the panel on a page of its own, in the
    style's `own_page_form`; the caller asks for that form by passing that much room.
    """
    width = w_px if w_px is not None else frame.content_px
    words = {**edition_words(style, plan), **number_words(plan, facts)}
    group_spans: tuple[tuple[int, int], ...] = ()
    form = _form(style, room_px)
    # Mark and goodbye reserve their room before any form is filled.
    mark = _mark(style, frame, width, cuts)
    goodbye_parts = _goodbye(style, frame, width, cuts, goodbye) if goodbye else []
    close_px = _used(mark) + (END_MARK_GAP_PX + _used(goodbye_parts) if goodbye_parts else 0)
    head = _own(
        render(
            style,
            "end-panel-head-band" if form == "band" else "end-panel-head",
            words,
            width,
            cuts,
            type_scale=frame.type_scale,
        )
    )
    numbers = _own(
        render(style, "end-panel-numbers", words, width, cuts, type_scale=frame.type_scale)
    )
    # Render each band column at its own width, not the whole content measure.
    column = (width - frame.gutter_px) // 2 if form == "band" else width
    more = _rundown_more(style, plan, column, cuts, frame, facts)
    # Coming up stands in the panel: this panel prints only when More printed no page
    # (`book.py` closes on More's last page otherwise, carrying the strip there), so a
    # quiet More cannot take the announcement with it.
    coming = _coming(style, plan, facts, cuts, column, frame.type_scale)
    if form == "band":
        half = (width - frame.gutter_px) // 2
        head = _own(
            render(style, "end-panel-head-band", words, half, cuts, type_scale=frame.type_scale)
        )
        narrow = _own(
            render(style, "end-panel-numbers", words, half, cuts, type_scale=frame.type_scale)
        )
        right = coming if coming else narrow
        # The remainder lines stand in the band too: they are every item's way back into the
        # reader, and a form that dropped them lost a whole source's count (DK0401, round 6).
        left_groups = [head, _glue_owned(narrow, 18)] if coming else [head]
        if more:
            left_groups.append(_glue_owned(more, 12))
        left, left_owners = _stack_owned(left_groups)
        parts = side_by_side(left, [part for part, _ in right], half, frame.gutter_px)
        owners = [*left_owners, *(owner for _, owner in right)]
    elif form == "back":
        name = _own(
            render(
                style,
                "end-panel-name",
                words,
                width,
                cuts,
                type_scale=frame.type_scale,
            )
        )

        def back(
            rows: Sequence[Owned],
        ) -> tuple[list[Part], list[Owner], tuple[tuple[int, int], ...]]:
            # The head keeps its first row; every other block travels as one group, so a
            # block that moves to the next page carries its own heading with its content.
            blocks = [
                [
                    *head,
                    *(_glue_owned(rows, _used([part for part, _ in head]) + 24) if rows else []),
                ],
                _glue_owned(numbers, 48),
                _glue_owned(coming, 48) if coming else [],
                _glue_owned(name, 48),
            ]
            blocks = [block for block in blocks if block]
            parts, owners = _stack_owned(blocks)
            spans: list[tuple[int, int]] = []
            start = 0
            for block in blocks:
                spans.append((start, start + len(block)))
                start += len(block)
            return parts, owners, tuple(spans)

        parts, owners, group_spans = back(more)
        # A paper on its own last page has every column of it: a day whose rows are taller
        # than the room sets them in two levels, so no row leaves the sheet and no count is
        # dropped (owner decision 59, 25 November 2026). Only a frame with two columns can:
        # a phone column cut to half its measure breaks a host name inside a word. On one
        # column, `closing.py` pours the named groups onto the next page instead.
        if (
            more
            and _used(parts) > room_px - close_px
            and len(frame.columns_px) > 1
            and (twin := _rundown_more(style, plan, column, cuts, frame, facts, columns=2))
        ):
            parts, owners, group_spans = back(twin)
    else:
        parts, owners = _stack_owned(
            [
                head,
                _glue_owned(more, 24) if more else [],
                _glue_owned(numbers, 24),
                _glue_owned(coming, 24) if coming else [],
            ]
        )
    # The mark closes the edition, whatever the form: every paper ends the way a finished
    # paper does, and the reader may read the last row to its full stop first (§7.6). It
    # stands at the box's foot margin, and the band above it is the page's measured field.
    body_px = _used(parts)
    # The close stands at the box's foot margin: the goodbye, its breathing room, the mark.
    # When the page is too full for that, the group still keeps its minimum breathing room
    # above and below, and the field the page could afford is the one it states.
    close_top = max(body_px + END_MARK_GAP_PX, room_px - END_FOOT_AIR_PX - close_px)
    field_px = close_top - body_px
    close_start = len(parts)
    body = list(zip(parts, owners, strict=True))
    if goodbye_parts:
        parts, owners = _stack_owned(
            [
                body,
                _glue_owned(_own(goodbye_parts), close_top - body_px),
                _glue_owned(_own(mark), END_MARK_GAP_PX),
            ]
        )
    else:
        parts, owners = _stack_owned([body, _glue_owned(_own(mark), close_top - body_px)])
    computed = _owners(style, parts, plan, facts)
    for index, (_, owner) in enumerate(zip(parts, owners, strict=True)):
        if owner != (None, None, None):
            computed[index] = owner
    primitives, _ = written(parts, frame, owners=computed)
    return Panel(
        form=form,
        primitives=tuple(primitives),
        height_px=_used(parts),
        field_px=field_px,
        groups=group_spans,
        close_start=close_start,
    )


def _goodbye(
    style: Style,
    frame: Frame,
    width: int,
    cuts: Mapping[str, Cut],
    sentence: str,
) -> list:
    """The closing sentence in the paper's furniture type, above the printer's mark.

    The words are the paper's own data (the next edition's day and the schedule's opening
    time, composed by `services.curated_compose.goodbye_words`); this module only sets them.
    The `foot` block is the style's furniture line, so the sentence is quiet and names no item.
    """
    parts = render(
        style,
        "foot",
        {"paper.name": sentence, "page.n": "", "edition.label": ""},
        width,
        cuts,
        type_scale=frame.type_scale,
    )
    return [part for part in parts if part.lines]


def _coming(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    width: int,
    type_scale: TypeScale | None = None,
) -> list[Owned]:
    """`Coming up` and one row an item still to come; nothing at all when there is none.

    The panel's own strip, in the More strip's blocks and owners (`more_coming`): a row
    names its item in the `rundown:ahead` group the plan gives it, so the critic counts
    the announcement as the item's one print when no More page carried it.
    """
    if not plan.coming_up:
        return []
    label = render(
        style,
        "more-coming",
        {"more.coming": style.labels["more.coming"]},
        width,
        cuts,
        type_scale=type_scale,
    )
    owned: list[Owned] = [(part, (None, "more:coming", None)) for part in label]
    for item_id in plan.coming_up:
        if item_id not in facts:
            continue
        item = facts[item_id]
        rows = render(
            style,
            "more-coming-row",
            item_words(style, item),
            width,
            cuts,
            item=item,
            type_scale=type_scale,
        )
        owned.extend((part, (item_id, "rundown:ahead", None)) for part in rows)
    gap_px = int(style.labels["more.coming.gap_px"])
    return [
        (replace(part, y_px=part.y_px + gap_px), owner) if index >= len(label) else (part, owner)
        for index, (part, owner) in enumerate(owned)
    ]


def _rundown_more(
    style: Style,
    plan: EditorialPlan,
    width: int,
    cuts: Mapping[str, Cut],
    frame: Frame,
    facts: Mapping[str, ItemFacts],
    *,
    columns: int = 1,
) -> list[Owned]:
    """The items the rundown was too small to list, one line a source (plan §8.0).

    `BBC News, 24 more` in the rundown's own row style, after the rows and before the numbers:
    each line names the source it opens, so every item of a big day stays reachable.

    A paper that prints desks names each desk's remaining items inside that desk, so the panel
    prints none of them here: a reader must not read the same source's count twice.

    `columns=2` sets the rows in two levels, the paper's own column pattern, for a day whose
    list is taller than the room the panel has: the caller asks only when one column would
    leave the sheet (owner decision 59, 25 November 2026).
    """
    if plan.desks:
        return []
    step = frame.gutter_px if columns > 1 else 0
    column_px = (width - step * (columns - 1)) // columns
    groups: list[list[Owned]] = []
    for entry in merged_more_entries(plan.rundown_more, facts):
        name = printed_source_name(entry, facts)
        if name is None:
            continue
        values = {"source.name": name, "source.count": str(entry.count)}
        rows = render(style, "rundown-more", values, column_px, cuts, type_scale=frame.type_scale)
        owner: Owner = (None, f"rundown:more:{entry.source_id}", None)
        groups.append([(part, owner) for part in rows])
    if len(groups) < 2 or columns < 2:
        return _level_rows(groups)
    # The shorter column ends the paper's list: half the rows stand beside the other half,
    # in order, so the reader still reads down one column and then the second.
    half = (len(groups) + 1) // 2
    left = _level_rows(groups[:half])
    right = _level_rows(groups[half:])
    if not right:
        return left
    return [
        *left,
        *((replace(part, x_px=part.x_px + column_px + step), owner) for part, owner in right),
    ]


def _level_rows(groups: Sequence[Sequence[Owned]]) -> list[Owned]:
    """Every row under the one before it, its parts still its own (decision 29).

    One row is stacked as one block, so the row's own line and rule keep the space the style
    gave them; a part-by-part stack added the whole block's height to each part instead and
    spaced the rows nearly twice as far apart as their own type asks.
    """
    # Every render starts at y=0. One group of unstacked rows overprints them all; one
    # stack puts every row under the one before it (decision 29, legacy paper only).
    parts = stack([[part for part, _ in group] for group in groups])
    owners = [owner for group in groups for _, owner in group]
    return list(zip(parts, owners, strict=True))


def more_coming(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    frame: Frame,
    cuts: Mapping[str, Cut],
) -> tuple[list[Part], list[Owner]]:
    """The quiet Coming up strip: one label and one row per real item, or nothing."""
    blocks = [
        render(
            style,
            "more-coming",
            {"more.coming": style.labels["more.coming"]},
            frame.content_px,
            cuts,
            type_scale=frame.type_scale,
        )
    ]
    owners: list[Owner] = [(None, "more:coming", None) for _ in blocks[0]]
    for item_id in plan.coming_up:
        if item_id not in facts:
            continue
        item = facts[item_id]
        blocks.append(
            render(
                style,
                "more-coming-row",
                item_words(style, item),
                frame.content_px,
                cuts,
                item=item,
                type_scale=frame.type_scale,
            )
        )
        owners.extend((item_id, "rundown:ahead", None) for _ in blocks[-1])
    parts = [part for block in blocks for part in block]
    for index, part in enumerate(parts):
        if index >= len(blocks[0]):
            parts[index] = replace(part, y_px=part.y_px + int(style.labels["more.coming.gap_px"]))
    return parts, owners


def _form(style: Style, room_px: int) -> str:
    """The form the room allows, in the style's own order of forms (§7.6)."""
    end = style.pages.end
    for form, least in (
        ("back", end.min_back_px),
        ("stack", end.min_stack_px),
        ("band", end.min_band_px),
    ):
        if form in end.forms and least is not None and room_px >= least:
            return form
    return "band" if "band" in end.forms else end.forms[0]


def _owners(
    style: Style, parts: Sequence, plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> list[Owner]:
    """Name the three computed lines so a critic reads the panel as the browser draws it."""
    labels = [style.labels.get(f"numbers.{key}", key) for key in NUMBER_KEYS]
    owners: list[Owner] = [(None, None, None)] * len(parts)
    for index, part in enumerate(parts):
        if not part.lines:
            continue
        head = part_words(part)
        for key, label in zip(NUMBER_KEYS, labels, strict=True):
            if head.startswith(label):
                # The row is the label and the value that sits beside it: the critic reads
                # the group's words as one line, so both parts carry `numbers:<key>`.
                owners[index] = (None, f"numbers:{key}", None)
                if index + 1 < len(parts):
                    owners[index + 1] = (None, f"numbers:{key}", None)
    return owners


def _used(parts: Sequence) -> int:
    """How far the panel's parts reach down: its drawn height."""
    return max((part.y_px + part.height_px for part in parts), default=0)


def closed_slack(primitives: Sequence[Primitive], frame: Frame) -> int:
    """The room left under a page's last ink, and not a pixel more.

    A page that takes its close after it was built (the mark, the goodbye) records the foot it
    had before, so it claims air that the close now fills. The folio stands below the box, in the
    margin, so it is not the page's last ink.
    """
    bottom = frame.height_px - frame.margin_bottom_px
    deepest = max((part.y_px + part.h_px for part in primitives if part.role != "folio"), default=0)
    return max(bottom - deepest, 0)


def more_ending(
    style,
    frame,
    page: Page,
    goodbye: str,
    *,
    plan: EditorialPlan | None = None,
    facts: Mapping[str, ItemFacts] | None = None,
    cuts: Mapping[str, Cut] | None = None,
) -> Page:
    """One mark and one goodbye on the last More page, without a separate end page.

    The mark stands at the box's foot margin and the sentence keeps its own gap above it
    (`END_MARK_GAP_PX`), the same foot the end panel gives them: the two read as one close.
    A thin More whose closing field would otherwise be empty air carries the end panel's
    governed body (head, numbers, name) in that field, set as one block between the rows
    and the close; the largest remaining gap is measured and stated as `fit.end_field`
    (§12.4), so no reader has to guess it.
    """
    role = style.types.get("more-row-title")
    cut = role.cut if role is not None else "newsreader-400-opsz16"
    size = int(role.size_px) if role is not None else frame.line_px
    line = int(role.line_px) if role is not None else frame.line_px
    foot = frame.height_px - frame.margin_bottom_px
    mark_y = foot - END_FOOT_AIR_PX - line
    close_top = mark_y - END_MARK_GAP_PX - line if goodbye else mark_y
    # The field is the air the page really leaves above the close: the deepest row that ends
    # above it, never the folio (which stands below the box, at the page's own foot).
    content = max(
        (part.y_px + part.h_px for part in page.primitives if part.y_px + part.h_px <= close_top),
        default=0,
    )
    field_px = max(close_top - content, 0)
    primitives: list[Primitive] = []
    if (
        plan is not None
        and facts is not None
        and cuts is not None
        and field_px > int(frame.height_px * 0.15)
    ):
        seen = {
            " ".join(line.text.split()).lower()
            for part in page.primitives
            for line in part.lines
            if line.text.strip()
        }
        panel = end_panel(style, plan, facts, cuts, frame, room_px=field_px, goodbye="")
        body = []
        paper_name = " ".join(str(style.labels.get("paper.name", style.name)).split()).lower()
        for part in panel.primitives[: panel.close_start]:
            words = " ".join(" ".join(line.text.split()) for line in part.lines).lower()
            if part.lines and words and (words in seen or words == paper_name):
                continue
            if part.lines and words:
                seen.add(words)
            body.append(part)
        if body:
            body.sort(key=lambda part: part.y_px)
            blocks: list[list[Primitive]] = []
            edge = 0
            for part in body:
                if blocks and part.y_px - edge < 16:
                    blocks[-1].append(part)
                else:
                    blocks.append([part])
                edge = max(edge, part.y_px + part.h_px)
            span = sum(
                max(one.y_px + one.h_px for one in block) - min(one.y_px for one in block)
                for block in blocks
            )
            if span <= field_px:
                free = field_px - span
                count = len(blocks) + 1
                gaps = [
                    free // count + (1 if index < free % count else 0) for index in range(count)
                ]
                y = content + gaps[0]
                for index, block in enumerate(blocks):
                    top = min(one.y_px for one in block)
                    primitives.extend(
                        one.model_copy(update={"y_px": one.y_px - top + y}) for one in block
                    )
                    y += max(one.y_px + one.h_px for one in block) - top + gaps[index + 1]
                field_px = max(gaps)
    if goodbye:
        primitives.append(
            Primitive(
                type="text",
                role="credit",
                tone="ink",
                cut=cut,
                size_px=size,
                line_px=line,
                x_px=frame.margin_left_px,
                y_px=close_top,
                w_px=frame.content_px,
                h_px=line,
                lines=[TextLine(text=goodbye, width_px=min(200, frame.content_px))],
            )
        )
    # The tombstone is drawn, not typeset (owner decision 34): the shipped faces carry no
    # U+25A0, so the mark is the same rule box the end panel sets, at the page's own foot.
    mark, _depth = written(_mark(style, frame, frame.content_px, {}), frame, top_px=mark_y)
    primitives.extend(mark)
    closed = [*page.primitives, *primitives]
    return page.model_copy(
        update={
            "primitives": closed,
            "slack_px": closed_slack(closed, frame),
            "fit": [
                *page.fit,
                FitCode(step=5, code="fit.end_field", params={"field_px": field_px}),
            ],
        }
    )
