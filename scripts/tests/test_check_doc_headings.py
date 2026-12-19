"""A tracked doc that loses a `## section` lost data, and nothing said so.

On 14 Dec 2026 a lane copied a whole-file `harness/README.md` from a worktree written against an
older version and committed it: two sections (`## What will this selection cost? (cost)` and
`## How many shipped defects would this suite have caught? (defect replay)`), 46 lines, and their
exit contracts went with them. Nothing was red, because a Markdown file has no schema. The sweep is
`scripts/check_doc_headings.py`; this file is its gate.

Every case below is a real git repository with real commits, because the tool's whole input is *a
diff between a base and a tree*: a mocked diff would test the mock. The three shapes that must be
distinguished are the ones a reviewer gets wrong by hand — a heading **relevelled and moved** (a
retitle: pass), a heading **reworded** (a section replaced: fail), a heading **deleted** (fail).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUIDE = "docs/guide.md"
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]


def load_sweep() -> Any:
    """`scripts/check_doc_headings.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "check_doc_headings_under_test", ROOT / "scripts" / "check_doc_headings.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def sweep() -> Any:
    return load_sweep()


# --------------------------------------------------------------------------- fixtures
def _git(repo: Path, *args: str) -> str:
    done = proc.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo,
    )
    assert done.code == 0, done.stderr
    return done.stdout.strip()


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def repo_with(tmp_path: Path, docs: dict[str, str]) -> Path:
    """A repository whose first commit is tagged `base`, holding exactly `docs`."""
    _git(tmp_path, "init", "-q", "-b", "main")
    for rel, text in docs.items():
        write(tmp_path, rel, text)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "tag", "base")
    return tmp_path


GUIDE_TEXT = (
    "# A guide\n\nIntro.\n\n## Cost\n\nWhat a run spends.\n\n## Replay\n\nWhat it caught.\n"
)


def run(sweep: Any, monkeypatch: pytest.MonkeyPatch, root: Path, *argv: str) -> tuple[int, str]:
    """`main()` as the make gate calls it: from inside the tree, on the real git repo."""
    monkeypatch.chdir(root)
    out: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: out.append(" ".join(str(x) for x in a)))
    code = sweep.main(list(argv))
    return code, "\n".join(out)


# ------------------------------------------------------------------------------ cases
def test_a_removed_section_fails_and_names_the_heading(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The incident, in one line: the section is gone and the tool has to say which one."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(tmp_path, GUIDE, "# A guide\n\nIntro.\n\n## Replay\n\nWhat it caught.\n")
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 1
    assert 'heading removed with no replacement: "## Cost"' in out


def test_a_body_line_that_repeats_a_heading_word_is_not_a_survivor(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The unit is a heading line: prose that happens to say `Cost` does not keep the section."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(tmp_path, GUIDE, "# A guide\n\nThe Cost we measured.\n\n## Replay\n\nkept\n")
    code, _ = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 1


def test_a_heading_that_changes_level_at_another_position_passes(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A retitle that keeps the words is a rename: `## Cost` -> `### Cost`, moved below Intro."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(
        tmp_path,
        GUIDE,
        "# A guide\n\nIntro.\n\n### Cost\n\nWhat a run spends.\n\n## Replay\n\nkept\n",
    )
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 0, out
    assert "no heading removed" in out


def test_a_reworded_heading_is_a_removal_and_says_how_to_record_it(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A reword cannot dodge the check: the old words died, so it must be recorded."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(tmp_path, GUIDE, "# A guide\n\n## What a run spends\n\nbody\n\n## Replay\n\nkept\n")
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 1
    assert 'heading removed with no replacement: "## Cost"' in out
    assert "--allow 'docs/guide.md:Cost'" in out


def test_allow_records_the_decision_and_the_summary_names_it(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The escape hatch: the check can never dead-end, it can only make you say why."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(tmp_path, GUIDE, "# A guide\n\n## Replay\n\nkept\n")
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base", "--allow", "docs/guide.md:cost")
    assert code == 0, out
    assert "1 decision(s) recorded" in out


def test_a_base_that_does_not_resolve_is_exit_2_not_a_pass(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An empty comparison is never a pass, and it has to say why it compared nothing."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "no-such-ref")
    assert code == 2
    assert "no-such-ref" in out


def test_a_tree_with_no_tracked_doc_is_exit_2(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A corpus of zero docs is the other way to measure nothing."""
    repo_with(tmp_path, {"backend/app/thing.py": "X = 1\n"})
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 2
    assert "no tracked" in out


def test_all_measures_the_corpus_when_the_change_touches_nothing(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`--all` is what turns an unchanged tree into a measurement instead of an empty scope."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 0, out
    assert "0 of 1 tracked doc(s) compared" in out
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base", "--all")
    assert code == 0, out
    assert "1 of 1 tracked doc(s) compared" in out


def test_a_whole_doc_deletion_is_named_and_not_fatal(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """D2(a): this branch deleted 17 docs as a decision. Naming it keeps the gate said-yes-to."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT, "docs/other.md": "# Other\n\n## Kept\n"})
    _git(tmp_path, "rm", "-q", GUIDE)
    _git(tmp_path, "commit", "-q", "-m", "delete the guide")
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 0, out
    assert "deleted docs/guide.md" in out
    assert "3 heading(s) went with the file" in out


def test_a_renamed_doc_keeps_its_headings(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A file rename is a rename, not three deleted sections."""
    repo_with(tmp_path, {"docs/a.md": GUIDE_TEXT})
    _git(tmp_path, "mv", "docs/a.md", "docs/b.md")
    _git(tmp_path, "commit", "-q", "-m", "rename")
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 0, out
    assert "no heading removed" in out


def test_the_scan_reads_this_tree(sweep: Any) -> None:
    """Positive control: a collector that compares nothing is green forever, and worthless."""
    scope, losses = sweep.scan(ROOT, "HEAD", everything=True)
    assert scope.compared >= 100, scope
    assert not losses


def test_this_tree_loses_no_heading_against_its_base(sweep: Any) -> None:
    """The gate, on the real tree: this branch's own docs against the integration ref."""
    if sweep.resolve(ROOT, "origin/main") is None:
        pytest.skip("this checkout has no origin/main; the make gate runs the real comparison")
    scope, losses = sweep.scan(ROOT, "origin/main")
    assert not losses, "\n".join(sweep.format(scope, losses))


def test_many_deletions_are_summarised_instead_of_one_line_each(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """17 lines on every run of the gate is noise a lane scrolls past; five and a count is not.

    This branch deleted 17 docs as one decision (`f304f78b`), so the common case is many, not one:
    the paths still go, the count stays, and the gate keeps four lines of signal.
    """
    docs = {f"docs/{name}.md": f"# {name}\n\n## One\n" for name in "abcdefgh"}
    repo_with(tmp_path, docs)
    _git(tmp_path, "rm", "-q", *docs)
    _git(tmp_path, "commit", "-q", "-m", "delete them all")
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 0, out
    deleted = [line for line in out.splitlines() if line.startswith("deleted ")]
    assert len(deleted) == 6, out
    assert "3 more doc(s) whole" in deleted[-1] and "6 heading(s)" in deleted[-1]


# ------------------------------------------------- the tracked allow file (the 16 Dec lesson)
# `--allow` died with the invocation that typed it: a lane corrected ADR-0095's heading, recorded
# the decision on the command line, went green, and left every other caller red. So the decisions
# are a tracked file the sweep reads on every bare run — and every caller is a bare run.
ALLOWS = "scripts/doc_heading_allows.toml"
REWORDED = "# A guide\n\n## What a run spends\n\nbody\n\n## Replay\n\nkept\n"
ROW = '[[allow]]\ndoc = "docs/guide.md"\nheading = "Cost"\nwhy = "the section was retitled"\n'


def test_a_tracked_allow_row_makes_a_reword_green_without_a_flag(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The row is read by the bare run, which is what the Makefile and CI actually execute."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(tmp_path, ALLOWS, ROW)
    write(tmp_path, GUIDE, REWORDED)
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 0, out
    assert "1 decision(s) recorded" in out
    assert "the section was retitled" in out, "the reason is the report, not decoration"


def test_a_row_that_records_no_reason_is_exit_2_not_a_pass(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A row is a decision; one that cannot say why is a suppression wearing a filename."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(tmp_path, ALLOWS, '[[allow]]\ndoc = "docs/guide.md"\nheading = "Cost"\n')
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 2
    assert "no why" in out


def test_a_row_that_applies_to_nothing_is_named_and_not_fatal(
    sweep: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The merge-order case: a correction can land before the doc edit that needs it."""
    repo_with(tmp_path, {GUIDE: GUIDE_TEXT})
    write(tmp_path, ALLOWS, ROW)
    code, out = run(sweep, monkeypatch, tmp_path, "--base", "base")
    assert code == 0, out
    assert "did not apply to this tree" in out
    assert "docs/guide.md: Cost" in out, "an unmatched row is named, or it rots in silence"


def test_this_trees_rows_parse_and_name_a_doc_that_exists(sweep: Any) -> None:
    """The file a gate trusts: every row says why, and points at a page this tree still has."""
    rows = sweep.allow_rows(ROOT)
    assert rows, (
        "no recorded correction: the 16 Dec ADR-0095 retitle is unrecorded, so the tip reds on "
        "`check_doc_headings` for every lane and the fix is a flag nobody keeps"
    )
    for row in rows:
        assert row.why, f"{row.doc} records a heading with no reason"
        assert (ROOT / row.doc).is_file(), f"{row.doc} is not in this tree: a dead allow row"
