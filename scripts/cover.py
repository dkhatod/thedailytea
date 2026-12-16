"""The front page of a night in one screen: its bands, its display step and the rung it took.

Three lanes rebuilt this by hand tonight, each from the reader's page or a contact sheet. Every
number it prints is a record the composer or the style already wrote — the family, step, band and
deck are the `layout.cover.type_led` reason, the rung is the style's own ladder for the block the
front printed, and foot, air and hole are `engine_ab_space.spaces` — so the answer costs a read
and not a compose.

    make cover DAY=2026-12-01 FRAME=a4
    make cover DAY=2026-12-01 FRAME=phone ARGS="--pages 1,2"
    make cover ARGS="--plan shots/day-2026-12-01.json --frame a4"

With `--day`, the plan it reads is this tree's own compose entry for that day
(`compose_days.input_key`), which is the paper this worktree would print right now. When no entry
exists at that key it says so and reads the newest stored plan for the same day and frame, naming
the key it did read: a front read off another style is a real answer to a real question, and only
a labelled one is an honest one.

Exit code: 0 everything asked for was measured, 1 no plan could be read, 2 a fact the plan does
not carry. It decides nothing, so no gate runs it: `make explain ARGS=cover`.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(SCRIPTS / "edition_reel"))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import page_png  # noqa: E402  # pyrefly: ignore[missing-import]
import plan_reader  # noqa: E402  # pyrefly: ignore[missing-import]
from compose_days import (  # noqa: E402  # pyrefly: ignore[missing-import]
    DEFAULT_COMPOSE_CACHE,
    engine_key,
    file_sha256,
    input_key,
    measured_overlay,
    style_sha256,
)
from plan_reader import NOT_MEASURED, Space, Stored  # noqa: E402  # pyrefly: ignore[missing-import]
from served import unserved  # noqa: E402  # pyrefly: ignore[missing-import]

LEGEND = "0 everything asked for measured; 1 no plan to read; 2 a fact the plan does not carry"


@dataclass(frozen=True)
class Found:
    """A stored plan and the one line that says which key it came from."""

    stored: Stored
    key: str


def stored_for(day: str, frame: str) -> Found:
    """The plan `cached_compose` would return for that day and frame, without composing.

    The key is `compose_days.input_key` over the same inputs the composer folds in, and the pass
    is the composer's own second-pass rule: a plan whose pages ask for pictures the warm cache
    holds no file for is a paper this tree cannot print (ADR-0121 — the page re-negotiates to its
    type front rather than printing a frame nobody can fill), so the stored plan that answers is
    the one at the *withheld* key. Reading pass one's plan instead would show a front this tree
    will never draw: on `day-2026-12-01` a4 that is 40 pictured pages against the 39 this tree
    composes.

    When neither key has an entry it names the key and falls back to the newest stored plan for
    the same day and frame, labelled STALE: a front read off another style answers a real
    question, and only says so when it is labelled.
    """
    night = page_png.resolve_day(day)
    overlay = measured_overlay(night.measured_dir, night.name)
    inputs: dict[str, object] = {
        "day": night.name,
        "engine_sha": engine_key(),
        "corpus_sha256": file_sha256(night.corpus_dir / f"{night.name}.json"),
        "overlay_sha256": file_sha256(overlay) if overlay is not None else None,
        "style_sha256_value": style_sha256(),
        "desks": True,
    }
    key = str(input_key(**inputs))  # type: ignore[arg-type]
    absent = _unserved(DEFAULT_COMPOSE_CACHE / key, night.name)
    if absent:
        key = str(input_key(**inputs, cannot_serve=absent))  # type: ignore[arg-type]
    entry = DEFAULT_COMPOSE_CACHE / key / f"{night.name}-{frame}.json"
    if entry.is_file():
        note = f"this tree's compose key {key[:12]}"
        if absent:
            note += (
                f" · the second pass: {len(absent)} picture(s) the warm cache cannot serve, so "
                "the page re-negotiated"
            )
        return Found(plan_reader.read(entry, frame), note)
    stored = sorted(
        DEFAULT_COMPOSE_CACHE.glob(f"*/{night.name}-{frame}.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    if not stored:
        raise plan_reader.Unreadable(
            f"no stored plan for {night.name} {frame}: this tree's compose key {key[:12]} has no "
            "entry and the cache holds no other (one compose writes it: scripts/page_png.py)"
        )
    newest = stored[0]
    return Found(
        plan_reader.read(newest, frame),
        f"STALE — this tree's compose key {key[:12]} has no entry; this is the newest of "
        f"{len(stored)} stored plan(s) for this day and frame (key {newest.parent.name[:12]})",
    )


def _unserved(entry: Path, name: str) -> frozenset[str]:
    """What the warm picture cache cannot serve for the bundle at `entry`; empty when it can."""
    bundle = entry / f"{name}.json"
    if not bundle.is_file():
        return frozenset()
    return unserved(json.loads(bundle.read_text()), page_png.PICTURE_CACHE)


def cover(stored: Stored, provenance: str, *, pages: str = "") -> tuple[list[str], int]:
    """The front and the air for one stored plan, and the exit its absences earn."""
    lines = [
        f"plan      {stored.path}",
        f"key       {provenance}",
        f"day       {stored.day or _edition(stored)} · frame {stored.frame or NOT_MEASURED} · "
        f"{len(stored.pages)} page(s)",
    ]
    stated, why = plan_reader.front(stored)
    if stated is None:
        n = stored.front_page.get("n") if stored.front_page else NOT_MEASURED
        lines.extend([f"front     {NOT_MEASURED} (page {n})", f"reason    {why}"])
    else:
        lines.extend([f"front     {_front_line(stated)}", f"reason    {stated.row}"])
    spaces, space_why = plan_reader.air(stored.plan)
    chosen, unprinted = plan_reader.asked(stored.pages, pages)
    rows = [_air_row(page, spaces.get(int(page.get("n") or 0)), space_why) for page in chosen]
    lines.extend(
        [
            "",
            *([unprinted] if unprinted else []),
            *plan_reader.table(
                ["page", "role", "foot", "air", "hole", "the hole stands between"],
                rows,
                right=(0, 2, 3, 4),
            ),
        ]
    )
    absent = stated is None or bool(stated.absent) or not spaces or bool(unprinted)
    return lines, (0 if not absent else 2)


def _edition(stored: Stored) -> str:
    """Whose plan this is when the file names no day: the edition id, which every plan states."""
    stated = stored.plan.get("edition_id")
    return f"edition {stated}" if stated else NOT_MEASURED


def _front_line(stated: plan_reader.Front) -> str:
    """The front as one line a person can read off: step, rung, band, deck."""
    step = f"step {stated.step} px" if stated.step is not None else f"step {NOT_MEASURED}"
    return (
        f"page {stated.page} · family {stated.family} · {step} · rung {stated.rung} · "
        f"band {stated.band()} · deck {stated.deck or NOT_MEASURED}"
    )


def _air_row(page: dict[str, object], space: Space | None, why: str) -> list[str]:
    """One page of the air table, with the role the plan gave the page before its numbers."""
    numbered = plan_reader.air_row(page, space, why)
    return [numbered[0], str(page.get("role") or "?"), *numbered[1:]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The front page of one night, offline.")
    parser.add_argument("--day", default="", help="a corpus day name, or a bare date")
    parser.add_argument("--frame", default="a4", help="a4 or phone (default a4)")
    parser.add_argument("--plan", default="", help="a stored bundle or plan, instead of --day")
    parser.add_argument("--pages", default="", help="pages to report, comma separated (all)")
    args = parser.parse_args(argv)
    if not args.day and not args.plan:
        parser.error("name a night: --day 2026-12-01, or --plan <stored plan>")
    try:
        if args.plan:
            found = Found(plan_reader.read(Path(args.plan), args.frame), "the file named")
        else:
            found = stored_for(args.day, args.frame)
    except plan_reader.Unreadable as error:
        print(f"cover: {error}", file=sys.stderr)
        print(f"cover: exit 1 — {LEGEND}", file=sys.stderr)
        return 1
    except SystemExit as error:
        print(f"cover: {str(error.code).removeprefix('page_png: ')}", file=sys.stderr)
        print(f"cover: exit 1 — {LEGEND}", file=sys.stderr)
        return 1
    lines, code = cover(found.stored, found.key, pages=args.pages)
    print("\n".join(lines))
    print(f"cover: exit {code} — {LEGEND}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
