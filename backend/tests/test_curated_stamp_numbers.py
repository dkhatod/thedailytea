"""Number stamping skips an empty line and still keys the printed figure."""

from __future__ import annotations

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, TextLine
from app.curated.flow import plan_assemble


def test_stamp_numbers_skips_empty_text_and_keeps_its_key(monkeypatch) -> None:
    text = Primitive.model_construct(
        type="text",
        role="body",
        item_id="i1",
        lines=[TextLine(text="4 min read", width_px=1)],
    )
    empty = Primitive.model_construct(type="rule", role="rule", lines=[], numbers=())
    calls: list[str] = []
    real = plan_assemble._appears

    def spy(value, line, *args):
        calls.append(line)
        return real(value, line)

    monkeypatch.setattr(plan_assemble, "_appears", spy)
    number = LedgerNumber(key="item.i1.printed", value=4, unit="minutes", sitting_minutes=0)
    edition = LedgerNumber(key="edition.read", value=0, unit="minutes", sitting_minutes=0)
    page = Page.model_construct(n=1, role="body", section="body", primitives=[text, empty])
    plan = PagePlan.model_construct(pages=[page])
    ledger = Ledger(numbers={"item.i1.printed": number, "edition.read": edition})
    stamped = plan_assemble._stamp_numbers(plan, ledger)
    assert [one.key for one in stamped.pages[0].primitives[0].numbers] == ["item.i1.printed"]
    assert calls and all(calls)
