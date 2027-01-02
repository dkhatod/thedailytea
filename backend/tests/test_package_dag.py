"""The seven logical packages, their import boundaries, SDK root and test ownership map."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = ROOT / "pyproject.toml"
ARCHITECTURE = ROOT / "docs" / "ARCHITECTURE.md"

PACKAGES = ("contracts", "compiler", "sdk", "plugins", "backend", "web", "packs")
ORIGINAL_CONTRACTS = {
    "Plugins import only the plugin SDK",
    "Entry points do not touch repositories or models",
    "Repositories are reached through services",
    "The fetch layer does not depend on domain layers",
    "The error kernel imports only core error primitives",
    "The curated contracts stand alone",
    "The curated engine imports no app layer",
    "The curated editor imports facts and contracts only",
    "The curated critic reads only the contracts, never the flow",
    "The curated facts import only the contracts",
    "The curated styles import only the contracts",
    "The curated typeset stands alone",
    "The curated flow pours with the typesetter only",
    "Product code never imports telemetry",
    "Product visibility tools import no harness",
    "Product visibility tools reach the app only through route_map",
}
DAG_CONTRACTS = {
    "Logical package DAG: contracts depends on nothing": (
        "app.curated.contracts",
        {"app.**", "thedailytea_sdk", "tools", "harness"},
    ),
    "Logical package DAG: compiler depends only on contracts": (
        None,
        {
            "app.api",
            "app.config",
            "app.core",
            "app.db",
            "app.fetch",
            "app.models",
            "app.plugins",
            "app.repositories",
            "app.services",
            "thedailytea_sdk",
            "tools",
            "harness",
        },
    ),
    "Logical package DAG: the plugin SDK stands alone": (
        "thedailytea_sdk",
        {"app", "tools", "harness"},
    ),
    "Logical package DAG: backend depends only on contracts, compiler and sdk": (
        None,
        {"tools", "harness", "app.curated.probes"},
    ),
}
SDK_PUBLIC = {
    "thedailytea_sdk.sdk",
    "thedailytea_sdk.feedparse",
    "thedailytea_sdk.feedpages",
    "thedailytea_sdk.fullstory",
    "thedailytea_sdk.recipe",
}
BACKEND_PREFIXES = (
    "app.api",
    "app.services",
    "app.repositories",
    "app.models",
    "app.core",
    "app.fetch",
    "app.platform",
    "app.onboarding",
    "app.schemas",
    "app.config",
    "app.db",
    "app.main",
    "app.worker",
    "app.compose_families",
    "app.plugins",
    "app.export_openapi",
    "app.health_support",
    "app.http_caching",
    "app.http_compression",
    "app.http_telemetry",
    "app.log_redaction",
    "app.logging_utils",
    "app.migrations",
    "app.openapi_contract",
    "app.ops",
    "app.request_ids",
    "app.telemetry",
    "app.db_targets",
)
FIXTURE_OWNERS = {
    "backend/tests/fixtures/plugins": "plugins",
    "backend/tests/fixtures/quality_plugins": "sdk",
    "backend/tests/fixtures/edition_manifest": "contracts",
    "backend/tests/curated_fixture": "compiler",
    "backend/tests/fixtures/compose_packs": "packs",
}


def _contracts() -> list[dict[str, Any]]:
    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    return config["tool"]["importlinter"]["contracts"]


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def _matches(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(f"{prefix}.")


def test_the_seven_logical_packages_are_declared_and_existing_contracts_kept() -> None:
    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    assert "thedailytea_sdk" in config["tool"]["importlinter"]["root_packages"]
    contracts = {row["name"]: row for row in _contracts()}
    assert set(contracts) >= ORIGINAL_CONTRACTS, sorted(ORIGINAL_CONTRACTS - set(contracts))
    assert set(DAG_CONTRACTS) <= set(contracts), sorted(set(DAG_CONTRACTS) - set(contracts))
    for name, (source, forbidden) in DAG_CONTRACTS.items():
        row = contracts[name]
        assert row["type"] == "forbidden"
        assert row.get("broken_contract_guidance")
        if source is not None:
            assert source in row["source_modules"]
        assert forbidden <= set(row["forbidden_modules"]), (
            name,
            forbidden - set(row["forbidden_modules"]),
        )
    for name in (
        "The curated engine imports no app layer",
        "The curated flow pours with the typesetter only",
    ):
        assert "ignore_imports" not in contracts[name], name
    for row in contracts.values():
        for expression in row.get("ignore_imports", []):
            assert not (expression.startswith("app.curated.") and "-> app.core." in expression), (
                expression
            )
    text = ARCHITECTURE.read_text(encoding="utf-8")
    section = text.split("## Logical packages (split-ready)", 1)[1].split("\n## ", 1)[0]
    rows = {
        cell.split("`")[1]
        for line in section.splitlines()
        if line.startswith("| `")
        for cell in [line.split("|")[1].strip()]
    }
    assert rows == set(PACKAGES), rows


def _app_package_names() -> set[str]:
    app = ROOT / "backend" / "app"
    return {
        "app." + (path.stem if path.suffix == ".py" else path.name)
        for path in app.iterdir()
        if path.name not in ("__init__.py", "__pycache__", "curated")
        and (path.is_dir() or path.suffix == ".py")
    }


def _compiler_source_names() -> set[str]:
    curated = ROOT / "backend" / "app" / "curated"
    return {
        "app.curated." + (path.stem if path.suffix == ".py" else path.name)
        for path in curated.iterdir()
        if path.name not in ("__init__.py", "__pycache__", "contracts", "packs", "probes")
        and (path.is_dir() or path.suffix == ".py")
    }


def test_dag_contracts_cover_every_app_module_from_the_tree() -> None:
    contracts = {row["name"]: row for row in _contracts()}
    compiler = contracts["Logical package DAG: compiler depends only on contracts"]
    backend = contracts["Logical package DAG: backend depends only on contracts, compiler and sdk"]
    backend_sources = _app_package_names()
    compiler_sources = _compiler_source_names()
    assert set(compiler["source_modules"]) == compiler_sources
    assert set(backend["source_modules"]) == backend_sources
    compiler_forbidden = set(compiler["forbidden_modules"])
    expected_forbidden = backend_sources | {
        "app.curated.packs",
        "app.curated.probes",
        "thedailytea_sdk",
        "tools",
        "harness",
    }
    assert expected_forbidden <= compiler_forbidden, sorted(expected_forbidden - compiler_forbidden)
    assert not (compiler_forbidden & (compiler_sources | {"app.curated.contracts"}))
    assert {"tools", "harness", "app.curated.probes"} <= set(backend["forbidden_modules"])


def test_curated_stages_import_no_app_core_or_sdk_layer() -> None:
    stages = ("facts", "editor", "typeset", "flow", "critic", "styles", "runtime")
    bad: list[tuple[str, str]] = []
    for stage in stages:
        for path in (ROOT / "backend/app/curated" / stage).rglob("*.py"):
            for module in _imports(path):
                if _matches(module, "app.core") or _matches(module, "thedailytea_sdk"):
                    bad.append((str(path.relative_to(ROOT)), module))
    assert not bad, bad


def test_plugins_import_only_the_standalone_sdk_root() -> None:
    ext = ast.parse((ROOT / "scripts/ext.py").read_text(encoding="utf-8"))
    allowed: set[str] = set()
    for node in ext.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "PLUGIN_SDK_MODULES"
            for target in node.targets
        ):
            allowed = set(ast.literal_eval(node.value))
    assert allowed == SDK_PUBLIC, sorted(allowed)
    folders = sorted(
        path for path in (ROOT / "plugins").iterdir() if (path / "plugin.toml").is_file()
    )
    assert len(folders) >= 11, [path.name for path in folders]
    bad: list[tuple[str, str]] = []
    checked = 0
    for folder in folders:
        for path in folder.rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            checked += 1
            for module in _imports(path):
                if _matches(module, "app") or (
                    _matches(module, "thedailytea_sdk")
                    and not any(_matches(module, public) for public in allowed)
                ):
                    bad.append((str(path.relative_to(ROOT)), module))
    assert not bad, bad
    assert checked >= 11, checked


def test_packs_are_data_only_and_web_has_no_product_python() -> None:
    packs = ROOT / "backend/app/curated/packs"
    assert not list(packs.rglob("*.py")), "packs stay data-only; the loader is in compiler"
    folders = [path for path in packs.iterdir() if path.is_dir()]
    assert len(folders) >= 5
    assert all((folder / "pack.json").is_file() for folder in folders)
    assert not any(
        path.suffix == ".py" and "frontend/scripts" not in path.as_posix()
        for path in (ROOT / "frontend").rglob("*.py")
    )


def _owner_for_test(path: Path) -> str:
    relative = path.relative_to(ROOT).as_posix()
    if relative.startswith("backend/tests/"):
        modules = _imports(path)
        if any(_matches(module, prefix) for module in modules for prefix in BACKEND_PREFIXES):
            return "backend"
        curated = [module for module in modules if _matches(module, "app.curated")]
        if curated and not all(_matches(module, "app.curated.contracts") for module in curated):
            return "compiler"
        if curated:
            return "contracts"
        if any(_matches(module, "thedailytea_sdk") for module in modules):
            return "sdk"
        return "backend"
    if relative.startswith("scripts/tests/test_ext"):
        return "plugins"
    if relative.startswith("scripts/tests/test_compose_ext"):
        return "packs"
    if relative.startswith(("scripts/tests/", "harness/tests/")):
        return "tooling"
    if relative.startswith("frontend/tests/") or (
        relative.startswith("frontend/src/") and relative.endswith(".test.ts")
    ):
        return "web"
    raise AssertionError(f"no ownership rule for {relative}")


def test_every_test_file_has_one_package_owner_and_fixtures_map() -> None:
    owners: dict[str, int] = dict.fromkeys((*PACKAGES, "tooling"), 0)
    unowned: list[str] = []
    test_files = [
        *sorted((ROOT / "backend/tests").rglob("test_*.py")),
        *sorted((ROOT / "scripts/tests").rglob("test_*.py")),
        *sorted((ROOT / "harness/tests").rglob("test_*.py")),
        *sorted((ROOT / "frontend/tests").rglob("*.ts")),
        *sorted((ROOT / "frontend/src").rglob("*.test.ts")),
    ]
    for path in test_files:
        try:
            owner = _owner_for_test(path)
        except AssertionError:
            unowned.append(str(path.relative_to(ROOT)))
            continue
        owners[owner] += 1
    assert not unowned, unowned
    for package in PACKAGES:
        assert owners[package] > 0, (package, owners)
    for relative, owner in FIXTURE_OWNERS.items():
        assert (ROOT / relative).is_dir(), relative
        assert owner in PACKAGES
