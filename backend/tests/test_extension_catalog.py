"""The extension package catalog: one package shape, distinct capability contracts.

Pure read-model tests first: source-only, style-only and combined packages; least
privilege per capability; unknown or mismatched capabilities fail closed typed;
toggling one capability leaves the rest and the original package untouched.
"""

from __future__ import annotations

import pytest

from app.services.extension_catalog import (
    InvalidCapabilityError,
    UnsupportedCapabilityError,
    _attach_used_by,
    _source_package_manifest,
    catalog_from_manifests,
    parse_package,
    toggle_capability,
)


def _source() -> dict[str, object]:
    return {
        "id": "rss",
        "name": "RSS / Atom feed",
        "version": "1.0.0",
        "owner": "The Daily Tea",
        "license": "AGPL-3.0-or-later",
        "compatibility": "plugin sdk >=1.0,<2.0",
        "description": "Follow any RSS or Atom feed.",
        "capabilities": [
            {
                "kind": "source",
                "entry": "fetch",
                "permissions": ["network"],
            }
        ],
    }


def _style() -> dict[str, object]:
    return {
        "id": "magazine",
        "name": "Magazine",
        "version": "3",
        "owner": "The Daily Tea",
        "license": "AGPL-3.0-or-later",
        "compatibility": "style schema 14",
        "capabilities": [
            {
                "id": "magazine.style",
                "kind": "style",
                "entry": "styles/magazine",
                "assets": ["styles/magazine/paper.json"],
                "permissions": ["layout"],
            }
        ],
    }


def test_source_only_style_only_and_combined_packages_build() -> None:
    combined = {
        "id": "weekender",
        "name": "Weekender",
        "version": "0.1.0",
        "owner": "Studio",
        "license": "CC-BY-4.0",
        "compatibility": "plugin sdk >=1.0,<2.0; style schema 14",
        "description": "A feed and its look.",
        "preview": "previews/weekender.png",
        "capabilities": [
            {
                "id": "weekender.source",
                "kind": "source",
                "entry": "fetch",
                "permissions": ["network"],
            },
            {
                "id": "weekender.style",
                "kind": "style",
                "entry": "styles/weekender",
                "permissions": ["layout"],
            },
        ],
    }
    packages = catalog_from_manifests([_source(), _style(), combined])
    by_id = {package.id: package for package in packages}
    assert set(by_id) == {"rss", "magazine", "weekender"}
    assert [cap.kind for cap in by_id["rss"].capabilities] == ["source"]
    assert [cap.kind for cap in by_id["magazine"].capabilities] == ["style"]
    assert [cap.kind for cap in by_id["weekender"].capabilities] == ["source", "style"]
    assert by_id["weekender"].preview == "previews/weekender.png"
    assert by_id["weekender"].description == "A feed and its look."


def test_permissions_and_trust_are_owned_by_each_capability_kind() -> None:
    combined = parse_package(
        {
            **_source(),
            "id": "combined",
            "capabilities": [
                {
                    "id": "combined.source",
                    "kind": "source",
                    "entry": "fetch",
                    "permissions": ["network", "secrets"],
                },
                {
                    "id": "combined.style",
                    "kind": "style",
                    "entry": "styles/combined",
                    "permissions": ["layout"],
                },
            ],
        }
    )
    source, style = combined.capabilities
    assert source.permissions == ["network", "secrets"]
    assert source.trust_tier == "operator_code"
    assert source.install_policy == "operator_only"
    assert style.permissions == ["layout"]
    assert style.trust_tier == "data_only"
    assert style.install_policy == "user_safe"


def test_unknown_capability_kind_fails_closed_typed() -> None:
    bad = {**_source(), "capabilities": [{"kind": "reader_overlay", "entry": "render"}]}
    with pytest.raises(UnsupportedCapabilityError) as caught:
        parse_package(bad)
    assert caught.value.code == "unsupported_capability"
    assert caught.value.http_status == 422
    assert "reader_overlay" in str(caught.value)


def test_mismatched_capability_contract_fails_closed_typed() -> None:
    bad = {
        **_source(),
        "capabilities": [
            {"kind": "source", "contract": "style-pack@1", "entry": "fetch", "permissions": []}
        ],
    }
    with pytest.raises(UnsupportedCapabilityError) as caught:
        parse_package(bad)
    assert caught.value.code == "unsupported_capability"
    assert "style-pack@1" in str(caught.value)


def test_a_capability_cannot_claim_another_kinds_permission() -> None:
    bad = {
        **_style(),
        "capabilities": [{"kind": "style", "entry": "styles/x", "permissions": ["network"]}],
    }
    with pytest.raises(InvalidCapabilityError) as caught:
        parse_package(bad)
    assert caught.value.code == "invalid_capability"
    assert "network" in str(caught.value)


def test_source_manifest_derives_permissions_and_code_tier() -> None:
    row = {
        "id": "spotify",
        "version": "1.0.0",
        "manifest": {
            "id": "spotify",
            "name": "Spotify",
            "version": "1.0.0",
            "sdk": ">=1.0,<2.0",
            "auth_provider": "spotify",
            "config_schema": {"type": "object", "properties": {}},
        },
    }
    package = parse_package(_source_package_manifest(row))
    capability = package.capabilities[0]
    assert package.id == "spotify"
    assert capability.kind == "source"
    assert capability.permissions == ["network", "secrets"]
    assert capability.trust_tier == "operator_code"
    assert capability.install_policy == "operator_only"


def test_used_by_is_scoped_per_capability_without_leaking_across_papers() -> None:
    combined = parse_package(
        {
            **_source(),
            "id": "combined",
            "capabilities": [
                {
                    "id": "combined.source",
                    "kind": "source",
                    "entry": "fetch",
                    "permissions": ["network"],
                },
                {
                    "id": "combined.style",
                    "kind": "style",
                    "entry": "styles/combined",
                    "permissions": ["layout"],
                },
            ],
        }
    )
    attached = _attach_used_by(combined, {"combined": ["My Tea"]}, {"combined.style": ["My Tea"]})
    source, style = attached.capabilities
    assert source.used_by == ["My Tea"]
    assert style.used_by == ["My Tea"]
    other = _attach_used_by(combined, {}, {})
    assert all(cap.used_by == [] for cap in other.capabilities)


def test_toggling_one_capability_leaves_others_and_the_original_unchanged() -> None:
    combined = parse_package(
        {
            **_source(),
            "id": "combined",
            "capabilities": [
                {
                    "id": "combined.source",
                    "kind": "source",
                    "entry": "fetch",
                    "permissions": ["network"],
                },
                {
                    "id": "combined.style",
                    "kind": "style",
                    "entry": "styles/combined",
                    "permissions": ["layout"],
                },
            ],
        }
    )
    before = combined.model_dump()
    disabled = toggle_capability(combined, "combined.style", enabled=False)
    assert combined.model_dump() == before
    assert [cap.status for cap in disabled.capabilities] == ["enabled", "disabled"]
    assert [cap.permissions for cap in disabled.capabilities] == [["network"], ["layout"]]
    assert disabled.version == combined.version
    assert disabled.id == combined.id
    again = toggle_capability(disabled, "combined.style", enabled=True)
    assert [cap.status for cap in again.capabilities] == ["enabled", "enabled"]
    with pytest.raises(UnsupportedCapabilityError):
        toggle_capability(combined, "missing", enabled=False)
