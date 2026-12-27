"""One read of manifest-declared source capabilities (docs/plugins.md §4)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from app.core.sources.identity import identity_keys
from app.schemas.source_preview import (
    AuthKind,
    AuthRequirementKind,
    NameSearchCapabilityOut,
    PreviewCapabilityOut,
    SearchMode,
    SearchRequires,
    SetupInput,
    SourceAuthRequirementOut,
    SourceCapabilityOut,
)

_MODES = frozenset({"name", "query"})
_REQUIRES = frozenset({"none", "api_key", "connected_account"})
_SETUP_INPUTS = frozenset({"name", "words", "handle_or_link", "url", "city", "connect"})


def _text(value: object, fallback: str) -> str:
    return value.strip() if isinstance(value, str) and value.strip() else fallback


def _auth_requirement_meta(prop: Mapping[str, Any]) -> Mapping[str, Any]:
    meta = prop.get("auth")
    return meta if isinstance(meta, Mapping) else {}


def auth_requirements_from_manifest(
    manifest: Mapping[str, Any],
) -> list[SourceAuthRequirementOut]:
    """Typed key and login requirements from the config schema and auth declaration."""
    schema = manifest.get("config_schema")
    properties = schema.get("properties") if isinstance(schema, Mapping) else None
    required_list = schema.get("required") if isinstance(schema, Mapping) else None
    required_names = set(required_list) if isinstance(required_list, list) else set()
    found: list[SourceAuthRequirementOut] = []
    for name, prop in properties.items() if isinstance(properties, Mapping) else ():
        if not isinstance(prop, Mapping) or prop.get("secret") is not True:
            continue
        meta = _auth_requirement_meta(prop)
        label = _text(meta.get("label"), _text(prop.get("title"), name))
        description = _text(prop.get("description"), label)
        benefit = _text(meta.get("benefit"), description)
        help_text = _text(meta.get("help"), description)
        is_required = name in required_names
        kind: AuthRequirementKind = "required_key" if is_required else "optional_key"
        found.append(
            SourceAuthRequirementOut(
                kind=kind,
                config_keys=[name],
                label=label[:120],
                benefit=benefit[:500],
                required=is_required,
                secret=True,
                help=help_text[:1000],
                action="save_key",
                provider=None,
            )
        )
    provider = manifest.get("auth_provider")
    if isinstance(provider, str) and provider:
        display = _text(manifest.get("name"), provider)
        label = _text(manifest.get("auth_label"), f"{display} account")
        benefit = _text(
            manifest.get("auth_benefit"),
            f"Reads the account this {display} source follows.",
        )
        help_text = _text(
            manifest.get("auth_help"),
            f"Sign in to {display} so the host can hold and refresh the login.",
        )
        found.append(
            SourceAuthRequirementOut(
                kind="account_login",
                config_keys=[],
                label=label[:120],
                benefit=benefit[:500],
                required=True,
                secret=False,
                help=help_text[:1000],
                action="connect_account",
                provider=provider,
            )
        )
    return found


def _auth_kind(requirements: list[SourceAuthRequirementOut]) -> AuthKind:
    if not requirements:
        return "none"
    if any(one.kind == "required_key" for one in requirements):
        return "required_key"
    if any(one.kind == "account_login" for one in requirements):
        return "account_login"
    return "optional_key"


def capabilities_from_manifest(manifest: Mapping[str, Any]) -> SourceCapabilityOut:
    """The API descriptor for a loaded plugin row; corrupt values degrade honestly."""
    raw = manifest.get("capabilities")
    caps: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    schema = manifest.get("config_schema")
    search_raw = caps.get("name_search")
    name_search = None
    if isinstance(search_raw, Mapping):
        mode = search_raw.get("mode")
        requires = search_raw.get("requires", "none")
        if (
            isinstance(mode, str)
            and mode in _MODES
            and isinstance(requires, str)
            and requires in _REQUIRES
        ):
            name_search = NameSearchCapabilityOut(
                mode=cast(SearchMode, mode), requires=cast(SearchRequires, requires)
            )
    preview_raw = caps.get("preview")
    preview = PreviewCapabilityOut()
    if isinstance(preview_raw, Mapping):
        preview = PreviewCapabilityOut(
            name=preview_raw.get("name") is True, url=preview_raw.get("url") is True
        )
    setup_raw = caps.get("setup_input")
    setup = (
        cast(SetupInput, setup_raw)
        if isinstance(setup_raw, str) and setup_raw in _SETUP_INPUTS
        else None
    )
    requirements = auth_requirements_from_manifest(manifest)
    return SourceCapabilityOut(
        url_extract=caps.get("url_extract") is True,
        connect=bool(manifest.get("auth_provider")),
        setup_input=setup,
        identity_keys=list(identity_keys(dict(schema) if isinstance(schema, Mapping) else None)),
        name_search=name_search,
        preview=preview,
        render=caps.get("render") is True,
        auth_kind=_auth_kind(requirements),
        auth_requirements=requirements,
    )
