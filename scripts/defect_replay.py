"""How many shipped defects would this suite have caught? Replay a fix backwards and find out.

Coverage says which lines ran, mutation says which mutants the tests notice. Neither answers the
question a reader cares about: *if last year's bugs came back tomorrow, would we notice?* Git
history is a labelled dataset for exactly that — a `fix:` commit that also added a test is a defect
the suite did **not** catch, and the test it added is proof the fix was real.

So this tool mines those commits, applies **only the test side** of the fix to a throwaway worktree
at the fix's parent, and runs exactly the tests the fix added:

    RED    (caught)  the test fails without the fix: the suite would have caught this defect.
    GREEN  (missed)  the test passes without the fix: the suite would not have noticed it.
    ERROR            cannot replay here: collection error, missing node id, skip, hang, memory cap.

The classification is the whole product, so the rules are strict. Green must mean *the test ran and
passed on the parent tree* — a skip or a collection error is an error, never a green, because both
would let a stranger read a hole as a pass. Red must name a failing test, never a fixture error.

Nothing here touches the shared tree: every worktree is detached, in `/tmp`, and removed in a
`finally`. Each replay runs under `scripts/memguard.sh`, so a hang or a memory runaway names itself
(exit 124 / 137 plus a receipt line) instead of dying silently.

    python scripts/defect_replay.py                    # mine, then replay 12 across the history
    python scripts/defect_replay.py --sample 0          # the dataset only: what would be replayed
    python scripts/defect_replay.py --sample 12 --control   # replay 12 spread over the history
    python scripts/defect_replay.py --sha <sha>             # one defect, verbose
    python scripts/defect_replay.py --sample 40 --corpus scripts/defect_corpus.json

Exit codes (the tool's own, never a child's): **0** measured at least one red or green; **2**
measured nothing — no candidate, or every replay an error — and prints why; **2** also for bad
usage (argparse's own number, documented in `harness/README.md` next to the rest).

A defect that needs a database needs `TEST_DATABASE_URL` exported as `backend/AGENTS.md` describes;
without it those tests skip and are reported as `error: skipped`, never as caught or green.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]

# `scripts/` is not on pyrefly's search path (pyproject owns that list); the sibling import
# resolves at run time because this file always executes from `scripts/`, as the tests do too.
# The repo root is put on the path for the same reason: `harness/core` is a package, not a sibling.
sys.path.insert(0, str(ROOT))

from harness.core import ids, proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

from scripts.corpus_guard import blind_problems, preserved  # noqa: E402 - after ROOT

#: History is bounded by the repository, not the calendar: asking for 12 months answers with the
#: whole life of the tree, and the report says so instead of quoting a year it does not have.
SINCE = "12 months ago"
#: A defect is a commit that claims to fix something. `revert` counts: a revert is a shipped defect
#: the maintainers admitted, with the same "did the suite notice" question.
SUBJECTS = r"^(fix|revert)(\(|:|!| )"
TEST_PATH = re.compile(r"(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.py$|\.(test|spec)\.[tj]sx?$")
TEST_DEF = re.compile(r"\+\s*(?:async\s+)?def (test_\w+)")
PREFIX = re.compile(r"^(?:fix|revert)(?:\([^)]*\))?!?:\s*", re.I)
COUNTS = re.compile(r"(\d+) (passed|failed|error|errors|skipped)")
#: pytest answered "4" for a collection error on this version, which is also its usage code, so the
#: text decides and the number is only the fallback. Both spellings are in real output.
COLLECTION = re.compile(
    r"errors? during collection|ERROR collecting|ImportError while importing", re.I
)
DATABASE = re.compile(r"require_database_at_head|could not connect|Connection refused", re.I)

#: The repository's own numbers: 3072 MB per file (the guard's cap, `scripts/memguard.sh`), and
#: `pyproject.toml`. The cap sits *above* that guard on purpose, so a hung test is named by the
#: guard that understands it; this outer cap catches only a run that ignores both.
CAP_MB = 3072
CAP_S = 420

WORD = {"caught": "CAUGHT (RED)", "missed": "MISSED (GREEN)", "error": "ERROR"}
CAUGHT, MISSED, ERROR = "caught", "missed", "error"

Runner = Callable[[Path, tuple[str, ...]], proc.Ran]


class ReplayError(Exception):
    """A replay that could not be set up at all: no worktree, no patch, no history."""


@dataclass(frozen=True)
class Candidate:
    """One `fix:` commit that changed code and a python test: a defect we can replay."""

    sha: str
    date: str
    subject: str
    tests: tuple[str, ...]
    fixed: tuple[str, ...]


@dataclass(frozen=True)
class Mined:
    """The denominator, with the filters that produced it, so the number can be re-derived."""

    commits: int
    excluded_non_python: int
    candidates: tuple[Candidate, ...]


@dataclass(frozen=True)
class Replay:
    """One defect replayed backwards: the verdict, what proves it, and what one use cost."""

    candidate: Candidate
    verdict: str
    detail: str
    nodeids: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()
    exit_code: int = 0
    #: The pytest run alone, and the worktree spawn before it (a count-stable measure sits beside
    #: both in `detail`: node ids selected and failing node ids named).
    seconds: float = 0.0
    spawn_seconds: float = 0.0
    receipt: str = ""
    #: `--control`: the same node id on the fix's own tree. Green is the only answer that lets a
    #: red be attributed to the defect rather than to a broken test.
    control: str = ""

    @property
    def replayable(self) -> bool:
        return self.verdict in (CAUGHT, MISSED)


def is_test(path: str) -> bool:
    """Whether a path is a test. One regex, because two would disagree on `tests/` vs `test_`."""
    return bool(TEST_PATH.search(path))


def _records(root: Path, since: str) -> Iterable[tuple[str, str, str, list[str]]]:
    """`(sha, date, subject, files)` for every fix claim in range, in one `git log` pass."""
    ran = proc.run(
        [
            "git",
            "log",
            f"--since={since}",
            "-i",
            "-E",
            f"--grep={SUBJECTS}",
            "--format=@@%H%x00%ci%x00%s",
            "--name-only",
        ],
        cwd=root,
        timeout=180,
    )
    if ran.code != 0:
        raise ReplayError(f"git log failed in {root}: {ran.output.strip()[:300]}")
    for block in ran.stdout.split("@@")[1:]:
        lines = block.strip("\n").split("\n")
        header = lines[0].split("\x00")
        if len(header) < 3:
            continue
        yield header[0], header[1], header[2], [one for one in lines[1:] if one.strip()]


def mine(root: Path = ROOT, *, since: str = SINCE) -> Mined:
    """The dataset: fix claims that changed both a test and non-test file.

    A fix that touches only tests changed no behaviour a reader sees, and a fix that touches only
    code left no proof of what was wrong. Both are excluded, and the second kind is counted so the
    denominator is honest about what it dropped.
    """
    candidates: list[Candidate] = []
    excluded = 0
    commits = 0
    for sha, date, subject, files in _records(root, since):
        commits += 1
        tests = tuple(one for one in files if is_test(one))
        fixed = tuple(one for one in files if not is_test(one))
        if not tests or not fixed:
            continue
        python = tuple(one for one in tests if one.endswith(".py"))
        if not python:
            excluded += 1
            continue
        candidates.append(Candidate(sha, date, subject, python, fixed))
    return Mined(commits, excluded, tuple(candidates))


def candidate(root: Path, sha: str) -> Candidate:
    """One commit as a candidate, for `--sha` (no mining, no filters to argue about)."""
    ran = proc.run(
        ["git", "show", "--format=%H%x00%ci%x00%s", "--name-only", sha],
        cwd=root,
        timeout=120,
    )
    if ran.code != 0:
        raise ReplayError(f"{sha} does not resolve: {ran.output.strip()[:200]}")
    sha_full, date, subject = ran.stdout.splitlines()[0].split("\x00")
    files = [one for one in ran.stdout.splitlines()[1:] if one.strip()]
    return Candidate(
        sha_full,
        date,
        subject,
        tuple(one for one in files if is_test(one) and one.endswith(".py")),
        tuple(one for one in files if not is_test(one)),
    )


def sample(candidates: Sequence[Candidate], count: int) -> list[Candidate]:
    """`count` candidates spread evenly over the range, oldest first.

    Striding rather than taking the newest `count`: the newest commits are all from one week of one
    lane, and a sample that cannot see September is not a sample of the year.
    """
    if count <= 0 or not candidates:
        return []
    ordered = sorted(candidates, key=lambda one: (one.date, one.sha))
    if count >= len(ordered):
        return ordered
    step = len(ordered) / count
    return [ordered[int(index * step)] for index in range(count)]


def added_test_names(patch: str) -> dict[str, list[str]]:
    """The `test_*` functions a patch adds, per file — the tests that prove the fix was real."""
    names: dict[str, list[str]] = {}
    path = ""
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            path = line[len("+++ b/") :].strip()
            names.setdefault(path, [])
        elif path and line.startswith("+"):
            found = TEST_DEF.match(line)
            if found:
                names[path].append(found.group(1))
    return {one: found for one, found in names.items() if found}


def _nodeid_table(path: str, text: str) -> dict[str, str]:
    """`test_x` -> the node id pytest knows it by, from the test file's own AST.

    From the AST and not from the diff: a method added to an *existing* class never appears as a
    `+class` line, so a diff-only reader builds `file::test_x` and pytest answers "no tests ran" —
    an error that looks like the tool's fault and is really the node id's.
    """
    table: dict[str, str] = {}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return table
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for inner in node.body:
                if isinstance(
                    inner, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and inner.name.startswith("test"):
                    table[inner.name] = f"{path}::{node.name}::{inner.name}"
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "test"
        ):
            table[node.name] = f"{path}::{node.name}"
    return table


def test_side_nodeids(
    root: Path, sha: str, test_paths: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """What to run: the tests the fix added, as node ids; the whole file when it changed one."""
    diff = proc.run(["git", "diff", f"{sha}^", sha, "--", *test_paths], cwd=root, timeout=120)
    if diff.code != 0:
        raise ReplayError(f"git diff {sha[:8]} failed: {diff.output.strip()[:200]}")
    added = added_test_names(diff.stdout)
    selected: dict[str, tuple[str, ...]] = {}
    for path in test_paths:
        shown = proc.run(["git", "show", f"{sha}:{path}"], cwd=root, timeout=60)
        if shown.code != 0:
            continue  # the fix deleted or renamed the file: there is nothing to run
        table = _nodeid_table(path, shown.stdout)
        chosen = tuple(table[name] for name in added.get(path, ()) if name in table)
        # A shared fixture module lives under `tests/` too, and naming it as a target puts a file
        # in the corpus that a reader cannot run. Only a real test module may stand for itself.
        selected[path] = chosen or ((path,) if Path(path).name.startswith("test_") else ())
    return {path: found for path, found in selected.items() if found}


def classify(code: int, output: str, selected: Sequence[str]) -> tuple[str, str, tuple[str, ...]]:
    """`(verdict, detail, failing node ids)` for one run. The rules are the product; read them."""
    counted: Counter[str] = Counter()
    for number, kind in COUNTS.findall(output):
        counted["error" if kind.startswith("error") else kind] += int(number)
    spotted = tuple(ids.spotted_nodeids(output))
    files = {ids.file_of(one) for one in selected}

    if COLLECTION.search(output) or DATABASE.search(output):
        why = "collection" if COLLECTION.search(output) else "database"
        return ERROR, f"{why}: the parent tree cannot import or reach what the test needs", ()
    if code in (proc.TIMEOUT, 124):
        return ERROR, "timeout: killed at the per-replay cap", ()
    if code == 137:
        return ERROR, "memory: killed at the per-replay cap", ()
    if code == 5:
        return ERROR, "nothing-collected: no node id matched the selection", ()
    if code == 0:
        if counted["passed"]:
            return MISSED, "green", ()
        if counted["skipped"]:
            return ERROR, "skipped: the test did not run (needs a database or a fixture)", ()
        return ERROR, "nothing-ran: exit 0 and no passing test", ()
    if code == 1:
        if counted["failed"]:
            named = tuple(one for one in spotted if ids.file_of(one) in files) or spotted
            return CAUGHT, "failed", named
        if counted["error"]:
            return ERROR, "setup: a fixture or teardown error, not a failing assertion", ()
        return ERROR, "unattributed: exit 1 with no failing test named", ()
    if code == 127:
        return ERROR, "not-found: a command in the run is missing from that tree", ()
    return ERROR, f"exit-{code}: the run did not report a verdict", ()


def run_in_worktree(
    worktree: Path, nodeids: Sequence[str], *, cap_mb: int = CAP_MB, cap_s: int = CAP_S
) -> proc.Ran:
    """One pytest under `scripts/memguard.sh`, with the guard's receipt kept beside the output."""
    receipt = worktree.parent / "receipt.log"
    # The guard comes from *this* checkout, never from the replayed tree: a historical tree may have
    # no `scripts/memguard.sh` at all (19 of 20 replays answered exit 127 for exactly that), and a
    # measurement whose instrument changes with the subject is not comparable across subjects.
    guard = Path(__file__).resolve().parent / "memguard.sh"
    env = {
        **os.environ,
        "MEMGUARD_RECEIPT": str(receipt),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    ran = proc.run(
        [
            "sh",
            str(guard),
            str(cap_mb),
            str(cap_s),
            "uv",
            "run",
            "pytest",
            "-q",
            "-rA",
            "-p",
            "no:randomly",
            *nodeids,
        ],
        cwd=worktree,
        env=env,
        timeout=cap_s + 180,
    )
    said = receipt.read_text() if receipt.exists() else ""
    return proc.Ran(ran.code, ran.stdout, ran.stderr + said, ran.argv)


def receipt_of(output: str) -> str:
    """The guard's own line, so a kill can never be mistaken for a verdict."""
    for line in reversed(output.splitlines()):
        if line.startswith("MEMGUARD:"):
            return line.strip()
    return ""


def _worktree(root: Path, rev: str, holder: Path) -> tuple[Path, float]:
    """A detached worktree at `rev` in `/tmp`, plus what spawning it cost.

    `git worktree add`, not `git coworktree add`, and measured rather than assumed (13 Dec): this
    worktree is a measurement tree deleted seconds later, so what it needs is the tracked tree and a
    venv. A coworktree copy of the lane carries 31 GB of ignored corpus and a 475 MB node_modules
    that a python test never reads, and it costs **1.6 s to make and 4.8 s to remove** against
    **0.3 s and 1.3 s** for this one; `uv sync` then takes 0.9 s from the wheel cache. Four replays
    pay for the fifth. Writer lanes keep `git coworktree add` — they live long enough to earn it.
    """
    path = holder / "tree"
    path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    ran = proc.run(["git", "worktree", "add", "--detach", str(path), rev], cwd=root, timeout=300)
    if ran.code != 0:
        raise ReplayError(f"no worktree at {rev[:8]}: {ran.output.strip().splitlines()[-1:]}")
    if (path / "pyproject.toml").exists():
        synced = proc.run(["uv", "sync", "-q"], cwd=path, timeout=600)
        if synced.code != 0:
            raise ReplayError(f"uv sync failed in the worktree: {synced.output.strip()[:200]}")
    return path, time.monotonic() - started


def _apply(tree: Path, patch: str, holder: Path) -> str | None:
    """Apply the test side of the diff to the parent tree. `None` when it applied cleanly."""
    if not patch.strip():
        return "the fix has no test-side diff to apply"
    path = holder / "test-side.patch"
    path.write_text(patch)
    ran = proc.run(["git", "apply", "--whitespace=nowarn", str(path)], cwd=tree, timeout=120)
    return None if ran.code == 0 else ran.output.strip()[:300]


def _cleanup(root: Path, holder: Path) -> None:
    """Every worktree this replay made, gone — including the one a crash left half-registered."""
    for path in sorted(holder.rglob("tree"), reverse=True):
        proc.run(["git", "worktree", "remove", "--force", str(path)], cwd=root, timeout=120)
    shutil.rmtree(holder, ignore_errors=True)
    proc.run(["git", "worktree", "prune"], cwd=root, timeout=120)


def replay(
    one: Candidate,
    *,
    root: Path = ROOT,
    runner: Runner | None = None,
    cap_mb: int = CAP_MB,
    cap_s: int = CAP_S,
    control: bool = False,
) -> Replay:
    """Replay one defect backwards: the parent tree plus the fix's tests, and nothing else."""
    run = runner or (
        lambda tree, nodeids: run_in_worktree(tree, nodeids, cap_mb=cap_mb, cap_s=cap_s)
    )
    try:
        by_file = test_side_nodeids(root, one.sha, one.tests)
    except ReplayError as reason:
        return Replay(one, ERROR, f"unreplayable: {reason}")
    selected = tuple(nodeid for group in by_file.values() for nodeid in group)
    if not selected:
        return Replay(one, ERROR, "unreplayable: the fix touched no test this tool can name")
    patch = proc.run(
        ["git", "diff", f"{one.sha}^", one.sha, "--", *one.tests], cwd=root, timeout=120
    ).stdout

    holder = Path(tempfile.mkdtemp(prefix="defect-replay-"))
    try:
        tree, spawn = _worktree(root, f"{one.sha}^", holder)
        broken = _apply(tree, patch, holder)
        if broken is not None:
            return Replay(one, ERROR, f"apply: {broken}", selected, spawn_seconds=spawn)
        started = time.monotonic()
        ran = run(tree, selected)
        seconds = time.monotonic() - started
        verdict, detail, failed = classify(ran.code, ran.output, selected)
        proof = ""
        if verdict == CAUGHT and control:
            moved = time.monotonic()
            # `reset --hard`, not `checkout -f`: the applied test file is *untracked* in the parent
            # worktree and identical to the fix's, which checkout refuses to overwrite ("would be
            # overwritten by checkout", exit 1) and reset discards without asking. The worktree is
            # detached and thrown away, so nothing else is at risk.
            checked = proc.run(
                ["git", "reset", "--hard", "--quiet", one.sha], cwd=tree, timeout=120
            )
            ran_fix = run(tree, selected) if checked.code == 0 else checked
            spawn += time.monotonic() - moved
            proof = "green" if ran_fix.code == 0 else f"red: exit {ran_fix.code}"
            if proof != "green":
                verdict, detail, failed = (
                    ERROR,
                    f"control-{proof}: it fails on the fix too, so the red is not the defect",
                    (),
                )
        return Replay(
            one,
            verdict,
            detail,
            selected,
            failed,
            ran.code,
            seconds,
            spawn,
            receipt_of(ran.output),
            proof,
        )
    finally:
        _cleanup(root, holder)


def line(one: Replay) -> str:
    """One row per defect: the verdict first, so a wall of rows is scannable by kind."""
    control = f"  control={one.control}" if one.control else ""
    return (
        f"{one.candidate.sha[:8]}  {WORD.get(one.verdict, one.verdict):14} "
        f"{len(one.nodeids)} test(s)  {one.seconds:5.1f}s  {one.detail[:40]:40}{control}  "
        f"{one.candidate.subject[:56]}"
    )


def corpus_entry(one: Replay, blind: Mapping[str, Any] | None = None) -> dict[str, object]:
    """One defect, with the run that proves it, and the command that re-runs that run.

    `blind` is the judgement a replay cannot derive — whether this miss is a hole, a test this
    harness cannot run, or a test that was the defect. It is carried from the corpus being written,
    so a re-measure re-states the runs and never erases why the entry is here.
    """
    sha = one.candidate.sha
    entry: dict[str, object] = {
        "sha": sha,
        "date": one.candidate.date,
        "defect": PREFIX.sub("", one.candidate.subject).strip(),
        "verdict": one.verdict,
        "tests": list(one.nodeids),
        "fixed": list(one.candidate.fixed),
        "evidence": {
            "exit": one.exit_code,
            "failed": list(one.failed),
            "control": one.control,
            "seconds": round(one.seconds, 2),
            "spawn_seconds": round(one.spawn_seconds, 2),
            "receipt": one.receipt,
        },
        "command": f"uv run python scripts/defect_replay.py --sha {sha}"
        + (" --control" if one.control else ""),
    }
    if blind:
        entry["blind"] = blind
    return entry


def corpus_document(
    mined: Mined | None,
    replays: Sequence[Replay],
    *,
    at: str,
    since: str = SINCE,
    blind: Mapping[str, Any] | None = None,
) -> dict[str, object]:
    """The asset: the denominator, the sample's tally, and every replayable defect."""
    tally = Counter(one.verdict for one in replays)
    errors = Counter(one.detail.split(":")[0] for one in replays if one.verdict == ERROR)
    return {
        "measured": {
            "at": at,
            "since": since,
            "commits_mined": None if mined is None else mined.commits,
            "candidates": None if mined is None else len(mined.candidates),
            "excluded_non_python": None if mined is None else mined.excluded_non_python,
        },
        "sample": {
            "replays": len(replays),
            "caught": tally[CAUGHT],
            "missed": tally[MISSED],
            "error": tally[ERROR],
            "errors_by_class": dict(sorted(errors.items())),
            "replay_seconds": round(sum(one.seconds for one in replays), 2),
            "spawn_seconds": round(sum(one.spawn_seconds for one in replays), 2),
        },
        "defects": [
            corpus_entry(one, (blind or {}).get(one.candidate.sha))
            for one in replays
            if one.replayable
        ],
    }


def corpus_problems(corpus: Path, *, root: Path = ROOT) -> list[str]:
    """Why a checked-in corpus has rotted. Empty means it still describes real runs.

    Two ways to rot, and both are silent: a sha that no longer resolves (history rewritten, the
    repository re-cloned shallow) and a `caught` entry whose red was never recorded, which turns the
    corpus into a claim nobody can re-run. A renamed test is deliberately *not* a failure here —
    the sha is immutable, so the replay still works; only the note ages.
    """
    try:
        document = json.loads(corpus.read_text())
    except (OSError, json.JSONDecodeError) as reason:
        return [f"{corpus}: unreadable ({reason})"]
    defects = document.get("defects") or []
    if not defects:
        return [f"{corpus}: names no defect at all"]
    problems: list[str] = []
    for entry in defects:
        sha = str(entry.get("sha", ""))
        label = sha[:8] or "<no sha>"
        if proc.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=root, timeout=60).code != 0:
            problems.append(
                f"{label}: does not resolve in this repository (history was rewritten?)"
            )
        evidence = entry.get("evidence") or {}
        if entry.get("verdict") == CAUGHT:
            if not evidence.get("failed"):
                problems.append(f"{label}: marked caught with no failing node id")
            if evidence.get("exit") != 1:
                problems.append(f"{label}: marked caught with exit {evidence.get('exit')}, not 1")
        if entry.get("verdict") == MISSED and evidence.get("exit") != 0:
            problems.append(f"{label}: marked missed with exit {evidence.get('exit')}, not 0")
        if not entry.get("tests"):
            problems.append(f"{label}: names no test, so nothing can be re-run")
    return problems + blind_problems(document, root=root)


def _parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="scripts/defect_replay.py", description=__doc__.split("\n")[0]
    )
    parser.add_argument("--since", default=SINCE, help=f"git log window (default: {SINCE})")
    parser.add_argument(
        "--sample", type=int, default=12, help="replay N candidates spread over the range"
    )
    parser.add_argument("--sha", default="", help="replay exactly this fix commit")
    parser.add_argument("--corpus", default="", help="write the corpus document here")
    parser.add_argument(
        "--json", action="store_true", help="print the corpus document instead of rows"
    )
    parser.add_argument(
        "--control", action="store_true", help="also run the test on the fix's own tree"
    )
    parser.add_argument(
        "--cap-mb", type=int, default=CAP_MB, help=f"per-replay memory cap (default {CAP_MB})"
    )
    parser.add_argument(
        "--cap-s", type=int, default=CAP_S, help=f"per-replay time cap (default {CAP_S})"
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    *,
    root: Path = ROOT,
    mine_fn: Callable[..., Mined] | None = None,
    replay_fn: Callable[..., Replay] | None = None,
) -> int:
    args = _parse(argv)
    mined: Mined | None = None
    if args.sha:
        chosen = [candidate(root, args.sha)]
    else:
        mined = (mine_fn or mine)(root, since=args.since)
        chosen = sample(mined.candidates, args.sample)
    if not chosen:
        if mined is None:
            print("measured nothing: --sha named a commit with no python test side to replay.")
        else:
            print(
                f"measured nothing: {mined.commits} fix claim(s) since {args.since}, "
                f"{len(mined.candidates)} with a code and a python-test side "
                f"({mined.excluded_non_python} were frontend-test only)."
            )
            for one in mined.candidates[:5]:
                print(f"  would replay {one.sha[:8]}  {one.subject[:70]}")
            print("nothing replayed: pass --sample N (0 asks for the dataset alone); exit 2.")
        return 2

    replay_it = replay_fn or replay
    replays = [
        replay_it(one, root=root, cap_mb=args.cap_mb, cap_s=args.cap_s, control=args.control)
        for one in chosen
    ]
    for one in replays:
        print(line(one))
        if one.verdict == ERROR and one.detail.startswith(("unreplayable", "apply")):
            print(f"          {one.detail}")

    document = corpus_document(
        mined,
        replays,
        at=time.strftime("%Y-%m-%d"),
        blind=preserved(Path(args.corpus)) if args.corpus else None,
    )
    if args.json:
        print(json.dumps(document, indent=2))
    if args.corpus:
        Path(args.corpus).write_text(json.dumps(document, indent=2) + "\n")
        named = sum(1 for one in replays if one.replayable)
        print(f"corpus: {args.corpus} ({named} defect(s) that could be re-run)")

    sample_tally = cast("dict[str, Any]", document["sample"])
    caught, missed, errored = (int(sample_tally[key]) for key in (CAUGHT, MISSED, ERROR))
    mined_text = "1 requested by sha" if mined is None else f"{len(mined.candidates)} mined"
    print(
        f"\ncaught {caught} / replayable {caught + missed} / mined {mined_text}"
        f"; errors {errored} {sample_tally['errors_by_class']}"
        f"; {float(sample_tally['replay_seconds']):.1f}s of pytest, "
        f"{float(sample_tally['spawn_seconds']):.1f}s spawning worktrees "
        "(wall time moves with load; the counts do not)"
    )
    if caught + missed == 0:
        print("measured nothing: every replay was an error. Read the error classes above; exit 2.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
