"""`make reap` — a tree whose lane is gone, named with its RSS and its age, killed only on request.

**The measured problem** (LAW-QUEUE §60, mechanism 2): background jobs were seen **still running
after the agent that started them ended** (`j362`, `j383`), and a killed agent reparents its
`pytest` tree to `launchd`. A freeze and a relaunch therefore *accumulate* orphaned test trees, and
the machine dies with CPU and RAM looking fine at a glance because the load is spread over
processes no single `ps` view relates to each other.

**Two proofs of "nobody owns this", and neither one is a guess:**

1. **The parent is gone** (`ppid` 1). A reparented process is an orphan by definition: whatever
   asked for it is dead. This is the strong signal, and it costs one `ps` table.
2. **Its worktree is quiet** — no live claim in the lane ledger and no commit in 30 minutes. A live
   lane commits inside 10 minutes by rule, so a checkout silent for 30 is a lane that stopped
   (crashed, was killed, or walked away). This rule is the weaker one and it says so: it needs the
   process's cwd, which costs one `lsof` per candidate, and it is why `--execute` is opt-in.

**A process whose lane holds a live claim is never touched**, under either rule: not its pid, not
anything running inside that claim's checkout. That is the one guard that matters — the reaper runs
from the same fleet it is cleaning, and a reaper that kills a working lane's suite is worse than the
leak it was written for.

**Listing is the default; killing is `--execute`.** The dry run prints what it found with RSS and
age, so a person can recognise their own run in the list before anything dies. With `--execute` the
last line is the receipt: `reaped N process(es), M MB`.

**Rule 2's evidence is weaker, so ending one costs one more word.** `--execute` ends rule-1 rows
(a missing parent is a proof); a rule-2 row also needs `--quiet-worktrees`, because "no commit in
30 minutes" is silence and silence is also what a long careful edit looks like. The asymmetry is
the point: a missed orphan costs memory, a killed live suite costs the work.

Why not `pkill -f pytest`: it matches the reaper's own command line and this fleet's live lanes
alike, it has no notion of a claim, and it cannot tell a 40-minute suite from a 3-second import.
Every row here is a *named* process with a parent, an age and an owner, which is the only reason a
kill is defensible at all.

What it cannot see, said plainly: a reparented process that has already dropped its cwd (a worker
that `chdir`ed into `/`) is caught by rule 1 and not by rule 2, so its worktree is never named; a
process on another host is invisible; and a live lane whose claim expired by clock while it was
still working can look quiet to rule 2 — which is why the claim check runs first and a 90-minute
claim TTL beats a 30-minute commit rule.

Exit contract: **0** nothing to reap, or `--execute` reaped everything it named · **1** candidates
found and nothing killed (the bare `make reap` answer: there is a leak, here it is) · **2** usage.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

#: `scripts/` on the path first: `lanes_ledger` is a sibling that owns the ledger path, the process
#: table and the staleness rule, and a second reader of `tea-lanes` here would be a second opinion.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lanes_ledger as ledger  # pyrefly: ignore[missing-import]

#: A lane commits inside ten minutes by rule (HEAD.md), so thirty minutes of silence is three missed
#: commits. The number is the claim's weaker witness, and it is here rather than buried in a call.
QUIET_COMMIT_MIN = 30.0

#: Names a test runner answers to in `ps`, and the interpreters this fleet's suites run under.
RUNNER_NAMES = ("pytest", "py.test")
INTERPRETERS = ("python", "python3", "pythonw")

#: SIGTERM, then this many seconds, then SIGKILL. A suite that ignores SIGTERM (a stuck xdist
#: worker in a C call) is exactly the one that must die, so the second signal is not optional.
TERM_GRACE_S = 3.0

#: Seconds a killed process gets to disappear before the reaper calls it a failure to kill.
GONE_WAIT_S = 5.0

EXIT_CLEAN, EXIT_FOUND, EXIT_USAGE = 0, 1, 2


@dataclass
class Row:
    """One process under consideration: what it is, who started it, and why it is a candidate."""

    pid: int
    ppid: int
    age_s: float
    rss_mb: int
    command: str
    cwd: str = ""
    reason: str = ""

    def age(self) -> str:
        """The age a person reads, in the same shape `lanes_ledger.age` uses for a claim."""
        if self.age_s < 90:
            return f"{int(self.age_s)}s"
        if self.age_s < 90 * 60:
            return f"{int(self.age_s // 60)}m"
        return f"{int(self.age_s // 3600)}h {int(self.age_s % 3600 // 60)}m"

    def line(self) -> str:
        """One row: pid, age, RSS, why, and the command cut short -- the four facts a kill needs."""
        return (
            f"  pid {self.pid:<7} {self.age():>7} {self.rss_mb:>5} MB  {self.reason:<26} "
            f"{self.cwd or '?':<24} {self.command[:90]}"
        )


@dataclass
class Report:
    """What this run found, kept, and killed -- one object, so the receipt is arithmetic."""

    candidates: list[Row] = field(default_factory=list)
    kept: list[tuple[Row, str]] = field(default_factory=list)
    killed: list[Row] = field(default_factory=list)
    survived: list[Row] = field(default_factory=list)

    def mb(self, rows: list[Row] | None = None) -> int:
        """Megabytes of RSS in the rows named, defaulting to the ones this run ended."""
        return sum(row.rss_mb for row in (self.killed if rows is None else rows))

    def weak(self) -> list[Row]:
        """The candidates whose evidence is rule 2 (a quiet checkout), not a missing parent."""
        return [row for row in self.candidates if row.ppid != 1]


# --- reading the machine ----------------------------------------------------------------------


def seconds(text: str) -> float:
    """`ps` elapsed time (`[[dd-]hh:]mm:ss`) in seconds; a shape we cannot read is 0, not a guess.

    macOS `ps` has `etime` and not `etimes`, so the parsing lives here rather than in an option
    that exists only on Linux. A wrong age would misprice every row, so an unreadable one is 0 and
    the row says `0s` -- visible, instead of a plausible lie.
    """
    text = text.strip()
    days = 0
    if "-" in text:
        head, _, text = text.partition("-")
        days = int(head) if head.isdigit() else 0
    parts = text.split(":")
    try:
        numbers = [int(part) for part in parts]
    except ValueError:
        return 0.0
    if len(numbers) == 2:
        return days * 86400 + numbers[0] * 60 + numbers[1]
    if len(numbers) == 3:
        return days * 86400 + numbers[0] * 3600 + numbers[1] * 60 + numbers[2]
    return days * 86400


def is_runner(command: str) -> bool:
    """Whether a command line **is** a test runner (or the interpreter a suite starts under).

    The program only -- `argv[0]` -- not the whole line. A `bash -c "… pytest …"` wrapper matches on
    its arguments and is not a suite: it is the shell a suite runs under, and reaping the shell
    without the python under it would free nothing and hide the row that mattered. `uv` execs the
    interpreter and `pytest` is that interpreter's child, so both arrive here as `python`.
    """
    words = command.split()
    if not words:
        return False
    program = words[0].rsplit("/", 1)[-1].strip("'\"").lower()
    if program in RUNNER_NAMES:
        return True
    return program.startswith(INTERPRETERS) and not program.endswith(".py")


def is_browser(command: str) -> bool:
    """Whether a command line is a headless browser Playwright launched, never the user's Chrome."""
    if not command or "--headless" not in command:
        return False
    if "/ms-playwright/" in command:
        return True
    return "--user-data-dir=" in command and "playwright_" in command


def processes() -> list[Row]:
    """Every process on this host, one `ps` table: pid, parent, age, RSS and the command line.

    `ps -axo` rather than `pgrep -f`: one read answers both rules (a parent of 1 and an age), and a
    single table means two rows cannot disagree about a process that exited between reads.
    """
    got = ledger.proc.run(("ps", "-axo", "pid=,ppid=,etime=,rss=,command="), timeout=30)
    if got.code != 0:  # pragma: no cover - no ps on this host
        return []
    rows: list[Row] = []
    for line in got.stdout.splitlines():
        fields = line.split(None, 4)
        if len(fields) < 5 or not fields[0].isdigit() or not fields[1].isdigit():
            continue
        rss = int(fields[3]) if fields[3].isdigit() else 0
        rows.append(
            Row(
                pid=int(fields[0]),
                ppid=int(fields[1]),
                age_s=seconds(fields[2]),
                rss_mb=rss // 1024,
                command=" ".join(fields[4].split()),
            )
        )
    return rows


def cwd_of(pid: int) -> str:
    """A process's working directory, or `''` when this user may not ask.

    `lsof` because `ps` does not publish a cwd and macOS has no `/proc`. One call per *candidate*,
    not per process: the list is already narrowed to test runners by then, and the answer is what
    decides whether rule 2 may speak at all.
    """
    got = ledger.proc.run(("lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"), timeout=15)
    if got.code != 0:
        return ""
    for line in got.stdout.splitlines():
        if line.startswith("n/"):
            return line[1:]
    return ""


def ancestors(pid: int, table: dict[int, int]) -> set[int]:
    """This process's own chain up to the root: a reaper must never reap what it runs inside."""
    seen: set[int] = set()
    while pid > 1 and pid not in seen:
        seen.add(pid)
        pid = table.get(pid, 1)
    return seen


def commit_minutes(cwd: str) -> float | None:
    """Minutes since the last commit in `cwd`, or `None` when it is not a checkout git can read."""
    got = ledger.proc.run(("git", "-C", cwd, "log", "-1", "--format=%ct"), timeout=20)
    if got.code != 0 or not got.stdout.strip().isdigit():
        return None
    return max(0.0, (time.time() - float(got.stdout.strip())) / 60)


def live_checkouts(ttl: float) -> dict[str, str]:
    """`cwd -> lane` for every claim that still holds: the checkouts nothing here may touch.

    `stale_reason` is the ledger's own answer, so this cannot disagree with `make lanes --check`
    about whether a claim is live -- a reaper with its own staleness rule would eventually kill a
    lane that the registry still considers working.
    """
    _, files = ledger.ledger_files()
    claims, _ = ledger.read_claims(files)
    live: dict[str, str] = {}
    for claim in claims:
        if ledger.stale_reason(claim, ttl) is None:
            where = str(claim.get("cwd") or "")
            if where:
                live[str(Path(where))] = str(claim.get("lane") or "?")
    return live


def inside(cwd: str, checkouts: dict[str, str]) -> str:
    """The live lane whose checkout `cwd` is inside, or `''`. Prefix, not equality: a suite runs in
    a subdirectory as often as at the root, and a claim protects the tree, not one path."""
    if not cwd:
        return ""
    here = Path(cwd)
    for where, lane in checkouts.items():
        if here == Path(where) or Path(where) in here.parents:
            return lane
    return ""


def candidates(*, ttl: float, quiet_min: float = QUIET_COMMIT_MIN) -> Report:
    """The two rules, in order, with every row that is kept saying why it was kept.

    Rule 1 (`ppid` 1) is decided from the table alone. Rule 2 needs the cwd, so it runs second and
    only over the runners rule 1 left behind: a checkout is asked about once per distinct cwd, not
    once per process, because `git log` on a quiet tree is the most expensive call here.
    """
    table = processes()
    parents = {row.pid: row.ppid for row in table}
    own = ancestors(os.getpid(), parents)
    live = live_checkouts(ttl)
    report = Report()
    quiet: dict[str, float | None] = {}
    for row in table:
        if (
            row.pid <= 1
            or row.pid in own
            or not (is_runner(row.command) or is_browser(row.command))
        ):
            continue
        lane = ""
        row.cwd = cwd_of(row.pid)
        lane = inside(row.cwd, live)
        if lane:
            report.kept.append((row, f"live claim held by {lane}"))
            continue
        if row.ppid == 1:
            row.reason = "parent gone (ppid 1)"
            report.candidates.append(row)
            continue
        if not row.cwd:
            continue  # nobody can say which tree this belongs to; rule 1 is the only proof
        if row.cwd not in quiet:
            quiet[row.cwd] = commit_minutes(row.cwd)
        minutes = quiet[row.cwd]
        if minutes is None or minutes < quiet_min:
            continue
        row.reason = f"no commit in {int(minutes)}m"
        report.candidates.append(row)
    report.candidates.sort(key=lambda row: -row.rss_mb)
    return report


# --- killing ----------------------------------------------------------------------------------


def alive(pid: int) -> bool:
    """Whether a pid is a **live** process. A zombie has exited; it only waits to be reaped.

    `lanes_ledger.alive` answers "does this pid exist", which is the right question for a claim (a
    claim's owner is never our child) and the wrong one here: a suite that has just been signalled
    is a zombie until its parent reaps it, so `kill 0` keeps saying yes and a reaper would report
    every kill as a failure to kill. `waitpid` on a pid that is not our child raises, and then the
    ledger's answer stands -- production orphans are never our children.
    """
    try:
        reaped, _status = os.waitpid(pid, os.WNOHANG)
    except (ChildProcessError, OSError):
        reaped = 0
    if reaped == pid:
        return False
    return ledger.alive(pid)


def end(rows: list[Row]) -> tuple[list[Row], list[Row]]:
    """SIGTERM the whole set, wait `TERM_GRACE_S`, SIGKILL what is left, and report both.

    One pass over the set rather than per-process: the grace is shared, so ten orphans die in three
    seconds instead of thirty. A process that is already gone when the signal is sent is not a
    failure -- the reaper's own list is a snapshot and something else may have cleaned up.
    """
    for row in rows:
        try:
            os.kill(row.pid, signal.SIGTERM)
        except ProcessLookupError:
            continue
        except PermissionError:
            continue
    deadline = time.monotonic() + TERM_GRACE_S
    left = [row for row in rows if alive(row.pid)]
    while left and time.monotonic() < deadline:
        time.sleep(0.1)
        left = [row for row in left if alive(row.pid)]
    for row in left:
        try:
            os.kill(row.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            continue
    stop = time.monotonic() + GONE_WAIT_S
    while left and time.monotonic() < stop:
        time.sleep(0.1)
        left = [row for row in left if alive(row.pid)]
    return [row for row in rows if row not in left], left


# --- the command line -------------------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="reap",
        description="Name the test processes whose lane is gone; kill them only with --execute.",
    )
    p.add_argument("--execute", action="store_true", help="kill what is listed (SIGTERM, then -9)")
    p.add_argument(
        "--quiet-worktrees",
        action="store_true",
        help="also end rule-2 candidates (a checkout quiet for --quiet-min), which is weaker "
        "evidence than a missing parent",
    )
    p.add_argument(
        "--ttl",
        type=float,
        default=ledger.DEFAULT_TTL_MIN,
        metavar="MINUTES",
        help="a claim older than this is not live (default: the ledger's own TTL)",
    )
    p.add_argument(
        "--quiet-min",
        type=float,
        default=QUIET_COMMIT_MIN,
        metavar="MINUTES",
        help="rule 2: a checkout with no commit for this long is a lane that stopped",
    )
    p.add_argument("--json", action="store_true", help="the same facts as data, for a supervisor")
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
    except SystemExit as exit_:  # argparse: --help is 0, a usage error is 2
        return int(exit_.code or 0)
    report = candidates(ttl=args.ttl, quiet_min=args.quiet_min)
    ending = (
        [row for row in report.candidates if row.ppid == 1 or args.quiet_worktrees]
        if args.execute
        else []
    )
    if ending:
        report.killed, report.survived = end(ending)
    else:
        report.killed, report.survived = [], []
    if args.json:
        print(
            json.dumps(
                {
                    "candidates": [row.__dict__ for row in report.candidates],
                    "kept": [{"pid": row.pid, "why": why} for row, why in report.kept],
                    "killed": [row.pid for row in report.killed],
                    "survived": [row.pid for row in report.survived],
                    "mb": report.mb(),
                },
                sort_keys=True,
            )
        )
        return EXIT_CLEAN if not report.candidates or args.execute else EXIT_FOUND
    if not report.candidates:
        print(f"reap: nothing to reap ({len(report.kept)} process(es) under a live claim, kept)")
        return EXIT_CLEAN
    print(
        f"reap: {len(report.candidates)} candidate(s), "
        f"{report.mb(report.candidates)} MB, oldest {max(row.age() for row in report.candidates)}"
    )
    for row in report.candidates:
        print(row.line())
    for row, why in report.kept:
        print(f"  kept  pid {row.pid:<7} {why}")
    if not args.execute:
        print(
            f"reap: nothing killed — {len(report.candidates)} candidate(s) listed. "
            "Pass --execute (or `make reap ARGS=--execute`) to end them."
        )
        return EXIT_FOUND
    # The receipt is printed LAST on purpose: `make ops` puts a step's final stdout line on its
    # page, and `spared` rows after it would replace the one number this command exists to produce.
    left = [row for row in report.candidates if row not in report.killed]
    for row in left:
        print(f"  spared pid {row.pid:<7} rule 2 only — pass --quiet-worktrees to end it")
    print(f"reaped {len(report.killed)} process(es), {report.mb()} MB")
    if report.survived:
        print(
            f"reap: {len(report.survived)} survived SIGKILL: "
            f"{', '.join(str(row.pid) for row in report.survived)}",
            file=sys.stderr,
        )
        return EXIT_FOUND
    return EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())
