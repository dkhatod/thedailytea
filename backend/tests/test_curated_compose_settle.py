"""The ledger settles by recomposing the paper the search chose, never by searching again.

A settling pass moves the figures a page prints; it does not re-decide the arrangement. Re-running
the walk there cost 86 % of an edition's compositions (measured 30 Nov: 715 compositions for one
front, 660 of them settling passes, twelve searches for the same paper). These tests pin the
mechanism, not the speed: one walk per edition, exactly one composition per settling pass, the same
stated choice, and a deskless plan left on the walk it always took.
"""

from __future__ import annotations

from collections import Counter
from functools import wraps
from typing import Any

import pytest

from app.curated.critic.rhythm import score as rhythm_score
from app.curated.flow import book, settle
from app.curated.probes import review
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

#: The corpus is the owner's private capture; the tests that read it say so and skip without it.
CORPUS_MARK = "the private corpus is not here"

#: The shortest day with departments: two pages of desk paper and a settled ledger.
DESK_DAY = "quiet-2026-11-10-desks"

#: The desk day with published reading: the frame-series test needs cut bodies to decide.
READING_DAY = "live-2026-11-16-desks"


def _counted(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    """Count the walk, the whole-paper compositions, and the settling passes.

    A settling pass is one call to `cut_trace.page_fingerprints` pair: the module reads the paper
    before it settles and again after. Compositions inside `settle_winner` are counted directly,
    so "one composition per pass" is a measured ratio, not an inspection of the source.
    """
    counts: Counter[str] = Counter()
    walked, compose_at, winner = settle.arrange.walked, book._compose_at, book.settle_winner
    fingerprints = book.cut_trace.page_fingerprints

    @wraps(walked)
    def counting_walk(**kwargs: Any) -> Any:
        counts["walks"] += 1
        return walked(**kwargs)

    @wraps(compose_at)
    def counting_compose(*args: Any, **kwargs: Any) -> Any:
        counts["composes"] += 1
        if counts["settling"]:
            counts["settle_composes"] += 1
        return compose_at(*args, **kwargs)

    @wraps(winner)
    def counting_settle(**kwargs: Any) -> Any:
        counts["settling"] += 1
        try:
            return winner(**kwargs)
        finally:
            counts["settling"] -= 1
            counts["settle_calls"] += 1

    @wraps(fingerprints)
    def counting_fingerprints(*args: Any, **kwargs: Any) -> Any:
        counts["fingerprints"] += 1
        return fingerprints(*args, **kwargs)

    monkeypatch.setattr(settle.arrange, "walked", counting_walk)
    monkeypatch.setattr(book, "_compose_at", counting_compose)
    monkeypatch.setattr(book, "settle_winner", counting_settle)
    monkeypatch.setattr(book.cut_trace, "page_fingerprints", counting_fingerprints)
    return counts


def _desk_day() -> tuple[Any, Any, Any]:
    return next(one for one in review.real_day_plans() if one[0] == DESK_DAY)


@pytest.mark.skipif(not review.CORPUS.is_dir(), reason=CORPUS_MARK)
def test_a_settling_pass_composes_the_chosen_paper_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """One walk per edition, and every settling pass costs exactly one composition."""
    counts = _counted(monkeypatch)
    _, plan, pool = _desk_day()
    paper = book.compose(
        style=load_style(),
        plan=plan,
        facts={item.item_id: item for item in pool},
        frame_id="a4",
        judge=rhythm_score,
    )
    assert paper.pages, "the day composed no paper at all"
    # The counters are live: the walk ran and the pass ran, so a zero below would be a dead patch.
    assert counts["walks"] == 1, counts
    assert counts["settle_calls"] == 1, counts
    passes = counts["fingerprints"] // 2
    assert passes >= 1, counts
    assert counts["settle_composes"] == passes, counts
    # Nothing else composes the whole paper: the walk's trials are the rest of the total.
    assert counts["settle_composes"] < counts["composes"], counts


@pytest.mark.skipif(not review.CORPUS.is_dir(), reason=CORPUS_MARK)
def test_a_later_frame_lays_out_the_words_the_print_frame_decided() -> None:
    """One paper, two frames: the sheet decides the words, the phone prints the same ones.

    Rulings D128/D134. The comparison is the printed end block, which is the only figure both
    the reader and the critic read; page counts may differ, the words may not.
    """
    _, plan, pool = next(one for one in review.real_day_plans() if one[0] == READING_DAY)
    facts = {item.item_id: item for item in pool}
    style = load_style()
    sheet = book.compose(style=style, plan=plan, facts=facts, frame_id="a4", judge=rhythm_score)
    decided = book.printed_cut_ends(sheet)
    assert decided, "the sheet printed no cut body to decide"
    phone = book.compose(
        style=style,
        plan=plan,
        facts=facts,
        frame_id="phone",
        judge=rhythm_score,
        cut_ends=decided,
    )
    phone_ends = {item_id: body.end_block for item_id, body in phone.printed_bodies.items()}
    assert set(phone_ends) == set(decided), (phone_ends, decided)
    assert phone_ends == decided, (phone_ends, decided)


@pytest.mark.skipif(not review.CORPUS.is_dir(), reason=CORPUS_MARK)
def test_the_settled_paper_states_the_choice_it_made() -> None:
    """The search's own reason is replayed once, naming every trial it refused."""
    _, plan, pool = _desk_day()
    paper = book.compose(
        style=load_style(),
        plan=plan,
        facts={item.item_id: item for item in pool},
        frame_id="a4",
        judge=rhythm_score,
    )
    chosen = [one for one in paper.findings if one.code == settle.arrange.CHOSEN]
    assert len(chosen) == 1, [one.code for one in paper.findings]
    assert chosen[0].params["name"], chosen[0].params
    assert chosen[0].params["tried"], chosen[0].params


def test_a_deskless_plan_still_settles_through_the_walk(monkeypatch: pytest.MonkeyPatch) -> None:
    """Empty-case falsifier: no departments, no choice — the pinned path must not run.

    The walk is counted live by the tests above; here it must be zero, and the scale walk the
    plan always took must still be the only thing that composes it: one composition per step,
    and nothing at all inside `settle_winner` (this edition states no printed ledger, so there is
    nothing to settle — the empty case of the ledger, not a disabled check).
    """
    counts = _counted(monkeypatch)
    edition = next(one for one in load_editions() if one.edition_id == EDITIONS["reading"])
    paper = book.compose(style=load_style(), plan=edition, facts=load_facts(), frame_id="a4")
    assert paper.pages
    assert counts["walks"] == 0, counts
    steps = len(load_style().fit.scale_steps) or 1
    assert counts["composes"] == steps, counts
    assert counts["settle_composes"] == 0, counts
