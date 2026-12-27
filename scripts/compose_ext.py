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
from collections.abc import Mapping, Sequence
from pathlib import Path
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
    STYLE_DEMO_ID,
    STYLE_EXAMPLE_DIR,
    ExtError,
    check_targets,
    scaffold,
)
from compose_ext_preview import (  # noqa: E402  # pyrefly: ignore[missing-import]
    _finding_rows,
    geometry_judge,
    preview,
    preview_with_bundle,
)
from compose_ext_preview import (  # noqa: E402  # pyrefly: ignore[missing-import]
    write_preview_bundle as write_preview_bundle,
)
from pydantic import ValidationError  # noqa: E402

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.contracts.pack import PackError  # noqa: E402
from app.curated.style_packs import PACKS, pack_paths, read_pack  # noqa: E402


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
    result, bundle_report = preview_with_bundle(pack_dir, bundles_dir, day=day, frames=frames)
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
    lines.append(
        f"example {STYLE_DEMO_ID} kind=style version=0.1.0 schema={SCHEMA_VERSION} "
        f"owner={DEMO_OWNER} docs={STYLE_EXAMPLE_DIR / 'README.md'} "
        f"preview={STYLE_EXAMPLE_DIR / 'preview.json'}"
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
    comparison = result.get("comparison")
    if comparison:
        changed = ", ".join(one["path"] for one in comparison["changed"]) or "none"
        print(f"compare base {comparison['base_style']} changed {changed}")
        for frame_id, row in comparison["frames"].items():
            delta = row["delta"]
            print(
                f"delta {frame_id} pages {delta['pages']} "
                f"slack px median {delta['slack_px_median']} "
                f"foot px min {delta['foot_px_min']} "
                f"air px {delta['air_px']} hole px {delta['hole_px']}"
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
                result, bundle_report = preview_with_bundle(
                    pack_dir, out_dir, day=args.day, frames=frames
                )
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
