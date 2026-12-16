"""Turn the measured rows into the page a reader acts on — and nothing else.

The three files split by responsibility, so a claim's status is visible from where its code
lives: `value_signals.py` reads the world, `test_value.py` decides what each row is worth, and
this module only formats a decision someone else made. Every rendered class names its rule and
every unproven row carries what the model could not see, because a report that reads as confident
about a blind spot is the one thing this tool must never print.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # the judging module imports *this* one, never the reverse
    from test_value import Report  # pyrefly: ignore[missing-import] - a sibling script

#: Value in tenths, so a ranking never argues about float dust. A shipped defect is worth two
#: unique kills (it happened); a refusal code six tenths (a sentence, not a behaviour); a
#: file-owned code half of that, because the owner is a whole file rather than one test.
TENTHS = {"unique": 10, "defect": 20, "code_nodeid": 6, "code_file": 3, "declared": 10}

#: The classes, in the order a reader must meet them: `unmeasured` first and `redundant` second,
#: with the denominator on the same line. "Only 9 tests are redundant" without "of 8 885, 7 995
#: unmeasured" is the sentence this tool exists to prevent (owner, 16 Dec).
CASES = ("unmeasured", "redundant", "load-bearing", "declared", "unproven")

#: What every unproven/unmeasured row carries. A value model that calls a promise test unproven
#: without this sentence will be used to delete one (owner, 14 Dec).
PROMISE = (
    "promise-level behaviour (accessibility, determinism, copy tone, time/memory) is invisible"
    " to a line mutation"
)


def header(report: Report) -> list[str]:
    kill = report.signals["kill-map"]
    defect = report.signals["defect"]
    refusal = report.signals["refusal"]
    cost = report.signals["cost"]
    counts = " · ".join(f"{case} {len(report.by_case(case))}" for case in CASES)
    reach = _kill_map_reach(report)
    return [
        *_measured_lines(report),
        f"kill maps: {kill['modules']} module(s), {kill['mutants']} mutants, "
        f"{kill['seconds']}s of mutation, {kill['measured_files']} test files inside them;"
        f" every killer recorded (no -x){reach}",
        f"defect corpus: {defect['caught']} caught / {defect['replayed']} replayed; "
        f"{defect['known']} nodeid(s) in this tree"
        + (f", {defect['stale']} no longer collected" if defect["stale"] else ""),
        f"refusal codes: {refusal['codes']} asserted ({refusal['nodeid']} owned by one test);"
        " census: backend/tests/test_reason_coverage.py",
        f"cost: {cost['known']} known / {len(report.rows)} tests, {cost['memory_files']} file(s)"
        f" with peak MB; flake: {_flake_summary(report)}",
        f"classes: {counts}   of {len(report.rows)} tests",
    ]


def _map_name(module: str) -> str:
    """`backend/app/api/v1/editions.py` -> `api/v1/editions`: short, and still one module each."""
    return module.removeprefix("backend/app/").removesuffix(".py") or module


def _kill_map_reach(report: Report) -> str:
    """Where the counts came from — mandatory beside them, because a survivor means two things.

    A module mapped `source=lake` runs only the tests that executed the mutated line; one mapped
    `source=importers` (the lake had no rows for it) runs the whole importer set for every mutant.
    "0 killed" in the second case says the importers notice none of these breaks, never that the
    module's tests are worthless. The per-module killed/survived[/invalid] and the number of test
    files it actually selected belong next to the total: a map flipped to `source=lake` by a
    fixture-row lake selects **0 files** and must read as `0 files selected`, not as a quiet
    verdict — and a `skipped` tail must not vanish behind the `12 mutants` header.
    """
    maps = report.signals["kill-map"].get("maps") or []
    if not maps:
        return ""
    from_lake = sum(1 for one in maps if one.get("source") == "lake")
    from_importers = sum(1 for one in maps if one.get("source") == "importers")
    other = len(maps) - from_lake - from_importers
    parts: list[str] = []
    if from_importers:
        parts.append(
            f"{from_importers}/{len(maps)} source=importers (no per-line coverage rows read)"
        )
    if from_lake:
        parts.append(f"{from_lake}/{len(maps)} source=lake")
    if other:
        parts.append(f"{other}/{len(maps)} source=unknown")
    counts = " · ".join(_map_counts(one) for one in maps)
    return f"; {'; '.join(parts)}; killed/survived[/invalid]: {counts}"


def _map_counts(one: dict[str, Any]) -> str:
    """`main 8/3/1 (12 files selected)` — skipped and the selected-file count are not optional."""
    counts = f"{one.get('killed', 0)}/{one.get('survived', 0)}"
    if one.get("invalid"):
        counts += f"/{one['invalid']}"
    bits = []
    if one.get("skipped"):
        bits.append(f"{one['skipped']} skipped")
    bits.append(f"{one.get('files', 0)} files selected")
    return f"{_map_name(str(one.get('module') or '?'))} {counts} ({', '.join(bits)})"


def _measured_lines(report: Report) -> list[str]:
    """The tree, the window and the lake's provenance — a durable record states all three.

    The kill maps are machine-local (`.cache/`), so the report is the thing that outlives the run:
    without a commit and a date span it is a number with no tree and no time. `unknown` is printed,
    never an empty field left to be guessed as zero.

    The lake is machine-local too, and shared across worktrees: its runs are evidence from *some*
    tree. How many were recorded at this one is printed; so is the frame they use, because the
    lake writes the recorder's local clock with no offset while a kill map stamps UTC, and the
    window compares their wall-clock text.
    """
    block = report.signals.get("measured") or {}
    tree = str(block.get("tree") or "unknown")
    if block.get("dirty"):
        tree += " (+ uncommitted changes)"
    window = block.get("window") or []
    span = f"{window[0]}..{window[1]}" if len(window) == 2 else "unknown"
    parts = [f"tree {tree}", f"window {span}"]
    maps = block.get("kill_maps_at") or []
    if len(maps) == 2:
        parts.append(f"kill maps {maps[0]}..{maps[1]}")
    built = block.get("kill_maps_sha") or []
    if built and not all(tree.startswith(str(one)) for one in built):
        parts.append(f"kill maps built at {', '.join(str(one) for one in built)}")
    runs = block.get("lake_runs") or []
    lake = block.get("lake") or {}
    if len(runs) == 2:
        parts.append(
            f"lake runs {runs[0]}..{runs[1]} ({lake.get('runs', 0)} run(s) in the lake, "
            f"{lake.get('at_tree', 0)} recorded at this tree)"
        )
    lines = ["measured: " + " · ".join(parts)]
    if len(window) == 2 and len(runs) == 2:
        lines.append(
            "           window edges compare kill maps (UTC +00:00) with lake runs (the recorder's"
            " local clock, no offset): treat an edge as +-the local offset"
        )
    return lines


def _flake_summary(report: Report) -> str:
    named = [row for row in report.rows if row.flake != "unknown"]
    return f"named for {len(named)} test(s)" if named else "unknown (no test has two recorded runs)"


def finding(report: Report) -> list[str]:
    """`unmeasured` first, `redundant` second, each with the denominator (owner, 16 Dec).

    Read alone, "9 redundant" suggests a lean suite; read beside "of 8 885, 7 995 unmeasured" it is
    the opposite. Both lines carry the total, or the report is the failure it exists to prevent.
    """
    total_tests = len(report.rows)
    blind = report.by_case("unmeasured")
    redundant = report.by_case("redundant")
    unproven = report.by_case("unproven")
    known = [row for row in unproven if row.seconds is not None]
    known_seconds = sum(row.seconds or 0.0 for row in known)
    return [
        f"unmeasured: {len(blind)} of {total_tests} tests — the model is BLIND, not exonerating: "
        f"{report.signals['kill-map']['modules']} app module(s) have a kill map",
        f"redundant: {len(redundant)} of {total_tests} tests — an identical-body twin covers"
        " every sampled break they notice; read it against the unmeasured count above, never alone",
        f"unproven: {len(unproven)} of {total_tests} tests — inside the modules a kill map covers,"
        " and no signal earned them",
        f"  their cost: {known_seconds:.1f}s known for {len(known)} of them; "
        f"{len(unproven) - len(known)} have no measured duration (never counted as cheap)",
        *_reach_note(report),
    ]


def _reach_note(report: Report) -> list[str]:
    """One line under THE FINDING: a survivor is bounded by the map's reach, not a verdict."""
    maps = report.signals["kill-map"].get("maps") or []
    importer = [one for one in maps if one.get("source") == "importers"]
    if not importer:
        return []
    return [
        f"  a survivor is bounded by the map's reach: in the {len(importer)} module(s) mapped"
        " source=importers the whole importer set ran for every mutant, so 0 killed there says"
        " those importers notice none of these breaks — never that the module's tests are worthless"
    ]


def render(report: Report) -> str:
    lines = ["test-value — what each test is worth (nothing is deleted; this is a report)", ""]
    lines.extend(header(report))
    lines.extend(["", "THE FINDING", *finding(report)])
    for case in ("load-bearing", "declared", "redundant", "unproven"):
        rows = report.by_case(case)
        if not rows:
            continue
        lines.extend(["", f"{case.upper()} ({len(rows)})"])
        for row in rows[:40]:
            cost = f"{row.seconds:6.1f}s" if row.seconds is not None else "     ?s"
            lines.append(f"  {cost}  {row.nodeid}  [{row.reason}]")
        if len(rows) > 40:
            lines.append(f"  … {len(rows) - 40} more (--json has every row)")
    lines.extend(["", "WHAT IT CANNOT SEE"])
    lines.append(f"  {PROMISE}.")
    lines.append(
        "  A row in UNMEASURED is not accused. A row in UNPROVEN is accused of proving nothing"
        " for the mutants we generated."
    )
    return "\n".join(lines)


def render_candidates(report: Report) -> str:
    found = report.candidates()
    lines = [
        "prune candidates — ranked by cost, over tests that earn nothing (never a cull)",
        f"  value points: unique kill {TENTHS['unique'] / 10}, replayed defect "
        f"{TENTHS['defect'] / 10}, refusal code {TENTHS['code_nodeid'] / 10} (owning test) / "
        f"{TENTHS['code_file'] / 10} (file), declaration {TENTHS['declared'] / 10}",
    ]
    for row in found.ranked:
        lines.append(
            f"  {row.seconds:6.1f}s  {row.nodeid}  [{row.klass}] {row.flake}"
            + (f"  {row.peak_mb} MB" if row.peak_mb else "")
        )
    if not found.ranked:
        lines.append("  none with a measured cost")
    lines.append(
        f"unranked: {len(found.unranked)} candidate(s) with no measured duration —"
        " unknown cost is never ranked as cheap; price them with `scripts/mem_profile.py --globs`"
    )
    return "\n".join(lines)


def _queue_key(row: Any) -> tuple[bool, float, str]:
    """Known cost dearest first, then unknown cost (never ranked as cheap), then nodeid."""
    return (row.seconds is None, -(row.seconds or 0.0), row.nodeid)


def _replacement(row: Any) -> str:
    """The named replacement a queued row's rule points at, or "" when it names none."""
    reason = str(row.reason)
    if reason.startswith("subset: "):
        return reason.removeprefix("subset: ").split(" kills ", 1)[0]
    if reason.startswith("twin: "):
        return reason.removeprefix("twin: ").rsplit(" as ", 1)[-1]
    return ""


def _replacement_line(row: Any, queued: set[str]) -> str:
    """The replacement, marked when it is itself queued: taking the batch would strip it."""
    named = _replacement(row)
    if not named:
        return "none named"
    return f"{named} (itself queued)" if named in queued else named


def render_deletion_queue(report: Report) -> str:
    """Only the rows a reader can act on: redundant and unproven, with rule, evidence, keeper.

    Load-bearing, declared and unmeasured rows are never queued. Nothing is deleted here: the
    queue is a list an owner rules on, and the committed queue plus its ratchet live in
    `docs/test-taxonomy.md`.
    """
    redundant = report.by_case("redundant")
    unproven = report.by_case("unproven")
    queued = {one.nodeid for one in (*redundant, *unproven)}
    lines = [
        "deletion queue — the rows a reader can act on (nothing is deleted; a queue row is a"
        " reviewed act)",
        f"  {len(redundant) + len(unproven)} row(s): redundant {len(redundant)} ·"
        f" unproven {len(unproven)} — unmeasured {len(report.by_case('unmeasured'))} of"
        f" {len(report.rows)} tests is never queued",
    ]
    for row in sorted(redundant, key=_queue_key) + sorted(unproven, key=_queue_key):
        cost = f"{row.seconds:6.1f}s" if row.seconds is not None else "     ?s"
        evidence = f"kills {row.kills}, unique {row.unique}"
        if row.unseen:
            evidence += f"; {row.unseen[0]}"
        lines.extend(
            [
                f"  [{row.klass}]  {cost}  {row.nodeid}",
                f"      rule:    {row.reason}",
                f"      evidence: {evidence}",
                f"      replacement: {_replacement_line(row, queued)}",
            ]
        )
    if not (redundant or unproven):
        lines.append("  none: no redundant or unproven rows in this measurement")
    lines.extend(["", "WHAT IT CANNOT SEE", f"  {PROMISE}."])
    return "\n".join(lines)


def as_json(report: Report) -> str:
    return json.dumps(
        {
            "rows": [
                {
                    "nodeid": row.nodeid,
                    "class": row.klass,
                    "ruled_by": row.reason,
                    "area": row.area,
                    "unique_kills": row.unique,
                    "kills": row.kills,
                    "defects": list(row.defects),
                    "refusal_codes": list(row.codes),
                    "code_owner": row.code_owner,
                    "seconds": row.seconds,
                    "peak_mb": row.peak_mb,
                    "flake": row.flake,
                    "declared": row.declared,
                    "value_points": row.points,
                    "unseen": list(row.unseen),
                }
                for row in report.rows
            ],
            "signals": report.signals,
        },
        indent=1,
    )
