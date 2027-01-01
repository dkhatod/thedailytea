"""Pack preview, bundle, geometry judge and house comparison behind scripts/compose_ext.py."""

from __future__ import annotations

import sys
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
REEL = SCRIPTS / "edition_reel"
for _path in (str(SCRIPTS), str(ROOT), str(ROOT / "backend"), str(SCRIPTS / "probes"), str(REEL)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from compose_ext_core import (  # noqa: E402  # pyrefly: ignore[missing-import]
    ExtError,
    finding,
    fixture_file_ok,
    read_preview,
    style_findings,
)
from compose_ext_section import (  # noqa: E402  # pyrefly: ignore[missing-import]
    compose_section_results,
    section_bundle,
    section_preview_result,
)
from engine_ab_space import measure as page_space  # noqa: E402  # pyrefly: ignore[missing-import]
from pydantic import ValidationError  # noqa: E402

from app.curated.contracts.pack import PackError  # noqa: E402
from app.curated.editor import PRESETS, EditError, Edition, edit  # noqa: E402
from app.curated.errors import Refusal  # noqa: E402
from app.curated.probes import review  # noqa: E402
from app.curated.probes.fixture_inputs import fixture_facts  # noqa: E402
from app.curated.probes.pack_cache import compose_cached as compose_plans  # noqa: E402
from app.curated.style_packs import pack_style, read_pack, read_section_pack  # noqa: E402
from app.curated.styles import load_style  # noqa: E402
from app.services.curated_compose import CuratedFailure  # noqa: E402


def _desk_names(manifest: Any) -> list[str]:
    return sorted(
        cap.partition(":")[2]
        for cap in manifest.provides
        if cap.partition(":")[0] in ("desk", "section") and cap.partition(":")[2]
    )


def _measures(
    style: Any, fixture: dict[str, Any], day: str | None, desks: Sequence[str]
) -> tuple[str, dict[str, Any], float, float]:
    started = time.perf_counter()
    if day is not None:
        try:
            one = review.one_day_edition(day, desks=True, style=style)
        except FileNotFoundError as error:
            raise ExtError("day_missing", str(error), 2) from error
        plan = one.plan
        facts = {item.item_id: item for item in one.pool}
        source = f"corpus:{day}"
    else:
        facts = fixture_facts()
        edition = Edition(
            edition_id="curated-fixture",
            date=date.fromisoformat(str(fixture["date"])),
            pool=list(facts.values()),
            reader_name="Preview",
            facts_version="fixture-1",
            preset=PRESETS[str(fixture["preset"])],
            source_desks={},
        )
        plan = _edit(edition, style)
        source = f"curated_fixture:{fixture['preset']}:{fixture['date']}"
    edited = time.perf_counter() - started
    composed_started = time.perf_counter()
    try:
        plans = compose_plans(
            style=style,
            editorial=plan,
            facts=facts,
            frames=tuple(str(one) for one in fixture["frames"]),
        )
    except (CuratedFailure, ValidationError) as error:
        raise _preview_refused("composer", error) from error
    composed = time.perf_counter() - composed_started
    frames = {frame.frame_id: frame for frame in style.frames}
    measures: dict[str, Any] = {}
    for frame_id, page_plan in plans.page_plans.items():
        spaces = [page_space(frames[frame_id], page) for page in page_plan.pages]
        slack = sorted(float(page.slack_px) for page in page_plan.pages)
        desk_pages: dict[str, list[int]] = {}
        for page in page_plan.pages:
            desk_pages.setdefault(page.desk or "-", []).append(page.n)
        reasons = Counter(f"{reason.kind}.{reason.code}" for reason in page_plan.findings)
        for page in page_plan.pages:
            for reason in page.reasons:
                reasons[f"{reason.kind}.{reason.code}"] += 1
        pack_pages = [
            {
                "n": page.n,
                "desk": page.desk,
                "slack_px": float(page.slack_px),
                "foot_px": space.foot_px,
                "air_px": space.air_px,
                "hole_px": space.hole_px,
            }
            for page, space in zip(page_plan.pages, spaces, strict=True)
            if not desks or page.desk in desks
        ]
        measures[frame_id] = {
            "pages": len(page_plan.pages),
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
            "critic": plans.critic.get(frame_id),
        }
    return source, measures, edited, composed


def _diff_values(left: Any, right: Any, path: str) -> list[dict[str, Any]]:
    if isinstance(left, dict) and isinstance(right, dict):
        rows: list[dict[str, Any]] = []
        for key in sorted(set(left) | set(right)):
            child = f"{path}.{key}" if path else str(key)
            if key not in left:
                rows.append({"path": child, "house": None, "pack": right[key]})
            elif key not in right:
                rows.append({"path": child, "house": left[key], "pack": None})
            else:
                rows.extend(_diff_values(left[key], right[key], child))
        return rows
    if isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        rows = []
        for index, (one, two) in enumerate(zip(left, right, strict=True)):
            rows.extend(_diff_values(one, two, f"{path}[{index}]"))
        return rows
    if left != right:
        return [{"path": path, "house": left, "pack": right}]
    return []


def _style_changes(house: Any, pack: Any) -> list[dict[str, Any]]:
    return [
        *_diff_values(
            house.tokens.model_dump(mode="json"),
            pack.tokens.model_dump(mode="json"),
            "tokens",
        ),
        *_diff_values(
            {role: spec.model_dump(mode="json") for role, spec in house.types.items()},
            {role: spec.model_dump(mode="json") for role, spec in pack.types.items()},
            "types",
        ),
        *_diff_values(
            [look.model_dump(mode="json") for look in house.looks],
            [look.model_dump(mode="json") for look in pack.looks],
            "looks",
        ),
    ]


def _summary(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "pages": row.get("pages"),
        "desks": row.get("desks"),
        "slack_px": row.get("slack_px"),
        "foot_px": row.get("foot_px"),
        "air_px": row.get("air_px"),
        "hole_px": row.get("hole_px"),
        "reasons": row.get("reasons"),
    }


def _comparison(
    base_style: str,
    house: Any,
    pack: Any,
    house_measures: Mapping[str, Any],
    pack_measures: Mapping[str, Any],
) -> dict[str, Any]:
    frames: dict[str, Any] = {}
    for frame_id, row in pack_measures.items():
        house_row = house_measures.get(frame_id) or {}
        house_slack = (house_row.get("slack_px") or {}).get("median")
        pack_slack = (row.get("slack_px") or {}).get("median")
        house_foots = house_row.get("foot_px") or []
        pack_foots = row.get("foot_px") or []
        delta = {
            "pages": int(row.get("pages") or 0) - int(house_row.get("pages") or 0),
            "slack_px_median": (
                round(float(pack_slack) - float(house_slack), 1)
                if pack_slack is not None and house_slack is not None
                else None
            ),
            "foot_px_min": (
                min(pack_foots) - min(house_foots) if pack_foots and house_foots else None
            ),
            "air_px": (row.get("air_px") or 0) - (house_row.get("air_px") or 0),
            "hole_px": (row.get("hole_px") or 0) - (house_row.get("hole_px") or 0),
        }
        frames[frame_id] = {
            "house": _summary(house_row),
            "pack": _summary(row),
            "delta": delta,
        }
    return {
        "base_style": base_style,
        "changed": _style_changes(house, pack),
        "frames": frames,
    }


def preview(pack_dir: Path, *, day: str | None = None) -> dict[str, Any]:
    manifest, style, fixture = _read_validated(pack_dir)
    desks = _desk_names(manifest)
    style_pack = manifest.kind == "style"
    started = time.perf_counter()
    if manifest.kind == "section":
        if day is not None:
            raise ExtError(
                "day_unsupported",
                "a section pack previews its fixture; --day is not supported",
                2,
            )
        contract, section_preview = fixture
        return section_preview_result(manifest, style, contract, section_preview, started=started)
    try:
        source, measures, edited, composed = _measures(style, fixture, day, desks)
    except (Refusal, CuratedFailure, ValidationError) as error:
        raise _preview_refused("composer", error) from error
    comparison = None
    if style_pack:
        house = load_style(manifest.base_style)
        house_frames = {frame.frame_id for frame in house.frames}
        house_fixture = {
            **fixture,
            "frames": [frame for frame in fixture["frames"] if frame in house_frames],
        }
        _house_source, house_measures, _house_edit, _house_compose = _measures(
            house, house_fixture, day, []
        )
        comparison = _comparison(manifest.base_style, house, style, house_measures, measures)
    result = {
        "pack": manifest.id,
        "version": manifest.version,
        "schema_version": manifest.schema_version,
        "kind": manifest.kind,
        "desks": desks,
        "digest": style.pack.digest if style.pack is not None else "",
        "style": {"name": style.name, "version": style.version},
        "source": source,
        "frames": measures,
        "timings": {
            "edit": round(edited, 3),
            "compose": round(composed, 3),
            "total": round(time.perf_counter() - started, 3),
        },
    }
    if comparison is not None:
        result["style_pack"] = True
        result["comparison"] = comparison
    return result


def _bundle_name(pack_id: str, day: str | None) -> str:
    stem = f"preview-{pack_id}"
    if day is not None:
        stem = f"{stem}-{day}"
    cleaned = "".join(ch if ch.isalnum() or ch == "-" else "-" for ch in stem.lower())
    return cleaned.strip("-")


def _style_refusal(error: ValidationError) -> ExtError:
    first = error.errors()[0]
    where = ".".join(str(one) for one in first.get("loc", ())) or "style"
    return ExtError("style_invalid", f"{where}: {first.get('msg')}", 1)


def _preview_refused(stage: str, error: Exception) -> ExtError:
    detail = str(error)
    if isinstance(error, ValidationError):
        first = error.errors()[0]
        detail = (
            f"{'.'.join(str(one) for one in first.get('loc', ())) or stage}: {first.get('msg')}"
        )
    if "Fix:" not in detail:
        fix = (
            "give each printed item one place in the paper (desk row, brief, feature or "
            "Coming up) and keep the desk's format and claim within the style's rows"
            if stage == "editor"
            else "name a declared row block and give each printed item the facts that block needs"
        )
        detail = f"{detail}; Fix: {fix}."
    return ExtError("preview_refused", f"the {stage} refused the pack preview: {detail}", 1)


def _edit(edition: Edition, style: Any) -> Any:
    try:
        return edit(edition, cut_rule=style.body_cut, style=style)
    except (EditError, ValidationError) as error:
        raise _preview_refused("editor", error) from error


def _read_validated(pack_dir: Path) -> tuple[Any, Any, Any]:
    try:
        manifest, _row_bytes, _rows = read_pack(pack_dir)
        style = pack_style(pack_dir)
    except PackError as error:
        raise ExtError(error.code, f"{error.message} Fix: {error.fix}", 1) from error
    except ValidationError as error:
        raise _style_refusal(error) from error
    except FileNotFoundError as error:
        raise ExtError(
            "base_style_missing",
            f"{error}; Fix: set base_style in pack.json to an existing style directory, "
            "e.g. magazine.",
            1,
        ) from error
    except ValueError as error:
        raise ExtError(
            "style_invalid",
            f"{error}; Fix: fix the pack or base style row named above.",
            1,
        ) from error
    findings = style_findings(style, pack_dir.name)
    if findings:
        first = findings[0]
        raise ExtError(first.code, f"{first.path}: {first.message} Fix: {first.fix}", 1)
    if manifest.kind == "section":
        try:
            _manifest, contract, section_preview = read_section_pack(pack_dir)
        except PackError as error:
            raise ExtError(error.code, f"{error.message} Fix: {error.fix}", 1) from error
        return manifest, style, (contract, section_preview)
    fixture, why = read_preview(pack_dir, manifest, style)
    if why:
        raise ExtError("preview_invalid", why, 1)
    ok, why = fixture_file_ok(fixture, style)
    if not ok:
        raise ExtError("preview_invalid", why, 1)
    return manifest, style, fixture


def _section_station(
    manifest: Any,
    style: Any,
    contract: Any,
    section_preview: Any,
    *,
    measured: tuple[dict[str, Any], float, float] | None = None,
) -> dict[str, Any]:
    return {
        "manifest": manifest,
        "style": style,
        "bundle": section_bundle(manifest, style, contract, section_preview, measured=measured),
        "fixture": {"frames": list(section_preview.frames)},
        "desks": _desk_names(manifest),
        "contract": contract,
        "preview": section_preview,
    }


def station_bundle(pack_dir: Path, *, day: str | None = None) -> dict[str, Any]:
    manifest, style, fixture = _read_validated(pack_dir)
    if manifest.kind == "section":
        if day is not None:
            raise ExtError(
                "day_unsupported",
                "a section pack previews its fixture; --day is not supported",
                2,
            )
        contract, section_preview = fixture
        return _section_station(manifest, style, contract, section_preview)
    from app.curated.flow import cuts_for

    source_desks: dict[str, str] = {}
    if day is not None:
        try:
            one = review.one_day_edition(day, desks=True, style=style)
        except FileNotFoundError as error:
            raise ExtError("day_missing", str(error), 2) from error
        facts = {item.item_id: item for item in one.pool}
        plan = one.plan
        kind = "real"
        source_desks = {
            str(key): str(value)
            for key, value in (one.edition.source_desks or {}).items()
            if value is not None
        }
    else:
        facts = fixture_facts()
        edition = Edition(
            edition_id="curated-fixture",
            date=date.fromisoformat(str(fixture["date"])),
            pool=list(facts.values()),
            reader_name="Preview",
            facts_version="fixture-1",
            preset=PRESETS[str(fixture["preset"])],
            source_desks={},
        )
        plan = _edit(edition, style)
        kind = "fixture"
    try:
        bundle = review.bundle_of(
            kind=kind,
            style=style,
            plan=plan,
            facts=facts,
            cuts=cuts_for(style),
            source_desks=source_desks,
            desks_stated=True,
        )
    except (Refusal, CuratedFailure) as error:
        raise _preview_refused("composer", error) from error
    return {
        "manifest": manifest,
        "style": style,
        "bundle": bundle,
        "fixture": fixture,
        "desks": _desk_names(manifest),
    }


def _wanted_frames(frames: str, known: Sequence[str]) -> tuple[str, ...]:
    wanted = tuple(one.strip() for one in frames.split(",") if one.strip())
    if not wanted:
        return tuple(known)
    unknown = [one for one in wanted if one not in known]
    if unknown:
        raise ExtError(
            "bad_frame",
            f"frames {', '.join(unknown)} are not in {', '.join(known)}",
            2,
        )
    return wanted


def _write_bundle(
    station: Mapping[str, Any],
    out_dir: Path,
    *,
    day: str | None = None,
    frames: Sequence[str] | None = None,
) -> dict[str, Any]:
    name = _bundle_name(station["manifest"].id, day)
    wanted = _wanted_frames(
        ",".join(frames or ()),
        [str(one) for one in station["fixture"]["frames"]],
    )
    from compose_days import write_bundle

    out_dir.mkdir(parents=True, exist_ok=True)
    written = write_bundle(out_dir, {"day": name, "bundle": station["bundle"], "timings": {}})
    selected: dict[str, list[int]] = {}
    for entry in station["bundle"]["frames"]:
        frame_id = entry["frame"]["frame_id"]
        if frame_id not in wanted:
            continue
        plan = entry.get("plan") or {}
        if station["manifest"].kind == "style":
            selected[frame_id] = [int(page["n"]) for page in plan.get("pages", [])]
        else:
            selected[frame_id] = [
                int(page["n"])
                for page in plan.get("pages", [])
                if page.get("desk") in station["desks"]
            ]
    pack = station["style"].pack
    return {
        "name": name,
        "path": str(out_dir / f"{name}.json"),
        "bundle_sha256": written["bundle_sha256"],
        "digest": pack.digest if pack is not None else "",
        "frames": selected,
        "desks": station["desks"],
    }


def write_preview_bundle(
    pack_dir: Path, out_dir: Path, *, day: str | None = None, frames: Sequence[str] | None = None
) -> dict[str, Any]:
    station = station_bundle(pack_dir, day=day)
    return _write_bundle(station, out_dir, day=day, frames=frames)


def preview_with_bundle(
    pack_dir: Path, out_dir: Path, *, day: str | None = None, frames: Sequence[str] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest, style, fixture = _read_validated(pack_dir)
    if manifest.kind != "section":
        bundle_report = write_preview_bundle(pack_dir, out_dir, day=day, frames=frames)
        return preview(pack_dir, day=day), bundle_report
    if day is not None:
        raise ExtError(
            "day_unsupported",
            "a section pack previews its fixture; --day is not supported",
            2,
        )
    contract, section_preview = fixture
    started = time.perf_counter()
    measured = compose_section_results(manifest, style, contract, section_preview, started=started)
    result = section_preview_result(
        manifest, style, contract, section_preview, started=started, measured=measured
    )
    station = _section_station(manifest, style, contract, section_preview, measured=measured)
    return result, _write_bundle(station, out_dir, day=day, frames=frames)


def geometry_judge(
    result: Mapping[str, Any], rendered: Mapping[str, Any] | None = None
) -> list[Any]:
    findings: list[Any] = []
    pack = str(result.get("pack", "pack"))
    desks = list(result.get("desks") or [])
    style_pack = bool(result.get("style_pack")) or not desks
    frames = result.get("frames") or {}
    for frame_id, row in frames.items():
        pack_pages = list(row.get("pack_pages") or [])
        pages = (
            pack_pages if style_pack else [one for one in pack_pages if one.get("desk") in desks]
        )
        if not pages:
            if style_pack:
                message = f"frame {frame_id} prints no page"
                fix = (
                    "Give the style pack preview fixture frames that print pages; a pack preview "
                    "must show its pages."
                )
            else:
                message = (
                    f"frame {frame_id} prints no page for desk(s) {', '.join(desks) or 'the pack'}"
                )
                fix = (
                    "Give the desk a claim and length that route material this fixture or day "
                    "holds, or adjust the preview fixture; a pack preview must show its own desk "
                    "pages."
                )
            findings.append(finding("pack_frame_absent", f"{pack}:{frame_id}", message, fix))
        for one in pages:
            for field in ("slack_px", "foot_px", "air_px", "hole_px"):
                value = one.get(field)
                if not isinstance(value, (int, float)) or value < 0:
                    findings.append(
                        finding(
                            "pack_page_unfit",
                            f"{pack}:{frame_id}:p{one.get('n')}",
                            f"page {one.get('n')} {field} is {value!r}",
                            "Fix the pack rows or layout so the page fits its frame; slack, foot, "
                            "air and hole must be measured nonnegative numbers.",
                        )
                    )
        if rendered is None or frame_id not in rendered:
            continue
        report = rendered[frame_id] or {}
        error = report.get("error")
        if error:
            findings.append(
                finding(
                    "render_error",
                    f"{pack}:{frame_id}",
                    f"real-reader render failed: {error}",
                    "Fix the reported reader or render error and run preview --render again.",
                )
            )
        got_pages = {
            int(one["n"]): one
            for one in (report.get("pages") or [])
            if isinstance(one, Mapping) and isinstance(one.get("n"), int)
        }
        for one in pages:
            number = int(one.get("n"))
            got = got_pages.get(number)
            if got is None:
                findings.append(
                    finding(
                        "render_page_missing",
                        f"{pack}:{frame_id}:p{number}",
                        f"selected page {number} has no real-reader page report",
                        "Render the selected pack pages; the station bundle and render selection "
                        "must name the same pages.",
                    )
                )
                continue
            broken = int(got.get("broken") or 0)
            missing_frames = int(got.get("missingFrames") or 0)
            if broken or missing_frames:
                findings.append(
                    finding(
                        "render_broken_picture",
                        f"{pack}:{frame_id}:p{number}",
                        f"page {number} has broken pictures {broken} and missing frames "
                        f"{missing_frames}",
                        "Warm the picture cache or fix the plan's picture addresses; a judged "
                        "page must draw every picture.",
                    )
                )
    return findings


def _finding_rows(findings: Sequence[Any]) -> list[dict[str, str]]:
    return [
        {"code": one.code, "path": one.path, "message": one.message, "fix": one.fix}
        for one in findings
    ]
