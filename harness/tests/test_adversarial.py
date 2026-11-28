"""Independent consumer falsifiers for the testing-visibility observer.

These tests drive only the public ``observe run`` / ``observe show`` surface
against cheap synthetic pytest suites. They never import observer internals and
never edit the observer. By default they exercise the tracked observer; set
``TDT_OBSERVER=/path/to/snapshot/observe`` to freeze the implementation under
test while the implementation lane keeps editing.

Failure classes (evidence-discipline): unbound claim and plan-not-output (1),
early stop and boundary off-by-one (2), two authors and stale record (3),
unbound claim and stale record (4), boundary off-by-one in redaction (5).
Each test establishes a green control before applying its falsifier, so a red
result is attributable to the mutation, not to a broken fixture.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LIVE_OBSERVE = ROOT / "harness" / "bin" / "observe"
OBSERVE = Path(os.environ.get("TDT_OBSERVER", str(LIVE_OBSERVE)))
PY = Path(sys.executable)

PASS_SUITE = {"test_pass.py": "def test_ok():\n    assert True\n"}

COLLISION_SUITE = {
    "pkg/a.b_test.py": "def test_x():\n    assert True\n",
    "pkg/a/b_test.py": "def test_x():\n    assert True\n",
    "conftest.py": """
import pytest

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    yield
    if nextitem is not None:
        pytest.exit("early clean stop", returncode=0)
""",
}

SLEEP_SUITE = {
    "test_sleep.py": """
import pathlib
import time

def test_slow():
    pathlib.Path('child-started').write_text('yes')
    time.sleep(3)
""",
}


def call(
    cmd: Sequence[str | Path],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: int = 60,
):
    return subprocess.run(
        [str(part) for part in cmd],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def make_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    for name, body in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    for args in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        [
            "git",
            "-c",
            "user.email=adversary@example.invalid",
            "-c",
            "user.name=Adversary",
            "commit",
            "-qm",
            "base",
        ],
    ):
        result = call(args, cwd=repo, env=os.environ.copy())
        assert result.returncode == 0, result.stderr
    return repo


def observer_env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(tmp_path / "runs")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for key in (
        "TDT_RUN_DIR",
        "TDT_RUN_ID",
        "TDT_BINDING_ID",
        "TDT_STAGE",
        "TDT_ATTEMPT",
    ):
        env.pop(key, None)
    return env


def pytest_cmd(*args: str) -> list[Path | str]:
    return [PY, "-m", "pytest", "-q", *args]


def do_run(
    repo: Path,
    tmp_path: Path,
    stage: str,
    command: Sequence[str | Path],
    *,
    timeout: int = 60,
):
    return call(
        [OBSERVE, "run", stage, "--", *command],
        cwd=repo,
        env=observer_env(tmp_path),
        timeout=timeout,
    )


def show_result(repo: Path, tmp_path: Path, ref: str, *, as_json: bool = True):
    args = [OBSERVE, "show", ref]
    if as_json:
        args.append("--json")
    return call(args, cwd=repo, env=observer_env(tmp_path))


def show_json(repo: Path, tmp_path: Path, ref: str) -> dict:
    result = show_result(repo, tmp_path, ref)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout)


def current_run(tmp_path: Path) -> str:
    return (tmp_path / "runs" / "CURRENT").read_text(encoding="utf-8").strip()


def green_control(repo: Path, tmp_path: Path, stage: str) -> Path:
    """Prove the fixture is green before mutating its evidence."""
    result = do_run(repo, tmp_path, stage, pytest_cmd())
    assert result.returncode == 0, result.stdout + result.stderr
    assert show_json(repo, tmp_path, "current")["verdict"] == "green"
    return tmp_path / "runs" / current_run(tmp_path)


def test_deleting_published_summary_makes_show_non_green(tmp_path: Path) -> None:
    """Removing the emitted result must not leave a green plan behind (3, 1)."""
    repo = make_repo(tmp_path, PASS_SUITE)
    run_path = green_control(repo, tmp_path, "published")
    (run_path / "summary.json").unlink()
    (run_path / "summary.md").unlink()

    result = show_result(repo, tmp_path, "current")
    if result.returncode != 0:
        # Refusing an unpublished run also satisfies "non-green"; require the
        # refusal to name the missing claim, not an unrelated CLI error.
        assert "summary" in (result.stdout + result.stderr).lower(), result.stderr
        return
    shown = json.loads(result.stdout)
    assert shown["verdict"] != "green", json.dumps(shown, indent=2, sort_keys=True)


def test_colliding_junit_keys_with_clean_early_exit_cannot_account_both(
    tmp_path: Path,
) -> None:
    """A clean early stop must not absorb the second colliding test (5, 6)."""
    repo = make_repo(tmp_path, COLLISION_SUITE)
    result = do_run(repo, tmp_path, "collision", pytest_cmd("--import-mode=importlib"))
    assert result.returncode in (0, 2), result.stdout + result.stderr

    shown = show_json(repo, tmp_path, "current")
    assert shown["coverage"]["discovered"] == 2, json.dumps(shown["coverage"])
    cases = json.loads(
        (tmp_path / "runs" / current_run(tmp_path) / "manifest.json").read_text()
    )
    assert len(cases["selection_ids"]) == 2, cases["selection_ids"]
    assert shown["verdict"] != "green", json.dumps(shown, indent=2, sort_keys=True)
    assert shown["counts"]["not_run"] >= 1, json.dumps(shown["counts"])


def test_tree_edit_during_sleeping_test_keeps_run_and_show_in_agreement(
    tmp_path: Path,
) -> None:
    """The wrapper and reader must not disagree about a changed candidate (2, 8)."""
    repo = make_repo(tmp_path, SLEEP_SUITE)
    child = subprocess.Popen(
        [str(OBSERVE), "run", "midrun", "--", *map(str, pytest_cmd())],
        cwd=repo,
        env=observer_env(tmp_path),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not (repo / "child-started").exists():
            time.sleep(0.02)
        assert (repo / "child-started").exists(), "sleeping test never started"
        (repo / "untracked-during-run.txt").write_text(
            "tree changed\n", encoding="utf-8"
        )
        stdout, stderr = child.communicate(timeout=40)
    finally:
        if child.poll() is None:
            subprocess.run(["kill", "-9", f"-{child.pid}"], check=False)
            child.wait(timeout=10)

    assert "green" not in stdout.lower(), f"run declared green: {stdout!r} {stderr!r}"
    shown = show_json(repo, tmp_path, "current")
    assert shown["verdict"] != "green", json.dumps(shown, indent=2, sort_keys=True)
    assert "candidate" in shown["stale"], shown["stale"]


def test_tampered_evidence_is_refused_without_rewriting_the_human_claim(
    tmp_path: Path,
) -> None:
    """The human file stays the tamper marker; the reader never self-heals."""
    repo = make_repo(tmp_path, PASS_SUITE)
    run_path = green_control(repo, tmp_path, "tamper")
    stored_before = (run_path / "summary.md").read_text(encoding="utf-8")
    with (run_path / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write("{tampered-evidence\n")

    shown = show_json(repo, tmp_path, "current")
    assert shown["verdict"] != "green", json.dumps(shown, indent=2, sort_keys=True)
    displayed = show_result(repo, tmp_path, "current", as_json=False)
    assert displayed.returncode == 0, displayed.stderr
    assert "green" not in displayed.stdout.lower(), displayed.stdout
    assert "summary_md_mismatch" in shown["issues"], shown["issues"]

    stored = (run_path / "summary.md").read_text(encoding="utf-8")
    assert stored == stored_before, "reader rewrote the tampered human claim"


def test_relative_parent_location_never_reaches_summary_artifacts(
    tmp_path: Path,
) -> None:
    """A relative ``..`` location must not escape into shareable summaries (6)."""
    repo = make_repo(tmp_path, PASS_SUITE)
    run_path = green_control(repo, tmp_path, "redaction")
    lines = (run_path / "events.jsonl").read_text(encoding="utf-8").splitlines()
    template = json.loads(lines[0])
    template.update(
        {
            "kind": "collection.finish",
            "pid": 987654,
            "local_sequence": 999999,
            "phase": None,
            "phase_id": None,
            "payload": {
                "nodeid": "../private/test_x.py::test_x",
                "file": "../private/test_x.py",
                "line": 7,
            },
        }
    )
    with (run_path / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(template) + "\n")

    json_result = show_result(repo, tmp_path, "current")
    assert json_result.returncode == 0, json_result.stderr
    md_result = show_result(repo, tmp_path, "current", as_json=False)
    assert md_result.returncode == 0, md_result.stderr
    for label, text in (
        ("show --json", json_result.stdout),
        ("show markdown", md_result.stdout),
        (
            "published summary.json",
            (run_path / "summary.json").read_text(encoding="utf-8"),
        ),
        ("published summary.md", (run_path / "summary.md").read_text(encoding="utf-8")),
    ):
        assert ".." not in text, f"{label} leaked a parent path: {text[:2000]}"

    shown = json.loads(json_result.stdout)
    assert shown["counts"]["not_run"] >= 1, json.dumps(shown["counts"])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "--tb=short"]))
