"""The corpus-quality stage: runs where the private corpus exists, refuses where it cannot.

The audit on 19 Dec measured 35 corpus-backed curation reds in a repo-context worktree while
every fresh-clone gate skipped those tests. These tests pin the stage's three behaviours: absent
corpus is a loud exit 0 NOT MEASURED in run_checks but an exit 2 refusal for `make land-corpus`;
present corpus runs every corpus-referencing file and reds on a red test; a green run
writes its receipt.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_corpus  # noqa: E402  # pyrefly: ignore[missing-import]
import land_suite_config  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    git = ("git", "-c", "user.email=t@example.com", "-c", "user.name=t")
    assert proc.run((*git, "init", "-q"), cwd=root, timeout=60).code == 0
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    assert proc.run((*git, "add", "-A"), cwd=root, timeout=60).code == 0
    assert proc.run((*git, "commit", "-qm", "base"), cwd=root, timeout=60).code == 0
    return root


def _corpus_dir(root: Path) -> Path:
    corpus = root / land_suite_config.CORPUS_DIR
    corpus.mkdir(parents=True)
    return corpus


def test_run_corpus_refuses_a_missing_corpus_with_exit_2_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    assert land_corpus.run_corpus(root=root, run=proc.run, python="py") == 2
    out = capsys.readouterr().out
    assert "land-corpus: exit 2 — NOT MEASURED" in out
    assert "harness-local/corpus/real" in out
    assert not (root / land_corpus.CORPUS_RECEIPT).exists()


def test_corpus_step_absent_is_loud_exit_zero_for_ci(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()

    def never(*_args, **_kwargs):
        raise AssertionError("the corpus stage must not run where the corpus is absent")

    code, detail = land_corpus.corpus_step(root=root, run=never, python="py")
    assert code == 0
    assert detail.startswith("NOT MEASURED — private corpus is not in this tree")
    assert "make land-corpus" in detail


def test_corpus_stage_present_green_runs_the_named_files_and_writes_a_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _corpus_dir(root)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)
    seen: list[tuple[str, ...]] = []

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        seen.append(argv)
        junit = next(Path(a.split("=", 1)[1]) for a in argv if a.startswith("--junitxml="))
        junit.parent.mkdir(parents=True, exist_ok=True)
        junit.write_text(
            '<testsuite tests="2" failures="0" errors="0" skipped="0">'
            '<testcase classname="backend.tests.test_page_hashes" name="test_a"/>'
            '<testcase classname="backend.tests.test_page_hashes" name="test_b"/>'
            "</testsuite>",
            encoding="utf-8",
        )
        return Ran(0, "2 passed\n", "", argv)

    assert land_corpus.run_corpus(root=root, run=fake, python="py") == 0
    argv = seen[0]
    files = land_suite_config.CORPUS_QUALITY_FILES
    assert argv[3 : 3 + len(files)] == files
    assert argv[-1].startswith("--junitxml=")
    receipt = json.loads((root / land_corpus.CORPUS_RECEIPT).read_text(encoding="utf-8"))
    assert receipt["passed"] == 2 and receipt["failed"] == 0
    assert receipt["files"] == list(files)
    assert receipt["sha"] == land_check.head_sha(root)
    assert receipt["digest"] == land_check.tree_digest(root)
    assert receipt["hermeticity"]["present"] == [str(land_suite_config.CORPUS_DIR)]
    assert receipt["hermeticity"]["missing"] == []
    assert "land-corpus: green" in capsys.readouterr().out


def test_a_deliberately_red_corpus_test_reds_the_corpus_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A real red test in a named corpus file reds `make land-corpus`; no green receipt."""
    root = _repo(tmp_path)
    _corpus_dir(root)
    tests = root / "backend" / "tests"
    tests.mkdir(parents=True)
    (tests / "test_curated_live.py").write_text(
        "def test_curated_red():\n    assert False, 'deliberate red'\n", encoding="utf-8"
    )
    monkeypatch.setattr(
        land_suite_config,
        "CORPUS_QUALITY_FILES",
        ("backend/tests/test_curated_live.py",),
    )
    monkeypatch.setenv("LAND_SUITE_WORKERS", "1")
    assert land_corpus.run_corpus(root=root, python=sys.executable) == 1
    out = capsys.readouterr().out
    assert "land-corpus: red" in out and "test_curated_red" in out, out
    assert not (root / land_corpus.CORPUS_RECEIPT).exists()


def test_corpus_stage_refuses_a_junit_skip_that_names_a_required_env_var(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _corpus_dir(root)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        junit = next(Path(a.split("=", 1)[1]) for a in argv if a.startswith("--junitxml="))
        junit.parent.mkdir(parents=True, exist_ok=True)
        junit.write_text(
            '<testsuite tests="2" failures="0" errors="0" skipped="1">'
            '<testcase classname="backend.tests.test_page_hashes" name="test_a"/>'
            '<testcase classname="backend.tests.test_db" name="test_b">'
            '<skipped message="no TEST_DATABASE_URL (set it to a disposable Postgres)"/>'
            "</testcase></testsuite>",
            encoding="utf-8",
        )
        return Ran(0, "1 passed, 1 skipped\n", "", argv)

    assert land_corpus.run_corpus(root=root, run=fake, python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "TEST_DATABASE_URL" in out, out
    assert not (root / land_corpus.CORPUS_RECEIPT).exists()


def test_corpus_stage_refuses_a_non_env_skip_when_the_corpus_is_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _corpus_dir(root)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        junit = next(Path(a.split("=", 1)[1]) for a in argv if a.startswith("--junitxml="))
        junit.parent.mkdir(parents=True, exist_ok=True)
        junit.write_text(
            '<testsuite tests="2" failures="0" errors="0" skipped="1">'
            '<testcase classname="backend.tests.test_page_hashes" name="test_a"/>'
            '<testcase classname="backend.tests.test_picture_quality" name="test_b">'
            '<skipped type="pytest.skip" message="the AniList label file is absent"/>'
            "</testcase></testsuite>",
            encoding="utf-8",
        )
        return Ran(0, "1 passed, 1 skipped\n", "", argv)

    assert land_corpus.run_corpus(root=root, run=fake, python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "the AniList label file is absent" in out, out
    assert "test_picture_quality" in out, out
    assert not (root / land_corpus.CORPUS_RECEIPT).exists()


def test_corpus_stage_green_receipt_counts_non_xfail_skips_as_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    _corpus_dir(root)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        junit = next(Path(a.split("=", 1)[1]) for a in argv if a.startswith("--junitxml="))
        junit.parent.mkdir(parents=True, exist_ok=True)
        junit.write_text(
            '<testsuite tests="2" failures="0" errors="0" skipped="1">'
            '<testcase classname="backend.tests.test_page_hashes" name="test_a"/>'
            '<testcase classname="backend.tests.test_page_hashes" name="test_b">'
            '<skipped type="pytest.xfail" message="known bug">xfail</skipped>'
            "</testcase></testsuite>",
            encoding="utf-8",
        )
        return Ran(0, "1 passed, 1 xfailed\n", "", argv)

    assert land_corpus.run_corpus(root=root, run=fake, python="py") == 0
    receipt = json.loads((root / land_corpus.CORPUS_RECEIPT).read_text(encoding="utf-8"))
    assert receipt["skipped"] == 0, receipt


def test_run_checks_delegates_to_the_corpus_stage_and_reds_on_a_red_corpus_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _corpus_dir(root)
    sha = land_check.head_sha(root)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)
    seen_corpus: list[tuple[str, ...]] = []

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        joined = " ".join(argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if "pytest" in joined and "backend/tests/" in joined:
            seen_corpus.append(argv)
            junit = next(Path(a.split("=", 1)[1]) for a in argv if a.startswith("--junitxml="))
            junit.parent.mkdir(parents=True, exist_ok=True)
            junit.write_text(
                '<testsuite tests="1" failures="1" errors="0" skipped="0">'
                '<testcase classname="backend.tests.test_curated_live" name="test_curated_red">'
                '<failure message="deliberate red"/></testcase></testsuite>',
                encoding="utf-8",
            )
            return Ran(
                1,
                "FAILED backend/tests/test_curated_live.py::test_curated_red\n",
                "",
                argv,
            )
        return Ran(0, "ok\n", "", argv)

    assert land_check.run_checks(sha, root=root, run=fake) == 1
    files = land_suite_config.CORPUS_QUALITY_FILES
    assert seen_corpus and seen_corpus[0][3 : 3 + len(files)] == files
    out = capsys.readouterr().out
    assert "land-check: corpus-quality" in out and "exit 1" in out, out
    assert "1 of 9 step(s) red" in out, out
