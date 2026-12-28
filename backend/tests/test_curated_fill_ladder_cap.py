"""Later fill rungs stop once the desk page cap refuses one."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from app.curated.flow import fill_ladder

BODY = "body"


def _paper(end: int, pages: int) -> Any:
    return SimpleNamespace(
        pages=[
            SimpleNamespace(n=n, primitives=[SimpleNamespace(item_id=BODY, group_id="body:1")])
            for n in range(1, pages + 1)
        ],
        printed_bodies={BODY: SimpleNamespace(end_block=end)},
    )


def _run(monkeypatch: Any, cap: int, shares: dict[int, float]) -> list[int]:
    asked: list[int] = []
    monkeypatch.setattr(
        fill_ladder,
        "_fill_openings",
        lambda _style, _paper, tried: {} if tried else {BODY: [7, 8, 9, 4]},
    )
    monkeypatch.setattr(
        fill_ladder,
        "_fill_kept",
        lambda _p, _b, _a, moves, _s: shares.get(next(iter(moves.values()))),
    )
    monkeypatch.setattr(fill_ladder, "_desk_page_cap", lambda *_: cap)
    before = _paper(5, 1)
    papers = {7: _paper(7, 2), 4: _paper(4, 1)}
    nothing: Any = None

    def again(caps: Any = None) -> Any:
        end = (caps or {}).get(BODY, 0)
        asked.append(end)
        return papers.get(end, before)

    fill_ladder._fill_settled(nothing, nothing, {BODY: 5}, before, again, set())
    return asked


def test_a_later_rung_past_the_cap_skips_the_other_later_rungs(monkeypatch: Any) -> None:
    assert _run(monkeypatch, 1, {}) == [7, 4]


def test_a_later_rung_without_a_cap_rejection_still_walks_on(monkeypatch: Any) -> None:
    assert _run(monkeypatch, 2, {8: 0.95}) == [7, 8]
