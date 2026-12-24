#!/usr/bin/env python3
"""The one front door for composition style/desk packs: new, check, list, preview.

uv run python scripts/compose_ext.py list
uv run python scripts/compose_ext.py new desk <id> [--dir <packs-dir>] [--name <name>]
uv run python scripts/compose_ext.py check [<pack-folder-or-id>]
uv run python scripts/compose_ext.py preview [<pack-folder-or-id>] [--day <corpus-day>]
make compose-ext ARGS="check essays"
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT), str(ROOT / "backend"), str(SCRIPTS / "probes")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from compose_ext_core import (  # noqa: E402  # pyrefly: ignore[missing-import]
    DEMO_ID,
    DEMO_OWNER,
    DOCS,
    EXAMPLE_DIR,
    ExtError,
    check_targets,
    fixture_file_ok,
    read_preview,
    scaffold,
)
from engine_ab_space import measure as page_space  # noqa: E402  # pyrefly: ignore[missing-import]
from pydantic import ValidationError  # noqa: E402

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.contracts.pack import PackError  # noqa: E402
from app.curated.editor import PRESETS, Edition, edit  # noqa: E402
from app.curated.probes import review  # noqa: E402
from app.curated.probes.fixture_inputs import fixture_facts  # noqa: E402
from app.curated.style_packs import PACKS, pack_paths, pack_style, read_pack  # noqa: E402
from app.services.curated_compose import compose_plans  # noqa: E402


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


def preview(pack_dir: Path, *, day: str | None = None) -> dict[str, Any]:
    try:
        manifest, _row_bytes, _rows = read_pack(pack_dir)
        style = pack_style(pack_dir)
    except PackError as error:
        raise ExtError(error.code, f"{error.message} Fix: {error.fix}", 1) from error
    except ValidationError as error:
        raise ExtError("style_invalid", str(error), 1) from error
    fixture, why = read_preview(pack_dir, manifest, style)
    if why:
        raise ExtError("preview_invalid", why, 1)
    ok, why = fixture_file_ok(fixture, style)
    if not ok:
        raise ExtError("preview_invalid", why, 1)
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
        plan = edit(edition, cut_rule=style.body_cut, style=style)
        source = f"curated_fixture:{fixture['preset']}:{fixture['date']}"
    edited = time.perf_counter() - started
    composed_started = time.perf_counter()
    plans = compose_plans(
        style=style,
        editorial=plan,
        facts=facts,
        frames=tuple(str(one) for one in fixture["frames"]),
    )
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
        measures[frame_id] = {
            "pages": len(page_plan.pages),
            "desks": desk_pages,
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
