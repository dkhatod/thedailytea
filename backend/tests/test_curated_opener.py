"""The lead opener's style data: the picture by its shape, and the rail beside it (§5, §5a).

`flow.js`'s `leadHead` prints the lead's words and then a row under them: the picture on the
left and the margin notes in a rail on the right. The numbers are the style's, not the
composer's — the picture starts at 352 px when wide, 290 when square and 230 when tall, and
moves a quarter of itself each edition scale step; the row sits 24 px under the deck; a note
in a rail is 12 px above its rule, and the first note of a rail prints no rule at all
(`edition.html` `.lead-row`, `.rail`).

Placing the rail is `sections`'s (page kit §7.2). This file pins the data it reads, so a
number that moves in `blocks.json` fails here and not on a page.

Direction5's half — the feature opener page (owner decision 17): a move is earned only when a
printable form exists, and the form for a long text run with no dominant still and no quote is
a FEATURE OPENER PAGE for the run's next article. Every word on it is that article's own: the
head moves, it is never copied.
"""

from __future__ import annotations

from dataclasses import replace
from functools import cache
from typing import Any

import pytest

from app.curated.contracts.editorial import ArtMove, Reason, TextRun
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.dev.review import read_house_bundles, real_day_plans
from app.curated.editor import PRESETS
from app.curated.editor.direction import earn_breathing_page, printable_form, text_run
from app.curated.flow.block_layout import render
from app.curated.flow.blocks import BlockContext, Part
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.breather import OPENER, SECTION, breather, opener_page, with_rest
from app.curated.flow.furniture.head import RUNNING_HEAD_GROUP
from app.curated.flow.pieces import item_words
from app.curated.flow.section_types import Section
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_editor_fixtures import edit, edition, facts, legacy_picture
from tests.curated_fixture import load_facts

#: The block that draws the lead's head for a picture of each shape, and its drawn width.
#: `flow.js`: `base = r > 1 ? 230 : r === 1 ? 290 : 352`, where `r` is height over width.
SHAPES = {
    "lead-head": (352, "3:2"),
    "lead-head-square": (290, "1:1"),
    "lead-head-tall": (230, "2:3"),
}


@cache
def style() -> Any:
    return load_style()


@cache
def frame() -> Any:
    return next(a_frame for a_frame in style().frames if a_frame.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


def _item(aspect: str) -> ItemFacts:
    """A real item with a picture of `aspect`, so the block draws a picture."""
    return next(
        item
        for item in load_facts().values()
        if item.picture is not None and item.picture.aspect == aspect
    )


def _head(block: str, aspect: str, scale: float = 0.0, *, deck: str | None = None) -> list[Part]:
    item = _item(aspect)
    if deck is not None:
        item = item.model_copy(update={"deck": deck})
    return render(
        style(),
        block,
        BlockContext(values=item_words(style(), item), item=item, scale=scale),
        frame().content_px,
        cuts(),
    )


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_the_lead_s_picture_starts_at_the_width_its_shape_gives_it(
    block: str, shape: tuple[int, str]
) -> None:
    """§5a: 352 px when wide, 290 when square, 230 when tall, and 24 px under the deck."""
    base, aspect = shape
    parts = _head(block, aspect)
    picture = next(part for part in parts if part.type == "picture")
    assert picture.w_px == base
    words = max(
        (part for part in parts if part.type == "text"), key=lambda part: part.y_px + part.height_px
    )
    assert picture.y_px - (words.y_px + words.height_px) == 24, "`.lead-row{margin-top:24px}`"


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_a_present_deck_is_twenty_four_px_above_the_picture(
    block: str, shape: tuple[int, str]
) -> None:
    parts = _head(block, shape[1], deck="A factual deck.")
    deck = next(part for part in parts if part.role == "deck")
    picture = next(part for part in parts if part.type == "picture")
    assert picture.y_px - deck.y_px - deck.height_px == 24


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_the_lead_s_picture_moves_a_quarter_each_scale_step(
    block: str, shape: tuple[int, str]
) -> None:
    """§7.5 step 3 in the lead's own head: `base * (1 + 0.25 * g)`, inside the 430 px cap."""
    base, aspect = shape

    def width(scale: float) -> int:
        return next(part.w_px for part in _head(block, aspect, scale) if part.type == "picture")

    assert width(0.5) == round(base * 1.125)
    assert width(-0.5) == round(base * 0.875)
    assert width(1) == min(round(base * 1.25), 430)
    assert width(-1) == round(base * 0.75), "a quarter narrower, and no narrower (§5a)"


def _rail(opened: bool) -> list[Part]:
    return render(
        style(),
        "lead-rail",
        BlockContext(
            values={
                "note.n": "1",
                "note.sentence": "It runs long.",
                "note.control": "Set by: length",
            },
            open=opened,
        ),
        frame().columns_px[0],
        cuts(),
    )


def test_a_rail_is_a_note_twelve_px_above_its_rule() -> None:
    """`.rail{gap:12px}`: the note after the first is 12 px above its own rule."""
    parts = _rail(opened=False)
    rule = next(part for part in parts if part.type == "rule")
    assert rule.y_px == 12
    assert rule.w_px == frame().columns_px[0], "the rule spans the rail"


def test_the_first_note_of_a_rail_prints_no_rule() -> None:
    """`.lead-row .rail .note:first-child{border-top:0;padding-top:0}` — the opener's own note."""
    parts = _rail(opened=True)
    assert not [part for part in parts if part.type == "rule"]
    assert min(part.y_px for part in parts) == 0, "it starts at the rail's top, not 12 down"


FULL = PRESETS["Print"]
STYLE = load_style("magazine")
A4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
WIDTH = A4.columns_px[0]
ON = ArtMove(
    code="breathing_page",
    on=True,
    params={"because": "text_run", "slot": "i1", "articles": 2, "words": 3800},
    reason=Reason(kind="art", code="art.breathing_page", params={}),
)


def run_of(*items):
    """A plan whose first item is the lead, so every other item forms one run."""
    pool = list(items)
    lead = pool[0].item_id
    order = [lead, *(item.item_id for item in pool[1:])]
    plan = edit(edition(*pool, preset=FULL))
    plan = plan.model_copy(update={"order": order, "lead": lead})
    by_id = {item.item_id: item for item in pool}
    return plan, by_id, text_run(plan, by_id)


def dominant(item_id: str, words: int = 900):
    item = facts(item_id, words=words, minutes=max(1, words // 200))
    picture = legacy_picture(
        url="https://example.test/wide.jpg", kind="photograph", px_w=2400, px_h=1600
    )
    return item.model_copy(update={"picture": picture})


def fake_run(ids: tuple[str, ...] = ("i1", "i2")) -> TextRun:
    """The measured run the earn rule reads, without building a whole plan."""
    return TextRun(articles=len(ids), words=3800, first=ids[0], last=ids[-1], ids=ids)


# --- where "a printable form exists" is decided: the editor, from facts -------------------


def test_a_run_s_dominant_still_is_not_a_rest_form() -> None:
    # The article prints its own lead picture, so the rest may not show that file again
    # (the owner's review, 23 Nov): the facts form falls through to the next article's head.
    _plan, by_id, run = run_of(
        facts("i0", words=900), dominant("i1"), facts("i2", words=1900, minutes=9)
    )
    assert printable_form(run, by_id)[0] == "opener"


def test_a_quote_block_inside_the_window_is_a_printable_form() -> None:
    one = facts("i1", words=900, minutes=4)
    block = BodyBlock(kind="quote", text=" ".join(["word"] * 20), words=20, by="Ana Ruiz")
    one = one.model_copy(update={"body": [block, *one.body]})
    _plan, by_id, run = run_of(facts("i0", words=900), one, facts("i2", words=1900, minutes=9))
    assert printable_form(run, by_id)[0] == "quote"


def test_the_next_article_s_own_head_is_the_last_printable_form() -> None:
    _plan, by_id, run = run_of(
        facts("i0", words=900), facts("i1", words=1800), facts("i2", words=1900, minutes=9)
    )
    assert printable_form(run, by_id)[0] == "opener"


def _ink_past_the_foot(frame: dict, page: dict) -> list[tuple[str, int]]:
    """The page's words and rules past its content foot, furniture and art aside.

    The credit and the folio stand in the bottom margin by design (the shape's box reserves
    `credit_room_px` above the folio; `flow/continuation.FURNITURE` names both), and a picture
    or the stock field may bleed to the trim (art-direction §1: a picture crosses anything).
    What must not happen is body ink — words and rules — crossing the content foot, or any
    primitive leaving the paper. A cover is a furniture page, not the flow this governs.
    """
    if page.get("role") != "body":
        return []
    bottom = frame["height_px"] - frame["margin_bottom_px"]
    return [
        (part["role"], part["y_px"] + part["h_px"] - bottom)
        for part in page["primitives"]
        if part.get("role") not in ("folio", "credit", "ground")
        and part.get("type") != "picture"
        and part.get("group_id") != RUNNING_HEAD_GROUP
        and part["y_px"] + part["h_px"] > bottom
    ]


def _desk_days() -> tuple[str, ...]:
    """The captured days whose bundles state desks, and only those.

    The opener's laws read desk pages. A reader that asks for every day composes the corpus: a
    cold desk day costs half a minute, so the reader timed out before it read the frame it came
    for (7 December 2026). Naming the days is the same reading and a sixth of the work.

    What the narrowed read still costs is `COLD_NODE_S` below: twelve days is a compose, not
    a lookup, whenever this checkout has no compose cache.
    """
    return tuple(one[0] for one in real_day_plans() if one[0].endswith("-desks"))


#: What this node costs from an empty compose cache, measured 14 Dec 2026 on a cold checkout:
#: **416 s** (353 s of it composing the 12 unique desk days, mean 29.4 s and max 71.0 s; the rest
#: is the plan read the bundles key on), against **4.2 s** on the same read warm. The compose cache
#: (`harness-local/cache/compose/`) is untracked and per-checkout, so a fresh worktree pays the
#: cold number and a warm one pays the warm number: **the same blob, two runtimes**, which is how
#: one run died at the 300 s cap and the next passed in 5.4 s. `conftest.DEFAULT_TIMEOUT_S` (300 s)
#: sat below the cold cost, so the cap asserted nothing.
COLD_NODE_S = 416.0
#: Twice the measured cold run: a slower disk and a loaded machine never turn a pass into a
#: failure, and a hang still ends the node instead of the suite.
DESK_READ_BUDGET_S = int(COLD_NODE_S * 2)


@pytest.mark.slow
@pytest.mark.timeout(DESK_READ_BUDGET_S)
@pytest.mark.parametrize("frame_id", ["phone", "a4"])
def test_no_desk_page_prints_ink_past_the_content_foot(frame_id: str) -> None:
    """Every desk page's body ink ends above the folio's margin (A1's own boundary).

    `slow` and the budget above are this node's cost, declared instead of inherited: it composes
    twelve desk days before it can read one page, and `-m 'not slow'` keeps that out of the fast
    path so `verify-fast` never pays six minutes for it on a cold cache. See the numbers at
    `COLD_NODE_S`.
    """
    bundles = read_house_bundles(_desk_days())
    if not bundles:
        pytest.skip("the captured corpus is not in this checkout")
    over: list[tuple[str, int, int]] = []
    for name, bundle in bundles.items():
        if not name.endswith("-desks"):
            continue
        for drawn in bundle["frames"]:
            if drawn["frame"]["frame_id"] != frame_id or drawn["plan"] is None:
                continue
            for page in drawn["plan"]["pages"]:
                past = _ink_past_the_foot(drawn["frame"], page)
                if past:
                    over.append((name, page["n"], max(deep for _, deep in past)))
    assert over == [], f"{frame_id} desk pages print past the content foot: {over}"


def test_the_phone_lead_body_stays_above_the_folio() -> None:
    """The live lead's first preview never prints across the running folio.

    Fair made the lead long, so its preview moved off the phone's front grid onto the lead's
    own opener (§5a: preview to an honest break, then jump to the back). The invariant is the
    line's place, not the page it landed on: find the lead by the item the cover prints and
    read the first page that previews it. A missing preview or a line in the folio fails here.
    """
    bundle = read_house_bundles(_desk_days()).get("live-2026-11-16-desks")
    if bundle is None:
        pytest.skip("the captured corpus is not in this checkout")
    drawn = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == "phone")
    plan = drawn["plan"]
    cover = next(one for one in plan["pages"] if one["n"] == 1)
    lead_id = next(one["item_id"] for one in cover["primitives"] if one.get("item_id"))
    openers = [
        one
        for one in plan["pages"]
        if any(
            part.get("role") == "body" and part.get("item_id") == lead_id
            for part in one["primitives"]
        )
    ]
    assert openers, "the lead's first preview line is missing"
    page = openers[0]
    lines = [
        one
        for one in page["primitives"]
        if one.get("role") == "body" and one.get("item_id") == lead_id
    ]
    bottom = drawn["frame"]["height_px"] - drawn["frame"]["margin_bottom_px"]
    deepest = max(one["y_px"] + one["h_px"] for one in lines)
    assert deepest <= bottom, (
        f"the lead body line ends at {deepest}, past the content foot {bottom}"
    )
    source = next(
        item
        for name, _plan, pool in real_day_plans()
        if name == "live-2026-11-16-desks"
        for item in pool
        if item.item_id == lead_id
    )

    # Stories7's story grouping gives the lead its own front page and starts its body on the
    # next one, so the head is no longer on the page that previews the body (live phone: title
    # on p10, body on p11). The law is the words, not the page: the page that prints the lead's
    # title must print the whole title and deck.
    def _head_text(part):
        return " ".join(line["text"] for line in part.get("lines", []))

    # The opener, not the cover: the page that sets the lead's title AND previews its own
    # words. The deck clause that found it here demanded a deck the source may not state
    # (this day's summary IS the body's first paragraph, so `honest_deck` refuses it); the
    # deck is still asserted below, against the facts, and is empty when facts state none.
    head = next(
        one
        for one in plan["pages"]
        if any(
            part.get("role") == "title" and _head_text(part).replace("- ", "-") == source.title
            for part in one["primitives"]
        )
        and any(
            part.get("role") == "body" and part.get("item_id") == lead_id
            for part in one["primitives"]
        )
    )
    printed = {
        role: " ".join(_head_text(part) for part in head["primitives"] if part.get("role") == role)
        for role in ("title", "deck")
    }
    # A line break after a hyphen adds a space the source did not state.
    words = {role: text.replace("- ", "-") for role, text in printed.items()}
    assert words["title"] == source.title, "the head must keep its own title"
    assert words["deck"] == (source.deck or ""), "the head must keep every word of its own deck"


def test_a_run_with_no_form_at_all_is_not_printable() -> None:
    assert printable_form(fake_run(("i1",)), {}) == (None, None)


def test_an_earned_run_with_no_form_is_refused_with_its_own_code() -> None:
    move = earn_breathing_page((), run=fake_run(), form=None)
    assert move.on is False
    assert move.params["why"] == "no_printable_form"
    assert move.reason.code == "art.breathing_page_refused"


def test_the_record_states_which_form_it_earned() -> None:
    move = earn_breathing_page((), run=fake_run(), form="opener")
    assert move.on is True
    assert move.params["form"] == "opener"


# --- the page itself: the head moves, it never copies ------------------------------------


def article(name: str, head: tuple = (), features: tuple[str, ...] = ()) -> Section:
    return Section(name="article", section_id=name, items=(), head=head, features=features)


def test_a_section_with_no_head_has_no_opener() -> None:
    assert opener_page(article("b", features=("i2",))) is None


def test_the_opener_takes_the_next_article_s_own_head_and_nothing_else() -> None:
    one = article("b", head=(object(),), features=("i2",))
    opener = opener_page(one)
    assert opener is not None
    assert opener.name == OPENER
    assert opener.items == ()
    assert opener.head == one.head
    assert opener.features == ("i2",)
    assert opener.starts_page is True
    assert opener.air is True


def test_the_opener_prints_the_head_once_and_the_body_after_it() -> None:
    part = object()
    a = article("a", features=("i1",))
    b = article("b", head=(part,), features=("i2",))
    rest = opener_page(b)
    assert rest is not None
    sections = [Section(name="cover", section_id="cover", items=()), a, replace(b, head=())]
    placed = with_rest(sections, rest, "i1")
    assert [section.section_id for section in placed] == ["cover", "a", OPENER, "b"]
    assert placed[2].head == (part,)
    assert placed[3].head == ()
    assert placed[3].starts_page is True


# --- the 18 -> 19 fault: the rest reads drawn, never writes it ----------------------------


def test_the_rest_never_marks_a_file_drawn() -> None:
    pool = [facts("i0", words=900), dominant("i1", 900), facts("i2", words=1900, minutes=9)]
    plan = edit(edition(*pool, preset=FULL))
    plan = plan.model_copy(update={"order": ["i0", "i1", "i2"], "lead": "i0"})
    plan = plan.model_copy(update={"art": plan.art.model_copy(update={"moves": [ON]})})
    by_id = {item.item_id: item for item in pool}
    drawn: set[str] = set()
    rest = breather(STYLE, plan, by_id, cuts_for(STYLE), width_px=WIDTH, drawn=drawn)
    assert rest is not None
    assert rest.name == SECTION
    assert drawn == set()
