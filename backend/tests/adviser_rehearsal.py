"""Test-only offline adviser rehearsal: synthetic menu, real compose, replay and proof helpers.

This module builds a real synthetic edition/menu from the product editor and runs the existing
plan/compose/critic path for the baseline and advised branches. The contract validator, sealed
record and outcome evidence live in `adviser_rehearsal_contract`; shape checks live in
`adviser_rehearsal_shapes`. No database, network, model, prompt, API, writer or schema exists.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.facts import ItemFacts
from app.curated.editor.edition_plan import (
    PlanVariant,
    _lead_reason,
    _placements,
    make_plan,
    make_plan_set,
)
from app.curated.editor.lead import LeadChoice, eligible_leads
from app.curated.editor.modes import minutes
from app.curated.editor.types import EditError, Edition, Placement
from app.curated.errors import Refusal
from app.curated.flow.placement_errors import ExhibitPlateTooTall, FlowError, PageUnsettable
from app.curated.styles import load_style
from app.services.curated_compose import CuratedFailure, CuratedPlans, compose_plans, stored_plans
from app.services.jcs import jcs_bytes
from app.services.reader_plan import PlanWire, wire_artifacts
from tests.adviser_rehearsal_contract import (
    PROPOSAL_DIGEST,
    SCOPE_DIGEST,
    Delivery,
    Verdict,
    absent_record,
    deliver,
    digest,
    late_outcome,
    merge_patch,
    outcome_entry,
    seal_record,
    validate_proposal,
)
from tests.adviser_rehearsal_shapes import (
    OutcomeLog,
    outcome_errors,
    reason_errors,
    record_errors,
)
from tests.curated_editor_fixtures import edition as make_edition
from tests.curated_editor_fixtures import facts as make_facts

FIXTURES = Path(__file__).parent / "fixtures" / "adviser_rehearsal"

__all__ = [
    "FIXTURES",
    "PROPOSAL_DIGEST",
    "SCOPE_DIGEST",
    "Compilation",
    "Delivery",
    "OutcomeLog",
    "Paper",
    "Verdict",
    "World",
    "absent_record",
    "build_empty_world",
    "build_world",
    "compile_advised",
    "compile_baseline",
    "compile_outcome_entry",
    "compile_record",
    "deliver",
    "digest",
    "fixture_documents",
    "late_outcome",
    "load_json",
    "merge_patch",
    "outcome_entry",
    "outcome_errors",
    "papers_equal",
    "read_recorded_proposal",
    "reason_errors",
    "record_errors",
    "seal_record",
    "validate_proposal",
]


@dataclass(frozen=True)
class Paper:
    plans: CuratedPlans
    stored: dict[str, dict[str, Any]]
    page_bytes: dict[str, bytes]
    wire: dict[str, dict[int, PlanWire]]


@dataclass(frozen=True)
class Compilation:
    paper: Paper
    outcome: str
    reason_code: str
    params: dict[str, Any]
    realized_lead: str | None
    attempts: tuple[str, ...]
    fallback: bool


@dataclass(frozen=True)
class World:
    style: Any
    edition: Edition
    facts: dict[str, ItemFacts]
    baseline_plan: Any
    placements: tuple[Placement, ...]
    choices: tuple[LeadChoice, ...]
    option_items: dict[str, str]
    option_placements: dict[str, Placement]
    option_features: dict[str, dict[str, Any]]
    scope: dict[str, Any]
    scope_digest: str
    baseline_option: str | None


def load_json(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def fixture_documents() -> dict[str, Any]:
    return {
        "scope": load_json("scope-a.json"),
        "baseline": load_json("fixture-baseline.json"),
        "alternative": load_json("fixture-recorded-alternative.json"),
        "outcomes": load_json("outcome-evidence-examples.json"),
        "probes": load_json("refusal-probes.json"),
    }


def read_recorded_proposal() -> dict[str, Any]:
    return copy.deepcopy(load_json("fixture-recorded-alternative.json")["proposal"])


def _synthetic_edition(
    *,
    title_words: int = 0,
    edition_id: str = "ed-1",
    day: Any = None,
) -> tuple[Edition, dict[str, ItemFacts]]:
    pool = []
    for index, item_minutes in enumerate((6, 9, 4, 7, 3, 5), 1):
        title = f"Title {index}"
        if index == 1 and title_words:
            title = " ".join(["word"] * title_words)
        pool.append(
            make_facts(
                f"i{index}",
                minutes=item_minutes,
                words=600,
                source=f"src{index}",
                creator=f"Writer {index}",
                outlet=f"Outlet {index}",
                title=title,
            )
        )
    kwargs: dict[str, Any] = {"source_desks": {f"src{n}": "news" for n in range(1, 7)}}
    if day is not None:
        kwargs["day"] = day
    day_edition = make_edition(*pool, **kwargs)
    if edition_id != day_edition.edition_id:
        day_edition = replace(day_edition, edition_id=edition_id)
    return day_edition, {item.item_id: item for item in day_edition.pool}


def _empty_edition() -> tuple[Edition, dict[str, ItemFacts]]:
    only = make_facts(
        "e1",
        kind="event",
        minutes=10,
        words=200,
        source="src1",
        creator="Writer",
        outlet="Outlet",
        title="An event notice",
    )
    day_edition = make_edition(only, source_desks={"src1": "news"})
    return day_edition, {item.item_id: item for item in day_edition.pool}


def _world_from(style: Any, day: Edition, facts: dict[str, ItemFacts]) -> World:
    baseline_plan = make_plan(
        day,
        cut_rule=style.body_cut,
        words_per_minute=style.words_per_minute,
        style=style,
    )
    placements = tuple(_placements(baseline_plan, facts))
    choices = eligible_leads(placements) if placements else ()
    placement_by_item = {placement.item.item_id: placement for placement in placements}
    desk_by_item = {
        item_id: desk.desk_id for desk in baseline_plan.desks for item_id in desk.item_ids
    }
    option_items: dict[str, str] = {}
    option_placements: dict[str, Placement] = {}
    option_features: dict[str, dict[str, Any]] = {}
    menu = []
    for rank, choice in enumerate(choices, 1):
        option_id = f"opt-{rank:02d}"
        placement = placement_by_item[choice.item_id]
        features = {
            "weight": placement.weight,
            "minutes": minutes(placement.item),
            "mode": placement.mode,
            "kind": placement.item.kind,
            "desk": desk_by_item[placement.item.item_id],
            "rule": choice.reason.params["rule"],
        }
        option_items[option_id] = choice.item_id
        option_placements[option_id] = placement
        option_features[option_id] = features
        menu.append({"option_id": option_id, "baseline_rank": rank, "features": features})
    fixture_scope = load_json("scope-a.json")["scope_document"]
    scope = {
        "contract": fixture_scope["contract"],
        "decision_kind": fixture_scope["decision_kind"],
        "captured_inputs": {
            "paper_scope": "fixture-paper-a",
            "local_date": day.date.isoformat(),
            "facts_schema": SCHEMA_VERSION,
            "style_revision": f"{style.name}@{style.version}",
            "capture_ref": "fixture-captured-a",
        },
        "policy": copy.deepcopy(fixture_scope["policy"]),
        "menu": menu,
        "features_schema": copy.deepcopy(fixture_scope["features_schema"]),
    }
    item_to_option = {item_id: option_id for option_id, item_id in option_items.items()}
    baseline_option = (
        item_to_option.get(baseline_plan.lead) if baseline_plan.lead is not None else None
    )
    return World(
        style=style,
        edition=day,
        facts=facts,
        baseline_plan=baseline_plan,
        placements=placements,
        choices=choices,
        option_items=option_items,
        option_placements=option_placements,
        option_features=option_features,
        scope=scope,
        scope_digest=digest(scope),
        baseline_option=baseline_option,
    )


def build_world(
    style: Any = None,
    *,
    title_words: int = 0,
    edition_id: str = "ed-1",
    day: Any = None,
) -> World:
    chosen = style if style is not None else load_style()
    day_edition, facts = _synthetic_edition(title_words=title_words, edition_id=edition_id, day=day)
    return _world_from(chosen, day_edition, facts)


def build_empty_world(style: Any = None) -> World:
    chosen = style if style is not None else load_style()
    day_edition, facts = _empty_edition()
    return _world_from(chosen, day_edition, facts)


def paper_from_plans(plans: CuratedPlans) -> Paper:
    stored = stored_plans(plans)
    page_bytes = {frame: jcs_bytes(document) for frame, document in stored.items()}
    wire = {frame: wire_artifacts(document) for frame, document in stored.items()}
    return Paper(plans=plans, stored=stored, page_bytes=page_bytes, wire=wire)


def papers_equal(left: Paper, right: Paper) -> bool:
    if left.page_bytes != right.page_bytes:
        return False
    if left.wire.keys() != right.wire.keys():
        return False
    for frame in left.wire:
        if left.wire[frame].keys() != right.wire[frame].keys():
            return False
        for slice_n in left.wire[frame]:
            if left.wire[frame][slice_n] != right.wire[frame][slice_n]:
                return False
    return True


def compile_baseline(world: World) -> Paper:
    plan_set = make_plan_set(
        world.edition,
        cut_rule=world.style.body_cut,
        words_per_minute=world.style.words_per_minute,
        style=world.style,
    )
    plans = compose_plans(
        style=world.style,
        editorial=plan_set.variants[0].plan,
        facts=world.facts,
        variants=plan_set.variants,
        goodbye="",
    )
    return paper_from_plans(plans)


def compile_advised(
    world: World,
    option_id: str,
    *,
    compose: Any = compose_plans,
) -> Paper:
    placement = world.option_placements[option_id]
    advised_plan = make_plan(
        world.edition,
        cut_rule=world.style.body_cut,
        words_per_minute=world.style.words_per_minute,
        style=world.style,
        lead_override=placement,
    )
    lead_reason = _lead_reason(advised_plan, world.facts)
    incumbent = PlanVariant(
        plan=advised_plan,
        axis="incumbent",
        reason=lead_reason,
        lead_reason=lead_reason,
    )
    plans = compose(
        style=world.style,
        editorial=advised_plan,
        facts=world.facts,
        variants=(incumbent,),
        goodbye="",
    )
    return paper_from_plans(plans)


def refusal_cause(error: Exception) -> str:
    if isinstance(error, CuratedFailure):
        reason = error.reason
        params = reason.get("params")
        if isinstance(params, Mapping):
            return str(params.get("error", "value"))
        return "value"
    if isinstance(error, (ExhibitPlateTooTall, PageUnsettable)):
        return error.code
    if isinstance(error, FlowError):
        return "flow"
    if isinstance(error, EditError):
        return "edit"
    if isinstance(error, Refusal):
        return "refused"
    return "value"


def compile_record(
    world: World,
    record: Mapping[str, Any],
    baseline_paper: Paper,
    *,
    compose: Any = compose_plans,
    cache: dict[str, Paper] | None = None,
) -> Compilation:
    reason = record["reason"]
    if record["status"] != "accepted":
        return Compilation(
            paper=baseline_paper,
            outcome="baseline",
            reason_code=reason["code"],
            params=copy.deepcopy(dict(reason["params"])),
            realized_lead=world.baseline_option,
            attempts=(),
            fallback=False,
        )
    preferred = record["accepted_order"][0]
    try:
        if compose is compose_plans and cache is not None and preferred in cache:
            paper = cache[preferred]
        else:
            paper = compile_advised(world, preferred, compose=compose)
            if compose is compose_plans and cache is not None:
                cache[preferred] = paper
    except ValueError as error:
        cause = refusal_cause(error)
        params = {
            "decision_kind": "lead",
            "option": preferred,
            "baseline_option": world.baseline_option,
            "cause": cause,
        }
        return Compilation(
            paper=baseline_paper,
            outcome="fallback_baseline",
            reason_code="editor.advice_fallback_baseline",
            params=params,
            realized_lead=world.baseline_option,
            attempts=(preferred,),
            fallback=True,
        )
    return Compilation(
        paper=paper,
        outcome="compiled_as_advised",
        reason_code="editor.advice_accepted",
        params=copy.deepcopy(dict(reason["params"])),
        realized_lead=preferred,
        attempts=(preferred,),
        fallback=False,
    )


def compile_outcome_entry(
    scope: Mapping[str, Any],
    scope_digest: str,
    record: Mapping[str, Any],
    compilation: Compilation,
) -> dict[str, Any]:
    return outcome_entry(
        scope,
        scope_digest,
        record,
        record["proposal_digest"],
        "compile",
        compilation.outcome,
        compilation.reason_code,
        compilation.params,
    )
