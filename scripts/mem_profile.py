"""What will this selection cost, in memory, per file -- and what did it cost last time?

Duration has a lake, a ranking and a selector. Memory had two numbers nobody could see:
779 s and 10,047 MB, discovered by being killed. This script makes the second number
visible at the only resolution that can be acted on -- one test file -- and remembers it:

    uv run python scripts/mem_profile.py backend/tests/test_feed_compose.py   # measure one
    uv run python scripts/mem_profile.py --report --limit 10                  # what the lake knows
    sh ../scripts/memguard.sh 3072 330 uv run python scripts/mem_profile.py \
        --globs "backend/tests/test_*_db.py"            # before you pay for it

One file per child process, sequential, each child wrapped by `scripts/memguard.sh` with
`MEMGUARD_RECEIPT` set, so the peak is the guard's own measurement rather than a second
opinion about it. Rows land in `.cache/tdt-visibility/memory.jsonl`; re-profiling a file
appends a newer row and the newest wins.

`--shard N/M` splits a whole suite so "which file owns the 10 GB" is answerable in
commands short enough to run (the reason the flag exists at all).

Exit: 0 every file measured, 1 a file was killed by the guard (a finding, still
measured), 2 at least one file produced no receipt. That last one is the point: a file
that was not measured must never be indistinguishable from a cheap one.

## What the number is, and what it is not

Read these before quoting a peak. A memory number that flatters itself is worse than none.

- **It is the largest single process, not the tree.** memguard samples RSS every 0.5 s and
  keeps the biggest, so four xdist workers at 500 MB each read as 500 MB, never 2000 MB.
  The 10 GB kill was one process hitting the cap, which is why this number can explain it;
  the *sum* of per-file peaks is an upper bound on a parallel run, never its peak --
  files here run one at a time with no shared baseline, and every file pays its own
  interpreter, engine and fixture setup (the bound is calibrated below).
- **Shared pages are counted twice and compressed memory not at all.** RSS counts pages
  shared copy-on-write with a parent, and macOS compressed memory is not RSS. The number
  is a ceiling on resident bytes the process claims, not on physical memory saved.
- **A fork shorter than 0.5 s is invisible.** A child that allocates 2 GB and exits inside
  one sampling interval is not in the peak. Peaks are a property of what stayed resident.
- **It runs no `-n`.** This profiler deliberately does not reproduce the 10 GB parallel
  figure; it explains it. A file's own peak here is what that file costs alone.
- **Rows compose into a bound, and the bound is measured.** A process holding n files peaks
  between its largest row and `sum(rows) - (n-1) x baseline`, the baseline being one
  interpreter plus the app import (~230-240 MB here). Measured 14 Dec: five curated files
  2953 MB against a bound of 3067, four mixed files 241 MB against 281. A file that
  materialises a shared fixture (the private corpus) costs its full row in every process;
  a file that only imports the app costs almost nothing on top. So open the largest row
  first, and never quote the sum as a peak.
- **A non-zero exit is still a measurement.** A red file keeps its row, with its peak and
  its exit, because a failing file can be the expensive one. Only a missing receipt is
  reported as unmeasured, and never as zero.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

GUARD = REPO / "scripts" / "memguard.sh"
GIT = shutil.which("git") or "git"  # full path: a partial name is what S607 is about
LAKE = REPO / ".cache" / "tdt-visibility" / "memory.jsonl"
LOG_DIR = REPO / ".cache" / "tdt-visibility" / "memory-logs"


class NoReceipt(ValueError):
    """No guard verdict in the receipt: the run was not measured, so there is no number."""


@dataclass(frozen=True)
class Receipt:
    """One memguard verdict line, as the guard wrote it."""

    peak_mb: int
    seconds: int
    exit: int
    kind: str  # ok | failed | killed-memory | killed-timeout
    command: str


# The five shapes `scripts/memguard.sh` writes. A kill names itself ("KILLED FOR MEMORY")
# because the exit code alone does not: 137 is memory here, and anything else there.
_VERDICT = re.compile(r"^MEMGUARD: (ok|child failed|KILLED FOR MEMORY|KILLED FOR TIMEOUT)\b")
_KINDS = {
    "ok": "ok",
    "child failed": "failed",
    "KILLED FOR MEMORY": "killed-memory",
    "KILLED FOR TIMEOUT": "killed-timeout",
}
_PEAK = re.compile(r"peak (\d+) MB")
_SECONDS = re.compile(r"(?:, |after )(\d+)s\b")
_EXIT = re.compile(r"(?:^|[,;] )exit (\d+)")
_COMMAND = re.compile(r"; command: (.*)$")


def parse_receipt(text: str) -> Receipt:
    """The last verdict line in `text`, or `NoReceipt` -- never a zero.

    Last, not first: a receipt is appended to, and a retried file's cheap first attempt
    must not outlive its expensive second one. Never a zero: a caller that reads 0 MB for
    an unmeasured file will believe it, and act on it.
    """
    verdicts = [line for line in text.splitlines() if _VERDICT.match(line)]
    if not verdicts:
        raise NoReceipt(f"no MEMGUARD verdict in {len(text)} bytes of receipt: {text[:200]!r}")
    line = verdicts[-1]
    peak = _PEAK.search(line)
    seconds = _SECONDS.search(line)
    code = _EXIT.search(line)
    if not (peak and seconds and code):  # a guard that says less than it measured
        raise NoReceipt(f"verdict line without peak/seconds/exit: {line!r}")
    command = _COMMAND.search(line)
    return Receipt(
        peak_mb=int(peak.group(1)),
        seconds=int(seconds.group(1)),
        exit=int(code.group(1)),
        kind=_KINDS[_VERDICT.match(line).group(1)],  # type: ignore[union-attr]
        command=command.group(1) if command else "",
    )


def load_receipt(path: Path) -> Receipt:
    """Parse one receipt file. A missing or empty one is `NoReceipt`, not 0 MB."""
    if not path.is_file():
        raise NoReceipt(f"no receipt at {path}: the guard did not run, or wrote elsewhere")
    return parse_receipt(path.read_text(errors="replace"))


@dataclass(frozen=True)
class Row:
    """One measured file, as it goes to the lake and to the table."""

    file: str
    peak_mb: int
    seconds: float
    exit: int
    commit: str
    ts: str


def append_lake(path: Path, row: Row) -> None:
    """Append one row. Appending, not rewriting: another lane profiled at the same time
    must not lose its row, and the reader resolves the duplicate by taking the newest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(asdict(row), sort_keys=True) + "\n")


def read_lake(path: Path) -> dict[str, Row]:
    """The newest row per file. A malformed line is skipped out loud, never guessed at."""
    rows: dict[str, Row] = {}
    if not path.is_file():
        return rows
    bad = 0
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            row = Row(**json.loads(line))
        except (ValueError, TypeError):
            bad += 1
            continue
        rows[row.file] = row
    if bad:
        print(f"memory lake: skipped {bad} malformed line(s) in {path}", file=sys.stderr)
    return rows


def shard(files: list[str], index: int, count: int) -> list[str]:
    """Shard `index` (1-based) of `count`, round-robin, so every file lands exactly once.

    Round-robin rather than contiguous: files are sorted by name, which says nothing about
    cost, and a contiguous split would hand one shard every `test_*_db.py` in a run.
    """
    if not 1 <= index <= count:
        raise ValueError(f"shard {index}/{count}: index must be between 1 and {count}")
    return [f for i, f in enumerate(files) if i % count == index - 1]


def _slug(path: str) -> str:
    """A log name a human can map back to a file. Keeps the tail, where the name lives."""
    flat = re.sub(r"[^A-Za-z0-9]+", "_", path).strip("_")
    return flat[-120:]


def git_commit(cwd: Path) -> str:
    """The commit the number belongs to: a peak is only comparable within one tree."""
    try:
        done = proc.run((GIT, "-C", str(cwd), "rev-parse", "--short", "HEAD"), timeout=30)
    except OSError:
        return "unknown"
    if done.code != 0:
        return "unknown"
    return done.stdout.strip() or "unknown"


def profile_file(
    path: str,
    *,
    guard: Path = GUARD,
    cap_mb: int,
    cap_s: int,
    extra: tuple[str, ...] = (),
    log_dir: Path = LOG_DIR,
    cwd: Path = REPO,
) -> tuple[Row, Receipt]:
    """Run one file under the guard, and return its row and the receipt it came from.

    One file, one process, no `-n`: two files in flight cannot be told apart in one peak,
    which is the whole reason this exists. Raises `NoReceipt` when the run left no verdict.
    """
    log_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = log_dir / f"{_slug(path)}.receipt"
    log_path = log_dir / f"{_slug(path)}.log"
    receipt_path.unlink(missing_ok=True)
    env = {**os.environ, "MEMGUARD_RECEIPT": str(receipt_path), "MEMGUARD_QUIET": "1"}
    cmd = [
        str(guard),
        str(cap_mb),
        str(cap_s),
        "uv",
        "run",
        "pytest",
        path,
        "-q",
        "-p",
        "no:randomly",
        *extra,
    ]
    started = time.monotonic()
    proc.run(cmd, cwd=cwd, env=env, to_log=log_path)
    # Wall clock here, not the receipt's: the guard's clock is whole seconds, so every fast
    # file would read 0 s. This is the cost of running the file, guard startup included.
    seconds = round(time.monotonic() - started, 1)
    try:
        got = load_receipt(receipt_path)
    except NoReceipt as exc:  # the log is the only evidence left, so name it
        raise NoReceipt(f"{exc} (child log: {log_path})") from exc
    row = Row(
        file=path,
        peak_mb=got.peak_mb,
        seconds=seconds,
        exit=got.exit,
        commit=git_commit(cwd),
        ts=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    return row, got


def render_report(rows: list[Row]) -> str:
    """Ranked by peak, heaviest first, with the sentence that stops the sum being quoted."""
    if not rows:
        return (
            "no rows: nothing measured yet"
            " (`scripts/mem_profile.py --globs <glob>` measures one file at a time)"
        )
    ranked = sorted(rows, key=lambda r: (-r.peak_mb, r.file))
    width = max(len(r.file) for r in ranked)
    # The date is part of the row, not decoration: a peak from last week is not today's price,
    # and a killed run leaves the older row standing (an outer guard killed this tool's parent).
    out = [f"{'peak MB':>8}  {'s':>5}  {'exit':>4}  {'file':<{width}}  {'commit':<8}  measured"]
    for row in ranked:
        out.append(
            f"{row.peak_mb:>8}  {row.seconds:>5.0f}  {row.exit:>4}"
            f"  {row.file:<{width}}  {row.commit:<8}  {row.ts[:10]}"
        )
    total = sum(r.peak_mb for r in ranked)
    killed = sum(1 for r in ranked if r.exit in (124, 137))
    red = sum(1 for r in ranked if r.exit not in (0, 124, 137))
    out.append(
        f"{len(ranked)} file(s), {red} red, {killed} killed; sum {total} MB -- not a peak:"
        " files ran one at a time, and each number is the largest single process, not the"
        " tree (see --limits)"
    )
    return "\n".join(out)


# One interpreter plus the app import: the cheapest end of the 230-240 MB measured 14 Dec (see
# LIMITS below). Subtracting the cheapest end from a sum leaves the highest bound, which is the
# safe direction for a number a lane uses to choose a cap.
#
# One owner for the figure: `cost.py` reads it to bound an n-file process, so the arithmetic a
# lane is shown and the arithmetic `--limits` explains cannot drift apart.
BASELINE_MB = 230


LIMITS = f"""\
Limits of every number above. Quote one without these and it flatters itself.
- Largest single process, not the tree: four workers at 500 MB read as 500 MB, never 2000.
  So the sum of these rows is neither the peak of a parallel run nor its lower bound.
- One file at a time: no shared baseline, so each row pays its own interpreter, engine and
  fixture setup. A file's peak alone is what that file costs alone.
- RSS counts pages shared copy-on-write with a parent, and ignores compressed memory: a
  ceiling on resident bytes claimed, not on physical memory saved.
- Forks shorter than the guard's 0.5 s sample are invisible; only what stayed resident
  shows up.
- No `-n` here: this explains the parallel figure, it does not reproduce it.
- Rows compose into a bound: an n-file process peaks between its largest row and
  sum(rows) - (n-1) x baseline ({BASELINE_MB}-240 MB: one interpreter + the app import). Measured
  14 Dec: five curated files 2953 MB (bound 3067); four mixed files 241 MB (bound 281)."""


def resolve(specs: list[str], globs: list[str], cwd: Path = REPO) -> tuple[list[str], list[str]]:
    """Expand paths, directories (their `test_*.py`) and globs into file names.

    Returns `(files, unmatched)`. A spec matching nothing is **returned, not dropped**: a caller
    that silently loses a path produces an estimate for a narrower command than the one asked about,
    which is the same lie class as `0 MB` (found by the cost lane, 13 Dec).

    A directory expands by name, not by collection: `pytest --collect-only` costs the very
    memory this tool is about to measure, and pytest only collects `test_*.py` anyway.
    """
    found: list[str] = []
    unmatched: list[str] = []
    for spec in specs:
        path = Path(spec)
        if path.is_dir():
            found += [str(p) for p in sorted(path.rglob("test_*.py"))]
        elif path.is_file():
            found.append(spec)
        else:
            matched = sorted(str(p) for p in Path(cwd).glob(spec))
            found += matched
            if not matched:
                unmatched.append(spec)
    for pattern in globs:
        matched = sorted(str(p) for p in Path(cwd).glob(pattern))
        found += matched
        if not matched:
            unmatched.append(pattern)
    unique = sorted(dict.fromkeys(found))
    out = []
    for name in unique:
        for candidate in (Path(name), Path(name).resolve()):
            try:  # repo-relative keys, so a row outlives the worktree it was measured in
                out.append(str(candidate.relative_to(REPO)))
                break
            except ValueError:
                continue
        else:  # outside the repository: keep it verbatim
            out.append(name)
    return out, unmatched


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", help="test files, directories or globs to profile")
    parser.add_argument(
        "--globs",
        action="append",
        default=[],
        metavar="PATTERN",
        help="a glob to expand (repeatable); one file per child process",
    )
    parser.add_argument("--shard", metavar="N/M", help="profile one shard of the selection")
    parser.add_argument(
        "--cap-mb", type=int, default=3072, help="per-file memory cap (default 3072)"
    )
    parser.add_argument("--cap-s", type=int, default=240, help="per-file timeout (default 240)")
    parser.add_argument(
        "--extra",
        action="append",
        default=[],
        metavar="ARG",
        help="one extra pytest argument (repeatable)",
    )
    parser.add_argument("--guard", type=Path, default=GUARD)
    parser.add_argument("--lake", type=Path, default=LAKE)
    parser.add_argument("--log-dir", type=Path, default=LOG_DIR)
    parser.add_argument("--report", action="store_true", help="rank the lake instead of measuring")
    parser.add_argument("--limit", type=int, default=10, help="rows in a lake report (default 10)")
    parser.add_argument("--limits", action="store_true", help="print what the numbers cannot see")
    parser.add_argument("--dry-run", action="store_true", help="print the plan; measure nothing")
    args = parser.parse_args(argv)

    files, unmatched = resolve(args.paths, args.globs)
    for missed in unmatched:
        print(f"mem_profile: nothing matched {missed!r}, so it is not in the plan", file=sys.stderr)
    if args.shard:
        index, _, count = args.shard.partition("/")
        try:
            files = shard(files, int(index), int(count))
        except ValueError as exc:
            print(f"mem_profile: {exc}", file=sys.stderr)
            return 2

    if (args.paths or args.globs) and not files and not args.report:
        # A typo must not fall through to the lake report: an empty map reads as a cheap one.
        asked = " ".join(args.paths or args.globs)
        print(f"mem_profile: nothing matched {asked}; nothing measured", file=sys.stderr)
        return 2

    if args.report or not files:
        known = read_lake(args.lake)
        rows = sorted(known.values(), key=lambda r: -r.peak_mb)[: args.limit]
        print(render_report(rows))
        print(LIMITS)
        if not known:  # an empty lake, not an empty --limit: the message must not lie
            print(f"\n(empty lake at {args.lake})", file=sys.stderr)
        return 0

    if args.dry_run:
        print(f"{len(files)} file(s), cap {args.cap_mb} MB / {args.cap_s}s each:")
        print("\n".join(f"  {name}" for name in files))
        return 0

    measured: list[Row] = []
    unmeasured: list[str] = []
    for name in files:
        try:
            row, got = profile_file(
                name,
                guard=args.guard,
                cap_mb=args.cap_mb,
                cap_s=args.cap_s,
                extra=tuple(args.extra),
                log_dir=args.log_dir,
            )
        except NoReceipt as exc:
            unmeasured.append(name)
            print(f"UNMEASURED {name}: {exc}", file=sys.stderr)
            continue
        measured.append(row)
        append_lake(args.lake, row)
        print(
            f"{row.peak_mb:>7} MB {row.seconds:>6.0f}s exit {row.exit:<3} {name}"
            + ("" if got.kind != "killed-memory" else "  <- exceeded cap")
        )

    print()
    print(render_report(measured))
    if args.limits:
        print(LIMITS)
    if unmeasured:
        print(
            f"\n{len(unmeasured)} file(s) unmeasured -- that is not 0 MB, run them again",
            file=sys.stderr,
        )
        return 2
    return 1 if any(r.exit in (124, 137) for r in measured) else 0


if __name__ == "__main__":
    sys.exit(main())
