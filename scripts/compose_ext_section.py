"""Section-pack helpers shared by the composition pack front door."""

# ruff: noqa: E402

from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT), str(ROOT / "backend"), str(SCRIPTS / "probes")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from engine_ab_space import measure as page_space  # pyrefly: ignore[missing-import]

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.pack import PackError
from app.curated.contracts.presentation import unsupported_presentation_features
from app.curated.flow.section_engine import compose_sections
from app.curated.flow.section_resolve import resolve_section
from app.curated.style_packs import read_section_pack


def section_findings(
    pack_dir: Path, manifest: Any, style: Any, shown: str
) -> list[tuple[str, str, str, str]]:
    """(code, path, message, fix) tuples for one section pack's contract and preview."""
    out: list[tuple[str, str, str, str]] = []
    try:
        _manifest, contract, preview = read_section_pack(pack_dir)
    except PackError as error:
        code = (
            "section_contract_invalid" if error.code == "section_contract_invalid" else error.code
        )
        return [(code, shown, error.message, error.fix)]
    if contract.schema_version != manifest.schema_version:
        out.append(
            (
                "section_contract_invalid",
                shown,
                f"section.json schema_version {contract.schema_version!r} does not match "
                f"pack.json {manifest.schema_version!r}",
                f"Set both to {SCHEMA_VERSION!r}.",
            )
        )
    unknown_scores = sorted(set(contract.capability_scores) - set(contract.capability_blocks))
    if unknown_scores:
        out.append(
            (
                "section_contract_invalid",
                shown,
                f"capability_scores names unmapped capabilities: {', '.join(unknown_scores)}",
                "Map each capability in capability_blocks or remove it from capability_scores.",
            )
        )
    unknown_order = sorted(set(contract.reading_order) - set(contract.capability_blocks))
    if unknown_order:
        out.append(
            (
                "section_contract_invalid",
                shown,
                f"reading_order names unmapped capabilities: {', '.join(unknown_order)}",
                "Map each capability in capability_blocks or remove it from reading_order.",
            )
        )
    if style is not None:
        known_frames = {frame.frame_id for frame in style.frames}
        unknown = [one for one in preview.frames if one not in known_frames]
        if not preview.frames or unknown:
            out.append(
                (
                    "section_preview_invalid",
                    shown,
                    f"preview frames {', '.join(unknown) or 'none'} are not in "
                    f"{', '.join(sorted(known_frames))}",
                    "List known frame ids in preview.json frames.",
                )
            )
        missing_roles = [
            role for role in contract.type_roles.model_dump().values() if role not in style.types
        ]
        if missing_roles:
            out.append(
                (
                    "section_contract_invalid",
                    shown,
                    f"section.json type_roles names missing style roles: "
                    f"{', '.join(sorted(set(missing_roles)))}",
                    "Name roles the base style's type sheet states.",
                )
            )
    required_sources = {
        requirement.source
        for requirement in preview.input.constraints.require
        if requirement.source
    }
    overlap = sorted(set(preview.input.constraints.optional) & required_sources)
    if overlap:
        out.append(
            (
                "section_preview_invalid",
                shown,
                f"preview optional sources are required by require: {', '.join(overlap)}",
                "Remove those sources from constraints.optional or remove the require entry; "
                "required sources cannot be dropped during fit.",
            )
        )
    if contract.presentation is not None and style is not None:
        selected = contract.presentation
        for family, feature in unsupported_presentation_features(style.presentation, selected):
            out.append(
                (
                    "presentation_recipe_unsupported",
                    shown,
                    f"presentation selection names {family} {feature!r}, unsupported in Slice A",
                    "Add the named presentation row in presentation.json or disable the "
                    "Slice B/C feature; Slice A implements the quiet sheet only.",
                )
            )
        sheet = style.presentation.sheets.get(selected.sheet)
        if sheet is not None:
            for frame_id in preview.frames:
                if frame_id not in sheet.frames:
                    out.append(
                        (
                            "sheet.frame_missing",
                            shown,
                            f"preview frame {frame_id!r} has no slot boxes in {selected.sheet}",
                            "Author per-frame slot boxes for every preview frame; Slice A never "
                            "scales A4 to phone.",
                        )
                    )
        furniture_roles = {"masthead", "folio", "swatch"}
        roles = selected.roles.model_dump()
        frames_by_id = {frame.frame_id: frame for frame in style.frames}
        for key, role_name in roles.items():
            if role_name not in style.types:
                out.append(
                    (
                        "section_contract_invalid",
                        shown,
                        f"presentation role {key} names missing style role {role_name!r}",
                        "Add the generic role in tokens.json or name a role the pack states.",
                    )
                )
                continue
            furniture = key in furniture_roles or role_name in ("label", "kicker")
            floor = style.tokens.furniture_floor_px if furniture else style.tokens.floor_px
            for frame_id, frame in frames_by_id.items():
                spec = frame.type_scale.spec(role_name, style.types[role_name])
                if float(spec.size_px) < float(floor):
                    out.append(
                        (
                            "section_contract_invalid",
                            shown,
                            f"role {role_name!r} is {spec.size_px} px on {frame_id}, below "
                            f"the {floor} px floor",
                            "Raise the token size to the house floor; Slice A has no waiver.",
                        )
                    )
    resolved = resolve_section(contract, preview.input)
    if resolved.status != "ok":
        code = resolved.reasons[-1].code if resolved.reasons else "refused"
        out.append(
            (
                "section_preview_invalid",
                shown,
                f"preview input resolves to a refusal ({code})",
                "Fix the preview fixture offers, constraints or required fields.",
            )
        )
    source_problems = {
        "facts_missing",
        "rows_not_complete",
        "image_missing",
        "image_unavailable",
        "credit_missing",
        "caption_missing",
        "zone_invalid",
        "event_invalid",
        "capability_unsupported",
        "capability_not_allowed",
    }
    for one in resolved.reasons:
        if one.code in source_problems:
            out.append(
                (
                    "section_preview_invalid",
                    shown,
                    f"preview source {one.params.get('source', '?')} is invalid ({one.code})",
                    "Fix the source facts, credit, zone, aware instants or declare/map its "
                    "capability in section.json capability_blocks.",
                )
            )
    return out


def frame_box(frame: Any) -> dict[str, Any]:
    columns = []
    left = frame.margin_left_px
    for width in frame.columns_px:
        columns.append({"x_px": left, "w_px": width})
        left += width + frame.gutter_px
    return {
        **frame.model_dump(mode="json"),
        "content": {
            "x_px": frame.margin_left_px,
            "y_px": frame.margin_top_px,
            "w_px": frame.content_px,
            "h_px": frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
        },
        "columns": columns,
    }


def compose_section_results(
    manifest: Any,
    style: Any,
    contract: Any,
    preview: Any,
    *,
    started: float,
) -> tuple[dict[str, Any], float, float]:
    composed_started = time.perf_counter()
    edited = composed_started - started
    results = compose_sections(
        style, contract, preview.input, frames=preview.frames, page_id=manifest.id
    )
    return results, edited, time.perf_counter() - composed_started


def section_preview_result(
    manifest: Any,
    style: Any,
    contract: Any,
    preview: Any,
    *,
    started: float,
    measured: tuple[dict[str, Any], float, float] | None = None,
) -> dict[str, Any]:
    results, edited, composed = (
        compose_section_results(manifest, style, contract, preview, started=started)
        if measured is None
        else measured
    )
    frames = {frame.frame_id: frame for frame in style.frames}
    measures: dict[str, Any] = {}
    for frame_id, result in results.items():
        plan = result.plan
        pages = plan.pages if plan is not None else []
        spaces = [page_space(frames[frame_id], page) for page in pages]
        slack = sorted(float(page.slack_px) for page in pages)
        desk_pages: dict[str, list[int]] = {}
        for page in pages:
            desk_pages.setdefault(page.desk or "-", []).append(page.n)
        reasons: Counter[str] = Counter()
        if pages:
            for page in pages:
                for one in page.reasons:
                    reasons[f"{one.kind}.{one.code}"] += 1
        else:
            for one in result.reasons:
                reasons[f"{one.kind}.{one.code}"] += 1
        pack_pages = [
            {
                "n": page.n,
                "desk": page.desk,
                "slack_px": float(page.slack_px),
                "foot_px": space.foot_px,
                "air_px": space.air_px,
                "hole_px": space.hole_px,
            }
            for page, space in zip(pages, spaces, strict=True)
            if page.desk == manifest.id
        ]
        measures[frame_id] = {
            "pages": len(pages),
            "desks": desk_pages,
            "pack_pages": pack_pages,
            "slack_px": {
                "min": slack[0] if slack else None,
                "median": round(median(slack), 1) if slack else None,
                "max": slack[-1] if slack else None,
            },
            "foot_px": sorted(space.foot_px for space in spaces),
            "air_px": sum(space.air_px for space in spaces),
            "hole_px": max((space.hole_px for space in spaces), default=0),
            "reasons": dict(sorted(reasons.items())),
            "critic": None,
            "section": {
                "form": result.form,
                "refused": result.refused,
                "dropped": list(result.dropped),
                "used_paragraphs": result.used_paragraphs,
                "total_paragraphs": result.total_paragraphs,
            },
        }
    return {
        "pack": manifest.id,
        "version": manifest.version,
        "schema_version": manifest.schema_version,
        "kind": manifest.kind,
        "desks": [manifest.id],
        "digest": style.pack.digest if style.pack is not None else "",
        "style": {"name": style.name, "version": style.version},
        "source": f"section_preview:{manifest.id}",
        "frames": measures,
        "timings": {
            "edit": round(edited, 3),
            "compose": round(composed, 3),
            "total": round(time.perf_counter() - started, 3),
        },
    }


def section_bundle(
    manifest: Any,
    style: Any,
    contract: Any,
    preview: Any,
    *,
    measured: tuple[dict[str, Any], float, float] | None = None,
) -> dict[str, Any]:
    results = (
        compose_sections(style, contract, preview.input, frames=preview.frames, page_id=manifest.id)
        if measured is None
        else measured[0]
    )
    frames = {frame.frame_id: frame for frame in style.frames}
    entries = []
    for frame_id, result in results.items():
        frame = frames[frame_id]
        entries.append(
            {
                "frame": frame_box(frame),
                "plan": result.plan.model_dump(mode="json") if result.plan is not None else None,
                "refusal": None
                if result.plan is not None
                else (result.reasons[-1].code if result.reasons else "refused"),
                "findings": [],
                "edition_findings": [
                    {"kind": one.kind, "code": one.code, "params": dict(one.params)}
                    for one in result.reasons
                    if one.code in ("body_truncated", "optional_dropped", "no_form_fit")
                ],
                "report": {},
            }
        )
    return {
        "schema_version": "review/1",
        "kind": "section",
        "edition_id": f"section-{preview.input.id}",
        "source_desks": {manifest.id: manifest.id},
        "source_desks_stated": True,
        "label": preview.input.name,
        "date": preview.input.date or "",
        "measured": None,
        "inputs": None,
        "reason_text": {
            code: {"says": text.says, "control": text.control}
            for code, text in style.reason_text.items()
        },
        "frames": entries,
        "editorial": None,
        "items": {},
        "pictures": {},
        "badness": None,
        "findings": [],
        "critic": {"status": "unjudged", "findings": 0},
        "answer_key": None,
    }


__all__ = [
    "compose_section_results",
    "frame_box",
    "section_bundle",
    "section_findings",
    "section_preview_result",
]
