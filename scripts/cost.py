"""What will this command cost me, before I start it?

Two records already exist and nothing joined them to the command a lane is about to
type: `.cache/tdt-visibility/memory.jsonl` holds per-file peak MB and sequential seconds
(`scripts/mem_profile.py` writes it, one file per process under `scripts/memguard.sh`), and the
visibility lake holds per-file durations per run. This tool resolves a pytest command to
its files, looks both up, and states how much of the answer is unknown:

    make cost CMD="pytest backend/tests/test_feed_compose.py"
    make cost CMD='pytest backend/tests -m "not slow"'
    make cost CMD="pytest backend/tests/test_x.py" ARGS='--cap 2000'   # will it be killed?
    make cost CMD="pytest backend/tests/test_x.py" ARGS=--record   # measure it, then answer

## What it prints, and what it refuses

Per file: peak MB, the memory lake's sequential seconds, the lake's duration, the number
of tests the duration came from, the age of the row, and its state. Then what the selection
demands of one process -- a floor and a calibrated ceiling, because a sum is **not** a peak --
and a confidence block naming every file it could not price. An unknown file prints
`UNKNOWN` and `?` -- never 0 MB or 0 s. That is the whole point: a lane that reads 0 for an
unmeasured file believes it and starts a 10 GB run.

## The memory question: will this be killed?

A lane asking "can I run this?" asks two things, and the clock is the cheap half. The peak is
the half that kills, so beside the clock:

    peak: 1795 MB (measured 2026-12-14T06:19:22Z) -- one file, one process
    cap: would be killed at 1500 MB (a single recorded file alone peaks 1795 MB)

The peak is a recorded measurement from the memory lake and says when it was taken; a file with
no row prints `? (unmeasured)`, never 0. `--cap MB` is the number you were about to hand the
guard, and answers **fits** / **would be killed** / **may be killed** (the band the records
cannot settle) / **unknown** (any file in the selection has no peak). No cap is not a refusal:
the line names the flag and the run proceeds. `scripts/peak.py` owns that arithmetic -- the
floor, the calibrated `sum - (n-1) x interpreter` ceiling, the `-n W` division and the words.

Exit: **0** every file fully known · **1** an estimate was produced but some files are
unknown or duration-only (each one named) · **2** nothing is known about any file, or the
command could not be resolved. The tool measured nothing in the 2 case, so it cannot
answer -- and saying so is the answer.

## What it cannot do, and says

- **Price a make target.** `make explain ARGS=<gate>` owns a gate's cost and its exit
  contract; a second path here would drift from `scripts/explain_gates.py`. A non-pytest
  command exits 2 and points there.
- **Resolve `-k`.** It selects tests inside files, and that needs collection, which pays
  the very memory this tool prices. The file set is priced whole and labelled an upper
  bound. `-m` is the same: no source we own records per-test markers, so the deselect
  cannot be subtracted.
- **Join the two clocks.** `mem s` is sequential and guard-timed; `lake s` is contended
  parallel wall clock. Both are printed; there is no single number, and none is invented.
- **Remember the row's machine load.** The guard's receipt carries none, so a row is wall
  clock under whatever ran beside it, and that load cannot be recovered afterwards. `time:`
  prints the load of **this** reading beside the seconds -- 0.40 s at load average 7 and 11 s
  at load average 33 for the same command -- and says `not quotable` when the load is above
  the core count. The row's age and commit are what a reader has instead.

`--record` hands the resolved files to `scripts/mem_profile.py` -- one implementation of
"measure one file under the guard and append a row", called, not forked. Its rows are
per-file and sequential, without the caller's `-n`/`-k`, and it says so.

Committed rows in `scripts/memory_baseline.jsonl` seed the memory history so a fresh
worktree can price the recorded heavy tests; a newer row in `memory.jsonl` wins.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import mem_profile as mp  # pyrefly: ignore[missing-import] - scripts/ is not on pyrefly's search path
import peak as pk  # pyrefly: ignore[missing-import] - the memory half of this answer

REPO = Path(__file__).resolve().parents[1]
MEMORY = REPO / ".cache" / "tdt-visibility" / "memory.jsonl"
BASELINE = REPO / "scripts" / "memory_baseline.jsonl"
LAKE = REPO / ".cache" / "tdt-visibility" / "visibility.duckdb"


# The two record shapes this tool joins. Both keep their samples: "newest, out of n" is a
# different claim from "newest", and the age is what stops a week-old peak being today's price.
@dataclass(frozen=True)
class Mem:
    """The newest memory-lake row for one file, and how many rows this file has."""

    peak_mb: int
    seconds: float
    exit: int
    commit: str
    ts: str
    samples: int


@dataclass(frozen=True)
class Lake:
    """One file's duration in the newest lake run that carried it, and how many did."""

    ms: float
    tests: int
    started: str
    runs: int


@dataclass(frozen=True)
class Price:
    """What one file is known to cost, and in which units."""

    file: str
    mem: Mem | None
    lake: Lake | None
    absent: bool = False  # named by the caller, no such file: still not 0

    @property
    def state(self) -> str:
        if self.mem is not None:
            return "known"
        return "partial" if self.lake is not None else "unknown"


@dataclass(frozen=True)
class Load:
    """The machine's load average, and the cores it has to be read against."""

    one: float
    five: float
    fifteen: float
    cores: int


def machine_load() -> Load | None:
    """The 1/5/15 minute load and the core count, or None where the platform has no answer.

    A wall clock is a measurement of the machine as much as of the file: one lane measured
    0.40 s at load average 7 and 11 s at load average 33 for the same command. Printing the
    load beside the seconds is what makes the number comparable with anybody else's.
    """
    try:
        one, five, fifteen = os.getloadavg()
    except (AttributeError, OSError):  # pragma: no cover - not POSIX
        return None
    return Load(one, five, fifteen, os.cpu_count() or 0)


@dataclass(frozen=True)
class Selection:
    """A command resolved to files, with what could not be resolved said out loud."""

    files: list[str]
    missing: list[str]
    caveats: list[str]
    extras: list[str]
    reason: str = ""


# --- the command a lane is about to type ------------------------------------------------

_PYTHON = re.compile(r"^python(\d+(\.\d+)?)?$")
_RUNNERS = ("pytest", "py.test")

# Flags whose next word is a value: `-k test_config` must not be read as a path, and
# `-p no:randomly` must not be read as a file. Values here are consumed, not interpreted.
_VALUE_FLAGS = frozenset(
    {
        "-k",
        "-m",
        "-p",
        "-n",
        "-c",
        "-o",
        "-W",
        "--deselect",
        "--rootdir",
        "--basetemp",
        "--durations",
        "--timeout",
        "--maxfail",
        "--import-mode",
        "--log-level",
        "--dist",
    }
)
# The flags that narrow a selection inside the files: priced whole, labelled an upper bound.
_SUBSET = {"-k": "a name pattern", "-m": "a marker filter", "--deselect": "a deselect"}
# Flags that change the shape of the run, so the rows (one process each) are not its shape.
_SHAPE = {"-n": "xdist", "-n0": "xdist", "--numprocesses": "xdist", "--dist": "xdist"}


def testpaths(root: Path = REPO) -> list[str]:
    """pytest's own default selection, so `cost.py pytest` prices what pytest would run."""
    try:
        data = tomllib.loads((root / "pyproject.toml").read_text())
    except (OSError, ValueError):
        return []
    found = data.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("testpaths", [])
    return [str(name) for name in found]


def _after_runner(words: list[str]) -> int | None:
    """Where pytest's own arguments start, or None when this is not a pytest command."""
    index = 0
    if words[:2] == ["uv", "run"]:
        index = 2
        while index < len(words) and words[index].startswith("-"):  # `uv run --with x`
            index += 1
    if index < len(words) and _PYTHON.match(words[index]):
        index += 1
        if index < len(words) and words[index] == "-m":
            index += 1
    if index < len(words) and words[index] in _RUNNERS:
        return index + 1
    return None


def _why_not(words: list[str]) -> str:
    """One sentence naming what this tool is not, and where the reader should go instead."""
    if not words:
        return "no command: pass the one a lane is about to type, after `--`"
    head = words[0]
    if head == "make":
        return (
            "a make target is a gate, and `make explain ARGS=<gate>` states a gate's cost and "
            "exit contract; cost prices a pytest selection, and a second path would drift"
        )
    if head in ("npm", "npx", "pnpm", "yarn", "node"):
        return (
            "a JavaScript selection: the memory lake has no JS rows (checked 14 Dec), so every "
            "file would be unknown; `observe report slow` prices vitest tests"
        )
    return f"`{head}` is not a pytest command: cost prices a pytest selection"


def clarify(command: list[str], root: Path = REPO) -> Selection:
    """Resolve `command` to files, naming everything that could not be resolved.

    A spec that matches no file is `missing`, never dropped: `mem_profile.resolve` drops it
    silently, and an estimate that quietly narrowed the command is the same lie as 0 MB.
    """
    words = [word for word in command if word]
    start = _after_runner(words)
    if start is None:
        return Selection([], [], [], [], _why_not(words))

    specs: list[str] = []
    caveats: list[str] = []
    extras: list[str] = []
    index = start
    while index < len(words):
        word = words[index]
        flag, joined, value = word.partition("=")
        if flag in _VALUE_FLAGS:
            if not joined:
                index += 1
                value = words[index] if index < len(words) else ""
            index += 1
            extras += [flag, value]
            if flag in _SUBSET:
                caveats.append(
                    f"`{flag} {value}` selects tests inside these files ({_SUBSET[flag]}) and "
                    "cannot be resolved without collecting, which costs what this tool prices: "
                    "each price is the whole file -- an upper bound"
                )
            elif flag in _SHAPE:
                caveats.append(
                    f"`{flag} {value}` runs files in parallel: each row is one process alone, so "
                    "the peak is an interval, and the second column is a sequential clock"
                )
            continue
        if word.startswith("-"):
            index += 1
            continue
        specs.append(word)
        index += 1

    wanted: list[str] = []
    missing: list[str] = []
    for spec in specs:
        path = spec.split("::")[0]
        if "::" in spec:
            caveats.append(
                f"`{spec}` runs one node of its file: the price is the whole file -- an upper bound"
            )
        # A glob is expanded below and a glob matching nothing is reported by `resolve` as
        # "nothing matched"; a literal path that is not there is `missing` and named.
        is_glob = any(char in path for char in "*?[")
        exists = (root / path).exists() or Path(path).exists()
        if is_glob or exists:
            wanted.append(path)
        else:
            missing.append(path)

    if not wanted and not missing:  # no path at all: pytest would run its own testpaths
        defaults = testpaths(root)
        if not defaults:
            return Selection(
                [], [], caveats, extras, "no path given and no `testpaths` to fall back on"
            )
        caveats.append(f"no path given: pytest's own `testpaths` ({', '.join(defaults)})")
        wanted = defaults

    files, unmatched = mp.resolve(wanted, [], cwd=root) if wanted else ([], [])
    for missed in unmatched:
        print(f"cost: nothing matched {missed!r}; named as missing, not dropped", file=sys.stderr)
    if not files and not missing:
        asked = " ".join(wanted or specs)
        return Selection([], [], caveats, extras, f"nothing matched `{asked}`: nothing measured")
    return Selection(files, missing, caveats, extras, "")


# --- the two records --------------------------------------------------------------------


def memory_history(path: Path, baseline: Path | None = BASELINE) -> dict[str, Mem]:
    """The newest memory row per file, with the sample count and the row it came from.

    `mem_profile.read_lake` answers the narrower "newest only" question; this reuses its
    `Row` so the schema has one home, and adds the count that stops a single sample reading
    like a distribution. Committed baseline rows are read first; a newer local lake row wins.
    """
    rows: dict[str, list[mp.Row]] = {}
    for source in (baseline, path):
        if source is None or not source.is_file():
            continue
        bad = 0
        for line in source.read_text(errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                got = mp.Row(**json.loads(line))
            except (ValueError, TypeError):
                bad += 1
                continue
            rows.setdefault(got.file, []).append(got)
        if bad:
            print(f"cost: skipped {bad} malformed line(s) in {source}", file=sys.stderr)
    out: dict[str, Mem] = {}
    for name, samples in rows.items():
        newest = max(samples, key=lambda row: row.ts)  # ISO-8601: lexical order is chronological
        out[name] = Mem(
            newest.peak_mb, newest.seconds, newest.exit, newest.commit, newest.ts, len(samples)
        )
    return out


_LAKE_SQL = """
select tr.file, r.started_at, sum(tr.total_ms) as ms, count(*) as tests
from test_results tr join runs r using (run_id)
group by tr.file, r.started_at
"""


def lake_history(path: Path) -> tuple[dict[str, Lake], str]:
    """The duration per file in the newest run that carried it, and why the answer is empty.

    Opened read-only and directly. Not `observe sql`: that renders prose and appends a
    `report_usage` row per call, so a tool lanes run repeatedly would pollute the prune
    queue it reports on. Not `tools.test_visibility.lake` either: another lane is moving that
    package tonight, and an import is a landmine for the evening.
    """
    if not path.is_file():
        return {}, f"no lake at {path}: durations are unknown, not zero"
    try:
        import duckdb
    except ImportError:  # pragma: no cover - a missing dependency is not an estimate
        return {}, "duckdb is not importable: durations are unknown, not zero"
    conn = None
    try:
        conn = duckdb.connect(str(path), read_only=True)
        found = conn.execute(_LAKE_SQL).fetchall()
    except Exception as exc:  # a lake mid-ingest must degrade, never guess
        return {}, f"lake unreadable ({exc.__class__.__name__}): durations are unknown, not zero"
    finally:
        if conn is not None:
            conn.close()
    per_file: dict[str, list[Lake]] = {}
    for name, started, ms, tests in found:
        if ms is None:  # the run recorded no duration: no duration is not 0 ms
            continue
        per_file.setdefault(name, []).append(
            Lake(float(ms) / 1000.0, int(tests), str(started or ""), 1)
        )
    out: dict[str, Lake] = {}
    for name, samples in per_file.items():
        newest = max(samples, key=lambda got: got.started)
        out[name] = Lake(newest.ms, newest.tests, newest.started, len(samples))
    return out, ""


def price(files: list[str], history: dict[str, Mem], durations: dict[str, Lake]) -> list[Price]:
    """One row per resolved file, and one per path the caller named that does not exist."""
    return [Price(name, history.get(name), durations.get(name)) for name in files]


# --- what it prints ---------------------------------------------------------------------
# The memory half (what one process must hold, and whether a cap kills it) lives in `peak.py`.


def _age_days(stamp: str, now: datetime) -> str:
    """How old a record is. An unparseable stamp is `?`: an age nobody can read is not 0.

    Both writers are accepted: the memory lake writes `2026-12-14T02:27:08Z` and the lake's
    `started_at` arrives as `2026-12-14 02:27:08` (with microseconds when it has them).
    """
    try:
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return "?"
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return f"{(now - when).total_seconds() / 86400:.1f}"


def _row(cell: Price, now: datetime) -> str:
    """One table line. `?` and `-` are the only things an unknown file may print."""
    peak = seconds = age = lake = tests = "-"
    if cell.mem is not None:
        # A zero peak with a non-zero duration is not "costs nothing": the guard samples RSS every
        # 0.5 s, so a child shorter than one sample reads 0. Printing the bare number would let
        # "unmeasured" look like "free" (blind reviewer, 14 Dec).
        shown = (
            f"{cell.mem.peak_mb}" if cell.mem.peak_mb or cell.mem.seconds < 0.5 else "<0.5 s sample"
        )
        peak, seconds, age = (
            shown,
            f"{cell.mem.seconds:.1f}",
            _age_days(cell.mem.ts, now),
        )
    else:
        peak = "?"
    if cell.lake is not None:
        lake, tests = f"{cell.lake.ms:.1f}", f"{cell.lake.tests}"
        if cell.mem is None:
            age = _age_days(cell.lake.started, now)
    name = cell.file + ("  (no such file)" if cell.absent else "")
    return (
        f"{peak:>8}  {seconds:>5}  {lake:>6}  {tests:>5}  {age:>5}  {name:<44} {cell.state.upper()}"
    )


def load_said(load: Load | None) -> str:
    """The load clause the clock line carries: nothing measured is said, never left blank."""
    if load is None:
        return " (load NOT MEASURED: this platform reports no load average)"
    return f" (load {load.one:.1f} {load.five:.1f} {load.fifteen:.1f} on {load.cores} cores now)"


def render(
    command: list[str],
    selection: Selection,
    prices: list[Price],
    *,
    memory: Path,
    lake_note: str,
    cap: int | None = None,
    now: datetime | None = None,
    load: Load | None = None,
) -> tuple[str, int]:
    """The estimate, and the exit code its evidence supports."""
    now = now or datetime.now(UTC)
    unknown = sum(1 for cell in prices if cell.state == "unknown")
    partial = sum(1 for cell in prices if cell.state == "partial")
    known = [(cell, cell.mem) for cell in prices if cell.mem is not None]
    demand = pk.demand_of(
        [(cell.mem.peak_mb, cell.mem.ts) for cell in prices if cell.mem is not None],
        selection.extras,
        len(prices),
    )

    out = [f"cost of: {' '.join(command)}"]
    out += [f"  note: {caveat}" for caveat in selection.caveats]
    out.append("")
    out.append(f"{'peak MB':>8}  {'mem s':>5}  {'lake s':>6}  {'tests':>5}  {'age d':>5}  file")
    out += [_row(cell, now) for cell in prices]
    out.append("")
    total = len(prices)
    # Floor, so it can never read "100 % unknown" beside a file that is known.
    share = unknown * 100 // total
    out.append(
        f"{total} file(s): {len(known)} known, {partial} partial (duration only), {unknown} "
        f"unknown ({share} % unknown)"
    )

    out += pk.peak_lines(demand, memory)
    out.append(pk.cap_line(demand, cap))
    if known:
        seconds = sum(mem.seconds for _, mem in known)
        left_out = total - len(known)
        out.append(
            f"time: {seconds:.1f} s over {len(known)} known file(s), sequential and guard-timed"
            + (
                f"; {left_out} file(s) are not in that number, so the true total is higher"
                if left_out
                else ""
            )
            + load_said(load)
        )
        if load is not None and load.cores and load.one > load.cores:
            out.append(
                f"load: {load.one:.1f} on {load.cores} cores now is more runnable work than "
                "cores, so a clock read under it is contention, not the work: not quotable "
                "until the load is below the core count"
            )
        commits = sorted({mem.commit for _, mem in known})
        stamps = [mem.ts for _, mem in known]
        out.append(
            f"confidence: memory rows from commit {', '.join(commits)} at "
            f"{_age_days(max(stamps), now)} d old, {len(known)} row(s), sample size "
            f"{sum(mem.samples for _, mem in known)}; this tree is {mp.git_commit(REPO)}"
        )
    elif not demand.measured and not partial:
        out.append(
            "nothing known: no memory row and no lake duration for any file above "
            f"(the memory lake is {memory})"
        )
    if lake_note:
        out.append(f"durations: {lake_note}")
    out.append(
        "confidence: `mem s` is a sequential guard-timed clock and `lake s` is contended "
        "parallel wall clock -- two measurements of the same file, never averaged, and there "
        "is no single number to average them into"
    )
    out.append(
        "confidence: the guard's receipt records no machine load, so a row is wall clock under "
        "whatever ran beside it -- the load above is this reading's, not that run's; the row's "
        "age and commit are what a reader has instead"
    )
    if unknown or partial:
        named = [cell.file for cell in prices if cell.state != "known"]
        # Ten, then a count: a whole-directory selection is 500+ unknown files, and a wall of
        # names repeats rows the reader already has above.
        shown = ", ".join(named[:10]) + (
            f", ... and {len(named) - 10} more (a row above each)" if len(named) > 10 else ""
        )
        out.append(f"not known (never 0): {shown}")
        out.append(
            "teach: make cost CMD='{}' ARGS=--record   # one file per process under "
            "scripts/memguard.sh, then this answer again".format(" ".join(command))
        )

    if not prices:
        return "\n".join(out), 2
    if not known and not partial:
        out.append("exit 2: the tool measured nothing, so it cannot price this")
        return "\n".join(out), 2
    if unknown or partial:
        out.append(f"exit 1: {unknown + partial} file(s) not fully known, each named above")
        return "\n".join(out), 1
    out.append("exit 0: every file is known")
    return "\n".join(out), 0


# --- the tool ---------------------------------------------------------------------------


def record_argv(files: list[str], *, cap_mb: int, cap_s: int, extras: list[str]) -> list[str]:
    """The profiler's argv: one file per process, the caller's selection narrowed as given."""
    argv = [*files, "--cap-mb", str(cap_mb), "--cap-s", str(cap_s)]
    for extra in extras:
        argv += ["--extra", extra]
    return argv


def estimate(
    command: list[str],
    *,
    memory: Path = MEMORY,
    baseline: Path | None = BASELINE,
    lake: Path = LAKE,
    root: Path = REPO,
    cap: int | None = None,
) -> tuple[str, int, str]:
    """(what to print, exit code, why it refused) -- the whole answer, side-effect free."""
    selection = clarify(command, root)
    if selection.reason:
        return "", 2, f"cost: {selection.reason}"
    if not selection.files and not selection.missing:
        return "", 2, f"cost: nothing resolved from `{' '.join(command)}`: nothing measured"
    history = memory_history(memory, baseline)
    durations, lake_note = lake_history(lake)
    prices = price(selection.files, history, durations)
    prices += [Price(name, None, None, absent=True) for name in selection.missing]
    text, code = render(
        command,
        selection,
        prices,
        memory=memory,
        lake_note=lake_note,
        cap=cap,
        load=machine_load(),
    )
    if not memory.is_file():
        text = (
            f"{text}\nlocal memory lake: no file at {memory}; committed baseline rows above "
            "still price what they recorded (`scripts/mem_profile.py --globs '<globs>'` "
            "fills the local lake under scripts/memguard.sh)"
        )
    return text, code, ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cost.py",
        description=__doc__.splitlines()[0],
        epilog="exit 0 all known, 1 some unknown, 2 nothing known",
    )
    parser.add_argument("--memory", type=Path, default=MEMORY, help="the memory lake")
    parser.add_argument(
        "--baseline", type=Path, default=BASELINE, help="committed per-file peak baseline"
    )
    parser.add_argument("--lake", type=Path, default=LAKE, help="the visibility lake")
    parser.add_argument("--record", action="store_true", help="measure the files, then answer")
    parser.add_argument(
        "--cap",
        type=int,
        default=None,
        metavar="MB",
        help=(
            "the RSS cap you will run under: answers fits / would be killed. Also the per-file "
            "cap for --record (3072 when absent). No cap given, no verdict -- and no gate either "
            "way"
        ),
    )
    parser.add_argument("--cap-s", type=int, default=240, help="per-file timeout for --record")
    parser.add_argument("command", nargs="*", help="the command to price, after `--` (pytest only)")
    args = parser.parse_args(argv)
    record_cap = args.cap if args.cap is not None else 3072

    if args.record:
        selection = clarify(args.command)
        if selection.reason or not selection.files:
            print(
                f"cost: nothing to record: {selection.reason or 'no file resolved'}",
                file=sys.stderr,
            )
            return 2
        print(
            "recording per file, one process each, under scripts/memguard.sh -- without your own "
            "`-n`/`-k`: these rows are per-file prices, not that command's price",
            file=sys.stderr,
        )
        code = mp.main(
            record_argv(
                selection.files, cap_mb=record_cap, cap_s=args.cap_s, extras=selection.extras
            )
        )
        if code:
            print(
                f"cost: the profiler exited {code}; the estimate below says what is still unknown",
                file=sys.stderr,
            )

    text, code, reason = estimate(
        args.command, memory=args.memory, baseline=args.baseline, lake=args.lake, cap=args.cap
    )
    if reason:
        print(reason, file=sys.stderr)
        return code
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
