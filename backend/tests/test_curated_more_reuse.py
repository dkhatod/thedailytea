"""The More back page cache is bounded, request-scoped and keyed on every input it reads."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import Any, cast

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.flow.furniture import more as more_mod
from app.curated.flow.furniture import more_paging
from app.curated.flow.furniture.more import more_pages
from app.curated.flow.keyed import Keyed
from app.curated.flow.more_entries import MoreEntries, collect_more
from app.curated.runtime import memo as memo_mod
from tests.test_curated_more import CUTS, FRAMES, STYLE, _plan
from tests.test_curated_more_paging_memo import _unit


def _number(key: str, ids: tuple[str, ...]) -> LedgerNumber:
    return LedgerNumber(
        key=key,
        value=float(len(ids)),
        unit="items",
        sitting_minutes=30,
        item_ids=ids,
        destination="More",
    )


def _entries(plan: Any, by_id: dict[str, Any]) -> MoreEntries:
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    left = {"desk.news.left": _number("desk.news.left", ("r1",))}
    return collect_more(
        plan,
        by_id,
        Ledger(numbers={**left, **spilled}),
        printed=frozenset({"a1"}),
        spilled=spilled,
        style=STYLE,
    )


def _fresh(
    plan: Any, by_id: dict[str, Any], entries: MoreEntries, *, frame: Any = None, **kw: Any
) -> Any:
    return more_pages(STYLE, plan, by_id, entries, frame or FRAMES["a4"], CUTS, **kw)


def test_a_repeated_more_back_page_is_built_once_and_returns_a_fresh_list() -> None:
    plan, by_id = _plan()
    entries = _entries(plan, by_id)
    rebuilt = _entries(plan, by_id)
    assert rebuilt is not entries
    with memo_mod.use_memo() as memo:
        first = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS)
        second = more_pages(STYLE, plan, by_id, rebuilt, FRAMES["a4"], CUTS)
        assert first == second
        assert first is not second
        assert memo.hits["more"] == 1
        assert memo.misses["more"] == 1
        cast(Any, first).append("tamper")
        third = more_pages(STYLE, plan, by_id, rebuilt, FRAMES["a4"], CUTS)
        assert third == second
        assert memo.hits["more"] == 2
        assert memo.misses["more"] == 1


def test_a_changed_more_input_misses_and_answers_the_fresh_page() -> None:
    plan, by_id = _plan()
    entries = _entries(plan, by_id)
    changed = replace(
        entries,
        entries=(replace(entries.entries[0], title="Another headline"), *entries.entries[1:]),
    )
    changed_plan = plan.model_copy(update={"coming_up": ["r1"]})
    changed_desk = plan.model_copy(
        update={"desks": [plan.desks[0].model_copy(update={"name": "Other desk"}), *plan.desks[1:]]}
    )
    expected_changed = _fresh(plan, by_id, changed)
    expected_plan = _fresh(changed_plan, by_id, entries)
    expected_desk = _fresh(changed_desk, by_id, entries)
    expected_first = _fresh(plan, by_id, entries, first=9)
    expected_colophon = _fresh(plan, by_id, entries, colophon_page=3)
    expected_frame = _fresh(plan, by_id, entries, frame=FRAMES["phone"])
    with memo_mod.use_memo() as memo:
        base = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS)
        assert memo.hits["more"] == 0
        assert more_pages(STYLE, plan, by_id, changed, FRAMES["a4"], CUTS) == expected_changed
        assert more_pages(STYLE, changed_plan, by_id, entries, FRAMES["a4"], CUTS) == expected_plan
        assert more_pages(STYLE, changed_desk, by_id, entries, FRAMES["a4"], CUTS) == expected_desk
        assert (
            more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS, first=9) == expected_first
        )
        assert (
            more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS, colophon_page=3)
            == expected_colophon
        )
        phone = FRAMES["phone"]
        assert more_pages(STYLE, plan, by_id, entries, phone, CUTS) == expected_frame
        assert memo.misses["more"] == 7
        assert memo.hits["more"] == 0
        assert base == _fresh(plan, by_id, entries)


def test_the_more_key_names_every_input_the_page_reads() -> None:
    plan, by_id = _plan()
    entries = _entries(plan, by_id)
    assert entries.counts and entries.entries
    base = more_mod._more_key(
        STYLE, plan, by_id, entries, FRAMES["a4"], CUTS, first=1, colophon_page=0
    )
    assert (
        more_mod._more_key(
            STYLE, plan, by_id, _entries(plan, by_id), FRAMES["a4"], CUTS, first=1, colophon_page=0
        )
        == base
    )
    first = entries.entries[0]
    number = _number("item.r1.more", ("r1",))
    changed = {
        "style": more_mod._more_key(
            STYLE.model_copy(update={"name": "another"}), plan, by_id, entries, FRAMES["a4"], CUTS
        ),
        "cuts": more_mod._more_key(STYLE, plan, by_id, entries, FRAMES["a4"], dict(CUTS)),
        "facts": more_mod._more_key(STYLE, plan, dict(by_id), entries, FRAMES["a4"], CUTS),
        "frame": more_mod._more_key(STYLE, plan, by_id, entries, FRAMES["a4"].model_copy(), CUTS),
        "plan.coming_up": more_mod._more_key(
            STYLE,
            plan.model_copy(update={"coming_up": ["r1"]}),
            by_id,
            entries,
            FRAMES["a4"],
            CUTS,
        ),
        "plan.desks": more_mod._more_key(
            STYLE,
            plan.model_copy(
                update={
                    "desks": [plan.desks[0].model_copy(update={"name": "Other"}), *plan.desks[1:]]
                }
            ),
            by_id,
            entries,
            FRAMES["a4"],
            CUTS,
        ),
        "entry.item_id": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(entries, entries=(replace(first, item_id="r2"),)),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.desk_id": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(entries, entries=(replace(first, desk_id="world"),)),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.source_id": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(entries, entries=(replace(first, source_id="src9"),)),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.title": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(entries, entries=(replace(first, title="Other"),)),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.source": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(entries, entries=(replace(first, source="Other"),)),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.length.text": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(
                entries, entries=(replace(first, length=replace(first.length, text="12 min")),)
            ),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.length.numbers": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(
                entries,
                entries=(replace(first, length=Keyed("12 min", (number,))),),
            ),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.reason.kind": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(
                entries,
                entries=(
                    replace(first, reason=first.reason.model_copy(update={"kind": "layout"})),
                ),
            ),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.reason.code": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(
                entries,
                entries=(
                    replace(first, reason=first.reason.model_copy(update={"code": "article.cut"})),
                ),
            ),
            FRAMES["a4"],
            CUTS,
        ),
        "entry.reason.params": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(
                entries,
                entries=(
                    replace(
                        first,
                        reason=first.reason.model_copy(
                            update={"params": {**first.reason.params, "rank": 99}}
                        ),
                    ),
                ),
            ),
            FRAMES["a4"],
            CUTS,
        ),
        "entries.counts": more_mod._more_key(
            STYLE,
            plan,
            by_id,
            replace(
                entries,
                counts=(
                    entries.counts[0].model_copy(update={"value": entries.counts[0].value + 1}),
                    *entries.counts[1:],
                ),
            ),
            FRAMES["a4"],
            CUTS,
        ),
        "first": more_mod._more_key(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS, first=9),
        "colophon_page": more_mod._more_key(
            STYLE, plan, by_id, entries, FRAMES["a4"], CUTS, colophon_page=3
        ),
    }
    for name, other in changed.items():
        assert other != base, f"the More key ignores {name}"


def test_the_more_store_keeps_one_set_and_refuses_an_oversize(monkeypatch: Any) -> None:
    page = SimpleNamespace(primitives=[object()])
    with memo_mod.use_memo() as memo:
        memo.remember_more("a", ("entry",), memo_mod.pages_bytes([page]))
        memo.remember_more("b", ("entry",), memo_mod.pages_bytes([page]))
        assert list(memo.more) == ["b"]
        assert cast(Any, memo)._stores["more"].bytes > 0
        monkeypatch.setattr(memo_mod, "MAX_MORE_BYTES", 1)
        memo.remember_more("c", ("entry",), memo_mod.pages_bytes([page]))
        assert "c" not in memo.more
        assert list(memo.more) == ["b"]
        memo.remember_more("b", ("entry",), memo_mod.pages_bytes([page]))
        assert not memo.more
        assert cast(Any, memo)._stores["more"].bytes == 0


def test_short_spans_that_cannot_reach_the_fill_floor_skip_balanced_measurement(
    monkeypatch: Any,
) -> None:
    units = [_unit(10) for _ in range(60)]
    head = _unit(0)
    continued = _unit(0)
    calls: list[tuple[int, int]] = []
    real = more_paging._balanced_span

    def counting(span: Any, start: int, end: int, per_column: int, columns: int) -> Any:
        calls.append((start, end))
        return real(span, start, end, per_column, columns)

    monkeypatch.setattr(more_paging, "_balanced_span", counting)
    planned = more_paging.paginate(units, head, continued, 100, 100, 2, 100, 0, floor=0.85)
    assert planned is not None and len(planned) == 3
    assert calls
    assert not [(start, end) for start, end in calls if end < len(units) and end - start <= 5]
