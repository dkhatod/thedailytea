"""The edition's art direction: one record, four moves, built once (ADR-0088 amendment 11).

Phase 1 states the record and its rules. Every move is refused here, because the facts the
day needs are not measured yet: no `lead_colour` producer exists, and flow reads the record
in phase 2. So the strongest test is that attaching the record changes no page byte.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import ArtDirection, ArtMove, Feature
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.contracts.style import Style
from app.curated.editor.direction import (
    ART_ORDER,
    PLATE_ASPECT,
    build_direction,
    earn_breathing_page,
    earn_day_accent,
    earn_poster_cover,
    earn_quote_spread,
    sections,
)
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans, stored_plans
from tests.curated_editor_fixtures import edit, edition, facts, legacy_picture
from tests.curated_fixture import load_editions, load_facts


def feature(item_id: str, weight: int = 100, mode: str = "full") -> Feature:
    """One feature of a hand-built plan, at the size a rule needs."""
    return Feature(
        item_id=item_id,
        mode=mode,  # type: ignore[arg-type]
        weight=weight,
        reasons=[Reason(kind="signal", code="fresh")],
    )


def pictured(
    item_id: str = "lead", aspect: str = "3:2", size: tuple[int, int] = (1200, 800)
) -> ItemFacts:
    """One item whose picture states the shape a poster test moves around."""
    return facts(item_id, picture=True).model_copy(
        update={
            "picture": legacy_picture(
                url="https://example.test/p.jpg",
                kind="photograph",
                aspect=aspect,
                px_w=size[0],
                px_h=size[1],
            )
        }
    )


def quoted(item_id: str = "essay", words: int = 20, *, stated: bool = True) -> ItemFacts:
    """One full article whose body holds one quote block of `words` words."""
    block = BodyBlock(
        kind="quote",
        text=" ".join(["quote"] * words),
        words=words if stated else None,
    )
    return facts(item_id, extent="full").model_copy(update={"body": [block]})


def code_of(move: ArtMove) -> str:
    """The reason's code, which states the move's state."""
    return move.reason.code


# --- The record is a type, not a promise ------------------------------------------------


def off_move(code: str) -> ArtMove:
    """One refusal, the way a caller could hand-build a record."""
    return ArtMove(
        code=code,  # type: ignore[arg-type]
        on=False,
        params={"why": "test"},
        reason=Reason(kind="art", code=f"art.{code}_refused", params={"why": "test"}),
    )


def test_two_moves_of_one_code_are_refused() -> None:
    """At most one move of each kind: the model enforces it (§1)."""
    with pytest.raises(ValidationError, match="one code"):
        ArtDirection(moves=[off_move("poster_cover"), off_move("poster_cover")])


def test_a_record_may_state_one_move_and_the_others_are_the_critic_s_business() -> None:
    """The type states uniqueness; a missing code is `art.one_of_each`'s finding (§6)."""
    direction = ArtDirection(moves=[off_move("poster_cover")])
    assert [move.code for move in direction.moves] == ["poster_cover"]
    assert direction.print_safe is False


def test_every_plan_states_one_decision_for_each_of_the_four_codes() -> None:
    """Four codes, in the ADR's order, each with a reason of kind `art` (§1, §6e).

    Re-pinned 23 November (Direction5): owner decision 23 is CRAFT, not a bold move, so
    `long_read` is no longer an `ArtMoveCode`; it is a per-item reason on the feature
    (`art.long_read`). The four codes and their order are unchanged from amendment 11.
    """
    plan = edit(edition(facts("lead", picture=True), facts("second", source="src2")))
    assert [move.code for move in plan.art.moves] == list(ART_ORDER)
    assert ART_ORDER == (
        "poster_cover",
        "day_accent",
        "breathing_page",
        "quote_spread",
    )
    for move in plan.art.moves:
        assert move.reason.kind == "art"
        assert move.params, "a refusal states the values it measured"


def test_the_same_plan_states_the_same_record_twice() -> None:
    """No clock, no set order, no randomness: the record is a function of the plan."""
    pool = (facts("lead", picture=True), facts("second", source="src2"))
    first = edit(edition(*pool))
    second = edit(edition(*pool))
    assert first.art == second.art


def test_a_rundown_edition_states_one_refusal_per_code() -> None:
    """Nothing is featured, so nothing is earned, and each refusal says why (§1).

    Re-pinned 23 November (Direction5): decision 23 is craft on the item, not a fifth move,
    so the record holds the four codes again. A rundown edition refuses every one.
    """
    plan = next(e for e in load_editions() if e.edition_id.endswith("-rundown"))
    direction = build_direction(plan, load_facts())
    assert [move.on for move in direction.moves] == [False] * len(ART_ORDER)
    assert all(code_of(move) == f"art.{move.code}_refused" for move in direction.moves)
    assert all(move.reason.params["why"] for move in direction.moves)


# --- poster_cover (§2a) ------------------------------------------------------------------


def test_a_poster_cover_turns_on_when_the_lead_leads_and_its_picture_holds_the_plate() -> None:
    """1.35x the second feature, dominant, landscape, and 40% of it survives the plate."""
    move = earn_poster_cover(
        "lead", [feature("lead", 150), feature("second", 100)], {"lead": pictured()}
    )
    assert move.on is True
    assert code_of(move) == "art.poster_cover"
    assert move.params["margin"] == pytest.approx(1.5)
    assert move.params["crop"] == pytest.approx(0.471, abs=0.005)
    assert move.params["aspect"] == pytest.approx(1.5)


def test_a_poster_cover_is_refused_when_the_lead_does_not_lead() -> None:
    """A margin under the threshold is a lead chosen by another rule (§2a.1)."""
    move = earn_poster_cover(
        "lead", [feature("lead", 110), feature("second", 100)], {"lead": pictured()}
    )
    assert move.on is False
    assert code_of(move) == "art.poster_cover_refused"
    assert move.params["why"] == "margin"
    assert move.params["margin"] == pytest.approx(1.1)


def test_a_poster_cover_reads_a_zero_weight_second_as_no_competitor() -> None:
    """A weight of zero is a fact the contract allows: it is not a division by zero."""
    move = earn_poster_cover(
        "lead", [feature("lead", 10), feature("second", 0)], {"lead": pictured()}
    )
    assert move.on is True
    assert move.params["margin"] == 10.0
    assert move.params["second"] == 0


def test_a_poster_cover_is_refused_when_the_picture_cannot_dominate() -> None:
    """A still too small for half a page is refused by the fact, not by a new threshold."""
    small = pictured(size=(640, 427))
    move = earn_poster_cover(
        "lead", [feature("lead", 150), feature("second", 100)], {"lead": small}
    )
    assert move.on is False
    assert move.params["why"] == "picture"


def test_a_poster_cover_is_refused_on_a_portrait_still() -> None:
    """A portrait plate leaves no room for the 72 px headline (§2a.3)."""
    portrait = pictured(aspect="10:9", size=(1000, 900))
    move = earn_poster_cover(
        "lead", [feature("lead", 150), feature("second", 100)], {"lead": portrait}
    )
    assert move.on is False
    assert move.params["why"] == "aspect"
    assert move.params["aspect"] == pytest.approx(1.111, abs=0.001)


def test_a_poster_cover_is_refused_when_the_crop_loses_the_subject() -> None:
    """A 2:1 photograph keeps 0.35 of itself: under the 0.40 budget (§2a.4)."""
    wide = pictured(aspect="2:1", size=(2000, 1000))
    move = earn_poster_cover("lead", [feature("lead", 150), feature("second", 100)], {"lead": wide})
    assert move.on is False
    assert move.params["why"] == "crop"
    assert move.params["crop"] == pytest.approx(PLATE_ASPECT / 2, abs=0.001)


def test_a_poster_cover_needs_a_lead_and_a_picture() -> None:
    """A rundown edition has no lead; a lead with no picture has no plate."""
    no_lead = earn_poster_cover(None, [], {})
    assert (no_lead.on, no_lead.params["why"]) == (False, "no_lead")
    no_picture = earn_poster_cover(
        "lead", [feature("lead", 150), feature("second", 100)], {"lead": facts("lead")}
    )
    assert (no_picture.on, no_picture.params["why"]) == (False, "picture")


def test_the_crop_share_is_the_box_safe_crop_states() -> None:
    """The share is a fact about the shape: a 3:2 photograph keeps 0.47 of the plate."""
    from app.curated.facts.pictures import safe_crop

    picture = pictured().picture
    assert picture is not None
    x0, y0, x1, y1 = safe_crop(picture, PLATE_ASPECT)
    box = (x1 - x0) * (y1 - y0)
    move = earn_poster_cover(
        "lead", [feature("lead", 150), feature("second", 100)], {"lead": pictured()}
    )
    assert move.params["crop"] == pytest.approx(round(box, 3), abs=0.005)


# --- day_accent (§2b) --------------------------------------------------------------------


def test_the_day_accent_is_refused_because_no_colour_is_produced() -> None:
    """Today's state for every day: the contract has a home and no producer (Context)."""
    move = earn_day_accent(facts("lead"))
    assert move.on is False
    assert code_of(move) == "art.day_accent_refused"
    assert move.params == {"why": "no_colour"}


def test_the_day_accent_is_refused_when_a_colour_has_no_look_to_solve_against() -> None:
    """The solve needs the Look's grounds and accents; until then the move claims nothing."""
    coloured = facts("lead").model_copy(update={"lead_colour": "#336699"})
    move = earn_day_accent(coloured)
    assert move.on is False
    assert move.params == {"why": "no_look", "colour": "#336699"}


# --- breathing_page (§2c) ----------------------------------------------------------------


def test_a_breathing_page_turns_on_between_two_dense_sections() -> None:
    """Two consecutive sections of 8 items or more are a dense run (§2c)."""
    move = earn_breathing_page([("news", 9), ("watching", 8), ("listening", 3)])
    assert move.on is True
    assert code_of(move) == "art.breathing_page"
    # Pinned params changed with a traced cause (Direction2, phase 2 arc): the move now has
    # two measured causes, the row wall and the text-run wall (§2c), so the record states
    # which one it earned on. On this day the rows earn it, and the values are unchanged.
    assert move.params == {"because": "rows", "slot": "news", "before": 9, "after": 8}


def test_a_breathing_page_is_refused_when_no_two_sections_are_dense() -> None:
    """A day of openers already leaves air; the refusal states the densest pair."""
    move = earn_breathing_page([("read", 5), ("watch", 6), ("listen", 2)])
    assert move.on is False
    assert code_of(move) == "art.breathing_page_refused"
    assert move.params["why"] == "no_dense_run"
    assert move.params["before"] == 5
    assert move.params["after"] == 6


def test_a_breathing_page_is_refused_on_a_rundown_edition() -> None:
    """A rundown edition's front is one wall by the owner's decision (§8.0, 16 November)."""
    move = earn_breathing_page([("read", 9), ("watch", 9)], rundown=True)
    assert move.on is False
    assert move.params["why"] == "rundown"


def test_the_sections_are_the_desks_a_desk_plan_prints() -> None:
    """A desk's printed items are its features, its briefs and its rows, in desk order."""
    plan = edit(
        edition(
            facts("lead", picture=True, minutes=12),
            facts("b", minutes=4, source="src2"),
            facts("c", minutes=4, source="src3"),
            source_desks={},
        )
    )
    counted = sections(plan)
    assert [move.code for move in plan.art.moves] == list(ART_ORDER), (
        "the desk path states the record too"
    )
    assert [slot for slot, _count in counted] == [desk.desk_id for desk in plan.desks]
    for desk, (slot, count) in zip(plan.desks, counted, strict=True):
        assert slot == desk.desk_id
        assert count == len(desk.features) + len(desk.briefs) + len(desk.rows)


# --- quote_spread (§2d) ------------------------------------------------------------------


def test_a_quote_spread_turns_on_for_a_full_article_that_is_not_the_lead() -> None:
    """A quote of 12 to 36 words in the source's own words, in reading order (§2d)."""
    pool = {"lead": facts("lead"), "essay": quoted(words=20)}
    move = earn_quote_spread(
        ["lead", "essay"],
        lead="lead",
        modes={"lead": "full", "essay": "full"},
        facts=pool,
    )
    assert move.on is True
    assert code_of(move) == "art.quote_spread"
    assert move.params == {"item_id": "essay", "words": 20}


def test_a_quote_spread_counts_the_block_s_own_words_when_facts_state_none() -> None:
    """A block's words are counted when the builder did not state them."""
    pool = {
        "essay": facts("essay").model_copy(
            update={"body": [BodyBlock(kind="quote", text="one two three")]}
        )
    }
    move = earn_quote_spread(["essay"], lead=None, modes={"essay": "full"}, facts=pool)
    assert move.on is False
    assert move.params["why"] == "words"
    assert move.params["words"] == 3


@pytest.mark.parametrize("words", [11, 37])
def test_a_quote_spread_is_refused_outside_the_page_s_measure(words: int) -> None:
    """Three lines is 12 words, six is 36: outside that the page prints a phrase or body."""
    move = earn_quote_spread(
        ["essay"], lead=None, modes={"essay": "full"}, facts={"essay": quoted(words=words)}
    )
    assert move.on is False
    assert move.params["why"] == "words"
    assert move.params["words"] == words


def test_a_quote_spread_is_refused_when_the_leading_essay_is_the_lead() -> None:
    """A quote spread never takes the lead; the refusal names the rule (§9)."""
    move = earn_quote_spread(
        ["lead"], lead="lead", modes={"lead": "full"}, facts={"lead": quoted(words=20)}
    )
    assert move.on is False
    assert move.params["why"] == "lead"
    assert move.params["words"] == 20


def test_a_quote_spread_needs_a_full_article_a_quote_prints() -> None:
    """An excerpt, a preview or a body with no quote block is not a spread."""
    excerpted = quoted(words=20).model_copy(update={"text_extent": "excerpt"})
    move = earn_quote_spread(
        ["excerpt"], lead=None, modes={"excerpt": "full"}, facts={"excerpt": excerpted}
    )
    assert (move.on, move.params["why"]) == (False, "extent")
    move = earn_quote_spread(
        ["essay"], lead=None, modes={"essay": "preview"}, facts={"essay": quoted(words=20)}
    )
    assert (move.on, move.params["why"]) == (False, "mode")
    no_quote = facts("plain")
    move = earn_quote_spread(
        ["plain"], lead=None, modes={"plain": "full"}, facts={"plain": no_quote}
    )
    assert (move.on, move.params["why"]) == (False, "no_quote")


# --- The print switch (§4) ---------------------------------------------------------------


def test_print_turns_every_move_off_at_once_with_its_own_reason() -> None:
    """One flag, every move, no per-move switch (§4.1)."""
    pool = (facts("lead", picture=True), facts("second", source="src2"))
    plan = edit(edition(*pool))
    direction = build_direction(plan, {item.item_id: item for item in pool}, print_safe=True)
    assert direction.print_safe is True
    assert all(move.on is False for move in direction.moves)
    assert [code_of(move) for move in direction.moves] == [
        f"art.{code}_print" for code in ART_ORDER
    ]
    assert all(move.params == {"why": "print_safe"} for move in direction.moves)


# --- The record changes no page (the strongest test, §Phases) ---------------------------


def page_bytes(style: Style, plan) -> dict[str, bytes]:
    """One edition's stored documents per frame, as the bytes a row would hold."""
    composed = compose_plans(style=style, editorial=plan, facts=load_facts())
    return {
        frame: json.dumps(document).encode() for frame, document in stored_plans(composed).items()
    }


def test_attaching_art_moves_changes_no_body_page() -> None:
    """The art record is a decision about the paper, never a second composer.

    Re-pinned to the 30 November direction (design §13): "the cover is the arrival ...
    chosen by the material", so the editor's moves no longer pick the cover family and
    page 1 may legitimately stay identical. What still binds is the old law's body half:
    page counts, body pages, body reading order and every printed number are the same
    with and without the record.
    """
    style = load_style()
    for stored in load_editions():
        attached = stored.model_copy(update={"art": build_direction(stored, load_facts())})
        assert attached.art.moves, stored.edition_id
        before, after = page_bytes(style, stored), page_bytes(style, attached)
        assert before.keys() == after.keys(), stored.edition_id
        for frame in before:
            plain = json.loads(before[frame])
            moved = json.loads(after[frame])
            assert len(plain["pages"]) == len(moved["pages"]), (stored.edition_id, frame)
            assert plain["pages"][1:] == moved["pages"][1:], (stored.edition_id, frame)
            # The cover:why line adds primitives on page 1, so its reading_order
            # entries shift; every body entry keeps its page and index.
            assert [item for item in plain["reading_order"] if item["page_n"] > 1] == [
                item for item in moved["reading_order"] if item["page_n"] > 1
            ], (stored.edition_id, frame)
            for key in set(plain) - {"pages", "reading_order"}:
                assert plain[key] == moved[key], (stored.edition_id, frame, key)
            # A cover family that states its rule prints it; the material, not the
            # record, chose the family, so the record neither adds nor removes it.
            plain_front = plain["pages"][0]["primitives"]
            moved_front = moved["pages"][0]["primitives"]
            for group in ("cover:why",):
                assert any(p.get("group_id") == group for p in plain_front) == any(
                    p.get("group_id") == group for p in moved_front
                ), (stored.edition_id, frame, group)
