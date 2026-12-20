"""Where the one lane ledger is, and who holds a path: resolution, not policy.

A claim is a fact about this clone, so the two questions this module answers are *which
directory is the ledger* and *which processes are the lanes*. Both are checkouts and
processes, not opinions: `$TDTOBS_LANES_DIR`, else `<git-common-dir>/tea-lanes`, so every
worktree of a clone shares one ledger and no claim is ever a file in a commit.

The **exit contract** lives here too, because it is the ledger's answer that exits 1: `0`
free or done, `1` a live claim held by someone else, `2` usage. A read that cannot parse a
claim row names the file instead of skipping it — a ledger that hides its own damage would
let `--check` say `free` over an unparsed claim.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import socket
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

HOST = socket.gethostname()

DEFAULT_TTL_MIN = 90.0
#: How long a claim may be quiet before `--prune` may call its owner gone. A lane reading eighty
#: branches commits nothing for an hour and looks exactly like a dead one, so silence alone is
#: never a death: the budget is the second witness.
DEFAULT_WINDOW_MIN = 90.0
#: Code paths one claim may hold. Documentation is recorded without consuming a slot.

LEDGER_NAME = "tea-lanes"
#: A claim is a promise about files. These make it a promise about a tree instead.

GIT_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")
#: The processes a lane's command runs inside: a per-command `bash` exits in a second, the lane
#: does not. A claim's `pid` is the nearest ancestor that is not one of these.

WRAPPERS = frozenset({"sh", "bash", "zsh", "dash", "ksh", "fish", "make", "uv", "env"})

WRAPPER_PREFIXES = ("python",)


Claim = dict[str, Any]


class Refusal(Exception):
    """A path or lane that cannot be claimed, in the words a lane needs to fix it."""


# --- where the ledger is -----------------------------------------------------


def fail(message: str) -> int:
    print(f"[error] {message}", file=sys.stderr)
    return 2


# `scripts/` and the checkout are what this tool imports from, and neither is a package on
# this interpreter's path: a claim costs one `sys.path` insert, not an install.
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
# --- where the ledger is -----------------------------------------------------


def git_lines(*args: str) -> list[str]:
    """git's answer about `ROOT`, one line per question asked — all of them, or none."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV}
    result = proc.run(["git", "-C", str(ROOT), *args], env=env)
    if result.code != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def git_line(*args: str) -> str | None:
    """One line of git's answer about `ROOT`, or None when git cannot answer."""
    lines = git_lines(*args)
    return lines[0] if len(lines) == 1 else None


def lanes_dir() -> Path | None:
    """The one ledger this clone shares, or None when there is no clone to share it in."""
    override = os.environ.get("TDTOBS_LANES_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    common = git_line("rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / LEDGER_NAME if common else None


def branch_name() -> str:
    """The clone's branch, or its detached commit, so a claim says where it was made."""
    return (
        git_line("symbolic-ref", "--short", "-q", "HEAD")
        or git_line("rev-parse", "--short", "HEAD")
        or ""
    )


def ledger_and_branch() -> tuple[Path | None, str]:
    """The ledger and the branch from one `git` call: a claim needs both, and pays once."""
    override = os.environ.get("TDTOBS_LANES_DIR", "").strip()
    if override:
        return Path(override).expanduser(), branch_name()
    answer = git_lines(
        "rev-parse", "--path-format=absolute", "--git-common-dir", "--abbrev-ref", "HEAD"
    )
    return (Path(answer[0]) / LEDGER_NAME, answer[1]) if len(answer) == 2 else (None, branch_name())


def process_table() -> dict[int, tuple[int, str]]:
    """One read of every process: pid -> (parent, lower-case command name).

    One call, not one per hop: the whole ancestor chain is walked in memory afterwards.
    An empty table means this host cannot be asked, and then a claim's pid proves nothing.
    """
    result = proc.run(("ps", "-axo", "pid=,ppid=,comm="))
    if result.code != 0:  # pragma: no cover - no ps on this host
        return {}
    table: dict[int, tuple[int, str]] = {}
    for line in result.stdout.splitlines():
        fields = line.split(None, 2)
        if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
            parent, command = int(fields[1]), fields[2].rsplit("/", 1)[-1]
            table[int(fields[0])] = (parent, command.lstrip("-").lower())
    return table


def wrapper(command: str) -> bool:
    """Whether a process is one this lane's command runs inside, rather than the lane itself."""
    return command in WRAPPERS or command.startswith(WRAPPER_PREFIXES)


def owner() -> int:
    """The pid of the lane this command runs for: its nearest ancestor that is not a wrapper.

    `os.getpid()` is this `python`, dead before the next prompt, and `os.getsid(0)` is no better:
    the harness forks a fresh session leader for every command, so a claim recorded the session
    read `stale` a command later (measured: `os.getsid(0)` was 15884 in one command and 16010 in
    the next, while the agent above them was 41754 both times). The agent or terminal is the
    thing that outlives the command, so the claim asks the process table for it instead.
    """
    table = process_table()
    pid = os.getpid()
    # Never return `pid` itself: this `python` is the command, dead before the next prompt.
    # When the chain ends at init inside wrappers (a detached shell re-parents pytest to 1),
    # the outermost ancestor we saw outlives us; when the table cannot be read, the session
    # leader is the shared identity of every process in this command, and the parent is the
    # last resort. The old fallback returned `os.getpid()` and the claim read `stale`
    # (pid gone) a command later -- measured in the full scripts/tests run at 09:32.
    best = os.getppid() or pid
    if not table:
        try:
            return os.getsid(0) or best
        except (AttributeError, OSError):  # pragma: no cover - not POSIX
            return best
    for _ in range(16):
        entry = table.get(pid)
        if entry is None:
            return best
        parent, command = entry
        if not wrapper(command):
            return pid
        if parent <= 1:
            break
        best = parent
        pid = parent
    return best


# --- reading the rows --------------------------------------------------------


def ledger_files() -> tuple[Path | None, list[Path]]:
    """The ledger directory and its claim files; a missing directory is an empty ledger."""
    directory = lanes_dir()
    if directory is None or not directory.is_dir():
        return directory, []
    return directory, sorted(directory.glob("*.json"))


def read_claims(files: list[Path]) -> tuple[list[Claim], list[str]]:
    """Every readable claim, and the file names of those that are not readable.

    A claim file a lane cannot read is named rather than skipped in silence: a ledger that
    hides its own damage would let `--check` say `free` while a claim sits there unparsed.
    """
    claims: list[Claim] = []
    broken: list[str] = []
    for path in files:
        try:
            record = json.loads(path.read_text())
            if not (
                isinstance(record, dict)
                and isinstance(record.get("lane"), str)
                and isinstance(record.get("paths"), list)
                and isinstance(record.get("started"), str)
                and isinstance(record.get("pid"), int)
            ):
                raise ValueError("wrong shape")
        except (OSError, ValueError):
            broken.append(path.name)
            continue
        record["source"] = path.name
        claims.append(record)
    return claims, broken


def mine(claim: Claim, lane: str | None, me: int) -> bool:
    """Whether this claim is the caller's: by the name they gave, or by the lane they run in."""
    by_name = bool(lane) and claim["lane"] == lane
    return by_name or (claim.get("host") == HOST and claim["pid"] == me)


# --- the content behind the names -------------------------------------------


# --- how old a row is, and whether it still holds ----------------------------


def alive(pid: int) -> bool:
    """A process that exists, whether or not this user may signal it."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return False
    return True


# --- what may be claimed -----------------------------------------------------


def minutes_since(started: str) -> float:
    """How long ago a claim started; a clock that cannot be read counts as infinitely old."""
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return float("inf")
    return (dt.datetime.now() - start).total_seconds() / 60


def age(minutes: float) -> str:
    """The age a lane reads: how long they have held it, not only that they hold it."""
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{int(minutes)}m ago"
    if minutes < 60 * 24:
        hours, rest = divmod(int(minutes), 60)
        return f"{hours}h {rest}m ago" if rest else f"{hours}h ago"
    days, rest = divmod(int(minutes), 60 * 24)
    return f"{days}d {rest}h ago" if rest else f"{days}d ago"


def stale_reason(claim: Claim, ttl: float) -> str | None:
    """Why a claim no longer holds a path, or None while it does.

    The pid is only judged when the claim was made on this machine: another host's process
    table says nothing about this one, so its claim lives until the clock expires it.
    """
    minutes = minutes_since(claim["started"])
    if minutes > ttl:
        return f"age {age(minutes)}"
    if claim.get("host") == HOST and not alive(claim["pid"]):
        return f"pid {claim['pid']} gone"
    return None


def live_holders(repo: Path) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Cwds and branch names held by live claim rows, plus unreadable claim files."""
    override = os.environ.get("TDTOBS_LANES_DIR", "").strip()
    if override:
        folder = Path(override).expanduser()
    else:
        env = {k: v for k, v in os.environ.items() if k not in GIT_ENV}
        ran = proc.run(
            ("git", "-C", str(repo), "rev-parse", "--path-format=absolute", "--git-common-dir"),
            env=env,
        )
        if ran.code != 0:
            return (), (), ()
        folder = Path(ran.stdout.strip()) / LEDGER_NAME
    if not folder.is_dir():
        return (), (), ()
    claims, broken = read_claims(sorted(folder.glob("*.json")))
    paths: list[str] = []
    branches: list[str] = []
    for claim in claims:
        if stale_reason(claim, DEFAULT_TTL_MIN):
            continue
        cwd = claim.get("cwd")
        if isinstance(cwd, str) and cwd and cwd not in paths:
            paths.append(cwd)
        for name in (claim["lane"], claim.get("branch")):
            if isinstance(name, str) and name and name not in branches:
                branches.append(name)
    return tuple(paths), tuple(branches), tuple(broken)


# why: pending lane branches are git/ref resolution beside the claim rows · scripts/lanes_ledger.py

# why: a lane tip that is an ancestor of this ref has landed · scripts/lanes_ledger.py
PENDING_BASE = "origin/land/final5"
# why: one claim scans this many candidates, one git diff each · scripts/lanes_ledger.py
# why: a bounded answer names its cap instead of reading as complete · scripts/lanes_ledger.py
PENDING_CAP = 20
# why: each matching row names this many files and counts the rest · scripts/lanes_ledger.py
PENDING_FILES_SHOWN = 8
# why: reviews live in the shared checkout, never a worktree copy · scripts/lanes_ledger.py
PENDING_REVIEWS = ("harness-local", "agent-workflow", "reviews")

# why: (lane, resolved commit, source, epoch): reviewed or ref · scripts/lanes_ledger.py
Candidate = tuple[str, str, str, float]


def _git(*args: str) -> tuple[int, str, str]:
    """git's exit code and streams about `ROOT` without a shell or inherited GIT_DIR."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV}
    result = proc.run(["git", "-C", str(ROOT), *args], env=env)
    return result.code, result.stdout, result.stderr


def _reviews_dir() -> tuple[Path | None, str]:
    """The shared checkout's reviews/ directory, or the reason it cannot be read.

    The shared-checkout owner is `evidence.shared_checkout` (the same fact `make lanes` prints
    for the evidence dir), never a re-derived path: a worktree's copy of harness-local is not
    where the other lanes' verdicts land.
    """
    try:
        import evidence  # pyrefly: ignore[missing-import] - a sibling script

        shared = evidence.shared_checkout(  # pyrefly: ignore[missing-attribute] - a sibling script
            ROOT
        )
    except Exception as error:
        # why: a wrong import must never hide the claim answer · scripts/lanes_ledger.py
        return None, f"reviews NOT MEASURED ({type(error).__name__}: {error})"
    where = shared.joinpath(*PENDING_REVIEWS)
    if not where.is_dir():
        return None, f"reviews absent at {where}"
    return where, ""


def _review_stamp(at: object) -> float:
    """The review's own timestamp when it parsed, else 0 — never the file's checkout mtime."""
    if isinstance(at, str):
        try:
            return dt.datetime.fromisoformat(at).timestamp()
        except ValueError:
            return 0.0
    return 0.0


def _review_candidates(where: Path | None) -> tuple[list[Candidate], int]:
    """(lane, reviewed sha) from every readable review JSON, plus a count of unreadable ones."""
    if where is None:
        return [], 0
    found: list[Candidate] = []
    unreadable = 0
    for path in sorted(where.glob("*.json")):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            lane, sha = row.get("lane"), row.get("sha")
            if not isinstance(lane, str) or not isinstance(sha, str) or not lane or not sha:
                raise ValueError("missing lane or sha")
            when = _review_stamp(row.get("at"))
        except (OSError, ValueError, TypeError, AttributeError):
            unreadable += 1
            continue
        found.append((lane, sha, "reviewed", when))
    return found, unreadable


def _resolve_commit(sha: str) -> str | None:
    """The full commit a reviewed sha names, or None when git cannot resolve it."""
    code, out, _ = _git("rev-parse", "--verify", "--end-of-options", f"{sha}^{{commit}}")
    commit = out.strip()
    return commit if code == 0 and commit else None


def _commit_times(commits: list[str]) -> dict[str, float]:
    """Committer dates from git's objects, deterministic across clones and worktrees."""
    unique = sorted(set(commits))
    if not unique:
        return {}
    code, out, _ = _git("show", "-s", "--format=%H %ct", *unique)
    if code != 0:
        return {}
    times: dict[str, float] = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            times[parts[0]] = float(parts[1])
    return times


def _resolve_reviews(raw: list[Candidate]) -> list[Candidate]:
    """Resolve reviewed shas to full commits and date them by the commit, not the file.

    A reviewed sha may be abbreviated: resolving first makes the ancestor filter, the
    (commit, lane) dedup and git diff all name the same commit. A sha git cannot resolve
    keeps its raw text so the scan can report it unmeasured, and falls back to the review's
    own `at` timestamp, never the file mtime a fresh clone stamps at checkout time.
    """
    cache: dict[str, str | None] = {}
    commits: list[str] = []
    for _, sha, _, _ in raw:
        if sha not in cache:
            commit = _resolve_commit(sha)
            cache[sha] = commit
            if commit is not None:
                commits.append(commit)
    times = _commit_times(commits)
    resolved: list[Candidate] = []
    for lane, sha, source, fallback in raw:
        commit = cache[sha]
        if commit is None:
            resolved.append((lane, sha, source, fallback))
        else:
            resolved.append((lane, commit, source, times.get(commit, fallback)))
    return resolved


def _ref_candidates() -> tuple[list[Candidate], str]:
    """(lane, tip sha) from lane/* refs, local or origin's, or the reason git could not tell."""
    code, out, err = _git(
        "for-each-ref",
        "--format=%(refname) %(objectname) %(committerdate:unix)",
        "refs/heads/lane/*",
        "refs/remotes/origin/lane/*",
    )
    warnings = [line.strip() for line in err.splitlines() if line.strip()]
    if code != 0:
        detail = f"{len(warnings)} warning(s): {'; '.join(warnings)}" if warnings else "git failed"
        return [], f"lane refs NOT MEASURED ({detail})"
    found: list[Candidate] = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        ref, sha = parts[0], parts[1]
        if ref.startswith("refs/remotes/origin/"):
            lane = ref[len("refs/remotes/origin/") :]
        elif ref.startswith("refs/heads/"):
            lane = ref[len("refs/heads/") :]
        else:
            lane = ref
        when = float(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0.0
        found.append((lane, sha, "ref", when))
    note = f"lane refs: {len(warnings)} warning(s): {'; '.join(warnings)}" if warnings else ""
    return found, note


def _changed_files(base: str, sha: str) -> list[str] | None:
    """The files a branch changed since its merge base with *base*, or None for an odd ref."""
    code, out, _ = _git("-c", "core.quotepath=false", "diff", "--name-only", f"{base}...{sha}")
    if code != 0:
        return None
    return [line.strip() for line in out.splitlines() if line.strip()]


def _print_notes(notes: list[str]) -> None:
    """The degraded-input notes, printed on every path that has them — including early returns."""
    for note in notes:
        print(f"pending  {note}")


def pending(paths: list[str]) -> int:
    """Print which unlanded lane branches touch *paths*: read-only, bounded, always exit 0.

    Candidates are the reviewed shas in the shared reviews/*.json, each resolved to its full
    commit, and every lane/* ref that is not an ancestor of `origin/land/final5`; dedupe is
    by (resolved commit, lane), landed candidates are dropped before the cap, and recency is
    the commit's committerdate. A candidate whose sha git cannot diff is reported as
    unmeasured, never a traceback. When the base ref, git, or reviews are absent the line
    says so instead of pretending the answer is empty.
    """
    if not paths:
        return 0
    reviews_where, reviews_note = _reviews_dir()
    reviewed, unreadable = _review_candidates(reviews_where)
    reviewed = _resolve_reviews(reviewed)
    refs, refs_note = _ref_candidates()
    notes = [note for note in (reviews_note, refs_note) if note]
    if unreadable:
        notes.append(f"{unreadable} unreadable review file(s) in {reviews_where}")

    code, base_out, _ = _git("rev-parse", "--verify", f"{PENDING_BASE}^{{commit}}")
    base = base_out.strip() if code == 0 else ""
    if not base:
        print(
            f"pending  NOT MEASURED: {PENDING_BASE} is not a ref in this clone "
            "(landed vs unlanded cannot be told)"
        )
        _print_notes(notes)
        return 0
    code, anc_out, _ = _git("rev-list", base)
    if code != 0:
        print(f"pending  NOT MEASURED: git could not list {PENDING_BASE}'s ancestors")
        _print_notes(notes)
        return 0
    ancestors = {line.strip() for line in anc_out.splitlines() if line.strip()}

    seen: set[tuple[str, str]] = set()
    candidates: list[Candidate] = []
    for lane, sha, source, when in reviewed + refs:
        if sha in ancestors or (lane, sha) in seen:
            continue
        seen.add((lane, sha))
        candidates.append((lane, sha, source, when))
    total = len(candidates)
    candidates.sort(key=lambda c: (-c[3], c[0], c[1]))
    scanned = candidates[: max(0, int(PENDING_CAP))]
    counts = (
        f"{sum(1 for c in candidates if c[2] == 'reviewed')} review(s), "
        f"{sum(1 for c in candidates if c[2] == 'ref')} lane ref(s)"
    )
    cap_note = f"CAPPED at {PENDING_CAP}" if total > len(scanned) else f"cap {PENDING_CAP}"
    n = len(scanned)
    print(f"pending  scanned {n} of {total} unlanded candidate(s) ({counts}; {cap_note})")
    _print_notes(notes)

    changes: list[tuple[str, str, str, list[str]]] = []
    for lane, sha, source, _ in scanned:
        files = _changed_files(base, sha)
        if files is None:
            print(f"pending  unmeasured  {lane}  {sha[:12]}  not a commit git diff can read")
            continue
        changes.append((lane, sha, source, files))

    for path in paths:
        hits = [item for item in changes if path in item[3]]
        if not hits:
            print(f"pending  {path}: no unlanded lane branch touches it")
            continue
        print(f"pending  {path}: {len(hits)} unlanded lane branch(es) touch it")
        for lane, sha, source, files in hits:
            shown = ", ".join(files[:PENDING_FILES_SHOWN])
            more = len(files) - PENDING_FILES_SHOWN
            if more > 0:
                shown += f", +{more} more"
            print(f"  {lane}  {sha[:12]}  {source}  changed {len(files)} file(s): {shown}")
    return 0
