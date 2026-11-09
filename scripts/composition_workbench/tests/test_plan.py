"""Intent, composition, ledger: the seams that make the generator tunable and honest.

These tests protect four claims:

- the intent is format-free and the composition is not;
- a smaller sheet makes more pages, never fewer blocks;
- reasons describe gestures that were drawn, and contents lists every story;
- every block of every story prints exactly once, in order.
"""

from __future__ import annotations

import json
import re
import tempfile
from itertools import pairwise
from pathlib import Path

import pytest
from composition_workbench import plan as plan_mod
from composition_workbench.model import Item
from composition_workbench.plan import (
    FORMATS,
    MOVES,
    blocks_of,
    caps_for,
    compose,
    fit,
    intent_for,
    ledger_for,
    profile,
    quiet_items,
    render,
    resolve,
)

S3 = "https://substack-post-media.s3.amazonaws.com/public/images/"


def image(name: str, *, caption: str = "", alt: str = "") -> dict:
    return {"kind": "image", "url": f"{S3}{name}.jpg", "caption": caption, "alt": alt}


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def item(item_id: str = "a", *, pictures: int = 2, blocks: int = 8) -> Item:
    body = [image(f"{item_id}{n}") for n in range(pictures)]
    body += [paragraph(f"{item_id} paragraph {n} " * 12) for n in range(blocks)]
    return Item(id=item_id, title=f"Story {item_id}", source="test", body=tuple(body))


@pytest.fixture(autouse=True)
def aspects(monkeypatch: pytest.MonkeyPatch) -> None:
    aspects_map: dict[str, float] = {}
    monkeypatch.setattr(plan_mod, "ASPECTS", aspects_map)
    for letter in "abcde":
        for n in range(20):
            aspects_map[f"{S3}{letter}{n}.jpg"] = 1.5


def _markup(html: str) -> str:
    """Only the body: the CSS names the same classes and would fool a string search."""
    return html.split("</style>", 1)[1]


def _sheet(html: str, folio: str) -> str:
    body = _markup(html).split('<figure class="sheetframe">')
    for chunk in body:
        if chunk.startswith(f'<div class="sheet" data-page="{folio}"'):
            return chunk
    raise AssertionError(f"sheet {folio} not found")


def _edition(items: list[Item], fmt=FORMATS["a4"], caps: dict[str, int] | None = None):
    return resolve(intent_for(items, "test"), {i.id: i for i in items}, fmt, caps or caps_for(fmt))


# ------------------------------------------------------- intent and composition

def test_the_intent_carries_no_pixels_and_no_ranges() -> None:
    intent = intent_for([item("a"), item("b")], "test")
    blob = json.dumps(intent.reasons)
    assert "px" not in blob
    assert "start" not in blob
    assert intent.voice == "spread"


def test_one_intent_composes_at_every_format() -> None:
    items = [item("a"), item("b"), item("c")]
    intent = intent_for(items, "test")
    for fmt in FORMATS.values():
        edition = resolve(intent, {i.id: i for i in items}, fmt, caps_for(fmt))
        html = render(edition, {i.id: i for i in items}, fmt)
        assert f"width:{fmt.width}px" in html
        assert edition.ledger.complete
        assert edition.intent is intent  # the intent is shared, the pages are not


def test_a_smaller_sheet_makes_more_pages_and_never_fewer_blocks() -> None:
    items = [item("a", blocks=20)]
    intent = intent_for(items, "test")
    store = {i.id: i for i in items}
    a4 = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    phone = resolve(intent, store, FORMATS["phone"], caps_for(FORMATS["phone"]))
    assert len(phone.pages) > len(a4.pages)
    assert len(blocks_of(items[0])) == 20
    assert a4.ledger.stories[0]["blocks_printed"] == 20
    assert phone.ledger.stories[0]["blocks_printed"] == 20
    opening = {p.role: len(p.printed) for p in phone.pages if p.role != "contents"}
    assert opening["opening"] < caps_for(FORMATS["a4"])["opening"]


def test_a_format_derives_its_own_type_and_columns() -> None:
    phone, a4 = FORMATS["phone"], FORMATS["a4"]
    assert phone.columns == 1
    assert a4.columns >= 2
    assert phone.display_pt < a4.display_pt
    assert phone.measure < a4.measure


def test_composition_is_deterministic() -> None:
    items = [item("a"), item("b"), item("c")]
    first = _edition(items)
    second = _edition(items)
    assert [(p.folio, p.item_id, p.printed) for p in first.pages] == [
        (p.folio, p.item_id, p.printed) for p in second.pages
    ]


# ------------------------------------------------------------------ material

def test_moves_are_admitted_only_when_the_material_supports_them() -> None:
    quiet = quiet_items()["quiet"]
    prof = profile(quiet)
    assert not MOVES["plate"].fits(prof)
    assert not MOVES["strip"].fits(prof)
    assert MOVES["columns"].fits(prof)
    html = _markup(render(_edition([quiet]), {"quiet": quiet}, FORMATS["a4"]))
    assert "pl-plate" not in html
    assert "pl-strip" not in html


def test_a_page_prints_one_item_and_never_borrows_another() -> None:
    items = {i.id: i for i in [item("a"), item("b"), item("c")]}
    edition = _edition(list(items.values()))
    html = render(edition, items, FORMATS["a4"])
    for page in edition.pages:
        if page.item_id is None:
            continue
        sheet = _sheet(html, page.folio)
        assert items[page.item_id].title in sheet
        for other in items.values():
            if other.id != page.item_id:
                assert other.title not in sheet


def test_list_blocks_print_and_are_counted() -> None:
    body = (
        paragraph("Lead paragraph " * 20),
        {"kind": "list", "items": ["One thing", "Two things"]},
        paragraph("Closing paragraph " * 20),
    )
    story = Item(id="d", title="Digest", source="test", body=body)
    assert len(blocks_of(story)) == 3
    edition = _edition([story])
    html = render(edition, {"d": story}, FORMATS["a4"])
    assert "<li>One thing</li>" in html
    assert edition.ledger.stories[0]["blocks_printed"] == 3


# --------------------------------------------------------------------- notes

def test_the_note_follows_the_blocks_that_printed() -> None:
    items = {"a": item("a", blocks=8)}
    edition = _edition(list(items.values()))
    html = render(edition, items, FORMATS["a4"])
    for page in edition.pages:
        if page.item_id is None:
            continue
        sheet = _sheet(html, page.folio)
        printed = len(re.findall(r"<p>", sheet))
        assert printed == len(page.printed)
        if page.note.startswith("End"):
            assert "complete story" in page.note
            assert len(page.printed) == 8
            continue
        match = re.search(r"Excerpt · blocks (\d+)(?:-(\d+))?", page.note)
        assert match is not None
        low = int(match.group(1))
        high = int(match.group(2) or low)
        assert (low, high) == (page.printed[0] + 1, page.printed[-1] + 1)
        assert high - low + 1 == printed


def test_a_one_block_story_prints_its_block_and_says_so() -> None:
    story = Item(id="s", title="Short", source="test", body=(paragraph("Only line " * 30),))
    items = {"s": story}
    edition = _edition([story])
    page = next(p for p in edition.pages if p.item_id == "s")
    assert page.printed == [0]
    assert "complete story" in page.note
    assert "<p>" in _sheet(render(edition, items, FORMATS["a4"]), page.folio)


# -------------------------------------------------------------------- ledger

def test_every_block_prints_once_and_in_order() -> None:
    items = [item("a", blocks=6), item("b", blocks=5), item("c", pictures=0, blocks=4)]
    edition = _edition(items)
    ledger = edition.ledger
    assert ledger.complete, ledger
    for story in ledger.stories:
        assert story["blocks_printed"] == story["blocks_total"]
        assert story["printed_order"]
        assert story["first_block"] == 1
        assert story["last_block"] == story["blocks_total"]


def test_continuation_starts_where_the_opening_stopped() -> None:
    items = [item("a", blocks=12)]
    edition = _edition(items, FORMATS["phone"])
    pages = [p for p in edition.pages if p.item_id == "a"]
    assert len(pages) > 1
    for previous, following in pairwise(pages):
        assert following.start == previous.start + len(previous.printed)


def test_the_ledger_reports_pictures_that_did_not_print() -> None:
    items = [item("a", pictures=5, blocks=3)]
    edition = _edition(items)
    story = next(s for s in edition.ledger.stories if s["item"] == "a")
    assert story["pictures_total"] == 5
    assert story["pictures_printed"] >= 1
    assert len(story["pictures_unprinted"]) == 5 - story["pictures_printed"]
    assert story["pictures_unprinted"][0]["code"] == "prints-where-it-earns-the-page"


def test_the_ledger_refuses_a_composition_that_lost_a_block() -> None:
    items = {"a": item("a", blocks=4)}
    edition = _edition(list(items.values()))
    page = next(p for p in edition.pages if p.item_id == "a")
    page.printed = page.printed[:-1]
    report = ledger_for(edition, items)
    assert report.complete is False
    assert report.missing_blocks


# ------------------------------------------------------------------- contents

def test_contents_lists_every_story_and_paginates() -> None:
    items = [item(letter, blocks=3) for letter in "abcde"]
    fmt = FORMATS["a4"]
    caps = {**caps_for(fmt), "contents": 2}
    intent = intent_for(items, "test")
    edition = compose(intent, {i.id: i for i in items}, fmt, caps)
    contents = [p for p in edition.pages if p.page == "contents"]
    assert len(contents) == 3
    html = render(edition, {i.id: i for i in items}, fmt)
    for story in items:
        assert story.title in html
    assert "stories 5 to 5 of 5" in html


def test_contents_points_at_the_page_a_story_starts_on() -> None:
    items = [item("a", blocks=3), item("b", blocks=3)]
    edition = _edition(items)
    starts = {p.item_id: p.folio for p in edition.pages if p.item_id}
    html = _markup(render(edition, {i.id: i for i in items}, FORMATS["a4"]))
    for folio in starts.values():
        assert f"p. {folio}" in html


# -------------------------------------------------------------------- reasons

def test_the_strip_goes_to_the_story_with_the_most_pictures() -> None:
    items = [item("a", pictures=2), item("b", pictures=7), item("c", pictures=3)]
    intent = intent_for(items, "test")
    assert intent.strip == "b"
    reason = next(r for r in intent.reasons if r["code"] == "strip-on-most-pictured")
    assert reason["params"]["pictures"] == 7
    assert reason["params"]["runner_up"] == 3


def test_a_reason_exists_only_where_the_gesture_was_drawn() -> None:
    quiet = quiet_items()["quiet"]
    edition = _edition([quiet])
    for page in edition.pages:
        if page.page != "contents":
            continue
        assert page.reasons[0]["code"] == "contents-lists-every-story"
    for page in edition.pages:
        if page.item_id is None:
            continue
        drawn = {move.kind for move in page.moves} - {"runner", "display"}
        for reason in page.reasons:
            if reason["params"].get("pictures") is not None:
                assert "plate" in drawn or "strip" in drawn


def test_a_skipped_move_leaves_no_reason() -> None:
    quiet = quiet_items()["quiet"]
    edition = _edition([quiet])
    html = _markup(render(edition, {"quiet": quiet}, FORMATS["a4"]))
    assert "pl-share" not in html
    for page in edition.pages:
        codes = {reason.get("code") for reason in page.reasons}
        assert "plate-one-picture" not in codes
        assert "strip-two-pictures" not in codes


# ----------------------------------------------------------------------- fit

def test_the_fit_loop_moves_text_forward_instead_of_dropping_it() -> None:
    # No picture: the only lever on this page is the text, so the carry is unambiguous.
    items = {"a": item("a", pictures=0, blocks=10)}
    intent = intent_for(list(items.values()), "test")
    fmt = FORMATS["a4"]

    def measure(_path: Path) -> list[dict]:
        return [{"page": "2", "belowBoundary": 4}]

    edition, report = fit(
        intent, items, fmt, out_html=Path(tempfile.mkdtemp()) / "plan-fit.html",
        measure=measure, rounds=4,
    )
    pages = [p for p in edition.pages if p.item_id == "a"]
    opening = next(p for p in pages if p.role == "opening")
    # The page lost text to the next page, not to the void.
    assert len(opening.printed) < 4
    assert sum(len(p.printed) for p in pages) == 10
    assert edition.ledger.complete
    for previous, following in pairwise(pages):
        assert following.start == previous.start + len(previous.printed)
    assert report[0]["belowBoundary"] == 4


def test_fit_reports_a_page_it_cannot_fix() -> None:
    items = {"a": item("a", blocks=8)}
    intent = intent_for(list(items.values()), "test")

    def measure(_path: Path) -> list[dict]:
        return [{"page": "2", "belowBoundary": 9}]

    edition, report = fit(
        intent,
        items,
        FORMATS["a4"],
        out_html=Path(tempfile.mkdtemp()) / "plan-fit-bad.html",
        measure=measure,
        rounds=3,
    )
    assert report[0]["belowBoundary"] == 9
    assert edition.ledger.complete
    assert min(p.role for p in edition.pages) in {"contents", "opening", "continuation"}


def test_a_clean_fit_is_the_render_that_was_measured() -> None:
    items = {"a": item("a", blocks=6)}
    intent = intent_for(list(items.values()), "test")
    out = Path(tempfile.mkdtemp()) / "plan-final.html"
    seen: list[str] = []

    def measure(path: Path) -> list[dict]:
        seen.append(path.read_text())
        return [{"page": "1", "belowBoundary": 0}]

    edition, _report = fit(intent, items, FORMATS["a4"], out_html=out, measure=measure)
    assert len(seen) == 1
    assert seen[0] == out.read_text()
    assert str(len(edition.pages)) in seen[0]


def test_measure_flags_are_all_gated() -> None:
    assert plan_mod._over({"overlapsFoot": 2})
    assert plan_mod._over({"picturesUnloaded": 1})
    assert not plan_mod._over({"overlapsFoot": 0, "picturesUnloaded": 0})
