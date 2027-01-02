"""Mechanical source-quality tiers from observed plugin facts (docs/plugins.md)."""

from __future__ import annotations

import ast
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from app.plugins.host import LoadedPlugin
from thedailytea_sdk.sdk import PluginManifest

Tier = Literal["none", "bronze", "silver", "gold"]
RuleCode = Literal[
    "config_schema",
    "typed_failure",
    "state_roundtrip",
    "adapter_declared",
    "fixture_test",
]


@dataclass(frozen=True)
class Rule:
    code: RuleCode
    tier: Tier
    statement: str


RULES: tuple[Rule, ...] = (
    Rule("config_schema", "bronze", "valid config JSON Schema"),
    Rule("typed_failure", "bronze", "code has a typed failure path"),
    Rule("state_roundtrip", "silver", "keeps state between fetches"),
    Rule("adapter_declared", "gold", "declares a facts adapter"),
    Rule("fixture_test", "gold", "has an offline fixture test"),
)

SHARED_WORKER_TRUST_BOUNDARY = (
    "Plugins run as the host worker's code: SDK-only imports, no DB, operator-installed; "
    "ctx.http is the supported network seam, but a plugin can still send fetched data "
    "to a third party; Tea does not sandbox or isolate plugin code from the worker."
)

_TIER_ORDER: tuple[Tier, ...] = ("none", "bronze", "silver", "gold")
_FAILURE_NAMES = frozenset({"TypedFailure", "http_failure"})


@dataclass(frozen=True)
class PluginFacts:
    config_schema: bool = False
    typed_failure: bool = False
    state_roundtrip: bool = False
    adapter_declared: bool = False
    fixture_test: bool = False


@dataclass(frozen=True)
class QualityReport:
    tier: Tier
    unmet: tuple[RuleCode, ...]


def _values(facts: PluginFacts) -> dict[RuleCode, bool]:
    return {
        "config_schema": facts.config_schema,
        "typed_failure": facts.typed_failure,
        "state_roundtrip": facts.state_roundtrip,
        "adapter_declared": facts.adapter_declared,
        "fixture_test": facts.fixture_test,
    }


def _met(facts: PluginFacts, rule: Rule) -> bool:
    return _values(facts)[rule.code]


def evaluate(facts: PluginFacts) -> QualityReport:
    unmet = tuple(rule.code for rule in RULES if not _met(facts, rule))
    tier: Tier = "none"
    for candidate in _TIER_ORDER[1:]:
        limit = _TIER_ORDER.index(candidate)
        if all(_met(facts, rule) for rule in RULES if _TIER_ORDER.index(rule.tier) <= limit):
            tier = candidate
        else:
            break
    return QualityReport(tier=tier, unmet=unmet)


def _field(manifest: PluginManifest | Mapping[str, Any], key: str, default: object) -> object:
    if isinstance(manifest, Mapping):
        return manifest.get(key, default)
    return getattr(manifest, key, default)


def capability_card(manifest: PluginManifest | Mapping[str, Any]) -> str:
    data_class = _field(manifest, "data_class", "public")
    produces = _field(manifest, "produces", ()) or ()
    timeout = _field(manifest, "timeout_s", 30)
    auth_provider = _field(manifest, "auth_provider", None)
    auth = f", auth via {auth_provider}" if isinstance(auth_provider, str) and auth_provider else ""
    listed = ", ".join(str(one) for one in produces) if isinstance(produces, Iterable) else ""
    return (
        f"{SHARED_WORKER_TRUST_BOUNDARY} "
        f"Declared: {data_class} data, produces {listed}, timeout {timeout}s{auth}."
    )


def valid_config_schema(schema: object) -> bool:
    if not isinstance(schema, Mapping) or schema.get("type") != "object":
        return False
    try:
        Draft202012Validator.check_schema(dict(schema))
    except SchemaError:
        return False
    return True


def _package_trees(package: Path) -> list[ast.AST]:
    if not package.is_dir():
        return []
    trees: list[ast.AST] = []
    for path in sorted(package.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            trees.append(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
    return trees


def _has_typed_failure(trees: list[ast.AST]) -> bool:
    for tree in trees:
        names = set(_FAILURE_NAMES)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name in _FAILURE_NAMES:
                        names.add(alias.asname or alias.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in names:
                return True
            if isinstance(node, ast.Attribute) and node.attr in _FAILURE_NAMES:
                return True
    return False


def _is_accounting_key(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and node.value == "accounting"


def _state_use_persists(tree: ast.AST) -> bool:
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Attribute)
            and node.attr == "state"
            and isinstance(node.value, ast.Name)
            and node.value.id == "ctx"
        ):
            continue
        parent = parents.get(node)
        if isinstance(parent, ast.Subscript) and parent.value is node:
            if not _is_accounting_key(parent.slice):
                return True
            continue
        if isinstance(parent, ast.Attribute) and parent.attr in {"get", "pop", "setdefault"}:
            call = parents.get(parent)
            if not isinstance(call, ast.Call):
                return True
            if not call.args or not _is_accounting_key(call.args[0]):
                return True
            continue
        if isinstance(parent, ast.Attribute) and parent.attr == "update":
            call = parents.get(parent)
            if not isinstance(call, ast.Call) or not call.args:
                return True
            document = call.args[0]
            if not isinstance(document, ast.Dict):
                return True
            if any(not _is_accounting_key(key) for key in document.keys):
                return True
            if any(keyword.arg != "accounting" for keyword in call.keywords):
                return True
            continue
        return True
    return False


def _uses_persisted_state(trees: list[ast.AST]) -> bool:
    return any(_state_use_persists(tree) for tree in trees)


def _has_fixture_test(plugin: LoadedPlugin, repo_root: Path | None) -> bool:
    folder = plugin.path
    for pattern in ("test_*.py", "*_test.py"):
        if any(
            path.is_file() and "__pycache__" not in path.parts for path in folder.rglob(pattern)
        ):
            return True
    if repo_root is None:
        return False
    root = repo_root.resolve()
    try:
        relative = folder.resolve().relative_to(root)
    except ValueError:
        return False
    if relative.parts[:3] == ("backend", "tests", "fixtures"):
        return True
    return (root / "backend" / "tests" / f"test_plugin_{plugin.manifest.id}.py").is_file()


def observe_plugin(
    plugin: LoadedPlugin,
    *,
    adapter_ids: Iterable[str],
    repo_root: Path | None = None,
) -> PluginFacts:
    trees = _package_trees(plugin.path / plugin.manifest.id)
    return PluginFacts(
        config_schema=valid_config_schema(plugin.manifest.config_schema),
        typed_failure=_has_typed_failure(trees),
        state_roundtrip=_uses_persisted_state(trees),
        adapter_declared=plugin.manifest.id in frozenset(adapter_ids),
        fixture_test=_has_fixture_test(plugin, repo_root),
    )
