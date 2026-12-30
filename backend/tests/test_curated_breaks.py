"""The break facts: which paragraph boundaries a preview may end on, and how good.

Each never-rule and each preference has a red case (a body where the rule changes the
answer) and a preserve case (a body where it must not). The corpus test states the
distribution on the owner's real days; it skips in a clone without them, and it prints
ids and counts only, never a word of an item.
"""

from __future__ import annotations

import json
import statistics
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.curated.contracts.breaks import (
    MIN_WORDS_BEFORE,
    SCORE_TOPIC_SHIFT,
    Break,
    state_breaks,
)
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.words import MAX_READING_MINUTES, READING_WORDS_PER_MINUTE, reading_minutes
from tests.curated_picture_fixtures import stated_picture

WPM = READING_WORDS_PER_MINUTE


def para(words: int, end: str = ".") -> BodyBlock:
    """A paragraph of exactly `words` words that ends with `end`."""
    text = " ".join(["word"] * (words - 1)) + " end"
    return BodyBlock(kind="paragraph", text=f"{text}{end}")


def body(*blocks: BodyBlock) -> list[BodyBlock]:
    return list(blocks)


def factual(*blocks: BodyBlock) -> tuple[Break, ...]:
    return state_breaks(body(*blocks), words_per_minute=WPM)


def scores(breaks: tuple[Break, ...]) -> dict[int, int]:
    """The score of each break, keyed by the paragraph ordinal it falls after.

    It counts one paragraph per break, so it reads a body where every paragraph yields
    exactly one break — the bodies it is used on, where each paragraph is the same length.
    """
    seen: dict[int, int] = {}
    for ordinal, break_ in enumerate(breaks, 1):
        seen[ordinal] = break_.score
    return seen


def codes(break_: Break) -> set[str]:
    return {reason.code for reason in break_.reasons}


def stated(break_: Break) -> list[dict[str, object]]:
    """The reasons as plain data, so a test can compare them to a literal."""
    return [{"code": reason.code, "params": dict(reason.params)} for reason in break_.reasons]


# --- never-rule: only after a paragraph -------------------------------------------


def test_a_cut_never_falls_after_a_list_a_code_block_or_a_quotation() -> None:
    """Only a paragraph can end a preview: a list, code block or quote is never a cut."""
    blocks = body(
        para(80),
        BodyBlock(kind="list", items=["a b c"]),
        BodyBlock(kind="code", text="print('word')"),
        BodyBlock(kind="quote", text="word " * 80),
        para(80),
        para(200),
    )
    breaks = factual(*blocks)
    after = {break_.after_block for break_ in breaks}
    assert after == {0, 4}, "only the two paragraphs may end a preview"
    for break_ in breaks:
        assert blocks[break_.after_block].kind == "paragraph"


def test_a_cut_never_falls_after_an_image_or_a_heading() -> None:
    blocks = body(
        para(80),
        BodyBlock(kind="image", picture=stated_picture(url="https://example.test/a.jpg")),
        BodyBlock(kind="heading", text="Subhead", level=2),
        para(80),
        para(200),
    )
    assert {break_.after_block for break_ in factual(*blocks)} == {0, 3}


# --- never-rule: not after a colon ------------------------------------------------


def test_a_paragraph_that_ends_with_a_colon_is_not_a_break() -> None:
    red = factual(para(80, end=":"), para(200))
    assert red == (), "a paragraph that opens onto a list or a quote is not a cut"

    preserve = factual(para(80), para(200))
    assert len(preserve) == 1


def test_a_colon_inside_the_paragraph_does_not_refuse_the_break() -> None:
    text = ("word " * 79) + "one: two."
    blocks = body(BodyBlock(kind="paragraph", text=text), para(200))
    assert [break_.after_block for break_ in factual(*blocks)] == [0]


# --- never-rule: not before 60 words ----------------------------------------------


def test_a_cut_before_sixty_words_is_refused() -> None:
    blocks = body(para(MIN_WORDS_BEFORE - 1), para(200))
    assert factual(*blocks) == ()


def test_a_cut_at_sixty_words_is_kept() -> None:
    blocks = body(para(MIN_WORDS_BEFORE), para(200))
    breaks = factual(*blocks)
    assert [break_.words_before for break_ in breaks] == [MIN_WORDS_BEFORE]


# --- a body with nothing to continue ----------------------------------------------


def test_a_body_with_no_legal_break_returns_nothing() -> None:
    """Short bodies and colon-led openings are the flow's cue to refuse the slot."""
    assert factual() == ()
    assert factual(para(80)) == (), "a cut needs words after it"
    assert factual(para(20), para(20), para(20)) == ()
    assert factual(para(80, end=":")) == ()


def test_a_break_needs_words_after_it_not_just_blocks() -> None:
    blocks = body(
        para(80), BodyBlock(kind="image", picture=stated_picture(url="https://example.test/a.jpg"))
    )
    assert factual(*blocks) == ()


# --- measure: words before, minutes after -----------------------------------------


def test_words_before_and_minutes_after_are_measured_from_the_blocks() -> None:
    blocks = body(para(120), para(250))
    (break_,) = state_breaks(blocks, words_per_minute=100)
    assert break_.words_before == 120
    assert break_.minutes_after == 3, "a part minute still spends a minute"


def test_long_remainders_are_capped_at_the_reading_ceiling() -> None:
    blocks = body(para(120), para(MAX_READING_MINUTES * 1000))
    (break_,) = state_breaks(blocks, words_per_minute=100)
    assert break_.minutes_after == MAX_READING_MINUTES


def test_the_house_speed_agrees_with_the_reading_rule_the_facts_already_state() -> None:
    """The speed is a parameter here and a constant in `words`; the two must agree."""
    for words_after in (1, 100, 238, 239, 476, 10_000, MAX_READING_MINUTES * WPM + 1):
        blocks = body(para(80), para(words_after))
        (break_,) = state_breaks(blocks, words_per_minute=WPM)
        expected = reading_minutes(words_after) or MAX_READING_MINUTES
        assert break_.minutes_after == expected, words_after


def test_a_non_positive_reading_speed_is_refused() -> None:
    with pytest.raises(ValueError):
        state_breaks(body(para(80), para(80)), words_per_minute=0)


# --- preference: a change of subject, never a fixed ordinal -------------------------


def test_no_fixed_ordinal_bonus_remains() -> None:
    """The old 2-4 paragraph bonus opposed the owner's endings; no break states it."""
    blocks = body(*(para(80) for _ in range(6)))
    found = scores(factual(*blocks))
    assert found[1] == found[2] == found[3] == found[4] == found[5]
    assert not any("paragraph_ordinal" in codes(b) for b in factual(*blocks))


def test_a_topic_shift_is_a_scored_reason() -> None:
    """A paragraph that turns away from the next one earns the scored shift reason."""
    blocks = body(
        BodyBlock(kind="paragraph", text="alpha beta gamma delta. " * 20, words=80),
        BodyBlock(kind="paragraph", text="alpha beta gamma quiet. " * 20, words=80),
        BodyBlock(kind="paragraph", text="harbour lantern marble quiet. " * 20, words=80),
    )
    found = next(
        break_ for break_ in state_breaks(blocks, words_per_minute=WPM) if break_.after_block == 1
    )
    shift = [reason for reason in found.reasons if reason.code == "topic_shift"]
    assert shift and float(shift[0].params["before"]) > 0.05
    assert found.score >= 2 * SCORE_TOPIC_SHIFT


# --- preference: before a subhead --------------------------------------------------


def test_a_break_before_a_subhead_scores_more() -> None:
    plain = body(para(80), para(200))
    with_head = body(para(80), BodyBlock(kind="heading", text="Next", level=2), para(200))
    assert state_breaks(with_head, words_per_minute=WPM)[0].score > (
        state_breaks(plain, words_per_minute=WPM)[0].score
    )
    assert {"code": "before_subhead", "params": {"level": 2}} in stated(
        state_breaks(with_head, words_per_minute=WPM)[0]
    )


def test_a_picture_between_the_paragraph_and_the_subhead_keeps_the_preference() -> None:
    blocks = body(
        para(80),
        BodyBlock(kind="image", picture=stated_picture(url="https://example.test/a.jpg")),
        BodyBlock(kind="heading", text="N", level=2),
        para(200),
    )
    assert "before_subhead" in codes(state_breaks(blocks, words_per_minute=WPM)[0])


def test_a_break_before_ordinary_prose_gets_no_subhead_bonus() -> None:
    assert "before_subhead" not in codes(
        state_breaks(body(para(80), para(200)), words_per_minute=WPM)[0]
    )


# --- preference: an ended thought, and its three penalties -------------------------


def test_a_full_stop_outscores_a_dash_an_ellipsis_and_an_open_quote() -> None:
    ends = {
        "full_stop": ".",
        "dash": "\u2014",
        "ellipsis": "\u2026",
        "dots": "...",
        "open_quote": 'say it "and then',
    }
    found = {
        name: factual(para(80, end=end), para(200))[0]
        for name, end in ends.items()
        if name != "open_quote"
    }
    for name, break_ in found.items():
        if name == "full_stop":
            continue
        assert break_.score < found["full_stop"].score, f"{name} must score below a full stop"
        assert "ends_thought" in codes(found["full_stop"])
        assert "ends_thought" not in codes(break_)


def test_each_penalty_states_its_own_reason() -> None:
    dash = state_breaks(body(para(80, end="\u2014"), para(200)), words_per_minute=WPM)[0]
    assert "ends_dash" in codes(dash)
    ellipsis = state_breaks(body(para(80, end="\u2026"), para(200)), words_per_minute=WPM)[0]
    assert "ends_ellipsis" in codes(ellipsis)
    quoted = state_breaks(body(para(80, end='he said "go'), para(200)), words_per_minute=WPM)[0]
    assert "open_quote" in codes(quoted)
    assert quoted.score < state_breaks(body(para(80), para(200)), words_per_minute=WPM)[0].score


def test_an_open_quotation_is_penalised_and_not_refused() -> None:
    """Extraction mangles quotes, so the rule lowers the score instead of losing the body."""
    blocks = body(para(80, end='he said "go'), para(200))
    assert len(factual(*blocks)) == 1


def test_a_balanced_quotation_is_not_penalised() -> None:
    text = ("word " * 78) + 'he said "go" and left.'
    quoted = state_breaks(
        body(BodyBlock(kind="paragraph", text=text), para(200)), words_per_minute=WPM
    )[0]
    plain = state_breaks(body(para(80), para(200)), words_per_minute=WPM)[0]
    assert quoted.score == plain.score
    assert "open_quote" not in codes(quoted)


def test_a_curly_open_quote_is_penalised() -> None:
    blocks = body(para(80, end="\u201cand then"), para(200))
    assert "open_quote" in codes(state_breaks(blocks, words_per_minute=WPM)[0])


# --- penalty: stopping in front of what the paragraph hung off ---------------------


def test_a_break_in_front_of_a_list_a_code_block_or_a_quotation_scores_less() -> None:
    for kind in ("list", "code", "quote"):
        hanging = body(
            para(80),
            BodyBlock(kind=kind, text="x", items=["x"] if kind == "list" else []),
            para(200),
        )
        break_ = state_breaks(hanging, words_per_minute=WPM)[0]
        plain = state_breaks(body(para(80), para(200)), words_per_minute=WPM)[0]
        assert break_.score < plain.score, kind
        assert {"code": "hangs_open", "params": {"kind": kind}} in stated(break_)


def test_a_break_in_front_of_another_paragraph_is_not_penalised() -> None:
    assert "hangs_open" not in codes(
        state_breaks(body(para(80), para(200)), words_per_minute=WPM)[0]
    )


# --- the shape of the answer -------------------------------------------------------


def test_breaks_stay_in_body_order_and_do_not_change_between_calls() -> None:
    blocks = body(*(para(70) for _ in range(8)))
    first = state_breaks(blocks, words_per_minute=WPM)
    second = state_breaks(list(blocks), words_per_minute=WPM)
    assert first == second
    assert [b.after_block for b in first] == sorted(b.after_block for b in first)
    assert [b.words_before for b in first] == sorted(b.words_before for b in first)


def test_a_break_with_no_merit_and_no_fault_still_states_why() -> None:
    """Every break says something, so a reader of the plan is never told "just because"."""
    blocks = body(*(para(80, end="") for _ in range(6)), para(200))
    plain = [break_ for break_ in factual(*blocks) if break_.score == 0]
    assert plain, "a body of unpunctuated paragraphs has a scoreless break"
    for break_ in plain:
        assert codes(break_) == {"plain_boundary"}


def test_every_reason_carries_a_scalar_param() -> None:
    blocks = body(para(80, end="\u2014"), BodyBlock(kind="heading", text="H", level=2), para(200))
    for break_ in state_breaks(blocks, words_per_minute=WPM):
        assert break_.reasons, "a scored break states why"
        for reason in break_.reasons:
            assert reason.code and reason.code == reason.code.lower()
            for value in reason.params.values():
                assert isinstance(value, (str, int, float, bool)), (reason.code, value)


def test_the_break_is_a_plain_frozen_value() -> None:
    break_ = state_breaks(body(para(80), para(200)), words_per_minute=WPM)[0]
    assert isinstance(break_.score, int)
    # Breaks moved into the frozen facts contract, so Pydantic refuses the mutation
    # with its own error; the value is still immutable.
    with pytest.raises((AttributeError, ValidationError)):
        break_.score = 1  # type: ignore[misc]


# --- the owner's real days ---------------------------------------------------------

CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "real"


def _articles() -> list[tuple[str, ItemFacts]]:
    """Every reading article in the open corpus, as (day, facts), one row per item.

    An item can sit in two captured days, so the row is keyed by its id; a reading article
    is an `article` whose body prints prose, which is the material a preview cuts.
    """
    found: dict[str, tuple[str, ItemFacts]] = {}
    for path in sorted(CORPUS.glob("*.json")):
        day = json.loads(path.read_text())
        for item in day["items"]:
            source = str(item.get("source") or "")
            published = item.get("published_at")
            facts = build_facts(
                StoredVersion(
                    item_id=str(item["item_id"]),
                    version_id=str(item["version_id"]),
                    source_id=f"src-{source}",
                    plugin_id=str(item["plugin"]),
                    type=str(item.get("kind") or "article"),
                    payload=item.get("payload") or {},
                    title=item.get("title"),
                    url=item.get("url"),
                    published_at=datetime.fromisoformat(published) if published else None,
                    outlet=source or None,
                )
            )
            if facts.kind != "article":
                continue
            if not any(block.kind == "paragraph" for block in facts.body):
                continue
            found.setdefault(facts.item_id, (path.stem, facts))
    return list(found.values())


@pytest.mark.skipif(
    not CORPUS.is_dir(),
    reason=f"the private corpus is not in this clone ({CORPUS}); harness-local/ is untracked",
)
def test_real_bodies_never_break_where_the_rules_forbid() -> None:
    """The never-rules are the contract; the distribution is what the flow will meet."""
    articles = _articles()
    assert articles, "the corpus is present but holds no reading article"
    counts: list[int] = []
    best_words: list[int] = []
    unreachable: dict[str, int] = {}
    for day, facts in articles:
        breaks = state_breaks(facts.body, words_per_minute=WPM)
        counts.append(len(breaks))
        if not breaks:
            unreachable[day] = unreachable.get(day, 0) + 1
            continue
        best_words.append(max(breaks, key=lambda b: b.score).words_before)
        for break_ in breaks:
            block = facts.body[break_.after_block]
            assert block.kind == "paragraph", "a cut must end on a paragraph"
            assert not block.text.rstrip().endswith(":"), "a cut must not follow a colon"
            assert break_.words_before >= MIN_WORDS_BEFORE
            assert 1 <= break_.minutes_after <= MAX_READING_MINUTES
            later = facts.body[break_.after_block + 1 :]
            assert any(b.text.strip() or b.items for b in later), "a cut must leave words"

    inside = sum(1 for words in best_words if MIN_WORDS_BEFORE <= words <= 250)
    print(
        f"\nbreak facts on {len(articles)} reading articles: "
        f"{sum(1 for c in counts if c)} with at least one legal break, "
        f"median {statistics.median(counts)} per article, "
        f"best break in 60-250 words for {inside} of {len(best_words)} "
        f"(median best {statistics.median(best_words) if best_words else 0} words), "
        f"{sum(unreachable.values())} with none "
        f"(a short body, or one that opens onto a list): {dict(sorted(unreachable.items()))}"
    )
    assert sum(1 for c in counts if c) >= len(articles) // 2, "most articles must be cuttable"
