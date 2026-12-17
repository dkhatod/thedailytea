"""Architecture gates that must not be able to pass silently.

`make verify-fast` runs `import-linter`, but an empty or stale contract set
exits 0 and proves nothing. These tests close that gap:

1. The contract set is non-empty and covers the invariants in
   docs/ARCHITECTURE.md §5.
2. Every module named in a contract actually exists, so a rename cannot leave
   a contract guarding nothing.
3. The declared architecture layers match TASK-0001-foundation.md, so a new layer is
   deliberate.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = ROOT / "pyproject.toml"
BACKEND = ROOT / "backend"

# Layers from §5 and the Foundation plan. Adding one is a deliberate act.
EXPECTED_LAYERS = {
    "api",
    "composition",
    "core",
    "curated",
    "features",
    "fetch",
    "models",
    "onboarding",
    "plugins",
    "rankers",
    "repositories",
    "schemas",
    "services",
}

# Contracts that must exist, by name. Losing one is a silent regression.
REQUIRED_CONTRACTS = {
    "Plugins import only the plugin SDK",
    "Entry points do not touch repositories or models",
    "Core does not import features",
    "Repositories are reached through services",
    "The fetch layer does not depend on domain layers",
    "The curated engine imports no app layer",
    "The curated editor imports facts and contracts only",
    "The curated flow pours with the typesetter only",
}


def _module_exists(dotted: str) -> bool:
    """True if `app.main` is a package or a module under backend/.

    import-linter accepts both shapes, so the check must too. Contract entries
    land in step order (app.main is step 9), and this test fails while a named
    module is still absent — which is the point.
    """
    path = BACKEND / dotted.replace(".", "/")
    return path.is_dir() or path.with_suffix(".py").is_file()


def _importlinter_config() -> dict:
    data = tomllib.loads(PYPROJECT.read_text())
    return data.get("tool", {}).get("importlinter", {})


def _contracts() -> list[dict]:
    return _importlinter_config().get("contracts", [])


def test_importlinter_config_exists() -> None:
    """A missing [tool.importlinter] table makes `import-linter` exit 0.

    The header alone is not the fact to assert: `[[tool.importlinter.contracts]]`
    re-creates the parent table, so a renamed header still loads a truthy table
    with no `root_packages`. import-linter then has nothing to check and exits 0.
    """
    config = _importlinter_config()
    assert config.get("root_packages"), (
        "no [tool.importlinter] config in pyproject.toml (needs root_packages)"
    )


def test_the_guard_fails_when_only_the_header_is_renamed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A single header rename must be red, not only the whole-namespace mutation."""
    original = PYPROJECT.read_text()
    mutated = original.replace("[tool.importlinter]", "[tool.importlinter_sabotaged]", 1)
    assert mutated != original
    target = tmp_path / "pyproject.toml"
    target.write_text(mutated, encoding="utf-8")
    monkeypatch.setitem(globals(), "PYPROJECT", target)

    with pytest.raises(AssertionError):
        test_importlinter_config_exists()


def test_contracts_are_declared() -> None:
    """An empty contract list passes linting while enforcing nothing."""
    contracts = _contracts()
    assert contracts, "no architecture contracts declared"


def test_required_contracts_present() -> None:
    names = {c["name"] for c in _contracts()}
    missing = REQUIRED_CONTRACTS - names
    assert not missing, f"missing architecture contracts: {sorted(missing)}"


@pytest.mark.parametrize("contract", _contracts(), ids=lambda c: c["name"])
def test_contract_source_modules_exist(contract: dict) -> None:
    """Source modules must exist, or the contract guards nothing.

    `forbidden_modules` is deliberately not checked: forbidding a module that
    does not exist yet is valid and forward-looking (plugins must never import
    app.config or app.db, whether or not those files exist today).
    """
    missing = [m for m in contract.get("source_modules", []) if not _module_exists(m)]
    assert not missing, f"{contract['name']} names missing source modules: {missing}"


def test_layers_match_plan() -> None:
    """Every backend layer is a package with an __init__.py."""
    app = BACKEND / "app"
    found = {
        p.parent.name
        for p in app.glob("*/__init__.py")
        if p.parent.name != "app" and p.parent.is_dir()
    }
    assert found == EXPECTED_LAYERS, (
        f"layer drift: missing={sorted(EXPECTED_LAYERS - found)} "
        f"unexpected={sorted(found - EXPECTED_LAYERS)}"
    )


def test_features_layer_is_empty_in_mvp() -> None:
    """§12: features is a reserved seam. MVP code lives in core."""
    features = BACKEND / "app" / "features"
    entries = {p.name for p in features.iterdir() if p.name != "__init__.py"}
    assert not entries, f"features is reserved for post-MVP work, found: {sorted(entries)}"


def test_entry_point_contract_is_complete() -> None:
    """Every entry point that exists must be covered by a contract.

    §5 says api and worker are thin. Both are easy to add and easy to forget.
    This test fails the moment `backend/app/main.py` or `worker.py` appears
    without a matching contract entry.
    """
    entry_points = {"app.main", "app.worker"}
    existing = {m for m in entry_points if _module_exists(m)}

    covered: set[str] = set()
    for contract in _contracts():
        if "Entry points" in contract["name"]:
            covered.update(contract.get("source_modules", []))

    uncovered = existing - covered
    assert not uncovered, (
        f"entry points missing from the 'Entry points' contract: {sorted(uncovered)}. "
        "Add them to source_modules in pyproject.toml."
    )
