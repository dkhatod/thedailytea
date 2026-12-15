"""The `## LOG` rule, split out of `worklog_lint.py` when §10 plus it passed 700 lines.

The trial's strict rung reads this block and nothing else (LAW-QUEUE 68). It was empty in 0 of 10
logs because lanes wrote the block last, if at all, and every surviving `t` was `null` — a stamp
remembered rather than observed. So the block is a red, its fix is one command (`make lane-start`),
and the two counterfeits it must catch are a fence with no machine-readable row and a row labelled
`observed` with no clock reading.

**The stamps are HOWTO-report's enum, not this rule's invention**: `observed` (a clock you read),
`derived` (order plus an anchor), `none` (no stamp exists). A two-value version reds a legitimate
`{"t": "~10:55", "stamp": "derived"}` row, and a lane that meets a too-small vocabulary invents a
value instead of forcing a wrong one — which is how §10's enum grew from four to seven.

Tier: **harness**, with `worklog_lint.py`: `PLACEMENT.md` test 1 says a developer with no agents
never
writes a lane work log, so this is not in `scripts/` and no product gate imports it. It **is** one
make target, `make log-lint`, and one declared non-gate in the census -- §71: a rule only a private
worktree can run is not a rule, and the row is what says out loud that this is not a gate.

**This module owns the heading rule.** `scripts/evidence.py` (the writer, `make lane-start`) imports
`LOG_HEADING` and `JSONL_FENCE` from here rather than spelling a second regex, so the writer and the
reader cannot drift: the same pattern decides what a block is on both sides (the dupe §71's move
exposed, and its first test in `scripts/tests/test_evidence_lane_start.py`).
"""

from __future__ import annotations

import json
import re

#: The block the trial reads. `## LOG`, any heading level, alone on its line — a sentence that
#: mentions the words is not the block (`open the LOG` in prose stays prose). One owner: the writer
#: in `scripts/evidence.py` imports this pattern, so the two can never disagree (§71).
LOG_HEADING = re.compile(r"^#{1,6}\s+LOG\s*$", re.IGNORECASE | re.MULTILINE)
#: The fence the rows live in. A LOG whose rows are bullets cannot be counted, so the fence is the
#: rule, not a style: the trial greps rows, and a row is a JSON object.
JSONL_FENCE = re.compile(r"^```(?:jsonl)?\s*$")
#: The three honest values, and they are HOWTO-report's, not this rule's invention: `observed` is a
#: clock you read, `derived` is order plus an anchor, `none` is no stamp at all. A two-value version
#: reds a legitimate `{"t": "~10:55", "stamp": "derived"}` row, and a lane that meets a too-small
#: vocabulary invents a value rather than forcing a wrong one — so the enum is the format's.
LOG_STAMPS = ("observed", "derived", "none")

#: The logs that predate the `## LOG` rule, frozen 2026-12-14 · 66 logs. A literal, not a file: it
#: is the **corpus** (gitignored `harness-local/`, per-worktree copies), so a data file beside this
#: module would name logs no reviewer can open — and the rule's history is a decision, so it belongs
#: where a diff shows it. Adding a name here is how a log stops being enforced, which is the one
#: edit
#: that should be hard. `--write-log-baseline` prints the block to paste; it never rewrites this
#: list.
LOG_BASELINE: tuple[str, ...] = (
    "battery-batch",
    "battery-reds",
    "beacon-rule",
    "cap-children",
    "capacity",
    "census-split",
    "ci-coverage",
    "claim-kit-verbs",
    "claim-prune",
    "claims",
    "claims-gate",
    "converge",
    "deadends",
    "devx-synthesis",
    "doc-etude",
    "docstring-union",
    "facts",
    "facts-preempt",
    "flake-guard",
    "friction-fixes",
    "gate-refusal",
    "green-base",
    "harness-audit",
    "impact-gate",
    "instrument-review",
    "land-law",
    "land-protect2",
    "land-reviews",
    "landing-2",
    "landing-3",
    "landing-4",
    "landing-5",
    "landing-6",
    "landing-queue",
    "lane-identity",
    "law-gate",
    "lean-repo",
    "life-split",
    "lifecycle",
    "lifecycle-wire",
    "log-miner",
    "merge-heads",
    "miner-tests",
    "no-compat",
    "no-reexport",
    "one-home",
    "quick-gate",
    "recovery-2",
    "rev-code",
    "rev-gates",
    "reviews",
    "scorecard",
    "selftest",
    "selftest-wire",
    "session-adapters",
    "session-miner",
    "settings-prefix",
    "suite-stratum",
    "tables-port",
    "tables-split",
    "tables-verify",
    "tier-audit",
    "upkeep",
    "value-ledger",
    "worklog-lint",
    "worktree-truth",
)


def log_body(text: str) -> tuple[str, int] | None:
    """The fenced body of the `## LOG` block and the line the heading sits on, or None."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not LOG_HEADING.match(line):
            continue
        start = None
        for offset in range(index + 1, len(lines)):
            if start is None:
                if JSONL_FENCE.match(lines[offset]):
                    start = offset + 1
                continue
            if JSONL_FENCE.match(lines[offset]):
                return "\n".join(lines[start:offset]), index + 1
        return "", index + 1
    return None


def log_rows(body: str) -> list[dict]:
    """The rows of a LOG fence that parse as objects: a malformed row is the defect's, not a
    crash."""
    found: list[dict] = []
    for line in body.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            found.append(row)
    return found


def log_defects(text: str) -> list[str]:
    """Every way one log fails the `## LOG` rule. Empty means an observation, not a recollection.

    The first red is the one that matters and it names the command that fixes it, because a lane
    that reads "no LOG" and does not know about `make lane-start` writes a plausible block by hand
    and re-invents `"t": null`. The rest catch the two counterfeits: a block with no
    machine-readable row, and a row labelled `observed` that carries no clock reading.
    """
    located = log_body(text)
    if located is None:
        return [
            "no `## LOG` block — run `make lane-start LANE=<lane>` FIRST: it writes this "
            "header and "
            'an opening row stamped `"stamp": "observed"` (or `derived` / `none`, the enum in '
            "docs/harness/HOWTO-report.md), so the lane start is a clock reading and not a memory "
            "(the trial's strict rung reads this block and nothing else)"
        ]
    body, heading = located
    if not body.strip():
        return [
            f"`## LOG` (line {heading}) has no fenced row — its first row is written by "
            "`make lane-start`"
        ]
    problems: list[str] = []
    rows = 0
    started = False
    for offset, line in enumerate(body.splitlines()):
        if not line.strip():
            continue
        number = heading + 1 + offset
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            problems.append(
                f"## LOG line {number}: not a JSON object — one row per line, `{{...}}`"
            )
            continue
        if not isinstance(row, dict):
            problems.append(f"## LOG line {number}: a row is an object, not a {type(row).__name__}")
            continue
        rows += 1
        started = started or row.get("why") == "lane start"
        stamp = row.get("stamp")
        if stamp is None:
            problems.append(
                f"## LOG line {number}: names no stamp — we cannot tell an observation from a "
                f"recollection; one of: {' | '.join(LOG_STAMPS)}"
            )
        elif stamp not in LOG_STAMPS:
            problems.append(
                f"## LOG line {number}: `{stamp}` is not a stamp; allowed: {' | '.join(LOG_STAMPS)}"
            )
        elif stamp in ("observed", "derived") and row.get("t") is None:
            problems.append(
                f'## LOG line {number}: `{stamp}` with `"t": null` — a stamp is a reading or an '
                "anchor; write the time, or say `none`"
            )
    if rows and not started:
        problems.append(
            f"## LOG (line {heading}) has {rows} row(s) and no `lane start` row — the block must "
            'open with `{"t": …,"stamp": "observed","why": "lane start"}`, which '
            "`make lane-start` writes"
        )
    # A header with one row is not a log. `make lane-start` writes the opening row, so a block that
    # stops there is the same failure as no block -- the strict rung reads *rows*, and one row with
    # `why: lane start` records no first move at all. Measured 15 Dec: 4 of 14 recent lanes had
    # exactly this, and each looked logged to every count that reads headings.
    # `started` is the condition, not `rows == 1`: a block whose single row is a *command* is
    # missing its opening row -- the defect above -- and calling it "only its opening row" named
    # the one thing that block did not have.
    if rows == 1 and started:
        problems.append(
            f"## LOG (line {heading}) carries only its opening row — a header plus one row is the "
            "same failure as no block: `make lane-start` wrote the start, and the trial reads the "
            "rows, so append one per command you run "
            '(`{"t": …, "stamp": "observed", "cmd": "…", "exit": 0}`)'
        )
    return problems
