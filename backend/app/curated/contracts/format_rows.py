"""Validation of a style's format rows: its body shape, fact paths and word keys."""

from __future__ import annotations

from collections.abc import Collection, Mapping

from .desk_records import BODY_SHAPES, FORMAT_IDS, DeskRecordError, FormatSpec
from .form_route import ROW_PATHS


def validate_formats(rows: Mapping[str, FormatSpec], blocks: Collection[str]) -> None:
    """Refuse a formats map without the form names every existing plan can print."""
    for run, spec in rows.items():
        for field in ("row_block", "group_block", "module_block", "module_block_narrow"):
            if field not in spec.model_fields_set:
                continue
            named = getattr(spec, field)
            if named is not None and named not in blocks:
                raise DeskRecordError(
                    key=f"formats[{run!r}].{field}",
                    problem=f"the style has no `{named}` block in blocks.json",
                    allowed=sorted(blocks),
                    fix="Name a block the style states in blocks.json, or add that block row.",
                )
        if spec.body_shape not in BODY_SHAPES:
            raise DeskRecordError(
                key=f"formats[{run!r}].body_shape",
                problem=f"body shape {spec.body_shape!r} is not a page shape",
                allowed=BODY_SHAPES,
                fix="Name a body shape, or add its drawing with the others.",
            )
        if spec.group_by is not None and spec.group_by not in ROW_PATHS:
            raise DeskRecordError(
                key=f"formats[{run!r}].group_by",
                problem=f"unknown fact path {spec.group_by!r}",
                allowed=sorted(ROW_PATHS),
                fix="Name a typed fact path the rows may group under.",
            )
        for predicate in spec.card_when:
            if predicate.path not in ROW_PATHS:
                raise DeskRecordError(
                    key=f"formats[{run!r}].card_when.path",
                    problem=f"unknown fact path {predicate.path!r}",
                    allowed=sorted(ROW_PATHS),
                    fix="Name a typed fact path the card material states.",
                )
    missing = sorted(set(FORMAT_IDS) - set(rows))
    if missing:
        raise DeskRecordError(
            key="formats",
            problem=f"missing format rows: {', '.join(missing)}",
            allowed=FORMAT_IDS,
            fix="State a row for each format the paper can print.",
        )


def validate_format_words(formats: Collection[str], labels: Mapping[str, str]) -> None:
    """Every format names a words.json key; style owns no English sentence here."""
    for key in sorted(formats):
        if key not in labels:
            raise DeskRecordError(
                key=f"formats[{key!r}].detail_key",
                problem=f"no word row for {key!r}",
                allowed=sorted(labels),
                fix=(
                    "State this sentence in words.json, or point detail_key "
                    "at an existing word key."
                ),
            )
