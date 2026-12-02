"""The colophon's facts: what the paper printed, and why, in typed rows.

One owner makes this record: the editor's plan states the reasons and the ledger states
the numbers; this module only reads them. It names no item, counts only what printed, and
leaves every sentence to the style's words (decision 9). The furniture below draws the
record; nothing here measures a pixel or holds mutable state.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber, format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .page_accent import accent_words
from .source_lines import group_source_name

#: The order of the seven owners, each with the style key that says what it decided.
OWNERS = (
    "facts",
    "editor",
    "art direction",
    "forms",
    "typeset",
    "flow",
    "critic",
)


@dataclass(frozen=True)
class ColophonInk:
    """One page's ink: the colour it prints and, when it left the house, why.

    The printer's colour bar is this list in page order: the reader sees the paper's whole
    palette at a glance, and the page number and the reason sit beside the swatch that left
    the house ink. A page that prints the house colour carries no `why`: it made no choice.
    """

    page_n: int
    ink: str
    word: str = ""
    why: str = ""


@dataclass(frozen=True)
class ColophonRow:
    """One ruled row: the label at the left, the stated value at the right.

    `numbers` are the ledger numbers the value prints, so a critic can bind the figure to
    the edition without reading the words (ADR-0088 amendment 10 §1). A row whose value
    prints no figure carries none.
    """

    label: str
    value: str
    numbers: tuple[LedgerNumber, ...] = ()


@dataclass(frozen=True)
class ColophonReason:
    """One reason code, counted over the printed stories that carry it."""

    code: str
    name: str
    count: int
    sentence: str
    numbers: tuple[LedgerNumber, ...] = ()


@dataclass(frozen=True)
class ColophonFacts:
    """Everything the last page prints, already bound to this edition."""

    title: str
    day_label: str
    lead: str
    paper: tuple[ColophonRow, ...]
    settings: tuple[ColophonRow, ...]
    reasons: tuple[ColophonReason, ...]
    accents: tuple[ColophonRow, ...]
    inks: tuple[ColophonInk, ...]
    stats: tuple[ColophonRow, ...]
    sources: tuple[ColophonRow, ...]
    owners: tuple[tuple[str, str], ...]
    minutes_note: str
    memory_note: str
    quiet_note: str
    back: str

    def numbers(self) -> tuple[LedgerNumber, ...]:
        """Every figure the page prints, so flow can put them in the edition's ledger."""
        out: list[LedgerNumber] = []
        for row in (
            *self.paper,
            *self.settings,
            *self.sources,
            *self.reasons,
            *self.accents,
            *self.stats,
        ):
            out.extend(row.numbers)
        return tuple(out)


def colophon_facts(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    *,
    findings: Sequence[Reason] = (),
    accents: Sequence[tuple[int, Reason]] = (),
    inks: Sequence[ColophonInk] = (),
    printed: frozenset[str] | set[str],
    page_count: int,
    more_page: int = 0,
) -> ColophonFacts:
    """The one read of the plan that the page draws, at the page count it really has."""
    label = style.labels
    # Cover2 dependency: `edition.read` is the one number the cover prices and prints.
    # `printed_extent()` is its owner in the editor; never price the words again here.
    ledger = plan.ledger.numbers.get("edition.read")
    glyphs = format_minutes(ledger.value) if ledger is not None else ""
    reading = (
        f"{glyphs} min"
        if glyphs
        else (label["colophon.reading.under_minute"] if ledger is not None else "—")
    )
    source_rows, source_count = _sources(plan, facts, printed)
    paper = (
        ColophonRow(
            label["colophon.reading_time"],
            reading,
            (ledger,) if ledger is not None else (),
        ),
        ColophonRow(label["colophon.pages_items"], f"{page_count} · {len(printed)}"),
        ColophonRow(
            label["colophon.desks_sources"],
            f"{len(plan.desks)} · {source_count}",
        ),
    )
    marks = len(plan.inputs.favourites.creator_ids) + len(plan.inputs.favourites.series_ids)
    preset = plan.inputs.preset
    settings = (
        ColophonRow(label["colophon.sitting"], preset.time),
        ColophonRow(label["colophon.reading"], f"{preset.lean} · {preset.articles}"),
        ColophonRow(label["colophon.you_follow"], _follow_words(label, marks)),
    )
    return ColophonFacts(
        title=label["colophon.title"],
        day_label=plan.label,
        lead=label["colophon.lead"],
        paper=paper,
        settings=settings,
        reasons=_reasons(style, plan, findings, printed),
        accents=_accents(style, accents),
        inks=tuple(inks),
        stats=_stats(style, plan, facts, printed=printed, page_count=page_count),
        sources=source_rows,
        owners=tuple(
            (owner, label[f"colophon.owner.{owner}"])
            for owner in OWNERS
            if f"colophon.owner.{owner}" in label
        ),
        minutes_note=label["colophon.minutes_note"],
        memory_note=label["colophon.memory_note"],
        quiet_note=label["colophon.quiet"],
        back=label["colophon.back"].replace("{n}", str(more_page or "—")),
    )


def _stats(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    *,
    printed: frozenset[str] | set[str],
    page_count: int,
) -> tuple[ColophonRow, ...]:
    """The paper's four figures, each read from the ledger or the plan, never written here.

    `edition.read` is the cover's own number (`extent.read`), so the colophon cannot price the
    words a second time; the pictures' count reads the printed items' own facts, and "every one
    measured" is only said when the plan states a measurement for every printed picture.
    """
    label = style.labels
    ledger = plan.ledger.numbers.get("edition.read")
    minutes = format_minutes(ledger.value) if ledger is not None else ""
    pictures = [facts[item_id].picture for item_id in printed if item_id in facts]
    pictures = [one for one in pictures if one is not None]
    measured = sum(1 for one in pictures if one.facts is not None)
    rows = [ColophonRow(label=str(page_count), value=label["colophon.stat.pages"])]
    if minutes:
        rows.append(ColophonRow(label=minutes, value=label["colophon.stat.minutes"]))
    if pictures:
        rows.append(
            ColophonRow(
                label=str(len(pictures)),
                value=(
                    label["colophon.stat.pictures"]
                    if measured == len(pictures)
                    else label["colophon.stat.pictures.unmeasured"].replace(
                        "{measured}", str(measured)
                    )
                ),
            )
        )
    kept = plan.ledger.numbers.get("edition.rundown")
    if kept is not None and kept.value:
        rows.append(ColophonRow(label=str(kept.value), value=label["colophon.stat.more"]))
    return tuple(rows)


def _accents(style: Style, accents: Sequence[tuple[int, Reason]]) -> tuple[ColophonRow, ...]:
    """Every page's accent and why, one ruled row each: `p7 · blue — the article's own pictures`.

    One writer for the printed clause (D132): the fact is the page's own `accent` reason and
    the words come from the style. A page whose accent is the house ink states no reason, so
    it prints no row: the colophon lists what the paper chose, never a default.
    """
    label = style.labels
    rows: list[ColophonRow] = []
    for page_n, reason in accents:
        word, how = accent_words(reason)
        if not word:
            continue
        why = label[f"colophon.accent.{how}"]
        rows.append(ColophonRow(label=f"p{page_n}", value=f"{word} — {why}"))
    return tuple(rows)


def _reasons(
    style: Style,
    plan: EditorialPlan,
    findings: Sequence[Reason],
    printed: frozenset[str] | set[str],
) -> tuple[ColophonReason, ...]:
    """One row per code, counting DISTINCT printed stories that carry the code."""
    by_item: dict[str, set[str]] = {}
    for feature in plan.features:
        by_item.setdefault(feature.item_id, set()).update(reason.code for reason in feature.reasons)
    for item_id, reason in (*plan.rundown_reasons.items(), *plan.desk_reasons.items()):
        by_item.setdefault(item_id, set()).add(reason.code)
    for reason in findings:
        item_id = reason.params.get("item")
        if isinstance(item_id, str):
            by_item.setdefault(item_id, set()).add(reason.code)
    # The plan's order is the only order the paper has. Codes are first seen in that
    # order, so the page does not invent a ranking of reasons.
    order = _reading_order(plan)
    # A list in the paper's printed order: a set would let PYTHONHASHSEED decide the
    # order of the item_ids the ledger prints, so the same edition would change bytes.
    seen: dict[str, list[str]] = {}
    for item_id in order:
        if item_id in printed:
            for code in sorted(by_item.get(item_id, ())):
                seen.setdefault(code, []).append(item_id)
    out: list[ColophonReason] = []
    for code, item_ids in seen.items():
        words = style.labels.get(f"colophon.reason.{code}")
        one = style.labels.get(f"colophon.reason.{code}.one")
        name = style.labels.get(f"colophon.reason_name.{code}")
        if words is None or name is None:
            continue  # a code with no words in this style is not a claim the page can make
        out.append(
            ColophonReason(
                code=code,
                name=name,
                count=len(item_ids),
                sentence=_reason_sentence(words, one, item_ids),
                numbers=(_count(f"colophon.reason.{code}", len(item_ids), plan, tuple(item_ids)),),
            )
        )
    return tuple(out)


def _reason_sentence(words: str, one: str | None, item_ids: Sequence[str]) -> str:
    """The one sentence a reader reads, in its own number: a count of one says so in words.

    The critic refuses a plural noun after a printed 1 ("1 stories"), so a code that one
    story carries prints the style's `.one` sentence: "one story · it fits the sitting."
    """
    if len(item_ids) == 1 and one is not None:
        return one
    return words.replace("{n}", str(len(item_ids)))


def _count(
    key: str,
    value: int,
    plan: EditorialPlan,
    item_ids: Sequence[str] = (),
) -> LedgerNumber:
    """One count the page prints, as the ledger states it (ADR-0088 amendment 10 §1)."""
    return LedgerNumber(
        key=key,
        value=float(value),
        unit="items",
        sitting_minutes=int(plan.ledger.sitting.value),
        item_ids=tuple(item_ids),
    )


def _follow_words(label: Mapping[str, str], marks: int) -> str:
    """The reader's marks in the paper's own count words, never a jargon label."""
    if marks == 0:
        return label["colophon.follow.none"]
    if marks == 1:
        return label["colophon.follow.one"]
    return label["colophon.follow.many"].replace("{n}", str(marks))


def _reading_order(plan: EditorialPlan) -> list[str]:
    order = [
        *plan.order,
        *(item for pairing in plan.pairings for item in pairing.item_ids),
        *(item for group in plan.rundown for item in group.item_ids),
        *plan.coming_up,
    ]
    return list(dict.fromkeys(order))


def _sources(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    printed: frozenset[str] | set[str],
) -> tuple[tuple[ColophonRow, ...], int]:
    """Printed sources, each with its one printed name and its printed item count."""
    groups: dict[str, list[ItemFacts]] = {}
    for item_id in _reading_order(plan):
        item = facts.get(item_id)
        if item_id in printed and item is not None:
            groups.setdefault(item.source_id, []).append(item)
    named = [
        (group_source_name(items), len(items), source_id, tuple(one.item_id for one in items))
        for source_id, items in groups.items()
    ]
    rows = tuple(
        sorted(
            (
                ColophonRow(
                    name,
                    f"{count} {'item' if count == 1 else 'items'}",
                    (_count(f"colophon.source.{source_id}", count, plan, item_ids),),
                )
                for name, count, source_id, item_ids in named
                if name
            ),
            key=lambda row: (-int(row.value.split()[0]), row.label),
        )
    )
    return rows, len(groups)
