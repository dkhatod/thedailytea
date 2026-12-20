"""View every worktree, and prune only the merged, clean, unprotected ones.

`make worktrees` prints one row per worktree: path, branch, HEAD, whether the branch is an
ancestor of `origin/land/final5` (merged), ahead/behind it, last commit date and dirty state.
`make worktrees ARGS=--dry-run` prints the prune plan; `ARGS=--apply` removes the eligible
worktrees and deletes their local branches. `ARGS=--json` prints the view rows as JSONL.

The planner is pure (`plan`: tables in, decisions out) and the git calls are thin. A worktree is
removed only when **all** of these hold:

* its branch is an ancestor of the base ref (`origin/land/final5`) - merged, ahead == 0;
* its tree is clean according to `git status --porcelain --ignored`: untracked and modified
  files count as dirty, and so does any ignored path outside the shared copies `.worktreeinclude`
  creates (`.env`, `harness-local/`, `frontend/node_modules`, `.venv`) and Python caches;
* its branch is not in the protected set (`main`, `master`, `land/final5`, `final5`, the base
  ref's own local branch), and its path is neither the main worktree nor the current worktree nor
  under `/tmp/pi-bg` or `/tmp/wt-lf`;
* it was not touched within `--min-age-minutes` (default 120, matching MANAGER.md's 2 h
  live-lane rule), so a lane that has just created a clean worktree at the base tip is not
  mistakable for litter;
* its branch has no landable review verdict with `blockers: []` while unlanded - that one is
  kept and named `queued`.

Dirty state is measured only for merged candidates, not for all worktrees: `git status` costs
~50 ms on this repository's trees (measured 16 Dec, 232 candidates = 11.8 s serial), so the view
runs it in a small thread pool over the merged rows and prints `-` for rows the pruner never
removes anyway.

**What it cannot see.** A detached worktree has no branch and is always kept, never pruned; an
unmerged branch is kept whether or not its worktree is dirty; remote branches are never touched;
a missing worktree directory is named and left for `git worktree prune`; review verdict files are
read from the freshest `harness-local/agent-workflow/reviews` among the worktrees (or
`--reviews DIR`), and a malformed
JSON row there is silently skipped; ignored content inside the allowed shared copies is removed
with the worktree, so held material belongs in a protected root or tracked paths; and a worktree
older than the age window whose lane is still alive on an already-merged branch is
indistinguishable from litter.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import lanes_ledger  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BASE_REF = "origin/land/final5"
PROTECTED_BRANCHES = frozenset({"main", "master", "land/final5", "final5"})


def _tmp_path(*parts: str) -> str:
    """A system-temp path built without a literal `/tmp/...` (ruff S108)."""
    return str(Path(os.sep, "tmp", *parts))


_PROTECTED_TEMP = (
    "pi-bg",
    "wt-lf",
    "vis-preview",
    "vis-out-v2",
    "vis-land79",
    "vis-main",
    "land79-clone",
    "tdt-briefs",
    "tdt-plans",
)
PROTECTED_PATHS = tuple(_tmp_path(name) for name in _PROTECTED_TEMP) + tuple(
    str(Path(os.sep, "private", "tmp", name)) for name in _PROTECTED_TEMP
)
REVIEW_VERDICTS = frozenset({"trustworthy", "trustworthy with the stated gap"})
MIN_AGE_MINUTES = 120.0
DEFAULT_CAP = 3
GIT_TIMEOUT = 60.0
KNOWN_IGNORED_ROOTS = frozenset(
    {".env", ".venv", "harness-local", "frontend/node_modules", "node_modules"}
)
KNOWN_IGNORED_DIRS = frozenset({"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"})


@dataclass(frozen=True)
class Worktree:
    """One row from `git worktree list --porcelain` plus its directory mtime."""

    path: str
    head: str
    branch: str | None
    locked: bool = False
    exists: bool = True
    mtime: float = 0.0


@dataclass(frozen=True)
class BranchState:
    """One local branch's place relative to the base ref."""

    name: str
    tip: str
    ahead: int
    behind: int
    last_commit: str


@dataclass(frozen=True)
class Row:
    """One worktree's view row and its prune decision."""

    path: str
    branch: str
    head: str
    tip: str
    merged: bool | None
    ahead: int | None
    behind: int | None
    last_commit: str
    dirty: bool | None
    action: str  # "prune" or "keep"
    reason: str


def _git(cwd: Path, *args: str, timeout: float = GIT_TIMEOUT) -> proc.Ran:
    """One thin git call: argv only, no shell, bounded."""
    return proc.run(("git", "-C", str(cwd), *args), timeout=timeout)


def _known_ignored(path: str) -> bool:
    normalized = path.strip().strip('"').rstrip("/")
    if normalized in KNOWN_IGNORED_ROOTS:
        return True
    return any(part in KNOWN_IGNORED_DIRS for part in Path(normalized).parts)


def _status(cwd: str) -> tuple[str, ...] | None:
    """Status lines for one worktree, or None when git could not answer."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    ran = proc.run(("git", "-C", cwd, "status", "--porcelain", "--ignored"), env=env, timeout=30.0)
    if ran.code != 0:
        return None
    return tuple(
        line
        for line in ran.stdout.splitlines()
        if line.strip() and not (line.startswith("!! ") and _known_ignored(line[3:]))
    )


def read_worktrees(repo: Path) -> tuple[Worktree, ...]:
    """Parse `git worktree list --porcelain` into ordered rows (main worktree first)."""
    ran = _git(repo, "worktree", "list", "--porcelain")
    if ran.code != 0:
        return ()
    rows: list[Worktree] = []
    block: dict[str, str] = {}
    for line in [*ran.stdout.splitlines(), ""]:
        if not line.strip():
            if "worktree" in block:
                path = block["worktree"]
                exists = os.path.isdir(path)
                rows.append(
                    Worktree(
                        path=path,
                        head=block.get("HEAD", ""),
                        branch=block.get("branch", "").removeprefix("refs/heads/") or None,
                        locked="locked" in block,
                        exists=exists,
                        mtime=os.path.getmtime(path) if exists else 0.0,
                    )
                )
            block = {}
            continue
        key, _, value = line.partition(" ")
        block[key] = value
    return tuple(rows)


def read_branches(repo: Path, base_ref: str) -> dict[str, BranchState] | None:
    """One `for-each-ref` call for every local branch's ahead/behind against `base_ref`."""
    if _git(repo, "rev-parse", "--verify", f"{base_ref}^{{commit}}").code != 0:
        return None
    fmt = f"%(refname:short)\t%(objectname)\t%(ahead-behind:{base_ref})\t%(committerdate:short)"
    ran = _git(repo, "for-each-ref", f"--format={fmt}", "refs/heads")
    if ran.code != 0:
        return None
    states: dict[str, BranchState] = {}
    for line in ran.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 4:
            continue
        name, tip, pair, date = parts
        ahead, behind = (int(piece) for piece in pair.split())
        states[name] = BranchState(name=name, tip=tip, ahead=ahead, behind=behind, last_commit=date)
    return states


def measure_dirty(paths: Sequence[str]) -> dict[str, tuple[str, ...] | None]:
    """Measure dirty state for the merged candidates only, in a small bounded pool."""
    if not paths:
        return {}

    def one(path: str) -> tuple[str, tuple[str, ...] | None]:
        return path, _status(path)

    workers = min(8, len(paths))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, paths))


def load_review_lanes(reviews_dir: Path | None) -> frozenset[str]:
    """Lane names whose verdict file is landable (`trustworthy*` with `blockers: []`)."""
    if reviews_dir is None or not reviews_dir.is_dir():
        return frozenset()
    lanes: set[str] = set()
    for path in sorted(reviews_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        lane = data.get("lane")
        if (
            isinstance(lane, str)
            and data.get("verdict") in REVIEW_VERDICTS
            and data.get("blockers") == []
        ):
            lanes.add(lane)
    return frozenset(lanes)


def default_reviews_dir(main_path: str) -> Path:
    """The clone-shared verdict folder under the main worktree."""
    return Path(main_path) / "harness-local" / "agent-workflow" / "reviews"


def resolve_reviews_dir(worktrees: Sequence[Worktree], repo: Path, main_path: str) -> Path:
    """Pick the freshest `harness-local/agent-workflow/reviews` among the worktrees.

    `git coworktree add` copies the private tree into each worktree, so the main checkout's copy
    can be days behind the clone a reviewer actually wrote in (measured 16 Dec: main's copy had
    2 files, a lane clone's 45). The directory with the newest verdict JSON wins; ties prefer
    `repo` and then the main worktree.
    """
    ordered = [str(repo), main_path, *(wt.path for wt in worktrees)]
    candidates: list[Path] = []
    seen: set[str] = set()
    for base in ordered:
        folder = Path(base) / "harness-local" / "agent-workflow" / "reviews"
        key = str(folder)
        if key not in seen and folder.is_dir():
            seen.add(key)
            candidates.append(folder)
    if not candidates:
        return default_reviews_dir(main_path)

    def newest(folder: Path) -> float:
        latest = 0.0
        try:
            for entry in os.scandir(folder):
                if entry.name.endswith(".json"):
                    latest = max(latest, entry.stat().st_mtime)
        except OSError:
            pass
        return latest

    best = max(range(len(candidates)), key=lambda i: (newest(candidates[i]), -i))
    return candidates[best]


def _path_protected(path: str, protected_paths: Sequence[str]) -> bool:
    """True for the exact protected path or anything under it (resolved paths too)."""
    mine = {path, os.path.realpath(path)}
    for raw in protected_paths:
        prefixed = raw.rstrip("/") + "/"
        resolved = os.path.realpath(raw)
        resolved_prefix = resolved.rstrip("/") + "/"
        for candidate in mine:
            if (
                candidate in (raw, resolved)
                or candidate.startswith(prefixed)
                or candidate.startswith(resolved_prefix)
            ):
                return True
    return False


def _dirty_reason(lines: tuple[str, ...] | None) -> str | None:
    """The refusal reason for a dirty or unmeasured tree, or None when it is clean."""
    if lines is None:
        return "dirty: unknown (git status failed) - refusing"
    if lines:
        shown = ", ".join(line.strip() for line in lines[:2])
        more = "" if len(lines) <= 2 else f", +{len(lines) - 2} more"
        return f"dirty: {len(lines)} uncommitted ({shown}{more})"
    return None


def plan(
    worktrees: Sequence[Worktree],
    branches: Mapping[str, BranchState],
    dirty: Mapping[str, tuple[str, ...] | None],
    *,
    main_path: str,
    current_path: str,
    review_lanes: frozenset[str] = frozenset(),
    now: float,
    min_age_minutes: float = MIN_AGE_MINUTES,
    protected_branches: frozenset[str] = PROTECTED_BRANCHES,
    protected_paths: Sequence[str] = PROTECTED_PATHS,
    claimed_paths: Sequence[str] = (),
    claimed_branches: Sequence[str] = (),
) -> tuple[Row, ...]:
    """The pure planner: worktrees + branch states + measurements -> one row each."""
    main_real = os.path.realpath(main_path)
    current_real = os.path.realpath(current_path)
    claimed_real = tuple(os.path.realpath(path) for path in claimed_paths)
    rows: list[Row] = []
    for wt in worktrees:
        branch = wt.branch or ""
        state = branches.get(branch) if branch else None
        merged = None if state is None else state.ahead == 0
        ahead = None if state is None else state.ahead
        behind = None if state is None else state.behind
        last = state.last_commit if state else ""
        dirty_bool = None if wt.path not in dirty else bool(dirty[wt.path])
        tip = state.tip if state else ""
        path_real = os.path.realpath(wt.path)

        reason: str | None = None
        if path_real == main_real:
            reason = "protected: main worktree"
        elif path_real == current_real:
            reason = "protected: current worktree"
        elif branch and (branch in protected_branches or branch == _local_base()):
            reason = f"protected: branch {branch}"
        elif _path_protected(wt.path, protected_paths):
            reason = f"protected: path {wt.path}"
        elif any(
            path_real == claimed or claimed.startswith(path_real + os.sep)
            for claimed in claimed_real
        ) or (branch and _claimed_branch(branch, claimed_branches)):
            reason = "protected: lane claim"
        elif not wt.exists:
            reason = "missing directory (left for git worktree prune)"
        elif wt.locked:
            reason = "locked"
        elif not branch:
            reason = "detached HEAD"
        elif state is None:
            reason = "unmerged: branch state unknown"
        elif tip and wt.head and tip != wt.head:
            reason = "branch tip differs from worktree HEAD"
        elif state.ahead > 0:
            if branch in review_lanes:
                reason = "queued: reviewed-clean, unlanded"
            else:
                reason = f"unmerged: {state.ahead} ahead"
        elif not wt.exists:
            reason = "missing directory"
        else:
            dirty_reason = _dirty_reason(dirty.get(wt.path))
            if dirty_reason:
                reason = dirty_reason
            elif min_age_minutes > 0 and now - wt.mtime < min_age_minutes * 60.0:
                reason = f"protected: recent (touched in last {min_age_minutes:g} min)"
            else:
                reason = None

        action = "prune" if reason is None else "keep"
        rows.append(
            Row(
                path=wt.path,
                branch=branch,
                head=wt.head,
                tip=tip,
                merged=merged,
                ahead=ahead,
                behind=behind,
                last_commit=last,
                dirty=dirty_bool,
                action=action,
                reason=reason or "merged, clean",
            )
        )
    return tuple(rows)


def _claimed_branch(branch: str, claimed_branches: Sequence[str]) -> bool:
    for claimed in claimed_branches:
        bare = claimed.removeprefix("lane/")
        if branch in (claimed, bare, f"lane/{claimed}"):
            return True
    return False


def _local_base(base_ref: str = BASE_REF) -> str:
    """`origin/land/final5` -> `land/final5`, the local integration branch to protect."""
    return base_ref.split("/", 1)[1] if "/" in base_ref else base_ref


def render_view(rows: Sequence[Row]) -> str:
    """The human table plus one summary line."""
    prunable = sum(1 for row in rows if row.action == "prune")
    queued = sum(1 for row in rows if row.reason.startswith("queued"))
    unmerged = sum(1 for row in rows if row.merged is False and not row.reason.startswith("queued"))
    detached = sum(1 for row in rows if not row.branch)
    merged = sum(1 for row in rows if row.merged is True)
    lines = [
        f"worktrees: {len(rows)} · merged {merged} · prunable {prunable} · "
        f"queued {queued} · unmerged {unmerged} · detached {detached}",
        f"{'BRANCH':<34} {'HEAD':<8} {'MERGED':<6} {'A/B':<9} {'LAST':<10} {'DIRTY':<5} PATH",
    ]
    for row in rows:
        branch = row.branch or "(detached)"
        merged_text = "-" if row.merged is None else ("yes" if row.merged else "no")
        ab = "-" if row.ahead is None else f"+{row.ahead}/-{row.behind}"
        dirty_text = "-" if row.dirty is None else ("dirty" if row.dirty else "clean")
        lines.append(
            f"{branch:<34} {row.head[:8]:<8} {merged_text:<6} {ab:<9} "
            f"{row.last_commit:<10} {dirty_text:<5} {row.path}"
        )
    return "\n".join(lines) + "\n"


def render_plan(rows: Sequence[Row], *, cap: int = DEFAULT_CAP) -> str:
    """The prune plan: one REMOVE/KEEP line per worktree."""
    remove = [row for row in rows if row.action == "prune"]
    keep = [row for row in rows if row.action == "keep"]
    over = max(0, len(remove) - cap)
    head = f"plan: {len(remove)} remove · {len(keep)} keep · cap {cap}"
    lines = [head + (f" · {over} over cap" if over else "")]
    seen = 0
    for row in rows:
        label = row.branch or "(detached)"
        if row.action != "prune":
            lines.append(f"KEEP {row.path} [{label}] {row.reason}")
            continue
        if seen >= cap:
            lines.append(f"CAPPED {row.path} [{label}] eligible, over cap {cap}")
        else:
            lines.append(f"REMOVE {row.path} [{label}] {row.reason}")
        seen += 1
    return "\n".join(lines) + "\n"


def apply_plan(
    repo: Path, rows: Sequence[Row], *, cap: int = DEFAULT_CAP
) -> tuple[list[str], list[str], list[Row]]:
    """Remove the pruner's rows: `git worktree remove`, then `git branch -d` (thin calls)."""
    removed: list[str] = []
    failed: list[str] = []
    removable = [row for row in rows if row.action == "prune"]
    chosen = removable[:cap]
    capped = removable[cap:]
    for row in chosen:
        out = _git(repo, "worktree", "remove", row.path, timeout=180.0)
        if out.code != 0:
            detail = (out.stderr or out.stdout).strip()
            failed.append(f"{row.path}: worktree remove failed: {detail}")
            continue
        gone = _git(repo, "branch", "-d", row.branch, timeout=30.0)
        if gone.code != 0 and "not fully merged" in (gone.stderr + gone.stdout) and row.tip:
            # `git branch -d` checks HEAD/upstream only; the planner already proved the tip is an
            # ancestor of the base ref, so compare-and-delete the exact sha the plan verified.
            gone = _git(repo, "update-ref", "-d", f"refs/heads/{row.branch}", row.tip, timeout=30.0)
        if gone.code != 0:
            failed.append(
                f"{row.path}: worktree removed but branch {row.branch} not deleted: "
                f"{(gone.stderr or gone.stdout).strip()}"
            )
            continue
        removed.append(f"{row.path} [{row.branch}]")
    return removed, failed, capped


def _rows(
    repo: Path,
    *,
    base_ref: str,
    reviews_dir: Path | None,
    min_age_minutes: float,
    now: float,
    protected_paths: Sequence[str] = PROTECTED_PATHS,
) -> tuple[tuple[Row, ...] | None, str]:
    branches = read_branches(repo, base_ref)
    if branches is None:
        return None, f"base ref {base_ref!r} does not resolve to a commit"
    worktrees = read_worktrees(repo)
    if not worktrees:
        return None, "git listed no worktrees"
    main_path = worktrees[0].path
    if reviews_dir is None:
        reviews_dir = resolve_reviews_dir(worktrees, repo, main_path)
    review_lanes = load_review_lanes(reviews_dir)
    claimed_paths, claimed_branches, broken_claims = lanes_ledger.live_holders(repo)
    if broken_claims:
        return None, f"lane ledger has unreadable claim file(s): {', '.join(broken_claims)}"
    candidates = [
        wt.path
        for wt in worktrees
        if wt.exists and wt.branch and wt.branch in branches and branches[wt.branch].ahead == 0
    ]
    dirty = measure_dirty(candidates)
    rows = plan(
        worktrees,
        branches,
        dirty,
        main_path=main_path,
        current_path=str(repo),
        review_lanes=review_lanes,
        now=now,
        min_age_minutes=min_age_minutes,
        protected_paths=protected_paths,
        claimed_paths=claimed_paths,
        claimed_branches=claimed_branches,
    )
    return rows, ""


def _apply_and_report(repo: Path, rows: Sequence[Row], *, cap: int) -> int:
    sys.stdout.write(render_plan(rows, cap=cap))
    removed, failed, capped = apply_plan(repo, rows, cap=cap)
    for item in removed:
        print(f"REMOVED {item}")
    for item in failed:
        print(f"FAILED {item}")
    kept = sum(1 for row in rows if row.action == "keep")
    print(
        f"applied: {len(removed)} removed · {len(failed)} failed · {kept} kept · "
        f"{len(capped)} capped"
    )
    return 1 if failed else 0


def prune(
    repo: Path,
    *,
    base_ref: str = BASE_REF,
    apply: bool = False,
    cap: int = DEFAULT_CAP,
    reviews_dir: Path | None = None,
    min_age_minutes: float = MIN_AGE_MINUTES,
    protected_paths: Sequence[str] = PROTECTED_PATHS,
    now: float | None = None,
) -> int:
    rows, error = _rows(
        repo,
        base_ref=base_ref,
        reviews_dir=reviews_dir,
        min_age_minutes=min_age_minutes,
        now=time.time() if now is None else now,
        protected_paths=protected_paths,
    )
    if rows is None:
        print(f"worktree_prune: NOT MEASURED: {error}", file=sys.stderr)
        return 2
    if not apply:
        sys.stdout.write(render_plan(rows, cap=cap))
        return 0
    return _apply_and_report(repo, rows, cap=cap)


def prune_after_land(
    root: Path,
    *,
    base_ref: str,
    cap: int = DEFAULT_CAP,
    reviews_dir: Path | None = None,
    min_age_minutes: float = MIN_AGE_MINUTES,
    protected_paths: Sequence[str] = PROTECTED_PATHS,
) -> int:
    top = _git(root, "rev-parse", "--show-toplevel")
    if top.code != 0:
        print(f"worktree_prune: NOT MEASURED: {root} is not in a git repository", file=sys.stderr)
        return 2
    return prune(
        Path(top.stdout.strip()),
        base_ref=base_ref,
        apply=True,
        cap=cap,
        reviews_dir=reviews_dir,
        min_age_minutes=min_age_minutes,
        protected_paths=protected_paths,
    )


def after_land(root: Path, tip: str, *, cap: int = DEFAULT_CAP) -> int:
    try:
        code = prune_after_land(root, base_ref=tip, cap=cap)
    except Exception as exc:
        print(f"land-train: prune raised {type(exc).__name__}: {exc} — landing stands")
        return 1
    if code != 0:
        print(f"land-train: prune exit {code} — landing stands")
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="worktree_prune",
        description="View worktrees and safely prune merged, clean, unprotected ones.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--view", action="store_true", help="print the worktree table (default)")
    mode.add_argument("--dry-run", action="store_true", help="print the prune plan, change nothing")
    mode.add_argument("--apply", action="store_true", help="remove eligible worktrees and branches")
    parser.add_argument("--json", action="store_true", help="with --view: print rows as JSONL")
    parser.add_argument(
        "--base", default=BASE_REF, help=f"base ref to test ancestry against (default {BASE_REF})"
    )
    parser.add_argument("--reviews", type=Path, default=None, help="review verdict directory")
    parser.add_argument(
        "--cap",
        type=int,
        default=DEFAULT_CAP,
        help=f"remove at most this many eligible worktrees (default {DEFAULT_CAP})",
    )
    parser.add_argument(
        "--min-age-minutes",
        type=float,
        default=MIN_AGE_MINUTES,
        help=(
            f"keep worktrees touched within this many minutes "
            f"(default {MIN_AGE_MINUTES:g}; 0 disables)"
        ),
    )
    return parser


def main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int:
    """`make worktrees [ARGS=--dry-run|--apply]`: view or prune; exit 2 when not measurable."""
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    start = root if root is not None else Path.cwd()
    top = _git(start, "rev-parse", "--show-toplevel")
    if top.code != 0:
        print(f"worktree_prune: NOT MEASURED: {start} is not in a git repository", file=sys.stderr)
        return 2
    if args.cap < 1:
        print(
            "worktree_prune: NOT MEASURED: --cap must be a positive whole number", file=sys.stderr
        )
        return 2
    repo = Path(top.stdout.strip())
    rows, error = _rows(
        repo,
        base_ref=args.base,
        reviews_dir=args.reviews,
        min_age_minutes=args.min_age_minutes,
        now=time.time(),
    )
    if rows is None:
        print(f"worktree_prune: NOT MEASURED: {error}", file=sys.stderr)
        return 2
    if args.dry_run:
        sys.stdout.write(render_plan(rows, cap=args.cap))
        return 0
    if args.apply:
        return _apply_and_report(repo, rows, cap=args.cap)
    if args.json:
        for row in rows:
            data = {
                "path": row.path,
                "branch": row.branch or None,
                "head": row.head,
                "merged": row.merged,
                "ahead": row.ahead,
                "behind": row.behind,
                "last_commit": row.last_commit,
                "dirty": row.dirty,
                "action": row.action,
                "reason": row.reason,
            }
            print(json.dumps(data, sort_keys=True))
        return 0
    sys.stdout.write(render_view(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
