"""The colophon's facts: what the paper printed, and why, in typed rows.

One owner makes this record: the editor's plan states the reasons and the ledger states
the numbers; this module only reads them. It names no item, counts only what printed, and
leaves every sentence to the style's words (decision 9). The furniture below draws the
record; nothing here measures a pixel or holds mutable state.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber, format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .pages.page_accent import accent_words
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
    #: What the page's own pictures measured when it kept the house ink: the floor and the
    #: loudest swatch offered, so the band can say *why* a page is silent (D179).
    floor: float | None = None
    best_chroma: float | None = None


@dataclass(frozen=True)
class ColophonStat:
    """One figure the page shows large: the number, and the words that say what it counts."""

    figure: str
    caption: str


@dataclass(frozen=True)
class ColophonBar:
    """One bar of the desk chart: a desk's name, how many pages it took, and its item count."""

    name: str
    pages: int
    items: int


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
class ColophonChart:
    """One chart the record shows: what it proves, and the numbers it draws.

    The record states a chart as data, never as geometry: a shape that draws charts
    (ADR-0122, FD1) reads this and nothing else, and today's interim strip and bars are one
    reader of it. `headline` is the one sentence the reader meets beside the chart, so the
    numbers and their meaning cannot drift apart (`values` are typed by `kind`).
    """

    kind: Literal["inks", "desks"]
    headline: str
    #: A page per ink (`kind="inks"`) or a desk per bar (`kind="desks"`), in reading order.
    values: tuple[ColophonInk, ...] | tuple[ColophonBar, ...]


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
    #: The charts, in reading order, each with the one sentence that reads it.
    charts: tuple[ColophonChart, ...]
    #: The pages that kept the house ink, in one sentence with what they measured (D179).
    silent_note: str
    ink: str
    paper_ink: str
    stats: tuple[ColophonStat, ...]
    desks: tuple[ColophonBar, ...]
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
    desk_pages: Sequence[tuple[str, int]] = (),
    pictures: int | None = None,
    ink: str = "",
    paper_ink: str = "",
    printed: frozenset[str] | set[str],
    source_printed: frozenset[str] | set[str] | None = None,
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
    source_rows, source_count = _sources(
        plan, facts, printed if source_printed is None else source_printed
    )
    desk_count = plan.ledger.numbers.get("edition.desks") if plan.ledger is not None else None
    desks_alive = (
        int(desk_count.value)
        if desk_count is not None
        else sum(1 for desk in plan.desks if desk.item_ids)
    )
    paper = (
        ColophonRow(
            label["colophon.reading_time"],
            reading,
            (ledger,) if ledger is not None else (),
        ),
        ColophonRow(label["colophon.pages_items"], f"{page_count} · {len(printed)}"),
        ColophonRow(
            label["colophon.desks_sources"],
            f"{desks_alive} · {source_count}",
            (desk_count,) if desk_count is not None else (),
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
        accents=_accents(style, accents, inks),
        inks=tuple(inks),
        charts=_charts(style, plan, inks, desk_pages, page_count=page_count),
        silent_note=_silent_note(style, inks),
        ink=ink,
        paper_ink=paper_ink,
        stats=_stats(style, plan, facts, printed=printed, page_count=page_count, pictures=pictures),
        desks=_desks(style, plan, desk_pages, page_count=page_count),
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


def inks_of(
    pages: Sequence[Any], *, house_ink: str, labels: Mapping[str, str]
) -> tuple[ColophonInk, ...]:
    """Every page's ink in page order, with the words of the reason that chose it.

    A page that took its article's colour states its own palette; a page that kept the house
    ink states the edition's. The strip is this list, so the two can never disagree.
    """
    inks: list[ColophonInk] = []
    for page in pages:
        reason = next((one for one in page.reasons if one.kind == "accent"), None)
        word, how = accent_words(reason) if reason is not None else ("", "")
        params = (reason.params if reason is not None else {}) or {}
        palette = page.palette
        inks.append(
            ColophonInk(
                page_n=page.n,
                ink=str(palette.accent) if palette is not None else house_ink,
                word=word,
                why=labels[f"colophon.accent.{how}"] if how else "",
                floor=float(params["floor"])
                if isinstance(params.get("floor"), int | float)
                else None,
                best_chroma=(
                    float(params["best_chroma"])
                    if isinstance(params.get("best_chroma"), int | float)
                    else None
                ),
            )
        )
    return tuple(inks)


def accents_of(pages: Sequence[Any]) -> tuple[tuple[int, Reason], ...]:
    """Every page's accent or layout reason, with its page number: the colophon's one list.

    The colophon prints a layout reason only where the style has words for it
    (`colophon.page.<code>`), so a form's reason joins the page by adding words (GAP-51).
    """
    return tuple(
        (page.n, reason)
        for page in pages
        for reason in page.reasons
        if reason.kind in ("accent", "layout")
    )


def desk_pages_of(pages: Sequence[Any], plan: EditorialPlan) -> tuple[tuple[str, int], ...]:
    """Each desk and how many pages it took, in the paper's own desk order: the chart's bars."""
    return tuple(
        (desk_id, sum(1 for page in pages if page.desk == desk_id))
        for desk_id in (desk.desk_id for desk in plan.desks)
    )


def pictures_printed(pages: Sequence[Any]) -> int:
    """The pictures the paper printed: every picture and ground a page draws, once each.

    A count the record prints, measured here so the page never counts its own words (the
    picture the strip is drawn with is a `data:` address and is not one of the paper's).
    """
    return sum(
        1
        for page in pages
        for one in page.primitives
        if one.type == "picture" and one.role in ("picture", "ground")
    )


def _silent_note(style: Style, inks: Sequence[ColophonInk]) -> str:
    """Why the pages that kept the house ink kept it, as one measured sentence.

    D179: a silent page is a finding with a number, not an omission. The note states how many
    pages looked, the floor they were measured against and the loudest swatch any of them
    offered, so the reader can see the paper looked and found nothing it could use.
    """
    silent = [one for one in inks if not one.word and one.floor is not None]
    if not silent:
        return ""
    best = max((one.best_chroma or 0.0 for one in silent), default=0.0)
    floor = next((one.floor for one in silent if one.floor is not None), None)
    return (
        style.labels["colophon.accent.silent"]
        .replace("{n}", str(len(silent)))
        .replace("{floor}", f"{floor:g}" if floor is not None else "—")
        .replace("{best}", f"{best:g}" if best else "—")
    )


def _charts(
    style: Style,
    plan: EditorialPlan,
    inks: Sequence[ColophonInk],
    desk_pages: Sequence[tuple[str, int]],
    *,
    page_count: int = 0,
) -> tuple[ColophonChart, ...]:
    """The record's charts, in reading order, each with the one sentence that reads it.

    A chart is data here, never geometry: the ink strip (one value per page) and the desk
    chart (one bar per desk), and the sentence that says what happened before the chart
    proves it. A chart is stated only when it has numbers to draw.
    """
    charts: list[ColophonChart] = []
    if inks:
        charts.append(ColophonChart("inks", _inks_headline(style, inks), tuple(inks)))
    bars = _desks(style, plan, desk_pages, page_count=page_count)
    if bars:
        charts.append(ColophonChart("desks", _desks_headline(style, bars), tuple(bars)))
    return tuple(charts)


def _inks_headline(style: Style, inks: Sequence[ColophonInk]) -> str:
    """The colour bar's own sentence: how many pages took their picture's colour, and why not."""
    label = style.labels
    accented = [one for one in inks if one.word]
    if not inks:
        return ""
    if accented:
        first = accented[0]
        return (
            label["colophon.inks.headline"]
            .replace("{page}", f"p{first.page_n}")
            .replace("{colour}", first.word)
        )
    return label["colophon.inks.headline.none"]


def _desks_headline(style: Style, bars: Sequence[ColophonBar]) -> str:
    """The desk chart's own sentence: which desk takes the most pages, and how many share."""
    label = style.labels
    if not bars:
        return ""
    widest = max(bars, key=lambda one: one.pages)
    # No figure in a headline: every printed number carries its ledger key (ADR-0088 am.10),
    # and the counts are the stats band's own job. The headline says what happened, in words.
    key = (
        "colophon.desks.headline.other"
        if widest.name == label.get("colophon.desks.other", "Other pages")
        else "colophon.desks.headline"
    )
    return label[key].replace("{desk}", widest.name)


def _stats(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    *,
    printed: frozenset[str] | set[str],
    page_count: int,
    pictures: int | None = None,
) -> tuple[ColophonStat, ...]:
    """The paper's four figures, each read from the ledger or the plan, never written here.

    A figure the edition does not state prints an em dash, never a zero: the page says what it
    knows. `edition.read` is the cover's own number (`extent.read`), so the colophon cannot
    price the words a second time.
    """
    label = style.labels
    ledger = plan.ledger.numbers.get("edition.read")
    # The paper's own convention for minutes (`format_minutes`: 6, 6¼), never 6.25.
    minutes = format_minutes(ledger.value) if ledger is not None else label["colophon.stat.none"]
    printed_pictures = [facts[item_id].picture for item_id in printed if item_id in facts]
    printed_pictures = [one for one in printed_pictures if one is not None]
    measured = sum(1 for one in printed_pictures if one.facts is not None)
    caption = label["colophon.stat.pictures"]
    if printed_pictures and measured != len(printed_pictures):
        caption = label["colophon.stat.pictures.unmeasured"].replace("{measured}", str(measured))
    kept = plan.ledger.numbers.get("more.items") or plan.ledger.numbers.get("edition.rundown")
    return (
        ColophonStat(str(page_count), label["colophon.stat.pages"]),
        ColophonStat(minutes, label["colophon.stat.minutes"]),
        ColophonStat(
            str(pictures) if pictures else label["colophon.stat.none"],
            caption,
        ),
        ColophonStat(
            _figure(kept.value) if kept is not None and kept.value else label["colophon.stat.none"],
            label["colophon.stat.more"],
        ),
    )


def _desks(
    style: Style,
    plan: EditorialPlan,
    desk_pages: Sequence[tuple[str, int]],
    *,
    page_count: int = 0,
) -> tuple[ColophonBar, ...]:
    """Pages per desk, in the editor's own order, named as the contents names them.

    The chart is the paper's shape at a glance: a general reader sees where the pages went
    without reading a row. A desk that printed no page is left out, and a page no desk owns
    (the cover, the colophon) is not a desk's page.
    """
    names = {desk.desk_id: desk.name for desk in plan.desks}
    counts = {desk.desk_id: len(desk.item_ids) for desk in plan.desks}
    bars: list[ColophonBar] = []
    for desk_id, pages in desk_pages:
        if pages <= 0:
            continue
        bars.append(ColophonBar(names.get(desk_id, desk_id), pages, counts.get(desk_id, 0)))
    other = page_count - sum(one.pages for one in bars)
    if other > 0:
        bars.append(ColophonBar(style.labels.get("colophon.desks.other", "Other pages"), other, 0))
    return tuple(bars)


def _figure(value: float) -> str:
    """A ledger figure as the page prints it: a whole number has no decimal tail (34, not 34.0)."""
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def _accents(
    style: Style, accents: Sequence[tuple[int, Reason]], inks: Sequence[ColophonInk] = ()
) -> tuple[ColophonRow, ...]:
    """Every page's accent and why, one row per page: `p7 · blue — the article's own pictures`.

    One writer for the printed clause (D132): the fact is the page's own `accent` reason and
    the words come from the style. A page whose accent is the house ink states no reason, so
    it prints no row: the colophon lists what the paper chose, never a default.
    """
    label = style.labels
    by_page: dict[int, list[str]] = {}
    for page_n, reason in accents:
        words = ""
        if reason.kind == "layout":
            variant = reason.params.get("why") or reason.params.get("ground")
            found = label.get(f"colophon.page.{reason.code}.{variant}") or label.get(
                f"colophon.page.{reason.code}"
            )
            if found:
                words = found.format_map(reason.params)
        else:
            word, how = accent_words(reason)
            if word:
                words = f"{word} — {label[f'colophon.accent.{how}']}"
        if words:
            by_page.setdefault(page_n, []).append(words)
    rows: list[ColophonRow] = []
    for page_n, clauses in by_page.items():
        for index, clause in enumerate(clauses):
            rows.append(ColophonRow(label=f"p{page_n}" if index == 0 else "", value=clause))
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
