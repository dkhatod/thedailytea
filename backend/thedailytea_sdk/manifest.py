"""`plugin.toml` parsing and validation (docs/plugins.md §1, §7).

The manifest is the trust document: what a plugin claims to be and what it
promises. A plugin that fails validation is recorded as skipped by the host,
never fatal (§7). This module only reports; it never raises anything other
than `ManifestError`, so the host can record "skipped, reason X" verbatim.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from thedailytea_sdk.config_schema import load_config_schema
from thedailytea_sdk.errors import ManifestError
from thedailytea_sdk.manifest_auth import read_auth
from thedailytea_sdk.manifest_credit import read_credit
from thedailytea_sdk.sdk import (
    BEHAVIOURS,
    FACT_CAPABILITIES,
    FACTS_CONTRACT_VERSION,
    SDK_VERSION,
    NameSearchCapability,
    PluginManifest,
    PreviewCapability,
    ProviderCapabilities,
    SearchMode,
    SearchRequires,
    SetupInput,
)

# Closed set of manifest fields. Anything else is a typo, and a typo must not
# silently pass: fail fast, be explicit (§10).
_KNOWN_FIELDS = frozenset(
    {
        "id",
        "name",
        "version",
        "sdk",
        "produces",
        "data_class",
        "timeout_s",
        "config",
        "auth",
        "capabilities",
        "consume_follows",
        "credit",
        "facts",
        "behaviours",
    }
)
_REQUIRED_FIELDS = ("id", "name", "version", "sdk", "produces")
_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")  # max 32 chars
_PRODUCES_RE = re.compile(r"^[a-z][a-z0-9]*@\d+$")
_VALID_DATA_CLASSES = ("public", "personal")
_CAPABILITY_FIELDS = frozenset({"url_extract", "setup_input", "name_search", "preview", "render"})
_NAME_SEARCH_MODES = ("name", "query")
_NAME_SEARCH_REQUIRES = ("none", "api_key", "connected_account")
_SETUP_INPUTS = ("name", "words", "handle_or_link", "url", "city", "connect")


def _parse_version(text: str) -> tuple[int, ...]:
    parts = text.strip().split(".")
    try:
        return tuple(int(p) for p in parts)
    except ValueError as e:
        raise ManifestError("bad_sdk_range", f"not a version: {text!r}") from e


def _compare(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    a = a + (0,) * (len(b) - len(a))
    b = b + (0,) * (len(a) - len(b))
    return (a > b) - (a < b)


def check_sdk_range(spec: str, version: str = SDK_VERSION) -> None:
    """Raise ManifestError if `version` is outside `spec` (e.g. ">=1.0,<2.0")."""
    v = _parse_version(version)
    for clause in spec.split(","):
        clause = clause.strip()
        if not clause:
            raise ManifestError("bad_sdk_range", f"empty clause in {spec!r}")
        for op in (">=", "<=", "==", ">", "<"):
            if not clause.startswith(op):
                continue
            bound = _parse_version(clause[len(op) :])
            c = _compare(v, bound)
            ok = {
                ">=": c >= 0,
                "<=": c <= 0,
                "==": c == 0,
                ">": c > 0,
                "<": c < 0,
            }[op]
            if not ok:
                raise ManifestError(
                    "sdk_incompatible",
                    f"SDK {version} does not satisfy {op}{clause[len(op) :]} in {spec!r}",
                )
            break
        else:
            raise ManifestError("bad_sdk_range", f"unparseable clause {clause!r}")


def _bad_capabilities(detail: str) -> ManifestError:
    return ManifestError("bad_capabilities", detail)


def _parse_name_search(raw: object) -> NameSearchCapability:
    if not isinstance(raw, dict):
        raise _bad_capabilities("capabilities.name_search must be a table")
    unknown = sorted(set(raw) - {"mode", "requires"})
    if unknown:
        raise _bad_capabilities(f"unknown name_search field {unknown[0]!r}")
    mode = raw.get("mode")
    if not isinstance(mode, str) or mode not in _NAME_SEARCH_MODES:
        raise _bad_capabilities(f"name_search.mode {mode!r} must be name or query")
    requires = raw.get("requires", "none")
    if not isinstance(requires, str) or requires not in _NAME_SEARCH_REQUIRES:
        raise _bad_capabilities(
            f"name_search.requires {requires!r} must be none, api_key or connected_account"
        )
    return NameSearchCapability(
        mode=cast(SearchMode, mode),
        requires=cast(SearchRequires, requires),
    )


def _parse_preview(raw: object) -> PreviewCapability:
    if not isinstance(raw, dict):
        raise _bad_capabilities("capabilities.preview must be a table")
    unknown = sorted(set(raw) - {"name", "url"})
    if unknown:
        raise _bad_capabilities(f"unknown preview field {unknown[0]!r}")
    values = {}
    for key in ("name", "url"):
        value = raw.get(key, False)
        if not isinstance(value, bool):
            raise _bad_capabilities(f"preview.{key} must be true or false")
        values[key] = value
    return PreviewCapability(**values)


def _parse_capabilities(raw: object) -> ProviderCapabilities:
    if not isinstance(raw, dict):
        raise _bad_capabilities("capabilities must be a table")
    unknown = sorted(set(raw) - _CAPABILITY_FIELDS)
    if unknown:
        raise _bad_capabilities(f"unknown capability field {unknown[0]!r}")
    url_extract = raw.get("url_extract", False)
    if not isinstance(url_extract, bool):
        raise _bad_capabilities("capabilities.url_extract must be true or false")
    setup_input = raw.get("setup_input")
    if setup_input is not None and (
        not isinstance(setup_input, str) or setup_input not in _SETUP_INPUTS
    ):
        raise _bad_capabilities(f"capabilities.setup_input {setup_input!r} is not known")
    name_search = _parse_name_search(raw["name_search"]) if "name_search" in raw else None
    preview = _parse_preview(raw["preview"]) if "preview" in raw else PreviewCapability()
    render = raw.get("render", False)
    if not isinstance(render, bool):
        raise _bad_capabilities("capabilities.render must be true or false")
    return ProviderCapabilities(
        url_extract=url_extract,
        setup_input=cast(SetupInput | None, setup_input),
        name_search=name_search,
        preview=preview,
        render=render,
    )


@dataclass(frozen=True)
class PluginDeclarations:
    """The closed facts and behaviour declarations a loaded manifest records."""

    behaviours: frozenset[str] = frozenset()
    facts_contract: str | None = None
    facts_capabilities: tuple[str, ...] = ()


def declarations_from_manifest(manifest: PluginManifest) -> PluginDeclarations:
    return PluginDeclarations(
        behaviours=frozenset(manifest.behaviours),
        facts_contract=manifest.facts_contract,
        facts_capabilities=manifest.facts_capabilities,
    )


def declarations_from_stored(raw: Mapping[str, object]) -> PluginDeclarations:
    """Read declarations from a plugins.manifest JSON row, ignoring unknown values."""
    raw_behaviours = raw.get("behaviours")
    behaviours = (
        frozenset(one for one in raw_behaviours if isinstance(one, str) and one in BEHAVIOURS)
        if isinstance(raw_behaviours, (list, tuple))
        else frozenset()
    )
    contract = raw.get("facts_contract")
    facts_contract = contract if isinstance(contract, str) else None
    raw_caps = raw.get("facts_capabilities")
    facts_capabilities = (
        tuple(one for one in raw_caps if isinstance(one, str) and one in FACT_CAPABILITIES)
        if isinstance(raw_caps, (list, tuple))
        else ()
    )
    if facts_contract is None:
        facts_capabilities = ()
    return PluginDeclarations(
        behaviours=behaviours,
        facts_contract=facts_contract,
        facts_capabilities=facts_capabilities,
    )


def _parse_facts(raw: object) -> tuple[str, tuple[str, ...]]:
    if not isinstance(raw, dict):
        raise ManifestError("bad_facts", "facts must be a table")
    unknown = sorted(set(raw) - {"contract", "capabilities"})
    if unknown:
        raise ManifestError("bad_facts", f"unknown facts field {unknown[0]!r}")
    contract = raw.get("contract")
    if not isinstance(contract, str):
        raise ManifestError("bad_facts", "facts.contract must be a string")
    if contract != FACTS_CONTRACT_VERSION:
        raise ManifestError(
            "facts_contract_incompatible",
            f"facts.contract {contract!r} must be {FACTS_CONTRACT_VERSION!r}",
        )
    capabilities = raw.get("capabilities")
    if not isinstance(capabilities, list) or not capabilities:
        raise ManifestError("bad_facts", "facts.capabilities must be a non-empty list")
    clean: list[str] = []
    for capability in capabilities:
        if not isinstance(capability, str):
            raise ManifestError("bad_facts", "facts.capabilities entries must be strings")
        if capability not in FACT_CAPABILITIES:
            raise ManifestError(
                "unknown_fact_capability",
                f"unknown fact capability {capability!r}",
            )
        if capability in clean:
            raise ManifestError("bad_facts", f"duplicate fact capability {capability!r}")
        clean.append(capability)
    return contract, tuple(clean)


def _parse_behaviours(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, dict):
        raise ManifestError("bad_behaviours", "behaviours must be a table")
    unknown = sorted(set(raw) - {"capabilities"})
    if unknown:
        raise ManifestError("bad_behaviours", f"unknown behaviours field {unknown[0]!r}")
    capabilities = raw.get("capabilities")
    if not isinstance(capabilities, list):
        raise ManifestError("bad_behaviours", "behaviours.capabilities must be a list")
    clean: list[str] = []
    for capability in capabilities:
        if not isinstance(capability, str):
            raise ManifestError("bad_behaviours", "behaviours.capabilities entries must be strings")
        if capability not in BEHAVIOURS:
            raise ManifestError("unknown_behaviour", f"unknown behaviour {capability!r}")
        if capability in clean:
            raise ManifestError("bad_behaviours", f"duplicate behaviour {capability!r}")
        clean.append(capability)
    return tuple(clean)


def load_manifest(path: Path) -> PluginManifest:
    """Parse and validate `plugin.toml`. Raises ManifestError on any failure."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ManifestError("unreadable", f"{path}: {e}") from e

    for field in _REQUIRED_FIELDS:
        if field not in raw:
            raise ManifestError("missing_field", f"missing required field {field!r}")
    for field in raw:
        if field not in _KNOWN_FIELDS:
            raise ManifestError("unknown_field", f"unknown field {field!r}")

    plugin_id = raw["id"]
    if not isinstance(plugin_id, str) or not _ID_RE.match(plugin_id):
        raise ManifestError("bad_id", f"id {plugin_id!r} must match {_ID_RE.pattern}")

    produces = raw["produces"]
    if not isinstance(produces, list) or not produces:
        raise ManifestError("bad_produces", "must be a non-empty list of 'type@version'")
    for p in produces:
        if not isinstance(p, str) or not _PRODUCES_RE.match(p):
            raise ManifestError("bad_produces", f"{p!r} is not 'type@version'")

    data_class = raw.get("data_class", "public")
    if data_class not in _VALID_DATA_CLASSES:
        raise ManifestError("bad_data_class", f"{data_class!r} is not one of {_VALID_DATA_CLASSES}")

    timeout_s = raw.get("timeout_s", 30)
    if not isinstance(timeout_s, int) or isinstance(timeout_s, bool) or timeout_s <= 0:
        raise ManifestError("bad_sdk_range", f"timeout_s {timeout_s!r} must be a positive integer")

    config_schema = None
    if "config" in raw:
        config = raw["config"]
        if not isinstance(config, dict) or not isinstance(config.get("schema"), str):
            raise ManifestError("unknown_field", "config must be a table with a 'schema' string")
        config_schema = load_config_schema(path.parent / config["schema"])

    auth = read_auth(raw)
    auth_provider = auth.provider if auth is not None else None
    credit = read_credit(raw)
    capabilities = (
        _parse_capabilities(raw["capabilities"])
        if "capabilities" in raw
        else ProviderCapabilities()
    )

    consume_follows = raw.get("consume_follows", False)
    if not isinstance(consume_follows, bool):
        raise ManifestError(
            "bad_consume_follows", f"consume_follows {consume_follows!r} must be true or false"
        )

    facts_contract: str | None = None
    facts_capabilities: tuple[str, ...] = ()
    if "facts" in raw:
        facts_contract, facts_capabilities = _parse_facts(raw["facts"])
    behaviours = _parse_behaviours(raw["behaviours"]) if "behaviours" in raw else ()

    check_sdk_range(raw["sdk"])

    return PluginManifest(
        id=plugin_id,
        name=raw["name"],
        version=raw["version"],
        sdk=raw["sdk"],
        produces=tuple(produces),
        data_class=data_class,
        timeout_s=timeout_s,
        config_schema=config_schema,
        auth_provider=auth_provider,
        auth_label=auth.label if auth is not None else None,
        auth_benefit=auth.benefit if auth is not None else None,
        auth_help=auth.help if auth is not None else None,
        credit=credit,
        capabilities=capabilities,
        consume_follows=consume_follows,
        facts_contract=facts_contract,
        facts_capabilities=facts_capabilities,
        behaviours=behaviours,
    )
