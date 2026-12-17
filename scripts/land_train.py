"""The land train: k reviewed-clean branches in one worktree, ONE `land-suite` at the train tip.

The floor's constraint is the serial lander: each landing today is rebase + re-derive +
walls-refresh + `land-suite` (the full `scripts/tests` run) + `land-check` + push, and the suite
runs once per landing because the receipt digest covers the whole tree. A queue of 24 reviewed
branches is ~3x the lander's capacity. A train merges k branches into one tree built on a fresh
`land/final5`, runs the suite **once at the tip**, commits the receipt alone, and pushes the k
merge commits in one fast-forward push.

    uv run python scripts/land_train.py lane/a lane/b            # land the ordered list
    uv run python scripts/land_train.py lane/a --dry-run         # the plan, change nothing
    make land-train LANES="lane/a lane/b" BASE=<floor sha>

**Per branch, in order.** The review verdict (`review_verdict.check` -- the same rule the lander
reads) must pass before any merge starts: a missing verdict (exit 2 NOT MEASURED) or a `blockers`
list (exit 1, naming the lane and the count) refuses the **whole train** before the worktree
exists. A branch already an ancestor of the floor (or of an earlier train member) is **skipped and
named** -- a sibling lander may have landed it. Then `git merge --no-ff`, and:

- a clean merge runs the diff-scoped half of the floor at the train tree -- `verify_changed.py
  --base <floor>` (the owner tests by the diff) and `check_sizes.py --changed <floor>` -- so a
  branch that breaks its owner tests is named at its own merge, not at the tip;
- a conflict whose **every** path is a derived owner (`DERIVED`: the re-derive outputs plus the
  suite receipt) or the lander's own state page (`TRAIN_OWNED`: `STATE.md`) resolves mechanically
  (`--ours`), the merge commits, `scripts/rederive.py` rewrites the derived files and the train
  commits them; the train writes its own `STATE.md` at the tip;
- a conflict with **any** other path **stops**, names the lane and the files, and leaves the
  train at the last good merge. A train never hand-resolves a code conflict -- that is a pass-2
  lane's job.

**Measured on the 25 reviewed-clean lanes queued at `c7178e1f5`** (`--dry-run`): 22 conflict on
`STATE.md` (every lane writes one at its tip), 22 on the census/stamps, 15 on the hand-maintained
`docs/projection-layer-design.md` and 5 on `scripts/tests/test_check_sizes_write_tree.py` (recorded
budgets) -- so a strict "rederive set only" train would stop at merge 1 on the current queue. The
train keeps the lander's `STATE.md` and writes its own; the other hand-maintained docs/tests stay
pass-2 lane work and stop the train by name.

**At the tip.** `scripts/rederive.py` on the clean tree (commit what it rewrote, derived only) ->
`land_check.run_suite(tree)` ONCE (the suite argv and the receipt shape stay `land_check`'s; the
parallel argv from `lane/land-suite-parallel` arrives here when it lands) -> the receipt commits
**alone** (anything else the suite left beside it is a refusal) -> `land_check.run_checks(floor,
tree)` (owner tests, parity trio, sizes, static delta, pins, tip-audit) -> `tip_audit.py
--require-tip` -> the remote must still be at the floor sha (if it moved: stop, never force) ->
`git push` fast-forward into `land/final5` -> `git ls-remote` equals the pushed sha -> tip-audit
and this script's owning tests again at the pushed sha.

**The trade-off, written down.** The intermediate merge commits carry **no** green receipt: the
suite runs once at the tip and `tip-audit`/the receipt check read `HEAD` only. A bisect landing on
an intermediate merge can run tests but has no suite receipt to check; `HOWTO-tooling.md`'s
landing section states this caveat. A train of 1 is the single lander and behaves the same; a
train of 0 refuses (exit 2).

**What it cannot see.** A red that only appears when two branches' *tests* interact (the suite at
the tip sees it; the per-branch check does not). A verdict that was earned at another tree
(`review_verdict` cannot see sha currency -- `scripts/reviews.py` owns that ledger). A remote
that moves between the `ls-remote` guard and the `push` (the server refuses a non-fast-forward;
the train never forces). `merge-tree` in `--dry-run` writes tree objects into the object store
(the plan predicts conflicts; no ref, worktree or branch changes).

Exit: 0 train pushed and green at the pushed sha · 1 refused or stopped (named) · 2 NOT MEASURED
(empty list, dirty tree, missing verdict/branch, fetch failed, nothing left to land).

**Commands are injectable.** `Commands` holds one callable per stage (`rederive`, `suite`,
`per_branch`, `floor_check`, `tip_audit`, `own_tests`) and `--suite-cmd`/`--rederive-cmd`/... are
the CLI seam for a test; each returns an exit code and runs with the train tree as its cwd.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive  # noqa: E402  # pyrefly: ignore[missing-import]
import report  # noqa: E402  # pyrefly: ignore[missing-import]
import review_verdict  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

INTEGRATION = "land/final5"
REVIEWS = "harness-local/agent-workflow/reviews"
REFUSED, NOT_MEASURED = 1, 2
Runner = Callable[..., Ran]

#: Every path a mechanical conflict resolution may take, each owned by its writer: the re-derive
#: outputs (`rederive.py`'s constants, `report`'s page, `tip_stamps`'s file) and the suite receipt
#: (rewritten by the tip suite). Anything else is a code conflict and stops the train.
DERIVED = frozenset(
    {
        rederive.CENSUS_JSON,
        rederive.CLI_IMPORTS,
        rederive.PINS,
        f"{report.REPORT_DIR}/{report.MD_NAME}",
        f"{report.REPORT_DIR}/{report.HTML_NAME}",
        str(tip_stamps.STAMPS.relative_to(tip_stamps.ROOT)),
        land_check.RECEIPT,
    }
)

#: The lander's own state page. Every lane writes one at its tip, so 22 of the current 25 queued
#: branches conflict on `STATE.md` the moment they join a train; the train **is** the lander, so
#: it keeps the page (`--ours`) and writes its own at the tip. A conflict beside any other
#: non-derived path still stops the train.
TRAIN_OWNED = frozenset({"STATE.md"})
STATE = "STATE.md"


@dataclass(frozen=True)
class Commands:
    """One callable per stage; each gets the train tree (and the floor sha) and returns an exit."""

    rederive: Callable[[Path], int]
    suite: Callable[[Path], int]
    per_branch: Callable[[Path, str], int]
    floor_check: Callable[[Path, str], int]
    tip_audit: Callable[[Path], int]
    own_tests: Callable[[Path], int]


def _git(root: Path, *args: str, run: Runner = proc.run, timeout: float = 120) -> Ran:
    return run(("git", *args), cwd=root, timeout=timeout)


def default_rederive(tree: Path) -> int:
    """`scripts/rederive.py` at the train tree: the one owner of every generated pin."""
    return proc.run((sys.executable, "scripts/rederive.py"), cwd=tree, timeout=1800).code


def default_suite(tree: Path) -> int:
    """`land_check.run_suite`: the single owner of the suite argv and of the receipt's shape."""
    return land_check.run_suite(tree)


def default_per_branch(tree: Path, base: str) -> int:
    """The diff-scoped half of the floor: owner tests by the diff, then sizes -- each a subset."""
    for argv in (
        (sys.executable, "scripts/verify_changed.py", "--base", base),
        (sys.executable, "scripts/check_sizes.py", "--changed", base),
    ):
        ran = proc.run(argv, cwd=tree, timeout=1800)
        if ran.code != 0:
            print(f"land-train: {(ran.stdout + ran.stderr).strip()[-400:]}", flush=True)
            return ran.code
    return 0


def default_floor_check(tree: Path, base: str) -> int:
    """`land_check.run_checks`: the whole landing floor at the train tip."""
    return land_check.run_checks(base, tree)


def default_tip_audit(tree: Path) -> int:
    """`make tip-audit ARGS=--require-tip`'s argv: the audit's own entry point."""
    return proc.run(
        (sys.executable, "scripts/tip_audit.py", "--require-tip"), cwd=tree, timeout=600
    ).code


def default_own_tests(tree: Path) -> int:
    """The owning tests of this script, at the pushed sha."""
    return proc.run(
        (sys.executable, "-m", "pytest", "scripts/tests/test_land_train.py", "-q"),
        cwd=tree,
        timeout=900,
    ).code


def default_commands() -> Commands:
    return Commands(
        rederive=default_rederive,
        suite=default_suite,
        per_branch=default_per_branch,
        floor_check=default_floor_check,
        tip_audit=default_tip_audit,
        own_tests=default_own_tests,
    )


@dataclass(frozen=True)
class Row:
    """One lane's place in the plan, before anything is merged."""

    lane: str
    sha: str
    verdict: str  # the `review_verdict.check` OK line, or the refusal that stopped the plan
    skipped: bool  # already an ancestor of the floor
    conflicts: tuple[str, ...]  # predicted conflicted paths against the floor


@dataclass(frozen=True)
class Plan:
    """The whole train's refusal or its ordered rows."""

    rows: tuple[Row, ...]
    code: int
    messages: tuple[str, ...]


def flatten(lanes: Iterable[str]) -> list[str]:
    """Split comma/space-bearing arguments into lane names, keeping the first mention's order."""
    names: list[str] = []
    for item in lanes:
        for word in item.replace(",", " ").split():
            if word and word not in names:
                names.append(word)
    return names


def resolve_ref(root: Path, lane: str, run: Runner = proc.run) -> str | None:
    """The commit a lane names: a local branch first, then origin's, then the ref as written."""
    for candidate in (f"refs/heads/{lane}", f"refs/remotes/origin/{lane}", lane):
        ran = _git(root, "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}", run=run)
        if ran.code == 0 and ran.stdout.strip():
            return ran.stdout.strip()
    return None


def review_file(root: Path, lane: str) -> Path:
    """`reviews/<lane>.json`: the lane's basename under the reviews directory (REVIEW.md)."""
    return root / REVIEWS / f"{lane.rsplit('/', 1)[-1]}.json"


def verdict_status(root: Path, lane: str) -> tuple[int, str]:
    """`review_verdict.check` on this lane's file: (0, OK line) or (exit code, refusal)."""
    path = review_file(root, lane)
    try:
        data = review_verdict.load(path)
    except FileNotFoundError:
        return NOT_MEASURED, f"NOT MEASURED: no review verdict for {lane} at {path}"
    except review_verdict.Refused as refused:
        return REFUSED, f"{lane}: {refused.reason}"
    try:
        return 0, review_verdict.check(data)
    except review_verdict.Refused as refused:
        blockers = len(data.get("blockers", []))
        if blockers and refused.reason.startswith("BLOCKED"):
            return REFUSED, f"{lane}: BLOCKED: {blockers} blocker(s): {refused.reason}"
        return REFUSED, f"{lane}: {refused.reason}"


def predicted_conflicts(root: Path, ours: str, theirs: str, run: Runner = proc.run) -> list[str]:
    """The paths `merge-tree` names as conflicted, without touching index or worktree."""
    ran = _git(root, "merge-tree", "--write-tree", "--name-only", ours, theirs, run=run)
    if ran.code != 1:
        return []
    block = ran.stdout.split("\n\n", 1)[0].splitlines()
    return [line.strip() for line in block[1:] if line.strip()]


def plan(
    root: Path,
    lanes: Sequence[str],
    base_sha: str,
    *,
    integration: str = INTEGRATION,
    run: Runner = proc.run,
) -> Plan:
    """Check every lane's verdict before any merge: one refusal refuses the whole train."""
    if not lanes:
        return Plan((), NOT_MEASURED, ("land-train: exit 2 — NOT MEASURED: empty lane list",))
    refused: list[tuple[int, str]] = []
    rows: list[Row] = []
    for lane in lanes:
        canonical = lane.removeprefix("refs/heads/").removeprefix("origin/")
        if canonical == integration:
            refused.append(
                (
                    NOT_MEASURED,
                    f"land-train: exit 2 — NOT MEASURED: refusing {lane}: the integration "
                    "branch cannot land on itself",
                )
            )
            continue
        sha = resolve_ref(root, lane, run)
        if sha is None:
            refused.append(
                (
                    NOT_MEASURED,
                    f"land-train: exit 2 — NOT MEASURED: branch {lane!r} not found in this repo",
                )
            )
            continue
        code, say = verdict_status(root, lane)
        if code != 0:
            leader = "land-train: exit 2 — " if code == NOT_MEASURED else "land-train: refused — "
            refused.append((code, f"{leader}{say}"))
            continue
        merged = _git(root, "merge-base", "--is-ancestor", sha, base_sha, run=run).code == 0
        conflicts = () if merged else tuple(predicted_conflicts(root, base_sha, sha, run))
        rows.append(Row(lane, sha, say, merged, conflicts))
    if refused:
        return Plan(tuple(rows), max(code for code, _ in refused), tuple(msg for _, msg in refused))
    return Plan(tuple(rows), 0, ())


def print_plan(plan_: Plan) -> None:
    """One line per lane: its verdict, skip state, and what its merge will conflict on."""
    for row in plan_.rows:
        where = "skip (already in the base)" if row.skipped else "merge"
        if row.conflicts:
            clashes = ", ".join(
                f"{path}"
                + (
                    " (derived)"
                    if path in DERIVED
                    else " (train-owned)"
                    if path in TRAIN_OWNED
                    else " (NOT derived)"
                )
                for path in row.conflicts
            )
        else:
            clashes = "none"
        print(
            f"land-train: {row.lane} @ {row.sha[:10]} · {where} · {row.verdict} · "
            f"predicted conflicts: {clashes}",
            flush=True,
        )


def changes(tree: Path, run: Runner = proc.run) -> list[str]:
    """The paths `git status --porcelain` reports in the train tree, in its order."""
    ran = _git(tree, "status", "--porcelain", run=run)
    paths: list[str] = []
    for line in ran.stdout.splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path.strip('"'))
    return paths


def _last_line(ran: Ran) -> str:
    lines = [line.strip() for line in (ran.stdout + "\n" + ran.stderr).splitlines() if line.strip()]
    return lines[-1][:240] if lines else f"exit {ran.code}"


def _commit(tree: Path, message: str, run: Runner = proc.run) -> int:
    staged = _git(tree, "add", "-A", run=run)
    if staged.code != 0:
        return staged.code
    return _git(tree, "commit", "-qm", message, run=run).code


def _resolve_derived(tree: Path, conflicted: list[str], run: Runner = proc.run) -> int:
    """Resolve every conflicted path to `--ours` and finish the `--no-ff` merge commit."""
    ours = _git(tree, "checkout", "--ours", "--", *conflicted, run=run)
    if ours.code != 0:
        return ours.code
    added = _git(tree, "add", "--", *conflicted, run=run)
    if added.code != 0:
        return added.code
    return _git(tree, "commit", "--no-edit", "-q", run=run).code


def _rederive_and_commit(tree: Path, message: str, commands: Commands, run: Runner) -> int:
    """Run the re-derive; commit what it rewrote only when every rewritten path is derived."""
    code = commands.rederive(tree)
    if code != 0:
        print(f"land-train: rederive exit {code} at the train tree {tree}", flush=True)
        return code
    touched = changes(tree, run)
    if not touched:
        return 0
    foreign = [path for path in touched if path not in DERIVED]
    if foreign:
        print(
            f"land-train: STOP: rederive touched non-derived {', '.join(foreign)} — a hand "
            f"decision, not a train step (tree {tree})",
            flush=True,
        )
        return REFUSED
    code = _commit(tree, message, run)
    if code != 0:
        print(f"land-train: STOP: could not commit the re-derivation at {tree}", flush=True)
        return REFUSED
    return 0


def _remote_sha(root: Path, remote: str, integration: str, run: Runner) -> str | None:
    """The sha `ls-remote` reports for `refs/heads/<integration>`, or None."""
    ran = _git(root, "ls-remote", remote, f"refs/heads/{integration}", run=run)
    if ran.code != 0:
        return None
    parts = ran.stdout.split()
    return parts[0] if parts else ""


def run(
    root: Path,
    lanes: Iterable[str],
    *,
    base: str | None = None,
    dry_run: bool = False,
    remote: str = "origin",
    integration: str = INTEGRATION,
    commands: Commands | None = None,
    worktree_parent: Path | None = None,
    run_proc: Runner = proc.run,
) -> int:
    """The train: plan, merge in order, one suite at the tip, one fast-forward push."""
    names = flatten(lanes)
    if not names:
        print("land-train: exit 2 — NOT MEASURED: empty lane list", flush=True)
        return NOT_MEASURED
    if land_check.dirty(root, run_proc):
        print(
            "land-train: exit 2 — NOT MEASURED: working tree is dirty; commit first",
            flush=True,
        )
        return NOT_MEASURED
    if not dry_run:
        fetched = _git(root, "fetch", "--quiet", remote, integration, run=run_proc, timeout=300)
        if fetched.code != 0:
            print(
                f"land-train: exit 2 — NOT MEASURED: fetch {remote} {integration} failed: "
                f"{_last_line(fetched)}",
                flush=True,
            )
            return NOT_MEASURED
    basis = base or f"{remote}/{integration}"
    resolved = _git(root, "rev-parse", "--verify", "--quiet", f"{basis}^{{commit}}", run=run_proc)
    if resolved.code != 0 or not resolved.stdout.strip():
        print(
            f"land-train: exit 2 — NOT MEASURED: base {basis!r} is not a commit in this repo",
            flush=True,
        )
        return NOT_MEASURED
    base_sha = resolved.stdout.strip()
    plan_ = plan(root, names, base_sha, integration=integration, run=run_proc)
    print_plan(plan_)
    if plan_.code != 0:
        for message in plan_.messages:
            print(message, flush=True)
        return plan_.code
    if dry_run:
        print("land-train: dry run — no fetch, no worktree, no merge, nothing changed", flush=True)
        return 0
    active = [row for row in plan_.rows if not row.skipped]
    if not active:
        print(
            f"land-train: exit 2 — NOT MEASURED: all {len(names)} lane(s) are already in "
            f"{base_sha[:10]} — nothing to land",
            flush=True,
        )
        return NOT_MEASURED
    cmds = commands or default_commands()
    parent = Path(
        tempfile.mkdtemp(
            prefix="land-train-", dir=str(worktree_parent) if worktree_parent else None
        )
    )
    tree = parent / "tree"
    added = _git(root, "worktree", "add", "--detach", str(tree), base_sha, run=run_proc)
    if added.code != 0:
        print(
            f"land-train: exit 2 — NOT MEASURED: could not open the train worktree: "
            f"{_last_line(added)}",
            flush=True,
        )
        return NOT_MEASURED
    print(f"land-train: train tree {tree}", flush=True)
    for row in active:
        print(f"land-train: merge {row.lane} ({row.sha[:10]})", flush=True)
        merged = _git(tree, "merge", "--no-ff", "--no-edit", "-q", row.sha, run=run_proc)
        if merged.code != 0:
            conflicted = [
                line.strip()
                for line in _git(
                    tree, "diff", "--name-only", "--diff-filter=U", run=run_proc
                ).stdout.splitlines()
                if line.strip()
            ]
            foreign = [path for path in conflicted if path not in DERIVED | TRAIN_OWNED]
            if not conflicted or foreign:
                _git(tree, "merge", "--abort", run=run_proc)
                named = ", ".join(foreign or ["unknown (git reported no conflicted path)"])
                print(
                    f"land-train: STOP at {row.lane}: non-derived conflict in {named} — the "
                    f"train stays at the last good merge ({tree}); a pass-2 lane resolves this",
                    flush=True,
                )
                return REFUSED
            print(
                f"land-train: {row.lane}: derived conflict in {', '.join(conflicted)} — "
                "resolving mechanically, then re-deriving",
                flush=True,
            )
            if _resolve_derived(tree, conflicted, run_proc) != 0:
                print(
                    f"land-train: STOP at {row.lane}: could not commit the derived resolution "
                    f"({tree})",
                    flush=True,
                )
                return REFUSED
            if _rederive_and_commit(
                tree, f"chore(pins): re-derive after resolving {row.lane}", cmds, run_proc
            ):
                print(
                    f"land-train: STOP at {row.lane}: the re-derive refused after the derived "
                    f"resolution ({tree})",
                    flush=True,
                )
                return REFUSED
        code = cmds.per_branch(tree, base_sha)
        if code != 0:
            print(
                f"land-train: STOP at {row.lane}: per-branch proof exit {code} at the train "
                f"tree ({tree})",
                flush=True,
            )
            return REFUSED
    if _rederive_and_commit(tree, "chore(pins): re-derive at the train tip", cmds, run_proc):
        print(f"land-train: STOP at the tip: the re-derive refused ({tree})", flush=True)
        return REFUSED
    if (tree / STATE).exists():
        (tree / STATE).write_text(state_page(active, base_sha), encoding="utf-8")
        if _commit(tree, f"docs(state): land train of {len(active)} lane(s)", run_proc) != 0:
            print(f"land-train: STOP at the tip: could not write {STATE} ({tree})", flush=True)
            return REFUSED
    suite_code = cmds.suite(tree)
    if suite_code != 0:
        print(
            f"land-train: STOP at the tip: suite exit {suite_code} — nothing pushed, no "
            f"receipt committed ({tree})",
            flush=True,
        )
        return REFUSED
    touched = changes(tree, run_proc)
    stray = [path for path in touched if path != land_check.RECEIPT]
    if land_check.RECEIPT not in touched or stray:
        named = ", ".join(stray) if stray else "no receipt"
        print(
            f"land-train: STOP at the tip: the suite left {named} beside the receipt — the "
            f"receipt must land alone ({tree})",
            flush=True,
        )
        return REFUSED
    added = _git(tree, "add", "--", land_check.RECEIPT, run=run_proc)
    committed = _git(
        tree, "commit", "-qm", "chore(receipt): suite green at this tree", run=run_proc
    )
    if added.code != 0 or committed.code != 0:
        print(f"land-train: STOP at the tip: could not commit the receipt ({tree})", flush=True)
        return REFUSED
    floor_code = cmds.floor_check(tree, base_sha)
    if floor_code != 0:
        print(
            f"land-train: STOP at the tip: floor check exit {floor_code} — nothing pushed ({tree})",
            flush=True,
        )
        return REFUSED
    audit_code = cmds.tip_audit(tree)
    if audit_code != 0:
        print(
            f"land-train: STOP at the tip: tip-audit exit {audit_code} — nothing pushed ({tree})",
            flush=True,
        )
        return REFUSED
    remote_sha = _remote_sha(root, remote, integration, run_proc)
    if remote_sha is None:
        print(
            f"land-train: exit 2 — NOT MEASURED: ls-remote {remote} failed — nothing pushed",
            flush=True,
        )
        return NOT_MEASURED
    if remote_sha != base_sha:
        found = remote_sha[:10] or "(absent)"
        print(
            f"land-train: STOP: the remote {remote}/{integration} moved: expected the floor "
            f"{base_sha[:10]}, found {found} — nothing pushed, never forced",
            flush=True,
        )
        return REFUSED
    tip = _git(tree, "rev-parse", "HEAD", run=run_proc).stdout.strip()
    pushed = _git(
        tree, "push", "--quiet", remote, f"HEAD:refs/heads/{integration}", run=run_proc, timeout=300
    )
    if pushed.code != 0:
        print(f"land-train: STOP: push refused: {_last_line(pushed)}", flush=True)
        return REFUSED
    after = _remote_sha(root, remote, integration, run_proc)
    if after != tip:
        print(
            f"land-train: STOP: ls-remote reports {str(after)[:10]}, not the pushed sha "
            f"{tip[:10]} ({tree})",
            flush=True,
        )
        return REFUSED
    for name, check in (("tip-audit", cmds.tip_audit), ("owning tests", cmds.own_tests)):
        code = check(tree)
        if code != 0:
            print(
                f"land-train: STOP: {name} exit {code} at the pushed sha {tip[:10]} ({tree})",
                flush=True,
            )
            return REFUSED
    print(
        f"land-train: green — landed {len(active)} lane(s) at {tip} on {remote}/{integration} "
        f"(train tree {tree})",
        flush=True,
    )
    return 0


def state_page(rows: Sequence[Row], base_sha: str) -> str:
    """The train's own `STATE.md`: the lanes, the floor, and what the receipt on top means."""
    lanes = "\n".join(f"- `{row.lane}` @ `{row.sha[:10]}`" for row in rows)
    return (
        "# Land train — state\n\n"
        f"One train on floor `{base_sha[:10]}`: {len(rows)} reviewed-clean lane(s) merged with "
        "`--no-ff`, one `land-suite` at this tip, receipt committed alone on top of this page.\n\n"
        f"{lanes}\n\n"
        "Next: `make tip-audit ARGS=--require-tip` and `make land-check BASE=<floor>` at the "
        "receipt commit; intermediate merges carry no green receipt (`tip-audit` reads HEAD "
        "only — the bisect caveat in `docs/harness/HOWTO-tooling.md`).\n"
    )


def _shell_cmd(text: str) -> Callable[..., int]:
    """A `--<stage>-cmd` seam: one shell command run in the train tree, its exit code the answer."""

    def call(tree: Path, *_rest: str) -> int:
        return proc.run(("sh", "-c", text), cwd=tree, timeout=3600).code

    return call


def main(
    argv: list[str] | None = None, *, root: Path | None = None, commands: Commands | None = None
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("lanes", nargs="*", help="the ordered lane branches to land")
    parser.add_argument(
        "--base", metavar="REF", help="the floor to build on (default origin/land/final5)"
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan and change nothing")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--integration", default=INTEGRATION)
    parser.add_argument("--worktree-parent", type=Path, help=argparse.SUPPRESS)
    for stage in ("suite", "rederive", "per-branch", "floor", "tip-audit", "own-tests"):
        parser.add_argument(f"--{stage}-cmd", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    cmds = commands or default_commands()
    seams = {
        "suite_cmd": "suite",
        "rederive_cmd": "rederive",
        "per_branch_cmd": "per_branch",
        "floor_cmd": "floor_check",
        "tip_audit_cmd": "tip_audit",
        "own_tests_cmd": "own_tests",
    }
    overridden = {
        field: _shell_cmd(getattr(args, flag))
        for flag, field in seams.items()
        if getattr(args, flag) is not None
    }
    if overridden:
        cmds = Commands(**{**cmds.__dict__, **overridden})
    return run(
        root or ROOT,
        args.lanes,
        base=args.base,
        dry_run=args.dry_run,
        remote=args.remote,
        integration=args.integration,
        commands=cmds,
        worktree_parent=args.worktree_parent,
    )


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
