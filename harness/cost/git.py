"""Adapter A: one row per lane branch from `git log`, on any checkout, with no recorder.

The product is the row and the printed absence, not the instrument that fills it. A git repository
is the one thing every lane on every harness has, so this adapter answers what a lane cost in the
numbers git keeps -- commits, distinct paths per commit, churn, rework, reverts, span, landed --
and says `nm` for every cell only an event-log adapter can fill (`cmds`, `fails`, `retry`,
`readfirst`, `edits`, `mb`). A `0` is a measurement; `nm` is the absence of one, and the caller
prints which adapters answered.

Read-only by construction: `rev-parse`, `for-each-ref` and `log`. Nothing here writes a ref, an
index or a file, so a sheet can be taken over a checkout another lane is using.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from harness.core.proc import run

#: The printed absence. Never a `0`: a zero says "measured, and it was nothing".
NM = "nm"
#: What only an event-log adapter can fill (commands, failures, retries, read-before-edit, edits,
#: megabytes of output). Kept here, not in `render`, so one import answers "what is missing".
RECORDER_CELLS = ("cmds", "fails", "retry", "readfirst", "edits", "mb")
#: A lane row is a local read. Two minutes is a hang (a network mount), not a big repository.
TIMEOUT = 120.0
#: One `git log` per branch costs ~120 ms on this repository (a long branch is a big diff), so the
#: default sheet is read by a small pool: 415 refs serially measured 25.6 s, which is a coffee.
JOBS = 8
ROOT = Path(__file__).resolve().parents[2]
_HEADER, _FIELD = "\x01", "\x1f"
_RENAME_BRACED = re.compile(r"^(?P<pre>.*)\{(?P<old>.*) => (?P<new>.*)\}(?P<post>.*)$")
_RENAME_PLAIN = re.compile(r"^(?P<old>.*) => (?P<new>.*)$")
#: The base a clone most likely integrates into, in the order a stranger would try them.
_BASES = ("origin/HEAD", "origin/main", "main", "origin/master", "master", "HEAD")


class GitUnavailable(Exception):
    """The repository or an argument could not answer. The CLI turns this into exit 2, never 1."""


@dataclass(frozen=True)
class Change:
    """One path in one commit: its line delta, and whether the commit created or deleted it."""

    path: str
    added: int
    deleted: int
    created: bool = False
    removed: bool = False


@dataclass(frozen=True)
class Commit:
    sha: str
    at: datetime
    subject: str
    changes: tuple[Change, ...]


@dataclass(frozen=True)
class Row:
    """One lane's cost, cell by cell. `landed` is measured, and `nm` lives in the renderer."""

    lane: str
    commits: int
    median_files: float
    max_files: int
    churn: int
    rework: tuple[tuple[str, int], ...]
    reverts: int
    span_minutes: int
    landed: bool


@dataclass(frozen=True)
class Sheet:
    """Every row, and the two facts that say what was read: the base and the window."""

    base: str
    window: datetime | None
    rows: tuple[Row, ...]


def parse_log(text: str) -> tuple[Commit, ...]:
    """`git log --format=… --numstat --summary` -> commits, newest first."""
    return tuple(_commit(chunk) for chunk in text.split(_HEADER) if chunk.strip())


def _commit(chunk: str) -> Commit:
    header, _, body = chunk.partition("\n")
    sha, iso, subject = header.split(_FIELD)
    created: set[str] = set()
    removed: set[str] = set()
    deltas: dict[str, tuple[int, int]] = {}
    for line in body.splitlines():
        if line.startswith((" create mode ", " delete mode ")):
            path = line.split(" mode ", 1)[1].split(" ", 1)[1]
            (created if line.startswith(" create") else removed).add(path)
        elif "\t" in line:
            added, deleted, path = line.split("\t", 2)
            deltas[new_path(path)] = (number(added), number(deleted))
    return Commit(
        sha=sha,
        at=datetime.fromisoformat(iso),
        subject=subject,
        changes=tuple(
            Change(path, added, deleted, path in created, path in removed)
            for path, (added, deleted) in deltas.items()
        ),
    )


def new_path(path: str) -> str:
    """Where a rename lands: `old => new` and `src/{a => b}.py` both mean the new path."""
    braced = _RENAME_BRACED.match(path)
    if braced:
        return f"{braced['pre']}{braced['new']}{braced['post']}"
    plain = _RENAME_PLAIN.match(path)
    return plain["new"] if plain else path


def number(text: str) -> int:
    """`--numstat` prints `-` for a binary file: no line count, not a zero with a meaning."""
    return int(text) if text.isdigit() else 0


def cells(commits: Sequence[Commit], lane: str = "") -> Row:
    """The seven cells git answers, from one branch's commits (newest first)."""
    per_commit = [len({change.path for change in commit.changes}) for commit in commits]
    touched = Counter(path for commit in commits for path in {c.path for c in commit.changes})
    twice = sorted(
        ((path, n) for path, n in touched.items() if n > 1), key=lambda pair: (-pair[1], pair[0])
    )
    span = 0
    if len(commits) > 1:
        wall = commits[0].at - commits[-1].at
        span = int(wall.total_seconds() // 60)
    return Row(
        lane=lane,
        commits=len(commits),
        median_files=statistics.median(per_commit) if per_commit else 0,
        max_files=max(per_commit, default=0),
        churn=sum(change.added + change.deleted for commit in commits for change in commit.changes),
        rework=tuple(twice[:3]),
        reverts=_reverts(commits),
        span_minutes=span,
        landed=not commits,
    )


def _reverts(commits: Sequence[Commit]) -> int:
    """A subject that starts `Revert`, or a delete of a path an earlier commit added."""
    created: set[str] = set()
    found = 0
    for commit in reversed(commits):
        if commit.subject.startswith("Revert") or any(
            change.removed and change.path in created for change in commit.changes
        ):
            found += 1
        created.update(change.path for change in commit.changes if change.created)
    return found


def _git(root: Path, *args: str) -> str:
    done = run(["git", *args], cwd=root, timeout=TIMEOUT)
    if done.code != 0:
        raise GitUnavailable(_first_line(done.stderr) or f"git {args[0]} exited {done.code}")
    return str(done.stdout)


def _first_line(stderr: object) -> str:
    text = str(stderr).strip()
    return text.splitlines()[0] if text else ""


def base_of(root: Path, explicit: str | None) -> str:
    """`--base` if it resolves, else the first of `_BASES` that does. Never guessed silently."""
    if explicit:
        _git(root, "rev-parse", "--verify", "--quiet", f"{explicit}^{{commit}}")
        return explicit
    for candidate in _BASES:
        probe = run(
            ["git", "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}"],
            cwd=root,
            timeout=TIMEOUT,
        )
        if probe.code == 0:
            return candidate
    raise GitUnavailable("no integration base here: pass --base <ref>")


def _opening(root: Path, base: str, since: str | None) -> datetime:
    """The window opens at `--since`, or at the base's own tip: "since the last integration"."""
    if since:
        try:
            moment = datetime.fromisoformat(since)
        except ValueError:
            raise GitUnavailable(
                f"--since {since!r} is not an ISO date (2026-12-15, or 2026-12-15T06:00:00Z)"
            ) from None
        return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
    return datetime.fromtimestamp(int(_git(root, "log", "-1", "--format=%ct", base)), UTC)


def _refs(root: Path, opening: datetime) -> tuple[tuple[str, int], ...]:
    """Every `lane/*` ref newer than the window, local preferred over its remote twin."""
    text = _git(
        root,
        "for-each-ref",
        f"--format=%(refname:short){_FIELD}%(committerdate:unix)",
        "refs/heads/lane/",
        "refs/remotes/*/lane/",
    )
    found: dict[str, tuple[str, int]] = {}
    for line in text.splitlines():
        name, _, epoch = line.partition(_FIELD)
        key = name if name.startswith("lane/") else name.split("/", 1)[1]
        found.setdefault(key, (name, int(epoch)))  # refs/heads sorts first, so the local ref wins
    opened = [pair for pair in found.values() if pair[1] >= opening.timestamp()]
    return tuple(sorted(opened, key=lambda pair: (-pair[1], pair[0])))


def _log(root: Path, base: str, ref: str) -> tuple[Commit, ...]:
    text = _git(
        root,
        "log",
        f"--format={_HEADER}%H{_FIELD}%aI{_FIELD}%s",
        "--numstat",
        "--summary",
        f"{base}..{ref}",
    )
    return parse_log(text)


def read_rows(
    repo: Path | None = None,
    *,
    base: str | None = None,
    lane: str | None = None,
    since: str | None = None,
) -> Sheet:
    """One row per lane branch. Reads git; never writes the repository it reads."""
    root = Path(repo or ROOT)
    _git(root, "rev-parse", "--git-dir")
    base_ref = base_of(root, base)
    opening = _opening(root, base_ref, since)
    if lane:
        try:
            _git(root, "rev-parse", "--verify", "--quiet", f"{lane}^{{commit}}")
        except GitUnavailable:
            raise GitUnavailable(f"{lane} is not a ref in {root}") from None
        refs = ((lane, 0),)  # a named lane is answered whatever the window says
    else:
        refs = _refs(root, opening)
    rows = _rows(root, base_ref, [ref for ref, _ in refs])
    rows.sort(key=lambda row: (-row.churn, -row.commits, row.lane))
    return Sheet(base=base_ref, window=opening, rows=tuple(rows))


def _rows(root: Path, base: str, refs: Sequence[str]) -> list[Row]:
    """One `git log` per branch, read by a small pool: rows are independent, not a stream."""

    def one(ref: str) -> Row:
        return cells(_log(root, base, ref), ref)

    with ThreadPoolExecutor(max_workers=min(JOBS, len(refs) or 1)) as pool:
        return list(pool.map(one, refs))
