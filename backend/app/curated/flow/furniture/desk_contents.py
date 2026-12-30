"""How a desk prints on the contents page (§14.7): its row, and the minutes below the list.

The contents page's fit plumbing lives in `contents.py`; this module owns the desk-specific
content, because a desk row is a different piece from a feature row:

- one row a desk that has material — its number, name, format, one line of what it holds and
  its page; a desk that is empty prints **no row** (owner, 18 November 2026);
- one discreet line naming the quiet desks together, built from their
  `desk/empty/no_new_items` reasons, and one row for a desk with items but no room
  (`no_new_items` and `no_room` are the plan's two empty reasons);
- below the list, each active desk's PRINTED minutes from the one ledger owner and, when
  the room was unusual, one short reader-facing sentence (§14.4), then the order note (§14.5).

Every number comes from the ledger's `desk.<id>.read`, the same figure the cover prints. No
planned share and no reason's number reaches the page: reasons stay structured in the plan.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan, Ledger, format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from .. import desk_format
from ..block_parts import Part
from ..keyed import Keyed, joined, keyed
from .page_build import render

#: One rendered row: the item it names (None for a desk) and its measured parts.
Row = tuple[str, list[Part]]

#: One block below the desk list: the group the plan knows it by, and its measured parts.
Tail = tuple[str, list[Part]]

#: The groups below the list: the quiet desks' one line, a desk's minutes, the order note.
QUIET = "contents:quiet"
MINUTES = "contents:minutes"
ORDER_NOTE = "contents:order"

#: The note below the desk list when the style states none (§14.5).
DEFAULT_ORDER = "Desks run in the order you set."

#: The room reasons' default sentences, with the plan's params filled in. A style may word
#: them its own way; the numbers always come from the reason, never from this table.
ROOM_WHY: dict[str, str] = {
    "lead": "{name} opens the paper.",
    "pooled": "{name} runs long today: a busy day.",
    "heavy_day": "A busy day for {name}.",
}

#: The quiet line's default sentences: one desk, or several (§14.7).
DEFAULT_QUIET_ONE = "{name} is quiet today."
DEFAULT_QUIET_MANY = "{names} are quiet today."

#: The day's shape, stated in the page's own terms: how many desks are alive and how much
#: there is to read. `{desks}` is the count of desks with material, `{minutes}` the sitting's
#: reading minutes; a day with nothing to read states its desks alone (DK0414, rung 2).
DEFAULT_SHAPE = "{desks} · {minutes}"

#: A desk row's key: it finds the desk's page, and it is not an item.
DESK_KEY = "_desk:"


def quiet(desk: DeskPlan) -> bool:
    """Whether the page notes this desk once instead of indexing it (§14.7, owner 18 Nov).

    `empty` states two reasons: `no_new_items` is a quiet desk (no row, one shared line) and
    `no_room` is an active desk whose items went to "More" (it keeps its row and says why).
    """
    return desk.empty == "no_new_items"


def more_active(plan: EditorialPlan, pages: Mapping[str, int] | None = None) -> bool:
    """Whether the edition prints More: its remainders or its final more.items ledger say so."""
    del pages
    if getattr(plan, "rundown_more", ()) or ():
        return True
    ledger = getattr(plan, "ledger", None)
    if ledger is None:
        return False
    number = ledger.numbers.get("more.items")
    return number is not None and number.value > 0


def why_lines(plan: EditorialPlan) -> int:
    """How many why lines the tail prints: one for each desk that has a minutes row.

    A quiet desk prints no minutes, and neither does a desk whose printed figure is empty,
    so a page that cuts the why lines cuts this many, and `contents.py` says so in
    `fit.contents_condensed`'s `cuts`.
    """
    ledger = plan.ledger
    if ledger is None:
        return 0
    count = 0
    for desk in plan.desks:
        key = f"desk.{desk.desk_id}.read"
        number = ledger.numbers.get(key)
        if prints_minutes(desk) and number is not None and format_minutes(number.value):
            count += 1
    return count


def prints_minutes(desk: DeskPlan) -> bool:
    """Whether the contents may print this desk's minutes row: a desk that holds material.

    Decision 26 prices every printed item's own words, whatever desk it sits on. A watch
    grid's row headline and line are read too, so a watch desk with a printed figure has a
    minutes row like any other.
    """
    return not quiet(desk)


def item_of(key: str) -> str | None:
    """The item a contents row prints, or None for a desk's row (a desk is not an item)."""
    return None if key.startswith(DESK_KEY) else key


def desk_rows(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    width: int,
    pages: Mapping[str, int],
    type_scale: TypeScale,
) -> list[Row]:
    """One row a desk that has material: its number, name, line about itself and page.

    A desk with nothing new prints no row (§14.7, owner 18 November 2026): its name joins the
    one quiet line below the list. A desk with items but no room keeps its row and says
    `no_room`, with no page.
    """
    out: list[Row] = []
    number = 0
    live_more = more_active(plan, pages)
    more_desks = {row.id for row in style.desks if row.fallback}
    for desk in plan.desks:
        more_row = desk.desk_id in more_desks and live_more
        if quiet(desk) and not more_row:
            continue
        # The rows are numbered 1..N: a quiet desk keeps no row, so it keeps no number. A
        # reader who sees 1, 3, 5 asks where 2 went (§8: the contents number only the desks
        # that print).
        number += 1
        resolved = pages.get(f"_desk:{desk.desk_id}")
        values = {
            "desk.number": str(number),
            "desk.name": desk.name,
            # A desk with no printed page has no page, never the literal `0`.
            "desk.page": "" if resolved is None else str(resolved),
            # §14.7's row: the format, then one line of what the desk holds. Both come from
            # the plan; the format's name is the style's word for it.
            "desk.detail": ""
            if more_row
            else joined(
                one
                for one in (
                    desk_format.format_name(style, desk),
                    desk_format.detail(
                        style,
                        desk,
                        len(desk.item_ids),
                        facts=facts,
                        ids=desk.item_ids,
                        ledger=plan.ledger,
                    ),
                )
                if one
            ),
            "desk.empty": empty_line(style, desk),
        }
        block = (
            "contents-desk-empty" if desk.empty is not None and not more_row else "contents-desk"
        )
        parts = render(style, block, values, width, cuts, type_scale=type_scale)
        out.append((f"_desk:{desk.desk_id}", parts))
    return out


def desk_tail(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    condensed: bool = False,
    pages: Mapping[str, int] | None = None,
) -> list[Tail]:
    """Below the desk list: the quiet line, each active desk's minutes and why, the order note.

    §14.7 with §14.4: the minutes are the plan's `given_minutes` for the sitting, and the why
    is the desk's room reasons word for word, so no number is ever typed by hand. `condensed`
    cuts the why lines — the page's lowest-priority rows — to keep the foot margin; the
    minutes and the note stay. A quiet desk has no minutes row: the one line names it.
    """
    if not plan.desks:
        return []
    width = frame.content_px
    scale = frame.type_scale
    out: list[Tail] = []
    folded = quiet_line(style, plan, width, cuts, scale, pages=pages)
    if folded is not None:
        out.append((QUIET, folded))
    # Amendment 27: each desk row already states its minutes. A second minutes band
    # repeated the same figures; the contents keeps one owner for each fact.
    return out


def shape(style: Style, plan: EditorialPlan) -> Keyed:
    """The day's shape in the index's own terms: the desks alive, and the reading minutes.

    A contents page that only lists rows says what happened; a shape line says what kind of
    day it was, so a thin day reads as a quiet day rather than a shortfall. Both numbers come
    from the ledger — `edition.desks` and `edition.read` — never from a hand, and the printed
    words carry both keys (ADR §1, §8).
    """
    if not plan.desks:
        return Keyed(plan.label)
    ledger = plan.ledger
    count = ledger.numbers.get("edition.desks") if ledger is not None else None
    alive = (
        int(count.value) if count is not None else sum(1 for desk in plan.desks if desk.item_ids)
    )
    desks = f"{alive} desk" if alive == 1 else f"{alive} desks"
    read = ledger.numbers.get("edition.read") if ledger is not None else None
    value = format_minutes(read.value if read is not None else plan.extent.read)
    minutes = f"{value} min to read" if value else ""
    said = (
        style.labels.get("contents.shape", DEFAULT_SHAPE)
        .replace("{desks}", desks)
        .replace("{minutes}", minutes)
    )
    text = " · ".join(part.strip() for part in said.split("·") if part.strip(" ·"))
    return Keyed(text, tuple(one for one in (count, read) if one is not None))


def quiet_sentence(
    style: Style, plan: EditorialPlan, pages: Mapping[str, int] | None = None
) -> str:
    """The quiet desks as one sentence, or nothing when every desk has material (§14.7).

    One desk reads `Listening is quiet today`; several read `Local, Listening and More are
    quiet today`, in the reader's order. The style's words win when it states them; the default
    sentence lives here, as every other default does. The contents prints it as its own line
    and the cover folds it into its one desk line, so both pages word it the same way.
    """
    # Merge5: Cover3 excluded More from this line whenever its rundown printed, but
    # `desk_rows` still skipped the quiet More desk, so the refetched paper named More
    # nowhere on p02 (both frames). OakNova restored main's line on 24 Nov; a truthful
    # More row is Craft2's work, not a number invented here.
    muted = {row.id for row in style.desks if row.mute_when_quiet}
    live_more = more_active(plan, pages)
    more_desks = {row.id for row in style.desks if row.fallback}
    names = [
        desk.name
        for desk in plan.desks
        if quiet(desk)
        and desk.desk_id not in muted
        and not (desk.desk_id in more_desks and live_more)
    ]
    if not names:
        return ""
    if len(names) == 1:
        return style.labels.get("contents.quiet.one", DEFAULT_QUIET_ONE).replace("{name}", names[0])
    joined = f"{', '.join(names[:-1])} and {names[-1]}"
    return style.labels.get("contents.quiet.many", DEFAULT_QUIET_MANY).replace("{names}", joined)


def quiet_line(
    style: Style,
    plan: EditorialPlan,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale,
    pages: Mapping[str, int] | None = None,
) -> list[Part] | None:
    """The quiet desks' one discreet line, rendered from their `no_new_items` reasons (§14.7)."""
    sentence = quiet_sentence(style, plan, pages)
    if not sentence:
        return None
    return render(
        style,
        "contents-order-note",
        {"contents.order": sentence},
        width,
        cuts,
        type_scale=type_scale,
    )


def minutes(style: Style, desk: DeskPlan, ledger: Ledger | None = None) -> Keyed:
    """The desk's PRINTED minutes from the one ledger owner (decision 26).

    The cover's masthead, the footer and the index read the same key. A room budget is a
    plan, not a figure the reader got; it never prints here. The number carries its ledger
    key so a later pass cannot substitute a second estimate.
    """
    key = f"desk.{desk.desk_id}.read"
    number = ledger.numbers.get(key) if ledger is not None else None
    value = format_minutes(number.value) if number is not None else ""
    if not value:
        return Keyed("")
    label = style.labels.get("contents.minutes", "{minutes} min to read")
    return keyed(number, label.replace("{minutes}", value))


def why(style: Style, desk: DeskPlan, ledger: Ledger | None = None) -> Keyed:
    """Why the desk got the room it got: its room reasons in the style's own words.

    A reason that states a ledger figure carries that figure's key with it: the share
    (`desk.<id>.room`) or the minutes pooled from other desks (`desk.<id>.pooled`).
    """
    if desk.empty is not None:
        # The desk's own line above already states the reason; the minutes row does not repeat it.
        return Keyed("")
    pieces: list[str | Keyed] = []
    for reason in desk.reasons:
        if reason.kind != "room":
            continue
        text = _reason_words(style, reason, desk)
        if not text:
            continue
        # The sentence explains the printed figure beside it; the reason's own numeric
        # params are a plan and never reach the reader.
        key = f"desk.{desk.desk_id}.read"
        pieces.append(keyed(ledger.numbers.get(key) if ledger is not None else None, text))
    return joined(pieces)


def _reason_words(style: Style, reason: Reason, desk: DeskPlan) -> str:
    """One unusual room reason as a short reader-facing sentence, with no planned number."""
    default = ROOM_WHY.get(reason.code)
    if default is None:
        return ""
    sentence = style.labels.get(f"room.{reason.code}", default)
    return sentence.replace("{name}", desk.name) if sentence else ""


def empty_line(style: Style, desk: DeskPlan) -> str:
    """The empty desk's one line, with the date the reason states when it states one.

    The design's sentence is `Listening — nothing new since Tuesday 10 November`, but the
    editor's `no_new_items` reason carries no date today: the line prints what the plan
    states and never invents a day (DK0410's gap note).
    """
    code = desk.empty or "no_new_items"
    reason = next((one for one in desk.reasons if one.kind == "desk" and one.code == code), None)
    date = reason.params.get("date") if reason is not None else None
    if date:
        return style.labels.get(f"desk.empty.{code}.since", "Nothing new since {date}.").replace(
            "{date}", str(date)
        )
    return desk_format.empty_line(style, desk)
