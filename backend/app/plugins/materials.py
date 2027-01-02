"""Plugin-declared material capabilities (docs/plugins.md).

A source plugin declares what material its item types offer in `materials.json` beside its
manifest: item type -> capability tags. The host reads the declaration as data; kind is the
item type slug and no engine or UI module names it. A plugin without the file declares no
material capabilities and its items are skipped with a reason, never guessed at.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path

from thedailytea_sdk.errors import ManifestError
from thedailytea_sdk.manifest import (
    PluginDeclarations,
    declarations_from_manifest,
    load_manifest,
)

MATERIALS_FILE = "materials.json"
_MATERIALS_SCHEMA = 1
_KIND_RE = re.compile(r"^[a-z][a-z0-9_.-]{0,47}$")
_CAPABILITY_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


class MaterialDeclarationError(ValueError):
    """A `materials.json` the host cannot honour, with a code and the fix."""

    def __init__(self, code: str, detail: str, fix: str) -> None:
        self.code = code
        self.detail = detail
        self.fix = fix
        super().__init__(f"{code}: {detail} Fix: {fix}")


def read_material_declaration(plugin_dir: Path) -> dict[str, tuple[str, ...]]:
    """The item type -> capability tags map a plugin folder declares, else empty."""
    path = plugin_dir / MATERIALS_FILE
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise MaterialDeclarationError(
            "unreadable",
            f"{MATERIALS_FILE}: {error}",
            f"Write {MATERIALS_FILE} as JSON with schema 1 and a materials object.",
        ) from error
    if not isinstance(raw, dict) or raw.get("schema") != _MATERIALS_SCHEMA:
        raise MaterialDeclarationError(
            "bad_schema",
            f"{MATERIALS_FILE} must be an object with schema {_MATERIALS_SCHEMA}",
            f"Set schema to {_MATERIALS_SCHEMA} in {MATERIALS_FILE}.",
        )
    raw_materials = raw.get("materials")
    if not isinstance(raw_materials, dict):
        raise MaterialDeclarationError(
            "bad_materials",
            f"{MATERIALS_FILE}.materials must be an object",
            "Map each produced item type to a list of capability tags.",
        )
    declared: dict[str, tuple[str, ...]] = {}
    for item_type, tags in raw_materials.items():
        if not isinstance(item_type, str) or not _KIND_RE.fullmatch(item_type):
            raise MaterialDeclarationError(
                "bad_kind",
                f"material type {item_type!r} is not an open kind slug",
                "Name the produced item type in lower case letters, digits, dots,"
                " dashes or underscores.",
            )
        if not isinstance(tags, list) or not tags:
            raise MaterialDeclarationError(
                "bad_capabilities",
                f"material {item_type!r} must list at least one capability tag",
                "Add the capability tags this material offers, e.g. [body, deck].",
            )
        clean: list[str] = []
        for tag in tags:
            if not isinstance(tag, str) or not _CAPABILITY_RE.fullmatch(tag):
                raise MaterialDeclarationError(
                    "bad_capability",
                    f"capability {tag!r} on {item_type!r} is not a tag",
                    "Use lower case letters, digits and underscores.",
                )
            if tag in clean:
                raise MaterialDeclarationError(
                    "duplicate_capability",
                    f"capability {tag!r} on {item_type!r} is listed twice",
                    "List each capability tag once.",
                )
            clean.append(tag)
        declared[item_type] = tuple(clean)
    return declared


def manifest_declarations_for(plugin_id: str, roots: Sequence[Path]) -> PluginDeclarations:
    """The closed facts/behaviour declaration of the plugin with this id, else empty."""
    for root in roots:
        if root is None or not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if not child.is_dir() or not (child / "plugin.toml").is_file():
                continue
            if child.name == plugin_id:
                try:
                    return declarations_from_manifest(load_manifest(child / "plugin.toml"))
                except ManifestError:
                    return PluginDeclarations()
            try:
                manifest = load_manifest(child / "plugin.toml")
            except ManifestError:
                continue
            if manifest.id == plugin_id:
                return declarations_from_manifest(manifest)
    return PluginDeclarations()


def declaration_for(plugin_id: str, roots: Sequence[Path]) -> dict[str, tuple[str, ...]]:
    """The material declaration of the plugin with this id across plugin folders, else empty."""
    for root in roots:
        if root is None or not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if not child.is_dir() or not (child / "plugin.toml").is_file():
                continue
            if child.name == plugin_id:
                return read_material_declaration(child)
            try:
                manifest = load_manifest(child / "plugin.toml")
            except ManifestError:
                continue
            if manifest.id == plugin_id:
                return read_material_declaration(child)
    return {}
