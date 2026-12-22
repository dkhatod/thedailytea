"""Proof 3 static contract: one press clock, no wall reads in decisions, no client clock."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from app.main import create_app
from tests.test_main import make_settings

APP = Path(__file__).resolve().parents[1] / "app"

DECISION_MODULES = (
    "worker.py",
    "worker_jobs.py",
    "api/v1/editions.py",
    "api/v1/schedules.py",
    "api/v1/account.py",
    "api/v1/papers.py",
    "api/v1/home.py",
    "api/v1/onboarding.py",
    "api/v1/sources.py",
    "services/paper_status.py",
    "services/schedules.py",
    "services/account.py",
    "services/account_timezone.py",
    "services/paper_creation.py",
    "services/onboarding.py",
    "services/onboarding_prepare.py",
    "services/curated_preview.py",
    "services/compose.py",
    "services/edition_day.py",
    "services/edition_header.py",
    "services/scheduler.py",
    "services/jobs.py",
    "services/sources.py",
    "core/paper_status.py",
    "core/schedule.py",
    "core/scheduler_policy.py",
    "repositories/editions.py",
    "repositories/edition_lookup.py",
    "repositories/edition_detail.py",
    "repositories/home.py",
    "repositories/scheduled_jobs.py",
)

# why: audited non-press clocks are auth/OAuth/throttle/fetch/dev/metadata, never decisions · proof3
AUDITED_WALL_CLOCKS = frozenset(
    {
        "core/auth/sessions.py",
        "core/auth/provider.py",
        "plugins/fullstory.py",
        "repositories/connections.py",
        "services/connections.py",
        "services/throttle.py",
        "services/recipe_desk.py",
        "services/recipe_preview.py",
        "curated/probes/review.py",
        "curated/probes/editors_read.py",
        "fetch/budget.py",
    }
)


def _wall_calls(relative: str) -> list[str]:
    tree = ast.parse((APP / relative).read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == "utcnow":
            found.append(f"{relative}:{node.lineno} utcnow()")
        elif isinstance(func, ast.Attribute) and func.attr in {"now", "today"}:
            owner = func.value
            if isinstance(owner, ast.Name) and owner.id in {"datetime", "date"}:
                found.append(f"{relative}:{node.lineno} {owner.id}.{func.attr}()")
            elif isinstance(owner, ast.Attribute) and owner.attr == "datetime":
                found.append(f"{relative}:{node.lineno} {owner.attr}.{func.attr}()")
    return found


def test_decision_modules_never_read_the_wall_clock() -> None:
    offenders: list[str] = []
    for relative in DECISION_MODULES:
        offenders.extend(_wall_calls(relative))
    assert offenders == [], "decision modules must use the Clock port: " + ", ".join(offenders)


def test_wall_clock_reads_survive_only_in_the_audited_non_press_modules() -> None:
    offenders: set[str] = set()
    for path in sorted(APP.rglob("*.py")):
        relative = path.relative_to(APP).as_posix()
        if relative in DECISION_MODULES or relative == "services/clock.py":
            continue
        if _wall_calls(relative):
            offenders.add(relative)
    assert offenders <= AUDITED_WALL_CLOCKS, sorted(offenders - AUDITED_WALL_CLOCKS)


def test_decision_sql_never_uses_database_now_for_a_decision() -> None:
    forbidden = (
        "services/scheduler.py",
        "services/account_timezone.py",
        "services/paper_status.py",
        "repositories/home.py",
        "repositories/scheduled_jobs.py",
        "repositories/paper_status.py",
    )
    offenders = [
        relative
        for relative in forbidden
        if "now()" in (APP / relative).read_text(encoding="utf-8")
    ]
    assert offenders == [], offenders


def test_openapi_carries_the_additive_clock_fields_and_no_client_clock_input() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    assert set(schemas["PaperOut"]["properties"]) == {
        "id",
        "name",
        "timezone",
        "as_of",
        "today",
    }
    assert "local_date" in schemas["EditionSummary"]["properties"]
    assert "local_date" in schemas["EditionDetailResponse"]["properties"]
    assert "as_of" in schemas["PaperStatusOut"]["properties"]
    home = spec["paths"]["/v1/profiles/{profile_id}/home"]["get"]
    assert home["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/HomeObservationResponse"
    }
    serialized = json.dumps(spec)
    for path, operations in spec["paths"].items():
        for method, operation in operations.items():
            for parameter in operation.get("parameters", []):
                name = str(parameter.get("name", "")).lower()
                assert name not in {"clock", "now", "as_of", "today"}, (
                    path,
                    method,
                    parameter,
                )
    assert "X-Clock" not in serialized and "clock-" not in serialized
