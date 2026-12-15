"""A time scope is a **place the gate can resolve** — the falsifier's one excuse, both ways.

`law_claims.ABSENCE` is a list of words, not a tense, so a history sentence is safe only because it
names a *place*: `` `law_claims.py` was not in this tree at `4b98efb9e` `` is about that commit's
tree, and that commit's tree is a fact `git cat-file -e` answers. Three ways that excuse was
cheaper than the fact it stood for, all found by the blind review at `890668ae5`:

- **a hex run that is not a commit** (`abcdef1`, and a count, `1234567`, or a date written without
  dashes, `20261215`) matched `SHA_SCOPE`, `has_path` returned `False` for a failing `cat-file`, and
  the sentence was exempt — a typo buying silence for a claim the tree contradicts.
- **a ref was not a scope at all** (`HEAD~12`), so the same true fact red as a ref and was green as
  the sha it names: two spellings of one place, two verdicts.
- **the ref/sha reads only one path** if the resolution is per sentence. It is not: `has_path` is
  asked per (place, path), so one sentence can red for one name and be exempt for the next, which is
  right — and is pinned here so it is not "fixed" into a sentence-wide verdict later.

Split out of `test_law_absence.py` when that file passed its 700-line budget: one responsibility,
the scope, rather than a longer file. The fixtures are `law_fixtures`' real `git init` repositories,
the same ones the other two law suites use.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import law_check  # noqa: E402  # pyrefly: ignore[missing-import]
from law_fixtures import (  # noqa: E402  # pyrefly: ignore[missing-import]
    commit,
    findings,
    law_of,
    make_repo,
    rule,
)


def audit(repo: Path) -> law_check.Report:
    """The gate over a fixture, `--allow-dirty`: the fixture writes and commits the page."""
    return law_check.audit(repo, allow_dirty=True)


#: §106's sentence at `0d3b4680e`, verbatim: **true** history ("was not in this tree at <sha>") that
#: uses a listed absence phrase. `{HEAD}` is the fixture's first commit, which does not yet carry
#: `law_claims.py` — a hardcoded sha absent from the fixture would prove only that `cat-file` fails.
HISTORY_106 = "`scripts/law_claims.py` was not in this tree at `{HEAD}`, and is now.\n"


#: The blind review's §900 and §902 scopes, verbatim: all three are **hex-shaped** and none is a
#: commit in this fixture (nor a date `DATE_SCOPE` accepts, which is the `20\d\d-\d\d-\d\d` form).
#: `has_path` on a failing `cat-file` is `False`, so `not any(…)` was `True` for a sha the clone
#: cannot resolve and the sentence was exempt — a typo, or a count, buying silence.
UNRESOLVABLE_SCOPES = ("abcdef1", "1234567", "20261215")


def test_a_scope_that_does_not_resolve_is_a_typo_not_a_place(tmp_path: Path) -> None:
    """§900/§902: three hex runs exempted a sentence the tree contradicts.

    A time scope is a **place this module can resolve** — that is the whole reason a sha excuses a
    sentence and the word *was* does not. An unresolvable sha is not a place, so it is not a scope,
    and a sentence whose only scope is a typo is read as the present-tense claim it is.
    """
    sentences = (
        (
            f"`scripts/law_check.py` was not in this tree at "
            f"`{UNRESOLVABLE_SCOPES[0]}`, and it is now."
        ),
        f"The count was {UNRESOLVABLE_SCOPES[1]} and `scripts/law_page.py` does not exist at HEAD.",
        f"`scripts/law_claims.py` does not exist, dated {UNRESOLVABLE_SCOPES[2]}.",
    )
    repo = make_repo(
        tmp_path,
        law_of(rule(900, "Three typos", "**PROSE**\n\n" + " ".join(sentences))),
        {f"scripts/{name}.py": "# x\n" for name in ("law_check", "law_page", "law_claims")},
    )

    report = audit(repo)

    assert report.absence_checks == 3, report.absence_checks
    assert [red.detail for red in report.findings] == [
        f"the body calls scripts/{name}.py absent, and HEAD has it"
        for name in ("law_check", "law_page", "law_claims")
    ], [red.line() for red in report.findings]


def test_a_scope_that_does_resolve_still_excuses_the_name_its_tree_lacks(tmp_path: Path) -> None:
    """The green control for the test above: the same sentence with a real sha stays history.

    Without this pair the fix above could pass by making every scope fail to scope, which would red
    honest history that `test_a_time_scoped_history_sentence_does_not_red` already protects. This
    one proves the **resolution** is what decides, on one fixture and one pair of sentences.
    """
    repo = make_repo(
        tmp_path,
        law_of(rule(901, "One typo, one place", "**PROSE**\n\n" + HISTORY_106)),
    )
    commit(repo, {"scripts/law_claims.py": "# the claims module\n"}, "the claims module")

    report = audit(repo)

    assert report.findings == [], [red.line() for red in report.findings]
    assert report.absence_checks == 1, report.absence_checks


def test_a_symbolic_ref_places_a_sentence_where_the_sha_it_names_does(tmp_path: Path) -> None:
    """§8 of the review: the same true fact reds as `HEAD~1` and is green as the sha.

    `TIMESCOPE` is hex-shaped, so a ref was not a scope at all and honest history written with one
    was read as a claim about today. The gate already resolves refs (`Repo.resolve`), so a scope is
    resolved before it decides: a ref that names a commit whose tree lacks the path is the same
    place as the sha, and the page may spell it either way.
    """
    repo = make_repo(
        tmp_path,
        law_of(
            rule(130, "History by ref", f"**PROSE**\n\n{HISTORY_106.replace('{HEAD}', 'HEAD~1')}")
        ),
    )
    commit(repo, {"scripts/law_claims.py": "# the claims module\n"}, "the claims module")

    report = audit(repo)

    assert report.findings == [], [red.line() for red in report.findings]
    assert report.absence_checks == 1, "the sentence was read, not skipped"
    gate = law_check.Repo(repo)
    before = gate.resolve("HEAD~1")
    assert before and gate.has_path(before, "scripts/law_claims.py") is False, before


def test_a_symbolic_ref_whose_tree_has_the_path_still_reds(tmp_path: Path) -> None:
    """The control: resolving a ref must not become a new way to buy silence.

    `scripts/reds.py` is in the fixture's **base** commit, so `HEAD~1`'s tree carries it, and the
    same
    words are false about the place they name — a red, before and after the ref was made a scope.
    """
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                131,
                "Not history",
                "**PROSE**\n\n`scripts/reds.py` was not in this tree at `HEAD~1`, and it is now.\n",
            )
        ),
    )

    assert [red.detail for red in findings(repo)] == [
        "the body calls scripts/reds.py absent, and HEAD has it"
    ], [red.line() for red in findings(repo)]


def test_a_scoped_sentence_is_asked_about_every_path_it_names(tmp_path: Path) -> None:
    """§901 gave one red, and that is the gate being **right**, not narrow.

    The review's sentence is false about `scripts/law_check.py` (the named sha has it → red) and
    true about `scripts/law_claims.py` (that tree lacks it → exempt), so one red is the answer.
    `has_path` is asked per (sha, path), not per sentence: both false paths red. Sorted, because the
    claims in one sentence come out of a set and the reds' order is the set's, not the sentence's.
    """
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                132,
                "Two false paths",
                "**PROSE**\n\n`scripts/a1.py` and `scripts/a2.py` were not in this tree at "
                "`{HEAD}`, and they are now.\n",
            )
        ),
        {"scripts/a1.py": "# a1\n", "scripts/a2.py": "# a2\n"},
    )

    assert sorted(red.detail for red in findings(repo)) == [
        "the body calls scripts/a1.py absent, and HEAD has it",
        "the body calls scripts/a2.py absent, and HEAD has it",
    ], [red.line() for red in findings(repo)]
