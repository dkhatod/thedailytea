"""The style/desk pack loader: manifests, additive row merges and the base style document.

This module owns reading style fragments and packs; `app.curated.styles` owns the public,
cached `load_style` / `style_document` entry points that call it.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Any

from .contracts.common import SCHEMA_VERSION
from .contracts.pack import PackError, PackManifest, pack_identity
from .contracts.presentation import merge_presentation_row
from .contracts.procedural_section import SECTION_FILE, SectionContract, SectionPreview
from .contracts.style import Style
from .contracts.tokens import TokenError, sheet_for

STYLES = Path(__file__).parent / "styles"

PACKS = Path(__file__).parent / "packs"

OVERRIDE_ROW = "tokens.json"

STYLE_PARTS = (
    "faces",
    "paper",
    "looks",
    "blocks",
    "effects",
    "covers",
    "rules",
    "desks",
    "forms",
    "bid_terms",
    "words",
    "mood",
    "art",
    "beat",
    "pictures",
    "presentation",
)


def base_vocabulary(style_dir: Path) -> dict[str, tuple[str, ...]]:
    """Every string key or value the base style rows state, with where each is stated."""
    if not style_dir.is_dir():
        return {}
    found: dict[str, set[str]] = {}

    def walk(file_name: str, value: object, where: str) -> None:
        def note(term: str, place: str) -> None:
            found.setdefault(term, set()).add(f"{file_name}:{place}")

        if isinstance(value, str):
            note(value, where)
        elif isinstance(value, dict):
            for key, item in value.items():
                child = f"{where}.{key}" if where else str(key)
                note(str(key), child)
                walk(file_name, item, child)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                walk(file_name, item, f"{where}[{index}]")

    for path in sorted(style_dir.glob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        walk(path.name, document, "")
    return {term: tuple(sorted(places)) for term, places in found.items()}


def check_house_ids(style_name: str, ids: Sequence[tuple[str, str]]) -> PackError | None:
    """Refuse a pack or desk id the base style vocabulary already states."""
    vocabulary = base_vocabulary(STYLES / style_name)
    for kind, name in ids:
        places = vocabulary.get(name)
        if places is None:
            continue
        where = ", ".join(places)
        if kind == "pack id":
            fix = (
                "Rename the pack folder and pack.json id to a unique id the base style rows do "
                "not state; ids must stay unique so the core/frontend name scan can tell pack "
                "names from house vocabulary."
            )
        else:
            fix = (
                "Rename the desk row id and every provides desk:<id> to a unique id the base "
                "style rows do not state; ids must stay unique so the core/frontend name scan "
                "can tell pack names from house vocabulary."
            )
        return PackError(
            "id_house_vocabulary",
            f"{kind} {name!r} appears in base style {style_name!r} vocabulary at {where}",
            fix,
        )
    return None


def merge_fragment(document: dict[str, Any], part: str, fragment: dict[str, Any]) -> dict[str, Any]:
    """Merge one fragment into the document, extending lists and adding named entries."""
    for key, value in fragment.items():
        earlier = document.get(key)
        if key == "schema_version" and earlier is not None and earlier != value:
            raise ValueError(f"{part}.json has a conflicting schema_version")
        if isinstance(value, list) and isinstance(earlier, list):
            document[key] = [*earlier, *value]
        elif isinstance(value, list) and isinstance(earlier, dict):
            entries = dict(earlier)
            for entry in value:
                if not isinstance(entry, dict) or "id" not in entry:
                    raise ValueError(
                        f"{part}.json extends {key!r} with a list, so every entry states an `id`"
                    )
                name = entry["id"]
                if name in entries:
                    raise ValueError(f"{part}.json states the {key[:-1]} id {name!r} twice")
                entries[name] = {one: rest for one, rest in entry.items() if one != "id"}
            document[key] = entries
        else:
            document[key] = value
    return document


def base_document(name: str) -> dict[str, Any]:
    """The named style directory's fragments merged, before the token sheet resolves them."""
    directory = STYLES / name
    if not directory.is_dir():
        raise FileNotFoundError(f"no style directory {name!r} under {STYLES}")
    document: dict[str, Any] = {}
    for part in STYLE_PARTS:
        fragment = json.loads((directory / f"{part}.json").read_text())
        merge_fragment(document, part, fragment)
    return document


@cache
def house_formats() -> frozenset[str]:
    """The format keys the house style rows state: the base formats every pack inherits."""
    found: set[str] = set()
    for directory in sorted(STYLES.iterdir()):
        row = directory / "desks.json"
        if directory.is_dir() and row.is_file():
            found.update(json.loads(row.read_text(encoding="utf-8")).get("formats", {}))
    return frozenset(found)


def pack_added_formats(style: Style) -> frozenset[str]:
    """The formats a pack adds: the keys the house rows do not state.

    Provenance is the base rows on disk, never a template-table guess: a house format outside
    `TEMPLATE_ORDER` such as `wire` stays the house paper's, and only a pack's added format binds
    its declared row and module blocks.
    """
    if style.pack is None:
        return frozenset()
    return frozenset(style.formats) - house_formats()


def pack_paths(directory: Path = PACKS) -> tuple[Path, ...]:
    """Every pack folder under a packs directory, in id order."""
    if not directory.is_dir():
        return ()
    return tuple(
        path
        for path in sorted(directory.iterdir())
        if path.is_dir() and not path.name.startswith(".")
    )


def read_pack(pack_dir: Path) -> tuple[PackManifest, dict[str, bytes], dict[str, dict[str, Any]]]:
    """One pack folder's manifest, its row bytes and its parsed rows, with fix-bearing errors."""
    manifest_path = pack_dir / "pack.json"
    if not manifest_path.is_file():
        raise PackError(
            "missing_manifest",
            f"{pack_dir} has no pack.json",
            "Add pack.json beside the rows; copy scripts/compose_ext_recipe/desk/pack.json.tmpl.",
        )
    try:
        manifest = PackManifest.model_validate_json(manifest_path.read_text())
    except ValueError as error:
        raise PackError(
            "manifest_unreadable",
            f"{manifest_path}: {error}",
            "Fix pack.json to the pack contract: id, version, schema_version, kind, owner, "
            "description, rows, provides.",
        ) from error
    if manifest.schema_version != SCHEMA_VERSION:
        raise PackError(
            "schema_version_mismatch",
            f"{manifest_path}: schema_version {manifest.schema_version!r} does not match the "
            f"style schema {SCHEMA_VERSION!r}",
            f"Set schema_version to {SCHEMA_VERSION!r} or change the style contract first.",
        )
    if manifest.kind == "style":
        if OVERRIDE_ROW not in manifest.rows:
            raise PackError(
                "style_tokens_missing",
                f"{manifest_path}: a style pack must list {OVERRIDE_ROW} in rows",
                f"Add {OVERRIDE_ROW} overriding at least one colour, type or space leaf, "
                "or use kind desk for a desk pack.",
            )
        expected = f"style:{manifest.id}"
        if manifest.provides != (expected,):
            raise PackError(
                "capability_unknown",
                f"{manifest_path}: style pack provides {list(manifest.provides)!r}; "
                f"it must provide exactly {expected!r}",
                f'Set provides to ["{expected}"].',
            )
    allowed = (*STYLE_PARTS, "tokens") if manifest.kind in ("style", "section") else STYLE_PARTS
    row_bytes: dict[str, bytes] = {}
    rows: dict[str, dict[str, Any]] = {}
    for name in manifest.rows:
        if name == SECTION_FILE:
            if manifest.kind != "section":
                raise PackError(
                    "row_unknown",
                    f"{manifest_path}: {SECTION_FILE} belongs only to a section pack",
                    "Set kind to section or drop section.json from rows.",
                )
            part = "section"
        else:
            part = name.removesuffix(".json")
            if not name.endswith(".json") or part not in allowed:
                message = f"{manifest_path}: rows names {name!r}, which is not a style fragment"
                if part == "tokens":
                    message += "; token overrides require kind style or section"
                raise PackError(
                    "row_unknown",
                    message,
                    f"Use one of: {', '.join(f'{one}.json' for one in allowed)}",
                )
        path = pack_dir / name
        if not path.is_file():
            raise PackError(
                "missing_row",
                f"{pack_dir}: manifest rows names {name!r}, which is missing",
                f"Add {name} beside pack.json or drop it from rows.",
            )
        raw = path.read_bytes()
        try:
            fragment = json.loads(raw)
        except ValueError as error:
            raise PackError(
                "row_unreadable",
                f"{path}: {error}",
                f"Fix {name} to valid JSON matching the existing style row shape.",
            ) from error
        if not isinstance(fragment, dict):
            raise PackError(
                "row_unreadable",
                f"{path}: a style fragment is a JSON object",
                f"Make {name} a JSON object.",
            )
        row_bytes[name] = raw
        rows[name] = fragment
    return manifest, row_bytes, rows


ID_FIELDS: tuple[str, ...] = (
    "id",
    "frame_id",
    "look_id",
    "family_id",
    "route_id",
    "option_id",
    "treatment",
    "opener_id",
    "picture_kind",
)


def _entry_identity(entry: object) -> tuple[str, str] | None:
    """One list row's identity key and value, or None when the row states none."""
    if not isinstance(entry, dict):
        return None
    for field in ID_FIELDS:
        value = entry.get(field)
        if isinstance(value, str) and value:
            return field, value
    return None


def merge_pack_fragment(
    document: dict[str, Any], part: str, fragment: dict[str, Any]
) -> dict[str, Any]:
    """Extend a base style with one pack row; a restated base row is refused, never overwritten."""
    for key, value in fragment.items():
        if key == "schema_version":
            if value != document.get("schema_version") or value != SCHEMA_VERSION:
                raise PackError(
                    "schema_version_mismatch",
                    f"{part}.json: schema_version {value!r} does not match the style schema "
                    f"{SCHEMA_VERSION!r}",
                    f"Set schema_version to {SCHEMA_VERSION!r} in {part}.json.",
                )
            continue
        if key in ("name", "version"):
            raise PackError(
                "manifest_owns_identity",
                f"{part}.json states {key!r}; a pack manifest owns its id and version",
                "Remove name/version from the pack row and set id and version in pack.json.",
            )
        earlier = document.get(key)
        if isinstance(value, dict) and isinstance(earlier, dict):
            overlap = sorted(set(value) & set(earlier))
            if overlap:
                raise PackError(
                    "row_restates_base",
                    f"{part}.json restates {key} key(s) {', '.join(overlap)}",
                    f"Name new rows in {part}.json; edit the base row in "
                    f"backend/app/curated/styles/magazine/{part}.json instead.",
                )
            document[key] = {**earlier, **value}
        elif isinstance(value, list) and isinstance(earlier, list):
            ids = {
                identity for entry in earlier if (identity := _entry_identity(entry)) is not None
            }
            for entry in value:
                identity = _entry_identity(entry)
                if identity is None:
                    continue
                field, name = identity
                if identity in ids:
                    raise PackError(
                        "row_restates_base",
                        f"{part}.json states {field} {name!r} twice; the base style or this "
                        "row already states it",
                        f"Give the new row in {part}.json a unique {field}.",
                    )
                ids.add(identity)
            document[key] = [*earlier, *value]
        elif isinstance(value, list) and isinstance(earlier, dict):
            entries = dict(earlier)
            for entry in value:
                if not isinstance(entry, dict) or "id" not in entry:
                    raise PackError(
                        "row_shape",
                        f"{part}.json extends {key!r} with a list, so every entry states an id",
                        f"State an id on every entry in {part}.json {key}.",
                    )
                name = entry["id"]
                if name in entries:
                    raise PackError(
                        "row_restates_base",
                        f"{part}.json states the {key[:-1]} id {name!r} twice",
                        f"Give the new row in {part}.json a unique id.",
                    )
                entries[name] = {one: rest for one, rest in entry.items() if one != "id"}
            document[key] = entries
        elif earlier is None:
            document[key] = value
        else:
            raise PackError(
                "row_restates_base",
                f"{part}.json states {key!r}, which the base style already states",
                f"Name only additive keys in {part}.json; edit the base row in "
                f"backend/app/curated/styles/magazine/{part}.json instead.",
            )
    return document


def pack_style_document(pack_dir: Path) -> dict[str, Any]:
    manifest, row_bytes, rows = read_pack(pack_dir)
    provided = [
        capability.partition(":")[2]
        for capability in manifest.provides
        if capability.startswith("desk:") and capability.partition(":")[2]
    ]
    desk_row = rows.get("desks.json", {}).get("desks")
    added = (
        {
            entry["id"]
            for entry in desk_row
            if isinstance(entry, dict) and isinstance(entry.get("id"), str)
        }
        if isinstance(desk_row, list)
        else set()
    )
    document = base_document(manifest.base_style)
    overrides = rows.get(OVERRIDE_ROW, None)
    for name in manifest.rows:
        if name in (SECTION_FILE, OVERRIDE_ROW):
            continue
        part = name.removesuffix(".json")
        if part == "presentation":
            try:
                document["presentation"] = merge_presentation_row(
                    document.get("presentation", {}), rows[name]
                )
            except ValueError as error:
                raise PackError(
                    "row_restates_base",
                    f"presentation.json: {error}",
                    "Name new recipe/sheet rows the base presentation does not state.",
                ) from error
            continue
        merge_pack_fragment(document, part, rows[name])
    collision = check_house_ids(
        manifest.base_style,
        [("pack id", manifest.id), *(("desk id", one) for one in sorted(set(provided) | added))],
    )
    if collision is not None:
        raise collision
    document["name"] = manifest.id
    document["version"] = manifest.version
    document["pack"] = pack_identity(manifest, row_bytes).model_dump(mode="json")
    token_source = STYLES / manifest.base_style / "tokens.json"
    try:
        return sheet_for(
            document,
            token_source,
            overrides=overrides,
            where=str(pack_dir / OVERRIDE_ROW),
            allow_new_type_roles=manifest.kind in ("style", "section"),
            allow_new_frames=manifest.kind in ("style", "section"),
        )
    except TokenError as error:
        if error.code.startswith("token_override"):
            raise PackError(
                error.code,
                str(error),
                error.fix or "Override an existing colour, type or space leaf.",
            ) from error
        if error.fix:
            raise PackError("style_invalid", str(error), error.fix) from error
        raise


def pack_style(pack_dir: Path) -> Style:
    """One pack folder's style, read fresh from disk and validated by the house loader."""
    return Style.model_validate(pack_style_document(pack_dir))


def read_section_pack(pack_dir: Path) -> tuple[PackManifest, SectionContract, SectionPreview]:
    """One section pack's manifest, typed contract and preview fixture."""
    manifest, _row_bytes, rows = read_pack(pack_dir)
    if manifest.kind != "section":
        raise PackError(
            "bad_kind",
            f"{pack_dir.name} is a {manifest.kind} pack, not a section pack",
            "Set kind to section and ship a section.json row.",
        )
    if SECTION_FILE not in rows:
        raise PackError(
            "missing_row",
            f"{pack_dir}: a section pack needs {SECTION_FILE} in rows",
            f"Add {SECTION_FILE} beside pack.json and list it in rows.",
        )
    try:
        contract = SectionContract.model_validate(rows[SECTION_FILE])
    except ValueError as error:
        raise PackError(
            "section_contract_invalid",
            f"{pack_dir / SECTION_FILE}: {error}",
            "Fix section.json to the SectionContract shape.",
        ) from error
    relative = manifest.preview
    preview_path = pack_dir / relative
    if not preview_path.is_file():
        raise PackError(
            "section_preview_invalid",
            f"{pack_dir}: preview fixture {relative!r} is missing",
            "Add preview.json as a SectionPreview with frames and input.",
        )
    try:
        preview = SectionPreview.model_validate_json(preview_path.read_text())
    except ValueError as error:
        raise PackError(
            "section_preview_invalid",
            f"{preview_path}: {error}",
            "Fix preview.json to the SectionPreview shape: frames and input.",
        ) from error
    return manifest, contract, preview


def resolve_document(name: str) -> dict[str, Any]:
    """One style name resolved to its token-resolved merged document (house dir or pack)."""
    if (STYLES / name).is_dir():
        document = base_document(name)
        return sheet_for(copy.deepcopy(document), STYLES / name / "tokens.json")
    if (PACKS / name).is_dir():
        return pack_style_document(PACKS / name)
    raise FileNotFoundError(f"no style or pack named {name!r} under {STYLES} or {PACKS}")
