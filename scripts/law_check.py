#!/usr/bin/env python
"""The law gate: a rule names where it is true, and only artefacts that exist.

`rev-law-2` measured the queue a reader treats as law (§38-65): **12 hold, 10 stale, 6 unverifiable,
1 of 28 mechanically enforced, 25 prose**. The class it named is not "a rule was wrong" - a rule may
be wrong and be corrected. It is:

    **a rule asserts an artefact the tree does not have, and nothing can tell that rule from one
    that landed.** §42 named `make quick`; §49 named a resolver; §60 and §62 named a clamp and a
    `reap` target; §63 named three scripts. None of them exist at the head, and all of them read
    exactly like §54, which does.

A prose rule cannot be falsified, so the gate does not try to judge truth. It judges the two things
a reader needs before they can judge truth themselves, plus the one thing that makes the rest
possible - that every rule says **where** it is true. Four defects, one line each:

1. **no status header.** The first line of a rule must be `LANDED @ <sha>`, `UNMERGED @ <branch>` or
   `PROSE` (§63's own words: "a rule whose code is unmerged says so in its first line"). `WITHDRAWN`
   and `MERGED` are terminal statuses the owner writes when a rule stops being one; nothing below
   them is audited.
2. **a named path that is absent from the tree at HEAD** - unless the rule is `UNMERGED @ <branch>`
   and the path exists on that branch, in which case that is the correct state and this gate
   says so.
3. **a named target (`make foo`) that is in neither `HEAD:Makefile` nor the branch's** - the same
   escape.
4. **a `LANDED @ <sha>` that is not an ancestor of HEAD.** A sha on a branch is `UNMERGED`, and a
   rule that names its own sha must name a true one (§39 measured that distinction for branches).

and **exit 2 on a dirty tree**, because a path that exists only because *you* just created it is not
a fact about the tree: the audit would pass on an uncommitted file and fail on the commit.

What it deliberately does not do
--------------------------------
It does not judge whether a rule is *true* - only that its command exists, its paths exist, and its
sha is real. A rule that says "`make reds` is 97 % of the battery" can be stale and still pass here;
that is `rev-law-2`'s job, and it is a reading, not a check. It also cannot see a **number** (a
count, a size, a time) - §35's "2 lines left" was a number, and no path check would have caught it.
Its limit is stated on its own page rather than discovered later.

Two escapes, both printed so a reader sees them used rather than inferring them:

- `UNMERGED @ <branch>` resolves every absent path and target in the rule **against that branch**,
  so an honest unlanded plan passes and the page says which branch carries it.
- a **struck** name (`~~scripts/x.py~~`) is the author asserting *this is not in the tree* - the
  shape a rule about an absence needs (§46 without it could not name the phantom row it deleted).
  It is printed as `struck`, never silently dropped, so an assertion of absence stays visible.

The changelog is audited where it governs
-----------------------------------------
`docs/harness/STANDARD-CHANGELOG.md` is the delta a lane must read before its first command, so its
paths and targets are audited against the same tree. The two dated pages beside it are the
**record** of what was true then; their paths include artefacts that were never tracked
(`evidence/study/…`), and auditing them against today's tree would redate the past. The page
prints that limit
(`record: N dated pages not audited`) instead of leaving a reader to assume coverage it does not
have.

Exit codes: 0 = each rule's command exists and its sha is real, 1 = at least one of the four
defects, 2 = the tree is dirty (nothing measured). The last stderr line repeats the code as
``law-check: exit <n> - <why>``, because a `make` recipe answers 2 for any failure and the code is
the contract.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `harness.core.proc` is the repo's one proc primitive
sys.path.insert(0, str(ROOT / "scripts"))  # sibling scripts are imported by name, not as a package

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from harness_docs import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    CANONICAL,
    PROMOTED,
)
from law_page import (  # noqa: E402  # pyrefly: ignore[missing-import]
    Rule,
    parse_changelog,
    parse_law,
)

#: The law page, resolved through the same `docs/harness` root `scripts/harness_docs.py` owns.
#: It is **tracked** since 15 Dec (owner decision (A)): the old home was `LAW-QUEUE.md` inside the
#: gitignored `harness-local/agent-workflow/` tree, and this lane found **35 copies of it in 13
#: distinct versions** across the description's 64 worktrees, so this gate went `9 reds, exit 2` to
#: `0 reds, exit 0` depending on which copy it read - a history gate over a file `rm` can remove.
#: One literal for the root, in one module, so moving the standard again is one edit, not a sweep.
LAW_PAGE = str(CANONICAL / "LAW-QUEUE.md")
CHANGELOG_PAGE = str(CANONICAL / "STANDARD-CHANGELOG.md")
ARCHIVE_GLOB = str(CANONICAL / "STANDARD-CHANGELOG-*.md")

EXIT_OK, EXIT_RED, EXIT_DIRTY = 0, 1, 2

#: A path claim: a directory we own, then anything, ending in a name or a slash.
PATH_CLAIM = re.compile(
    r"(?<![\w./@-])"
    r"((?:scripts|harness|docs|backend|frontend|plugins|evidence|harness-local)/[\w.@/-]*[\w/])"
)
#: A bare file name that may still be a claim: resolved only when it is unique in the tree.
BARE_CLAIM = re.compile(
    r"(?<![\w./@-])([A-Za-z_][\w.-]*\.(?:py|md|json|jsonl|toml|ya?ml|sh|svelte|ts|js))(?![:\w])"
)
#: Names that live at the repository root and are never written with a directory.
ROOT_FILES = frozenset(
    {"Makefile", "conftest.py", "pyproject.toml", "compose.yaml", "alembic.ini", "openapi.json"}
)

#: `make foo` is a claim only inside a code span, or when the name cannot be an English word.
CODE_SPAN = re.compile(r"`([^`\n]+)`")
MAKE_IN_SPAN = re.compile(r"(?<![\w./-])make\s+([a-z][a-z0-9-]*)")
MAKE_UNSPACED = re.compile(r"(?<![\w./-])make\s+([a-z][a-z0-9]*[-_][a-z0-9-]*)")
#: A struck name is an assertion of absence, not a claim of presence.
STRUCK = re.compile(r"~~([^~\n]+)~~")

MAKEFILE_TARGET = re.compile(r"(?m)^([A-Za-z][\w.-]*)\s*:(?!=)")


class Repo:
    """One git checkout, asked about refs. Every answer is cached: the page asks once per ref."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._trees: dict[str, frozenset[str]] = {}
        self._targets: dict[str, frozenset[str]] = {}

    def git(self, *args: str) -> proc.Ran:
        """One git command through the repo's own runner: a missing `git` is a refusal, not a crash
        (§64's third defect), and our timeout is `proc.TIMEOUT` rather than a child's code."""
        return proc.run(["git", *args], cwd=self.root, timeout=60)

    def out(self, *args: str) -> str:
        return self.git(*args).stdout

    def resolve(self, ref: str) -> str | None:
        """The full sha of `ref`, or None when the ref does not exist."""
        answer = self.git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        return answer.stdout.strip() or None

    def name(self, ref: str) -> str:
        """`ref` as this checkout can reach it: a rule says `land/protect`, a clone may hold only
        `origin/land/protect`. A branch name is written once in the law and resolved here, so the
        status does not depend on whose clone is reading it."""
        if self.resolve(ref) is not None:
            return ref
        for candidate in (f"origin/{ref}", f"refs/remotes/{ref}"):
            if self.resolve(candidate) is not None:
                return candidate
        return ref

    def tree(self, ref: str) -> frozenset[str]:
        """Every path in `ref`'s tree, read once. An absent ref is an empty tree, never a pass."""
        if ref not in self._trees:
            text = self.out("ls-tree", "-r", "--name-only", self.name(ref))
            self._trees[ref] = frozenset(text.split())
        return self._trees[ref]

    def targets(self, ref: str) -> frozenset[str]:
        """The target names `ref:Makefile` declares. `:=` assignments are not targets."""
        if ref not in self._targets:
            text = self.out("show", f"{self.name(ref)}:Makefile")
            names = {m.group(1) for m in MAKEFILE_TARGET.finditer(text)}
            self._targets[ref] = frozenset(names)
        return self._targets[ref]

    def is_ancestor(self, sha: str, head: str) -> bool:
        return self.git("merge-base", "--is-ancestor", sha, head).code == 0

    def has_path(self, sha: str, path: str) -> bool:
        """Does `sha`'s **tree** carry `path`? §63: the sha must carry what the rule names, not
        merely be an ancestor of it - `6d503521b` had no `scripts/law_check.py` and certified 11
        rules at once."""
        return self.git("cat-file", "-e", f"{sha}:{path}").code == 0

    def dirty(self) -> list[str]:
        """Tracked or untracked changes, either of which makes the audit a claim about a hybrid."""
        answer = self.git("status", "--porcelain")
        return [line for line in answer.stdout.splitlines() if line.strip()]


def basenames(tree: frozenset[str]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for path in tree:
        index.setdefault(os.path.basename(path), []).append(path)
    return index


def unique_path(claim: str, tree: frozenset[str]) -> str:
    """The path a bare name denotes in `tree`: the one file with that name, or the name itself."""
    found = basenames(tree).get(claim, [])
    return found[0] if "/" not in claim and len(found) == 1 else claim


@dataclass
class Finding:
    """One red: the rule, what is wrong, and the smallest fix a person can make."""

    where: str
    number: int
    title: str
    detail: str
    fix: str

    def line(self) -> str:
        return f"  RED  {self.where:<46} §{self.number:<3} {self.detail}\n       fix: {self.fix}"


@dataclass
class Note:
    """One `ok` line: an escape used correctly, printed so the reader sees it rather than
    guesses."""

    text: str


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    rules: int = 0
    audited_paths: int = 0
    audited_targets: int = 0
    struck: int = 0
    landed: int = 0
    unmerged: int = 0
    prose: int = 0
    dated: int = 0
    terminal: int = 0
    archives: int = 0
    page_rules: int = 0
    changelog: int = 0
    page_bytes: int = 0
    page_rank: int = 0
    promoted: int = 0
    median_bytes: int = 0
    law_absent: bool = False


def strip_struck(text: str) -> tuple[str, list[str]]:
    """Remove struck names, returning them: they are assertions of absence, so they are not
    checked."""
    struck: list[str] = []

    def take(match: re.Match[str]) -> str:
        struck.append(match.group(1).strip())
        return " "

    return STRUCK.sub(take, text), struck


def path_claims(text: str, tree: frozenset[str]) -> set[str]:
    """Every path this text claims. A bare name counts only when the tree holds exactly one of it.

    A name in two places (`ops.py`, `facts.py`, both real and both live) names no path a reader
    could
    open, so treating it as a claim would red a rule that is right. Zero places is a claim that
    fails;
    two or more is ambiguity, and this gate does not invent the missing directory for it.
    """
    index = basenames(tree)
    claims = {found.rstrip("/.") for found in PATH_CLAIM.findall(text)}
    for name in BARE_CLAIM.findall(text):
        # Zero places is a claim that fails and one place is the file the rule means; two or more is
        # ambiguity (`ops.py`, `facts.py` are both live twice) and this gate does not pick one.
        if name in ROOT_FILES or len(index.get(name, [])) <= 1:
            claims.add(name)
    return {claim for claim in claims if claim}


def target_claims(text: str) -> set[str]:
    """`make foo` inside a code span, plus any bare name shaped like a target (a hyphen or `_`).

    Bare `make it`, `make one`, `make the` are English and would red every rule that reads well; a
    name that cannot be prose is unambiguous, and every real claim in this queue is backticked
    anyway.
    """
    claims: set[str] = set()
    for span in CODE_SPAN.findall(text):
        claims |= set(MAKE_IN_SPAN.findall(span))
    claims |= set(MAKE_UNSPACED.findall(text))
    return claims


def missing_paths(claims: set[str], tree: frozenset[str]) -> list[str]:
    index = basenames(tree)
    missing = []
    for claim in sorted(claims):
        if claim in ROOT_FILES or claim in tree:
            continue
        if any(path.startswith(claim + "/") for path in tree):
            continue
        if "/" not in claim and len(index.get(claim, [])) == 1:
            continue
        missing.append(claim)
    return missing


def check_rule(rule: Rule, repo: Repo, head: str, report: Report) -> None:
    """The four defects for one rule, appended to the report."""
    where, number, title = rule.where, rule.number, rule.title
    body, struck = strip_struck(rule.body)
    report.struck += len(struck)
    tree = repo.tree(head)
    for name in struck:
        probe = name.strip().strip("`").strip().rstrip("/")
        if probe in tree or any(path.startswith(f"{probe}/") for path in tree):
            report.findings.append(
                Finding(
                    where,
                    number,
                    title,
                    f"struck name is at {head}: {probe}",
                    "un-strike it: the rule asserts an absence the tree contradicts",
                )
            )
            continue
        report.notes.append(Note(f"  ok   {where:<46} struck name, asserted absent: {name}"))

    status = rule.status
    if status is None:
        # Keep auditing: the header is one defect, and the path it would have excused is another.
        # A page that stopped at the first defect per rule would hide §42's absent target behind the
        # missing header that made §42 legal to read in the first place.
        report.findings.append(
            Finding(
                where,
                number,
                title,
                f"no status header (§{number} {title[:44]})",
                "add a status header: LANDED @ <sha>, UNMERGED @ <branch> or PROSE",
            )
        )
    elif status.kind == "terminal":
        report.terminal += 1
        return
    elif status.kind == "prose":
        report.prose += 1
    elif status.kind == "landed":
        report.landed += 1
    elif status.kind == "unmerged":
        report.unmerged += 1
    else:  # dated: a changelog entry under a dated block
        report.dated += 1

    if status is not None and status.kind == "landed" and not repo.is_ancestor(status.value, head):
        exists = repo.resolve(status.value) is not None
        branch = branch_containing(repo, status.value) if exists else ""
        report.findings.append(
            Finding(
                where,
                number,
                title,
                f"LANDED @ {status.value} is not an ancestor of {head}"
                + ("" if exists else " (and is not a commit in this repository)"),
                f"mark UNMERGED @ {branch}" if branch else "delete the rule",
            )
        )

    branch = status.value if status is not None and status.kind == "unmerged" else ""
    branch_tree = repo.tree(branch) if branch else frozenset()
    branch_targets = repo.targets(branch) if branch else frozenset()
    # A clone that lacks the branch cannot resolve the escape. That is a fact about the clone, and
    # saying it is the difference between "this rule lies" and "your checkout cannot see the branch"
    # -- the distinction §63 asks for, applied to the gate's own message.
    unseen = (
        f" (declared branch {branch} is not in this clone)" if branch and not branch_tree else ""
    )

    claims = path_claims(body, tree)
    report.audited_paths += len(claims)
    missing = set(missing_paths(claims, tree))
    if status is not None and status.kind == "landed":
        # §63 both ways: an ancestor is not enough, the sha's **tree** must carry the path, or a
        # rule can name an artefact that did not exist when it claims to have been true.
        for path in sorted(claims - missing):
            real = unique_path(path, tree)
            if not repo.has_path(status.value, real):
                report.findings.append(
                    Finding(
                        where,
                        number,
                        title,
                        f"NOT PRESENT AT {status.value}: {real}",
                        "move the pin to the commit that added it: "
                        f"`git log --diff-filter=A --format=%h -- {real}`",
                    )
                )
    for path in sorted(missing):
        if branch and not missing_paths({path}, branch_tree):
            report.notes.append(
                Note(f"  ok   {where:<46} {path} absent at {head}, present on {branch} (UNMERGED)")
            )
            continue
        elsewhere = present_on(repo, path)
        report.findings.append(
            Finding(
                where,
                number,
                title,
                f"path {path} is absent from the tree at {head}{unseen}",
                f"mark UNMERGED @ {elsewhere}" if elsewhere else "delete the rule",
            )
        )

    targets = target_claims(body)
    report.audited_targets += len(targets)
    for target in sorted(targets):
        if target in repo.targets(head):
            continue
        if branch and target in branch_targets:
            report.notes.append(
                Note(f"  ok   {where:<46} make {target} absent at {head}, on {branch} (UNMERGED)")
            )
            continue
        elsewhere = target_branch(repo, target)
        report.findings.append(
            Finding(
                where,
                number,
                title,
                f"make target {target} is in neither {head}:Makefile nor a declared "
                f"branch's{unseen}",
                f"mark UNMERGED @ {elsewhere}" if elsewhere else "delete the rule",
            )
        )

    # §79's other direction: the escape only ever forgives an absence, so a branch status over a
    # rule whose every named path and target is already at HEAD is a claim weaker than the tree.
    if (
        branch
        and branch_tree
        and claims
        and not missing
        and all(target in repo.targets(head) for target in targets)
    ):
        report.findings.append(
            Finding(
                where,
                number,
                title,
                f"UNMERGED @ {branch} is an under-claim: every path it names is at {head}",
                "mark LANDED @ the commit that added the last of them",
            )
        )


#: Ref namespaces worth searching for a branch-correct fix. Tags name a past state, not a branch.
BRANCH_REFS = ("refs/heads", "refs/remotes")


def _ref_tips(repo: Repo) -> list[str]:
    """Every branch tip, remote included, shortest name first so a fix line names `lane/x`."""
    text = repo.out("for-each-ref", "--format=%(refname)", *BRANCH_REFS)
    refs = sorted((line.strip() for line in text.splitlines() if line.strip()), key=len)
    return [ref.removeprefix("refs/heads/").removeprefix("refs/remotes/") for ref in refs]


def present_on(repo: Repo, path: str) -> str:
    """The shortest branch whose tip carries `path`, or "" when no branch does."""
    for ref in _ref_tips(repo):
        if path in repo.tree(ref):
            return ref
    return ""


def branch_containing(repo: Repo, sha: str) -> str:
    """The shortest branch whose history contains `sha`, or "" when the commit is on no branch."""
    text = repo.out("for-each-ref", "--contains", sha, "--format=%(refname)", *BRANCH_REFS)
    names = sorted(
        (
            line.strip().removeprefix("refs/heads/").removeprefix("refs/remotes/")
            for line in text.splitlines()
            if line.strip()
        ),
        key=len,
    )
    return names[0] if names else ""


def target_branch(repo: Repo, target: str) -> str:
    """The shortest branch whose Makefile declares `target`, or "" when none does."""
    for ref in _ref_tips(repo):
        if target in repo.targets(ref):
            return ref
    return ""


def audit(root: Path, head: str = "HEAD", allow_dirty: bool = False) -> Report:
    """One pass over the law and the live changelog. No writes, no network, no model."""
    repo = Repo(root)
    report = Report()
    law_page = root / LAW_PAGE
    if not law_page.exists():
        # The page is **tracked** since 15 Dec, so it is in every checkout: an absent one is a
        # broken tree or a path nobody updated, never the ordinary state of a clone. That is NOT a
        # pass either - no page means nothing measured, and a gate that prints green on nothing is
        # the defect it exists to catch.
        report.law_absent = True
        return report
    law_text = law_page.read_text(encoding="utf-8")
    rules = parse_law(law_text, LAW_PAGE)
    report.page_rules = len(rules)
    # The TL;DR's number is a claim like the status header: `43 rules` over 44 headings is the page
    # certifying itself by a word (the same failure §77 names about `PROSE`).
    declared = re.search(r"(?m)^\*\*TL;DR:\*\*\s*(\d+)\s+rules", law_text)
    if declared and int(declared.group(1)) != len(rules):
        count = len(rules)
        report.findings.append(
            Finding(
                LAW_PAGE,
                0,
                "TL;DR",
                f"TL;DR says {declared.group(1)} rules, the page has {count}",
                f"change the TL;DR to {count} rule{'s' if count != 1 else ''}",
            )
        )
    # §81 at the page's own altitude: its size, its rank among the promoted pages, and their median,
    # so a reader sees the growth instead of being told to keep it down. No ceiling: that is a law.
    weight = sorted(
        (root / CANONICAL / f"{name}.md").stat().st_size
        for name in PROMOTED
        if (root / CANONICAL / f"{name}.md").is_file()
    )
    report.page_bytes, report.promoted = len(law_text.encode()), len(weight)
    stated = report.page_bytes in weight
    report.page_rank = len(weight) - weight.index(report.page_bytes) if stated else 0
    report.median_bytes = int(median(weight)) if weight else 0
    page = root / CHANGELOG_PAGE
    if page.exists():
        changelog = parse_changelog(page.read_text(encoding="utf-8"), CHANGELOG_PAGE)
        report.changelog = len(changelog)
        rules += changelog
    report.archives = len(list(root.glob(ARCHIVE_GLOB)))
    for rule in rules:
        check_rule(rule, repo, head, report)
    report.rules = len(rules)
    return report


def _k(number: int) -> str:
    """A byte count a reader can compare at a glance: `43 593`, never `43593`."""
    return f"{number:,}".replace(",", " ")


def summary(report: Report) -> str:
    """The one line a reader keeps: what was audited, and the tally a report can be held to."""
    return (
        f"{report.page_rules} rules here · {report.changelog} dated changelog · "
        f"{report.rules} audited · {report.landed} LANDED · {report.unmerged} UNMERGED · "
        f"{report.prose} PROSE · {report.terminal} terminal · "
        f"{report.audited_paths} path(s) · {report.audited_targets} target(s) · "
        f"{report.struck} struck · {len(report.findings)} red(s) · "
        f"page {_k(report.page_bytes)} B, rank {report.page_rank} of {report.promoted} promoted "
        f"pages, median {_k(report.median_bytes)} B · "
        f"record: {report.archives} dated page(s) not audited"
    )


LEGEND = (
    "0 every rule states where it is true and names artefacts that exist · "
    "1 a rule with no status header, an absent path or target, a sha that is not an ancestor or "
    "does not carry what the rule names, a struck name the tree has, or an unused UNMERGED · "
    "2 dirty tree, or no law page in this checkout: nothing measured"
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scripts/law_check.py",
        description="Red when a rule of the law names an artefact the tree does not have.",
    )
    parser.add_argument(
        "--head", default="HEAD", help="the ref the law is read against (default HEAD)"
    )
    parser.add_argument(
        "--allow-dirty", action="store_true", help="read a dirty tree (a lane; never a landing)"
    )
    parser.add_argument("--quiet", action="store_true", help="summary line only")
    args = parser.parse_args(argv)

    root = ROOT
    repo = Repo(root)
    if not args.allow_dirty:
        dirty = repo.dirty()
        if dirty:
            print(
                f"law-check: exit {EXIT_DIRTY} - tree is dirty, nothing measured", file=sys.stderr
            )
            for line in dirty[:5]:
                print(f"  {line}", file=sys.stderr)
            return EXIT_DIRTY

    report = audit(root, head=args.head, allow_dirty=args.allow_dirty)
    if report.law_absent:
        print(
            f"law-check: exit {EXIT_DIRTY} - NOT MEASURED: {LAW_PAGE} is not in this checkout "
            "(it is tracked: an absent law page is a broken tree, never a clean clone - "
            "check `git ls-files docs/harness/`)",
            file=sys.stderr,
        )
        return EXIT_DIRTY
    if not args.quiet:
        for note in report.notes:
            print(note.text)
    for finding in report.findings:
        print(finding.line())
    print(summary(report))
    if report.findings:
        print(
            f"law-check: exit {EXIT_RED} - {len(report.findings)} defect(s) in rules that "
            "name what is not there"
        )
        return EXIT_RED
    print(f"law-check: exit {EXIT_OK} - every rule says where it is true, and its artefacts exist")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
