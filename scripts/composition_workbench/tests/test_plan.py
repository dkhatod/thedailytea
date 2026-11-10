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
from composition_workbench import plan_moves as moves_mod
from composition_workbench.model import Item
from composition_workbench.plan import (
    edition_hash,
    edition_json,
    measurement_status,
    quiet_items,
    story_digest,
)
from composition_workbench.plan_compose import (
    compose,
    intent_for,
    ledger_for,
    resolve,
)
from composition_workbench.plan_fit import _over, fit
from composition_workbench.plan_format import FORMATS, caps_for
from composition_workbench.plan_gallery import ledger_table
from composition_workbench.plan_moves import (
    FIELD_LIMIT,
    MOVES,
    blocks_of,
    profile,
)
from composition_workbench.plan_render import Ledger, render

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
    monkeypatch.setattr(moves_mod, "ASPECTS", aspects_map)
    for letter in "abcde":
        for n in range(20):
            aspects_map[f"{S3}{letter}{n}.jpg"] = 1.5


def _sheet_count(path: Path) -> int:
    """A measurement must answer for every sheet in the file, so stubs read the file."""
    return len(re.findall(r'class="sheet" data-page=', path.read_text()))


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
    omitted = story["pictures_unprinted"][0]
    assert omitted["code"] == "beyond-the-picture-budget"
    # The reason says what was omitted, what the page carried, and what would print it.
    assert omitted["params"]["picture"] == omitted["picture"]
    assert omitted["params"]["item"] == "a"
    assert omitted["params"]["budget"] >= 1
    assert omitted["params"]["gesture"] in {"plate", "strip"}
    assert omitted["params"]["printed"] == story["pictures"]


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

    def measure(path: Path) -> list[dict]:
        sheets = _sheet_count(path)
        return [{"page": str(n + 1), "belowBoundary": 4} for n in range(sheets)]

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

    def measure(path: Path) -> list[dict]:
        sheets = _sheet_count(path)
        return [{"page": str(n + 1), "belowBoundary": 9} for n in range(sheets)]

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
        sheets = _sheet_count(path)
        return [{"page": str(n + 1), "belowBoundary": 0} for n in range(sheets)]

    edition, _report = fit(intent, items, FORMATS["a4"], out_html=out, measure=measure)
    assert len(seen) == 1
    assert seen[0] == out.read_text()
    assert str(len(edition.pages)) in seen[0]


def test_measure_flags_are_all_gated() -> None:
    assert _over({"overlapsFoot": 2})
    assert _over({"picturesUnloaded": 1})
    assert not _over({"overlapsFoot": 0, "picturesUnloaded": 0})


# ------------------------------------------- regressions from the review


def test_the_colour_field_prints_a_whole_block_or_nothing() -> None:
    """A field that quotes a fragment records a block it did not print. It must not."""
    long_one = paragraph("A very long opening block. " * 60)  # well past FIELD_LIMIT
    short = "A short paragraph that fits the field whole."
    body = (long_one, paragraph("Second long block. " * 40), paragraph(short),
            paragraph("Tail block. " * 30), paragraph("Another tail. " * 30))
    story = Item(id="f", title="Field", source="test", body=body)
    assert len(str(long_one["text"])) > FIELD_LIMIT
    intent = intent_for([story], "test")
    intent.turn = "f"
    edition = resolve(intent, {"f": story}, FORMATS["a4"], caps_for(FORMATS["a4"]))
    html = render(edition, {"f": story}, FORMATS["a4"])
    turn = re.search(r'<div class="pl-turn"><blockquote>(.*?)</blockquote>', html, re.S)
    assert turn is not None, "the field should fire on the short block"
    printed_block = turn.group(1)
    assert "…" not in printed_block
    assert printed_block == short  # whole block, character for character
    assert edition.ledger.complete
    assert len(re.findall(re.escape(short), html)) == 1  # printed once, not twice


def test_the_colour_field_does_not_fire_when_no_block_fits_it_whole() -> None:
    body = tuple(paragraph("A very long block. " * 60) for _ in range(6))
    story = Item(id="g", title="No field", source="test", body=body)
    intent = intent_for([story], "test")
    intent.turn = "g"
    edition = resolve(intent, {"g": story}, FORMATS["a4"], caps_for(FORMATS["a4"]))
    html = _markup(render(edition, {"g": story}, FORMATS["a4"]))
    assert "pl-turn" not in html
    assert edition.ledger.complete


def test_the_ledger_rejects_an_out_of_order_edition() -> None:
    items = {"a": item("a", pictures=0, blocks=6)}
    intent = intent_for(list(items.values()), "test")
    edition = resolve(intent, items, FORMATS["a4"], caps_for(FORMATS["a4"]))
    pages = [p for p in edition.pages if p.item_id == "a"]
    assert len(pages) > 1
    pages[0].printed, pages[1].printed = pages[1].printed, pages[0].printed
    report = ledger_for(edition, items)
    assert report.complete is False
    assert report.stories[0]["printed_order"] is False


def test_an_emitted_order_is_recorded_not_sorted() -> None:
    """The render pass must not tidy the evidence a ledger needs."""
    body = (paragraph("one " * 30), paragraph("two " * 30))
    story = Item(id="o", title="Order", source="test", body=body)
    edition = resolve(intent_for([story], "test"), {"o": story}, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    page = next(p for p in edition.pages if p.item_id == "o")
    assert page.printed == sorted(page.printed)
    assert page.printed[0] == page.start


def test_two_source_pictures_with_one_url_are_two_occurrences() -> None:
    shared = image("shared")
    body = (shared, dict(shared), paragraph("Body " * 80))
    story = Item(id="i", title="Twins", source="test", body=body)
    edition = resolve(intent_for([story], "test"), {"i": story}, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    ledger = edition.ledger
    assert ledger.complete  # text is complete; pictures are reported, not claimed
    printed = ledger.stories[0]["pictures_printed"]
    assert printed <= 1, "one rendered <img> cannot prove two source occurrences printed"
    assert ledger.stories[0]["pictures_total"] == 2
    assert len(ledger.stories[0]["pictures_unprinted"]) == 2 - printed


def test_the_report_measures_the_edition_that_is_returned_at_the_round_limit() -> None:
    items = {"a": item("a", pictures=0, blocks=8)}
    intent = intent_for(list(items.values()), "test")
    out = Path(tempfile.mkdtemp()) / "plan-limit.html"
    seen: list[str] = []

    def measure(path: Path) -> list[dict]:
        seen.append(path.read_text())
        sheets = _sheet_count(path)
        return [{"page": str(n + 1), "belowBoundary": 3} for n in range(sheets)]

    edition, report = fit(
        intent, items, FORMATS["a4"], out_html=out, measure=measure, rounds=1
    )
    assert seen, "the edge needs at least one measurement"
    assert seen[-1] == out.read_text()
    assert report[0]["belowBoundary"] == 3
    assert edition.pages  # the composition is still complete, only unresolved


def test_provenance_is_stable_and_material_sensitive() -> None:
    items = {"a": item("a", blocks=4)}
    intent = intent_for(list(items.values()), "test")
    first = resolve(intent, items, FORMATS["a4"], caps_for(FORMATS["a4"]))
    second = resolve(intent, items, FORMATS["a4"], caps_for(FORMATS["a4"]))
    assert edition_hash(first, items) == edition_hash(second, items)
    assert edition_hash(first, items, FORMATS["a4"]) == edition_hash(second, items)
    changed = dict(items)
    changed["a"] = Item(
        id="a",
        title=items["a"].title,
        source="test",
        body=(*items["a"].body, paragraph("an extra block")),
    )
    assert story_digest(changed["a"]) != story_digest(items["a"])
    assert edition_hash(first, changed) != edition_hash(first, items)


# ------------------------------------- provenance, intent truth, gallery, status


def test_the_hash_covers_moves_and_their_parameters() -> None:
    """A display scale changes the page, so it must change the hash."""
    items = {"a": item("a", blocks=4)}
    intent = intent_for(list(items.values()), "test")
    edition = resolve(intent, items, FORMATS["a4"], caps_for(FORMATS["a4"]))
    before = edition_hash(edition, items)
    page = next(p for p in edition.pages if p.item_id == "a")
    display = next(m for m in page.moves if m.kind == "display")
    display.params["scale"] = 0.5
    assert edition_hash(edition, items) != before


def test_the_hash_covers_the_format_geometry() -> None:
    items = {"a": item("a", blocks=4)}
    intent = intent_for(list(items.values()), "test")
    edition = resolve(intent, items, FORMATS["a4"], caps_for(FORMATS["a4"]))
    other = dict(FORMATS["a4"].__dict__)
    other["margin"] = FORMATS["a4"].margin + 4
    from composition_workbench.plan_format import Format

    assert edition_hash(edition, items, Format(**other)) != edition_hash(edition, items)


def test_the_intent_does_not_promise_a_field_it_cannot_place() -> None:
    long_story = Item(
        id="l",
        title="Long",
        source="test",
        body=tuple(paragraph("A very long block. " * 60) for _ in range(5)),
    )
    other = Item(
        id="m",
        title="Also long",
        source="test",
        body=tuple(paragraph("Another very long block. " * 60) for _ in range(5)),
    )
    intent = intent_for([long_story, other], "test")
    assert intent.turn is None
    assert "turn-on-longest-read" not in {r["code"] for r in intent.reasons}
    store = {story.id: story for story in (long_story, other)}
    edition = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    assert edition.intent.placed["turn"] is False
    assert not any(m.kind == "turn" for p in edition.pages for m in p.moves)


def test_a_placed_gesture_is_recorded_as_placed() -> None:
    lead = Item(id="k", title="Lead", source="test",
                body=tuple(paragraph("Lead prose. " * 50) for _ in range(4)))
    body = (
        paragraph("A long opening block. " * 40),
        paragraph("A short block that the field can carry whole."),
        paragraph("More prose. " * 40),
        paragraph("Tail. " * 40),
    )
    story = Item(id="p", title="Placed", source="test", body=body)
    store = {"k": lead, "p": story}
    intent = intent_for(list(store.values()), "test")
    assert intent.turn == "p"
    edition = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    assert edition.intent.placed["turn"] is True


def test_the_gallery_refuses_a_folio_the_edition_does_not_have() -> None:
    items = {"a": item("a", blocks=3)}
    edition = resolve(intent_for(list(items.values()), "test"), items, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    artifact = edition_json(edition, items, [], html="<html></html>")
    ledger_table({"A4": artifact})  # a real artifact passes
    broken = json.loads(json.dumps(artifact))
    broken["ledger"]["stories"][0]["folios"] = ["99"]
    with pytest.raises(ValueError, match="folio 99"):
        ledger_table({"A4": broken})


def test_the_gallery_ranges_match_the_artifacts() -> None:
    items = {"a": item("a", blocks=3)}
    edition = resolve(intent_for(list(items.values()), "test"), items, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    artifact = edition_json(edition, items, [], html="<html></html>")
    table = ledger_table({"A4": artifact})
    folios = artifact["ledger"]["stories"][0]["folios"]
    en_dash = "\u2013"
    assert f"{folios[0]}{en_dash}{folios[-1]} ({len(folios)})" in table


def test_measurement_has_four_states() -> None:
    ledger = Ledger(
        stories=[], missing_blocks=[], duplicate_blocks=[], duplicate_pictures=[]
    )
    assert measurement_status([], ledger) == "unmeasured"
    assert measurement_status([{"page": "1", "belowBoundary": 0}], ledger) == "clean"
    assert (
        measurement_status([{"page": "1", "belowBoundary": 2}], ledger)
        == "unresolved"
    )
    lossy = Ledger(
        stories=[
            {
                "item": "a",
                "pictures_total": 20,
                "pictures_printed": 6,
                "pictures_unprinted": [{"picture": n} for n in range(7, 21)],
            }
        ],
        missing_blocks=[],
        duplicate_blocks=[],
        duplicate_pictures=[],
    )
    # A fit that passed on a paper that withheld 14 pictures is not clean.
    assert measurement_status([{"page": "1", "belowBoundary": 0}], lossy) == "lossy"
    items = {"a": item("a", blocks=3)}
    edition = resolve(intent_for(list(items.values()), "test"), items, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    artifact = edition_json(edition, items, [], html="<html></html>")
    assert artifact["measured"] is None
    assert artifact["status"] == "unmeasured"


def test_the_measured_digest_is_the_rendered_file() -> None:
    import hashlib

    items = {"a": item("a", blocks=3)}
    edition = resolve(intent_for(list(items.values()), "test"), items, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    html = render(edition, items, FORMATS["a4"])
    artifact = edition_json(edition, items, [{"page": "1", "belowBoundary": 0}], html=html)
    assert artifact["provenance"]["measured_digest"] == hashlib.sha256(
        html.encode()
    ).hexdigest()[:32]


def test_measurement_must_report_the_exact_folios() -> None:
    items = {"a": item("a", pictures=0, blocks=6)}
    intent = intent_for(list(items.values()), "test")
    out = Path(tempfile.mkdtemp()) / "plan-folios.html"

    def bogus(_path: Path) -> list[dict]:
        sheets = len(re.findall(r'class="sheet" data-page=', _path.read_text()))
        return [{"page": "1", "belowBoundary": 0} for _ in range(sheets)]

    with pytest.raises(RuntimeError, match="folios do not match"):
        fit(intent, items, FORMATS["a4"], out_html=out, measure=bogus, rounds=1)


def test_contents_placement_is_a_position_not_a_boolean() -> None:
    items = [item("a", blocks=3), item("b", blocks=3)]
    intent = intent_for(items, "test")
    store = {i.id: i for i in items}
    front = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]), contents="front")
    back = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]), contents="back")
    none = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]), contents="none")
    assert front.pages[0].page == "contents"
    assert back.pages[-1].page == "contents"
    assert all(p.page != "contents" for p in none.pages)
    assert len(none.pages) == len(front.pages) - 1
    for edition in (front, back, none):
        assert edition.ledger.complete
        for index, page in enumerate(edition.pages, start=1):
            assert page.folio == str(index)


# ------------------------------------------------------- recipe: the settings


def test_a_preset_writes_an_intent_the_composer_reads() -> None:
    from composition_workbench.plan_recipe import preset

    items = [item(letter, blocks=4) for letter in "abcde"]
    intent, reasons = preset("digest").build(items, "test")
    assert intent.sections == ["lead", "briefs", "features"]
    assert intent.briefs == 6
    # Five stories, six briefs asked: the material cannot meet the budget, and says so.
    assert [reason["code"] for reason in reasons] == ["briefs-underfilled"]
    edition = resolve(intent, {i.id: i for i in items}, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    briefs = [p for p in edition.pages if p.page == "briefs"]
    assert len(briefs) == 1
    assert edition.ledger.complete


def test_a_brief_points_at_the_page_the_story_starts_on() -> None:
    from composition_workbench.plan_recipe import preset

    items = [item(letter, blocks=4) for letter in "abcde"]
    store = {i.id: i for i in items}
    intent, _reasons = preset("digest").build(items, "test")
    edition = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    briefs = next(p for p in edition.pages if p.page == "briefs")
    starts = {p.item_id: p.folio for p in reversed(edition.pages) if p.item_id}
    for row in briefs.moves[0].params["rows"]:
        assert row["folio"] == starts[row["item"]]
    assert briefs.printed == []  # a pointer prints no story block


def test_a_budget_the_material_cannot_meet_is_a_reason() -> None:
    from composition_workbench.plan_recipe import Recipe

    items = [item(letter, blocks=4) for letter in "abc"]
    _intent, reasons = Recipe(lead_stories=1, briefs=9).build(items, "test")
    codes = {reason["code"] for reason in reasons}
    assert "briefs-underfilled" in codes
    code = next(r for r in reasons if r["code"] == "briefs-underfilled")
    assert code["params"] == {"asked": 9, "got": 2}


def test_the_picture_knob_changes_the_page_not_the_ledger() -> None:
    from composition_workbench.plan_recipe import Recipe

    items = [item("a", pictures=3, blocks=4), item("b", pictures=3, blocks=4)]
    store = {i.id: i for i in items}
    off = Recipe(pictures="none").build(items, "test")[0]
    edition = resolve(off, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    html = _markup(render(edition, store, FORMATS["a4"]))
    assert "<img" not in html
    assert edition.ledger.complete
    assert edition.intent.pictures == "none"


def test_the_lead_budget_decides_how_many_stories_open() -> None:
    from composition_workbench.plan_recipe import Recipe

    items = [item(letter, blocks=4) for letter in "abcd"]
    store = {i.id: i for i in items}
    intent, _reasons = Recipe(lead_stories=2).build(items, "test")
    edition = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    opening = [p for p in edition.pages if p.role == "opening"]
    assert len(opening) == len(items)  # every story has a first page
    leads = [p for p in edition.pages if p.role == "opening"
             and any(m.kind == "display" and m.params["scale"] == 1.0 for m in p.moves)]
    assert len(leads) == 2


def test_a_recipe_refuses_choices_the_paper_cannot_express() -> None:
    from composition_workbench.plan_recipe import Recipe

    with pytest.raises(ValueError, match="pictures"):
        Recipe(pictures="sometimes").validate()
    with pytest.raises(ValueError, match="lead"):
        Recipe(lead_stories=0).validate()
    with pytest.raises(ValueError, match="briefs"):
        Recipe(briefs=-1).validate()
    with pytest.raises(ValueError, match="order"):
        Recipe(order=("lead", "sports")).validate()


# ------------------------------------------ reference items: an index, not 266 pages


def reference_item(item_id: str = "dir") -> Item:
    body: list[dict] = []
    for section in range(10):
        body.append({"kind": "heading", "text": f"Section {section}"})
        for entry in range(4):
            body.append(paragraph(f"Entry {section}-{entry}: city, place, time. " * 4))
    return Item(id=item_id, title="A directory", source="test", body=tuple(body))


def test_a_directory_is_a_reference_by_shape_not_by_size() -> None:
    from composition_workbench.plan_moves import is_reference

    directory = reference_item()
    essay = Item(
        id="e",
        title="A long essay",
        source="test",
        body=tuple(paragraph("Prose. " * 60) for _ in range(30)),
    )
    small = Item(
        id="s",
        title="A short story",
        source="test",
        body=(paragraph("One. " * 30), paragraph("Two. " * 30)),
    )
    assert is_reference(directory)
    assert not is_reference(essay)  # long, but it is read in order
    assert not is_reference(small)


def test_a_reference_prints_one_index_page_and_accounts_for_the_rest() -> None:
    items = [item("a", blocks=3), reference_item()]
    store = {i.id: i for i in items}
    edition = resolve(intent_for(items, "test"), store, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    references = [p for p in edition.pages if p.page == "reference"]
    assert len(references) == 1
    story = next(s for s in edition.ledger.stories if s["item"] == "dir")
    assert story["kind"] == "reference"
    assert story["blocks_printed"] > 0
    assert story["blocks_summarised"] == story["blocks_total"] - story["blocks_printed"]
    assert story["summarised_code"] == "reference-index"
    assert edition.ledger.complete  # the index is an account, not a loss


def test_a_story_is_never_summarised() -> None:
    items = [item("a", blocks=5), reference_item()]
    store = {i.id: i for i in items}
    edition = resolve(intent_for(items, "test"), store, FORMATS["a4"],
                      caps_for(FORMATS["a4"]))
    story = next(s for s in edition.ledger.stories if s["item"] == "a")
    assert story["kind"] == "story"
    assert story["blocks_summarised"] == 0


def test_the_reference_page_gives_up_index_rows_before_entries() -> None:
    items = [item("a", blocks=3), reference_item()]
    intent = intent_for(items, "test")
    out = Path(tempfile.mkdtemp()) / "reference.html"

    def measure(path: Path) -> list[dict]:
        sheets = _sheet_count(path)
        return [{"page": str(n + 1), "belowBoundary": 4} for n in range(sheets)]

    edition, _report = fit(intent, {i.id: i for i in items}, FORMATS["a4"],
                           out_html=out, measure=measure, rounds=3)
    reference = next(p for p in edition.pages if p.page == "reference")
    params = reference.moves[0].params
    assert len(params["headings"]) <= 24
    assert edition.ledger.complete


# ---------------------------- long articles are degraded, sources have a page share


def long_item(item_id: str = "long", words: int = 5000) -> Item:
    text = "word " * words
    body = tuple(paragraph(text) for _ in range(max(1, words // 600)))
    return Item(id=item_id, title="An enormous piece", source="big", body=body)


def test_a_super_long_article_is_held_by_default() -> None:
    from composition_workbench.plan_recipe import Recipe

    items = [item("a", blocks=3), long_item()]
    store = {i.id: i for i in items}
    intent, _reasons = Recipe().build(items, "test")
    assert intent.long_item_words == 6000
    edition = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    held = [s for s in edition.ledger.stories if s["kind"] == "pointer"]
    assert [s["item"] for s in held] == ["long"]
    assert held[0]["summarised_code"] == "too-long-for-paper"
    assert edition.ledger.complete
    assert not any(p.item_id == "long" for p in edition.pages)
    rest = next(p for p in edition.pages if p.page == "rest")
    assert rest.moves[0].params["rows"][0]["code"] == "too-long-for-paper"


def test_a_source_cannot_take_more_than_its_share() -> None:
    from composition_workbench.plan_recipe import Recipe

    def source_item(item_id: str, source: str, letter: str) -> Item:
        return Item(
            id=item_id,
            title=item_id,
            source=source,
            body=tuple(paragraph(f"{letter} " * 60) for _ in range(8)),
        )

    items = [
        source_item("s1", "one", "a"),
        source_item("s2", "one", "b"),
        source_item("s3", "two", "c"),
    ]
    store = {i.id: i for i in items}
    intent, _reasons = Recipe(source_limits={"one": 1}).build(items, "test")
    edition = resolve(intent, store, FORMATS["phone"], caps_for(FORMATS["phone"]))
    held = {s["item"]: s["summarised_code"] for s in edition.ledger.stories
            if s["kind"] == "pointer"}
    assert held == {"s2": "source-page-limit"}
    assert edition.ledger.complete
    assert not any(p.item_id == "s2" for p in edition.pages)
    assert any(p.item_id == "s3" for p in edition.pages)  # another source still prints


def test_the_page_budget_and_the_long_rule_report_different_codes() -> None:
    from composition_workbench.plan_recipe import Recipe

    items = [item("a", blocks=3), item("b", blocks=3), long_item()]
    store = {i.id: i for i in items}
    intent, _reasons = Recipe(pages=2).build(items, "test")
    edition = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    codes = {s["item"]: s["summarised_code"] for s in edition.ledger.stories
             if s["kind"] == "pointer"}
    assert codes["long"] == "too-long-for-paper"
    assert edition.ledger.complete


def test_the_contents_badge_marks_the_story_the_reader_meets_first() -> None:
    """A badge that says "leads" on a later page tells the reader something false.

    The recipe can set `intent.opening` to a story that prints after another one, so the
    marker follows the printed order, not the intent field.
    """
    from composition_workbench.plan_recipe import Recipe

    items = [item("a", blocks=3), item("b", blocks=3), item("c", blocks=3)]
    store = {entry.id: entry for entry in items}
    intent, _reasons = Recipe().build(items, "test")
    intent.opening = "b"  # deliberately not the first item
    edition = resolve(intent, store, FORMATS["a4"], caps_for(FORMATS["a4"]))
    contents = next(page for page in edition.pages if page.page == "contents")
    rows = contents.moves[0].params["rows"]
    assert [row["lead"] for row in rows].count(True) == 1
    marked = next(row for row in rows if row["lead"])
    assert marked["title"] == rows[0]["title"]
