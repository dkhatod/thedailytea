#!/usr/bin/env python3
"""The one front door for composition style/desk packs: new, check, list, preview.

uv run python scripts/compose_ext.py list
uv run python scripts/compose_ext.py new desk <id> [--dir <packs-dir>] [--name <name>]
uv run python scripts/compose_ext.py check [<pack-folder-or-id>]
uv run python scripts/compose_ext.py preview [<pack-folder-or-id>] [--day <corpus-day>]
uv run python scripts/compose_ext.py preview <pack> --bundle <dir>
uv run python scripts/compose_ext.py preview <pack> [--day <corpus-day>] --render <dir>
make compose-ext ARGS="check essays"
"""

from __future__ import annotations

import argparse
import json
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
PICTURE_CACHE = ROOT / "harness-local" / "cache" / "edition-reel-pictures"
for _path in (str(SCRIPTS), str(ROOT), str(ROOT / "backend"), str(SCRIPTS / "probes"), str(REEL)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from compose_ext_core import (  # noqa: E402  # pyrefly: ignore[missing-import]
    DEMO_ID,
    DEMO_OWNER,
    DOCS,
    EXAMPLE_DIR,
    ExtError,
    check_targets,
    finding,
    fixture_file_ok,
    read_preview,
    scaffold,
    style_findings,
)
from engine_ab_space import measure as page_space  # noqa: E402  # pyrefly: ignore[missing-import]
from pydantic import ValidationError  # noqa: E402

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.contracts.pack import PackError  # noqa: E402
from app.curated.editor import PRESETS, EditError, Edition, edit  # noqa: E402
from app.curated.probes import review  # noqa: E402
from app.curated.probes.fixture_inputs import fixture_facts  # noqa: E402
from app.curated.style_packs import PACKS, pack_paths, pack_style, read_pack  # noqa: E402
from app.services.curated_compose import CuratedFailure, compose_plans  # noqa: E402


def _target_dir(target: str | None) -> Path:
    if target is None:
        raise ExtError("pack_not_found", "name a pack folder or installed id", 2)
    candidate = Path(target)
    if candidate.is_dir():
        return candidate
    installed = PACKS / target
    if installed.is_dir():
        return installed
    raise ExtError("pack_not_found", f"no pack folder or installed id {target!r}", 2)


def _desk_names(manifest: Any) -> list[str]:
    return sorted(
        cap.partition(":")[2]
        for cap in manifest.provides
        if cap.startswith("desk:") and cap.partition(":")[2]
    )


def preview(pack_dir: Path, *, day: str | None = None) -> dict[str, Any]:
    manifest, style, fixture = _read_validated(pack_dir)
    desks = _desk_names(manifest)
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
            if page.desk in desks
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
    return {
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


def _read_validated(pack_dir: Path) -> tuple[Any, Any, dict[str, Any]]:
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
    fixture, why = read_preview(pack_dir, manifest, style)
    if why:
        raise ExtError("preview_invalid", why, 1)
    ok, why = fixture_file_ok(fixture, style)
    if not ok:
        raise ExtError("preview_invalid", why, 1)
    return manifest, style, fixture


def station_bundle(pack_dir: Path, *, day: str | None = None) -> dict[str, Any]:
    manifest, style, fixture = _read_validated(pack_dir)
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
    bundle = review.bundle_of(
        kind=kind,
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts_for(style),
        source_desks=source_desks,
        desks_stated=True,
    )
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


def write_preview_bundle(
    pack_dir: Path, out_dir: Path, *, day: str | None = None, frames: Sequence[str] | None = None
) -> dict[str, Any]:
    station = station_bundle(pack_dir, day=day)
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
        selected[frame_id] = [
            int(page["n"]) for page in plan.get("pages", []) if page.get("desk") in station["desks"]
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


def geometry_judge(
    result: Mapping[str, Any], rendered: Mapping[str, Any] | None = None
) -> list[Any]:
    findings: list[Any] = []
    pack = str(result.get("pack", "pack"))
    desks = list(result.get("desks") or [])
    frames = result.get("frames") or {}
    for frame_id, row in frames.items():
        pages = [one for one in (row.get("pack_pages") or []) if one.get("desk") in desks]
        if not pages:
            findings.append(
                finding(
                    "pack_frame_absent",
                    f"{pack}:{frame_id}",
                    f"frame {frame_id} prints no page for desk(s) {', '.join(desks) or 'the pack'}",
                    "Give the desk a claim and length that route material this fixture or day "
                    "holds, or adjust the preview fixture; a pack preview must show its own desk "
                    "pages.",
                )
            )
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


def _print_findings(rows: Sequence[Mapping[str, str]]) -> None:
    for one in rows:
        print(f"{one['path']}: {one['code']}: {one['message']}\n  fix: {one['fix']}")


def _print_bundle(bundle: Mapping[str, Any]) -> None:
    pages = " ".join(
        f"{frame}={','.join(str(n) for n in numbers) or '-'}"
        for frame, numbers in bundle["frames"].items()
    )
    print(f"bundle {bundle['path']} digest {str(bundle['digest'])[:12]} {pages}")


def _print_render(rendered: Mapping[str, Any]) -> None:
    for frame_id, report in rendered.items():
        pages = report.get("pages") or []
        broken = sum(int(one.get("broken") or 0) for one in pages)
        missing = sum(int(one.get("missingFrames") or 0) for one in pages)
        numbers = ",".join(str(one.get("n")) for one in pages) or "-"
        print(
            f"render {frame_id} pages {numbers} broken {broken} missing_frames {missing} "
            f"uncached {report.get('uncached', 0)} error {report.get('error')}"
        )


def render_preview(
    pack_dir: Path,
    out_dir: Path,
    *,
    day: str | None = None,
    frames: Sequence[str] | None = None,
    cache: Path | None = None,
    allow_missing_pictures: bool = False,
) -> dict[str, Any]:
    from shutil import which

    if which("npm") is None or which("node") is None:
        raise ExtError(
            "render_unavailable",
            "real-reader render needs node and npm on PATH; use --bundle to write the station "
            "bundle without drawing it",
            2,
        )
    playwright = ROOT / "frontend" / "node_modules" / "playwright" / "index.mjs"
    if not playwright.is_file():
        raise ExtError(
            "render_unavailable",
            f"real-reader render needs Playwright at {playwright.relative_to(ROOT)}; run npm ci "
            "in frontend or use --bundle",
            2,
        )
    bundles_dir = out_dir / "bundles"
    bundle_report = write_preview_bundle(pack_dir, bundles_dir, day=day, frames=frames)
    result = preview(pack_dir, day=day)
    import page_png  # pyrefly: ignore[missing-import]

    chosen_cache = (cache or PICTURE_CACHE).expanduser().resolve()
    rendered: dict[str, Any] = {}
    for frame_id, pack_pages in bundle_report["frames"].items():
        if not pack_pages:
            rendered[frame_id] = {
                "frame": frame_id,
                "pages": [],
                "uncached": 0,
                "error": None,
                "skipped": "no pack page selected",
            }
            continue
        try:
            rendered[frame_id] = page_png.shoot(
                bundles=bundles_dir,
                out=out_dir / frame_id,
                cache=chosen_cache,
                day=bundle_report["name"],
                frame=frame_id,
                pages=",".join(str(n) for n in pack_pages),
                port=page_png.free_port(),
                missing=allow_missing_pictures,
            )
        except SystemExit as error:
            raise ExtError(
                "render_failed", f"real-reader render failed for {frame_id}: {error}", 1
            ) from error
    rows = _finding_rows(geometry_judge(result, rendered))
    payload = {**result, "bundle": bundle_report, "render": rendered, "findings": rows}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "render.json").write_text(
        json.dumps(payload, sort_keys=True, indent=1) + "\n", encoding="utf-8"
    )
    (out_dir / "preview.json").write_text(
        json.dumps(payload, sort_keys=True, indent=1) + "\n", encoding="utf-8"
    )
    return {"preview": result, "bundle": bundle_report, "render": rendered, "findings": rows}


def list_packs(
    *, packs_dir: Path = PACKS, example_dir: Path = EXAMPLE_DIR, docs_path: Path = DOCS
) -> list[str]:
    lines: list[str] = []
    for path in pack_paths(packs_dir):
        try:
            manifest, _row_bytes, _rows = read_pack(path)
        except (PackError, ValidationError) as error:
            lines.append(f"! {path.name} invalid: {error}")
            continue
        lines.append(
            f"{manifest.id} kind={manifest.kind} version={manifest.version} "
            f"schema={manifest.schema_version} owner={manifest.owner} "
            f"provides={','.join(manifest.provides)} docs={path / manifest.docs} "
            f"preview={path / manifest.preview}"
        )
    lines.append(
        f"example {DEMO_ID} kind=desk version=0.1.0 schema={SCHEMA_VERSION} owner={DEMO_OWNER} "
        f"docs={example_dir / 'README.md'} preview={example_dir / 'preview.json'}"
    )
    lines.append(f"docs {docs_path}")
    return lines


def _print_preview(result: dict[str, Any]) -> None:
    print(
        f"pack {result['pack']} {result['version']} schema {result['schema_version']} "
        f"kind {result['kind']} digest {result['digest'][:12]} style {result['style']['name']} "
        f"{result['style']['version']}"
    )
    print(f"source {result['source']}")
    for frame_id, row in result["frames"].items():
        desks = " ".join(f"{name}={len(pages)}" for name, pages in sorted(row["desks"].items()))
        slack = row["slack_px"]
        critic = row["critic"] or {}
        foots = row["foot_px"]
        print(
            f"{frame_id} pages {row['pages']} desks {desks} "
            f"slack px min {slack['min']} median {slack['median']} max {slack['max']} "
            f"foot px min {min(foots) if foots else None} "
            f"air px {row['air_px']} hole px {row['hole_px']} "
            f"badness {critic.get('badness')} critic findings {critic.get('findings')} "
            f"reasons {row['reasons']}"
        )
    timings = result["timings"]
    print(f"time edit {timings['edit']}s compose {timings['compose']}s total {timings['total']}s")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Style/desk pack front door: list, new, check, preview."
    )
    sub = parser.add_subparsers(dest="verb", required=True)
    sub.add_parser("list")
    new = sub.add_parser("new")
    new.add_argument("kind")
    new.add_argument("id")
    new.add_argument("--dir", default=str(PACKS))
    new.add_argument("--name", default=None)
    new.add_argument("--owner", default=DEMO_OWNER)
    check = sub.add_parser("check")
    check.add_argument("targets", nargs="*")
    preview_cmd = sub.add_parser("preview")
    preview_cmd.add_argument("target", nargs="?")
    preview_cmd.add_argument("--day", default=None)
    preview_cmd.add_argument("--json", action="store_true")
    preview_cmd.add_argument("--bundle", default=None)
    preview_cmd.add_argument("--render", default=None)
    preview_cmd.add_argument("--frames", default="")
    preview_cmd.add_argument("--cache", default=None)
    preview_cmd.add_argument("--allow-missing-pictures", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.verb == "list":
            print("\n".join(list_packs()))
            return 0
        if args.verb == "new":
            target = scaffold(
                args.kind, args.id, directory=Path(args.dir), name=args.name, owner=args.owner
            )
            print(f"created {target}")
            print(f"next: uv run python scripts/compose_ext.py check {target}")
            return 0
        if args.verb == "check":
            findings = check_targets(args.targets)
            for one in findings:
                print(one.render())
            if findings:
                print(f"compose-ext check: {len(findings)} finding(s), exit 1", file=sys.stderr)
                return 1
            print("compose-ext check: clean")
            return 0
        if args.verb == "preview":
            pack_dir = _target_dir(args.target)
            frames = tuple(one.strip() for one in args.frames.split(",") if one.strip()) or None
            if args.render:
                out_dir = Path(args.render).expanduser().resolve()
                report = render_preview(
                    pack_dir,
                    out_dir,
                    day=args.day,
                    frames=frames,
                    cache=Path(args.cache).expanduser().resolve() if args.cache else None,
                    allow_missing_pictures=args.allow_missing_pictures,
                )
                if args.json:
                    print(
                        json.dumps(
                            {
                                **report["preview"],
                                "bundle": report["bundle"],
                                "render": report["render"],
                                "findings": report["findings"],
                            },
                            sort_keys=True,
                            indent=2,
                        )
                    )
                else:
                    _print_preview(report["preview"])
                    _print_bundle(report["bundle"])
                    _print_render(report["render"])
                    _print_findings(report["findings"])
                if report["findings"]:
                    print(
                        f"compose-ext preview: {len(report['findings'])} finding(s), exit 1",
                        file=sys.stderr,
                    )
                    return 1
                if not args.json:
                    print(f"compose-ext preview: rendered {out_dir}")
                return 0
            if args.bundle:
                out_dir = Path(args.bundle).expanduser().resolve()
                bundle_report = write_preview_bundle(pack_dir, out_dir, day=args.day, frames=frames)
                result = preview(pack_dir, day=args.day)
                rows = _finding_rows(geometry_judge(result))
                payload = {**result, "bundle": bundle_report, "findings": rows}
                out_dir.mkdir(parents=True, exist_ok=True)
                (out_dir / "preview.json").write_text(
                    json.dumps(payload, sort_keys=True, indent=1) + "\n", encoding="utf-8"
                )
                if args.json:
                    print(json.dumps(payload, sort_keys=True, indent=2))
                else:
                    _print_preview(result)
                    _print_bundle(bundle_report)
                    _print_findings(rows)
                if rows:
                    print(
                        f"compose-ext preview: {len(rows)} finding(s), exit 1",
                        file=sys.stderr,
                    )
                    return 1
                return 0
            result = preview(pack_dir, day=args.day)
            if args.json:
                print(json.dumps(result, sort_keys=True, indent=2))
            else:
                _print_preview(result)
            return 0
    except ExtError as error:
        print(f"{error.code}: {error.message}", file=sys.stderr)
        return error.exit_code
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
