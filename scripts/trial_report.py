"""`make trial-report`: turn the receipts lake into the blind trial's two pre-registered rates.

`harness-local/agent-workflow/ADOPTION-TRIAL.md` pre-registered **C2** (at least 3 of 12 blind
sessions discover and invoke the scoped tool without being told) and **C3** (the largest class of
lane wall time is `B1`, waiting on a long command, not `B6`, the capacity queue). Nothing scored
them: the design named the numerators and the denominators, and no command turned the lake into
either. This module is that command, and it is deliberately the smallest one that can be wrong in
the ways the trial's own "what would make this trial worthless" list forbids.

**Per session, never per invocation.** A lane that runs a gate forty times is one adoption, so rows
are folded into *sessions*: one lane's receipts, in timestamp order, split wherever the lane went
quiet for longer than `--gap` (default 30 min). The gap is a declared parameter, not a hidden one,
and
it is the only place this module invents a boundary.

**Nothing is guessed into a denominator.** Every lane is classified blind or routed from the tree,
by the trial's own rule -- a lane is *blind* when its brief exists and names no tool **at all**: no
`make` target, no `pytest`, no `uv run`, no `git grep`, no `harness.py`. That is the rule
`briefs/BLIND-TEMPLATE.md` must pass, and its first half (`git grep -n 'make ' BLIND-TEMPLATE.md`
returning nothing) is the check a stranger repeats. A lane with no brief, or with a brief that
names a tool, is routed and reported as such -- `briefs/cli-isolation.md` names no `make` and is
still not blind, because line 16 hands the lane a `uv run ... pytest` command. A lake with no blind
session prints `0 of 0 measured`, never `0 of 12`: an empty arm is a missing experiment, not a
failed one.

**What it refuses to score.** A claim whose data is absent is a finding. C3 needs a wall-time
*class*: the receipt records a command's duration (`seconds`, which is `B1`) and the seconds the
capacity queue held it (`wait_s`, which is `B6` -- `scripts/memguard.sh` times the gap between the
helper's `capacity=pending` plan and the plan that answers admission; its `seconds` clock starts
only after that, so the two numbers are disjoint; both are whole seconds). What the lake still
cannot split is the *remainder*: no row says whether it was a retry (B2), a re-read (B3), a wrong
tool (B4), the coarse gate (B5) or a review wait (B7). So C3 prints B1 against B6 with their
totals, and says which half of the claim is now checkable (B6 cannot lead if it is smaller) and
which is not
(B1 being the largest needs the remainder split). Rows recorded before `wait_s` landed carry none
and are counted, so B6 is a floor and never a silent zero.

**A lane is named by its row, not rebuilt from a branch.** `lane` is the row's own field, with
`lane_source` saying whether the lane set it (`env`) or the tree did (`branch`, `detached`). Rows
from before that field fall back to the branch spelling. This is the join the trial reads: the
first blind lane did real work and `LANES=blind-01` printed `0 of 0 measured`, because selection
compared the branch and nobody had told the lane to name itself.

Exit 0 measured, 2 cannot measure (no lake, an unreadable one, or zero receipt rows). Not a gate:
its subject is the trial's bookkeeping, not the code under review.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
# `ROOT` only: `harness/bin/harness.py` is a *module* named `harness`, so putting `harness/bin` on
# the path ahead of a `ROOT` the caller already supplied makes `import harness.bin.…` fail with
# "'harness' is not a package" -- exactly what `make selftest`'s `PYTHONPATH=<root>` produced
# (nightly 49819398551, 16 Dec). Same pattern as `scripts/adoption.py`.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.bin.tdt_test_visibility.home import (  # noqa: E402  # pyrefly: ignore[missing-import]
    run_root,
)
from harness.bin.tdt_test_visibility.lake_receipts import (  # noqa: E402  # pyrefly: ignore[missing-import]
    receipts_path,
)

#: A lane that goes quiet for longer than this starts a new session. 30 min: longer than any
#: single guarded command in the lake costs, shorter than the hour a lane spends between a landing
#: and the next brief. Declared, overridable, and printed in the header so a reader can disagree.
SESSION_GAP_S = 1800

#: The scoped toolbelt the trial asks about: the commands that exist to answer a question *about*
#: the work rather than to run the change. A session that invokes one of these has found the
#: toolbelt; a session that only runs the coarse gate has taken the status quo. Prefixes are the
#: command as `scripts/memguard.sh` records it, after `env` assignments are stripped.
TOOLS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("search", ("make search",)),
    ("where", ("make where",)),
    ("measure", ("make measure",)),
    ("owns", ("make owns",)),
    ("brief-check", ("make brief-check",)),
    ("tips", ("make tip-audit",)),
    ("reds", ("make reds",)),
    ("reachable", ("make reachable",)),
    ("fact", ("make fact", "make facts")),
    ("explain", ("make explain",)),
    ("config", ("make config",)),
    ("view", ("make view",)),
    ("escapes", ("make escapes",)),
    ("escape-rate", ("make escape-rate",)),
    ("worktrees", ("make worktrees",)),
    ("impact", ("make impact", "make impact-base")),
    ("verify-changed", ("make verify-changed",)),
    ("verify-static-changed", ("make verify-static-changed",)),
    ("verify-static-delta", ("make verify-static-delta",)),
    ("check-sizes-changed", ("make check-sizes-changed",)),
    ("check-sizes-delta", ("make check-sizes-delta",)),
    ("quick", ("make quick",)),
    ("cost", ("make cost",)),
    ("instruments", ("make instruments",)),
    ("scenarios", ("make scenarios",)),
    ("selftest", ("make selftest",)),
    ("parameter-proofs", ("make parameter-proofs",)),
    ("defect-replay", ("make defect-replay",)),
    ("capacity-report", ("make capacity-report",)),
    ("session-report", ("make session-report",)),
    ("adoption", ("make adoption",)),
    ("reviews", ("make reviews",)),
    ("life", ("make life",)),
    ("scorecard", ("make scorecard",)),
    ("report", ("make report",)),
    ("test-value", ("make test-value",)),
    ("test-taxonomy", ("make test-taxonomy",)),
    ("test-health", ("make test-health",)),
    ("visibility-report", ("make visibility-report",)),
    ("upkeep", ("make upkeep",)),
    ("verdict", ("make verdict",)),
    ("trial-report", ("make trial-report",)),
    ("tier-census", ("make tier-census",)),
    ("vocabulary", ("make vocabulary",)),
    ("claims", ("make claims",)),
    ("denominator", ("make denominator",)),
    ("harness", ("harness/bin/harness.py", "uv run harness/bin/harness.py")),
)

#: Makefile targets that run harness code but do **not** answer a question about the work: gates
#: whose exit code is the answer, setup/dev/render steps, and lane-process commands. Declared here,
#: once, so `scripts/tests/test_trial_report.py` can require every harness target in the Makefile
#: to be a `TOOLS` entry or on this list -- a new instrument cannot silently fall out of the arm.
NOT_A_TOOL: frozenset[str] = frozenset(
    {
        # Gates: the exit code is the answer, already the coarse set or a verifier.
        "check-comments",
        "check-perf",
        "check-sizes",
        "docs-validate",
        "drills",
        "flake-test",
        "harness-docs",
        "land-corpus",
        "land-gate",
        "land-train",
        "lane-finish",
        "sabotage",
        "search-selftest",
        "tests",
        "verify-commit",
        "verify-docs",
        "verify-fast",
        "verify-full",
        "verify-tally",
        "test-visible",
        "walls-refresh",
        # Setup, rendering and experiment harnesses.
        "bench",
        "cover",
        "engine-ab",
        "eval",
        "grab-probe",
        "obligations",
        "pictures-probe",
        "faces-check",
        "judge",
        "mutation-score",
        "page-end",
        "reel",
        "reel-loop",
        "reel-tests",
        "schema-doc",
        "setup",
        "setup-check",
        "showcase-png",
        # Lane and process commands: they record or route work, not answer a question about it.
        "concepts",
        "crit",
        "evidence",
        "flake-quarantine",
        "friction",
        "help",
        "lane-start",
        "lanes",
        "law-check",
        "log-lint",
        "mttc",
        "ops",
        "pr-stack",
        "reap",
        "visibility-ingest",
    }
) | frozenset({"escapes", "view", "land-check", "land-suite"})  # late lanes/views

#: The coarse gate: what a lane runs when it has not found the scoped path. Kept separate from
#: `TOOLS` because the pre-registered outcome is a *share*, and two sets are what a share needs.
COARSE: tuple[str, ...] = (
    "make verify-fast",
    "make verify-full",
    "make verify-static",
    "make verify-docs",
    "make tests",
    "make test-visible",
    "uv run pytest",
    "pytest",
)

#: The refusal phrase `harness/selftest.toml` and `scripts/instruments.py` both match on. Exit 2
#: is this repository's code for "cannot measure this", and the phrase is what tells a refusal
#: from a crash.
REFUSAL = "NOT MEASURED"

#: What a brief names when it hands its lane a tool. The template's test (`git grep -n 'make '`)
#: is the first entry; the rest are the same fact in the spellings a brief actually uses, because
#: `briefs/cli-isolation.md` names no `make` target and still tells its lane to run `uv run ...
#: pytest`. A rule that only checked `make ` would call that lane blind and inflate the arm.
TOOL_WORDS: tuple[str, ...] = ("make ", "pytest", "uv run ", "python -m ", "git grep", "harness.py")

BRIEFS = ROOT / "harness-local" / "agent-workflow" / "briefs"


@dataclass(frozen=True)
class Receipt:
    """One guarded run, reduced to the fields the trial reads."""

    ts: datetime
    seconds: int
    exit: int | None
    cmd: str
    bypass: bool
    capacity: str | None
    branch: str
    lane: str = ""
    wait_s: float | None = None

    @property
    def ends(self) -> datetime:
        return self.ts + timedelta(seconds=self.seconds)


def normal(cmd: str) -> str:
    """The command without `env VAR=...`: the guard records them, they run nothing."""
    words = cmd.split()
    if words[:1] == ["env"]:
        words = words[1:]
        while words and "=" in words[0]:
            words = words[1:]
    return " ".join(words)


def classify(cmd: str, table: Iterable[tuple[str, tuple[str, ...]]]) -> str | None:
    """The first tool whose pattern is a whole-word prefix of the command, or None."""
    head = normal(cmd)
    for name, prefixes in table:
        for prefix in prefixes:
            if head == prefix or head.startswith(prefix + " "):
                return name
    return None


def coarse(cmd: str) -> str | None:
    head = normal(cmd)
    for prefix in COARSE:
        if head == prefix or head.startswith(prefix + " "):
            return prefix
    return None


def _stamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None


def _exit(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _float(value: Any) -> float | None:
    """A non-negative duration, or None: a `0.0` the queue wrote is a measurement, an absent field
    is not, and the two must not fold together."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value >= 0 else None


def lane_of(got: dict[str, Any]) -> str:
    """The lane a row belongs to: its own field, else the branch it was recorded on.

    The guard writes `lane` (and `lane_source` says whether the lane or the tree named it). A row
    recorded before that field existed still names its branch, and `lane/<name>` is the registry's
    spelling, so the branch is the fallback -- `HEAD` included, because a detached row from that
    era has nothing better and this function will not invent a sha it was not given.
    """
    lane = got.get("lane")
    if isinstance(lane, str) and lane.strip():
        return lane.strip()
    branch = str(got.get("branch") or "").strip()
    if branch.startswith("lane/"):
        return branch.removeprefix("lane/").strip()
    return branch


def read_rows(path: Path) -> tuple[list[Receipt], int]:
    """Every parseable row, and how many lines were skipped (a torn tail is normal, not fatal)."""
    rows: list[Receipt] = []
    skipped = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            got = json.loads(line)
        except ValueError:
            skipped += 1
            continue
        if not isinstance(got, dict):
            skipped += 1
            continue
        ts = _stamp(got.get("ts"))
        if ts is None:
            skipped += 1
            continue
        seconds = got.get("seconds")
        rows.append(
            Receipt(
                ts=ts,
                seconds=seconds if isinstance(seconds, int) and seconds >= 0 else 0,
                exit=_exit(got.get("exit")),
                cmd=str(got.get("cmd") or ""),
                bypass=got.get("bypass") is True,
                capacity=got.get("capacity") if isinstance(got.get("capacity"), str) else None,
                branch=str(got.get("branch") or ""),
                lane=lane_of(got),
                wait_s=_float(got.get("wait_s")),
            )
        )
    return rows, skipped


def selected(lane: str, lanes: Sequence[str]) -> bool:
    """Whether a row's lane belongs to one of the named lanes (`trial` or `lane/trial`).

    A `detached:<short-sha>` lane is named by a prefix: nobody types seven hex characters twice, and
    a commit that is the lane is still that commit when only four of them are given.
    """
    if not lanes:
        return True
    for want in lanes:
        if lane == want or lane == f"lane/{want}" or lane.endswith(f"/{want}"):
            return True
        if want.startswith("detached:") and lane.startswith(want):
            return True
    return False


@dataclass
class Session:
    """One lane's turns between two long silences: the unit the trial counts."""

    lane: str
    start: datetime
    rows: list[Receipt]

    @property
    def end(self) -> datetime:
        return max(row.ends for row in self.rows)

    @property
    def wall_s(self) -> int:
        return max(0, int((self.end - self.start).total_seconds()))

    @property
    def b1_s(self) -> int:
        """`B1`: wall time inside a guarded command, the one class the receipt times."""
        return sum(row.seconds for row in self.rows)

    @property
    def first(self) -> Receipt:
        return self.rows[0]

    @property
    def first_legal(self) -> Receipt | None:
        """The first command that ran to the repo's success code (0); None when none did."""
        return next((row for row in self.rows if row.exit == 0), None)

    @property
    def tool(self) -> str | None:
        """The first scoped tool this session invoked, or None."""
        return next((name for row in self.rows if (name := classify(row.cmd, TOOLS))), None)

    @property
    def ttc_s(self) -> int | None:
        """Seconds from the session's first guarded command to its first scoped tool.

        A floor, not a clock: the session began before its first guarded command, and a lane that
        reads for ten minutes then calls the tool is measured at zero. Printed with that caveat.
        """
        hit = next((row for row in self.rows if classify(row.cmd, TOOLS)), None)
        return None if hit is None else max(0, int((hit.ts - self.start).total_seconds()))

    @property
    def bypasses(self) -> int:
        return sum(1 for row in self.rows if row.bypass)

    @property
    def queue_s(self) -> float:
        """`B6`, as far as the lake can see it: the queue seconds on the rows that recorded them."""
        return round(sum(row.wait_s or 0.0 for row in self.rows), 3)


def sessions(rows: Sequence[Receipt], gap_s: int = SESSION_GAP_S) -> list[Session]:
    """Fold receipts into sessions: one lane, ordered, split on a silence longer than `gap_s`."""
    by_lane: dict[str, list[Receipt]] = {}
    for row in rows:
        by_lane.setdefault(row.lane, []).append(row)
    made: list[Session] = []
    for lane, lane_rows in sorted(by_lane.items()):
        ordered = sorted(lane_rows, key=lambda row: row.ts)
        start = ordered[0].ts
        current = [ordered[0]]
        for row in ordered[1:]:
            if (row.ts - current[-1].ts).total_seconds() > gap_s:
                made.append(Session(lane=lane, start=start, rows=current))
                start, current = row.ts, [row]
            else:
                current.append(row)
        made.append(Session(lane=lane, start=start, rows=current))
    return sorted(made, key=lambda session: (session.start, session.lane))


def blind(lane: str, briefs: Path = BRIEFS) -> tuple[bool, str]:
    """Whether a lane was dispatched blind: its brief exists and names no tool at all.

    The rule is the trial's, not this module's: `ADOPTION-TRIAL.md` says a T2 brief *names no tool*,
    and the template in `briefs/BLIND-TEMPLATE.md` is checked by the same grep. So the arm is
    re-derivable from the tree, and a lane whose brief is missing or names a `make` target is
    routed -- the status quo -- and says so.
    """
    stem = lane.split("/")[-1]
    page = briefs / f"{stem}.md"
    # The manager writes briefs in the SHARED checkout, and `.worktreeinclude` copies that directory
    # once at creation — so a brief written after this worktree was made is not here, and the lane
    # reads "no brief" (measured 16 Dec: blind-13, the arm's first scorable session). The shared
    # checkout is the owner of `harness-local/`, so it is asked second, never instead.
    if not page.is_file():
        shared = (
            run_root().parents[2] / "harness-local" / "agent-workflow" / "briefs" / f"{stem}.md"
        )
        page = shared if shared.is_file() else page
    if not page.is_file():
        return False, "no brief"
    try:
        text = page.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False, "brief unreadable"
    return (not any(word in text for word in TOOL_WORDS)), f"briefs/{stem}.md"


def _one_line(session: Session) -> str:
    legal = session.first_legal
    first = f"{normal(legal.cmd)[:34]} (exit {legal.exit})" if legal else "--"
    tool = session.tool or "no"
    ttc = "--" if session.ttc_s is None else f"{session.ttc_s}"
    return (
        f"{session.lane:26} {session.start.strftime('%m-%dT%H:%MZ'):14} {first:38} "
        f"{tool:22} {ttc:>7} {session.bypasses:>8} {len(session.rows):>5}"
    )


def _median(values: Sequence[int]) -> str:
    return "--" if not values else f"{int(statistics.median(values))}"


def arm_lines(chosen: Sequence[Session], briefs: Path) -> list[str]:
    """The arm's aggregate, and the two pre-registered claims with their denominators."""
    total = len(chosen)
    lanes_all = {session.lane for session in chosen}
    blind_ids = {session.lane for session in chosen if blind(session.lane, briefs)[0]}
    found = [session for session in chosen if session.tool]
    blind_sessions = [session for session in chosen if session.lane in blind_ids]
    blind_found = [session for session in blind_sessions if session.tool]
    ttc = [session.ttc_s for session in chosen if session.ttc_s is not None]
    routed_first = sum(
        1
        for session in chosen
        if session.first_legal is not None and classify(session.first_legal.cmd, TOOLS)
    )
    wall = sum(session.wall_s for session in chosen)
    b1 = sum(session.b1_s for session in chosen)
    bypasses = sum(session.bypasses for session in chosen)
    b1_pct = "--" if not wall else f"{100 * b1 / wall:.0f}% of {wall} s"
    lines = [
        "",
        f"arm: {total} sessions on {len(lanes_all)} lanes · "
        f"discovered {len(found)} of {total} · ttc median {_median(ttc)} s (n={len(ttc)}) · "
        f"bypasses {bypasses} · rows {sum(len(session.rows) for session in chosen)}",
        f"routed-first: {routed_first} of {total} sessions opened with a scoped tool, "
        "not the coarse gate",
        "",
        _claim_c2(blind_sessions, blind_found, len(lanes_all - blind_ids)),
        "",
        _claim_c3(chosen, wall, b1, b1_pct),
    ]
    return lines


def _claim_c2(
    blind_sessions: Sequence[Session], blind_found: Sequence[Session], routed_lanes: int
) -> str:
    """C2, with the `0 of 0 measured` / `0 of 12` difference kept where a reader can see it."""
    head = "C2 (>= 3 of 12 blind sessions discover and invoke): "
    if not blind_sessions:
        return (
            head + "0 of 0 measured. No session in this selection was dispatched blind: all "
            f"{routed_lanes} lane(s) it covers name a `make` target in their brief "
            "or have no brief, "
            "so there is no denominator -- an empty arm, not a zero. What is missing: 12 blind "
            "sessions (a brief with no `make ` in it) whose guarded runs reach this lake. Until "
            "then C2 is unscorable, and its falsifier (`< 2 of 12`) cannot fire either."
        )
    n = len(blind_sessions)
    d = len(blind_found)
    if n < 12:
        verdict = (
            f"{d} of {n} measured -- the pre-registered denominator is 12, so this is a "
            "running count, not the claim"
        )
    elif d >= 3:
        verdict = f"{d} of {n} -- confirmed"
    elif d < 2:
        verdict = f"{d} of {n} -- falsified"
    else:
        verdict = (
            f"{d} of {n} -- neither confirmed nor falsified (C2 needs 3, its falsifier needs <2)"
        )
    caveat = (
        "\n      Caveat the design cannot remove: a receipt proves the tool was *invoked*, never "
        "that the lane *explored* before invoking -- `make help` and a docstring read leave no "
        "guarded row, so the pre-registered 'exploratory move then invocation' is only half "
        "visible here."
    )
    return head + verdict + caveat


def _claim_c3(chosen: Sequence[Session], wall: int, b1: int, b1_pct: str) -> str:
    """C3: the largest wall-time class, with the queue now measured and the remainder still not.

    Two classes are in the lake: `B1` (`seconds`, the guarded run) and `B6` (`wait_s`, the queue).
    That is enough to test the claim's *falsifier* -- if the queue is larger than the runs, B6 leads
    and C3 is falsified -- and not enough to confirm it, because five other classes share the
    remainder. A row recorded before `wait_s` landed carries none, so B6 is a floor and the count of
    such rows is printed rather than folded into a zero.
    """
    head = "C3 (the largest wall-time class is B1 waiting, not B6 capacity queue): "
    if not chosen:
        return head + "0 of 0 measured. No session was selected, so no class has a total."
    rows = [row for session in chosen for row in session.rows]
    guarded = sum(1 for row in rows if row.capacity is not None)
    bypasses = sum(session.bypasses for session in chosen)
    timed = [row.wait_s for row in rows if row.wait_s is not None]
    queue = round(sum(timed), 3)
    unattributed = max(0, wall - b1 - queue)
    verdict = (
        f"falsified on this selection: the queue is larger than the runs ({queue:.1f} s > {b1} s)"
        if queue > b1
        else f"B6 cannot lead: {queue:.1f} s of queue against {b1} s of runs"
    )
    return (
        head
        + f"{verdict}. "
        + f"B1 is {b1} s of {wall} s session wall ({b1_pct}); B6 (`wait_s`, the shell's clock "
        "between the pending plan and the admission answer) is "
        + (f"{queue:.1f} s" if timed else "unrecorded")
        + f" across {len(timed)} of {len(rows)} rows"
        + (
            f" -- {len(rows) - len(timed)} row(s) predate the field, so B6 is a floor"
            if len(timed) < len(rows)
            else ""
        )
        + f"; {unattributed} s of {wall} s is unattributable, because no row says whether it was "
        "a retry (B2), a re-read (B3), a wrong tool (B4), the coarse gate (B5) or a review wait "
        f"(B7). {guarded} of {len(rows)} rows carry a capacity state and {bypasses} bypassed the "
        "queue. One field (a class on each row) closes the remainder; the queue half is closed."
    )


def render(chosen: Sequence[Session], path: Path, skipped: int, gap_s: int, briefs: Path) -> str:
    header = (
        f"trial-report: {len(chosen)} session(s) · {path} · gap {gap_s} s · {skipped} unparseable "
        "line(s) skipped"
    )
    column = (
        f"{'lane':26} {'session start':14} {'first legal command':38} {'discovered':22} "
        f"{'ttc_s':>7} {'bypasses':>8} {'rows':>5}"
    )
    body = [_one_line(session) for session in chosen]
    return "\n".join([header, column, *body, *arm_lines(chosen, briefs)])


def payload(
    chosen: Sequence[Session], path: Path, skipped: int, gap_s: int, briefs: Path
) -> dict[str, Any]:
    """The same answer for a consumer: per session rows plus the totals behind the two claims."""
    return {
        "lake": str(path),
        "gap_s": gap_s,
        "skipped_lines": skipped,
        "sessions": [
            {
                "lane": session.lane,
                "start": session.start.isoformat(),
                "blind": blind(session.lane, briefs)[0],
                "first": normal(session.first.cmd),
                "first_legal": normal(session.first_legal.cmd) if session.first_legal else None,
                "tool": session.tool,
                "ttc_s": session.ttc_s,
                "bypasses": session.bypasses,
                "rows": len(session.rows),
                "wall_s": session.wall_s,
                "b1_s": session.b1_s,
                "queue_s": session.queue_s,
            }
            for session in chosen
        ],
        "totals": {
            "sessions": len(chosen),
            "discovered": sum(1 for session in chosen if session.tool),
            "blind_sessions": sum(1 for session in chosen if blind(session.lane, briefs)[0]),
            "wall_s": sum(session.wall_s for session in chosen),
            "b1_s": sum(session.b1_s for session in chosen),
            "queue_s": round(sum(session.queue_s for session in chosen), 3),
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="score the blind adoption trial from the receipts lake"
    )
    parser.add_argument(
        "--lanes", default="", help="comma-separated lane ids (`trial` or `lane/trial`)"
    )
    parser.add_argument(
        "--since", default="", help="ISO timestamp; keep sessions starting at or after it"
    )
    parser.add_argument(
        "--gap", type=int, default=SESSION_GAP_S, help="seconds of silence that split sessions"
    )
    parser.add_argument("--path", default="", help="the receipts file (default: the lake's own)")
    parser.add_argument("--briefs", default="", help="the briefs dir the arm is classified from")
    parser.add_argument("--json", action="store_true", help="one JSON object instead of the table")
    opts = parser.parse_args(argv)

    path = Path(opts.path) if opts.path else receipts_path()
    briefs = Path(opts.briefs) if opts.briefs else BRIEFS
    lanes = [part.strip() for part in opts.lanes.split(",") if part.strip()]
    since = _stamp(opts.since) if opts.since else None
    if opts.since and since is None:
        print(f"{REFUSAL}: --since {opts.since!r} is not an ISO timestamp", file=sys.stderr)
        return 2
    if not path.is_file():
        print(
            f"{REFUSAL}: no receipts lake at {path} (nothing ran through the guard)",
            file=sys.stderr,
        )
        return 2
    try:
        rows, skipped = read_rows(path)
    except OSError as failure:
        print(f"{REFUSAL}: cannot read {path}: {failure}", file=sys.stderr)
        return 2
    kept = [row for row in rows if selected(row.lane, lanes) and (since is None or row.ts >= since)]
    chosen = sessions(kept, opts.gap)
    if not chosen:
        asked = ",".join(lanes) or "all"
        when = opts.since or "any"
        print(
            f"{REFUSAL}: 0 of 0 measured -- {len(rows)} row(s) in {path} and none in this "
            f"selection (lanes={asked}, since={when})",
            file=sys.stderr,
        )
        return 2
    if opts.json:
        print(json.dumps(payload(chosen, path, skipped, opts.gap, briefs), indent=2))
    else:
        print(render(chosen, path, skipped, opts.gap, briefs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
