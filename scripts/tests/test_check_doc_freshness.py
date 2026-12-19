"""A page whose code moved under it is a page that may now be lying.

On 14 Dec 2026 a section documenting a live `make verdict` target was deleted from a document and
**no doc mentioned it for hours**: the only reason it was found is that a heading guard compared
two copies. Memory caught that one. Nothing catches the ordinary case — a page that still reads
well, cites paths that still exist, and describes behaviour that changed three days ago. The sweep
is `scripts/check_doc_freshness.py`; this file is its gate.

Every case is a real git repository with real dated commits, because the tool's whole input is *a
commit date*, and a mocked clock would test the mock. `verified:` is a calendar day, so the three
shapes are: the code moved *after* it (STALE), moved after it *and long ago* (EXPIRED, where keeping
the page costs more than deleting it), and nothing declares anything at all (unverified, which is
never silence).
"""

from __future__ import annotations

import importlib.util
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUIDE = "docs/guide.md"
CODE = "backend/app/thing.py"
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]


def load_sweep() -> Any:
    """`scripts/check_doc_freshness.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "check_doc_freshness_under_test", ROOT / "scripts" / "check_doc_freshness.py"
    )
    assert spec and spec.loader, "scripts/check_doc_freshness.py is missing"
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def sweep() -> Any:
    return load_sweep()


# --------------------------------------------------------------------------- fixtures
def days_ago(days: int) -> str:
    """A calendar day `days` before today, as both git and `verified:` write it."""
    return (date.today() - timedelta(days=days)).isoformat()


def _git(repo: Path, *args: str, when: str | None = None) -> str:
    """One git command; `when` pins author and committer dates so a commit lands on a known day."""
    env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when} if when else None
    done = proc.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=repo, env=env)
    assert done.code == 0, done.stderr
    return done.stdout.strip()


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(root: Path, when: str, message: str = "change") -> None:
    """Commit the working tree at one dated instant, so `git log --format=%cs` is answerable."""
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message, when=when)


def page(verified: str, governs: str = CODE) -> str:
    return f"---\ngoverns: {governs}\nverified: {verified}\n---\n\n# A guide\n\nSays a thing.\n"


def banner(days: int) -> str:
    """The banner's own date form, `13 November 2026`, as the owner wrote it on nine pages."""
    day = date.today() - timedelta(days=days)
    return f"{day.day} {day.strftime('%B %Y')}"


def bannered(days: int) -> str:
    """A live page whose opening notice retires some of its own sections."""
    return (
        f"# A guide\n\n> **Partly expired ({banner(days)}).** These sections describe the\n"
        "> previous direction: \u00a75 the reason codes, `docs/curated-edition-design.md` \u00a713."
        "\n\n"
        "## \u00a75 Reason codes\n\nSays a thing.\n"
    )


def repo_with(tmp_path: Path, docs: dict[str, str]) -> Path:
    """A repository whose one commit, forty days old, holds `docs` and the governed file."""
    _git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, CODE, "X = 1\n")
    for rel, text in docs.items():
        write(tmp_path, rel, text)
    commit(tmp_path, f"{days_ago(40)}T12:00:00+00:00", "base")
    return tmp_path


def moved_recently(tmp_path: Path) -> None:
    """The governed code changes three days ago — inside the expiry window."""
    write(tmp_path, CODE, "X = 2\n")
    commit(tmp_path, f"{days_ago(3)}T12:00:00+00:00", "the code the page describes")


def run(sweep: Any, monkeypatch: pytest.MonkeyPatch, root: Path, *argv: str) -> tuple[int, str]:
    """`main()` as the make gate calls it: from inside the tree, on the real git repository."""
    monkeypatch.chdir(root)
    out: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: out.append(" ".join(str(x) for x in a)))
    code = sweep.main(list(argv))
    return code, "\n".join(out)


# ------------------------------------------------------------------------------ cases
def test_a_verified_date_before_its_code_moved_is_stale_and_names_both_dates(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The incident: the page was read, then the code it governs changed under it.

    STALE is a pointer, not a verdict: measured churn on a governed path is 1-2.5 days, so a
    date that reds the gate would red most mornings and be switched off within a week.
    """
    repo_with(tmp_path, {GUIDE: page(days_ago(40)), CODE: "X = 1\n"})
    moved_recently(tmp_path)

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, out
    assert f"{GUIDE}: STALE" in out
    assert f"verified {days_ago(40)}" in out and CODE in out and days_ago(3) in out
    assert "1 doc(s) verified, 0 expired" in out


def test_moving_verified_forward_is_fresh(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The fix the finding recommends: a human read the page, so it is verified from that day."""
    repo_with(tmp_path, {GUIDE: page(days_ago(40)), CODE: "X = 1\n"})
    moved_recently(tmp_path)
    write(tmp_path, GUIDE, page(days_ago(2)))
    commit(tmp_path, f"{days_ago(2)}T12:00:00+00:00", "re-read")

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, out
    assert "1 doc(s) verified" in out


def test_a_page_that_says_it_is_partly_expired_past_the_window_is_expired(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The form no gate could see: the page itself dates its own retirement.

    Measured on this tree: eight live pages carry it, all dated 13 November 2026. Judged by
    one window and the one exit contract the governed pages already use — a second *source* of
    the same finding, not a second policy.
    """
    repo_with(tmp_path, {GUIDE: bannered(40), CODE: "X = 1\n"})

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 1, out
    assert f"{GUIDE}: EXPIRED" in out
    assert (date.today() - timedelta(days=40)).isoformat() in out and "40 d ago" in out
    assert "rewrite the retired sections" in out and "delete the page" in out


def test_a_partly_expired_banner_inside_the_window_is_a_pointer_not_a_failure(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The same rule the moved file gets: within the window the owner still has time to act."""
    repo_with(tmp_path, {GUIDE: bannered(3), CODE: "X = 1\n"})

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, out
    assert f"{GUIDE}: STALE" in out
    assert "0 expired" in out and "1 partly expired" in out


def test_a_page_with_front_matter_and_a_banner_reports_both_and_the_banner_wins(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`verified:` dates the live part of a page; the banner dates the retired part.

    So neither silences the other, and a `verified: today` cannot make retired sections current
    — the banner's own date decides the expiry, which is why both lines print.
    """
    doc = page(days_ago(0)) + bannered(40).split("\n", 1)[1]
    repo_with(tmp_path, {GUIDE: doc, CODE: "X = 1\n"})

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 1, out
    assert f"{GUIDE}: EXPIRED" in out
    assert "is dated" in out, "the banner finding names its own source"
    assert "1 doc(s) verified" in out, "the front matter is still measured, not replaced"


def test_a_whole_document_tombstone_is_not_a_partly_expired_claim(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`Expired on DATE by owner decision` retires a record (73 ADRs and archive pages here).

    A whole retired document's banner is its tombstone and never becomes a debt to act on; only
    a live page promising to retire *sections* is a claim the window can judge.
    """
    retired = f"# Retired\n\n> **Expired on {banner(90)}** by owner decision.\n\nOld text.\n"
    repo_with(tmp_path, {GUIDE: page(days_ago(0)), "docs/retired.md": retired, CODE: "X = 1\n"})

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, out
    assert "0 expired" in out and "0 partly expired" in out


def test_a_corpus_whose_only_evidence_is_a_banner_is_measured_not_exit_2(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Exit 2 means the run measured nothing; a banner is something, so it may not be exit 2."""
    repo_with(tmp_path, {GUIDE: bannered(40), CODE: "X = 1\n"})

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 1, out
    assert "nothing to compare" not in out


def test_a_banner_deeper_than_the_opening_notice_is_prose_not_a_claim(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`docs/README.md` states the banner *rule* and two pages discuss it in passing.

    The corpus's own word for where a banner lives is the opening notice, so the source reads
    the opening notice — a quoted example halfway down a page is prose, not evidence.
    """
    late = "# A guide\n\n" + "Filler.\n" * 40 + f"\n> **Partly expired ({banner(40)})** Quoted.\n"
    repo_with(tmp_path, {"docs/late.md": late, CODE: "X = 1\n"})

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 2, out
    assert "nothing to compare" in out


def test_a_doc_with_no_front_matter_is_counted_and_is_never_silently_fresh(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Two docs, one declared: the bare one is named as unverified, not folded into a green."""
    repo_with(tmp_path, {GUIDE: page(days_ago(40)), "docs/bare.md": "# Bare\n"})
    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, out
    assert "1 unverified" in out and "docs/bare.md" in out


def test_a_corpus_with_no_front_matter_at_all_is_exit_2(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Nothing was compared, so nothing may be called fresh: the sibling guard's rule."""
    repo_with(tmp_path, {"docs/bare.md": "# Bare\n", CODE: "X = 1\n"})
    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 2, out
    assert "nothing to compare" in out


def test_stale_past_the_window_is_expired_and_names_the_two_owner_options(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Past `EXPIRY_DAYS` the page costs more to keep than to delete, and the owner picks."""
    repo_with(tmp_path, {GUIDE: page(days_ago(40)), CODE: "X = 1\n"})
    write(tmp_path, CODE, "X = 2\n")
    commit(tmp_path, f"{days_ago(sweep.EXPIRY_DAYS + 5)}T12:00:00+00:00", "long ago")

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 1, out
    assert "EXPIRED" in out
    assert f"{sweep.EXPIRY_DAYS}-day window" in out
    assert "rewrite it" in out and "delete it" in out


def test_a_doc_whose_governed_code_is_gone_is_named(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The deletion-proposal trigger: the page describes a file this tree no longer has."""
    repo_with(tmp_path, {GUIDE: page(days_ago(40)), CODE: "X = 1\n"})
    _git(tmp_path, "rm", "-q", CODE)
    commit(tmp_path, f"{days_ago(3)}T12:00:00+00:00", "delete the code")

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 1, out
    assert "no longer in this tree" in out and CODE in out


def test_a_governed_path_with_no_commit_yet_says_so_and_does_not_accuse_the_page(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A lane that writes the module and its page in one edit: `git log` cannot see it yet."""
    repo_with(tmp_path, {GUIDE: page(days_ago(40))})
    write(tmp_path, "backend/app/fresh.py", "Y = 1\n")
    write(tmp_path, GUIDE, page(days_ago(40), "backend/app/fresh.py"))

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, f"a lane that has not committed yet is not a failure: {out}"
    assert "has no commit in this history" in out and "commit that path" in out
    assert "delete the page" not in out, "a page about new code is not a page to delete"


def test_a_tree_that_is_not_a_git_repository_is_exit_2(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No history means no commit date, so every page is unmeasurable, never fresh."""
    write(tmp_path, GUIDE, page(days_ago(40)))
    write(tmp_path, CODE, "X = 1\n")
    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 2, out
    assert "not a git" in out


def test_the_finding_carries_the_one_line_that_clears_it(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A red a lane cannot answer in one edit is a red it will scroll past."""
    repo_with(tmp_path, {GUIDE: page(days_ago(40)), CODE: "X = 1\n"})
    moved_recently(tmp_path)

    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, out
    assert "set `verified: " in out and "or delete the page" in out


def test_this_tree_is_green_and_measures_the_dozen(sweep: Any) -> None:
    """Positive control on the real tree: a sweep that measures no page is green forever."""
    scope = sweep.scan(ROOT)
    assert len(scope.pages) >= 12, [one.doc for one in scope.pages]
    assert not scope.drift, "\n".join(sweep.format(scope))


def test_help_calls_a_moved_file_a_pointer_not_a_verdict(
    sweep: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """The one-line summary a stranger reads first: a pointer, not an accusation."""
    with pytest.raises(SystemExit) as done:
        sweep.main(["--help"])
    assert done.value.code == 0
    flat = " ".join(capsys.readouterr().out.split())
    assert "look here" in flat, flat


def test_add_writes_the_block_where_the_sweep_reads_it(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The writer exists so a lane never hand-writes the block and gets the shape wrong."""
    repo_with(tmp_path, {"docs/bare.md": "# Bare\n\nSays a thing.\n", CODE: "X = 1\n"})

    code, out = run(sweep, monkeypatch, tmp_path, "--add", "docs/bare.md", "--governs", CODE)
    assert code == 0, out
    written = (tmp_path / "docs/bare.md").read_text(encoding="utf-8")
    assert written.startswith(f"---\ngoverns: {CODE}\nverified: {date.today().isoformat()}\n---\n")
    assert written.endswith("# Bare\n\nSays a thing.\n"), "the page itself is untouched"
    code, out = run(sweep, monkeypatch, tmp_path)
    assert code == 0, out
    assert "1 doc(s) verified" in out, out


def test_add_refuses_a_page_that_already_declares_or_a_path_this_tree_lacks(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A writer that overwrites a human's date, or records a typo, is worse than none."""
    repo_with(tmp_path, {GUIDE: page(days_ago(40)), "docs/bare.md": "# Bare\n"})

    code, out = run(sweep, monkeypatch, tmp_path, "--add", GUIDE, "--governs", CODE)
    assert code == 1, out
    assert "already declares" in out
    assert (tmp_path / GUIDE).read_text(encoding="utf-8") == page(days_ago(40))

    code, out = run(sweep, monkeypatch, tmp_path, "--add", "docs/bare.md", "--governs", "nope.py")
    assert code == 1, out
    assert "nope.py" in out and "not in this tree" in out
    assert (tmp_path / "docs/bare.md").read_text(encoding="utf-8") == "# Bare\n"
