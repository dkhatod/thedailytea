"""The edition arc: one earned rest inside a long text run (amendment 11 §2c, Judge1 #10).

The corpus says why this rule has to exist: on the open days the row test never fires (no
two adjacent desks print eight items each), while live prints two consecutive full articles
of 1778 and 2008 words, the five-page wall Judge1 shot as a4 p05-09. A rest earned by the
text run is the one bold move this material can pay for.
"""

from __future__ import annotations

from app.curated.editor import PRESETS
from app.curated.editor.direction import (
    ART_ORDER,
    TEXT_RUN_WORDS,
    build_direction,
    earn_breathing_page,
    printable_form,
    text_run,
)
from app.curated.editor.longread import body_words
from tests.curated_editor_fixtures import edit, edition, facts

#: The preset whose every article prints whole, so a plan built here holds full articles.
FULL = PRESETS["Print"]


def printed(*sizes: int, notice: tuple[str, ...] = ()) -> tuple:
    """One pool of articles of the stated body lengths, and the plan the editor makes of it.

    `notice` names the items the test prints as a notice instead of a whole article, which is
    what ends a run.
    """
    pool = [
        facts(f"i{n}", words=words, minutes=max(1, words // 200)) for n, words in enumerate(sizes)
    ]
    plan = edit(edition(*pool, preset=FULL))
    if notice:
        plan = plan.model_copy(
            update={
                "features": [
                    feature
                    if feature.item_id not in notice
                    else feature.model_copy(update={"mode": "notice"})
                    for feature in plan.features
                ]
            }
        )
    return plan, {item.item_id: item for item in pool}


def ordered(plan, order: list[str], lead: str | None):
    """The same edition in the order and with the lead a test states."""
    return plan.model_copy(update={"order": order, "lead": lead})


def why(move) -> str:
    return str(move.params.get("why") or move.reason.code)


# --- body_words: the measure the run reads ------------------------------------------------


def test_body_words_counts_every_printed_block() -> None:
    item = facts("a", words=600)
    assert body_words(item) == 600


def test_body_words_reads_a_stated_count_over_the_text() -> None:
    item = facts("a", words=600)
    one = item.model_copy(update={"body": [item.body[0]]})
    assert body_words(one) == item.body[0].words


# --- the run ------------------------------------------------------------------------------


def test_two_consecutive_full_articles_are_one_run() -> None:
    plan, by_id = printed(900, 1800, 1900)
    plan = ordered(plan, ["i1", "i2", "i0"], lead="i0")
    run = text_run(plan, by_id)
    assert run is not None
    assert (run.articles, run.words) == (2, 3700)
    assert (run.first, run.last) == ("i1", "i2")


def test_the_lead_is_not_in_the_run_it_would_open() -> None:
    plan, by_id = printed(3000, 1900)
    plan = ordered(plan, ["i0", "i1"], lead="i0")
    run = text_run(plan, by_id)
    assert run is not None
    assert (run.articles, run.first, run.words) == (1, "i1", 1900)


def test_a_notice_between_two_articles_ends_the_run() -> None:
    plan, by_id = printed(900, 1800, 1900)
    plan = ordered(plan, ["i1", "i0", "i2"], lead="i0")
    plan = plan.model_copy(
        update={
            "features": [
                feature.model_copy(update={"mode": "notice"})
                if feature.item_id == "i0"
                else feature
                for feature in plan.features
            ]
        }
    )
    run = text_run(plan, by_id)
    assert run is not None
    # One article is not a wall, so the run states one article: the wordier of the two.
    assert (run.articles, run.first, run.words) == (1, "i2", 1900)


def test_the_longest_run_wins_not_the_first() -> None:
    plan, by_id = printed(900, 1500, 1500, 1900, 2000, notice=("i2",))
    plan = ordered(plan, ["i0", "i1", "i2", "i3", "i4"], lead="i0")
    run = text_run(plan, by_id)
    assert run is not None
    assert (run.first, run.last, run.words) == ("i3", "i4", 3900)


def test_a_rundown_edition_states_no_run() -> None:
    plan, by_id = printed(3000)
    plan = plan.model_copy(update={"order": [], "features": [], "lead": None, "kind": "rundown"})
    assert text_run(plan, by_id) is None


# --- the move -----------------------------------------------------------------------------


def test_a_long_text_run_earns_one_breather_and_states_its_cause() -> None:
    plan, by_id = printed(900, 1800, 1900)
    plan = ordered(plan, ["i1", "i2", "i0"], lead="i0")
    # Decision 17: the move is earned only when the facts state a printable form, and this
    # run's own next article carries the head the feature opener prints.
    form, form_item = printable_form(text_run(plan, by_id), by_id)
    move = earn_breathing_page([("news", 3), ("watching", 2)], run=text_run(plan, by_id), form=form)
    assert form == "opener"
    assert form_item == "i2", "the run's next article, whose head the opener prints"
    assert move.on is True
    assert move.reason.code == "art.breathing_page"
    assert move.params["because"] == "text_run"
    assert move.params["form"] == "opener"
    assert move.params["slot"] == "i1"
    assert (move.params["articles"], move.params["words"]) == (2, 3700)


def test_a_short_run_is_refused_with_the_distance_it_missed_by() -> None:
    plan, by_id = printed(900, 1200, 1300)
    plan = ordered(plan, ["i1", "i2", "i0"], lead="i0")
    move = earn_breathing_page([("news", 3)], run=text_run(plan, by_id))
    assert move.on is False
    assert why(move) == "no_dense_run"
    assert move.params["run_words"] == 2500
    assert move.params["run_articles"] == 2
    assert move.params["need_words"] == TEXT_RUN_WORDS


def test_the_row_run_still_earns_and_says_so() -> None:
    move = earn_breathing_page([("news", 9), ("watching", 8), ("listening", 3)])
    assert move.on is True
    assert move.params["because"] == "rows"
    assert (move.params["slot"], move.params["before"], move.params["after"]) == ("news", 9, 8)


def test_the_row_run_wins_over_the_text_run_when_both_are_earned() -> None:
    plan, by_id = printed(1900, 1900)
    plan = ordered(plan, ["i0", "i1"], lead=None)
    plan = plan.model_copy(update={"lead": "i0"})
    move = earn_breathing_page([("news", 9), ("watching", 8)], run=text_run(plan, by_id))
    assert move.params["because"] == "rows"


def test_a_rundown_edition_refuses_even_with_a_long_run() -> None:
    plan, by_id = printed(3000, 3000)
    plan = ordered(plan, ["i1", "i0"], lead="i0")
    move = earn_breathing_page([("read", 2)], rundown=True, run=text_run(plan, by_id))
    assert move.on is False
    assert why(move) == "rundown"


def test_no_run_at_all_states_zero_rather_than_nothing() -> None:
    move = earn_breathing_page([("news", 1)])
    assert move.on is False
    assert (move.params["run_words"], move.params["run_articles"]) == (0, 0)


def test_the_record_states_the_breather_as_one_of_its_four_moves() -> None:
    plan, by_id = printed(900, 1800, 1900)
    plan = ordered(plan, ["i1", "i2", "i0"], lead="i0")
    art = build_direction(plan, by_id)
    assert [move.code for move in art.moves] == list(ART_ORDER)
    breathing = art.moves[2]
    assert breathing.on is True
    assert breathing.reason.kind == "art"
    assert breathing.reason.params == breathing.params


def test_the_feature_mode_is_what_makes_an_article_full() -> None:
    plan, by_id = printed(1800, 1800)
    plan = ordered(plan, ["i0", "i1"], lead="i0")
    preview = plan.model_copy(
        update={
            "features": [
                feature.model_copy(update={"mode": "preview"}) for feature in plan.features
            ]
        }
    )
    assert text_run(preview, by_id) is None
