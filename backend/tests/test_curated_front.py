"""The front a reader cannot put down: one lead, one cast, no dev prose.

Falsifiers read the primitives the cover and contents draw. These tests use the
product's hand-built fixtures so they run without the private corpus.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.contents import contents_pages
from app.curated.flow.furniture.cover import cover_page
from app.curated.styles import load_style
from tests.curated_critic_fixture import editorial_of, facts_of
from tests.curated_picture_fixtures import stated_picture
from tests.test_curated_cover_promise import _cover, _plan_with_art, _plan_with_desks, _texts

STYLE = load_style()
CUTS = cuts_for(STYLE)
A4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")


def _facts(*ids: str, pictured: str | None = None) -> dict[str, ItemFacts]:
    out = {item_id: facts_of(item_id, title=f"The {item_id} front story") for item_id in ids}
    if pictured is not None:
        out[pictured] = out[pictured].model_copy(
            update={
                "picture": stated_picture(
                    kind="photograph",
                    url="https://images.example.com/cast.jpg",
                    capacity=PictureCapacity(
                        px_w=2200,
                        px_h=1452,
                        aspect_label="3:2",
                        sharpness=0.8,
                        contrast=0.6,
                    ),
                )
            }
        )
    return out


def test_the_cover_credit_comes_from_the_style_row() -> None:
    """A dev-looking creator handle is not printed when the row names the source."""
    plan = editorial_of(features={"a1": "full"})
    facts = _facts("a1")
    facts["a1"] = facts["a1"].model_copy(
        update={
            "creator": facts["a1"].creator.model_copy(update={"name": "k__"}),
            "source_name": "Hacker News: Front Page",
        }
    )
    page = cover_page(STYLE, plan, facts, CUTS, A4)
    text = " ".join(_texts(page))
    assert "Hacker News: Front Page" in text
    assert "k__" not in text


def test_a_rundown_front_names_no_inventory_count() -> None:
    """A no-lead day still has one story; it does not print `12 items`."""
    plan = editorial_of().model_copy(update={"lead": None, "features": []})
    facts = _facts("a1", "r1")
    page = cover_page(STYLE, plan, facts, CUTS, A4)
    text = " ".join(_texts(page))
    assert "items" not in text, text
    assert "A rundown edition" in text, text


def test_a_deck_that_repeats_the_title_does_not_print() -> None:
    """A source that sends the title as its deck is not a second sentence."""
    ids = ("a1", "a2", "a3", "a4")
    plan = editorial_of(features=dict.fromkeys(ids, "full"))
    facts = _facts(*ids)
    facts["a1"] = facts["a1"].model_copy(update={"deck": facts["a1"].title})
    page = cover_page(STYLE, plan, facts, CUTS, A4)
    shown = " ".join(_texts(page)).count(facts["a1"].title)
    assert shown == 1, shown


def test_contents_has_one_minutes_owner() -> None:
    """A desk row states its minutes once; no second minutes band repeats them."""
    plan = _plan_with_desks()
    facts = _facts("a1", "a2", "a3", "a4")
    pages = contents_pages(
        STYLE, plan, facts, CUTS, A4, desk_pages={"news": 3, "local": 5, "watch": 6}
    )
    groups = {prim.group_id for page in pages for prim in page.primitives}
    assert "contents:minutes" not in groups, groups


def test_the_lead_kicker_names_its_desk_and_page() -> None:
    """The kicker is a fact-bound `Lead · desk · page`, never a generic section title."""
    plan = _plan_with_desks()
    facts = _facts("a1", "a2", "a3", "a4")
    page = _cover(plan, facts)
    text = " ".join(_texts(page))
    assert "lead · news · page 3" in text.lower(), text[:200]
    assert "In this edition" not in text, text[:200]


def test_the_cast_picture_sits_inside_its_own_row() -> None:
    """One unit carries the still and its headline; no separate framed band."""
    ids = ("a1", "a2", "a3", "a4")
    plan = editorial_of(features=dict.fromkeys(ids, "full"))
    facts = _facts(*ids, pictured="a2")
    page = cover_page(STYLE, plan, facts, CUTS, A4, refs=dict.fromkeys(ids, 3))
    pictures = [prim for prim in page.primitives if prim.type == "picture"]
    assert pictures and all(prim.group_id == "cover:cast" for prim in pictures)
    rules = [
        prim
        for prim in page.primitives
        if prim.type == "rule" and prim.group_id == "cover:cast" and prim.item_id == "a2"
    ]
    assert rules == []


def test_contents_bars_have_units_and_no_reason_prose() -> None:
    """Weights carry minutes; room reasons and the order note stay in the colophon."""
    plan = _plan_with_desks()
    facts = _facts("a1", "a2", "a3", "a4")
    pages = contents_pages(
        STYLE, plan, facts, CUTS, A4, desk_pages={"news": 3, "local": 5, "watch": 6}
    )
    texts = " ".join(line.text for page in pages for prim in page.primitives for line in prim.lines)
    assert "min" in texts, texts[:200]
    assert "opens the paper" not in texts, texts[:200]
    assert "runs long today" not in texts, texts[:200]
    assert "In reading order" not in texts, texts[:200]


def test_the_front_has_no_desk_index_or_why_sentence() -> None:
    """A reason belongs in the record; the cover prints neither index nor prose."""
    plan = _plan_with_art(
        Reason(kind="art", code="art.poster_cover_refused", params={"why": "margin"})
    )
    facts = _facts("a1", "a2", "a3", "a4")
    page = _cover(plan, facts)
    assert not [prim for prim in page.primitives if prim.group_id == "cover:index"]
    assert not [prim for prim in page.primitives if prim.group_id == "cover:why"]
    assert "several stories share" not in " ".join(_texts(page)).lower()


def test_the_cast_is_at_most_four_and_numbered_once() -> None:
    """One numbering system, at most four other lines, no `01` wall."""
    ids = ("a1", "a2", "a3", "a4", "a5", "a6", "a7")
    plan = editorial_of(features=dict.fromkeys(ids, "full"))
    facts = _facts(*ids)
    page = cover_page(STYLE, plan, facts, CUTS, A4, refs=dict.fromkeys(ids, 3))
    numerals = [
        line.text
        for prim in page.primitives
        if prim.group_id in ("cover:rank", "cover:list")
        for line in prim.lines
        if line.text.strip().isdigit()
    ]
    assert len(numerals) <= STYLE.cover.cast_rows, numerals
    assert not any(text.startswith("0") for text in numerals), numerals
    assert numerals == [str(n) for n in range(2, 2 + len(numerals))], numerals


def test_a_disallowed_desk_is_refused_with_a_structured_reason() -> None:
    """The style's desk row filters the cast; the editor still owns the story lead."""
    plan = _plan_with_desks().model_copy(update={"lead": "a3"})
    facts = _facts("a1", "a2", "a3", "a4")
    findings: list[Reason] = []
    page = cover_page(STYLE, plan, facts, CUTS, A4, refs={"a1": 3}, findings=findings)
    assert "local" not in STYLE.cover.lead_desks, "the row names the desks allowed on the front"
    assert "The a3 front story" not in " ".join(_texts(page))
    assert any(
        reason.code == "cover.lead_refused" and reason.params.get("desk") == "local"
        for reason in findings
    ), findings


def test_a_picture_bearing_cast_story_binds_its_picture_to_its_headline() -> None:
    """The one subordinate cast picture is owned by the headline it sits beside."""
    ids = ("a1", "a2", "a3", "a4")
    plan = editorial_of(features=dict.fromkeys(ids, "full"))
    facts = _facts(*ids, pictured="a2")
    page = cover_page(STYLE, plan, facts, CUTS, A4, refs=dict.fromkeys(ids, 3))
    pictures = [
        prim for prim in page.primitives if prim.type == "picture" and prim.group_id == "cover:cast"
    ]
    assert pictures, (
        "the strongest cast story carries its own picture in the cast, not an Inside plate"
    )
    assert {prim.item_id for prim in pictures} == {"a2"}, [prim.item_id for prim in pictures]
    assert all(prim.w_px <= A4.content_px * STYLE.cover.cast_picture_ratio for prim in pictures), [
        prim.w_px for prim in pictures
    ]
    titles = [
        prim
        for prim in page.primitives
        if prim.item_id == "a2"
        and prim.group_id == "cover:cast"
        and any("a2 front story" in line.text for line in prim.lines)
    ]
    assert titles, "the picture's own headline prints beside it in the same cast"


def test_contents_never_prints_page_zero() -> None:
    """A desk with no printed page has no page number, never `0`."""
    plan = _plan_with_desks()
    facts = _facts("a1", "a2", "a3", "a4")
    pages = contents_pages(
        STYLE, plan, facts, CUTS, A4, refs=dict.fromkeys(facts, 4), desk_pages={}
    )
    texts = [
        " ".join(line.text for line in prim.lines) for page in pages for prim in page.primitives
    ]
    assert not any(text.strip() == "0" for text in texts), texts[:12]


def test_contents_prints_the_desks_and_the_weights_but_no_also_today_band() -> None:
    """The cover's `Also today` cast is printed once, on the cover; the contents has no copy.

    The owner, 2 December 2026, reading the real day-2026-12-01-refetched contents (A4 page 2):
    the desk rows print the day, and directly below them the old contents variant printed the
    same cast the cover already prints. One paper, one `Also today` list.
    """
    plan = _plan_with_desks()
    facts = _facts("a1", "a2", "a3", "a4")
    pages = contents_pages(
        STYLE, plan, facts, CUTS, A4, desk_pages={"news": 3, "local": 5, "watch": 6}
    )
    groups = {prim.group_id or "" for page in pages for prim in page.primitives}
    texts = " ".join(line.text for page in pages for prim in page.primitives for line in prim.lines)
    assert "also today" not in texts.lower(), texts[:400]
    assert not [group for group in groups if group.startswith("contents:also")], groups
    # The day's own furniture still prints: the desk rows and the weights band.
    assert [group for group in groups if group == "contents:list"], groups
    assert "how the day is weighted" in texts.lower(), texts[:200]
    bars = [
        prim for page in pages for prim in page.primitives if prim.group_id == "contents:weight"
    ]
    assert bars, "the weights are drawn, not merely stated"
    assert max(prim.w_px for prim in bars) <= A4.content_px, bars
