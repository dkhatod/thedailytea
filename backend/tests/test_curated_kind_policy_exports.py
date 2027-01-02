"""The committed frontend kind table is exactly what the registry exports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.curated.contracts import kind_policy, kind_policy_export

ROOT = Path(__file__).parents[2]
GENERATED = ROOT / "frontend" / "src" / "lib" / "generated" / "kindPolicy.ts"
export = kind_policy_export


def _document() -> dict[str, Any]:
    return json.loads(kind_policy.TABLE.read_text(encoding="utf-8"))


def test_a_row_field_change_moves_the_generated_export_with_no_code_change() -> None:
    base = export.export(kind_policy.table())
    document = _document()
    article = next(row for row in document["kinds"] if row["kind"] == "article")
    article["words"]["label"] = "Essay"
    grown = export.export(kind_policy.KindTable.model_validate(document))
    assert "label: 'Essay'" in grown
    assert grown != base


def test_a_seeded_renderer_or_row_addition_moves_the_export() -> None:
    base = export.export(kind_policy.table())
    document = _document()
    row = next(row for row in document["kinds"] if row["kind"] == "video")
    row["renderer"] = "photo"
    changed = export.export(kind_policy.KindTable.model_validate(document))
    assert "{ kind: 'video', label: 'Video', renderer: 'photo' }" in changed
    assert changed != base
    extended = _document()
    extended["kinds"].append(
        {
            "kind": "festival",
            "words": {"label": "Festival", "selectable": True},
            "editor": {
                "feature": False,
                "reading": False,
                "coming_up": False,
                "length_unit": "watch",
            },
            "rundown_group": "watch",
            "facets": {"adapter": "event", "aspect": None},
            "renderer": "photo",
            "form": "event",
            "envelope": True,
        }
    )
    grown = export.export(kind_policy.KindTable.model_validate(extended))
    assert "{ kind: 'festival', label: 'Festival', renderer: 'photo' }" in grown


def test_the_committed_kind_rows_are_exactly_what_the_registry_exports() -> None:
    expected = export.export(kind_policy.table())
    committed = GENERATED.read_text(encoding="utf-8") if GENERATED.exists() else ""
    if committed != expected:
        for index, (before, after) in enumerate(
            zip(committed.splitlines(), expected.splitlines(), strict=False), start=1
        ):
            if before != after:
                raise AssertionError(
                    f"kindPolicy.ts:{index} is stale\n"
                    f"  committed: {before}\n"
                    f"  registry:  {after}\n"
                    "run `uv run python scripts/export_style_rows.py`"
                )
        raise AssertionError(
            "kindPolicy.ts is stale (a line count differs) — "
            "run `uv run python scripts/export_style_rows.py`"
        )
    assert "export const KIND_ROWS" in committed
    assert "export const KIND_FALLBACK_RENDERER" in committed


def test_the_generated_type_helpers_normalize_versioned_types() -> None:
    committed = GENERATED.read_text(encoding="utf-8")
    assert "export function kindKey(type: string): string" in committed
    assert "return type.split('@', 1)[0] ?? type;" in committed
    assert "export function rendererForType(type: string): string" in committed
    assert "kindRowFor(type)?.renderer ?? KIND_FALLBACK_RENDERER" in committed
    assert "export function labelForType(type: string): string" in committed
    assert "{ kind: 'photo', label: 'Photo', renderer: 'photo' }" in committed
