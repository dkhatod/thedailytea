"""Where `scripts/life.py` gets its four facts: git, the claim ledger, the lake, and the file.

Split out of `life.py` when that module reached its 700-line budget: *reading a source* and
*deciding what the page says* are two responsibilities, and a reader of the page should not have
to pass 200 lines of subprocess plumbing to reach it. Nothing here decides anything: every
function is one question to an existing record -- `git log --merges`, `<git-common-dir>/tea-lanes`,
the visibility lake, `events.jsonl` -- and an absent answer is returned as absence (`[]`, `""`,
`None` plus `missing`), never as a default that looks measured.

`TDT_LIFE_EVENTS` moves the log and `VISIBILITY_HOME` moves the lake, which is how the tests
point both at a fixture; nothing else sets them.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

#: The stages whose green means "this lane's own scoped gates passed". A receipt is not a gate,
#: and a coverage/scale job measures something else; both would otherwise mint a `lane.green`.
GATE_STAGES = frozenset(
    {
        "verify-fast",
        "verify-shard",
        "verify-static",
        "test-visible",
        "lake-verdict-landing",
        "fe-smoke",
        "fe-coverage",
        "fe-coverage2",
        "ci-backend",
        "tares",
        "land-gate",
    }
)

#: One `git` call per question, and none may outlive the lane.
GIT_TIMEOUT = 30.0
EVENT_NAME = "events.jsonl"
TYPES = ("lane.claimed", "lane.green", "landing.merged", "test.regressed")
#: The window a landing is measured in, and the default `read_merges` asks git for.
WINDOW_DAYS = 30
#: How many wip rows the page prints, and how many get their `ahead` counted (one git call each).
TOP_WIP = 5


class LifeError(Exception):
    """A source this tool could not read; the caller prints it and exits 2."""


def as_utc(value: Any, *, naive: str = "utc") -> datetime | None:
    """A timestamp as UTC, from an ISO string, an epoch number or a datetime.

    `naive` says how to read a value with no zone: the lake writes UTC (`datetime.now(UTC)`) and
    the claim ledger writes local time (`datetime.now()`). Reading one as the other would move
    every lead time by the machine's offset -- five hours here, which is most of a lane.
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=UTC)
    else:
        text = str(value).strip().replace("Z", "+00:00")
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC) if naive == "utc" else moment.astimezone()
    return moment.astimezone(UTC)


def iso(moment: datetime | None) -> str | None:
    """UTC, seconds, `Z` -- one spelling in the file, so a diff means a new event."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None


# --- sources -----------------------------------------------------------------


def git(*args: str, root: Path = ROOT) -> str:
    """git's answer, or `''` when git cannot answer: an absence is the caller's to report."""
    result = proc_run(["git", "-C", str(root), *args], timeout=GIT_TIMEOUT)
    return result.stdout if result.code == 0 else ""


def git_present() -> bool:
    """Whether this host has `git` at all -- one question, asked once, before a page of zeros.

    Every row `life` prints is read from git, so on a host without it the honest answer is
    `NOT MEASURED (no git)` and not a page of zeros that reads as a measured nothing.
    """
    return not proc_run(["git", "--version"], timeout=GIT_TIMEOUT).missing


def read_claims(root: Path = ROOT) -> list[dict[str, Any]]:
    """Every claim in the one ledger this clone shares (`scripts/lanes.py` owns the path)."""
    directory = os.environ.get("TDTOBS_LANES_DIR", "").strip()
    if directory:
        holder = Path(directory).expanduser()
    else:
        common = git("rev-parse", "--path-format=absolute", "--git-common-dir", root=root).strip()
        holder = Path(common) / "tea-lanes" if common else Path()
    claims = []
    for path in sorted(holder.glob("*.json")) if holder.is_dir() else []:
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        # The guard `read_events` already has, 250 lines below: a ledger file that is `null` or a
        # list is not a claim, and passing it on turned into an `AttributeError` in `claim_rows`.
        if isinstance(parsed, dict):
            claims.append(parsed)
    return claims


def read_merges(root: Path = ROOT, days: int = WINDOW_DAYS) -> list[dict[str, Any]]:
    """`git log --merges` over the window: sha, commit time, subject."""
    text = git("log", "--merges", f"--since={days} days ago", "--format=%H%x1f%ct%x1f%s", root=root)
    merges = []
    for line in text.splitlines():
        parts = line.split("\x1f")
        if len(parts) != 3:
            continue
        merges.append(
            {
                "merge_sha": parts[0],
                "ts": float(parts[1]) if parts[1].isdigit() else None,
                "subject": parts[2],
            }
        )
    return merges


def read_runs(root: Path = ROOT) -> list[dict[str, Any]]:
    """Gate runs from the lake, with their branch and sha. No lake is an empty list, said so."""
    sys.path.append(str(root / "harness" / "bin"))
    try:
        from tools.test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
        # One query, no interpolated SQL: the stage allow-list is a constant set, applied in
        # Python so a reader can see it is a list and not a string built from data.
        rows = [
            row
            for row in conn.execute(
                "SELECT r.run_id, r.started_at, r.stage, r.exit_code, r.failed, g.sha, g.branch"
                " FROM runs r LEFT JOIN git_snapshots g USING (run_id)"
                " WHERE r.stage <> 'receipt' ORDER BY r.started_at"
            ).fetchall()
            if row[2] in GATE_STAGES
        ]
    except Exception:  # no lake, no duckdb, a lake from a newer tool: all "not measured"
        return []
    runs = []
    for run_id, started, stage, code, failed, sha, branch in rows:
        runs.append(
            {
                "run_id": run_id,
                "started_at": started,
                "stage": stage,
                "sha": sha,
                "branch": branch,
                "green": code == 0 and not failed,
            }
        )
    return runs


def read_flips(root: Path = ROOT) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The lake's green->red flips, and the first reds that are not flips (counted, not used)."""
    sys.path.append(str(root / "harness" / "bin"))
    try:
        from tools.test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
        rows = conn.execute(
            "WITH seen AS ("
            " SELECT t.nodeid, r.run_id, r.started_at, t.outcome, g.sha, g.branch,"
            "  lag(t.outcome) OVER (PARTITION BY t.nodeid ORDER BY r.started_at) AS prev,"
            "  lag(r.run_id) OVER (PARTITION BY t.nodeid ORDER BY r.started_at) AS prev_run,"
            "  lag(r.started_at) OVER (PARTITION BY t.nodeid ORDER BY r.started_at) AS prev_at"
            " FROM test_results t JOIN runs r USING (run_id)"
            " LEFT JOIN git_snapshots g USING (run_id)"
            " WHERE r.stage <> 'receipt')"
            " SELECT nodeid, run_id, started_at, sha, branch, prev, prev_run, prev_at"
            " FROM seen WHERE outcome = 'failed' ORDER BY started_at"
        ).fetchall()
    except Exception:
        return [], []
    flips, firsts = [], []
    for node, run_id, started, sha, branch, prev, prev_run, prev_at in rows:
        entry = {
            "node": node,
            "run": run_id,
            "ts": started,
            "sha": sha,
            "branch": branch,
            "prev_run": prev_run,
            "prev_ts": prev_at.timestamp() if prev_at else 0.0,
        }
        (flips if prev == "passed" else firsts).append(entry)
    return flips, firsts


#: What a `git rev-list` says about one sha, in the only three states that matter to a rate.
REACHABLE = "reachable"
UNREACHABLE = "unreachable"
ABSENT = "absent"


def reachability(root: Path = ROOT, shas: Iterable[str] = ()) -> dict[str, str]:
    """One git call per sha: reachable, unreachable, or absent from this repository.

    `git rev-list -n 1 <sha> --not --all` prints the sha when **no ref** reaches it, prints
    nothing when one does, and exits 128 when the object is not here at all. That single answer
    is the difference between a number and a number that will be deleted: an unreachable commit
    still answers `merge-base --is-ancestor`, so ancestry alone lets it 'cover' every landing
    below it, and the next `git gc` takes the coverage with it. A rate that disappears is worse
    than `NOT MEASURED`, because someone quotes it in between.
    """
    answers: dict[str, str] = {}
    for sha in dict.fromkeys(str(item) for item in shas if item):
        result = proc_run(
            ["git", "-C", str(root), "rev-list", "-n", "1", sha, "--not", "--all"],
            timeout=GIT_TIMEOUT,
        )
        if result.code != 0:
            answers[sha] = ABSENT
        else:
            answers[sha] = UNREACHABLE if result.stdout.strip() else REACHABLE
    return answers


def cover(
    merges: Sequence[dict[str, Any]],
    runs: Sequence[dict[str, Any]],
    fate: dict[str, str],
    root: Path = ROOT,
) -> list[dict[str, Any]]:
    """The coverage decision given the runs and what git says about them: no lake, no I/O.

    Split from `landings` so the rule can be tested against a real three-commit repository instead
    of a mock: which run covers which landing is the whole question, and `contains` is the only
    thing here that needs git at all.
    """
    covered = []
    for merge in merges:
        sha = str(merge.get("merge_sha") or "")
        after = []
        for run in runs:
            when = as_utc(run.get("started_at"))
            if when is not None and when.timestamp() >= float(merge.get("ts") or 0):
                after.append(run)
        # Best evidence first, whatever order they were run in: a run at the merge sha measured
        # exactly the tree that landed, and a run that passed outranks one that did not. Wall-clock
        # order would let a red probe from another lane decide what the integration branch looks
        # like, and would make the strength of the evidence depend on who ran what first.
        after.sort(key=lambda item: (str(item["sha"]) != sha, not bool(item.get("green"))))
        by: str | None = None
        green = False
        vanished = False
        found = ""
        for run in after:
            run_sha = str(run["sha"])
            if run_sha != sha and not contains(root, sha, run_sha):
                continue
            if fate.get(run_sha) != REACHABLE:
                vanished = True
                continue
            by = "gate" if run_sha == sha else "lake"
            green = bool(run.get("green"))
            found = run_sha
            break
        covered.append(
            {
                **merge,
                "covered": by is not None,
                "covered_by": by,
                # The one object the claim rests on, so a reader (or a proof) can re-check it
                # with `git cat-file -e` instead of reconstructing the search that found it.
                "covered_sha": found or None,
                # Coverage is an observation, not a pass: a covering run can have been red, and a
                # denominator full of red runs reads like a healthy tree to anyone who skips the
                # numerator. The page counts those landings apart instead of letting them pass.
                "covered_green": green if by else None,
                "vanished": vanished and by is None,
            }
        )
    return covered


def landings(merges: Sequence[dict[str, Any]], root: Path = ROOT) -> list[dict[str, Any]]:
    """Which landings a later gate run covered, by which rule, and whether it survives `git gc`.

    Two rules, and the weaker one is named as such. `gate` is a run recorded *at* the merge sha:
    somebody ran the gate on exactly the tree that landed. `lake` is `merge-base --is-ancestor`:
    a run further up whose history contains the merge. Both require the run's sha to be reachable
    from a ref, because `git gc` deletes what no ref reaches and takes the coverage with it.

    A landing whose only covering runs were unreachable is `unknown` with `vanished` set -- not
    green, not measured, and the page can say which it was and why.
    """
    runs = [run for run in read_runs(root) if run.get("sha")]
    return cover(merges, runs, reachability(root, (str(run["sha"]) for run in runs)), root)


def contains(root: Path, ancestor: str, descendant: str) -> bool:
    """Whether `ancestor` is in `descendant`'s history: one git call, exit code the answer."""
    return (
        proc_run(
            ["git", "-C", str(root), "merge-base", "--is-ancestor", ancestor, descendant],
            timeout=GIT_TIMEOUT,
        ).code
        == 0
    )


def wip(root: Path = ROOT, tip: str = "origin/land/queue") -> list[dict[str, Any]]:
    """Local lane branches whose tip is not in the integration tip, newest work first.

    `git branch --merged` is one call and answers for all of them; a branch that exists only on
    the remote is not wip here (nobody is holding it open in this clone).
    """
    merged = set(git("branch", "--format=%(refname:short)", "--merged", tip, root=root).split())
    text = git(
        "for-each-ref",
        "--format=%(refname:short)%1f%(committerdate:unix)",
        "refs/heads/lane/",
        "refs/heads/feat/",
        root=root,
    )
    now = datetime.now(UTC).timestamp()
    open_branches: list[dict[str, Any]] = []
    for line in text.splitlines():
        name, _, stamp = line.partition("\x1f")
        if not name or name in merged or not stamp.isdigit():
            continue
        open_branches.append(
            {
                "branch": name,
                "age_days": round((now - int(stamp)) / 86400, 2),
                "ahead": None,
                "missing": [],
            }
        )  # typed below when `ahead` is counted: `dict[str, Any]`, not a None-typed slot
    # One `rev-list` per branch is the expensive half, and only the printed rows need it: the
    # count of open branches is the honest total either way.
    open_branches.sort(key=lambda b: -b["age_days"])
    for branch in open_branches[: TOP_WIP * 4]:
        ahead = git("rev-list", "--count", f"{tip}..{branch['branch']}", root=root).strip()
        branch["ahead"] = int(ahead) if ahead.isdigit() else None
        if branch["ahead"] is None:
            branch["missing"] = ["ahead"]
    return open_branches


def identity(item: dict[str, Any]) -> str:
    """What makes two rows the same event. Append-only means this is also the dedupe key."""
    kind = item.get("type")
    if kind == "lane.claimed":
        return f"claimed:{item.get('lane')}"
    if kind == "lane.green":
        return f"green:{item.get('lane')}"
    if kind == "landing.merged":
        return f"merged:{item.get('merge_sha')}"
    return f"regressed:{item.get('node')}:{item.get('sha')}"


def ordered(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Stable order (ts, then identity) so the same sources always produce the same bytes."""
    return sorted(items, key=lambda i: (i.get("ts") or "", identity(i)))


# --- the file ----------------------------------------------------------------


def events_path(root: Path = ROOT) -> Path:
    """The log, beside the lake (`<visibility dir>/events.jsonl`), never in the pruned run dirs.

    `TDT_LIFE_EVENTS` overrides it for a test or a scratch sweep. One file per clone: the same
    resolution `make evidence` and a run's `run_root()` use, so a linked worktree's numbers are
    the clone's numbers (a worktree-local log would report a different lead time per worktree).
    """
    override = os.environ.get("TDT_LIFE_EVENTS", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    # `from scripts import evidence`, never a bare `from evidence import …`: the tracked
    # `evidence/` directory is a namespace package once cached in sys.modules (see
    # `lanes_claims.shared_dirs` for the PR #129 failure).
    from scripts import evidence

    return evidence.shared_checkout(root) / ".cache" / "tdt-visibility" / EVENT_NAME


def read_events(path: Path) -> list[dict[str, Any]]:
    """Every row the file holds. A malformed line is skipped and counted by the page, not raised."""
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and parsed.get("type") in TYPES:
            rows.append(parsed)
    return rows


def append(path: Path, rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Append only what is new, one JSON object per line, and never rewrite an old row."""
    known = {identity(item) for item in read_events(path)}
    fresh = [item for item in ordered(rows) if identity(item) not in known]
    if fresh:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            for item in fresh:
                handle.write(json.dumps(item, sort_keys=True, ensure_ascii=False) + "\n")
    return fresh


def cut(path: Path) -> dict[str, Any]:
    """The cut a number was taken at: sha256 and byte size of exactly what this page read."""
    if not path.is_file():
        return {"path": str(path), "sha256": None, "bytes": 0, "missing": ["events"]}
    blob = path.read_bytes()
    return {
        "path": str(path),
        "sha256": hashlib.sha256(blob).hexdigest(),
        "bytes": len(blob),
        "missing": [],
    }
