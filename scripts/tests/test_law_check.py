"""`make law-check` makes one promise: a rule cannot assert an artefact the tree does not have.

The class this guards is not "a rule was wrong" — a rule may be wrong and be corrected. It is that
§42's `make quick`, §49's resolver, §60/§62's `reap` and §63's three scripts **read exactly like
§54, which landed**, and nothing could tell them apart. Four defects, so four planted ones here,
each with the fix line a person would need:

1. **no status header** → red, fix "add a status header";
2. **a path absent from HEAD** → red, and the fix names the branch that carries it when one does;
3. **a `make` target in neither Makefile** → red, same escape;
4. **a `LANDED @ <sha>` that is not an ancestor** → red, "mark UNMERGED" when the sha exists and
   "delete the rule" when it was invented — the §35 distinction between a stale pin and a rumour.

And the two things that would make the gate lie, so they are tested first-class: a **dirty tree**
exits 2 (a path that exists only because you just wrote it is not a fact about the tree), and a
**clone with no law page** exits 2 rather than printing a green over zero rules.

The escapes are tested in the direction that matters — they must *pass*, and the page must **say**
it used them, because an escape a reader cannot see is indistinguishable from a rule that lied:

- `UNMERGED @ <branch>` resolves absent paths and targets against that branch;
- a struck name (`~~scripts/x.py~~`) is an assertion of absence, printed as struck.

Every fixture is a real git repository with a real commit, because the fact under test is the tree's
and a stub `Repo` would test the stub. The last test reads the repository's own queue: it is the
only
one that can catch a lane that edits the law and leaves it red.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO))

import law_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after REPO  # pyrefly: ignore[missing-import]

GIT = (
    "git",
    "-c",
    "user.email=lane@example.invalid",
    "-c",
    "user.name=lane",
    "-c",
    "commit.gpgsign=false",
)


def git(root: Path, *args: str) -> str:
    """One git command in a fixture repo, through the same runner the gate uses."""
    done = proc.run([*GIT, *args], cwd=root, timeout=60)
    assert done.code == 0, done.stderr
    return str(done.stdout)


def commit(root: Path, files: dict[str, str], message: str = "commit") -> str:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", message, "--allow-empty")
    return git(root, "rev-parse", "HEAD").strip()


LAW = law_check.LAW_PAGE
MAKEFILE = "Makefile"


def make_repo(tmp_path: Path, law: str, files: dict[str, str] | None = None) -> Path:
    """A repository whose HEAD has `files`, and whose law page is `law` — **committed**.

    The page is **tracked** since 15 Dec (owner decision (A)): it was `LAW-QUEUE.md` inside the
    gitignored `harness-local/agent-workflow/` tree, so three copies in 40 minutes held different
    content and this gate read whichever one the tree happened to carry. So the fixture commits it
    in a second commit — `{HEAD}` is then the sha *before* the page, a true ancestor, and a branch
    that commits other files carries the page with them instead of deleting it on checkout.
    """
    git(tmp_path, "init", "-q")
    base = {
        ".gitignore": "harness-local/\n",
        MAKEFILE: "all:\n\t@true\nreds:\n\t@true\n",
        "scripts/reds.py": "# reds\n",
    }
    base.update(files or {})
    base_sha = commit(tmp_path, base, "base")
    commit(
        tmp_path,
        {LAW: law.replace("{HEAD}", base_sha.strip())},
        "the law page, tracked",
    )
    return tmp_path


def law_of(*rules: str, front: str = "# Rules\n\n") -> str:
    return front + "\n".join(rules) + "\n"


def rule(number: int, title: str, body: str) -> str:
    return f"## {number} · {title}\n{body}\n"


def findings(tmp_path: Path, head: str = "HEAD") -> list[law_check.Finding]:
    return law_check.audit(tmp_path, head=head, allow_dirty=True).findings


# --- 1. the status header -------------------------------------------------------------------------


def test_a_rule_with_no_status_header_reds_and_says_how_to_fix_it(tmp_path: Path) -> None:
    """The defect that made every other defect unreadable: nothing said where the rule was true."""
    repo = make_repo(tmp_path, law_of(rule(40, "A rule with no header", "The tree is fine.")))
    reds = findings(repo)

    assert len(reds) == 1, [red.line() for red in reds]
    assert "no status header" in reds[0].detail
    assert reds[0].fix.startswith("add a status header")


def test_the_header_must_be_the_first_line_not_a_word_in_the_paragraph(tmp_path: Path) -> None:
    """§63's words are "says so in its first line"; a reader scanning prose has no status at all."""
    body = "A long paragraph about the work.\n\n**LANDED @ 6d503521b**\n\nThen the rule."
    repo = make_repo(tmp_path, law_of(rule(41, "Buried status", body)))

    assert [red.detail.split(" (")[0] for red in findings(repo)] == ["no status header"]


def test_a_withdrawn_word_on_the_status_line_outranks_the_landed_sha_beside_it(
    tmp_path: Path,
) -> None:
    """§42's shape: `**LANDED @ sha** — withdrawn 15 Dec` read as landed, and the gate certified it.

    `TERMINAL` was case-sensitive and tested *after* `LANDED`, so a lowercase `withdrawn` in the
    status paragraph matched nothing and the rule counted as landed — the page calling itself
    withdrawn while the gate called it true.
    """
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                42,
                "Quick",
                "**LANDED @ {HEAD}** — withdrawn 15 Dec because the artefact was not on the tree.",
            )
        ),
    )

    report = law_check.audit(repo, allow_dirty=True)

    assert report.findings == [], [red.line() for red in report.findings]
    assert (report.landed, report.terminal) == (0, 1), (report.landed, report.terminal)


def test_all_three_headers_pass_on_a_tree_that_matches_them(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path,
        law_of(
            rule(38, "Landed", "**LANDED @ {HEAD}**\n\n`scripts/reds.py` and `make reds` exist."),
            rule(39, "Prose", "**PROSE**\n\n`scripts/reds.py` is 97 % of the battery."),
        ),
    )

    assert findings(repo) == []


# --- 2. a path the tree does not have -------------------------------------------------------------


def test_a_planted_path_absent_from_head_reds_and_names_the_branch_that_has_it(
    tmp_path: Path,
) -> None:
    """The §42 shape: a rule whose artefact is on somebody's branch, or nowhere at all."""
    repo = make_repo(
        tmp_path, law_of(rule(49, "Resolver", "**PROSE**\n\nSee `harness/core/search.py`."))
    )
    git(repo, "checkout", "-q", "-b", "lane/elsewhere")
    commit(repo, {"harness/core/search.py": "# resolver\n"}, "the resolver, unmerged")
    git(repo, "checkout", "-q", "-")

    reds = findings(repo)

    assert len(reds) == 1, [red.line() for red in reds]
    assert "harness/core/search.py is absent from the tree at HEAD" in reds[0].detail
    assert reds[0].fix == "mark UNMERGED @ lane/elsewhere", reds[0].fix


def test_a_path_absent_from_every_ref_says_delete_the_rule(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path, law_of(rule(42, "Quick", "**LANDED @ {HEAD}**\n\n`scripts/quick.py` exists."))
    )

    reds = findings(repo)

    assert [red.fix for red in reds] == ["delete the rule"], [red.line() for red in reds]


def test_unmerged_escapes_the_absent_path_and_the_page_says_so(tmp_path: Path) -> None:
    """An honest unlanded plan must pass — and the page must name the branch, or the escape is a
    lie."""
    repo = make_repo(
        tmp_path, law_of(rule(60, "Clamp", "**UNMERGED @ land/protect**\n\n`scripts/reap.py`."))
    )
    git(repo, "checkout", "-q", "-b", "land/protect")
    commit(
        repo,
        {
            "scripts/reap.py": "# reap\n",
            MAKEFILE: "all:\n\t@true\nreds:\n\t@true\nreap:\n\t@true\n",
        },
        "reap",
    )
    git(repo, "checkout", "-q", "-")

    report = law_check.audit(repo, allow_dirty=True)

    assert report.findings == [], [red.line() for red in report.findings]
    said = " ".join(note.text for note in report.notes)
    assert "scripts/reap.py absent at HEAD, present on land/protect" in said, said


def test_a_declared_branch_this_clone_lacks_is_reported_as_the_clone_s_gap(tmp_path: Path) -> None:
    """A missing branch must not accuse the rule: "cannot see it" is not "it is not there"."""
    repo = make_repo(
        tmp_path, law_of(rule(60, "Clamp", "**UNMERGED @ land/absent**\n\n`scripts/reap.py`."))
    )

    reds = findings(repo)

    assert len(reds) == 1
    assert "declared branch land/absent is not in this clone" in reds[0].detail, reds[0].detail


def test_a_struck_name_the_tree_has_is_a_red_not_an_ok(tmp_path: Path) -> None:
    """§63 struck `scripts/reap.py` while it was at HEAD; the gate printed `ok … asserted absent`.

    A struck name claims the tree does **not** have something. Printing it unchecked is a green
    over an unfalsified assertion, which is the class this gate exists to close.
    """
    repo = make_repo(
        tmp_path, law_of(rule(63, "Sha", "**PROSE**\n\n`~~scripts/reds.py~~` never landed."))
    )

    reds = findings(repo)

    assert [red.detail for red in reds] == ["struck name is at HEAD: scripts/reds.py"], [
        red.line() for red in reds
    ]
    assert reds[0].fix.startswith("un-strike it"), reds[0].fix


def test_a_struck_name_is_an_assertion_of_absence_and_is_printed_not_checked(
    tmp_path: Path,
) -> None:
    """§46 must be able to name the phantom row it deleted; striking it is how it says so."""
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                46,
                "Registry",
                "**PROSE**\n\nA row naming ~~`scripts/who.py`~~ and `scripts/reds.py`.",
            )
        ),
    )

    report = law_check.audit(repo, allow_dirty=True)

    assert report.findings == [], [red.line() for red in report.findings]
    assert report.struck == 1
    assert "struck name, asserted absent: `scripts/who.py`" in " ".join(
        n.text for n in report.notes
    )


def test_an_ambiguous_bare_name_is_not_a_claim(tmp_path: Path) -> None:
    """`ops.py` and `facts.py` are two live files each; a rule naming `ops.py` names no path to
    open."""
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                57,
                "Verdict",
                "**PROSE**\n\n`ops.py` classifies by the verdict line, not the exit code.",
            )
        ),
        {"scripts/ops.py": "# a\n", "harness/ops.py": "# b\n"},
    )

    assert findings(repo) == []


def test_a_unique_bare_name_is_resolved_against_the_tree(tmp_path: Path) -> None:
    """The other half: one file with that name is the file the rule means, wherever it lives."""
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                52,
                "Check",
                "**PROSE**\n\n`facts.py` returns before it writes, and `gone.py` never landed.",
            )
        ),
        {"scripts/facts.py": "# facts\n"},
    )

    assert [red.detail for red in findings(repo)] == [
        "path gone.py is absent from the tree at HEAD"
    ], [red.line() for red in findings(repo)]


# --- 3. a make target that is in neither Makefile -------------------------------------------------


def test_a_planted_make_target_reds_and_english_is_not_a_target(tmp_path: Path) -> None:
    """`make it` is a sentence; `` `make reap` `` is a claim. Only the code span is checked."""
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                62, "Width", "**PROSE**\n\nUse `make reap` first, then make it fast and make sure."
            )
        ),
    )

    reds = findings(repo)

    assert len(reds) == 1, [red.line() for red in reds]
    assert "make target reap is in neither" in reds[0].detail


def test_unmerged_resolves_the_target_against_that_branch_s_makefile(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path,
        law_of(rule(60, "Clamp", "**UNMERGED @ land/protect**\n\n`make reap` on that branch.")),
    )
    git(repo, "checkout", "-q", "-b", "land/protect")
    commit(repo, {MAKEFILE: "all:\n\t@true\nreds:\n\t@true\nreap:\n\t@true\n"}, "the target")
    git(repo, "checkout", "-q", "-")

    report = law_check.audit(repo, allow_dirty=True)

    assert report.findings == [], [red.line() for red in report.findings]
    assert "make reap absent at HEAD, on land/protect" in " ".join(n.text for n in report.notes)


# --- 4. a LANDED sha that is not where it claims to be --------------------------------------------


def test_a_landed_sha_that_is_not_an_ancestor_reds_and_says_mark_unmerged(tmp_path: Path) -> None:
    """A sha on a branch is UNMERGED. The rule pinning it as LANDED is the §63 failure."""
    repo = make_repo(
        tmp_path, law_of(rule(54, "Merge", "**LANDED @ deadbeef0**\n\n`git merge-tree`."))
    )
    git(repo, "checkout", "-q", "-b", "side")
    side = commit(repo, {"scripts/side.py": "# side\n"}, "a commit only this branch has")
    git(repo, "checkout", "-q", "-")
    (repo / LAW).write_text(
        law_of(rule(54, "Merge", f"**LANDED @ {side}**\n\n`git merge-tree`.")), encoding="utf-8"
    )

    reds = findings(repo)

    assert len(reds) == 1, [red.line() for red in reds]
    assert "is not an ancestor of HEAD" in reds[0].detail
    assert reds[0].fix == "mark UNMERGED @ side", reds[0].fix


def test_a_landed_path_the_sha_does_not_carry_reds_not_present_at(tmp_path: Path) -> None:
    """§63: a LANDED sha must *carry* what the rule names — ancestry alone is unfalsifiable.

    11 of 15 LANDED rules named `6d503521b`, a commit with no `scripts/law_check.py`, so three
    quarters of the landed set rested on a floor nothing could check.
    """
    law = law_of(
        rule(
            63,
            "Sha",
            "**LANDED @ {HEAD}**\n\n`scripts/reds.py` and `scripts/later.py` are the rule.",
        )
    )
    repo = make_repo(tmp_path, law)
    sha = git(repo, "rev-parse", "HEAD~1").strip()
    commit(repo, {"scripts/later.py": "# the rule's own artefact, added after its sha\n"}, "later")

    reds = findings(repo)

    assert [red.detail for red in reds] == [f"NOT PRESENT AT {sha}: scripts/later.py"], [
        red.line() for red in reds
    ]

    (repo / LAW).write_text(
        law.replace("{HEAD}", git(repo, "rev-parse", "HEAD").strip()), encoding="utf-8"
    )
    commit(repo, {"STATE.md": "# moved the pin to the commit that carries it\n"}, "re-pin")

    assert findings(repo) == [], [red.line() for red in findings(repo)]


def test_an_unmerged_whose_every_claim_is_already_at_head_is_an_under_claim(
    tmp_path: Path,
) -> None:
    """§79, other direction: the escape forgives absence, so an unused escape is a false claim.

    §60 read `UNMERGED @ land/protect` while the clamp, `scripts/reap.py` and `make reap` were all
    on the head — a status weaker than the tree, which the gate never looked at.
    """
    repo = make_repo(
        tmp_path, law_of(rule(60, "Clamp", "**UNMERGED @ land/protect**\n\n`scripts/reds.py`."))
    )
    git(repo, "checkout", "-q", "-b", "land/protect")
    commit(repo, {"scripts/elsewhere.py": "# only this branch adds anything\n"}, "branch work")
    git(repo, "checkout", "-q", "-")

    reds = findings(repo)

    assert len(reds) == 1, [red.line() for red in reds]
    assert "UNMERGED @ land/protect is an under-claim" in reds[0].detail, reds[0].detail
    assert reds[0].fix.startswith("mark LANDED @"), reds[0].fix


def test_a_tldr_that_disagrees_with_the_rule_count_is_a_red(tmp_path: Path) -> None:
    """The page's own TL;DR said "43 rules" over 44 headings, and nothing compared the two."""
    repo = make_repo(
        tmp_path,
        law_of(rule(38, "One", "**PROSE**\n\nFine."), front="# Rules\n\n**TL;DR:** 7 rules.\n\n"),
    )

    reds = findings(repo)

    assert [red.detail for red in reds] == ["TL;DR says 7 rules, the page has 1"], [
        red.line() for red in reds
    ]
    assert reds[0].fix == "change the TL;DR to 1 rule", reds[0].fix


def test_the_counts_line_names_rules_here_dated_changelog_and_audited() -> None:
    """ "53" silently summed two pages; a reader could not tell 44 law rules from 9 dated ones."""
    report = law_check.audit(REPO, allow_dirty=True)
    line = law_check.summary(report)
    page_rules = law_check.parse_law(
        (REPO / law_check.LAW_PAGE).read_text(encoding="utf-8"), law_check.LAW_PAGE
    )

    changelog = law_check.parse_changelog(
        (REPO / law_check.CHANGELOG_PAGE).read_text(encoding="utf-8"),
        law_check.CHANGELOG_PAGE,
    )

    assert f"{len(page_rules)} rules here" in line, line
    assert f"{len(changelog)} dated changelog" in line, line
    assert f"{report.rules} audited" in line, line
    assert report.rules == len(page_rules) + len(changelog), line


def test_the_counts_line_prices_the_page_it_is_printing() -> None:
    """§81 at the page's own altitude: the size and rank of the page, so growth is visible."""
    import harness_docs  # pyrefly: ignore[missing-import]

    line = law_check.summary(law_check.audit(REPO, allow_dirty=True))
    promoted = len(harness_docs.PROMOTED)

    assert re.search(
        rf"page \d{{1,3}}( \d{{3}})* B, rank \d+ of {promoted} promoted pages, "
        r"median \d{1,3}( \d{3})* B",
        line,
    ), line


def test_an_invented_sha_says_it_is_not_a_commit_and_to_delete_the_rule(tmp_path: Path) -> None:
    """§35's distinction: a stale pin and a rumour get different fixes."""
    repo = make_repo(
        tmp_path, law_of(rule(59, "Cap", "**LANDED @ deadbeef0**\n\nNo command over 300 s."))
    )

    reds = findings(repo)

    assert len(reds) == 1, [red.line() for red in reds]
    assert "is not a commit in this repository" in reds[0].detail
    assert reds[0].fix == "delete the rule"


# --- the two ways this gate could lie -------------------------------------------------------------


def test_a_dirty_tree_exits_2_and_measures_nothing(tmp_path: Path) -> None:
    """A path that exists only because you just wrote it is not a fact about the tree."""
    repo = make_repo(tmp_path, law_of(rule(38, "Landed", "**PROSE**\n\nNothing to see.")))
    (repo / "scratch.txt").write_text("uncommitted", encoding="utf-8")

    saved = law_check.ROOT
    law_check.ROOT = repo
    try:
        code = law_check.main([])
    finally:
        law_check.ROOT = saved

    assert code == law_check.EXIT_DIRTY, code


def test_a_clone_with_no_law_page_is_not_measured_and_never_green(tmp_path: Path) -> None:
    """The page is tracked, so an absent one means a broken tree — and is still never green: no page
    means nothing measured, and a gate that prints green over zero rules is the lie it exists to
    catch."""
    git(tmp_path, "init", "-q")
    commit(tmp_path, {MAKEFILE: "all:\n\t@true\n"}, "base")

    report = law_check.audit(tmp_path, allow_dirty=True)

    assert report.law_absent, "an absent law page was reported as an audited one"
    assert report.rules == 0


def test_the_law_page_is_tracked_and_its_path_comes_from_the_resolver() -> None:
    """The class this lane closed, asserted from outside the constant.

    `LAW_PAGE` used to be a literal inside the gitignored brief tree (the directory
    `harness-local/agent-workflow/`, then the page name `LAW-QUEUE.md`), which `.gitignore:12`
    excludes: **a history gate over a file `git` cannot carry is a gate over `rm`**, and 35 copies
    in 13 distinct versions proved it while this lane measured the fleet. So the path
    is derived from the one `docs/` root `harness_docs` owns, and the page is in `git ls-files`.
    A revert to a literal, or to a path inside `harness-local/`, fails here.
    """
    import harness_docs  # pyrefly: ignore[missing-import]

    assert str(harness_docs.CANONICAL / "LAW-QUEUE.md") == law_check.LAW_PAGE, law_check.LAW_PAGE
    assert "harness-local" not in law_check.LAW_PAGE
    page = law_check.ROOT / law_check.LAW_PAGE
    assert page.is_file(), f"{law_check.LAW_PAGE} is not in the tree"
    tracked = proc.run(
        ("git", "ls-files", "--error-unmatch", law_check.LAW_PAGE),
        cwd=law_check.ROOT,
        timeout=30,
    )
    assert tracked.ok, f"{law_check.LAW_PAGE} is not tracked: {tracked.stderr}"


# --- the changelog is audited where it governs ----------------------------------------------------


def test_changelog_entries_are_parsed_and_their_dated_block_is_the_status(tmp_path: Path) -> None:
    """The live page is the delta a lane must read, so its paths are audited; the block is its
    date."""
    text = (
        "# Changelog\n\n## 15 Dec — a block\n\n32. **A ruling.** `scripts/reds.py` is named here.\n"
        "    And `scripts/gone.py` is not.\n\n## 14 Dec — older\n\n31. **Older.** Also fine.\n"
    )
    rules = law_check.parse_changelog(text, law_check.CHANGELOG_PAGE)

    assert [rule.number for rule in rules] == [32, 31]
    assert rules[0].status is not None and rules[0].status.kind == "dated"
    assert "15 Dec" in rules[0].block

    repo = make_repo(tmp_path, law_of())
    page = repo / law_check.CHANGELOG_PAGE
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(text, encoding="utf-8")

    assert [red.detail for red in findings(repo)] == [
        "path scripts/gone.py is absent from the tree at HEAD"
    ]


# --- the repository's own law ---------------------------------------------------------------------


def test_the_repository_s_law_is_green_or_only_unresolvable_in_this_clone() -> None:
    """The one test that can catch a lane which edits the law and leaves it red.

    A clone without `land/protect` cannot resolve §60's escape, and that is a fact about the clone.
    Every other red is a defect in the law this lane just rewrote.
    """
    report = law_check.audit(REPO, allow_dirty=True)

    assert not report.law_absent, f"{LAW} is missing from this checkout"
    allowed = [red for red in report.findings if "is not in this clone" in red.detail]
    assert len(allowed) == len(report.findings), [
        red.line() for red in report.findings if "is not in this clone" not in red.detail
    ]
    assert report.rules > 20, f"the law page parsed as {report.rules} rules"
