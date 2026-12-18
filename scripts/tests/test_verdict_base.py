"""Which base `make verdict` diffs against, and the one sentence that says why.

`git merge-base HEAD origin/main` **is** `origin/main` on this clone, so a lane inside a stacked
branch still diffs against its siblings' commits — 633 files, none of them its own — and a count
without its base is the defect the merge gate exists to catch. The per-lane base cannot come from
git; it comes from the claim, the only record that knows when the lane started.

- a live claim made in this checkout *is* the base: the sha it recorded, said in one clause;
- a claim's sha is a fact about a moment, so widening the claim must not move it;
- a stale claim is printed with its distance and still used (the blob join forgives content that
  did not move);
- no claim (CI, a fresh clone, a merged branch) falls back to the merge base and says so;
- several claims in one checkout are named, never guessed between — `--lane` is the answer.

Each test builds a real repository and a real ledger: the claim is about git shas, and a fake git
would only test the fake.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import lanes  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_answer as answer  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]
from verdict_answer import (  # noqa: E402  # pyrefly: ignore[missing-import]
    Basis,
    Escalated,
    Missing,
    Ran,
    Red,
)

APP = "app.py"
OTHER = "other.py"


def git(root: Path, *args: str) -> str:
    done = proc_run(("git", *args), cwd=root)  # fixed git argv, no shell; git is on PATH
    assert done.code == 0, done.output
    return done.stdout.strip()


class Tree:
    """A real checkout with an `origin/main` to fall back to, and a ledger of its own."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = tmp_path / "repo"
        self.root.mkdir()
        (self.root / APP).write_text("start\n")
        (self.root / OTHER).write_text("other\n")
        for line in (
            ("init", "-q", "-b", "main"),
            ("config", "user.email", "lane@example.com"),
            ("config", "user.name", "lane"),
        ):
            git(self.root, *line)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "the commit this branch forked from")
        git(self.root, "update-ref", "refs/remotes/origin/main", "HEAD")
        # The branch's upstream is the rule's integration ref: configure `origin/main` as the
        # tracking branch so `@{upstream}` resolves like a lane cut off a remote branch.
        git(self.root, "config", "remote.origin.url", str(self.root))
        git(self.root, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        git(self.root, "config", "branch.main.remote", "origin")
        git(self.root, "config", "branch.main.merge", "refs/heads/main")
        # The two parameters the tools take for "this checkout" and "this ledger", pointed at a
        # scratch tree so a test can never touch the clone's own ledger (test_lanes.py owns it).
        monkeypatch.setattr(ledger, "ROOT", self.root)
        monkeypatch.setenv("TDTOBS_LANES_DIR", str(tmp_path / "ledger"))
        self.ledger = tmp_path / "ledger"

    def commit(self, text: str) -> str:
        """One commit that moves `app.py`: HEAD and a claim's sha can then be told apart."""
        (self.root / APP).write_text(f"{text}\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", text)
        return git(self.root, "rev-parse", "HEAD")

    def head(self) -> str:
        return git(self.root, "rev-parse", "HEAD")

    def claim(self, lane: str, *paths: str) -> dict[str, object]:
        """A claim as a lane makes it: through the ledger's own command, not a hand-built row."""
        assert lanes.main(["--claim", *paths, "--lane", lane]) == 0
        return self.record(lane)

    def record(self, lane: str) -> dict[str, object]:
        return json.loads((self.ledger / f"{lane}.json").read_text())

    def write_claim(self, lane: str, sha: str, **over: object) -> None:
        """A claim written by hand: an older tool (no `sha`), or another checkout (`cwd`)."""
        row: dict[str, object] = {
            "lane": lane,
            "paths": [APP],
            "started": dt.datetime.now().isoformat(timespec="seconds"),
            "host": ledger.HOST,
            "pid": ledger.owner(),
            "branch": "lane/example",
            "sha": sha,
            "cwd": str(ledger.ROOT),
        }
        row.update(over)
        self.ledger.mkdir(parents=True, exist_ok=True)
        (self.ledger / f"{lane}.json").write_text(json.dumps(row))


@pytest.fixture
def tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Tree:
    return Tree(tmp_path, monkeypatch)


# --- 1. the claim is the base ----------------------------------------------------------


def test_a_lane_that_claimed_these_paths_gets_the_sha_it_claimed_at(tree: Tree) -> None:
    """The headline case: the base is the branch tip when the lane claimed, not where it is now.

    The three shas are all different on purpose — a base equal to HEAD would diff nothing, and a
    base equal to the branch's fork point diffs every sibling lane (633 files on this clone).
    """
    fork = tree.head()
    claimed_at = tree.commit("the lane's setup, before it claimed")
    tree.claim("cover", APP)
    head = tree.commit("the lane's own work")

    chosen = verdict_base.resolve(None)

    assert chosen.ref == claimed_at, "the base is the sha recorded when the lane claimed"
    assert chosen.ref != head, "the lane's own commit is inside the diff, not the base"
    assert chosen.ref != fork, "and not the fork point, which holds the siblings' commits"
    assert 'recorded when lane "cover" claimed these paths' in chosen.why, chosen.why
    assert "just now" in chosen.why, f"the claim says how long ago it was made: {chosen.why!r}"


def test_the_claim_names_the_base_and_the_age_on_the_first_line() -> None:
    """A count without its base is the defect: line one carries the verdict *and* the base."""
    basis = a_basis(base_why='recorded when lane "x" claimed these paths, 42m ago')

    first = answer.render(answer.decide(basis), basis).splitlines()[0]

    assert first.startswith("VERDICT: "), first
    assert 'base 4f2a1c9d (recorded when lane "x" claimed these paths, 42m ago)' in first, first


def test_a_basis_that_cannot_say_why_still_names_its_base() -> None:
    """Silence is not allowed: an older caller gets the sha, never a verdict with no base."""
    basis = a_basis()

    first = answer.render(answer.decide(basis), basis).splitlines()[0]

    assert "base 4f2a1c9d" in first, first
    assert "(" not in first.split("base ")[1], "no parenthesis is invented for a missing why"


# --- 2. a moment is not a moving target ------------------------------------------------


def test_a_widened_claim_does_not_move_the_base_under_a_run_in_flight(tree: Tree) -> None:
    """Constraint: the claim's sha is a fact about a moment, so a second claim keeps it.

    A lane that widens its claim has already done work against the first base; replacing the sha
    would move the ground under a `verdict` already running and under every count it printed.
    """
    original = tree.commit("where the lane started")
    tree.claim("cover", APP)
    tree.commit("work the verdict was already counting")
    tree.claim("cover", OTHER)  # the same lane, widening: a second file

    assert tree.record("cover")["sha"] == original, "the widen must keep the first sha"
    assert verdict_base.resolve(None, "cover").ref == original


# --- 3. a stale claim keeps its distance ------------------------------------------------


def test_a_claim_twenty_commits_behind_prints_the_distance_and_keeps_going(tree: Tree) -> None:
    """A stale claim is not a base to pretend about: print the distance, use it anyway.

    Refusing here would make the gate unusable on a long-lived branch (this clone is 295 commits
    past `origin/main`), and the content join already forgives a file that did not move.
    """
    claimed_at = tree.commit("where the lane started")
    tree.claim("cover", APP)
    for index in range(21):
        tree.commit(f"sibling lane {index}")

    chosen = verdict_base.resolve(None)

    assert chosen.ref == claimed_at, "the base stays the claim's sha"
    assert "21 commits behind HEAD" in chosen.why, chosen.why


def test_a_fresh_claim_does_not_carry_a_zero_distance(tree: Tree) -> None:
    """The distance is printed when it matters; a fresh base does not carry a noisy zero."""
    tree.commit("where the lane started")
    tree.claim("cover", APP)
    tree.commit("one commit, which is normal")

    assert "behind HEAD" not in verdict_base.resolve(None).why


# --- 4. no claim: the merge base, said out loud -----------------------------------------


def test_no_claim_falls_back_to_the_merge_base_and_says_so(tree: Tree) -> None:
    """CI, a fresh clone and a merged branch have no ledger: the answer must not be a guess."""
    fork = tree.head()
    git(tree.root, "checkout", "-q", "-b", "upstream")
    git(tree.root, "update-ref", "refs/remotes/origin/main", tree.commit("main moved on"))
    git(tree.root, "checkout", "-q", "main")
    git(tree.root, "reset", "-q", "--hard", fork)
    tree.commit("this branch moved on too")

    chosen = verdict_base.resolve(None)

    assert chosen.ref == fork, "the merge base, not origin/main's newer tip"
    assert "no claim" in chosen.why, chosen.why
    assert "merge base" in chosen.why, chosen.why


def test_the_fallback_is_the_upstream_merge_base_not_origin_main(tree: Tree) -> None:
    """The rule names the branch's upstream (`@{upstream}`); `origin/main` is never the owner.

    Point the branch at `origin/land/final5` and move `origin/main` to HEAD: the fallback must be
    the merge base with the branch's own upstream, not the unrelated ref.
    """
    fork = tree.head()
    git(tree.root, "update-ref", "refs/remotes/origin/land/final5", fork)
    tree.commit("this branch moved on")
    head = tree.head()
    git(tree.root, "update-ref", "refs/remotes/origin/main", head)
    git(tree.root, "config", "branch.main.merge", "refs/heads/land/final5")

    chosen = verdict_base.resolve(None)

    assert chosen.ref == fork, f"expected merge-base with @{{upstream}}, got {chosen.ref}"
    assert chosen.ref != head, "origin/main at HEAD would make the diff empty"
    assert "merge base" in chosen.why, chosen.why


def test_no_upstream_names_no_base_and_never_falls_back_to_origin_main(tree: Tree) -> None:
    """A branch with no upstream has no base git can name; `origin/main` is not a substitute."""
    git(tree.root, "config", "--unset", "branch.main.remote")
    git(tree.root, "config", "--unset", "branch.main.merge")
    tree.commit("lane work on a branch with no upstream")

    chosen = verdict_base.resolve(None)

    assert chosen.ref == "", f"no upstream must not fall back to a ref: {chosen.ref}"
    assert "BASE=<sha>" in chosen.why, chosen.why
    assert "origin/main" not in chosen.why, chosen.why


def test_make_gate_defaults_do_not_print_origin_main() -> None:
    """The Makefile stops passing a guessed base: gates resolve through `start_sha()`."""
    root = SCRIPTS.parent

    for target in (
        "check-sizes-changed",
        "check-sizes-delta",
        "verify-static-delta",
        "verify-changed",
        "verify-static-changed",
    ):
        bare = make_dry(root, target)
        assert "origin/main" not in bare, f"{target} still defaults to origin/main: {bare}"

    assert "--base 'origin/land/final5'" in make_dry(
        root, "check-sizes-delta", "BASE=origin/land/final5"
    )
    assert "--changed 'origin/land/final5'" in make_dry(
        root, "check-sizes-changed", "BASE=origin/land/final5"
    )


def test_an_explicit_base_is_used_and_says_the_caller_chose_it(tree: Tree) -> None:
    """`--base` still overrides, and line one then says the caller chose it."""
    tree.claim("cover", APP)

    chosen = verdict_base.resolve("origin/main")

    assert chosen.ref == "origin/main"
    assert "--base" in chosen.why, chosen.why


# --- 5. several claims are named, never guessed between ---------------------------------


def test_two_claims_in_one_checkout_are_named_rather_than_guessed_between(tree: Tree) -> None:
    """Ten lanes shared one session pid on 14 Dec: identity by process is not an identity.

    Picking either claim would hand one lane the other's base — the silent wrong answer this gate
    exists to prevent. Both are named, and the fallback is stated.
    """
    tree.claim("cover", APP)
    tree.claim("fit", OTHER)

    chosen = verdict_base.resolve(None)

    assert chosen.ref == tree.head(), "the merge base, which is HEAD here"
    assert "cover" in chosen.why and "fit" in chosen.why, chosen.why
    assert "--lane" in chosen.why, f"the remedy is printed with the refusal: {chosen.why!r}"


def test_lane_names_the_claim_it_means(tree: Tree) -> None:
    """`--lane fit` is how two lanes in one checkout each get their own base."""
    cover_at = tree.commit("cover started here")
    tree.claim("cover", APP)
    fit_at = tree.commit("fit started here")
    tree.claim("fit", OTHER)

    assert verdict_base.resolve(None, "cover").ref == cover_at
    assert verdict_base.resolve(None, "fit").ref == fit_at


def test_a_named_lane_with_no_claim_falls_back_to_the_merge_base_and_says_which(
    tree: Tree,
) -> None:
    """A typo in the lane name must not silently become another lane's base."""
    tree.claim("cover", APP)

    chosen = verdict_base.resolve(None, "covr")

    assert chosen.ref == tree.head()
    assert 'no live claim by lane "covr"' in chosen.why, chosen.why


def test_a_claim_made_in_another_checkout_is_not_this_lane_s_base(tree: Tree) -> None:
    """A worktree is a lane: another checkout's claim must not decide this tree's base.

    Measured on this clone: ten live claims share one process tree, so host, pid and branch match
    for all of them — the checkout the claim was made in is the only discriminator left. The claim's
    sha is a *different* commit from the fallback here, so a rule that matched by pid would be
    caught returning it.
    """
    theirs = tree.commit("where the other checkout claimed")
    tree.write_claim("cover", theirs, cwd="/somewhere/else")
    tree.commit("this checkout's own work")

    chosen = verdict_base.resolve(None)

    assert chosen.ref != theirs, "the pid-matched claim would have handed this lane that base"
    assert chosen.ref == verdict_base.merge_base(), "the fallback this checkout derives"
    assert "cover" in chosen.why, chosen.why


def test_the_checkout_is_an_argument_so_a_tmp_path_can_be_the_one(
    tree: Tree, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The claim path compares checkout paths, so the checkout must be sayable from a test.

    `ledger.ROOT` is resolved at import: a `tmp_path` can never equal it, so the only way a test
    could reach this path was to stub the constant — which proves the stub, not the reader, and is
    how a function that reads a real ledger stays unproven. The root is an argument now, with the
    constant as its default, the shape `tree_source` takes.
    """
    tree.commit("where this checkout claimed")
    claimed = tree.claim("cover", APP)
    assert claimed["cwd"] == str(tree.root.resolve()), "the ledger names the temp checkout"
    live = verdict_base.live_claims()

    monkeypatch.setattr(ledger, "ROOT", SCRIPTS.parent)  # the import-time constant, elsewhere
    assert verdict_base.owned(live, None, root=tree.root) == live
    assert verdict_base.owned(live, None, root=tmp_path / "elsewhere") == []
    assert verdict_base.owned(live, None) == [], "no argument: still the constant"


def test_the_root_reaches_the_answer_not_just_the_helper(tree: Tree, tmp_path: Path) -> None:
    """`resolve` asks the checkout it was given: another root falls back and names the claimant."""
    tree.commit("where this checkout claimed")
    tree.claim("cover", APP)

    here = verdict_base.resolve(None)
    assert here.ref == tree.head(), "the claim in this checkout is the base"

    elsewhere = verdict_base.resolve(None, root=tmp_path / "elsewhere")
    assert elsewhere.ref != here.ref
    assert "cover claimed elsewhere" in elsewhere.why, elsewhere.why


# --- 6. a base that cannot be used is said, not swallowed -------------------------------


def test_a_claim_whose_sha_this_clone_does_not_have_falls_back_and_says_so(tree: Tree) -> None:
    """A sha from a rebased or garbage-collected branch cannot be a base; say it, never crash."""
    tree.write_claim("cover", "0" * 40)

    chosen = verdict_base.resolve(None)

    assert chosen.ref == tree.head()
    assert "00000000" in chosen.why, f"the unusable sha is named: {chosen.why!r}"


def test_a_claim_recorded_before_the_sha_existed_says_re_claim(tree: Tree) -> None:
    """Every claim written before this change has no sha: re-claim is the one-line answer."""
    tree.write_claim("cover", "")
    row = tree.record("cover")
    row.pop("sha")
    (tree.ledger / "cover.json").write_text(json.dumps(row))

    chosen = verdict_base.resolve("", "cover")

    assert chosen.ref == tree.head()
    assert "re-claim" in chosen.why, chosen.why


# --- the block: one base, one sentence -------------------------------------------------


def test_make_verdict_passes_a_base_only_when_the_caller_named_one() -> None:
    """A global `BASE ?=` in the Makefile sets it for *every* target, so a recipe that read it
    unconditionally would pass `--base origin/main` on a bare `make verdict` — silently undoing
    the lane's base, which is the substitution this whole change exists to remove.

    `make -n` prints the recipe without running it: the expansion is the fact under test.
    """
    root = SCRIPTS.parent

    bare = make_dry(root, "verdict")
    assert "--base" not in bare, f"a bare `make verdict` must leave the base to the claim: {bare}"
    assert "--lane" not in bare, bare
    assert '--base "origin/main"' in make_dry(root, "verdict", "BASE=origin/main")
    assert '--lane "cover"' in make_dry(root, "verdict", "LANE=cover")


def test_make_verdict_ignores_make_exported_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    """GNU Make 3.81 exports a command-line variable into the recipe environment as well as
    MAKEFLAGS: `make land-check BASE=<sha> ARGS='--lane <lane>'` put ARGS into every child, so a
    nested `make -n verdict` expanded it as if the caller had typed it. The helper scrubs both
    channels, so this test is red when this file runs under `make` (CI's bare pytest has no ARGS)
    and green here."""
    root = SCRIPTS.parent
    monkeypatch.setenv("ARGS", "--lane ci-calls-floor")
    monkeypatch.setenv("LANE", "ci-calls-floor")
    monkeypatch.setenv("BASE", "9b6d5adb5")
    monkeypatch.setenv(
        "MAKEFLAGS", "ARGS=--lane\\ ci-calls-floor BASE=9b6d5adb5 LANE=ci-calls-floor"
    )
    bare = make_dry(root, "verdict")
    assert "--base" not in bare, f"an exported BASE must not become a verdict base: {bare}"
    assert "--lane" not in bare, f"an exported ARGS/LANE must not become a verdict lane: {bare}"


def _make_exported(flags: str) -> set[str]:
    """The variable names a parent make put on its command line, which it exports to children.
    GNU Make 3.81 spells them in MAKEFLAGS as `NAME=value` tokens with escaped spaces
    (`ARGS=--lane\\ cover`), so one pass reads every override, not only the ones this test knows.
    """
    return {
        token.partition("=")[0]
        for token in re.findall(r"(?:[^\s\\]|\\.)+", flags)
        if "=" in token and not token.startswith("-")
    }


def make_dry(root: Path, *args: str) -> str:
    """`make -n` in a clean environment: a parent make exports its command-line overrides both
    through MAKEFLAGS and into the recipe environment (`make land-check BASE=<sha>` and
    `make verify-changed BASE=<sha>` do; BASE/ARGS/LANE are this Makefile's caller knobs and can
    also arrive as plain env vars), so a bare `make -n verdict` inside one would read them as if
    the caller had typed them. Cleared, what runs is the bare call this test names."""
    exported = {"MAKEFLAGS", "MFLAGS", "BASE", "ARGS", "LANE"}
    exported |= _make_exported(os.environ.get("MAKEFLAGS", ""))
    env = {key: value for key, value in os.environ.items() if key not in exported}
    done = proc_run(("make", "-n", *args), cwd=root, env=env)  # fixed argv, no shell
    assert done.code == 0, done.output
    return done.stdout


def a_basis(**over: object) -> Basis:
    """Every gate evidenced green and nothing red: the floor a rendered block needs."""
    facts: dict[str, object] = {
        "base": "origin/main",
        "base_sha": "4f2a1c9d1234",
        "head_sha": "9152c466abcd",
        "ran": (
            Ran(
                "verify-static",
                "uv run python scripts/static_delta.py --base origin/main",
                0,
                "0 introduced, 0 pre-existing",
            ),
            Ran(
                "check-sizes",
                "uv run python scripts/check_sizes.py --changed origin/main --base origin/main",
                0,
                "1 changed file(s) checked, 0 over budget",
            ),
        ),
        "missing": (),
        "introduced": (),
        "at_base": (),
        "fixed": (),
        "unattributed": (),
        "outside_scope": (),
        "debt": (),
    }
    facts.update(over)
    return Basis(**facts)  # type: ignore[arg-type]


def test_every_state_pins_the_first_line_and_the_json_line_to_the_character() -> None:
    """One block, one answer, one base -- and the whole sentence is written out, not matched.

    A prefix plus `"base 4f2a1c9d" in first` passed while the tail printed a second em dash
    (`... — run verify-fast — base db5085eb (merge-base with origin/main)`), because the
    answer was right about the state and wrong about the line. So the literal is pinned in
    every state, the machine's `--json` `line` is the same characters, and no line may carry
    two em dashes.
    """
    why = "merge-base with origin/main"
    tail = "   base 4f2a1c9d (merge-base with origin/main)"
    for basis, pinned in (
        (a_basis(base_why=why), "VERDICT: SAFE TO MERGE" + tail),
        (
            a_basis(introduced=(Red("scripts/probe.py", "ruff F401"),), base_why=why),
            "VERDICT: NOT SAFE: ruff F401 in scripts/probe.py" + tail,
        ),
        (
            a_basis(missing=(Missing("verify-fast", "make verify-fast", "no run"),), base_why=why),
            "VERDICT: UNKNOWN: verify-fast: no run" + tail,
        ),
        (
            a_basis(
                escalated=(
                    Escalated("backend/app/core/auth/service.py", "declared", "the declared list"),
                ),
                base_why=why,
            ),
            "VERDICT: UNKNOWN: escalated: backend/app/core/auth/service.py"
            " — run verify-fast" + tail,
        ),
    ):
        said = answer.decide(basis)
        first = answer.render(said, basis).splitlines()[0]

        assert first == pinned, first
        assert json.loads(answer.as_json(said, basis))["verdict"]["line"] == first, (
            "the machine's line is the human's line, character for character"
        )
        assert first.count("—") <= 1, f"two em dashes in one line: {first}"


def test_the_body_line_shows_a_sha_base_once() -> None:
    """A claim base *is* a sha, so the body must not print the same 40 characters twice."""
    full = "4f2a1c9d" + "0" * 32
    basis = a_basis(base=full, base_sha=full)

    drawn = answer.render(answer.decide(basis), basis)

    assert "BASE  4f2a1c9d " in drawn, drawn
    assert full not in drawn, "the full sha belongs on neither line twice"


def test_json_carries_the_why_beside_the_base() -> None:
    """A machine reader gets the why as a field too: it is a fact, not a rendering choice."""
    basis = a_basis(base_why="42m ago")

    payload = json.loads(answer.as_json(answer.decide(basis), basis))

    assert payload["basis"]["base_why"] == "42m ago"
