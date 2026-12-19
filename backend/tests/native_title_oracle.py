"""The native-title oracle: every item with titles.native prints its title on its page.

Shared by the real-night compositions oracle and the page-part mutation proofs so one contract
answers both: each distinct native title an item on a page carries prints once on that page, and
no vertical title prints on a page whose own items do not state it.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan


def _native_titles(item: ItemFacts) -> set[str]:
    return {one.titles.native for one in item.entries if one.titles.native}


def _norm(text: str) -> str:
    return "".join(text.split())


def native_title_problems(plan: PagePlan, facts: Mapping[str, ItemFacts]) -> list[str]:
    """Every placement violation the native-title contract names, as readable strings."""
    problems: list[str] = []
    for page in plan.pages:
        if not page.desk or page.role != "body":
            continue
        ids: list[str] = []
        for primitive in page.primitives:
            item_id = primitive.item_id
            if item_id and item_id in facts and item_id not in ids:
                ids.append(item_id)
        expected = {_norm(title) for item_id in ids for title in _native_titles(facts[item_id])}
        printed = [
            _norm("".join(line.text for line in primitive.lines))
            for primitive in page.primitives
            if primitive.writing_mode == "vertical"
        ]
        where = f"{page.desk or page.role} p{page.n}"
        for title in sorted(expected):
            count = printed.count(title)
            if count == 0:
                problems.append(f"{where}: missing native title {title}")
            elif count > 1:
                problems.append(f"{where}: duplicate native title {title} ({count})")
        for text in printed:
            if text and text not in expected:
                problems.append(f"{where}: vertical title {text} unowned by the page")
    return problems
