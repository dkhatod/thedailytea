"""Cut the branch into three review stacks, and prove the cut lost nothing.

283 commits in one diff is not a review, it is a submission — but a hand-made split rots the moment
the next lane lands, which is why this is generated rather than edited. The cut is **by the question
a reviewer asks**, not by directory:

1. `stack/1-harness` — *does every gate say what it measured, whose red it is, and what it cannot
   see?* The instruments, the gates, and the docs that bind them.
2. `stack/2-lake` — *is the evidence store's contract kept — schema, migrations, export, exit
   codes?* The ground truth a merge is judged against.
3. `stack/3-art` — *does the page read well, and does the flow explain every gap it leaves?* The
   paper: flow, composition, reader, frontend.

A directory split is the wrong shape because one directory answers all three questions: `scripts/`
holds the gates (`static_delta.py`) *and* the composition experiments (`engine_ab*`),
`backend/tests/` holds the store's schema invariants *and* 130 page tests. A reviewer reads one
stack top to bottom and stops asking the other two questions; that is what makes 283 commits a
review instead of a diff.

`scripts/stack_rules.json` says which question each path answers. This tool replays the branch's own
commits, oldest first, as per-stack slices on top of the base:

    make pr-stack                    # classify, count, print the plan — writes nothing
    make pr-stack ARGS=--apply       # (re)build stack/1-harness .. stack/3-art
    make pr-stack ARGS=--paths       # every changed file and the stack that answers for it
    uv run python scripts/pr_stack.py --apply --base origin/main

Four properties, each checked rather than promised:

1. **Nothing is lost.** The last stack's tree must equal the branch tip's, file for file.
2. **Nothing bleeds.** Stack *k* may not touch a file that belongs to stack *k+1*: a reviewer of
   stack 1 sees only stack 1.
3. **A path no rule names fails loudly.** Printed, exit 3. A split that silently drops a change
   while still looking green is the one failure this tool exists to prevent.
4. **History, not a squash.** Each stack is built from the original commits, oldest first, keeping
   their messages, authors and dates, with `Slice of <sha>.` appended so any commit here traces back
   to the commit it came from. A commit that touches two stacks becomes one slice commit in each;
   a commit that touches only other stacks is skipped, not emptied.

Rules are first-match-wins, in file order, and `*` stops at `/` (`**` recurses) — so the file is
read top to bottom like a `.gitignore`, and a rule an earlier rule already answers for is reported
as shadowed instead of going quietly dead (exit 3).

Exit codes: 0 both proofs hold on a non-empty cut · 1 a proof failed, including a cut that measured
nothing · 3 the rules cannot answer (an unmapped path, a shadowed rule, an unknown stack) · 4 git
refused. `--check` calls git to read and never writes: no ref, no worktree, no index of yours.

`--apply` writes with plumbing only — `read-tree`, `update-index`, `write-tree`, `commit-tree` into
a temporary `GIT_INDEX_FILE`, then `update-ref` — so it is safe to run from a lane's own checkout:
no files move, and your working tree and current branch are never touched. It is idempotent: the
same commits produce the same tree, the same author dates and therefore the same shas, so
re-running it after a rebase restates the three branches in place.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    # Read as a script *and* imported by a test: `harness.core` must resolve either way. A
    # script that runs under a runner is not the same as a script run directly.
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT

RULES = ROOT / "scripts" / "stack_rules.json"

#: What a slice commit says, so a reviewer can always walk back to the unsplit commit.
TRAILER = "Slice of {sha}."

OK = 0
REFUTED = 1
UNMAPPED = 3
GIT_REFUSED = 4

#: A repeatable cut needs the original author's stamp, not the wall clock: `commit-tree` reads
#: these.
STAMP = "%an%x00%ae%x00%aI%x00%cn%x00%ce%x00%cI%x00%B"


@dataclass(frozen=True)
class Stack:
    """One reviewer's question, and the branch that answers it."""

    id: str
    branch: str
    title: str
    question: str


@dataclass(frozen=True)
class Rule:
    """One glob and the stack that answers for it: the first rule matching a path decides it."""

    pattern: str
    stack: str

    @property
    def sample(self) -> str:
        """A path this pattern certainly matches: finds a rule an earlier rule has shadowed."""
        return self.pattern.replace("**", "x/y").replace("*", "x")


@dataclass(frozen=True)
class Change:
    """One file in one commit: its status (A, M, T, D), the mode and blob it becomes."""

    status: str
    path: str
    mode: str
    blob: str


class GitRefused(RuntimeError):
    """git said no; the message is git's own, not ours."""


def run(
    cmd: Sequence[str],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    stdin: str | None = None,
) -> proc.Ran:
    """One process, its output captured, its exit code reported rather than raised.

    `cwd` defaults to the repository root rather than to whatever directory the caller is
    sitting in, and it is read at call time so a probe can point this module at another tree.
    """
    return proc.run(cmd, cwd=cwd or ROOT, env=env, input=stdin)


def git(*args: str, env: Mapping[str, str] | None = None, stdin: str | None = None) -> str:
    """One git call, its stdout, or a refusal that says what git said."""
    done = run(("git", "-c", "core.quotePath=false", *args), env=env, stdin=stdin)
    if done.code != 0:
        raise GitRefused(f"git {args[0]} exited {done.code}: {done.stderr.strip()}")
    return done.stdout


def load_rules(path: Path) -> tuple[tuple[Stack, ...], tuple[Rule, ...]]:
    raw = json.loads(path.read_text())
    stacks = tuple(Stack(**row) for row in raw["stacks"])
    rules = tuple(Rule(pattern, stack) for pattern, stack in raw["rules"])
    return stacks, rules


def stack_of(path: str, rules: Sequence[Rule]) -> str | None:
    """The first rule that names this path, or None. Order is the only precedence there is."""
    for rule in rules:
        if PurePosixPath(path).full_match(rule.pattern):
            return rule.stack
    return None


def shadowed(rules: Sequence[Rule]) -> list[tuple[Rule, Rule]]:
    """Rules an earlier rule already answers for: intent that reads as a decision and is not one."""
    found: list[tuple[Rule, Rule]] = []
    for index, rule in enumerate(rules):
        for earlier in rules[:index]:
            if PurePosixPath(rule.sample).full_match(earlier.pattern):
                found.append((rule, earlier))
                break
    return found


def classify(paths: Sequence[str], rules: Sequence[Rule]) -> tuple[dict[str, list[str]], list[str]]:
    """Group paths by stack, and name every path no rule claims."""
    groups: dict[str, list[str]] = {}
    unmapped: list[str] = []
    for path in paths:
        stack = stack_of(path, rules)
        if stack is None:
            unmapped.append(path)
        else:
            groups.setdefault(stack, []).append(path)
    return groups, unmapped


def changed_paths(base: str) -> list[str]:
    """Every path the base does not have at this tip: the list the cut must account for."""
    out = git("diff", "--name-only", "--no-renames", base, "HEAD")
    return [line for line in out.splitlines() if line]


def history(base: str) -> list[tuple[str, list[Change]]]:
    """The branch's own commits, oldest first, each with the files it changed.

    One `git log` rather than one call per commit: 283 commits cost one process, and the raw form
    carries the mode and blob each change becomes, so the replay needs no second lookup.
    """
    out = git(
        "log",
        "--reverse",
        "--no-merges",
        "--raw",
        "--no-abbrev",
        "--no-renames",
        "--format=%x00%H",
        f"{base}..HEAD",
    )
    commits: list[tuple[str, list[Change]]] = []
    for line in out.splitlines():
        if line.startswith("\0"):
            commits.append((line[1:].strip(), []))
        elif line.startswith(":") and commits:
            meta, _, path = line.partition("\t")
            _old_mode, new_mode, _old, new, status = meta[1:].split()
            commits[-1][1].append(Change(status, path, new_mode, new))
    return commits


def slices(
    changes: Sequence[Change], stack: str, rules: Sequence[Rule]
) -> tuple[list[Change], list[Change]]:
    """This commit's changes that belong to one stack, as (writes, deletions)."""
    mine = [change for change in changes if stack_of(change.path, rules) == stack]
    return [change for change in mine if change.status != "D"], [
        change for change in mine if change.status == "D"
    ]


def _stamped(sha: str, env: Mapping[str, str]) -> tuple[str, dict[str, str]]:
    """The original commit's message and stamp, so the slice is the same commit with fewer files."""
    name, email, authored, cname, cemail, committed, body = git(
        "log", "-1", f"--format={STAMP}", sha
    ).split("\0")
    message = f"{body.rstrip()}\n\n{TRAILER.format(sha=sha)}\n"
    return message, {
        **env,
        "GIT_AUTHOR_NAME": name,
        "GIT_AUTHOR_EMAIL": email,
        "GIT_AUTHOR_DATE": authored,
        "GIT_COMMITTER_NAME": cname,
        "GIT_COMMITTER_EMAIL": cemail,
        "GIT_COMMITTER_DATE": committed,
    }


def replay(
    stack: Stack,
    base: str,
    commits: Sequence[tuple[str, list[Change]]],
    rules: Sequence[Rule],
    tmpdir: Path,
) -> tuple[str, int]:
    """Build `stack.branch` from `base` by applying each commit's own slice. Returns (tip, made)."""
    env = {**os.environ, "GIT_INDEX_FILE": str(tmpdir / f"index-{stack.id}")}
    tip = git("rev-parse", base).strip()
    git(
        "read-tree", tip, env=env
    )  # once: the index carries the stack's tree forward commit by commit
    made = 0
    for sha, changes in commits:
        writes, deletions = slices(changes, stack.id, rules)
        if not writes and not deletions:
            continue
        if writes:
            entries = "".join(f"{change.mode} {change.blob}\t{change.path}\n" for change in writes)
            git("update-index", "--index-info", env=env, stdin=entries)
        if deletions:
            git(
                "update-index",
                "--force-remove",
                "--",
                *[change.path for change in deletions],
                env=env,
            )
        tree = git("write-tree", env=env).strip()
        if tree == git("rev-parse", f"{tip}^{{tree}}").strip():
            continue  # the slice changed nothing this stack had: no empty commit
        message, stamp = _stamped(sha, env)
        tip = git("commit-tree", tree, "-p", tip, env=stamp, stdin=message).strip()
        made += 1
    git("update-ref", f"refs/heads/{stack.branch}", tip)
    return tip, made


def _diff(left: str, right: str, paths: Sequence[str] | None = None) -> list[str]:
    args = ["diff", "--name-only", left, right]
    if paths:
        args += ["--", *paths]
    return [line for line in git(*args).splitlines() if line]


def check(
    stacks: Sequence[Stack],
    groups: Mapping[str, list[str]],
    branches: Mapping[str, str],
    base: str,
) -> list[str]:
    """The two proofs. Returns the failures, each phrased so it names what to fix."""
    failures: list[str] = []
    order = [stack.id for stack in stacks]
    for index, stack_id in enumerate(order):
        branch = branches[stack_id]
        own = groups.get(stack_id, [])
        later = [path for other in order[index + 1 :] for path in groups.get(other, [])]
        try:
            lost = _diff(branch, "HEAD", own) if own else []
            bled = _diff(branch, base, later) if later else []
        except GitRefused as refused:
            failures.append(f"{branch}: no branch to compare — {refused}")
            continue
        if lost:
            failures.append(
                f"{branch} lost {len(lost)} of its own file(s) from HEAD, e.g. {lost[0]}"
            )
        if bled:
            failures.append(
                f"{branch} touches {len(bled)} file(s) that belong to a later stack, e.g. {bled[0]}"
            )
    last = branches[order[-1]]
    try:
        differs = _diff(last, "HEAD")
    except GitRefused as refused:
        return [*failures, f"{last}: no branch to compare — {refused}"]
    if differs:
        failures.append(
            f"{last} is not the branch tip: {len(differs)} file(s) differ, e.g. {differs[0]}"
        )
    return failures


def _report_unanswerable(stacks: Sequence[Stack], rules: Sequence[Rule]) -> list[str]:
    """Defects in the rules data itself, before any path is classified."""
    known = {stack.id for stack in stacks}
    problems = [
        f"stack_rules.json names unknown stack {rule.stack!r} for {rule.pattern!r}"
        for rule in rules
        if rule.stack not in known
    ]
    problems += [
        f"shadowed rule {rule.pattern!r} → {rule.stack}: {earlier.pattern!r} → {earlier.stack} "
        "above it already answers for every path it names"
        for rule, earlier in shadowed(rules)
    ]
    return problems


def _subject(sha: str) -> str:
    """The source commit's subject, so the plan reads without a second command."""
    return git("log", "-1", "--format=%s", sha).strip()[:90]


def _print_plan(
    stacks: Sequence[Stack],
    groups: Mapping[str, list[str]],
    commits: Sequence[tuple[str, list[Change]]],
    rules: Sequence[Rule],
) -> dict[str, int]:
    """Per stack: its files, its slice commits, the first and last source commit, its question."""
    counts: dict[str, int] = {}
    for stack in stacks:
        everything = [(sha, *slices(changes, stack.id, rules)) for sha, changes in commits]
        shaped = [row for row in everything if row[1] or row[2]]
        counts[stack.id] = len(shaped)
        print(f"\n{stack.branch}  {stack.title}")
        print(f"    files {len(groups.get(stack.id, [])):>3} · commits {len(shaped):>3}")
        print(f"    asks: {stack.question}")
        if shaped:
            print(f"    first: {shaped[0][0][:8]} {_subject(shaped[0][0])}")
            print(f"    last:  {shaped[-1][0][:8]} {_subject(shaped[-1][0])}")
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--base", default="origin/main", help="what the stack is cut from (default origin/main)"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="print the classification and the plan; writes nothing (the default)",
    )
    parser.add_argument(
        "--apply", action="store_true", help="create or reset the three branches (writes refs)"
    )
    parser.add_argument(
        "--paths", action="store_true", help="print every changed file and its stack"
    )
    args = parser.parse_args(argv)
    if args.apply and args.paths:
        parser.error("--apply and --paths do different things; run them one at a time")
    try:
        return _cut(args)
    except GitRefused as refused:
        print(f"git refused: {refused}", file=sys.stderr)
        return GIT_REFUSED


def _cut(args: argparse.Namespace) -> int:
    stacks, rules = load_rules(RULES)
    order = [stack.id for stack in stacks]
    problems = _report_unanswerable(stacks, rules)
    if problems:
        print("stack_rules.json cannot answer:")
        for problem in problems:
            print(f"  {problem}")
        return UNMAPPED

    paths = changed_paths(args.base)
    if not paths:
        print(f"{args.base}..HEAD changes nothing: there is no stack to cut, and nothing proved.")
        return REFUTED
    groups, unmapped = classify(paths, rules)
    if unmapped:
        print(f"{len(unmapped)} changed file(s) no rule in scripts/stack_rules.json names:")
        for path in unmapped:
            print(f"  {path}")
        print("Add a rule (first match wins): a split that drops a file is worse than unsplit.")
        return UNMAPPED

    print(f"base {args.base} · {len(paths)} changed files · 0 unmapped")
    print(f"rules: {len(rules)} in scripts/stack_rules.json, 0 shadowed")
    if args.paths:
        for stack in order:
            print(f"# {stack}")
            for path in groups.get(stack, []):
                print(f"  {path}")
        return OK

    commits = history(args.base)
    counts = _print_plan(stacks, groups, commits, rules)
    sliced = sum(counts.values())
    trailer = TRAILER.format(sha="<sha>")
    print(f"\nplan: {len(commits)} commits, oldest first, each one's own files applied as a slice")
    print(f'      keeping its message, ending with "{trailer}" — {sliced} slices over the stacks')
    if not args.apply:
        print(
            "check only, nothing written · --apply builds the branches · --paths lists the stacks"
        )
        return OK

    branches = {stack.id: stack.branch for stack in stacks}
    # Stacked, not parallel: each stack is built on the one before it, so a reviewer of stack 1
    # sees only stack 1 and the last stack still equals the branch tip.
    origin = args.base
    with tempfile.TemporaryDirectory(prefix="pr-stack-") as tmp:
        for stack in stacks:
            tip, made = replay(stack, origin, commits, rules, Path(tmp))
            print(f"applied {stack.branch:<16} {made:>3} commit(s) · tip {tip[:8]}")
            origin = tip
    failures = check(stacks, groups, branches, args.base)
    if failures:
        print("\nSPLIT PROOF FAILED:")
        for failure in failures:
            print(f"  {failure}")
        return REFUTED
    last = branches[order[-1]]
    print(f"\nproof: {last} == HEAD file for file, no stack touches a later stack's files")
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
