from datetime import date

import pytest
from pydantic import ValidationError

from app.curated import style_packs, styles
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.facts import ItemFacts
from app.curated.editor.edition_plan import make_plan
from app.curated.editor.types import Edition
from app.curated.flow.book import compose
from app.curated.flow.lead_section import compose_lead
from app.services.composer_record import ComposerBindingError, check_binding
from tests.curated_fixture import load_editions, load_facts


def version(model, value):
    # Dump by alias: `cross.from`/`cross.to` are the wire names the contract validates,
    # while `model_dump()` would write the private field names `from_plane`/`to_plane`.
    return type(model).model_validate({**model.model_dump(by_alias=True), "schema_version": value})


def test_v1_facts_cannot_claim_source_chrome():
    fact = next(iter(load_facts().values())).model_dump()
    fact["schema_version"] = "1"
    fact["body_edits"] = [{"kind": "source_chrome", "text": "image"}]
    with pytest.raises(ValidationError):
        ItemFacts.model_validate(fact)


def test_style_fragment_version_conflict_is_not_overwritten():
    with pytest.raises(ValueError, match="schema_version"):
        style_packs.merge_fragment({"schema_version": "1"}, "blocks", {"schema_version": "3"})


def test_editor_rejects_v1_pool_without_interpreting_facts_version():
    item = version(next(iter(load_facts().values())), "1")
    edition = Edition("e", date(2026, 1, 1), [item], "reader", "arbitrary")
    with pytest.raises(ValueError, match="version"):
        make_plan(edition, cut_rule=HOUSE_RULE)


def test_flow_rejects_each_v1_input_before_drawing():
    style, plan, facts = styles.load_style(), load_editions()[0], load_facts()
    item_id = next(iter(facts))
    for s, p, f in [
        (version(style, "1"), plan, facts),
        (style, version(plan, "1"), facts),
        (style, plan, {**facts, item_id: version(facts[item_id], "1")}),
    ]:
        with pytest.raises(ValueError, match="version"):
            compose(style=s, plan=p, facts=f, cuts={})


def test_lead_only_composition_rejects_each_v1_input():
    style, plan, facts = styles.load_style(), load_editions()[0], load_facts()
    item_id = next(iter(facts))
    for s, p, f in [
        (version(style, "1"), plan, facts),
        (style, version(plan, "1"), facts),
        (style, plan, {**facts, item_id: version(facts[item_id], "1")}),
    ]:
        with pytest.raises(ValueError, match="version"):
            compose_lead(style=s, plan=p, facts=f, cuts={})


def test_curated_binding_matches_all_stored_versions():
    # Facts-keep (23 Nov 2026): the shape facts raise the schema to 4; this re-pin keeps
    # the same law (a stored version must name the current schema and matching fragments)
    # and adds the historical 3 as a refusal, as 2 already was.
    plan = {"editorial": {"schema_version": SCHEMA_VERSION}}
    pages = {"a4": {"schema_version": SCHEMA_VERSION}}
    check_binding(f"curated/{SCHEMA_VERSION}", plan, pages)
    for v, p, pg in [
        ("curated/1", plan, pages),
        (f"curated/{SCHEMA_VERSION}", plan, {}),
        (f"curated/{SCHEMA_VERSION}", plan, {"a4": {"schema_version": "1"}}),
        ("curated/3", plan, pages),
    ]:
        with pytest.raises(ComposerBindingError):
            check_binding(v, p, pg)


def test_facts_versions_accept_only_their_own_edit_kinds():
    fact = next(iter(load_facts().values())).model_dump()
    fact["body_edits"] = [{"kind": "source_chrome", "text": "image"}]
    fact["schema_version"] = "2"
    assert ItemFacts.model_validate(fact).body_edits[0].kind == "source_chrome"
    fact["body_edits"] = [{"kind": "chrome", "text": "image"}]
    fact["schema_version"] = "1"
    assert ItemFacts.model_validate(fact).body_edits[0].kind == "chrome"


async def test_writer_refuses_mismatched_plan_before_any_insert():
    from types import SimpleNamespace
    from typing import cast
    from unittest.mock import AsyncMock

    from app.repositories.editions import EditionWriteRepo
    from app.repositories.page_plans import EditionPagePlanRepo
    from app.services.compose import Composed
    from app.services.edition_publish import write_edition

    writes = SimpleNamespace(insert_edition=AsyncMock())
    composed = SimpleNamespace(
        composer_version="curated/2",
        composer_plan={"editorial": {"schema_version": "3"}},
        page_plans={"a4": {"schema_version": "1"}},
    )
    with pytest.raises(ComposerBindingError):
        # Binding must fail before the writer needs the rest of these interfaces.
        await write_edition(
            cast(EditionWriteRepo, writes),
            cast(Composed, composed),
            page_plans=cast(EditionPagePlanRepo, SimpleNamespace()),
        )
    writes.insert_edition.assert_not_awaited()
