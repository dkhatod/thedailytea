"""One typed authority for printed ids, before and after pages exist."""

from __future__ import annotations

from types import SimpleNamespace

from app.curated.flow.printed import PrintedIds
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts


def test_sections_own_head_rows_filler_features_and_pairings() -> None:
    plan = edit(edition(facts("a"), facts("b"), facts("c"), facts("d")))
    plan = (
        plan.model_copy(
            update={
                "pairings": [SimpleNamespace(item_ids=("d",))],
            }
        )
        if hasattr(plan, "pairings")
        else plan
    )
    sections = [
        SimpleNamespace(
            head=(SimpleNamespace(item_id="a"),),
            items=(SimpleNamespace(item_id="b"),),
            pages=SimpleNamespace(ids=("c",)),
        )
    ]
    printed = PrintedIds.of_sections(sections, plan)
    for item_id in ("a", "b", "c"):
        assert printed.includes(item_id)
    assert printed.adding(("d",)).includes("d")
    assert not printed.includes("missing")


def test_pages_are_an_index_free_authority() -> None:
    pages = [
        SimpleNamespace(
            feats=("a",),
            rids=(),
            primitives=(
                SimpleNamespace(group_id="cover:a", item_id="a"),
                SimpleNamespace(group_id="rundown:desk:news:b", item_id="b"),
            ),
        )
    ]
    printed = PrintedIds.of_pages(pages)
    assert printed.includes("a") and printed.includes("b")
