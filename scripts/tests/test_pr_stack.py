"""The split's own falsifiers (`scripts/pr_stack.py`).

A review split earns its place only if each of these is true, and each runs here against a
scratch repository with three fake stacks, real commits and real branches:

- **the rules decide, and order is the only precedence.** A specific rule above a general one
  wins; a rule an earlier rule already answers for is reported instead of going quietly dead.
- **an unmapped path is named, not dropped.** Exit 3, the path printed: a split that silently
  loses a file still looks green, which is the one failure this tool exists to prevent.
- **a path with a bracket in it is a path, not a character class.** `*` stops at `/`, so a rule
  written for one directory cannot swallow a nested one.
- **nothing is lost and nothing bleeds.** The last stack's tree is byte-identical to the branch
  tip's; no earlier stack touches a later stack's files; and a hand-broken branch is *refused*,
  which is what makes the green mean something.
- **it is history, not a squash.** A multi-file commit becomes one slice commit per stack, keeping
  its message and its author date and carrying `Slice of <sha>.` back to the commit it came from,
  so a second `--apply` writes the same shas.
- **measuring nothing is never green.** An empty range exits 1 with the reason.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import pr_stack  # noqa: E402  # pyrefly: ignore[missing-import]

BASE_FILES = {
    "README.md": "base\n",
    "a/one.txt": "one 1\n",
    "b/two.txt": "two 1\n",
    "c/three.txt": "three 1\n",
}

THREE_STACKS = {
    "stacks": [
        {
            "id": "harness",
            "branch": "stack/1-harness",
            "title": "the tools",
            "question": "does it measure?",
        },
        {
            "id": "lake",
            "branch": "stack/2-lake",
            "title": "the store",
            "question": "is the contract kept?",
        },
        {"id": "art", "branch": "stack/3-art", "title": "the paper", "question": "does it read?"},
    ],
    "rules": [
        ["README.md", "harness"],
        ["a/**", "harness"],
        ["b/**", "lake"],
        ["c/**", "art"],
    ],
}


def git(root: Path, *args: str) -> str:
    """One git call that must succeed, with an identity the scratch repo does not have to keep."""
    done = pr_stack.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false", *args),
        cwd=root,
    )
    assert done.code == 0, f"git {args}: {done.stderr}"
    return done.stdout


def write(root: Path, path: str, text: str) -> None:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)


def commit(root: Path, message: str, files: dict[str, str] | None = None) -> str:
    for path, text in (files or {}).items():
        write(root, path, text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD").strip()


@pytest.fixture(name="repo")
def fixture_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Three stacks, three commits, one commit that belongs to two of them.

    base -> 1 (a/one.txt, a/shared.txt) -> 2 (a/shared.txt + b/two.txt) -> 3 (c/three.txt)
    """
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    for path, text in BASE_FILES.items():
        write(root, path, text)
    commit(root, "base")
    commit(
        root,
        "feat(harness): one and a shared file",
        {"a/one.txt": "one 2\n", "a/shared.txt": "s 1\n"},
    )
    commit(
        root, "feat(lake): the store's contract", {"a/shared.txt": "s 2\n", "b/two.txt": "two 2\n"}
    )
    commit(root, "feat(art): the paper reads", {"c/three.txt": "three 2\n"})
    monkeypatch.setattr(pr_stack, "ROOT", root)
    monkeypatch.setattr(pr_stack, "RULES", rules_file(tmp_path / "rules.json", THREE_STACKS))
    return root


def rules_file(path: Path, rules: dict) -> Path:
    path.write_text(json.dumps(rules))
    return path


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    """One command as the shell sees it: exit code and stdout."""
    code = pr_stack.main(list(argv))
    return code, capsys.readouterr().out


def tree(root: Path, ref: str) -> str:
    return git(root, "rev-parse", f"{ref}^{{tree}}").strip()


# --- the rules ------------------------------------------------------------------


def test_a_specific_rule_above_a_general_one_wins() -> None:
    """Order is the whole precedence: no scoring, no longest-match tie-break to reason about."""
    rules = (pr_stack.Rule("docs/adr/0191*", "harness"), pr_stack.Rule("docs/**", "art"))
    assert pr_stack.stack_of("docs/adr/0191-the-gate.md", rules) == "harness"
    assert pr_stack.stack_of("docs/adr/0180-something.md", rules) == "art"


def test_a_rule_an_earlier_rule_already_answers_for_is_reported() -> None:
    """The rot this catches: a specific rule below a general one reads as intent and is dead."""
    rules = (pr_stack.Rule("a/**", "harness"), pr_stack.Rule("a/one.txt", "art"))
    shadowed = pr_stack.shadowed(rules)
    assert [rule.pattern for rule, _ in shadowed] == ["a/one.txt"]
    assert "a/**" in shadowed[0][1].pattern


def test_a_star_stops_at_a_slash() -> None:
    """`docs/*` is one directory, not every depth: a nested path is a different decision."""
    rules = (pr_stack.Rule("docs/*", "art"),)
    assert pr_stack.stack_of("docs/page.md", rules) == "art"
    assert pr_stack.stack_of("docs/studies/day/page.md", rules) is None


def test_a_bracket_in_a_path_is_matched_as_a_path() -> None:
    """A `[` in a filename is not a character class: the glob grammar lives in the pattern only."""
    rules = (pr_stack.Rule("docs/**", "art"),)
    assert pr_stack.stack_of("docs/[draft] notes[x].md", rules) == "art"


def test_an_unmapped_path_exits_three_and_is_named(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(repo, "notes/loose.md", "loose\n")
    commit(repo, "docs: a file no rule names")
    code, out = run(capsys, "--check", "--base", "HEAD~3")
    assert code == 3, out
    assert "notes/loose.md" in out


def test_a_shadowed_rule_exits_three(
    tmp_path: Path, repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    rules = dict(THREE_STACKS, rules=[*THREE_STACKS["rules"], ["a/one.txt", "art"]])
    monkeypatch.setattr(pr_stack, "RULES", rules_file(tmp_path / "shadow.json", rules))
    code, out = run(capsys, "--check", "--base", "HEAD~3")
    assert code == 3, out
    assert "shadowed" in out.lower()


# --- the two proofs, on a real scratch repository --------------------------------


def test_check_prints_the_plan_and_writes_nothing(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = git(repo, "for-each-ref", "refs/heads")
    code, out = run(capsys, "--check", "--base", "HEAD~3")
    assert code == 0, out
    assert "stack/1-harness" in out and "stack/3-art" in out
    assert "commit" in out
    assert git(repo, "for-each-ref", "refs/heads") == before


def test_the_last_stack_is_the_branch_tip_file_for_file(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out = run(capsys, "--apply", "--base", "HEAD~3")
    assert code == 0, out
    assert tree(repo, "stack/3-art") == tree(repo, "HEAD")
    assert git(repo, "diff", "--name-only", "stack/3-art", "HEAD") == ""


def test_no_earlier_stack_touches_a_later_stacks_file(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out = run(capsys, "--apply", "--base", "HEAD~3")
    assert code == 0, out
    base = git(repo, "rev-parse", "HEAD~3").strip()
    assert (
        git(repo, "diff", "--name-only", "stack/1-harness", base, "--", "b/two.txt", "c/three.txt")
        == ""
    )
    assert git(repo, "diff", "--name-only", "stack/2-lake", base, "--", "c/three.txt") == ""
    # the positive control: the stack did carry its own files, so "empty" is not "did nothing".
    assert git(repo, "diff", "--name-only", "stack/1-harness", base, "--", "a/one.txt") != ""


def test_check_refuses_a_branch_that_lost_a_file(repo: Path) -> None:
    """The induced falsifier: green has to be able to say no."""
    base = git(repo, "rev-parse", "HEAD~3").strip()
    index = repo / ".git" / "falsifier-index"
    env = {"GIT_INDEX_FILE": str(index)}
    pr_stack.run(("git", "read-tree", base), cwd=repo, env=env)
    pr_stack.run(("git", "update-index", "--force-remove", "--", "b/two.txt"), cwd=repo, env=env)
    broken = pr_stack.run(("git", "write-tree"), cwd=repo, env=env).stdout.strip()
    tip = pr_stack.run(
        ("git", "commit-tree", broken, "-p", base, "-m", "broken"), cwd=repo
    ).stdout.strip()
    git(repo, "update-ref", "refs/heads/stack/2-lake", tip)
    git(repo, "update-ref", "refs/heads/stack/3-art", tip)

    groups = {
        "harness": ["README.md", "a/one.txt", "a/shared.txt"],
        "lake": ["b/two.txt"],
        "art": ["c/three.txt"],
    }
    stacks = tuple(pr_stack.Stack(**row) for row in THREE_STACKS["stacks"])
    branches = {row["id"]: row["branch"] for row in THREE_STACKS["stacks"]}
    failures = pr_stack.check(stacks, groups, branches, base)
    assert failures, "a branch missing a file passed the proof"
    assert "b/two.txt" in " ".join(failures)


def test_a_commit_that_serves_two_stacks_is_sliced_into_both(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """History, not a squash: the same source commit, twice, each slice keeping its message."""
    sha = git(repo, "rev-parse", "HEAD~1").strip()
    code, out = run(capsys, "--apply", "--base", "HEAD~3")
    assert code == 0, out
    for branch in ("stack/1-harness", "stack/2-lake"):
        log = git(repo, "log", "--format=%B", branch)
        assert f"Slice of {sha}." in log, f"{branch} lost its slice of {sha}"
    subject = git(repo, "log", "-1", "--format=%s", sha).strip()
    assert subject in git(repo, "log", "--format=%s", "stack/1-harness")
    assert git(repo, "log", "-1", "--format=%ai", sha).strip() in git(
        repo, "log", "--format=%ai", "stack/1-harness"
    )
    assert git(repo, "rev-list", "--count", "stack/1-harness", "--not", "HEAD~3") == "2\n"


def test_a_second_apply_writes_the_same_shas(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(capsys, "--apply", "--base", "HEAD~3")[0] == 0
    first = git(repo, "for-each-ref", "refs/heads/stack")
    assert run(capsys, "--apply", "--base", "HEAD~3")[0] == 0
    assert git(repo, "for-each-ref", "refs/heads/stack") == first


def test_an_empty_range_is_not_a_green(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out = run(capsys, "--check", "--base", "HEAD")
    assert code == 1, out
    assert "nothing" in out


def test_a_bad_base_is_a_refusal_not_a_traceback(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A typo in `--base` is the likeliest wrong call; it answers with git's word and exit 4."""
    code = pr_stack.main(["--check", "--base", "no-such-ref"])
    captured = capsys.readouterr()
    assert code == 4
    assert "git refused" in captured.err
