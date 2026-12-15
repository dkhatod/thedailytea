"""`make reviews` and `make crit`: the ledger that can overrule an author, and its three reds.

**What this file guards, in one sentence each.** A review is of a sha, so a `subject_sha` that is
not in the repository is red. A review expires, so a row with no `expires` is red — that is the
field whose absence would let a verdict certify a tree for ever. A finding is not a paragraph, so a
finding that is in no `evidence/reds.jsonl` row and not explicitly discharged is red. And the page
critique is a record of somebody looking, so it refuses a path that holds no rendered artefact
rather than writing a plausible row about nothing.

**What it cannot see.** It pins the *semantics* of the reader, not the tree: these ledgers are
written by hand here, so a test can say which state exits which code and not whether any reviewer
was honest. That limit is `scripts/reviews.py`'s own `What it cannot see` section, quoted there
because a reader of this file needs it more than a reader of the module.

FALSIFIER, run before trusting this file (the three the brief names, each pasted in the report):
delete a row's `expires` -> `test_a_row_with_no_expiry_is_red`; point a `subject_sha` at an object
Git has never held -> `test_a_subject_sha_git_does_not_hold_is_red`; leave a finding in no `reds`
row -> `test_a_finding_in_no_reds_row_is_red`. If any of the three stays green, the ledger is a
scrapbook and this file is its cover.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import reviews  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

TODAY = "2026-12-14"


def _git(repo: Path, *args: str) -> None:
    done = proc_run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=repo, timeout=60
    )
    assert done.ok, done.output


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A scratch repository with one commit, so `subject_sha` has something real to point at."""
    _git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "page.html").write_text("<!doctype html><h1>the daily tea</h1>\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a page\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "init")
    return tmp_path


def _head(repo: Path) -> str:
    done = proc_run(("git", "rev-parse", "--short=9", "HEAD"), cwd=repo, timeout=60)
    return str(done.stdout).strip()


def _row(repo: Path, **over: object) -> dict[str, object]:
    """One valid row: the shape `REVIEW.md` fixes, overidden one key at a time by each test."""
    row: dict[str, object] = {
        "id": "2026-12-14-a-subject",
        "subject": "page.html",
        "subject_sha": _head(repo),
        "reviewer": "a-reviewer",
        "independence": "blind-fresh",
        "grid": "4 clauses + lie",
        "findings": [],
        "verdict": "trustworthy with the stated gap",
        "tested": ["null"],
        "at": "2026-12-14T10:00Z",
        "expires": "2027-01-13",
    }
    row.update(over)
    return row


def _ledger(
    tmp_path: Path, rows: list[dict[str, object]], reds: list[dict[str, object]] | None = None
) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "reviews.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    (tmp_path / "reds.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in reds or []), encoding="utf-8"
    )
    return path


def _run(tmp_path: Path, *args: str) -> int:
    return reviews.main(
        [*args, "--ledger", str(tmp_path / "reviews.jsonl"), "--reds", str(tmp_path / "reds.jsonl")]
    )


# --- the three reds the brief names, one test each ------------------------------------------------


def test_a_row_with_no_expiry_is_red(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`expires` is the field whose absence lets a verdict certify a tree for ever: it must red."""
    row = _row(repo)
    del row["expires"]
    _ledger(tmp_path, [row])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    said = capsys.readouterr().out
    assert "MISSING" in said and "expires" in said, said


def test_a_subject_sha_git_does_not_hold_is_red(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A review is of a sha. `deadbeef0` is not a sha this repository has ever held."""
    _ledger(tmp_path, [_row(repo, subject_sha="deadbeef0")])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    said = capsys.readouterr().out
    assert "MISSING SHA" in said and "deadbeef0" in said, said


def test_a_finding_in_no_reds_row_is_red(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unaddressed finding is a `reds` row, not a paragraph: a ref in no row is red."""
    row = _row(
        repo,
        findings=[
            {
                "ref": "nobody-tracks-this",
                "text": "the page prints — with exit 0",
                "caught_by": "review",
            }
        ],
    )
    _ledger(tmp_path, [row])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    said = capsys.readouterr().out
    assert "UNTRACKED FINDING" in said and "nobody-tracks-this" in said, said


def test_the_same_finding_is_green_once_a_reds_row_names_it(repo: Path, tmp_path: Path) -> None:
    """The discharge path, proven: the *only* thing that changed is the `reds` row."""
    row = _row(
        repo,
        findings=[
            {"ref": "tracked", "text": "the page prints — with exit 0", "caught_by": "review"}
        ],
    )
    _ledger(tmp_path, [row], [{"id": "tracked", "state": "accepted"}])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 0


def test_a_forward_row_may_not_discharge_its_own_finding(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`addressed` is legal only on a quarantined row; otherwise a reviewer acquits itself."""
    row = _row(
        repo,
        findings=[{"ref": "mine", "text": "a real defect", "caught_by": "review"}],
        addressed=[0],
    )
    _ledger(tmp_path, [row])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    assert "SELF-DISCHARGE" in capsys.readouterr().out


def test_a_quarantined_row_may_discharge_what_it_found(repo: Path, tmp_path: Path) -> None:
    """The other half of the rule: a backfilled or author row is a record, and may say so."""
    for over in ({"backfilled": True}, {"independence": "not_applicable (author)"}):
        row = _row(
            repo,
            findings=[{"ref": "mine", "text": "a real defect", "caught_by": "review"}],
            addressed=[0],
            **over,
        )
        _ledger(tmp_path, [row])
        assert _run(tmp_path, "--check", "--root", str(repo)) == 0, over


def test_self_is_not_an_independence(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A reviewer who built it is a second opinion: the ledger refuses the word, not the work."""
    _ledger(tmp_path, [_row(repo, independence="self")])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    assert "INDEPENDENCE" in capsys.readouterr().out


def test_a_verdict_outside_the_vocabulary_is_red(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`VERDICTS` is a closed set; anything else is an essay, and an essay cannot be counted."""
    _ledger(tmp_path, [_row(repo, verdict="pretty good overall")])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    assert "VERDICT" in capsys.readouterr().out


# --- who caught it: the one field that says whether a gate catches, not whether it runs ----------

#: Seven findings, six proven and one the record does not place. `nm` is the sixth part of the line
#: only because the fixture's one unproven finding has to be visible somewhere — it is excluded
#: from the denominator, never counted in it.
FIXTURE = ("gate", "gate", "review", "review", "review", "owner", None)


def _findings_of(classes: tuple[str | None, ...]) -> list[dict[str, object]]:
    return [
        {"ref": f"fixture-{index}", "text": f"finding {index}", "caught_by": caught}
        for index, caught in enumerate(classes)
    ]


def test_the_recall_line_counts_who_caught_each_finding(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The printed line, exactly: 2 gate + 3 review + 1 owner in the sample of 6, 1 excluded."""
    row = _row(
        repo, findings=_findings_of(FIXTURE), backfilled=True, addressed=list(range(len(FIXTURE)))
    )
    _ledger(tmp_path, [row])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 0
    said = capsys.readouterr().out
    assert "gate 2/6 (33%) · review 3/6 · owner 1/6 · nm 1" in said, said


def test_a_finding_with_no_caught_by_is_red(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A finding that says nothing about who caught it cannot be measured, so it reds."""
    row = _row(
        repo,
        findings=[{"ref": "unclassified", "text": "who caught this?"}],
        backfilled=True,
        addressed=[0],
    )
    _ledger(tmp_path, [row])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    said = capsys.readouterr().out
    assert "NO CAUGHT_BY" in said and "2026-12-14-a-subject" in said, said


def test_a_caught_by_outside_the_vocabulary_is_red(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`sometimes` is an essay: the set is gate · review · owner, or null for not measured."""
    row = _row(
        repo,
        findings=[{"ref": "vague", "text": "a real defect", "caught_by": "sometimes"}],
        backfilled=True,
        addressed=[0],
    )
    _ledger(tmp_path, [row])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 1
    said = capsys.readouterr().out
    assert "CAUGHT_BY" in said and "sometimes" in said, said


def test_a_null_caught_by_is_not_measured_and_prints_nm_with_no_percentage(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No percentage without its denominator: with nothing measured the line prints `0/0`."""
    row = _row(
        repo,
        findings=[{"ref": "unproven", "text": "a real defect", "caught_by": None}],
        backfilled=True,
        addressed=[0],
    )
    _ledger(tmp_path, [row])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 0
    said = capsys.readouterr().out
    assert "gate 0/0 · review 0/0 · owner 0/0 · nm 1" in said, said
    assert "0/0 (" not in said, said


def test_the_next_gate_names_the_largest_review_class(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The decision the number exists to change: a class for the next instrument, not a hunch."""
    rows = [
        _row(
            repo,
            id="first",
            subject="scripts/a.py",
            findings=_findings_of(("review", "review", "gate")),
            backfilled=True,
            addressed=[0, 1, 2],
        ),
        _row(
            repo,
            id="second",
            subject="scripts/b.py (the other subject)",
            findings=_findings_of(("review",)),
            backfilled=True,
            addressed=[0],
        ),
    ]
    _ledger(tmp_path, rows)
    assert _run(tmp_path, "--check", "--root", str(repo)) == 0
    said = capsys.readouterr().out
    assert "gate should own next: scripts/a.py — 2 review-caught finding(s)" in said, said


def test_the_committed_ledger_marks_who_caught_every_finding() -> None:
    """This tree's own ledger: every finding is in the closed set or says it is unproven."""
    rows = reviews.read(reviews.LEDGER)
    total = 0
    for row in rows:
        for index, finding in enumerate(reviews._findings(row)):
            total += 1
            caught = finding["caught_by"]
            assert caught is not reviews.MISSING, f"{row['id']} finding {index} says no class"
            assert caught is None or caught in reviews.CAUGHT, (row["id"], index, caught)
    ledger = reviews.check(rows, root=reviews.ROOT, tracked=set(), today=reviews.dt.date.today())
    assert ledger.measured + ledger.unproven == total
    said = ledger.recall_line()
    assert f"nm {ledger.unproven}" in said and f"/{ledger.measured}" in said, said
    assert ledger.next_gate().startswith("gate should own next: "), ledger.next_gate()


# --- the exits, and the two judges -------------------------------------------------------------


def test_a_clean_ledger_is_exit_zero(repo: Path, tmp_path: Path) -> None:
    """The falsifier for every red above: this reader must be able to be green."""
    _ledger(tmp_path, [_row(repo)])
    assert _run(tmp_path, "--check", "--root", str(repo)) == 0
    assert _run(tmp_path, "--due", "--root", str(repo)) == 0


def test_due_exits_one_on_an_expired_review(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An expired review is not a review — the rule `reds` applies to an expired acceptance."""
    _ledger(tmp_path, [_row(repo, expires="2026-12-01")])
    assert _run(tmp_path, "--due", "--root", str(repo)) == 1
    assert "EXPIRED" in capsys.readouterr().out


def test_due_lists_an_expiring_review_without_reding(repo: Path, tmp_path: Path) -> None:
    """`--due` names the row *before* it reds, which is the only way a monthly check is useful."""
    soon = (reviews.dt.date.today() + reviews.dt.timedelta(days=3)).isoformat()
    _ledger(tmp_path, [_row(repo, expires=soon)])
    assert _run(tmp_path, "--due", "--root", str(repo)) == 0


def test_due_calls_a_review_of_a_moved_subject_stale(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A review of a tree that has moved is the failure `REVIEW.md` calls worse than none."""
    _ledger(tmp_path, [_row(repo)])
    (repo / "page.html").write_text("<!doctype html><h1>a new headline</h1>\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "move the subject")
    assert _run(tmp_path, "--due", "--root", str(repo)) == 0
    said = capsys.readouterr().out
    assert "STALE" in said and "commits after" in said, said


def test_a_backfilled_row_is_quarantined_from_the_count(repo: Path, tmp_path: Path) -> None:
    """Three reviews predate the ledger; counting them as coverage would be a flattering total."""
    _ledger(tmp_path, [_row(repo), _row(repo, id="b", backfilled=True)])
    ledger = reviews.check(
        reviews.read(tmp_path / "reviews.jsonl"),
        root=repo,
        tracked=set(),
        today=reviews.dt.date.today(),
    )
    assert len(ledger.rows) == 2
    assert len(ledger.counted()) == 1


def test_the_committed_ledger_is_green() -> None:
    """This tree's own ledger: the three backfilled rows, checked by the shipped reader."""
    root = reviews.ROOT
    assert reviews.main(["--check", "--root", str(root)]) == 0
    assert reviews.main(["--due", "--root", str(root)]) == 0


def test_the_committed_ledger_carries_the_three_backfilled_rows() -> None:
    """The seed is data, and a seed nobody asserts is a seed the next lane deletes by accident."""
    rows = reviews.read(reviews.LEDGER)
    backfilled = {str(row["id"]) for row in rows if row.get("backfilled")}
    assert {"2026-12-14-docs", "2026-12-14-workflow", "2026-12-14-instruments"} <= backfilled
    for row in rows:
        assert row["verdict"] in reviews.VERDICTS, row["id"]
        assert row["independence"] != reviews.SELF, row["id"]
        if row["grid"] != "crit":
            assert reviews._findings(row), f"{row['id']} quotes no finding"


# --- the page critique -------------------------------------------------------------------------


def test_crit_refuses_a_page_that_is_not_on_disk(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`NOT MEASURED (no page at <path>)` — the refusal rule, on the likeliest wrong input."""
    code = reviews.main(["crit", str(tmp_path / "nowhere.html"), "--root", str(repo)])
    assert code == 2
    said = capsys.readouterr()
    assert "NOT MEASURED (no page at" in said.err, said.err


def test_crit_refuses_a_file_that_is_not_a_rendered_page(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The deliberate lie: a text file is not a page, and a critique of it is about nothing."""
    code = reviews.main(["crit", str(repo / "notes.txt"), "--root", str(repo)])
    assert code == 2
    assert "not a rendered artefact" in capsys.readouterr().err


def test_crit_prints_the_five_questions_and_records_one_row(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Twenty minutes, one page, five questions — and a row that says somebody looked."""
    ledger = tmp_path / "reviews.jsonl"
    ledger.write_text("", encoding="utf-8")
    code = reviews.main(
        ["crit", str(repo / "page.html"), "--root", str(repo), "--ledger", str(ledger)]
    )
    assert code == 0
    said = capsys.readouterr().out
    for question in reviews.CRIT_QUESTIONS:
        assert question in said, f"the grid lost a question: {question}"
    rows = reviews.read(ledger)
    assert len(rows) == 1
    row = rows[0]
    assert row["grid"] == "crit"
    assert row["subject"] == "page.html"
    assert row["verdict"] == "not yet worth reading"
    assert set(row["answers"]) == set(reviews.CRIT_QUESTIONS)
    assert all(value is None for value in row["answers"].values())
    assert row["backfilled"] is False


def test_crit_does_not_record_the_same_page_at_the_same_sha_twice(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One row per looking: a ledger that grows a row per keystroke is not a ledger."""
    ledger = tmp_path / "reviews.jsonl"
    ledger.write_text("", encoding="utf-8")
    for _ in range(2):
        assert (
            reviews.main(
                ["crit", str(repo / "page.html"), "--root", str(repo), "--ledger", str(ledger)]
            )
            == 0
        )
    assert len(reviews.read(ledger)) == 1
    assert "already has a critique row" in capsys.readouterr().out


def test_crit_without_a_page_says_how_to_call_it(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`make crit` with no `PAGE=` is a usage error, not a critique of the working directory."""
    assert reviews.main(["crit", "--root", str(repo)]) == 2
    assert "usage: make crit PAGE=" in capsys.readouterr().err
