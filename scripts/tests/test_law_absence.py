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

Then the falsifier's two **directions**, and its two stated **limits**. A retirement is declared at
the true left margin and nowhere else: indented, fenced or quoted it retires nothing and is a red
that says so, one direction each way. A strike resolves *every* name in its span, and a span naming
none is a red. And the limits: a retirement *quotation* does not retire a live rule (changelog entry
39, retired by `"not fully merged"`), while a time-scoped history sentence is about *then* — the
false positive the 16 Dec review found, kept as a test in both spellings.
"""

from __future__ import annotations

import itertools
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import law_check  # noqa: E402  # pyrefly: ignore[missing-import]
import law_claims  # noqa: E402  # pyrefly: ignore[missing-import]
from law_claims import SENTENCE  # noqa: E402  # pyrefly: ignore[missing-import]
from law_fixtures import (  # noqa: E402  # pyrefly: ignore[missing-import]
    MAKEFILE,
    commit,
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


#: The blind review's §106 sentence at `0d3b4680e`, verbatim: **true** history ("was not in this
#: tree at <sha>") that uses a listed absence phrase, so the gate read it as a claim about today.
#: `{HEAD}` is the fixture's first commit, which the test makes sure does **not** yet carry
#: `law_claims.py` — a hardcoded sha absent from the fixture repo proved only that the gate never
#: resolved it.
HISTORY_106 = "`scripts/law_claims.py` was not in this tree at `{HEAD}`, and is now.\n"
#: §128 of the review: the **same words** about a path the named sha's tree **has**. Green at
#: `67937bbe5` where it red at `0d3b4680e`, because the exemption was keyed on "was".
FALSE_HISTORY_128 = "`scripts/law_check.py` was not in this tree at `{HEAD}`, and it is now.\n"

#: §107's shape: `LANDED @ <sha>` plus a retirement word that does **not** open the line.
LANDED_THEN_QUOTED = (
    "**LANDED @ {HEAD}**\n\nThe module `scripts/later.py` is the one that resolves a strike.\n\n"
    "{marker}\n"
)


def landed_then(tmp_path: Path, marker: str) -> Path:
    """A rule whose sha is the base commit and whose body names a file that commit lacks."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    repo = make_repo(
        tmp_path,
        law_of(rule(107, "Retired by a quotation", LANDED_THEN_QUOTED.replace("{marker}", marker))),
    )
    commit(repo, {"scripts/later.py": "# later\n"}, "the later file")
    return repo


def test_a_time_scoped_history_sentence_does_not_red(tmp_path: Path) -> None:
    """The false positive the review found: honest history that uses a listed phrase reds.

    The sha is a **real commit in this fixture** and the gate resolves it: the first commit does
    not carry `scripts/law_claims.py`, HEAD does, so the sentence is true — and true for a reason
    the gate can check, not because `TIMESCOPE` matched a string it never asked about.
    """
    repo = make_repo(tmp_path, law_of(rule(106, "History", f"**PROSE**\n\n{HISTORY_106}")))
    commit(repo, {"scripts/law_claims.py": "# the claims module\n"}, "the claims module")

    report = audit(repo)

    assert report.findings == [], [red.line() for red in report.findings]
    assert report.absence_checks == 1, "the sentence was read, not skipped by a word"
    gate = law_check.Repo(repo)
    before = gate.resolve("HEAD~1")
    assert before and gate.has_path(before, "scripts/law_claims.py") is False, before
    assert gate.has_path("HEAD", "scripts/law_claims.py") is True


def test_a_false_history_sentence_about_a_path_the_named_sha_has_reds(tmp_path: Path) -> None:
    """§128: the regression the review blocked this lane on.

    The words are §106's, the phrase is listed, and the sha is one the fixture really has — whose
    tree carries `scripts/law_check.py`. So the sentence is false about the place it names, and an
    exemption keyed on "was not" made it green one commit after it red.
    """
    repo = make_repo(
        tmp_path,
        law_of(rule(128, "False history", f"**PROSE**\n\n{FALSE_HISTORY_128}")),
        {"scripts/law_check.py": "# the gate\n"},
    )

    assert [red.detail for red in findings(repo)] == [
        "the body calls scripts/law_check.py absent, and HEAD has it"
    ], [red.line() for red in findings(repo)]


def test_a_past_word_alone_no_longer_scopes_a_present_tense_absence(tmp_path: Path) -> None:
    """`until`, `before` and `as of` were the exemption's alternatives and are **vocabulary**.

    "As of today X does not exist" is a claim about now. Each sentence names a different present
    file, so each is proved separately instead of collapsing into one deduplicated red.
    """
    body = "**PROSE**\n\n" + " ".join(
        (
            "`scripts/law_check.py` does not exist before this lane opened it.",
            "As of today, `scripts/law_page.py` does not exist in this tree.",
            "`scripts/law_claims.py` does not exist until the first lane runs it.",
        )
    )
    repo = make_repo(
        tmp_path,
        law_of(rule(129, "Present", body)),
        {f"scripts/{name}": "# x\n" for name in ("law_check.py", "law_page.py", "law_claims.py")},
    )

    report = audit(repo)

    assert report.absence_checks == 3, report.absence_checks
    assert [red.detail for red in report.findings] == [
        f"the body calls scripts/{name} absent, and HEAD has it"
        for name in ("law_check.py", "law_page.py", "law_claims.py")  # sentence order
    ], [red.line() for red in report.findings]


def test_the_time_scope_cannot_match_an_empty_string_or_an_ordinary_word() -> None:
    """The concatenation hazard: an alternative left without its `|` matches the **empty string**.

    Then every absence sentence is silently exempt, the counter keeps rising and the gate stays
    green — the shape of the bug this class exists to catch, living in the class. The pattern is
    built by joining, so the edit is impossible; this test is what says so on the page.
    """
    for text in ("", " ", "\n", "hello", "effaced", "acceded", "the night gate"):
        assert law_claims.TIMESCOPE.search(text) is None, repr(text)
    for text in ("4b98efb9e", "`4b98efb9e`", "15 Dec", "2026-12-14"):
        assert law_claims.TIMESCOPE.search(text) is not None, repr(text)


def test_the_brief_s_own_history_sentence_is_read_as_history(tmp_path: Path) -> None:
    """Two spellings of the same true history sentence, one with a listed phrase and one without.

    "was absent" is not in `ABSENCE` (the list holds "is absent"), so the first was never read —
    the exemption is what makes the *second* one, which does use "absent from the tree" and names
    the head, read as the history it is.
    """
    body = (
        "**PROSE**\n\n`scripts/law_claims.py` was absent at `{HEAD}` and present at HEAD, and\n"
        "`scripts/law_claims.py` was absent from the tree at `{HEAD}`, and present at HEAD.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(107, "History, two spellings", body)))
    commit(repo, {"scripts/law_claims.py": "# the claims module\n"}, "the claims module")

    assert findings(repo) == [], [red.line() for red in findings(repo)]


def test_a_present_tense_absence_about_the_same_path_still_reds(tmp_path: Path) -> None:
    """The converse of the exemption: drop the time scope and the same sentence is a claim about
    today, and today the tree has the file."""
    body = (
        "**PROSE**\n\n`scripts/law_claims.py` is absent from the tree, and nothing reads a\n"
        "strike without it.\n"
    )
    repo = make_repo(
        tmp_path,
        law_of(rule(108, "Now", body)),
        {"scripts/law_claims.py": "# the claims module\n"},
    )

    assert [red.detail for red in findings(repo)] == [
        "the body calls scripts/law_claims.py absent, and HEAD has it"
    ], [red.line() for red in findings(repo)]


def test_a_retirement_word_indented_is_refused_and_reds(tmp_path: Path) -> None:
    """§107: `    MERGED into §60` (four spaces) retired a live `LANDED` rule and skipped its sha.

    A status that hides is worse than one that is refused: the rule stays `LANDED`, the sha is
    asked its question, and the page is told why the word did nothing.
    """
    repo = landed_then(tmp_path, "    MERGED into §60")

    report = audit(repo)

    assert (report.landed, report.terminal) == (1, 0), (report.landed, report.terminal)
    details = [red.detail for red in report.findings]
    assert details[0].startswith("the retirement word does not open the line"), details
    assert details[1].endswith(": scripts/later.py") and "NOT PRESENT AT " in details[1], details


def test_a_retirement_word_inside_a_fence_retires_nothing_and_is_not_refused(
    tmp_path: Path,
) -> None:
    """A fence is a **quotation**, so refusing it bought loudness and cost the page its own syntax.

    It was refused, and the red told a page author illustrating the syntax to "declare it at the
    left margin" — advice that is wrong for a quotation, with no escape. The refusal was never the
    safety: the rule stays `LANDED` and its sha is asked either way, which is what this asserts.
    """
    repo = landed_then(tmp_path, "```\nMERGED into §60\n```")

    report = audit(repo)

    assert (report.landed, report.terminal) == (1, 0), (report.landed, report.terminal)
    assert not any("retirement word" in red.detail for red in report.findings), [
        red.line() for red in report.findings
    ]
    assert report.findings[0].detail.startswith("NOT PRESENT AT ")


def test_a_fenced_illustration_of_the_syntax_does_not_red(tmp_path: Path) -> None:
    """§150: a `PROSE` rule showing the retirement syntax in a fence is prose about the syntax."""
    body = (
        "**PROSE**\n\nA retirement is declared, never mentioned. The syntax is:\n"
        "```\nMERGED into §60 (owner, 15 Dec)\n```\nand it must open the line.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(150, "Syntax", body)))

    assert findings(repo) == [], [red.line() for red in findings(repo)]


def test_an_indented_illustration_of_the_syntax_does_not_red(tmp_path: Path) -> None:
    """§151: the same illustration four spaces in. A `PROSE` rule has no sha for the word to buy
    back, so refusing it was a red about formatting with no claim behind it."""
    body = (
        "**PROSE**\n\nA retirement is declared, never mentioned. The syntax is:\n\n"
        "    MERGED into §60 (owner, 15 Dec)\n\nand it must open the line.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(151, "Syntax, indented", body)))

    assert findings(repo) == [], [red.line() for red in findings(repo)]


def test_a_dated_changelog_entry_recording_a_retirement_shape_is_not_refused(
    tmp_path: Path,
) -> None:
    """§40: the dated changelog is "the record of what was true then, not audited against today",
    and the refusal audited its formatting anyway."""
    changelog = (
        "# Changelog\n\n## 16 Dec · the probe retired\n\n"
        "40. **16 Dec — a probe retired.** It measured nothing, so it went.\n"
        "    Withdrawn: the probe measured nothing, and `scripts/reds.py` still gates.\n"
    )
    repo = make_repo(
        tmp_path,
        law_of(rule(40, "Live", "**PROSE**\n\nNothing here to audit.\n")),
        {law_check.CHANGELOG_PAGE: changelog},
    )

    report = audit(repo)

    assert not any("retirement word" in red.detail for red in report.findings), [
        red.line() for red in report.findings
    ]


def test_a_single_quoted_retirement_does_not_retire_a_landed_rule(tmp_path: Path) -> None:
    """`'merged'` on the status line retired a `LANDED` rule; `QUOTED` stripped only `"…"`.

    A quotation is a rule *reporting* someone else's retirement, so the word is not read — and
    because it is not at the left margin it is not refused either: it is a mention, like §69's.
    """
    body = (
        "**LANDED @ {HEAD}** — the owner called it 'merged', and `scripts/reds.py` is what it "
        "measured."
    )
    repo = make_repo(tmp_path, law_of(rule(108, "Quoted status", body)))

    report = audit(repo)

    assert (report.landed, report.terminal) == (1, 0), (report.landed, report.terminal)
    assert findings(repo) == [], [red.line() for red in findings(repo)]


def test_a_retirement_word_at_the_true_left_margin_still_retires(tmp_path: Path) -> None:
    """The control for the three shapes above: declared at the margin, the rule is a record.

    Two decorations declare — plain and bold — and one more is the blockquote a status line wears.
    """
    for index, marker in enumerate(
        ("**MERGED into §60 (owner, 15 Dec)**", "> **MERGED into §60 (owner, 15 Dec)**")
    ):
        repo = landed_then(tmp_path / f"declared{index}", marker)

        report = audit(repo)

        assert (report.landed, report.terminal) == (0, 1), (marker, report.landed, report.terminal)
        assert findings(repo) == [], [red.line() for red in findings(repo)]


def test_a_retirement_behind_a_bullet_a_pipe_or_a_nested_quote_is_refused(tmp_path: Path) -> None:
    """Three shapes retired nothing **and** red nothing — the outcome the page calls worse than a
    refusal.

    `REFUSED`'s lead could not cross `-`, `|` or a second `>`, so a page author writing a
    retirement in a list, a table or a nested quotation got neither a retirement nor a red. And
    `* MERGED` **declared**, because `*` is both bold and a list bullet: the same list, two
    verdicts, and the one that declared also bought back the sha check.

    The review at `890668ae5` found the class one spelling short: `+`, an ordered `1.`/`1)` and a
    checkbox `- [x]` are the **markdown lists a person writes**, and none of them crossed the lead
    either — so the page's "a bullet … is refused **whatever the status**" was false for three of
    the forms a bullet takes. Every form below is now refused on a rule the word cannot retire.
    """
    for index, marker in enumerate(
        (
            "- MERGED into §60 (owner, 15 Dec)",
            "* MERGED into §60 (owner, 15 Dec)",
            "+ MERGED into §60 (owner, 15 Dec)",
            "1. MERGED into §60 (owner, 15 Dec)",
            "1) **MERGED into §60** (owner, 15 Dec)",
            "- [x] MERGED into §60 (owner, 15 Dec)",
            "| MERGED into §60 | owner, 15 Dec |",
            "> > MERGED into §60 (owner, 15 Dec)",
        )
    ):
        repo = landed_then(tmp_path / f"hidden{index}", marker)

        report = audit(repo)

        assert (report.landed, report.terminal) == (1, 0), (marker, report.landed, report.terminal)
        assert report.findings[0].detail.startswith("the retirement word does not open the line"), [
            red.line() for red in report.findings
        ]


def test_one_strike_over_two_present_names_reds_both(tmp_path: Path) -> None:
    """§96: `~~`a` and `b`~~` printed `ok … asserted absent` — the span was probed as one name.

    A strike is the page's spelling for "the tree does not have this", so every name inside the
    span is resolved like the path it names.
    """
    body = (
        "**PROSE**\n\nThe two files (~~`scripts/reds.py` and `scripts/later.py`~~) never landed.\n"
    )
    repo = make_repo(tmp_path, law_of(rule(96, "Two names", body)), {"scripts/later.py": "# x\n"})

    assert [red.detail for red in findings(repo)] == [
        "struck name is at HEAD: scripts/later.py",
        "struck name is at HEAD: scripts/reds.py",
    ], [red.line() for red in findings(repo)]


def test_a_strike_that_names_no_path_is_a_red(tmp_path: Path) -> None:
    """`~~scripts/*.py~~` printed `ok … asserted absent`: a glob names no path, so nothing was
    probed and the reader was told an absence had been verified."""
    repo = make_repo(
        tmp_path,
        law_of(rule(99, "Glob", "**PROSE**\n\nNot one of ~~scripts/*.py~~ was committed.\n")),
    )

    assert [red.detail for red in findings(repo)] == [
        "a strike names no path or target: scripts/*.py"
    ], [red.line() for red in findings(repo)]


def test_a_bare_struck_make_target_is_asked_about_the_makefile(tmp_path: Path) -> None:
    """§165: `~~make who~~` — no backticks, the way a person writes it — printed "a strike names no
    path or target", a red for the tree it was asking about and not for a claim.

    Inside a strike the span **is** the name, so the guard that keeps bare `make it` English is
    unnecessary there: the target is read and asked about the Makefile like the backticked one.
    """
    repo = make_repo(
        tmp_path,
        law_of(rule(165, "Instrument", "**PROSE**\n\nThe row (~~make who~~) never landed.\n")),
    )

    report = audit(repo)

    assert report.findings == [], [red.line() for red in report.findings]
    assert "struck target, asserted absent: make who" in " ".join(n.text for n in report.notes)


def test_a_bare_struck_make_target_the_makefile_declares_is_a_red(tmp_path: Path) -> None:
    """The other direction, and the branch that had no test at all: the fixture's `Makefile`
    declares `reds`, so a bare struck claim about it is an absence the tree contradicts."""
    repo = make_repo(
        tmp_path,
        law_of(rule(160, "Receipt", "**PROSE**\n\nThe row (~~make reds~~) never landed.\n")),
    )

    assert [red.detail for red in findings(repo)] == ["struck target is at HEAD: make reds"], [
        red.line() for red in findings(repo)
    ]


#: A pronoun opening a sentence whose absence phrase names nothing — the shape §170 proved the gate
#: cannot see. The page must not write it, because nothing else would say so.
PRONOUN = re.compile(r"^(?:It|This|That|They|These|Those)\b")


def test_the_live_page_does_not_write_the_pronoun_shape_the_gate_cannot_see() -> None:
    """§170's gap, made a **page** rule: "`probe-absent` … / It does not exist at HEAD" → 0 reds.

    `false_absences` resolves a name only inside the absence phrase's own sentence, so a sentence
    that denies an absence it never names is unreachable, and the widest window that would reach it
    reds the honest "the file was deleted in `abc123`. It is gone." The gate states the gap; this
    is the check that the page cannot quietly walk back into it.
    """
    page = (law_check.ROOT / law_check.LAW_PAGE).read_text(encoding="utf-8")
    offenders: list[str] = []
    for parsed in law_check.parse_law(page, law_check.LAW_PAGE):
        sentences = [" ".join(s.split()) for s in SENTENCE.split(" ".join(parsed.body.split()))]
        for before, sentence in itertools.pairwise(sentences):
            if not any(phrase in sentence.casefold() for phrase in law_claims.ABSENCE):
                continue
            at = min(
                sentence.casefold().find(phrase)
                for phrase in law_claims.ABSENCE
                if phrase in sentence.casefold()
            )
            names = law_claims.path_claims(
                sentence[max(0, at - law_claims.NEAR[0]) : at + law_claims.NEAR[1]], frozenset()
            )
            if names or not PRONOUN.search(sentence):
                continue
            if law_claims.path_claims(before, frozenset()):
                offenders.append(f"§{parsed.number}: {sentence}")
    assert offenders == [], offenders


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
        f"`scripts/law_check.py` was not in this tree at `{UNRESOLVABLE_SCOPES[0]}`, and it is now.",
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


def test_a_symbolic_ref_places_a_history_sentence_where_the_sha_it_names_does(tmp_path: Path) -> None:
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

    `scripts/reds.py` is in the fixture's **base** commit, so `HEAD~1`'s tree carries it and the same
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
