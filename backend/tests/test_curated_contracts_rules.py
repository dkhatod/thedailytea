"""The rules that span two contracts, and the page plan's own bookkeeping.

These are the checks §2.10 asks for: a style prints every body kind, a page's
notes number 1..N in page order, a reference points at a real page, and an
edition prints each item once. Each test names the failure it stops, because a
rule that cannot fail is not a rule.
"""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ValidationError

from app.curated.contracts import page_plan
from app.curated.contracts.editorial import Counts, RundownGroup
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.rules import (
    ContractError,
    check_page_plan,
    check_style_body_kinds,
    check_style_sections,
)
from tests.test_curated_contracts import (
    editorial_plan,
    magazine_style,
    page_plan_document,
)


def _rebuild[T: BaseModel](model: T, update: dict[str, object]) -> T:
    """Rebuild a frozen model so its own rules run again.

    `model_copy(update=...)` skips validation in pydantic v2, so a test that
    wants to prove a model refuses something must build it from its own data.
    """
    rebuilt: T = model.__class__.model_validate(model.model_dump() | update)
    return rebuilt


def test_a_style_that_skips_a_body_kind_is_refused() -> None:
    """Every body kind a source can carry has a block, or the paper clips text."""
    broken = magazine_style().model_copy(update={"body_blocks": {"paragraph": "article-head"}})
    with pytest.raises(ContractError, match="heading"):
        check_style_body_kinds(broken)


def test_a_body_kind_may_not_name_a_missing_block() -> None:
    """A mapping that points at nothing is a silent hole in a page."""
    style_model = magazine_style()
    body = dict(style_model.body_blocks) | {"quote": "missing-block"}
    with pytest.raises(ContractError, match="missing-block"):
        check_style_body_kinds(style_model.model_copy(update={"body_blocks": body}))


def test_a_section_may_not_span_more_columns_than_its_frame_has() -> None:
    """A span is data and must fit the frame it is composed for (§2.10)."""
    style_model = magazine_style()
    sections = dict(style_model.sections)
    sections["article"] = sections["article"].model_copy(update={"span_columns": 5})
    with pytest.raises(ContractError, match="span"):
        check_style_sections(style_model.model_copy(update={"sections": sections}))


def test_a_section_rule_may_not_name_a_missing_section() -> None:
    """The mode-to-section rule is the composer's only map from plan to page."""
    style_model = magazine_style()
    rules = [
        rule.model_copy(update={"section_id": "nowhere"}) for rule in style_model.section_rules
    ]
    with pytest.raises(ContractError, match="nowhere"):
        check_style_sections(style_model.model_copy(update={"section_rules": rules}))


def test_notes_number_from_one_in_page_order() -> None:
    """Page kit §5: notes run 1..N through the edition, in page order."""
    note = page_plan.Primitive(
        type="text",
        x_px=400,
        y_px=136,
        w_px=306,
        h_px=24,
        role="note",
        cut="Newsreader",
        size_px=12,
        line_px=18,
        lines=[page_plan.TextLine(text="You marked Mara Okonkwo as a favourite.", width_px=280)],
        note_n=2,
    )
    plan = page_plan_document()
    first = plan.pages[0]
    pages = [
        first.model_copy(update={"primitives": [*first.primitives, note]}),
        plan.pages[1],
    ]
    with pytest.raises(ContractError, match=r"1\.\.N"):
        check_page_plan(plan.model_copy(update={"pages": pages}))


def test_a_reference_may_not_name_a_missing_page() -> None:
    """`Continued on page N` and contents rows are stored, so they can be checked."""
    plan = page_plan_document()
    first = plan.pages[0].model_copy(update={"refs": {"a1": 9}})
    broken = plan.model_copy(update={"pages": [first, plan.pages[1]]})
    with pytest.raises(ContractError, match="page 9"):
        check_page_plan(broken)


def test_a_page_plan_is_valid_once_its_bookkeeping_holds() -> None:
    """The positive control: the same plan passes when nothing is stored wrong."""
    check_page_plan(page_plan_document())


def test_pages_number_from_one_without_a_gap() -> None:
    """A gap in the numbers would print a wrong folio, and the checker cannot see it."""
    plan = page_plan_document()
    with pytest.raises(ValidationError, match=r"1\.\.N"):
        _rebuild(plan, {"pages": [Page(n=2, role="body", slack_px=0)]})


def test_an_item_may_not_print_twice() -> None:
    """Page kit §1: every item is a feature, a pairing line, or a rundown row."""
    plan = editorial_plan()
    with pytest.raises(ValidationError, match="twice"):
        _rebuild(
            plan,
            {
                "rundown": [RundownGroup(group_id="read", item_ids=["a1"])],
                "counts": Counts(features=1, rundown=1),
            },
        )


def test_a_pairing_that_is_not_a_feature_is_refused() -> None:
    """A pairing hangs off a feature; the editor decides it, the composer places it."""
    from app.curated.contracts.editorial import Pairing

    with pytest.raises(ValidationError, match="not a feature"):
        _rebuild(
            editorial_plan(),
            {"pairings": [Pairing(feature_id="a9", heading_kind="creator", item_ids=["a2"])]},
        )


def test_facts_carry_no_favourite() -> None:
    """§2.10: a favourite is a reader relation, so it lives in the editorial plan."""
    assert "favourite" not in ItemFacts.model_fields
