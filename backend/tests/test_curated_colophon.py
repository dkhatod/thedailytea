"""The colophon is the paper's last page, composed from what actually printed.

These tests read the emitted page plan, not a web view. Every figure on the page must
be traceable to the ledger or to an item that really printed; reasons are grouped by
their code and counted over printed stories, never one line per item (decision 33).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.curated.contracts.common import Reason
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.furniture.end import END_MARK
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)
FRAMES = {frame.frame_id: frame for frame in STYLE.frames}


def _plan():
    pool = [
        facts("a1", minutes=6, source="src1"),
        facts("r1", minutes=2, source="src1"),
        facts("v1", kind="video", minutes=8, source="src2"),
    ]
    return edit(edition(*pool, source_desks={"src1": "news", "src2": "watching"})), {
        one.item_id: one for one in pool
    }


def _compose(frame_id: str):
    """One desk paper with a held item, so More and the colophon both print."""
    import app.curated.flow.book as book
    from app.curated.contracts.editorial import LedgerNumber

    plan, by_id = _plan()
    spilled = {
        "desk.watching.spilled": LedgerNumber(
            key="desk.watching.spilled",
            value=1,
            unit="items",
            sitting_minutes=30,
            item_ids=("v1",),
            destination="More",
        )
    }
    old_spilled, old_ids = book.spilled_from, book.printed_ids
    book.spilled_from = lambda _sections: spilled  # type: ignore[assignment]
    book.printed_ids = lambda *_pages: frozenset({"a1", "r1"})  # type: ignore[assignment]
    try:
        return compose(
            style=STYLE,
            plan=plan,
            facts=by_id,
            frame_id=frame_id,
            goodbye="See you Monday. The desks open at seven.",
        )
    finally:
        book.spilled_from, book.printed_ids = old_spilled, old_ids  # type: ignore[assignment]


def _words(page) -> str:
    return " ".join(
        " ".join(line.text for line in primitive.lines)
        for primitive in page.primitives
        if primitive.lines
    )


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_the_colophon_is_the_last_page_after_more(frame_id: str) -> None:
    """Decision 33: one page of the paper, with its own folio, after More."""
    plan = _compose(frame_id)
    # Re-pinned by the token sheet (D5/Q5): the phone body is the sheet's 17/27, so the phone's
    # colophon record sets in two pages. The law still holds — More, then only colophon pages —
    # and the cue on More points at the FIRST colophon page.
    sections = [page.section for page in plan.pages]
    more_at = sections.index("more")
    tail = sections[more_at + 1 :]
    assert tail and set(tail) == {"colophon"}, sections
    colophons = [page for page in plan.pages if page.section == "colophon"]
    last = colophons[-1]
    assert last.role == "colophon"
    folios = [
        " ".join(line.text for line in primitive.lines)
        for primitive in last.primitives
        if primitive.role == "folio"
    ]
    assert any("COLOPHON" in one for one in folios), folios
    assert sum(one.strip().isdigit() for one in folios) == 1
    cue = [
        one
        for one in plan.pages[more_at].primitives
        if "HOW THIS PAPER WAS MADE" in _words_one(one)
    ]
    assert len(cue) == 1
    assert str(colophons[0].n) in _words_one(cue[0]), "the cue points to the page, not a URL"
    assert not any(
        getattr(primitive, "href", None) for page in plan.pages for primitive in page.primitives
    )


def _words_one(primitive) -> str:
    return " ".join(line.text for line in primitive.lines)


def test_reasons_are_grouped_by_code_over_what_printed() -> None:
    """Decision 33 + 9: one line per code, counted over printed stories only."""
    from app.curated.flow.colophon_facts import colophon_facts

    plan, by_id = _plan()
    # Two printed features carry `fit`; an unprinted row carries it too and must not
    # raise the count or add a line.
    plan = plan.model_copy(
        update={
            "features": [
                feature.model_copy(
                    update={"reasons": [Reason(kind="signal", code="fit", params={"minutes": 4})]}
                )
                for feature in plan.features
            ],
            "rundown_reasons": {"r1": Reason(kind="signal", code="fit", params={"minutes": 4})},
        }
    )
    printed = frozenset(feature.item_id for feature in plan.features)
    record = colophon_facts(STYLE, plan, by_id, printed=printed, page_count=9)
    fits = [row for row in record.reasons if row.code == "fit"]
    assert len(fits) == 1
    assert fits[0].count == 2
    sentence = STYLE.labels["colophon.reason.fit"]
    assert fits[0].sentence == sentence.replace("{n}", "2")
    assert not any(identifier in fits[0].sentence for identifier in ("a1", "v1", "r1"))
    assert not any("3 stories" in row.sentence for row in record.reasons)


def test_a_source_row_prints_its_domain_but_never_the_owner_s_label() -> None:
    """Owner decision 59 (25 November 2026): a domain beats nothing, a label never prints.

    Facts-keep's F1 dropped the host, and the record lost the row that located those items.
    Two sources here, so each group states its own one name.
    """
    from app.curated.flow.colophon_facts import colophon_facts

    plan, by_id = _plan()
    domain = by_id["a1"].model_copy(
        update={"source_name": "example.test", "source_name_kind": "domain"}
    )
    stated = by_id["r1"].model_copy(
        update={
            "source_id": "src3",
            "source_name": "Harbour Notes",
            "source_name_kind": "stated",
        }
    )
    record = colophon_facts(
        STYLE,
        plan,
        {**by_id, "a1": domain, "r1": stated},
        printed=frozenset({"a1", "r1"}),
        page_count=9,
    )
    names = " ".join(f"{row.label} {row.value}" for row in record.sources)
    assert "example.test" in names and "Harbour Notes" in names
    assert "src1" not in names and "src3" not in names


def test_a_source_row_prints_no_name_when_the_facts_state_none() -> None:
    """`omitted` prints nothing: the record drops the row rather than inventing the label."""
    from app.curated.flow.colophon_facts import colophon_facts

    plan, by_id = _plan()
    omitted = by_id["a1"].model_copy(update={"source_name": None, "source_name_kind": "omitted"})
    record = colophon_facts(
        STYLE,
        plan,
        {**by_id, "a1": omitted},
        printed=frozenset({"a1", "r1"}),
        page_count=9,
    )
    names = " ".join(f"{row.label} {row.value}" for row in record.sources)
    assert "src1" not in names


def test_a_cover_only_item_is_not_a_front_source() -> None:
    """issue-04: the front source list agrees with the desk pages, not a cover-only lead."""
    from app.curated.flow.colophon_facts import colophon_facts

    plan, by_id = _plan()
    named = {
        "r1": by_id["r1"].model_copy(
            update={"source_name": "Harbour Notes", "source_name_kind": "stated"}
        ),
        "v1": by_id["v1"].model_copy(
            update={"source_name": "Video Desk", "source_name_kind": "stated"}
        ),
    }
    record = colophon_facts(
        STYLE,
        plan,
        {**by_id, **named},
        printed=frozenset({"v1", "r1"}),
        source_printed=frozenset({"r1"}),
        page_count=9,
    )
    rows = " ".join(f"{row.label} {row.value}" for row in record.sources)
    assert "Harbour Notes 1 item" in rows
    assert "Video Desk" not in rows


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_no_two_colophon_text_boxes_share_a_pixel(frame_id: str) -> None:
    """A last page a reader can read: the measured boxes cannot collide or cross the folio."""
    plan = _compose(frame_id)
    page = plan.pages[-1]
    boxes = [
        (p.x_px, p.y_px, p.x_px + p.w_px, p.y_px + p.h_px)
        for p in page.primitives
        if p.lines and p.role != "folio"
    ]
    for index, left in enumerate(boxes):
        for right in boxes[index + 1 :]:
            overlaps = (
                left[0] < right[2]
                and right[0] < left[2]
                and left[1] < right[3]
                and right[1] < left[3]
            )
            assert not overlaps, (frame_id, left, right)
    frame = FRAMES[frame_id]
    assert max(box[3] for box in boxes) < frame.height_px - 34


def test_the_style_owns_the_colophon_hierarchy() -> None:
    """The mockup's lede, small-cap labels and ruled rows come from style tokens."""
    for name in (
        "colophon-lede",
        "colophon-label",
        "colophon-row",
        "colophon-value",
        "colophon-code",
        "colophon-section",
    ):
        assert STYLE.types[name].size_px > 0, name
    assert STYLE.types["colophon-lede"].size_px > STYLE.types["colophon-section"].size_px
    assert STYLE.types["colophon-section"].size_px > STYLE.types["colophon-label"].size_px
    assert STYLE.types["colophon-label"].caps
    assert STYLE.types["colophon-label"].tracking_px
    pages = _compose("a4").pages
    page = next(one for one in pages if one.section == "colophon")
    sizes = {primitive.size_px for primitive in page.primitives if primitive.lines}
    assert STYLE.types["colophon-lede"].size_px in sizes


def test_the_tombstone_is_not_a_page_number() -> None:
    """Decision 34: the mark closes the story; it says nothing about the folio."""
    assert END_MARK == "■"
    assert not any(character.isdigit() for character in END_MARK)
    page = next(
        page
        for page in reversed(_compose("a4").pages)
        if any(p.alt == END_MARK for p in page.primitives)
    )
    assert page.section == "more"
    mark = next(p for p in page.primitives if p.alt == END_MARK)
    assert mark.type == "rule", "the tombstone is drawn, not typeset"
    assert mark.w_px == mark.h_px == STYLE.tokens.cap_height_px


def test_the_tombstone_draws_the_page_s_accent() -> None:
    """ADR-0113 §2: the end mark is the page's one accent, not furniture grey.

    The plan states the tone (`accent`); the reader resolves it to the page's token, so a page
    whose article lends a colour closes in it and a house page closes in the house accent.
    """
    page = next(
        page
        for page in reversed(_compose("a4").pages)
        if any(p.alt == END_MARK for p in page.primitives)
    )
    mark = next(p for p in page.primitives if p.alt == END_MARK)
    assert mark.tone == "accent", "the tombstone reads the page's accent token"


def test_there_is_one_surface_for_the_colophon() -> None:
    """Decision 33 deletes More3's dev view and the href that pointed to it."""
    root = Path(__file__).parents[2]
    assert not (root / "frontend/src/lib/curated/review/ColophonView.svelte").exists()
    assert not (root / "frontend/src/routes/dev/curated/review/[edition]/colophon").exists()
    ts = (root / "frontend/src/lib/curated/page-plan.ts").read_text(encoding="utf-8")
    assert "href?:" not in ts


def test_the_critic_judges_the_colophon_as_the_last_page() -> None:
    """Decision 33: the last page is the colophon, and its stated foot field is lawful."""
    from app.curated.critic import check

    plan, by_id = _plan()
    composed = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
    last = composed.pages[-1]
    assert last.role == "colophon"
    rows = check(composed, plan, by_id, STYLE)
    assert not [row for row in rows if row.page == last.n], [
        (row.code, row.params) for row in rows if row.page == last.n
    ]


def test_the_mark_is_not_a_glyph_substitution() -> None:
    """The owner's ruling: a drawn rule box is a form, never a missing glyph."""
    plan = _compose("a4")
    assert not any(
        reason.code == "typeset.glyph_missing" and "U+25A0" in reason.params
        for reason in plan.findings
    ), plan.findings


def _record(plan, by_id, *, page_count: int = 9, printed: frozenset[str] | None = None):
    from app.curated.flow.colophon_facts import colophon_facts

    return colophon_facts(
        STYLE,
        plan,
        by_id,
        printed=printed or frozenset(by_id),
        page_count=page_count,
    )


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_every_facts_row_reaches_a_printed_page(
    monkeypatch: pytest.MonkeyPatch, frame_id: str
) -> None:
    """More5 eye review 1 + blind F-001: no row is cut or repeated across a page break.

    The record is made deliberately longer than a page. Each owner's line is unique, so
    a row lost at a page break is a row the reader never sees and this test names it; a
    row printed twice is the duplicate-sentence defect the reader caught on A4 p16-17.
    """
    from dataclasses import replace

    from app.curated.flow.furniture import colophon as furniture

    plan, by_id = _plan()
    record = _record(plan, by_id)
    repeat = 24
    long_record = replace(record, owners=record.owners * repeat, sources=record.sources * repeat)
    monkeypatch.setattr(furniture, "colophon_facts", lambda *a, **k: long_record)
    frame = FRAMES[frame_id]
    pages, _ = furniture.colophon_pages(
        STYLE,
        plan,
        by_id,
        frame,
        CUTS,
        findings=(),
        printed=frozenset(by_id),
        more_page=1,
        first=2,
    )
    assert len(pages) > 2, "the fixture must force a continuation, not prove a single page"
    printed_words = " ".join(_words(page) for page in pages)
    for _, did in long_record.owners:
        assert printed_words.count(did) == repeat, did
    for row in long_record.sources:
        assert printed_words.count(row.value) == repeat, row.value
    assert any("continued" in _words(page).lower() for page in pages[1:])


def test_the_more_figure_and_source_scope_read_one_truth() -> None:
    """Blind F-005/F-006: the colophon More count matches More, and source scope is honest."""
    from app.curated.contracts.editorial import LedgerNumber

    plan, by_id = _plan()
    numbers = dict(plan.ledger.numbers)
    sitting = int(plan.ledger.sitting.value)
    numbers["edition.rundown"] = LedgerNumber(
        key="edition.rundown", value=33, unit="items", sitting_minutes=sitting
    )
    numbers["more.items"] = LedgerNumber(
        key="more.items", value=131, unit="items", sitting_minutes=sitting, destination="More"
    )
    ledger = plan.ledger.model_copy(update={"numbers": numbers})
    record = _record(plan.model_copy(update={"ledger": ledger}), by_id)
    stat = next(one for one in record.stats if one.caption == STYLE.labels["colophon.stat.more"])
    assert stat.figure == "131", stat
    assert "item" in stat.caption.lower(), stat.caption
    assert "up front" in STYLE.labels["colophon.sources"].lower(), STYLE.labels["colophon.sources"]
    assert "front" in STYLE.labels["colophon.desks_sources"].lower(), STYLE.labels[
        "colophon.desks_sources"
    ]


@pytest.mark.parametrize(
    "value, expected",
    [(0.1, "under a minute"), (0.5, "½ min"), (30.75, "30¾ min")],
)
def test_a_printed_minute_never_loses_its_number(value: float, expected: str) -> None:
    """More5 eye review 2: the ledger owns the number, words own the short extent.

    Cover2 dependency: the cover's printed minutes come from the ledger key
    `edition.read` (priced by `editor.ledger.printed_extent`). This row reads that same
    key; it never recomputes words, and a value too short to print a glyph says so in
    words instead of leaving a bare `min` on the page.
    """
    plan, by_id = _plan()
    number = plan.ledger.numbers["edition.read"].model_copy(update={"value": value})
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, number.key: number}})
    record = _record(plan.model_copy(update={"ledger": ledger}), by_id)
    row = next(row for row in record.paper if row.label == STYLE.labels["colophon.reading_time"])
    assert row.value == expected


@pytest.mark.parametrize("marks, expected", [(0, "none"), (1, "one series"), (3, "3 series")])
def test_follow_count_uses_the_paper_words(marks: int, expected: str) -> None:
    """More5 eye review 3: `marks` is jargon; one owner in words.json says the count."""
    from app.curated.contracts.editorial import Favourites

    plan, by_id = _plan()
    favourites = Favourites(creator_ids=[f"creator-{n}" for n in range(marks)])
    inputs = plan.inputs.model_copy(update={"favourites": favourites})
    record = _record(plan.model_copy(update={"inputs": inputs}), by_id)
    row = next(row for row in record.settings if row.label == STYLE.labels["colophon.you_follow"])
    assert row.value == expected


def test_reason_names_are_printed_as_small_cap_labels() -> None:
    """More5 eye review 4: a code is a key, never the label a reader sees."""
    codes = {
        key.removeprefix("colophon.reason.").removesuffix(".one")
        for key in STYLE.labels
        if key.startswith("colophon.reason.")
    }
    names = {code: STYLE.labels[f"colophon.reason_name.{code}"] for code in codes}
    assert names and all(name.isupper() for name in names.values())
    pages = [page for page in _compose("phone").pages if page.section == "colophon"]
    printed = " ".join(_words(page) for page in pages)
    found = [
        " ".join(line.text for line in part.lines)
        for page in pages
        for part in page.primitives
        if part.group_id == "colophon:why" and part.lines
    ]
    assert not any(text.strip() in codes for text in found), found
    label_parts = [
        part
        for page in pages
        for part in page.primitives
        if part.group_id == "colophon:why" and part.caps and part.lines
    ]
    labels = [" ".join(line.text for line in part.lines) for part in label_parts]
    assert labels and set(labels) <= set(names.values()), labels
    assert all(len(part.lines) == 1 for part in label_parts), labels
    assert " marks" not in printed


def test_every_figure_the_last_page_prints_reads_the_ledger() -> None:
    """ADR-0088 amendment 10 §1: a printed figure is the ledger's figure, never a string.

    The critic counts what the page states (`number_unkeyed`, `minute_wordless`,
    `count_disagrees`), so every count and minute this page prints must come with its key
    in the edition's own ledger. This is what main's Truth3 count rules make a fault when
    a furniture page mints its own numbers.
    """
    composed = _compose("a4")
    ledger = composed.ledger
    assert ledger is not None
    page = next(one for one in composed.pages if one.section == "colophon")
    assert page.role == "colophon"
    loose = [
        " ".join(line.text for line in primitive.lines)
        for primitive in page.primitives
        if any(number.key not in ledger.numbers for number in primitive.numbers)
    ]
    assert not loose, loose
    reasons = [
        primitive
        for primitive in page.primitives
        if primitive.group_id == "colophon:why" and primitive.numbers
    ]
    assert reasons, "the page states its reason counts, and each must carry its key"
    for primitive in reasons:
        assert all(ledger.numbers[number.key].value == number.value for number in primitive.numbers)


def test_a_reason_one_story_carries_prints_no_plural_count() -> None:
    """A count of one says so in words: the critic refuses a plural noun after a 1."""
    plan, by_id = _plan()
    record = _record(plan, by_id)
    ones = [row for row in record.reasons if row.count == 1]
    assert ones, "the fixture must have a reason exactly one story carries"
    for row in ones:
        assert not any(character.isdigit() for character in row.sentence), row.sentence
        assert "one story" in row.sentence, row.sentence


def test_the_colophon_states_each_page_s_ink_and_the_numbers_it_can_read() -> None:
    """D138: the making-of states every ink in page order, and figures from the ledger.

    A page that took its article's colour prints a swatch's row (`p7 · blue — the article's
    own pictures`); a page that kept the house ink makes no claim. The numbers read the plan
    and the ledger, so the page cannot price the words a second time.
    """
    from app.curated.contracts.common import Reason
    from app.curated.flow.colophon_facts import ColophonInk, colophon_facts

    plan, by_id = _plan()
    accent = Reason(
        kind="accent",
        code="accent.from_picture",
        params={"hue": 264.0, "source_hex": "#2f6db3"},
    )
    record = colophon_facts(
        STYLE,
        plan,
        by_id,
        accents=[(7, accent)],
        inks=[
            ColophonInk(page_n=1, ink="#1b221f"),
            ColophonInk(page_n=7, ink="#2f6db3", word="blue", why="the article's own pictures"),
        ],
        printed=frozenset({"a1"}),
        page_count=8,
    )

    rows = [(row.label, row.value) for row in record.accents]
    assert rows == [("p7", "blue — the article's own pictures")], rows
    assert [one.page_n for one in record.inks] == [1, 7], record.inks
    figures = [stat.figure for stat in record.stats]
    assert figures[0] == "8", figures
    assert all(stat.caption for stat in record.stats), "a figure without words is a riddle"


def test_the_first_colophon_page_opens_with_the_head_then_its_two_charts() -> None:
    """The reader's order is the reference's: the page's name, each chart, its one sentence.

    D138 read at 100 % on 1 December: a chart without its sentence beside it, or a page whose
    own name comes after two exhibits, is a page a general reader has to decode. The strip is
    one picture at the content's own width, the chart sits under it, and each is followed by
    the sentence that reads it.
    """
    plan = _compose("a4")
    frame = FRAMES["a4"]
    first = next(page for page in plan.pages if page.section == "colophon")
    pictures = [
        primitive
        for primitive in first.primitives
        if primitive.type == "picture" and str(primitive.src or "").startswith("data:image/svg")
    ]
    assert len(pictures) == 2, "the inks and the desk chart: two pictures, never a segment each"
    bar, chart = pictures
    assert bar.x_px >= frame.margin_left_px and bar.w_px == frame.content_px
    assert chart.y_px > bar.y_px, "the chart sits under the strip, never through it"
    assert "Pages by desk" in str(chart.alt), chart.alt
    title = min(
        (primitive for primitive in first.primitives if primitive.lines),
        key=lambda one: one.y_px,
    )
    assert "made" in " ".join(line.text for line in title.lines)
    assert title.y_px < bar.y_px, "the page says its own name before it shows its exhibits"
    for group, top in (("colophon:inks", bar), ("colophon:desks", chart)):
        sentence = [
            primitive
            for primitive in first.primitives
            if primitive.group_id == group and primitive.lines and primitive.y_px > top.y_px
        ]
        assert sentence, f"the {group} chart states the one sentence that reads it"
        assert sentence[0].y_px - (top.y_px + top.h_px) <= 24, "its sentence sits beside it"


def test_the_colophon_desk_count_is_the_contents_edition_desks_number() -> None:
    """F-006: one edition.desks figure, whether the plan lists quiet desks or not."""
    from app.curated.contracts.editorial import LedgerNumber
    from app.curated.flow.colophon_facts import colophon_facts

    plan, by_id = _plan()
    numbers = dict(plan.ledger.numbers)
    numbers["edition.desks"] = LedgerNumber(
        key="edition.desks", value=2, unit="items", sitting_minutes=int(plan.ledger.sitting.value)
    )
    plan = plan.model_copy(update={"ledger": plan.ledger.model_copy(update={"numbers": numbers})})
    record = colophon_facts(STYLE, plan, by_id, printed=frozenset(by_id), page_count=3)
    row = next(one for one in record.paper if one.label == STYLE.labels["colophon.desks_sources"])
    assert row.value.startswith("2 · "), (row.value, len(plan.desks))
    assert any(number.key == "edition.desks" for number in row.numbers)


def test_two_reasons_on_one_page_print_one_page_label() -> None:
    """The colour ledger names each page once and keeps every clause in order (K1)."""
    from app.curated.contracts.common import Reason
    from app.curated.flow.colophon_facts import _accents

    rows = _accents(
        STYLE,
        [
            (
                15,
                Reason(kind="layout", code="room.tier", params={"tier": "quiet", "lead_weight": 2}),
            ),
            (15, Reason(kind="layout", code="room.ground.no_picture", params={})),
        ],
    )
    assert [row.label for row in rows] == ["p15", ""]
    assert [row.value for row in rows] == [
        "a quiet night: the lead story's breadth is 2",
        "no photograph tonight: the topic's word is the ground",
    ]
