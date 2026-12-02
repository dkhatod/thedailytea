"""What one curated edition's record holds: its plans, its rows and its reasons.

An edition row is written once, from a composed paper: `stored_plans` is the page plan per frame
as the contract states it, `composer_plan` is the editorial plan with the judge's summary, and
`item_rows` is what the reader's edition page names. This module derives those documents and
nothing else, so the service that composes the paper never also shapes its record.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # the composed result names this module's inputs, so it cannot be imported
    from app.services.curated_compose import CuratedPlans

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style
from app.curated.editor import GROUP_ORDER, RUNDOWN_GROUPS


def stored_plans(plans: CuratedPlans) -> dict[str, dict[str, object]]:
    """One stored document per frame: the contract's own JSON, nothing added."""
    return {frame_id: plan.model_dump(mode="json") for frame_id, plan in plans.page_plans.items()}


def composer_plan(
    plans: CuratedPlans, left_out: Sequence[Mapping[str, object]] = ()
) -> dict[str, object]:
    """What `editions.composer_plan` holds: the editorial plan, the judge, what it refused.

    The summary is per frame — pages, badness, finding counts by rule, and how many items
    the engine could not read — and never the finding list: the record says what the paper
    costs, and the findings stay the dev tool's (step 3).

    `left_out` is the one thing a curated edition must never swallow: an item the engine
    could not read is named with the reason it was refused, so the omission can be found
    (design, anti-goals: "the edition hides an item with no way to find it").
    """
    refused = len(left_out)
    return {
        "editorial": plans.editorial.model_dump(mode="json"),
        "critic": {
            frame_id: {**summary, "left_out": refused} for frame_id, summary in plans.critic.items()
        },
        "left_out": [dict(entry) for entry in left_out],
    }


def frozen_style(style: Style) -> dict[str, object]:
    """What `editions.frozen_layout` holds for a curated edition: the style it was cut on.

    A legacy edition freezes its layout; a curated edition has no layout to freeze, so it
    freezes the style and the frames that drew it. The record carries no `schema` key, so
    the generated `layout_schema` column stays NULL: a curated edition has no legacy
    layout, and a number there would claim one.
    """
    return {
        "engine": _terms().CURATED,
        "style": {"name": style.name, "version": style.version},
        "frames": [
            {"frame_id": frame.frame_id, "width_px": frame.width_px, "height_px": frame.height_px}
            for frame in style.frames
        ],
    }


def item_rows(
    *, edition_id: uuid.UUID, user_id: uuid.UUID, plans: CuratedPlans
) -> list[dict[str, object]]:
    """One placement-less row per printed item, so reads and the article reader work.

    The plan draws the page; the row is what `item_reads.mark` and the article reader join
    (`edition_items` + `item_versions`). It carries no page and no placement column at all,
    because a row without a page is not a placement (ADR-0089 §5).

    `section_key` is the plan's own section — the rundown group the item belongs to
    (`read`, `watch`, `listen`, `ahead`) — and `position` its order within that section on
    the edition's own frame. The reasons are the editor's, so a row still says why the
    paper gave the item room.
    """
    sections = _sections(plans.facts)
    versions = {item_id: facts.version_id for item_id, facts in plans.facts.items()}
    reasons = {
        feature.item_id: [_stored_reason(reason) for reason in feature.reasons]
        for feature in plans.editorial.features
    }
    positions: dict[str, int] = {}
    rows: list[dict[str, object]] = []
    for item_id in _printed_items(plans.lead_frame):
        section = sections[item_id]
        position = positions.get(section, 0)
        positions[section] = position + 1
        rows.append(
            {
                "edition_id": edition_id,
                "user_id": user_id,
                "section_key": section,
                "position": position,
                "item_version_id": uuid.UUID(versions[item_id]),
                "display": {},
                "reasons": reasons.get(item_id) or [printed_reason(section)],
            }
        )
    return rows


def printed_reason(section: str) -> dict[str, object]:
    """The reason a listed item carries: the plan printed it in `section`.

    The editor states a *signal* for every feature, and none for the rows it lists
    beside one — a rundown line, a pairing, a notice. `edition_items.reasons` is
    non-empty by CHECK (AGENTS.md: a composer that returns an item without a reason is
    rejected), so such a row states the fact it can prove instead of borrowing a signal
    that did not fire: this section printed it, and no signal decided it.
    """
    return {"kind": "limit", "code": "printed", "params": {"section": section}}


def _sections(facts: Mapping[str, ItemFacts]) -> dict[str, str]:
    """Every item, and the section the paper prints it in.

    The plan's sections are the editor's groups — `read`, `watch`, `listen`, and `ahead`
    for what is still to come — and an item's group is its kind's (`RUNDOWN_GROUPS`, the
    editor's own table). It is not read from `EditorialPlan.rundown`: that list holds the
    items left *over*, so a paper with no rundown row has no groups at all while its
    features still print in one.
    """
    sections: dict[str, str] = {}
    for item_id, item in facts.items():
        sections[item_id] = next(
            (group for group in GROUP_ORDER if item.kind in RUNDOWN_GROUPS[group]), _terms().AHEAD
        )
    return sections


def _printed_items(plan: PagePlan) -> list[str]:
    """The items a page plan prints, in document order, once each."""
    printed: dict[str, None] = {}
    for page in plan.pages:
        for primitive in page.primitives:
            if primitive.item_id is not None:
                printed.setdefault(primitive.item_id, None)
    return list(printed)


def _stored_reason(reason: Any) -> dict[str, object]:
    """One contract reason as the stored shape (`{kind, code, params}`)."""
    return reason.model_dump(mode="json")


def _terms():
    """The composer's shared names, imported late: the compose module imports this one."""
    from app.services import curated_compose

    return curated_compose
