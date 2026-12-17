"""The fill ladder runs on the settled paper, and it measures the reader's patience, not paper.

Ruling D32 (1 December 2026): the continuation cap measures how long a reader will stay with
one story, and patience is time, not paper. Two failures made the old rule wrong:

* the ladder measured the paper *before* the ratchet settled it, so it judged a page the
  reader never gets, and on a day whose caps cannot move it never ran at all (measured
  1 December 2026: the phone lead printed 259 words and left 43 % of its last page empty);
* the cap counted pages, and a phone page holds a third of an A4 page, so the same patience
  bought the phone a third of the story on the same morning.

These tests pin the mechanisms on made papers: the order of the settle, the reading gate in
minutes, the refusal that keeps a fill inside the house's patience, and the ladder's reach on
both sides of the ending the paper printed.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from app.curated.flow import compose_settle, fill_ladder, settle_ends
from app.curated.flow.choices import Candidate, Composed
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()

#: The a4 grid's working area (`styles/magazine/tokens.json::grid.a4`): the two numbers the
#: ladder's `_fill` measures its share with.
TOP, FOOT = 107, 1123 - 104

#: One body's editor list, latest first, as the 1 December 2026 lead states it.
ENDINGS = (19, 18, 16, 14, 13, 12, 10, 9, 8)

ITEM = "body-one"


def _share(share: float) -> int:
    """The ink bottom, in px, that fills `share` of the a4 working area."""
    return round(TOP + share * (FOOT - TOP))


def _prim(block: int, bottom: int) -> Any:
    """One printed line of a body, its ink ending at `bottom` px."""
    return SimpleNamespace(
        item_id=ITEM,
        group_id=f"body:{block}",
        role="body",
        block_index=block,
        line_index=0,
        lines=[SimpleNamespace(text="one two")],
        kind="paragraph",
        picture_item_id=None,
        y_px=bottom - 24,
        h_px=24,
    )


def _paper(end: int, words: int, *runs: tuple[int, float]) -> Any:
    """One printed body: `runs` are (page number, the share of the page its ink reaches)."""
    pages = [
        SimpleNamespace(
            n=number,
            primitives=[_prim(end, _share(share))],
            slack_px=round((1 - share) * (FOOT - TOP)),
            air=False,
            section="lead",
            rule=None,
            role="body",
        )
        for number, share in runs
    ]
    record = SimpleNamespace(
        item_id=ITEM,
        frame_id="a4",
        cut_id=f"cut-{end}",
        end_block=end,
        body_words=words,
        label_key="",
        printed_number=SimpleNamespace(value=1),
        total_number=SimpleNamespace(value=2),
        cut=SimpleNamespace(endings=ENDINGS),
    )
    return SimpleNamespace(pages=pages, printed_bodies={ITEM: record}, scale_step=0.0)


#: The paper the editor's own prediction lands on: end 13 over four pages, and a last page
#: with 50 % of its area inked — the shape the 1 December 2026 phone lead printed.
SHORT = _paper(13, 600, (1, 0.95), (2, 0.95), (3, 0.95), (4, 0.50))

#: The end that leaves the last page at its foot: 95 % of the working area.
FULL = _paper(9, 300, (1, 0.95), (2, 0.95))


class Settle:
    """A scripted settle: the frames a compose answers with, and what the ladder asked for."""

    def __init__(self, papers: dict[int, Any], default: Any) -> None:
        self.papers = papers
        self.default = default
        #: Every end the ladder asked this frame to compose, in order.
        self.asked: list[int] = []

    def again(self, caps: Any = None) -> Any:
        end = (caps or {}).get(ITEM)
        if end is None:
            return self.default
        self.asked.append(end)
        return self.papers.get(end, self.default)


def _plan(patience: int | None = None) -> Any:
    """A real editorial plan with one feature, and a ledger that states one figure."""
    plan = next(one for one in load_editions() if one.edition_id == EDITIONS["reading"])
    numbers = {"edition.read": SimpleNamespace(value=42.0)}
    ledger = SimpleNamespace(
        numbers=numbers,
        settle=lambda _words: ledger,
        number=lambda _key: numbers["edition.read"],
    )
    style_cut = plan.features[0]
    return plan.model_copy(
        update={
            "ledger": ledger,
            "features": (
                style_cut.model_copy(
                    update={
                        "item_id": ITEM,
                        "cut": SimpleNamespace(kind="at_break", endings=ENDINGS, end_block=19),
                    }
                ),
            ),
        }
    )


def _facts(plan: Any) -> dict[str, Any]:
    """The plan's own lead as this test's one body: the settle's cost bound reads its body."""
    return {ITEM: load_facts()[plan.lead]}


def test_the_ladder_runs_on_the_settled_paper_and_fills_it(monkeypatch: Any) -> None:
    """D32: the ladder judges the paper the ratchet settled, then fills its last page.

    This settle's cap cannot move (every ending is over the house's patience, so no earlier
    legal end remains — the 1 December case), and the old ladder lived inside the pass that
    only runs once nothing moves. So it never measured anything at all, and the short last
    page stood. The ladder must judge the settled paper (end 13), walk the editor's endings
    outward until one prints a full page, and keep it.
    """
    plan = _plan()
    script = Settle({9: FULL}, SHORT)
    monkeypatch.setattr(
        compose_settle, "_over_patience", lambda _p, _s, bodies: (ITEM,) if bodies else ()
    )
    monkeypatch.setattr(
        compose_settle.cut_trace,
        "lower_caps",
        lambda _p, _f, _s, caps, _bodies, **_kwargs: dict(caps),
    )
    real_openings = settle_ends._fill_openings
    measured: list[int] = []

    def openings(style: Any, paper: Any, tried: set[str]) -> Any:
        measured.append(paper.printed_bodies[ITEM].end_block)
        return real_openings(style, paper, tried)

    #: `fill_ladder` is split out of `settle_ends` and binds `_fill_openings` by value, so the
    #: patch must land on the module that calls it, not on its defining module.
    monkeypatch.setattr(fill_ladder, "_fill_openings", openings)
    #: The search's choice, as `settle_winner` reads it: a candidate exists, so the settle replays
    #: the pinned walk and never composes again (`compose` below is the fallback it does not take).
    winner = Composed(
        paper=SHORT,
        candidate=Candidate(arrangements={}, templates={}, crowns={}, plan=plan),
        step=0.0,
    )
    paper = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=_facts(plan),
        style=STYLE,
        winner=winner,
        compose=lambda *_a, **_k: winner,
        pinned=lambda _plan, _winner, caps: script.again(caps),
    )
    assert measured, "the ladder never measured a paper"
    assert measured[0] == 13, f"the ladder measured an unsettled paper first: {measured}"
    assert script.asked, "the ladder asked for no other ending"
    assert paper.printed_bodies[ITEM].end_block == 9, (
        f"the underfilled page was left underfilled; asked {script.asked}"
    )


def test_the_patience_gate_counts_reading_minutes_not_pages() -> None:
    """D32: the reader's patience is one reading figure, and four pages may sit inside it."""
    style = STYLE
    ceiling = style.body_cut.continuation_max_minutes * style.words_per_minute
    plan = _plan()
    assert (
        compose_settle._over_patience(plan, style, {ITEM: SimpleNamespace(body_words=ceiling)})
        == ()
    )
    assert compose_settle._over_patience(
        plan, style, {ITEM: SimpleNamespace(body_words=ceiling + 1)}
    ) == (ITEM,)


def test_a_fill_may_not_buy_reading_the_house_refuses() -> None:
    """The ladder's own refusal: a move that adds an over-long body is refused, not printed."""
    plan = _plan()
    before = _paper(13, 600, (1, 0.95), (2, 0.50))
    after = _paper(9, 600, (1, 0.95), (2, 0.95))
    kept = settle_ends._fill_kept(plan, before, after, {ITEM: 9}, STYLE)
    assert kept is not None and kept >= 0.9, "the control: inside the patience, the move is kept"
    too_long = (STYLE.body_cut.continuation_max_minutes * STYLE.words_per_minute) + 1
    after.printed_bodies[ITEM] = SimpleNamespace(
        **{**vars(after.printed_bodies[ITEM]), "body_words": too_long}
    )
    assert settle_ends._fill_kept(plan, before, after, {ITEM: 9}, STYLE) is None


def test_the_ladder_reaches_both_sides_of_the_printed_ending() -> None:
    """A page fills by running on or by stopping earlier: both are rungs, nearest first."""
    ends = settle_ends._fill_openings(STYLE, SHORT, set())[ITEM]
    assert ends.index(14) < ends.index(16), f"the deeper rungs must run nearest first: {ends}"
    assert ends.index(12) < ends.index(10), f"the shallower rungs must run nearest first: {ends}"
    assert 19 in ends and 8 in ends, f"the window does not reach the editor's ends: {ends}"
    assert 13 not in ends, "the ending the paper already printed is not a move"
