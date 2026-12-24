"""One read model for the Extensions catalog (docs/extensions.md).

A source plugin and a composition style are different capability contracts; the
catalog presents both as capabilities of an extension package. The package is
the distribution unit, while each capability keeps its own kind, contract,
permissions, trust tier and status.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from typing import Any, Literal, cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.curated.style_packs import STYLE_PARTS
from app.curated.styles import load_style
from app.repositories.plugin_manifests import list_manifests
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import SourceRepository

CapabilityKind = Literal["source", "style"]
PermissionCode = Literal["network", "secrets", "layout"]
TrustTier = Literal["operator_code", "data_only"]
InstallPolicy = Literal["operator_only", "user_safe"]
CapabilityStatus = Literal["enabled", "disabled"]

_KIND_CONTRACTS: dict[CapabilityKind, str] = {
    "source": "source-plugin@1",
    "style": "style-pack@1",
}
_KIND_PERMISSIONS: dict[CapabilityKind, frozenset[str]] = {
    "source": frozenset({"network", "secrets"}),
    "style": frozenset({"layout"}),
}
_KIND_TRUST: dict[CapabilityKind, tuple[TrustTier, InstallPolicy]] = {
    "source": ("operator_code", "operator_only"),
    "style": ("data_only", "user_safe"),
}
_STATUSES: frozenset[str] = frozenset({"enabled", "disabled"})
_BUILTIN_STYLE = "magazine"
_FIRST_PARTY = "The Daily Tea"
_LICENSE = "AGPL-3.0-or-later"


class UnsupportedCapabilityError(AppError):
    """A package names a capability kind or contract this app does not implement."""

    code = "unsupported_capability"
    http_status = 422

    def __init__(self, package_id: str, reason: str) -> None:
        self.package_id = package_id
        self.reason = reason
        super().__init__(f"extension {package_id!r}: {reason}")


class InvalidCapabilityError(AppError):
    """A capability declares a shape or permission its kind does not allow."""

    code = "invalid_capability"
    http_status = 422

    def __init__(self, package_id: str, reason: str) -> None:
        self.package_id = package_id
        self.reason = reason
        super().__init__(f"extension {package_id!r}: {reason}")


class ExtensionCapability(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    kind: CapabilityKind
    contract: str
    entry: str
    assets: list[str] = Field(default_factory=list)
    permissions: list[PermissionCode] = Field(default_factory=list)
    trust_tier: TrustTier
    install_policy: InstallPolicy
    status: CapabilityStatus = "enabled"
    used_by: list[str] = Field(default_factory=list)


class ExtensionPackage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    version: str
    owner: str
    license: str
    compatibility: str
    description: str | None = None
    preview: str | None = None
    capabilities: list[ExtensionCapability] = Field(min_length=1)


def _text(value: object, field: str, package_id: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidCapabilityError(package_id, f"{field} must be a non-empty string")
    return value.strip()


def _optional_text(value: object, field: str, package_id: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidCapabilityError(package_id, f"{field} must be a string when present")
    return value


def _parse_capability(package_id: str, raw: object) -> ExtensionCapability:
    if not isinstance(raw, Mapping):
        raise InvalidCapabilityError(package_id, "a capability must be an object")
    kind_raw = raw.get("kind")
    if not isinstance(kind_raw, str) or kind_raw not in _KIND_CONTRACTS:
        raise UnsupportedCapabilityError(package_id, f"unknown capability kind {kind_raw!r}")
    kind = cast(CapabilityKind, kind_raw)
    expected_contract = _KIND_CONTRACTS[kind]
    contract = raw.get("contract", expected_contract)
    if contract != expected_contract:
        raise UnsupportedCapabilityError(
            package_id,
            f"capability {kind!r} contract {contract!r} is not {expected_contract!r}",
        )
    permissions_raw = raw.get("permissions", [])
    if not isinstance(permissions_raw, list) or any(
        not isinstance(permission, str) for permission in permissions_raw
    ):
        raise InvalidCapabilityError(package_id, "permissions must be a list of strings")
    allowed = _KIND_PERMISSIONS[kind]
    unknown = sorted(set(permissions_raw) - allowed)
    if unknown:
        raise InvalidCapabilityError(
            package_id,
            f"{kind} capability cannot claim permissions {', '.join(unknown)};"
            f" allowed: {', '.join(sorted(allowed))}",
        )
    assets_raw = raw.get("assets", [])
    if not isinstance(assets_raw, list) or any(not isinstance(asset, str) for asset in assets_raw):
        raise InvalidCapabilityError(package_id, "assets must be a list of strings")
    status_raw = raw.get("status", "enabled")
    if not isinstance(status_raw, str) or status_raw not in _STATUSES:
        raise InvalidCapabilityError(package_id, f"unknown capability status {status_raw!r}")
    status = cast(CapabilityStatus, status_raw)
    capability_id = raw.get("id") or f"{package_id}.{kind}"
    if not isinstance(capability_id, str) or not capability_id.strip():
        raise InvalidCapabilityError(package_id, "capability id must be a non-empty string")
    trust_tier, install_policy = _KIND_TRUST[kind]
    return ExtensionCapability(
        id=capability_id.strip(),
        kind=kind,
        contract=expected_contract,
        entry=_text(raw.get("entry"), "entry", package_id),
        assets=list(assets_raw),
        permissions=list(permissions_raw),
        trust_tier=trust_tier,
        install_policy=install_policy,
        status=status,
    )


def parse_package(raw: object) -> ExtensionPackage:
    """Validate one package manifest against the capability contracts."""
    if not isinstance(raw, Mapping):
        raise InvalidCapabilityError("package", "a package must be an object")
    package_id = _text(raw.get("id"), "id", "package")
    capabilities_raw = raw.get("capabilities")
    if not isinstance(capabilities_raw, list) or not capabilities_raw:
        raise InvalidCapabilityError(package_id, "capabilities must be a non-empty list")
    capabilities = [_parse_capability(package_id, one) for one in capabilities_raw]
    if len({capability.id for capability in capabilities}) != len(capabilities):
        raise InvalidCapabilityError(package_id, "capability ids must be unique")
    return ExtensionPackage(
        id=package_id,
        name=_text(raw.get("name"), "name", package_id),
        version=_text(raw.get("version"), "version", package_id),
        owner=_text(raw.get("owner"), "owner", package_id),
        license=_text(raw.get("license"), "license", package_id),
        compatibility=_text(raw.get("compatibility"), "compatibility", package_id),
        description=_optional_text(raw.get("description"), "description", package_id),
        preview=_optional_text(raw.get("preview"), "preview", package_id),
        capabilities=capabilities,
    )


def catalog_from_manifests(manifests: Iterable[Mapping[str, Any]]) -> list[ExtensionPackage]:
    """Every package in display order; an unsupported capability refuses the read."""
    return sorted(
        (parse_package(manifest) for manifest in manifests),
        key=lambda package: (package.name.casefold(), package.id),
    )


def toggle_capability(
    package: ExtensionPackage, capability_id: str, *, enabled: bool
) -> ExtensionPackage:
    """Return a copy with one capability's status changed and every sibling untouched."""
    if not any(capability.id == capability_id for capability in package.capabilities):
        raise UnsupportedCapabilityError(package.id, f"unknown capability {capability_id!r}")
    status: CapabilityStatus = "enabled" if enabled else "disabled"
    capabilities = [
        capability.model_copy(update={"status": status})
        if capability.id == capability_id
        else capability
        for capability in package.capabilities
    ]
    return package.model_copy(update={"capabilities": capabilities})


def _uses_secrets(manifest: Mapping[str, Any]) -> bool:
    schema = manifest.get("config_schema")
    properties = schema.get("properties") if isinstance(schema, Mapping) else None
    if isinstance(properties, Mapping) and any(
        isinstance(prop, Mapping) and prop.get("secret") is True for prop in properties.values()
    ):
        return True
    return bool(manifest.get("auth_provider"))


def _source_package_manifest(row: Mapping[str, Any]) -> dict[str, Any]:
    raw_manifest = row.get("manifest")
    manifest = cast(Mapping[str, Any], raw_manifest) if isinstance(raw_manifest, Mapping) else {}
    plugin_id = _text(row.get("id") or manifest.get("id"), "id", "package")
    name = manifest.get("name") if isinstance(manifest.get("name"), str) else plugin_id
    version = row.get("version") or manifest.get("version") or "0"
    sdk = manifest.get("sdk") if isinstance(manifest.get("sdk"), str) else ""
    permissions = ["network"]
    if _uses_secrets(manifest):
        permissions.append("secrets")
    description = manifest.get("description")
    return {
        "id": plugin_id,
        "name": name,
        "version": str(version),
        "owner": _FIRST_PARTY,
        "license": _LICENSE,
        "compatibility": f"plugin sdk {sdk}" if sdk else "plugin sdk compatible",
        "description": description if isinstance(description, str) else None,
        "preview": None,
        "capabilities": [
            {
                "id": f"{plugin_id}.source",
                "kind": "source",
                "contract": "source-plugin@1",
                "entry": "fetch",
                "assets": [],
                "permissions": permissions,
            }
        ],
    }


def _style_package_manifest(style_name: str = _BUILTIN_STYLE) -> dict[str, Any]:
    style = load_style(style_name)
    return {
        "id": style_name,
        "name": style_name.replace("_", " ").title(),
        "version": style.version,
        "owner": _FIRST_PARTY,
        "license": _LICENSE,
        "compatibility": f"style schema {style.schema_version}",
        "description": None,
        "preview": None,
        "capabilities": [
            {
                "id": f"{style_name}.style",
                "kind": "style",
                "contract": "style-pack@1",
                "entry": f"styles/{style_name}",
                "assets": [f"styles/{style_name}/{part}.json" for part in STYLE_PARTS],
                "permissions": ["layout"],
            }
        ],
    }


def _attach_used_by(
    package: ExtensionPackage,
    source_usage: Mapping[str, Iterable[str]],
    style_usage: Mapping[str, Iterable[str]],
) -> ExtensionPackage:
    capabilities = []
    for capability in package.capabilities:
        names = (
            source_usage.get(package.id, ())
            if capability.kind == "source"
            else style_usage.get(capability.id, ())
        )
        capabilities.append(capability.model_copy(update={"used_by": sorted(set(names))}))
    return package.model_copy(update={"capabilities": capabilities})


async def _usage(
    session: AsyncSession, *, user_id: uuid.UUID
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    papers = await ProfileRepository(session, user_id=user_id).list_live()
    source_usage: dict[str, set[str]] = {}
    for paper in papers:
        linked = await SourceRepository(session, user_id=user_id).list_for_profile(paper.id)
        for one in linked:
            source_usage.setdefault(one.source.plugin_id, set()).add(paper.name)
    style_usage = {f"{_BUILTIN_STYLE}.style": [paper.name for paper in papers]}
    return (
        {key: sorted(names) for key, names in source_usage.items()},
        style_usage,
    )


async def extension_catalog(session: AsyncSession, *, user_id: uuid.UUID) -> list[ExtensionPackage]:
    """Every source and composition package, with the user's paper usage attached."""
    rows = await list_manifests(session)
    manifests = [_source_package_manifest(row) for row in rows]
    manifests.append(_style_package_manifest())
    source_usage, style_usage = await _usage(session, user_id=user_id)
    return [
        _attach_used_by(package, source_usage, style_usage)
        for package in catalog_from_manifests(manifests)
    ]
