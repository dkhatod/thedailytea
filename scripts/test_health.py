"""The validity axis beside worth: a test can be worth keeping and still be lying.

`make test-value` answers *does this test prove anything?*. It cannot answer *is what it proves
still true?* — and the two failures look nothing alike in that report:

    stale-golden   an expected value recorded from one sample that now sits outside the natural
                   distribution. The mean of every fixture pair is pinned to ±0.0005 while the
                   pairs it averages span 0.313..0.644: one composition change moves it, and the
                   only repair is a hand re-pin (this module's own file records seven).
    orphaned       the test asserts a symbol, module or route that no longer exists. The
                   citation checker, pointed at tests: a test that imports a moved function
                   still collects, and fails only if it is ever run.
    never-killed   `test-value`'s `unproven`: inside a measured module, no mutant dies for it and
                   the lake names no failure. A test that has never told anyone anything.
    aged-fixture   the test is pinned to a corpus day whose provenance has expired: the capture
                   is older than the lifetime the fixture never stated.

The report joins these with worth (the classes `test_value.py` decides), cost (seconds) and
freshness, and ranks two decisions apart: **must-update** (worth keeping, asserts something no
longer true) and **delete candidates** (earns nothing, expensive, never killed). Nothing is
deleted, and no gate fails on it yet: the first step is that the number exists.

**Every number carries its source.** Worth is `test_value.measure`, not a second opinion; cost is
the lake's median; validity is a static read of the tree. An absent signal is never a zero: no
kill map prints `unmeasured` with the command that builds one, and a missing lake prints `unknown`.

Usage:

    make test-health                                     # the joined report
    make test-health ARGS='--today 2026-12-14'           # the day a pin's age is measured from
    make test-health ARGS='--lifetime-days 30'           # how long a fixture pin may be trusted

Exit **0** = at least one test file was parsed and every validity signal was read · **2** = no
test file was found, so nothing was measured (an empty scan is not a clean tree).
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SCRIPTS))

import test_value  # noqa: E402  # pyrefly: ignore[missing-import]
import value_signals  # noqa: E402  # pyrefly: ignore[missing-import]
from test_health_signals import (  # noqa: E402  # pyrefly: ignore[missing-import]
    LIFETIME_DAYS,
    SIGNALS,
    Citation,
    aged_fixtures,
    module_names,
    never_killed,
    orphans,
    stale_goldens,
)


@dataclass
class Health:
    citations: list[Citation] = field(default_factory=list)
    rows: dict[str, test_value.Row] = field(default_factory=dict)
    seconds: dict[str, float] = field(default_factory=dict)
    files: int = 0
    notes: list[str] = field(default_factory=list)

    def by(self, signal: str) -> list[Citation]:
        return [one for one in self.citations if one.signal == signal]


# --- stale golden: a mean pinned as one number -----------------------------------------------
# --- the join ---------------------------------------------------------------------------------


def _relative(path: Path, roots: Sequence[Path]) -> str:
    """A nodeid's path: from the repo, else from the test root a synthetic tree was given."""
    if path.is_relative_to(ROOT):
        return path.relative_to(ROOT).as_posix()
    for base in roots:
        if path.is_relative_to(base):
            return path.relative_to(base).as_posix()
    return path.name


def _worth(*, kill_maps: Sequence[Path], lake: Path) -> tuple[dict[str, test_value.Row], str]:
    """The classes `test_value.py` decides. No kill map is a note, never a confident zero."""
    if not kill_maps:
        return {}, (
            "worth: UNMEASURED — no kill map in "
            f"{value_signals.CACHE / 'kill-map'}; build one with `make test-value "
            "ARGS='--kill-map <module>'` (an absent signal is not a zero)"
        )
    collected = value_signals.CACHE / "collected.json"
    if not value_signals.read_collected(collected):
        # The collection is the expensive part (measured: >3000 MB over this tree, killed at that
        # cap). `make test-value` pays it once and caches the nodeids; this report never repeats it.
        return {}, (
            "worth: UNMEASURED — no nodeid collection at "
            f"{collected}; run `make test-value` once (it caches the collection), or "
            "`uv run pytest --collect-only -q backend/tests scripts/tests harness/tests`"
        )
    try:
        report = test_value.measure(
            kill_maps=kill_maps,
            corpus=value_signals.CORPUS,
            lake=lake,
            memory=value_signals.MEMORY,
            collected=collected,
            cache=value_signals.CACHE,
        )
    except test_value.Missing as gap:
        return {}, f"worth: UNMEASURED — {gap.signal}: {gap.why}; build it with: {gap.command}"
    return {row.nodeid: row for row in report.rows}, ""


def measure(
    *,
    tests: Sequence[Path],
    today: date,
    lifetime: int = LIFETIME_DAYS,
    kill_maps: Sequence[Path] = (),
    lake: Path = value_signals.LAKE,
    app: Path = value_signals.APP,
    openapi: Path = ROOT / "openapi.json",
) -> Health:
    """Every signal, joined. A file that will not parse is named, not silently skipped."""
    health = Health()
    roots = [Path(one) for one in tests]
    files = sorted(path for base in roots for path in base.rglob("test_*.py"))
    routes: list[list[str]] = []
    if openapi.is_file():
        routes = [
            [seg for seg in path.split("/") if seg]
            for path in json.loads(openapi.read_text())["paths"]
        ]
    names = module_names(app) if app.is_dir() else (lambda _module: None)
    for path in files:
        rel = _relative(path, roots)
        try:
            source = path.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(source)
        except (OSError, SyntaxError) as reason:
            health.notes.append(f"unreadable: {rel} ({reason}) — not scanned, not clean")
            continue
        health.files += 1
        health.citations.extend(stale_goldens(rel, tree))
        health.citations.extend(orphans(rel, tree, names, routes))
        health.citations.extend(aged_fixtures(rel, tree, source, today, lifetime))
    health.rows, worth_note = _worth(kill_maps=kill_maps, lake=lake)
    if worth_note:
        health.notes.append(worth_note)
    health.citations.extend(never_killed(health.rows))
    health.seconds, _flake, cost = value_signals.load_cost(lake)
    if not cost["known"]:
        health.notes.append(
            f"cost: UNKNOWN — {lake} holds {cost['rows']} row(s) with no duration; a missing "
            "duration is never 0 s (run pytest to record one)"
        )
    return health


def must_update(health: Health) -> list[tuple[str, float | None, list[Citation]]]:
    """Citations on a test worth keeping — or on one no model has judged yet (worth unknown)."""
    grouped = _group(health)
    return sorted(
        (
            (nodeid, points, ones)
            for nodeid, (points, ones) in grouped.items()
            if points is None or points > 0
        ),
        key=lambda one: (-(one[1] or 0.0), one[0]),
    )


def delete_candidates(health: Health) -> list[tuple[str, float, list[str]]]:
    """Earns nothing on a measured module, has a measured cost: ranked by that cost.

    `unmeasured` is excluded: no kill map reaches it, and a deletion list built from blindness is
    the one thing this report must not print.
    """
    flags = _flags(health)
    found = [
        (nodeid, row.seconds or 0.0, flags.get(nodeid, []))
        for nodeid, row in health.rows.items()
        if row.points == 0 and row.klass != "unmeasured" and row.seconds is not None
    ]
    return sorted(found, key=lambda one: (-one[1], one[0]))


def _flags(health: Health) -> dict[str, list[str]]:
    flags: dict[str, list[str]] = {}
    for one in health.citations:
        flags.setdefault(one.nodeid, []).append(one.signal)
    return flags


def _group(health: Health) -> dict[str, tuple[float | None, list[Citation]]]:
    grouped: dict[str, tuple[float | None, list[Citation]]] = {}
    for one in health.citations:
        points = health.rows[one.nodeid].points if one.nodeid in health.rows else None
        known, citations = grouped.get(one.nodeid, (points, []))
        grouped[one.nodeid] = (known if known is not None else points, [*citations, one])
    return grouped


# --- the page ---------------------------------------------------------------------------------


def _place(one: Citation) -> str:
    return f"{one.nodeid}:{one.line}" if one.line else one.nodeid


def render(health: Health, lifetime: int = LIFETIME_DAYS) -> str:
    counts = " · ".join(f"{signal} {len(health.by(signal))}" for signal in SIGNALS)
    lines = [
        "test-health — worth x validity x freshness x cost (a report; nothing is deleted)",
        "",
        f"scanned: {health.files} test file(s) · validity: {counts}",
        f"cost: {len(health.seconds)} test(s) with a recorded duration",
        *[f"  {note}" for note in health.notes],
    ]
    updated = must_update(health)
    lines.extend(
        [
            "",
            "MUST UPDATE — worth keeping (or unjudged), asserts something no longer true "
            f"({len(updated)})",
        ]
    )
    for nodeid, points, citations in updated[:40]:
        worth = "worth unknown" if points is None else f"{points:g} point(s)"
        signals = ", ".join(sorted({one.signal for one in citations}))
        lines.append(f"  {worth:14}  {nodeid}  [{signals}]")
    if not updated:
        lines.append("  none")
    candidates = delete_candidates(health)
    lines.extend(
        [
            "",
            "DELETE CANDIDATES — earns nothing on a measured module, ranked by cost "
            f"({len(candidates)})",
        ]
    )
    for nodeid, seconds, flags in candidates[:40]:
        lines.append(
            f"  {seconds:6.1f}s  {nodeid}"
            + (f"  [{', '.join(sorted(set(flags)))}]" if flags else "")
        )
    if not candidates:
        lines.append("  none with a measured cost (unknown cost is never ranked as cheap)")
    for signal, title in (
        ("stale-golden", "STALE GOLDENS — a mean pinned as one number"),
        ("orphaned", "ORPHANED — asserts something that is gone"),
        ("never-killed", "NEVER-KILLED — unproven, and the lake names no failure"),
        ("aged-fixture", "AGED FIXTURES — a dated pin past its lifetime"),
    ):
        found = health.by(signal)
        lines.extend(["", f"{title} ({len(found)})"])
        lines.extend(f"  {_place(one)}  {one.detail}" for one in found[:40])
        if len(found) > 40:
            lines.append(f"  … {len(found) - 40} more; the header count is the total")
    lines.extend(
        [
            "",
            "THE RULE FOR A FIXTURE",
            "  A test pinned to a captured corpus day, or to a recorded file, states both in the",
            "  comment block above the constant it pins:",
            "      #: provenance: <how it was captured, and the corpus path> <YYYY-MM-DD>",
            f"      #: expires: YYYY-MM-DD   # last day the pin may be trusted (≤ {lifetime} d,",
            "                               #  the same lifetime as harness/quarantine.toml)",
            "  A dated pin with no `expires:` is AGED once it is older than the lifetime; an",
            "  `expires:` already past is EXPIRED and belongs to whoever owns the fixture. A",
            "  re-measured pin keeps the capture date it was recorded from, not the edit date.",
            "",
            "WHAT IT CANNOT SEE",
            "  never-killed is decidable only where a kill map covers the module; one lake run",
            "  reads `unknown`, so 'the lake names no failure' is not proof it never failed.",
            "  orphaned reads static imports and HTTP verbs; a dynamically imported name, a field",
            "  name and a route built by concatenation are not checked.",
            "  a date in a test body is input data, not a fixture: only module-level dated",
            "  constants are read, and the lifetime is a policy copied from the quarantine ledger.",
            "  promise-level behaviour (accessibility, determinism, copy tone, time/memory) is",
            "  invisible to all four signals — see docs/test-value.md.",
        ]
    )
    return "\n".join(lines)


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true", help="the joined report (default)")
    parser.add_argument(
        "--tests",
        action="append",
        metavar="DIR",
        help="a test root (repeatable; default: all three)",
    )
    parser.add_argument(
        "--today", default=date.today().isoformat(), help="the day a pin's age is from"
    )
    parser.add_argument(
        "--lifetime-days", type=int, default=LIFETIME_DAYS, help="how long a pin holds"
    )
    parser.add_argument(
        "--kill-maps", default=str(value_signals.CACHE / "kill-map"), help="maps for worth"
    )
    parser.add_argument("--lake", default=str(value_signals.LAKE), help="the lake (read only)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse(argv)
    tests = [Path(one) for one in args.tests] if args.tests else list(value_signals.TESTS)
    maps_dir = Path(args.kill_maps)
    maps = [maps_dir] if maps_dir.is_file() else value_signals.kill_maps_in(maps_dir)
    health = measure(
        tests=tests,
        today=date.fromisoformat(args.today),
        lifetime=args.lifetime_days,
        kill_maps=maps,
        lake=Path(args.lake),
    )
    print(render(health, args.lifetime_days))
    if not health.files:
        print(
            "exit 2: no test file was parsed, so nothing was measured - an empty scan is not a "
            "clean tree."
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
