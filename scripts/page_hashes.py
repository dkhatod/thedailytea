"""Did this composition change a page? The canonical plan of a few cheap days, as a hash.

Composition is the heart of the product, and until now the only way to know a change altered a
page was to compose thirty captured days (430-520 s) and diff JSON. This costs seconds:

    uv run python scripts/page_hashes.py              # --check: compare against the baseline
    uv run python scripts/page_hashes.py --hash       # print `day frame style sha256`, sorted
    uv run python scripts/page_hashes.py --write      # store the hashes as the baseline

**The recipe.** `sha256(json.dumps(plan.model_dump(mode="json"), sort_keys=True))` for each
`(day, frame, style)` — sorted keys, default separators, no indentation. The plan is the one the
compose service stores in an edition row (`services.curated_compose.compose_plans`), so a hash is
the paper a reader gets, not a log line: no wall clock, no path, no process state enters it (three
`PYTHONHASHSEED`s print one hash, and `quiet-2026-11-10` and `watching-2026-11-15` hash the same
alone or after their neighbours).

**The baseline.** `backend/tests/page_hashes.json`, tracked, beside the test that reads it — a diff
of that file is the record of a design decision (ADR-0121), which a `.cache` entry could never be.
It carries, per plan, the whole hash plus one short digest per top-level field and per page, so a
red can name `pages[2]` and the desk it prints without carrying the plan itself.

**What it exits.**

- `0` every plan in the scope matched, and the count is printed (`6 of 6 plans match`) so a green
  that compared nothing cannot read as a pass;
- `1` a plan changed, was added, or was removed — each line names the day, the frame, the style and
  the first path that moved (an unexpected crash also exits 1, but it prints a traceback, never
  `plans moved`);
- `2` nothing was compared: no baseline, a baseline from another recipe, a day file that is not on
  disk, or a frame this style does not draw. A missing baseline is not a pass, so it says the
  command that writes one.

`--days` narrows to named corpus days (`review.CORPUS` stems, default the three cheapest captures
under `harness-local/corpus/real/`) and `--frames` to named frames (default every frame the style
declares). A scoped `--write` (any of `--days`, `--frames` or another `--style`) merges at
`(day, frame, style)` and keeps every untouched plan key, refusing (exit 2, before composing) when
there is no baseline to preserve or it came from another recipe; a full `--write` with no scope
regenerates the whole baseline.

Cost, measured 13 December 2026: `--check` on the three cheap days is 3.2-4.8 s for six plans,
115 MB peak, and 0.5, 0.8 and 1.5 s of it are the three composes; the heavy nights are 12.7 s
(`heavy-2026-11-14`) to 60 s (`day-2026-12-01-refetched`) each, so they stay out of the default
scope and out of the gate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

#: Where the baseline lives: tracked, beside the test that reads it, in the repository's own tree.
MANIFEST = ROOT / "backend" / "tests" / "page_hashes.json"

#: The gate's days: the three cheapest captures in the owner's `corpus/real` (6.8-38 kB).
CHEAP_DAYS = ("nopictures-2026-11-13", "quiet-2026-11-10", "watching-2026-11-15")

#: The style a hash is named by. One style ships; a second is a data row, not a second tool.
HOUSE_STYLE = "magazine"

#: The recipe, stated in the baseline so a file from another recipe is a gap, not a change.
RECIPE = 'sha256(json.dumps(plan.model_dump(mode="json"), sort_keys=True))'

EXIT_OK, EXIT_CHANGED, EXIT_NOTHING = 0, 1, 2

Key = tuple[str, str, str]  # (day, frame, style)


class NothingToCompare(Exception):
    """The check had nothing it could compare: exit 2, never a pass."""


@dataclass(frozen=True)
class Change:
    """One plan that moved, and the paths it moved at, first in JSON order."""

    kind: str  # "changed" | "added" | "removed"
    day: str
    frame: str
    style: str
    paths: tuple[str, ...] = ()

    def __str__(self) -> str:
        where = f"{self.day} {self.frame} {self.style}: {self.kind}"
        return f"{where} at {', '.join(self.paths)}" if self.paths else where


@dataclass(frozen=True)
class Checked:
    """What one check composed and what moved, so a green states the count it compared."""

    plans: int
    days: tuple[str, ...]
    changes: tuple[Change, ...]


def digest(value: Any) -> str:
    """The canonical hash of one JSON value: sorted keys, default separators, no indentation."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def fingerprint_of(dump: Mapping[str, Any]) -> dict[str, Any]:
    """One plan as its name: the whole hash, and enough shape to say what moved.

    `fields` is one short digest per top-level key of the dump and `pages` one per page with the
    desk that prints it, so a red names `pages[2] (news)` and `scale_step` without carrying the
    plan. Sixteen hex characters are plenty: the whole hash decides, these only locate.
    """
    return {
        "sha256": digest(dump),
        "fields": {key: digest(value)[:16] for key, value in dump.items()},
        "pages": [
            {"desk": page.get("desk") or page.get("role"), "digest": digest(page)[:16]}
            for page in dump.get("pages") or []
        ],
    }


def _page_entries(
    pages: Sequence[Mapping[str, Any]],
) -> dict[str, tuple[int, Mapping[str, Any]]]:
    """Pages keyed by desk#ordinal, each with its index on the paper."""
    seen: dict[str, int] = {}
    out: dict[str, tuple[int, Mapping[str, Any]]] = {}
    for index, page in enumerate(pages):
        desk = str(page.get("desk") or "?")
        seen[desk] = seen.get(desk, 0) + 1
        out[f"{desk}#{seen[desk]}"] = (index, page)
    return out


def _page_moves(want: Mapping[str, Any], got: Mapping[str, Any]) -> tuple[str, ...]:
    """Every page that moved, was added or was removed, keyed by desk#ordinal."""
    old_pages = list(want.get("pages") or [])
    new_pages = list(got.get("pages") or [])
    old = _page_entries(old_pages)
    new = _page_entries(new_pages)
    paths: list[str] = []
    for key, (index, page) in new.items():
        desk = key.rsplit("#", 1)[0]
        if key not in old:
            paths.append(f"pages[{index}] ({desk}) added")
        elif old[key][1].get("digest") != page.get("digest"):
            paths.append(f"pages[{index}] ({desk})")
    for key, (index, _page) in old.items():
        if key not in new:
            paths.append(f"pages[{index}] ({key.rsplit('#', 1)[0]}) removed")
    old_desks = {key.rsplit("#", 1)[0] for key in old}
    new_desks = {key.rsplit("#", 1)[0] for key in new}
    added_desks = sorted(new_desks - old_desks)
    removed_desks = sorted(old_desks - new_desks)
    if added_desks:
        paths.append(f"desks added: {', '.join(added_desks)}")
    if removed_desks:
        paths.append(f"desks removed: {', '.join(removed_desks)}")
    if len(old_pages) != len(new_pages):
        paths.append(f"pages ({len(old_pages)} -> {len(new_pages)})")
    if not paths and want.get("pages") != got.get("pages"):
        paths.append("pages")
    return tuple(paths)


def _paths(want: Mapping[str, Any], got: Mapping[str, Any]) -> tuple[str, ...]:
    """Every path that moved, first in sorted JSON order; each moved page carries its desk."""
    old = want.get("fields") or {}
    new = got.get("fields") or {}
    paths: list[str] = []
    for key in sorted(set(old) | set(new)):
        if old.get(key) == new.get(key):
            continue
        if key == "pages":
            paths.extend(_page_moves(want, got))
        else:
            paths.append(key)
    return tuple(paths) or ("sha256",)


def compare(
    baseline: Mapping[Key, Mapping[str, Any]],
    measured: Mapping[Key, Mapping[str, Any]],
    *,
    days: Sequence[str] | None = None,
    frames: Sequence[str] | None = None,
) -> list[Change]:
    """Every plan that changed, was added or was removed, each naming the path that moved.

    `days` and `frames` are the scope the check asked for: a baseline entry outside it is not
    "removed", it was not measured.
    """
    scope_days = (
        set(days)
        if days is not None
        else {day for day, _, _ in baseline} | {day for day, _, _ in measured}
    )
    scope_frames = set(frames) if frames is not None else None
    changes: list[Change] = []
    for key, fingerprint in sorted(measured.items()):
        want = baseline.get(key)
        if want is None:
            changes.append(Change("added", *key))
        elif want.get("sha256") != fingerprint.get("sha256"):
            changes.append(Change("changed", *key, paths=_paths(want, fingerprint)))
    for key in sorted(baseline):
        day, frame, _style = key
        in_scope = day in scope_days and (scope_frames is None or frame in scope_frames)
        if key not in measured and in_scope:
            changes.append(Change("removed", *key))
    return changes


# ------------------------------------------------------------------- the compose, and its names


def compose_day(
    day: str, *, style: str = HOUSE_STYLE, frames: Sequence[str] | None = None
) -> dict[str, Any]:
    """One day's canonical page plans by frame: the product's own composer, no cache.

    `compose_plans` is what the compose service stores in an edition row, so its `PagePlan` is the
    page a reader prints. The days here are cheap enough (3.3 s for three, both frames) that a
    cache would only hide which compose a hash came from; `--days` may still name a heavy night,
    at the minutes the module doc states.
    """
    from app.curated.probes.review import CORPUS, one_day_edition
    from app.curated.styles import load_style
    from app.services.curated_compose import compose_plans

    if not (CORPUS / f"{day}.json").is_file():
        raise NothingToCompare(
            f"the corpus has no day {day!r} at {CORPUS / f'{day}.json'}: nothing was composed"
        )
    house = load_style(style)
    declared = tuple(frame.frame_id for frame in house.frames)
    wanted = tuple(frames or ())
    unknown = [one for one in wanted if one not in declared]
    if unknown:
        raise NothingToCompare(
            f"the style {style!r} draws {declared}; it has no frame {unknown}: nothing was composed"
        )
    one = one_day_edition(day, directory=CORPUS, desks=True)
    facts = {item.item_id: item for item in one.pool}
    composed = compose_plans(style=house, editorial=one.plan, facts=facts, frames=wanted)
    return {frame: plan.model_dump(mode="json") for frame, plan in composed.page_plans.items()}


def measure(
    days: Sequence[str], *, style: str = HOUSE_STYLE, frames: Sequence[str] | None = None
) -> dict[Key, dict[str, Any]]:
    """The fingerprints of every plan in the scope: one compose per day, never per frame."""
    measured: dict[Key, dict[str, Any]] = {}
    for day in days:
        for frame, dump in compose_day(day, style=style, frames=frames).items():
            measured[(day, frame, style)] = fingerprint_of(dump)
    if not measured:
        raise NothingToCompare("no plan was composed: the scope named no day")
    return measured


def read_manifest(path: Path = MANIFEST) -> dict[Key, dict[str, Any]]:
    """The baseline's entries, keyed by `(day, frame, style)`; a gap raises, never an empty dict."""
    if not path.is_file():
        raise NothingToCompare(
            f"no baseline at {path} — write one with:\n"
            f"  uv run python scripts/page_hashes.py --write"
        )
    try:
        document = json.loads(path.read_text())
    except ValueError as bad:
        raise NothingToCompare(f"{path} is not JSON ({bad}) — rewrite it with --write") from bad
    if not isinstance(document, dict):
        raise NothingToCompare(
            f"{path} is not a JSON object ({type(document).__name__}) — rewrite it with --write"
        )
    if document.get("recipe") != RECIPE:
        raise NothingToCompare(
            f"{path} was written by another recipe ({document.get('recipe')!r}); this gate's is "
            f"{RECIPE!r} — rewrite it with: uv run python scripts/page_hashes.py --write"
        )
    plans = document.get("plans")
    if plans is None:
        plans = {}
    if not isinstance(plans, dict):
        raise NothingToCompare(f"{path} plans is not a JSON object — rewrite it with --write")
    return {
        (day, frame, style): fingerprint
        for day, frames in plans.items()
        for frame, styles in frames.items()
        for style, fingerprint in styles.items()
    }


def write_manifest(
    measured: Mapping[Key, Mapping[str, Any]],
    path: Path = MANIFEST,
    *,
    replace: bool = False,
) -> None:
    """Store these plans as the baseline; a partial write keeps every key it did not measure.

    `replace` is the full regeneration: plans the tree no longer composes leave the baseline.
    A partial scope never replaces: it merges at `(day, frame, style)` granularity so
    `--frames a4 --write` cannot drop a measured day's phone plan.
    """
    kept = (
        {}
        if replace
        else {key: one for key, one in _read_or_empty(path).items() if key not in measured}
    )
    plans: dict[str, Any] = {}
    for (day, frame, style), fingerprint in sorted({**kept, **measured}.items()):
        plans.setdefault(day, {}).setdefault(frame, {})[style] = fingerprint
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"recipe": RECIPE, "plans": plans}, indent=1, sort_keys=True) + "\n")


def _read_or_empty(path: Path) -> dict[Key, dict[str, Any]]:
    """A baseline to merge into, or nothing when there is none yet: writing one is not a gap."""
    try:
        return read_manifest(path)
    except NothingToCompare:
        return {}


def _named(value: str | None) -> tuple[str, ...] | None:
    """A comma-separated flag as names, or None when the flag was not given."""
    return tuple(one.strip() for one in value.split(",") if one.strip()) if value else None


def _named_days(days: Sequence[str] | None, baseline: Mapping[Key, Any]) -> tuple[str, ...]:
    """The days a run names: the ones asked for, else the baseline's own, else the cheap days."""
    return tuple(days) if days else tuple(sorted({day for day, _, _ in baseline})) or CHEAP_DAYS


def check(
    manifest: Path = MANIFEST,
    *,
    days: Sequence[str] | None = None,
    frames: Sequence[str] | None = None,
    style: str = HOUSE_STYLE,
) -> Checked:
    """What one check composed, and every plan that moved; a gap raises, never an empty pass."""
    baseline = read_manifest(manifest)
    scope = _named_days(days, baseline)
    measured = measure(scope, style=style, frames=frames)
    return Checked(
        plans=len(measured),
        days=scope,
        changes=tuple(compare(baseline, measured, days=scope, frames=frames)),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """`--hash`, `--write` or (the default) `--check`; the exit contract is the module's doc."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hash", action="store_true", help="print `day frame style sha256`, sorted")
    mode.add_argument("--write", action="store_true", help="store the hashes as the baseline")
    mode.add_argument("--check", action="store_true", help="compare with the baseline (default)")
    parser.add_argument("--days", help="comma-separated corpus day names")
    parser.add_argument("--frames", help="comma-separated frames; default: the style's own")
    parser.add_argument("--style", default=HOUSE_STYLE, help=f"the style (default {HOUSE_STYLE})")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="the baseline file")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    frames = _named(args.frames)
    try:
        if not (args.hash or args.write):
            checked = check(args.manifest, days=_named(args.days), frames=frames, style=args.style)
            return _say(checked, started)
        partial = bool(args.days or args.frames or args.style != HOUSE_STYLE)
        # why: a scoped write must merge into a baseline it can read · dx-p0-baseline-safe-diff-1
        existing = (
            read_manifest(args.manifest)
            if args.write and partial
            else _read_or_empty(args.manifest)
        )
        days = (
            CHEAP_DAYS if args.write and not partial else _named_days(_named(args.days), existing)
        )
        measured = measure(days, style=args.style, frames=frames)
        if args.write:
            write_manifest(measured, args.manifest, replace=not partial)
            print(f"page hashes: wrote {len(measured)} plans to {args.manifest}")
            return EXIT_OK
        for (day, frame, style), one in sorted(measured.items()):
            print(f"{day} {frame} {style} {one['sha256']}")
        return EXIT_OK
    except NothingToCompare as gap:
        print(f"page hashes: {gap}", file=sys.stderr)
        return EXIT_NOTHING


def _say(checked: Checked, started: float) -> int:
    """The check's two endings: the count that matched, or what moved and what to do about it."""
    took = time.perf_counter() - started
    if not checked.changes:
        print(
            f"page hashes: {checked.plans} of {checked.plans} plans match "
            f"({', '.join(checked.days)}; {took:.1f} s)"
        )
        return EXIT_OK
    print(
        f"page hashes: {len(checked.changes)} of {checked.plans} plans moved ({took:.1f} s):",
        file=sys.stderr,
    )
    for one in checked.changes:
        print(f"  {one}", file=sys.stderr)
    print(
        "  intended: run --write and say why in the commit; not intended: this is the defect, "
        "before it is pushed",
        file=sys.stderr,
    )
    return EXIT_CHANGED


if __name__ == "__main__":
    sys.exit(main())
