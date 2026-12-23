"""The review brief: lake evidence for one lane sha/base, and every way it could read green falsely.

Red-first falsifiers: a run at another sha whose changed file moved proves nothing; a dirty run with
no recorded worktree blobs is unknown; a mismatched or missing environment fingerprint is untrusted;
a missing lake or an empty lake says UNKNOWN, never zero or trusted; missing owner tests name the
gap and the exact observed command that backfills a missing test.
"""

from __future__ import annotations

import datetime
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.append(str(ROOT / "harness" / "bin"))

import review_verdict  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_lake  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_tally  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import lake  # noqa: E402  # pyrefly: ignore[missing-import]

NOW = datetime.datetime(2026, 12, 20, 8, 0, 0)
ENV: dict[str, Any] = {
    "python_version": "3.13.15",
    "pillow_version": "13.0.0",
    "platform": "test-platform",
    "corpus_present": True,
    "model_files_present": True,
    "parameters": {},
}
MODULE = "backend/app/service.py"
TEST_FILE = "backend/tests/test_service.py"


def _git(repo: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=repo)
    assert done.code == 0, f"git {' '.join(args)}: {done.stderr}"
    return done.stdout.strip()


def _repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str, str]:
    repo = tmp_path / "repo"
    (repo / "backend" / "app").mkdir(parents=True)
    (repo / "backend" / "tests").mkdir(parents=True)
    for line in (
        ("init", "-q", "-b", "main"),
        ("config", "user.email", "lane@example.com"),
        ("config", "user.name", "lane"),
        ("config", "commit.gpgsign", "false"),
    ):
        _git(repo, *line)
    (repo / MODULE).write_text("def run() -> int:\n    return 1\n")
    (repo / TEST_FILE).write_text(
        "from app.service import run\n\n\ndef test_run() -> None:\n    assert run() == 1\n"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    base = _git(repo, "rev-parse", "HEAD")
    (repo / MODULE).write_text("def run() -> int:\n    return 2\n")
    (repo / TEST_FILE).write_text(
        "from app.service import run\n\n\ndef test_run() -> None:\n    assert run() == 2\n"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "lane change")
    sha = _git(repo, "rev-parse", "HEAD")
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(verify_tally, "ROOT", repo)
    monkeypatch.setattr(review_verdict, "repo_root", lambda: repo)
    return repo, base, sha


def _feed(
    *,
    run_id: str,
    sha: str,
    dirty: bool = False,
    verdict: str = "green",
    stage: str = "verify-changed",
    results: Sequence[tuple[str, str, str]] = (),
    env: dict[str, Any] | None = None,
    overlay: dict[str, str | None] | None = None,
) -> None:
    conn = lake.connect()
    conn.execute(
        "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code, verdict,"
        " passed, failed, skipped, xfail, host) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [run_id, NOW, NOW, stage, 0, verdict, len(results), 0, 0, 0, "test"],
    )
    conn.execute(
        "INSERT INTO git_snapshots (run_id, sha, branch, dirty, subject, committed_at)"
        " VALUES (?,?,?,?,?,?)",
        [run_id, sha, "lane/test", dirty, "lane change", NOW],
    )
    if env is not None:
        conn.execute(
            "INSERT INTO env_snapshots (run_id, python_version, pillow_version, platform,"
            " corpus_present, model_files_present, parameters, extra)"
            " VALUES (?,?,?,?,?,?,?,?)",
            [
                run_id,
                env.get("python_version"),
                env.get("pillow_version"),
                env.get("platform"),
                env.get("corpus_present"),
                env.get("model_files_present"),
                json.dumps(env.get("parameters", {})),
                "{}",
            ],
        )
    for nodeid, file, outcome in results:
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code,"
            " signature, total_ms) VALUES (?,?,?,?,?,?,?,?)",
            [run_id, nodeid, file, 1, outcome, None, "", 1],
        )
    if dirty and overlay is not None:
        for path, blob in overlay.items():
            conn.execute(
                "INSERT INTO run_blobs (run_id, path, blob) VALUES (?,?,?)", [run_id, path, blob]
            )
    conn.close()


def _brief(repo: Path, sha: str, base: str, *, expected_env: dict[str, Any] | None = None) -> str:
    conn = lake.connect(read_only=True)
    try:
        return review_verdict.build_brief(
            conn,
            sha=sha,
            base=base,
            root=repo,
            expected_env=dict(ENV if expected_env is None else expected_env),
        )
    finally:
        conn.close()


def _blob(repo: Path, sha: str, path: str) -> str | None:
    return verdict_lake.blob_ids([(sha, path)], root=repo)[(sha, path)]


def test_clean_target_sha_run_is_trusted_and_lists_owner_nodeids_outcomes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    _feed(
        run_id="r1",
        sha=sha,
        env=ENV,
        results=[
            (f"{TEST_FILE}::test_run", TEST_FILE, "passed"),
            (f"{TEST_FILE}::test_missing", TEST_FILE, "failed"),
            (f"{TEST_FILE}::test_skip", TEST_FILE, "skipped"),
        ],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" in body
    assert "env match" in body
    assert "passed (1): `backend/tests/test_service.py::test_run`" in body
    assert "failed (1): `backend/tests/test_service.py::test_missing`" in body
    assert "skipped (1): `backend/tests/test_service.py::test_skip`" in body
    assert "must run fresh" not in body.lower() or "- none" in body
    assert "TDTOBS_TESTS_OBSERVE=verify-changed make tests" not in body


def test_wrong_sha_run_is_not_trusted_for_moved_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    _feed(
        run_id="r-base",
        sha=base,
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "UNKNOWN" in body
    assert "no trusted suite run" in body
    assert "TRUSTED" not in body
    assert "TDTOBS_TESTS_OBSERVE=verify-changed make tests" in body
    assert f'FILES="{TEST_FILE}"' in body


def test_dirty_run_without_recorded_blobs_is_unknown_not_trusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    _feed(
        run_id="r-dirty",
        sha=sha,
        dirty=True,
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" not in body
    assert "UNKNOWN" in body
    assert "no recorded worktree blobs" in body
    assert "passed (1):" not in body


def test_dirty_run_with_stale_overlay_is_not_trusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    repo_blob = _blob(repo, base, MODULE)
    assert repo_blob is not None
    _feed(
        run_id="r-stale",
        sha=sha,
        dirty=True,
        env=ENV,
        overlay={MODULE: repo_blob},
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" not in body
    assert "UNKNOWN" in body


def test_dirty_run_with_matching_overlay_is_trusted_by_content_disclosed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    head_blob = _blob(repo, sha, MODULE)
    _feed(
        run_id="r-overlay",
        sha=sha,
        dirty=True,
        env=ENV,
        overlay={MODULE: head_blob},
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" in body
    assert "dirty with recorded blobs" in body


def test_env_mismatch_is_not_trusted_and_says_which_axis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    wrong = {**ENV, "pillow_version": "12.0.0"}
    _feed(
        run_id="r-env",
        sha=sha,
        env=wrong,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" not in body
    assert "UNKNOWN" in body
    assert "pillow_version recorded 12.0.0 != expected 13.0.0" in body
    assert "TDTOBS_TESTS_OBSERVE=verify-changed make tests" in body


def test_missing_env_row_is_unknown_not_trusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    _feed(run_id="r-noenv", sha=sha, results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")])
    body = _brief(repo, sha, base)
    assert "TRUSTED" not in body
    assert "env unknown: no env snapshot" in body


def test_missing_lake_exits_2_and_says_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _, base, sha = _repo(tmp_path, monkeypatch)
    code = review_verdict.main(["--brief", sha, "--base", base])
    captured = capsys.readouterr()
    assert code == 2
    assert "UNKNOWN" in captured.err and "no lake" in captured.err
    assert "TRUSTED" not in captured.out


def test_empty_lake_says_unknown_never_zero_or_trusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    conn = lake.connect()
    conn.close()
    assert review_verdict.main(["--brief", sha, "--base", base]) == 0
    body = review_verdict.build_brief(
        lake.connect(read_only=True), sha=sha, base=base, root=repo, expected_env=dict(ENV)
    )
    assert "UNKNOWN" in body
    assert "no trusted suite run" in body
    assert "TRUSTED" not in body
    assert "0 passed" not in body


def test_unknown_sha_or_base_is_reported_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _, base, sha = _repo(tmp_path, monkeypatch)
    conn = lake.connect()
    conn.close()
    assert review_verdict.main(["--brief", "deadbeef", "--base", base]) == 2
    assert "UNKNOWN" in capsys.readouterr().err
    assert review_verdict.main(["--brief", sha, "--base", "deadbeef"]) == 2
    assert "UNKNOWN" in capsys.readouterr().err


def test_missing_owner_test_file_reports_gap_and_exact_backfill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    (repo / "backend" / "app" / "other.py").write_text("OTHER = 1\n")
    (repo / "backend" / "tests" / "test_other.py").write_text(
        "from app.other import OTHER\n\n\ndef test_other() -> None:\n    assert OTHER == 1\n"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "second module")
    sha = _git(repo, "rev-parse", "HEAD")
    _feed(
        run_id="r-partial",
        sha=sha,
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" in body
    assert "0 of 1 owner test(s) executed" in body
    assert "backend/app/other.py" in body
    assert "TDTOBS_TESTS_OBSERVE=verify-changed make tests" in body
    assert 'FILES="backend/tests/test_other.py"' in body


def test_module_with_no_owner_test_is_named_and_asks_for_a_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    (repo / "backend" / "app" / "orphan.py").write_text("ORPHAN = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "orphan module")
    sha = _git(repo, "rev-parse", "HEAD")
    _feed(
        run_id="r1",
        sha=sha,
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "no test names it" in body
    assert "write a test that names backend/app/orphan.py" in body


def test_dirty_or_wrong_current_checkout_is_disclosed_for_fresh_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    (repo / "untracked.txt").write_text("dirty\n")
    body = _brief(repo, base, base)
    assert "current checkout" in body
    assert "dirty" in body
    _git(repo, "checkout", "-q", base)
    body = _brief(repo, sha, base)
    assert "current checkout" in body
    assert "not the reviewed sha" in body


def test_receipts_and_killed_runs_are_never_trusted_even_with_passed_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    _feed(
        run_id="r-receipt",
        sha=sha,
        stage="receipt",
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    _feed(
        run_id="r-killed",
        sha=sha,
        verdict="killed",
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" not in body
    assert "UNKNOWN" in body
    assert "no trusted suite run" in body
    assert "passed (1):" not in body
    assert "no suite evidence (verdict killed)" in body
    assert "receipts shown: 1 guarded run(s)" in body


def test_base_missing_run_is_named_unknown_for_attribution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    _feed(
        run_id="r-red",
        sha=sha,
        verdict="red",
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "failed")],
    )
    body = _brief(repo, sha, base)
    assert "TRUSTED" in body
    assert "base" in body and "no suite run recorded" in body
    assert "unattributed" in body


def test_brief_surfaces_ingest_lag_pending_receipts_and_unparsed_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, sha = _repo(tmp_path, monkeypatch)
    _feed(
        run_id="r1",
        sha=sha,
        env=ENV,
        results=[(f"{TEST_FILE}::test_run", TEST_FILE, "passed")],
    )
    runs = tmp_path / "runs"
    runs.mkdir(exist_ok=True)
    receipt = {
        "ts": "2026-12-20T12:00:00Z",
        "seconds": 1,
        "peak_mb": 20,
        "cap_mb": 900,
        "timeout_s": 60,
        "exit": 0,
        "sha": sha,
        "branch": "lane/test",
        "dirty": False,
        "cmd": "true",
    }
    (runs / "receipts.jsonl").write_text(
        json.dumps(receipt) + "\n" + "broken-line\n", encoding="utf-8"
    )
    body = _brief(repo, sha, base)
    assert "pending_receipts=1" in body
    assert "unparsed_lines=1" in body
    assert "lag_s=" in body
    assert "INGEST LAG" in body or "observer warning" in body
