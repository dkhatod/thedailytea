"""Turn the measured rows into the page a reader acts on — and nothing else.

The three files split by responsibility, so a claim's status is visible from where its code
lives: `value_signals.py` reads the world, `test_value.py` decides what each row is worth, and
this module only formats a decision someone else made. Every rendered class names its rule and
every unproven row carries what the model could not see, because a report that reads as confident
about a blind spot is the one thing this tool must never print.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the judging module imports *this* one, never the reverse
    from test_value import Report  # pyrefly: ignore[missing-import] - a sibling script

#: Value in tenths, so a ranking never argues about float dust. A shipped defect is worth two
#: unique kills (it happened); a refusal code six tenths (a sentence, not a behaviour); a
#: file-owned code half of that, because the owner is a whole file rather than one test.
TENTHS = {"unique": 10, "defect": 20, "code_nodeid": 6, "code_file": 3, "declared": 10}

#: The classes, in the order a reader should meet them: what earns its place first.
CASES = ("load-bearing", "redundant", "declared", "unproven", "unmeasured")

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
    return [
        f"kill maps: {kill['modules']} module(s), {kill['mutants']} mutants, "
        f"{kill['seconds']}s of mutation, {kill['measured_files']} test files inside them;"
        " every killer recorded (no -x)",
        f"defect corpus: {defect['caught']} caught / {defect['replayed']} replayed; "
        f"{defect['known']} nodeid(s) in this tree"
        + (f", {defect['stale']} no longer collected" if defect["stale"] else ""),
        f"refusal codes: {refusal['codes']} asserted ({refusal['nodeid']} owned by one test);"
        " census: backend/tests/test_reason_coverage.py",
        f"cost: {cost['known']} known / {len(report.rows)} tests, {cost['memory_files']} file(s)"
        f" with peak MB; flake: {_flake_summary(report)}",
        f"classes: {counts}",
    ]


def _flake_summary(report: Report) -> str:
    named = [row for row in report.rows if row.flake != "unknown"]
    return f"named for {len(named)} test(s)" if named else "unknown (no test has two recorded runs)"


def finding(report: Report) -> list[str]:
    """The number the brief is about: what the unproven tests cost, and where the model is blind."""
    unproven = report.by_case("unproven")
    known = [row for row in unproven if row.seconds is not None]
    blind = report.by_case("unmeasured")
    total = sum(row.seconds or 0.0 for row in known)
    return [
        f"unproven: {len(unproven)} of {len(report.rows)} tests — inside the modules a kill map"
        " covers, and no signal earned them",
        f"  their cost: {total:.1f}s known for {len(known)} of them; "
        f"{len(unproven) - len(known)} have no measured duration (never counted as cheap)",
        f"unmeasured: {len(blind)} tests — the model is BLIND, not exonerating: "
        f"{report.signals['kill-map']['modules']} app module(s) have a kill map",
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
