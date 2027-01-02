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
    "curated/contracts/schedule.py",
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
        "repositories/connections.py",
        "services/connections.py",
        "services/throttle.py",
        "services/recipe_desk.py",
        "services/recipe_preview.py",
        "curated/probes/review.py",
        "curated/probes/editors_read.py",
        "fetch/budget.py",
        "thedailytea_sdk/fullstory.py",
    }
)


def _wall_calls_in(path: Path, label: str) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == "utcnow":
            found.append(f"{label}:{node.lineno} utcnow()")
        elif isinstance(func, ast.Attribute) and func.attr in {"now", "today"}:
            owner = func.value
            if isinstance(owner, ast.Name) and owner.id in {"datetime", "date"}:
                found.append(f"{label}:{node.lineno} {owner.id}.{func.attr}()")
            elif isinstance(owner, ast.Attribute) and owner.attr == "datetime":
                found.append(f"{label}:{node.lineno} {owner.attr}.{func.attr}()")
    return found


def _wall_calls(relative: str) -> list[str]:
    return _wall_calls_in(APP / relative, relative)


CLOCK_CALLS = frozenset(
    {
        "add_substack",
        "add_feed",
        "add_configured",
        "_follow",
        "fetch_source_now",
        "verify_new_source",
        "worker_is_alive",
        "get_or_create_default",
        "create_paper",
        "install_recipe",
        "follow_configured_defaults",
    }
)

CLOCK_MODULES = (
    "services/sources.py",
    "services/worker_health.py",
    "services/paper_creation.py",
    "services/recipes.py",
    "services/onboarding_setup.py",
)

REQUIRED_NOW = {
    "services/sources.py": (
        "add_substack",
        "add_feed",
        "add_configured",
        "_follow",
        "fetch_source_now",
        "verify_new_source",
    ),
    "services/worker_health.py": ("worker_is_alive",),
    "services/paper_creation.py": ("get_or_create_default", "create_paper"),
    "services/recipes.py": ("install_recipe",),
    "services/onboarding_setup.py": ("follow_configured_defaults",),
}

SOURCE_CLOCK_ROUTES = (
    "post_substack",
    "post_feed",
    "post_plugin",
    "post_recipe_source",
    "post_fetch_now",
)


def _functions(relative: str) -> dict[str, ast.AsyncFunctionDef | ast.FunctionDef]:
    tree = ast.parse((APP / relative).read_text(encoding="utf-8"))
    return {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef))
    }


def test_clock_flow_helpers_require_an_explicit_now_argument() -> None:
    offenders: list[str] = []
    for relative, names in REQUIRED_NOW.items():
        functions = _functions(relative)
        for name in names:
            function = functions.get(name)
            if function is None:
                offenders.append(f"{relative}:{name} missing")
                continue
            positional = [*function.args.posonlyargs, *function.args.args]
            positional_defaults = [None] * (len(positional) - len(function.args.defaults)) + list(
                function.args.defaults
            )
            defaults = {
                arg.arg: default
                for arg, default in zip(positional, positional_defaults, strict=True)
            }
            defaults.update(
                {
                    arg.arg: default
                    for arg, default in zip(
                        function.args.kwonlyargs, function.args.kw_defaults, strict=True
                    )
                }
            )
            args = [*positional, *function.args.kwonlyargs]
            now_arg = next((arg for arg in args if arg.arg == "now"), None)
            if now_arg is None:
                offenders.append(f"{relative}:{name} has no now")
            elif defaults.get("now") is not None:
                offenders.append(f"{relative}:{name} has an optional now default")
            elif now_arg.annotation is None or "None" in ast.unparse(now_arg.annotation):
                offenders.append(f"{relative}:{name} has an optional now annotation")
    assert offenders == []


def test_clock_flow_modules_do_not_fall_back_to_resolve_now() -> None:
    offenders: list[str] = []
    for relative in CLOCK_MODULES:
        tree = ast.parse((APP / relative).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name) and node.func.id == "resolve_now":
                offenders.append(f"{relative}:{node.lineno} resolve_now()")
    assert offenders == []


def test_clock_flow_calls_thread_now() -> None:
    offenders: list[str] = []
    for path in sorted(APP.rglob("*.py")):
        relative = path.relative_to(APP).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            if isinstance(function, ast.Name):
                name = function.id
            elif isinstance(function, ast.Attribute):
                name = function.attr
            else:
                continue
            if name not in CLOCK_CALLS:
                continue
            if not any(keyword.arg == "now" for keyword in node.keywords):
                offenders.append(f"{relative}:{node.lineno} {name}()")
    assert offenders == []


def test_source_clock_routes_capture_now() -> None:
    functions = _functions("api/v1/sources.py")
    offenders: list[str] = []
    for name in SOURCE_CLOCK_ROUTES:
        function = functions.get(name)
        if function is None:
            offenders.append(f"{name} missing")
            continue
        annotations = {
            arg.arg: ast.unparse(arg.annotation) if arg.annotation is not None else ""
            for arg in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]
        }
        if annotations.get("now") != "NowDep":
            offenders.append(f"{name}:{annotations.get('now')!r}")
    assert offenders == []


def test_decision_modules_never_read_the_wall_clock() -> None:
    offenders: list[str] = []
    for relative in DECISION_MODULES:
        offenders.extend(_wall_calls(relative))
    assert offenders == [], "decision modules must use the Clock port: " + ", ".join(offenders)


def test_wall_clock_reads_survive_only_in_the_audited_non_press_modules() -> None:
    sdk = APP.parent / "thedailytea_sdk"
    offenders: set[str] = set()
    for root, prefix in ((APP, ""), (sdk, "thedailytea_sdk/")):
        for path in sorted(root.rglob("*.py")):
            relative = path.relative_to(root).as_posix()
            if root is APP and (relative in DECISION_MODULES or relative == "services/clock.py"):
                continue
            label = f"{prefix}{relative}"
            if _wall_calls_in(path, label):
                offenders.add(label)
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
    home = spec["paths"]["/v1/papers/{paper_id}/home"]["get"]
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
