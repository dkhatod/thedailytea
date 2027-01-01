"""The section, group and block-width owners are style rows, not literal ids.

C1 proves three data-only knobs with the same engine: renaming a section id, replacing the
rundown groups, and changing the block-width token change the composed plan with no code edit.
The base style's rows stay the existing owner of the current corpus bytes.
"""

from __future__ import annotations

import copy
import json
from typing import Any

from app.curated.contracts.sections import group_of_kind
from app.curated.contracts.style import Style
from app.curated.editor.order import rundown
from app.curated.flow.returned_pairings import with_returned
from app.curated.styles import load_style, style_document
from app.services.curated_compose import compose_plans, stored_plans
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_fixture import EDITIONS, load_editions, load_facts


def _fixture(key: str):
    """One fixture edition and its facts."""
    edition = next(one for one in load_editions() if one.edition_id == EDITIONS[key])
    return edition, load_facts()


def _stored(style: Style, key: str) -> dict[str, Any]:
    edition, facts_of_day = _fixture(key)
    plans = compose_plans(style=style, editorial=edition, facts=facts_of_day)
    return stored_plans(plans)


def test_renaming_section_ids_in_style_rows_changes_only_the_plan_sections() -> None:
    """A section id is data: notices and album resolve through their style role."""
    document = copy.deepcopy(style_document())
    for old, new in (("notices", "briefs"), ("album", "records"), ("end", "closing")):
        section = document["sections"].pop(old)
        section["section_id"] = new
        document["sections"][new] = section
        for rule in document["section_rules"]:
            if rule["section_id"] == old:
                rule["section_id"] = new
    style = Style.model_validate(document)
    base = _stored(load_style(), "heavy")
    moved = _stored(style, "heavy")
    base_sections = {page["section"] for plan in base.values() for page in plan["pages"]}
    moved_sections = {page["section"] for plan in moved.values() for page in plan["pages"]}
    assert {"notices", "album", "end"} <= base_sections
    assert {"briefs", "records", "closing"} <= moved_sections
    assert moved_sections.isdisjoint({"notices", "album", "end"})


def test_style_rundown_groups_change_the_editor_and_returned_pairing_groups() -> None:
    """One group registry in style rows drives the editor's rows and flow's returned rows."""
    document = copy.deepcopy(style_document())
    document["rundown_groups"] = [
        {"group_id": "reading", "kinds": ["article", "event"]},
        {"group_id": "screening", "kinds": ["video", "episode"]},
        {"group_id": "hearing", "kinds": ["album", "track", "podcast"]},
    ]
    style = Style.model_validate(document)
    assert group_of_kind(style.rundown_groups, "video") == "screening"
    items = [
        facts("a", kind="article", extent="excerpt", minutes=1, source="s1"),
        facts("v", kind="video", extent="excerpt", minutes=1, source="s2"),
        facts("m", kind="album", extent="excerpt", minutes=1, source="s3"),
    ]
    plan = edit(edition(*items), style=style)
    assert {group.group_id for group in plan.rundown} == {"reading", "screening", "hearing"}
    result = with_returned(style, plan, {item.item_id: item for item in items}, ["v"])
    assert any(group.group_id == "screening" and "v" in group.item_ids for group in result)
    # why: the shared fallback keeps style-less editor tests on one registry · C1 dedupe
    groups = rundown(items, [], [], [])
    assert {group.group_id for group in groups} == {"read", "watch", "listen"}


def test_block_width_token_changes_the_plan_from_tokens_only() -> None:
    """The one named block width drives the rundown block and the wide-frame threshold."""
    base_style = load_style()
    assert base_style.tokens.block_px == 520
    document = copy.deepcopy(style_document())
    document["tokens"]["block_px"] = 420
    style = Style.model_validate(document)
    assert style.tokens.block_px == 420
    base = _stored(base_style, "heavy")
    moved = _stored(style, "heavy")
    assert json.dumps(moved, sort_keys=True) != json.dumps(base, sort_keys=True)
    widths = lambda plans: {  # noqa: E731 - one reading, two plans
        primitive["w_px"]
        for page in plans["a4"]["pages"]
        for primitive in page["primitives"]
        if (primitive.get("group_id") or "").startswith("rundown")
    }
    assert 520 in widths(base)
    assert 420 in widths(moved) and 520 not in widths(moved)
