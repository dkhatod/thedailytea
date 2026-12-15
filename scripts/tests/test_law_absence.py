"""The absence side of the law: the tree **has** something the page says it does not.

`184b510e3`'s blind review forged four passes through `make law-check` at `49db40b0c`, and two of
them were live on the shipped page: `~~quick.py~~` printed `ok … asserted absent` while
`scripts/quick.py` was at HEAD, and §81's body called the same file absent while
`git show 49db40b0c:scripts/quick.py | grep -c 'partial\\|recent-red'` → **12**, one commit
after its status line was flipped to `LANDED`. An assertion of absence is the one claim a
presence-checking gate cannot see, so each shape it hid in gets one test here, with the page's own
sentence as the fixture wherever there is one:

- **(c) a struck name.** The probe compared the exact repo-relative path, so a basename in a
  subdirectory (`~~quick.py~~` → `scripts/quick.py`) and any casing variant never matched. Both are
  the name a reader opens on this checkout, so both red.
- **(d) a terminal word below the status line.** `LANDED @ <sha>` on line 1 and `MERGED into §60` on
  line 3 was counted `LANDED` and checked by nothing — the parser read the first line only. And its
  other half: a rule the page retires is a **record**, so its names are still checked; "terminal"
  buys the status and the sha, never a free pass over the body.
- **(e) a body sentence.** No falsifier read prose: "No remote contains `scripts/law_check.py`" was
  green. The rules already name paths, so a sentence that calls a named path absent, while the tree
  has it, is a red — read across the wrapped line, because §81's claim straddles three of them.

The last two tests are the falsifier's stated **limit**: a retirement *quotation* does not retire a
live rule (changelog entry 39, retired by `"not fully merged"`), and a time-scoped history sentence
is not a present-tense claim about the tree.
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
    MAKEFILE,
    findings,
    law_of,
    make_repo,
    rule,
)

#: §46's sentence at `49db40b0c`, verbatim: the strike the gate certified `ok`.
STRUCK_LINE_124 = (
    "`discover_entry_points` globs **`harness/*/*.py` only**, so the gates that landed that night\n"
    "(`scripts/reviews.py`, `facts.py`, `life.py` — and ~~`quick.py`~~, which did **not** land\n"
    "`make law-check` caught this rule claiming) are **structurally invisible** to it.\n"
)

#: §81's sentence at `49db40b0c`, verbatim: an absence asserted by a body whose status is LANDED.
ABSENT_S81 = (
    "**At HEAD the four clauses are aspiration, not fact** — the file does not\n"
    "exist and `grep -c 'partial|recent-red' scripts/quick.py` → **0**, so it was `UNMERGED`.\n"
)


def audit(repo: Path) -> law_check.Report:
    """The whole report, not just its findings: half these tests ask about a *count*."""
    return law_check.audit(repo, allow_dirty=True)


def night_gates(tmp_path: Path) -> Path:
    """§46's fixture at HEAD: the four gates exist, and `quick.py` is one of them."""
    return make_repo(
        tmp_path,
        law_of(rule(46, "Registry", f"**LANDED @ {{HEAD}}**\n\n{STRUCK_LINE_124}")),
        {
            "scripts/reviews.py": "# reviews\n",
            "scripts/facts.py": "# facts\n",
            "scripts/life.py": "# life\n",
            "scripts/quick.py": "# quick, at HEAD\n",
            MAKEFILE: "all:\n\t@true\nreds:\n\t@true\nlaw-check:\n\t@true\n",
        },
    )


def test_a_struck_basename_in_a_subdirectory_reds_on_the_page_s_own_sentence(
    tmp_path: Path,
) -> None:
    """Forgery (c), live at line 124: `~~quick.py~~` was `ok` against `scripts/quick.py`.

    The strike is the page's own assertion that the tree does not have the name, so the probe must
    resolve a bare name the way `missing_paths` already does — by basename, in any directory.
    """
    reds = findings(night_gates(tmp_path))

    assert [red.detail for red in reds] == ["struck name is at HEAD: quick.py"], [
        red.line() for red in reds
    ]
    assert reds[0].fix.startswith("un-strike it"), reds[0].fix


def test_a_struck_casing_variant_of_a_tracked_path_reds(tmp_path: Path) -> None:
    """`~~LAW_CHECK.py~~` and the lowercase path — the checkout folds case, so both open."""
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                92,
                "Case",
                "**PROSE**\n\n~~LAW_CHECK.py~~ and ~~docs/harness/law-queue.md~~ never landed.\n",
            )
        ),
        {"scripts/law_check.py": "# the gate\n", "docs/harness/LAW-QUEUE.md": "# the law\n"},
    )

    assert [red.detail for red in findings(repo)] == [
        "struck name is at HEAD: LAW_CHECK.py",
        "struck name is at HEAD: docs/harness/law-queue.md",
    ], [red.line() for red in findings(repo)]


def test_a_terminal_word_below_the_status_line_retires_the_rule(tmp_path: Path) -> None:
    """Forgery (d): `LANDED @ <sha>` on line 1, `MERGED into §60` on line 3 → counted `LANDED`."""
    body = (
        "**LANDED @ {HEAD}**\n\nThe renderer is in the tree.\nMERGED into §60 (owner, 15 Dec)\n\n"
        "Then a body line.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(93, "Merged late", body)))

    report = audit(repo)

    assert (report.landed, report.terminal) == (0, 1), (report.landed, report.terminal)


def test_a_terminal_rule_still_pays_the_names_its_body_carries(tmp_path: Path) -> None:
    """A retired rule is a **record**: it buys the status and the sha, never a free pass.

    The free pass was the case that mattered — `> **MERGED into §60**` as the first line took the
    rule off the audit entirely, so a body naming a path that exists nowhere passed as history.
    """
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                99,
                "Quoted",
                "> **MERGED into §60 (owner, 15 Dec)**\n\n`scripts/never_existed.py` is gone.\n",
            )
        ),
    )

    report = audit(repo)

    assert (report.landed, report.terminal) == (0, 1), (report.landed, report.terminal)
    assert [red.detail for red in report.findings] == [
        "path scripts/never_existed.py is absent from the tree at HEAD"
    ], [red.line() for red in report.findings]


def test_a_body_sentence_calling_a_present_path_absent_is_a_red(tmp_path: Path) -> None:
    """Forgery §100: "No remote contains …" — green, because nothing read the sentence."""
    repo = make_repo(
        tmp_path,
        law_of(
            rule(
                100,
                "The deliberate lie",
                "**PROSE**\n\nNo remote contains `scripts/reds.py`, and it is not in this tree.\n",
            )
        ),
    )

    assert [red.detail for red in findings(repo)] == [
        "the body calls scripts/reds.py absent, and HEAD has it"
    ], [red.line() for red in findings(repo)]


def test_the_absent_claim_is_read_across_the_wrapped_line_that_carries_it(tmp_path: Path) -> None:
    """§81's sentence splits `does not` from `exist` across a wrap, so a line scan sees none."""
    repo = make_repo(
        tmp_path,
        law_of(rule(81, "Cap", f"**PROSE**\n\n{ABSENT_S81}")),
        {
            "scripts/quick.py": "partial\nrecent-red\n",
            "scripts/tests/test_quick_row.py": "# the row\n",
        },
    )

    assert [red.detail for red in findings(repo)] == [
        "the body calls scripts/quick.py absent, and HEAD has it"
    ], [red.line() for red in findings(repo)]


def test_a_quoted_retirement_does_not_retire_a_live_rule(tmp_path: Path) -> None:
    """Entry 39 quotes `"not fully merged"`, was counted terminal, and nothing checked it.

    A rule is retired by a **line that says so**, or by the word on its own status line — not by a
    word inside quotation marks, which is a rule *reporting* someone else's retirement.
    """
    body = (
        '**PROSE**\n\n`git branch -d` refused **12/12** ("not fully merged") because a landing "\n'
        "rewrites history: ancestry is not patch identity, and `scripts/reds.py` is what it "
        "measured.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(39, "Supersession", body)))

    report = audit(repo)

    assert (report.terminal, report.prose) == (0, 1), (report.terminal, report.prose)


def test_a_prose_merged_inside_a_body_does_not_retire_a_landed_rule(tmp_path: Path) -> None:
    """§69 says "on the merged head"; the first paragraph scope retired it, so a rule read as gone.

    The boundary is a **declaration**: the word opens a line, or it sits on the status line. A
    mention in the middle of a sentence is a rule talking about a head or a move (§60's "merged
    here from §62"), and the cost of a wider keyword match is a live rule checked by nothing.
    """
    body = (
        "**LANDED @ {HEAD}**\n\n`land-final` measured it, and the render wasted the work on the "
        "merged head while the branch reported a cleaner number for `scripts/reds.py`.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(69, "Generated", body)))

    report = audit(repo)

    assert (report.landed, report.terminal) == (1, 0), (report.landed, report.terminal)


def test_a_time_scoped_history_sentence_is_not_a_present_tense_absence_claim(
    tmp_path: Path,
) -> None:
    """The falsifier's stated limit: §81 keeps its measured history, and history is not a claim now.

    The sentence names the head it measured and the command it ran, which is what §63 asks of a
    claim — so reading it as "the tree does not have this" would be the gate inventing its subject.
    """
    body = (
        "**PROSE**\n\nWhen this rule was written the renderer was on `lane/quick-fixes` and "
        "`grep -c 'partial|recent-red' scripts/quick.py` → **0** on that head; at HEAD it is **12**"
        " and `scripts/quick.py` is in the tree.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(81, "Cap", body)), {"scripts/quick.py": "partial\n"})

    assert findings(repo) == [], [red.line() for red in findings(repo)]
