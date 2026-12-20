"""Pacing direction permission: rows provenance, ordered still/head offers and refusals."""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import ArtMove, DeskPlan, TextRun
from app.curated.contracts.editorial import Reason as ReasonModel
from app.curated.contracts.facts import BodyBlock
from app.curated.editor import PRESETS
from app.curated.editor.direction import earn_breathing_page, text_run
from app.curated.editor.longread import body_words
from tests.curated_editor_fixtures import drawn_picture, edit, edition, facts, legacy_picture

FULL = PRESETS["Print"]


def code_of(move: ArtMove) -> str:
    return move.reason.code


def still(item_id: str, *, w: int = 2400, h: int = 1600, words: int = 900):
    item = facts(item_id, words=words, minutes=max(1, words // 200))
    return item.model_copy(
        update={
            "picture": drawn_picture(
                url=f"https://example.test/{item_id}.jpg",
                kind="photograph",
                size=(w, h),
            )
        }
    )


def desk(
    desk_id: str,
    *,
    name: str | None = None,
    features: tuple[str, ...] = (),
    briefs: tuple[str, ...] = (),
    rows: tuple[str, ...] = (),
) -> DeskPlan:
    return DeskPlan(
        desk_id=desk_id,
        name=name or desk_id.title(),
        format="briefing",
        item_ids=list(features) + list(briefs) + list(rows),
        features=list(features),
        briefs=list(briefs),
        rows=list(rows),
        usual_minutes=0,
        given_minutes=0,
        reasons=[ReasonModel(kind="editor", code="desk.test")],
    )


def run_of_ids(ids: tuple[str, ...], words: int) -> TextRun:
    return TextRun(articles=len(ids), words=words, first=ids[0], last=ids[-1], ids=ids)


def with_decision(plan, *, desks=(), run=None, lead=None):
    updates = {"desks": list(desks), "text_run": run}
    if lead is not None:
        updates["lead"] = lead
    return plan.model_copy(update=updates)


def breathing(plan, by_id):
    return earn_breathing_page(plan, by_id, run=plan.text_run)


def rows_setup(first_a=None, extra=None):
    a_ids = ("a1", "a2", "a3", "a4", "a5", "a6", "a7", "a8")
    b_ids = ("b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8")
    first = first_a if first_a is not None else facts("a1", words=100)
    pool = [
        *([first] if not isinstance(first, list) else first),
        *[facts(item_id, words=100) for item_id in a_ids[1:]],
        *[facts(item_id, words=100) for item_id in b_ids],
        facts("lead", words=100),
        *(extra or []),
    ]
    by_id = {item.item_id: item for item in pool}
    run = run_of_ids(
        (*a_ids, *b_ids), sum(body_words(by_id[item_id]) for item_id in (*a_ids, *b_ids))
    )
    return by_id, a_ids, b_ids, run


def test_rows_earn_only_a_still_from_the_intersected_run_and_two_desks() -> None:
    by_id, a_ids, b_ids, run = rows_setup(first_a=still("a1", words=100))
    plan = with_decision(
        edit(edition(*list(by_id.values()), preset=FULL)),
        desks=[desk("news", features=a_ids), desk("watching", features=b_ids)],
        run=run,
        lead="lead",
    )
    move = breathing(plan, by_id)
    assert move.on is True
    assert move.params == {
        "because": "rows",
        "slot": "news",
        "before": 8,
        "after": 8,
        "form": "still",
    }
    assert move.reason.params == move.params


def test_rows_win_over_a_long_text_run_when_both_are_earned() -> None:
    a_ids = ("a1", "a2", "a3", "a4", "a5", "a6", "a7", "a8")
    b_ids = ("b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8")
    pool = [
        still("a1", words=1900),
        *[facts(item_id, words=100) for item_id in a_ids[1:]],
        facts("b1", words=1900),
        *[facts(item_id, words=100) for item_id in b_ids[1:]],
    ]
    by_id = {item.item_id: item for item in pool}
    run = run_of_ids(
        (*a_ids, *b_ids), sum(body_words(by_id[item_id]) for item_id in (*a_ids, *b_ids))
    )
    plan = with_decision(
        edit(edition(*pool, preset=FULL)),
        desks=[desk("news", features=a_ids), desk("watching", features=b_ids)],
        run=run,
    )
    move = breathing(plan, by_id)
    assert move.params["because"] == "rows"


def test_rows_without_a_lawful_still_do_not_fall_back_to_text_or_quote() -> None:
    quote = BodyBlock(kind="quote", text=" ".join(["word"] * 20), words=20, by="Ana Ruiz")
    one = facts("a1", words=100).model_copy(update={"body": [quote, *facts("a1", words=100).body]})
    by_id, a_ids, b_ids, run = rows_setup(first_a=one)
    plan = with_decision(
        edit(edition(*list(by_id.values()), preset=FULL)),
        desks=[desk("news", features=a_ids), desk("watching", features=b_ids)],
        run=run,
    )
    move = breathing(plan, by_id)
    assert move.on is False
    assert move.reason.code == "art.breathing_page_refused"
    assert move.params["because"] == "rows"
    assert move.params["why"] == "no_printable_form"


def test_rows_immediate_successor_includes_an_empty_desk() -> None:
    by_id, a_ids, b_ids, run = rows_setup(first_a=still("a1", words=100))
    plan = with_decision(
        edit(edition(*list(by_id.values()), preset=FULL)),
        desks=[
            desk("news", features=a_ids),
            desk("empty", features=()),
            desk("watching", features=b_ids),
        ],
        run=run,
    )
    move = breathing(plan, by_id)
    assert move.params.get("because") != "rows"


def test_a_lawful_still_outranks_a_commercial_decoy_and_keeps_still_permission() -> None:
    decoy = still("a1", w=4000, h=4000, words=1300)
    decoy = decoy.model_copy(update={"title": "Deals under $50", "deck": "Where to buy"})
    pool = [still("b1", w=1200, h=1000, words=1300), decoy]
    by_id = {item.item_id: item for item in pool}
    plan = with_decision(
        edit(edition(*pool, preset=FULL)),
        desks=[],
        run=run_of_ids(("b1", "a1"), 2600),
    )
    move = breathing(plan, by_id)
    assert move.on is True
    assert move.params["because"] == "text_run"
    assert move.params["form"] == "still"
    assert "item_id" not in move.params


def test_only_a_commercial_still_with_a_lawful_text_head_uses_the_head() -> None:
    decoy = still("b1", w=4000, h=4000, words=1300).model_copy(
        update={"title": "Deals under $50", "deck": "Where to buy"}
    )
    head = facts("a1", words=1300)
    pool = [head, decoy]
    by_id = {item.item_id: item for item in pool}
    plan = with_decision(
        edit(edition(*pool, preset=FULL)),
        desks=[],
        run=run_of_ids(("b1", "a1"), 2600),
    )
    move = breathing(plan, by_id)
    assert move.on is True
    assert move.params["form"] == "opener"


def test_joint_text_permission_omits_form_and_round_trips() -> None:
    pool = [still("a1", words=1300), facts("b1", words=1300)]
    by_id = {item.item_id: item for item in pool}
    plan = with_decision(
        edit(edition(*pool, preset=FULL)),
        desks=[],
        run=run_of_ids(("a1", "b1"), 2600),
    )
    move = breathing(plan, by_id)
    assert move.on is True
    assert move.params == {
        "because": "text_run",
        "slot": "a1",
        "articles": 2,
        "words": 2600,
    }
    assert "form" not in move.params
    loaded = ArtMove.model_validate_json(move.model_dump_json())
    assert loaded == move


def test_a_commercial_head_alone_refuses_with_the_commerce_reason() -> None:
    head = facts("b1", words=1300).model_copy(
        update={"title": "Deals under $50", "deck": "Where to buy"}
    )
    pool = [facts("a1", words=1300), head]
    by_id = {item.item_id: item for item in pool}
    plan = with_decision(
        edit(edition(*pool, preset=FULL)),
        desks=[],
        run=run_of_ids(("a1", "b1"), 2600),
    )
    move = breathing(plan, by_id)
    assert move.on is False
    assert move.reason.code == "art.commerce"
    assert move.params == {"why": "commerce", "item_id": "b1"}


def test_text_run_ignores_a_non_dominant_negative_as_a_still() -> None:
    wide = still("a1", w=1771, h=726, words=1300)
    pool = [wide, facts("b1", words=1300)]
    by_id = {item.item_id: item for item in pool}
    plan = with_decision(
        edit(edition(*pool, preset=FULL)),
        desks=[],
        run=run_of_ids(("a1", "b1"), 2600),
    )
    move = breathing(plan, by_id)
    assert move.on is True
    assert move.params["form"] == "opener"


def test_text_run_threshold_is_two_articles_and_2600_words() -> None:
    for sizes, ids, expected in [
        ((1300, 1299), ("a1", "b1"), False),
        ((1300, 1300), ("a1", "b1"), True),
        ((5000,), ("a1",), False),
    ]:
        pool = [
            facts(ids[0], words=sizes[0]),
            *[facts(i, words=sizes[n]) for n, i in enumerate(ids) if n],
        ]
        by_id = {item.item_id: item for item in pool}
        words = sum(sizes)
        plan = with_decision(
            edit(edition(*pool, preset=FULL)),
            desks=[],
            run=run_of_ids(ids, words),
        )
        move = breathing(plan, by_id)
        if expected:
            assert move.on is True
        else:
            assert move.on is False
            assert move.params["why"] == "no_dense_run"


def desk_plan(desk_id: str, count: int, ids: tuple[str, ...]) -> DeskPlan:
    return DeskPlan(
        desk_id=desk_id,
        name=desk_id.title(),
        format="briefing",
        item_ids=list(ids),
        features=list(ids[:count]),
        usual_minutes=0,
        given_minutes=0,
        reasons=[Reason(kind="editor", code="desk.test")],
    )


def test_a_breathing_page_turns_on_between_two_dense_sections() -> None:
    ids = tuple(f"a{n}" for n in range(9)) + tuple(f"b{n}" for n in range(8)) + ("c0",)
    picture = drawn_picture(url="https://example.test/a0.jpg", kind="photograph", size=(2400, 1600))
    pool = [
        facts(item_id, words=100).model_copy(
            update={"picture": picture if item_id == "a0" else None}
        )
        for item_id in ids
    ]
    by_id = {item.item_id: item for item in pool}
    plan = edit(edition(*pool, preset=PRESETS["Print"])).model_copy(
        update={
            "desks": [
                desk_plan("news", 9, ids[:9]),
                desk_plan("watching", 8, ids[9:17]),
                desk_plan("listening", 1, ids[17:]),
            ],
            "text_run": TextRun(articles=25, words=2500, first="a0", last="c0", ids=ids),
            "lead": "lead",
        }
    )
    move = earn_breathing_page(plan, by_id)
    assert move.on is True
    assert code_of(move) == "art.breathing_page"
    assert move.params == {
        "because": "rows",
        "slot": "news",
        "before": 9,
        "after": 8,
        "form": "still",
    }


def test_a_breathing_page_is_refused_when_no_two_sections_are_dense() -> None:
    ids = tuple(f"a{n}" for n in range(5)) + tuple(f"b{n}" for n in range(6)) + ("c0", "c1")
    pool = [facts(item_id, words=100) for item_id in ids]
    by_id = {item.item_id: item for item in pool}
    plan = edit(edition(*pool, preset=PRESETS["Print"])).model_copy(
        update={
            "desks": [
                desk_plan("read", 5, ids[:5]),
                desk_plan("watch", 6, ids[5:11]),
                desk_plan("listen", 2, ids[11:]),
            ],
            "text_run": None,
            "lead": "lead",
        }
    )
    move = earn_breathing_page(plan, by_id)
    assert move.on is False
    assert code_of(move) == "art.breathing_page_refused"
    assert move.params["why"] == "no_dense_run"
    assert move.params["before"] == 5
    assert move.params["after"] == 6


def test_a_breathing_page_is_refused_on_a_rundown_edition() -> None:
    pool = [facts(item_id, words=100) for item_id in ("a0", "a1")]
    by_id = {item.item_id: item for item in pool}
    plan = edit(edition(*pool, preset=PRESETS["Print"])).model_copy(
        update={"kind": "rundown", "lead": None, "features": []}
    )
    move = earn_breathing_page(plan, by_id)
    assert move.on is False
    assert move.params["why"] == "rundown"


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


def test_a_run_s_dominant_still_is_an_ordered_offer_with_its_head() -> None:
    plan, by_id, run = run_of(
        facts("i0", words=900), dominant("i1", 1400), facts("i2", words=1900, minutes=9)
    )
    plan = plan.model_copy(update={"text_run": run, "lead": "i0", "order": ["i0", "i1", "i2"]})
    move = earn_breathing_page(plan, by_id, run=run)
    assert move.on is True
    assert "form" not in move.params


def test_a_still_alone_earns_still_permission_and_a_quote_is_no_form() -> None:
    blank = facts("i2", words=1900, minutes=9).model_copy(update={"title": "  "})
    plan, by_id, run = run_of(facts("i0", words=900), dominant("i1", 1400), blank)
    plan = plan.model_copy(update={"text_run": run, "lead": "i0", "order": ["i0", "i1", "i2"]})
    move = earn_breathing_page(plan, by_id, run=run)
    assert move.params["form"] == "still"
    one = facts("i1", words=900, minutes=4)
    block = BodyBlock(kind="quote", text=" ".join(["word"] * 20), words=20, by="Ana Ruiz")
    one = one.model_copy(update={"body": [block, *one.body]})
    quoted_plan, quoted_by, quoted_run = run_of(facts("i0", words=900), one, blank)
    quoted_plan = quoted_plan.model_copy(
        update={"text_run": quoted_run, "lead": "i0", "order": ["i0", "i1", "i2"]}
    )
    refused = earn_breathing_page(quoted_plan, quoted_by, run=quoted_run)
    assert refused.on is False
    assert refused.params["why"] == "no_printable_form"


def test_the_next_article_s_own_head_is_the_ordered_form_without_a_still() -> None:
    plan, by_id, run = run_of(
        facts("i0", words=900), facts("i1", words=1800), facts("i2", words=1900, minutes=9)
    )
    plan = plan.model_copy(update={"text_run": run, "lead": "i0", "order": ["i0", "i1", "i2"]})
    move = earn_breathing_page(plan, by_id, run=run)
    assert move.on is True
    assert move.params["form"] == "opener"


def test_a_run_with_no_form_at_all_is_not_printable() -> None:
    blank = facts("i2", words=1900, minutes=9).model_copy(update={"title": "  "})
    plan, by_id, run = run_of(facts("i0", words=900), facts("i1", words=1800), blank)
    plan = plan.model_copy(update={"text_run": run, "lead": "i0", "order": ["i0", "i1", "i2"]})
    move = earn_breathing_page(plan, by_id, run=run)
    assert move.on is False
    assert move.params["why"] == "no_printable_form"
    assert move.reason.code == "art.breathing_page_refused"


def test_an_earned_run_with_no_form_is_refused_with_its_own_code() -> None:
    blank = facts("i2", words=1900, minutes=9).model_copy(update={"title": ""})
    plan, by_id, run = run_of(facts("i0", words=900), facts("i1", words=1800), blank)
    plan = plan.model_copy(update={"text_run": run, "lead": "i0", "order": ["i0", "i1", "i2"]})
    move = earn_breathing_page(plan, by_id, run=run)
    assert move.on is False
    assert move.reason.code == "art.breathing_page_refused"


def test_the_record_states_which_form_it_earned() -> None:
    plan, by_id, run = run_of(
        facts("i0", words=900), facts("i1", words=1800), facts("i2", words=1900, minutes=9)
    )
    plan = plan.model_copy(update={"text_run": run, "lead": "i0", "order": ["i0", "i1", "i2"]})
    move = earn_breathing_page(plan, by_id, run=run)
    assert move.on is True
    assert move.params["form"] == "opener"
