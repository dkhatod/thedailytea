"""Consumer falsifiers for the tracked pytest observer.

Every test drives the public `observe run` / `observe show` surface against a
throwaway synthetic pytest suite. Nothing here touches the project suites or a
gate.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = Path(os.environ.get("TDT_OBSERVER", str(TOOL_DIR / "observe")))
PY = Path(sys.executable)

SENTINEL = "SECRET_ITEM_BODY_z9q7"

PASS_SUITE = {
    "test_sample.py": """
import pytest

def test_pass():
    assert True

def test_skip():
    pytest.skip("skip body stays raw")

@pytest.mark.xfail(reason="known")
def test_xfail():
    assert False
""",
}

FAIL_SUITE = {
    "test_fail.py": f"""
import pytest

SENTINEL = {SENTINEL!r}

@pytest.mark.parametrize("value", [SENTINEL])
def test_fails(value):
    assert False, "failure body " + value

def test_after_one():
    assert True

def test_after_two():
    assert True
""",
}

COLLISION_SUITE = {
    "pkg/a.b_test.py": "def test_x():\n    assert True\n",
    "pkg/a/b_test.py": "def test_x():\n    assert True\n",
    "conftest.py": """
import pytest

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    yield
    if nextitem is not None:
        pytest.exit("early", returncode=0)
""",
}

SLEEP_SUITE = {
    "test_sleep.py": """
import pathlib
import time

def test_slow():
    pathlib.Path('child-started').write_text('yes')
    time.sleep(4)
""",
}

BLOCK_SUITE = {
    "test_block.py": """
import time
import pytest

@pytest.fixture
def blocked():
    time.sleep(30)

def test_never(blocked):
    assert True
""",
}

XD_SUITE = {
    "test_a_shared.py": "def test_shared():\n    assert True\n",
    "test_b_shared.py": "def test_shared():\n    assert True\n",
}

ENV_PROBE_SUITE = {
    "test_env_handshake.py": """
import json
import os
from pathlib import Path

def test_child_env():
    names = {key: value for key, value in os.environ.items()
             if key.startswith(("TDT", "TDTOBS"))}
    Path(os.environ["ENV_PROBE_PATH"]).write_text(json.dumps(names))
""",
}


def make_repo(tmp_path: Path, files: dict[str, str], *, commit: bool = True) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    for name, body in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    if commit:
        run(["git", "init", "-q"], cwd=repo)
        run(["git", "add", "-A"], cwd=repo)
        run(
            [
                "git",
                "-c",
                "user.email=pilot@example.invalid",
                "-c",
                "user.name=Pilot",
                "commit",
                "-qm",
                "base",
            ],
            cwd=repo,
        )
    return repo


def run(
    cmd: Sequence[str | Path],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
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


def observer_env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(tmp_path / "runs")
    env.pop("TDT_RUN_DIR", None)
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
    return run(
        [OBSERVE, "run", stage, "--", *command],
        cwd=repo,
        env=observer_env(tmp_path),
        timeout=timeout,
    )


def current_run(tmp_path: Path) -> str:
    return (tmp_path / "runs" / "CURRENT").read_text(encoding="utf-8").strip()


def run_dir(tmp_path: Path, run_id: str) -> Path:
    return tmp_path / "runs" / run_id


def show(tmp_path: Path, ref: str) -> dict:
    result = run(
        [OBSERVE, "show", ref, "--json"],
        cwd=tmp_path / "repo",
        env=observer_env(tmp_path),
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def events(run_path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in (run_path / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_clean_pass_skip_xfail_is_accounted_and_green(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    result = do_run(repo, tmp_path, "clean", pytest_cmd())
    assert result.returncode == 0, result.stdout + result.stderr

    summary = show(tmp_path, "current")
    assert summary["verdict"] == "green"
    assert summary["counts"] == {
        "passed": 1,
        "failed": 0,
        "skipped": 1,
        "xfail": 1,
        "not_run": 0,
        "still_running": 0,
        "killed": 0,
        "unknown": 0,
    }
    assert summary["coverage"]["discovered"] == 3
    assert summary["coverage"]["accounted"] == 3
    assert summary["raw_digest"]
    run_path = run_dir(tmp_path, current_run(tmp_path))
    human = (run_path / "summary.md").read_text(encoding="utf-8")
    assert "slowest=" in human
    manifest = json.loads((run_path / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["selection_ids"]) == 3


def test_x_names_remaining_discovered_ids_as_not_run_and_never_green(
    tmp_path: Path,
) -> None:
    repo = make_repo(tmp_path, FAIL_SUITE)
    result = do_run(repo, tmp_path, "failfast", pytest_cmd("-x"))
    assert result.returncode == 1, result.stdout + result.stderr

    summary = show(tmp_path, "current")
    assert summary["verdict"] == "red"
    assert summary["counts"]["failed"] == 1
    assert summary["counts"]["not_run"] == 2
    assert summary["coverage"]["discovered"] == 3
    assert len(summary["coverage"]["not_run"]) == 2
    for entry in summary["coverage"]["not_run"]:
        assert set(entry) == {"file", "line", "fingerprint"}
    assert SENTINEL not in json.dumps(summary)


def test_stale_summary_after_sha_selection_or_worker_change_is_refused(
    tmp_path: Path,
) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "stale", pytest_cmd("-n", "0")).returncode == 0
    old_id = current_run(tmp_path)
    assert show(tmp_path, old_id)["verdict"] == "green"

    # A newer run does not rewrite an immutable, still-valid run.
    assert do_run(repo, tmp_path, "stale", pytest_cmd("-n", "2")).returncode == 0
    assert show(tmp_path, old_id)["verdict"] == "green"

    # Tampering with the old binding is detected by its own evidence digest.
    manifest_path = run_dir(tmp_path, old_id) / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["worker_class"] = "2"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    changed_workers = show(tmp_path, old_id)
    assert changed_workers["verdict"] == "unknown"
    assert "raw_digest_mismatch" in changed_workers["issues"]

    # A new run on the changed revision binds a new SHA; the old one is stale.
    fresh_id = current_run(tmp_path)
    (repo / "test_sample.py").write_text(
        (repo / "test_sample.py").read_text() + "\ndef test_added():\n    assert True\n",
        encoding="utf-8",
    )
    run(["git", "add", "-A"], cwd=repo)
    run(
        [
            "git",
            "-c",
            "user.email=pilot@example.invalid",
            "-c",
            "user.name=Pilot",
            "commit",
            "-qm",
            "change",
        ],
        cwd=repo,
    )
    stale = show(tmp_path, fresh_id)
    assert stale["verdict"] == "unknown"
    assert "git_sha" in stale["stale"]


def test_malformed_event_or_native_report_yields_unknown(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "evidence", pytest_cmd()).returncode == 0
    path = run_dir(tmp_path, current_run(tmp_path))
    assert show(tmp_path, "current")["verdict"] == "green"

    event_backup = path / "events.backup"
    native_backup = path / "native.backup"
    shutil.copy(path / "events.jsonl", event_backup)
    shutil.copytree(path / "native", native_backup)

    with (path / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write('{"kind":"broken"\n')
    assert show(tmp_path, "current")["verdict"] == "unknown"
    shutil.copy(event_backup, path / "events.jsonl")

    shutil.rmtree(path / "native")
    assert show(tmp_path, "current")["verdict"] == "unknown"
    shutil.copytree(native_backup, path / "native")

    report = path / "native" / "pytest.xml"
    report.write_text(
        report.read_text(encoding="utf-8").replace('failures="0"', 'failures="1"'),
        encoding="utf-8",
    )
    assert show(tmp_path, "current")["verdict"] == "unknown"

    shutil.copytree(native_backup, path / "native", dirs_exist_ok=True)
    report = path / "native" / "pytest.xml"
    report.write_text(report.read_text(encoding="utf-8")[:80], encoding="utf-8")
    truncated = show(tmp_path, "current")
    assert truncated["verdict"] == "unknown"
    assert any("native_report_unreadable" in issue for issue in truncated["issues"])


def test_two_workers_share_phase_name_but_not_phase_identity(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, XD_SUITE)
    result = do_run(repo, tmp_path, "workers", pytest_cmd("-n", "2", "--dist", "load"))
    assert result.returncode == 0, result.stdout + result.stderr
    path = run_dir(tmp_path, current_run(tmp_path))

    record = events(path)
    begins = [
        event
        for event in record
        if event.get("kind") == "phase.begin" and event.get("phase") == "call"
    ]
    ends = [
        event
        for event in record
        if event.get("kind") == "phase.end" and event.get("phase") == "call"
    ]
    assert len({event["pid"] for event in begins}) >= 2
    begin_ids = [event["phase_id"] for event in begins]
    end_ids = [event["phase_id"] for event in ends]
    assert len(begin_ids) == len(set(begin_ids))
    assert len(end_ids) == len(set(end_ids))
    assert set(end_ids) <= set(begin_ids)
    for event in begins:
        assert event["phase_id"].endswith(f":{event['pid']}:{event['local_sequence']}")

    summary = show(tmp_path, "current")
    assert summary["verdict"] == "green"
    assert summary["timing"]["worker_sum_ms"] >= 0
    assert summary["timing"]["worker_sum_is_overlapping"] is True


def test_current_points_to_new_incomplete_run_before_child_executes(
    tmp_path: Path,
) -> None:
    repo = make_repo(tmp_path, {"marker.txt": "before\n"})
    env = observer_env(tmp_path)
    command = [
        OBSERVE,
        "run",
        "interrupt",
        "--",
        PY,
        "-c",
        "import pathlib,time; pathlib.Path('child-started').write_text('yes'); time.sleep(5)",
    ]
    child = subprocess.Popen(
        [str(part) for part in command],
        cwd=repo,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 5
        seen: str | None = None
        while time.monotonic() < deadline:
            pointer = tmp_path / "runs" / "CURRENT"
            if pointer.exists() and not (repo / "child-started").exists():
                seen = pointer.read_text(encoding="utf-8").strip()
                break
            time.sleep(0.02)
        assert seen, "CURRENT was not published before the child started"
        path = run_dir(tmp_path, seen)
        assert path.is_dir()
        assert not (path / "summary.json").exists()
        event_deadline = time.monotonic() + 3
        while time.monotonic() < event_deadline and not (path / "events.jsonl").exists():
            time.sleep(0.02)
        assert any(event["kind"] == "stage.begin" for event in events(path))
    finally:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait(timeout=10)


def test_summary_redacts_environment_values_and_item_bodies(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, FAIL_SUITE)
    env = observer_env(tmp_path)
    env["TDT_SENTINEL_ENV"] = "ENV_SECRET_q1w2e3"
    result = run([OBSERVE, "run", "redact", "--", *pytest_cmd()], cwd=repo, env=env)
    assert result.returncode == 1
    path = run_dir(tmp_path, current_run(tmp_path))

    summary_text = (path / "summary.json").read_text(encoding="utf-8")
    human_text = (path / "summary.md").read_text(encoding="utf-8")
    for secret in (SENTINEL, "ENV_SECRET_q1w2e3", "failure body"):
        assert secret not in summary_text
        assert secret not in human_text
    assert SENTINEL in (path / "events.jsonl").read_text(encoding="utf-8")
    # Federation step 3 premise change: native/pytest.xml is scrubbed at
    # finalize before digest/publish (it is now uploaded), so the raw
    # traceback surface is gone -- failure message/text are bounded.
    # The parametrized node id still names the sentinel in the testcase
    # name attribute, exactly as it does in events.jsonl nodeids.
    native_root = ET.parse(path / "native" / "pytest.xml").getroot()  # noqa: S314 - locally generated JUnit
    for failure in native_root.iter("failure"):
        assert len(failure.attrib.get("message", "")) <= 120
        assert len(failure.text or "") <= 120

    assert "failure=" in human_text
    summary = json.loads(summary_text)
    assert summary["first_failure"]["fingerprint"]
    assert summary["first_failure"]["file"] == "test_fail.py"
    assert summary["first_failure"]["line"] > 0
    assert "::" not in summary["first_failure"]["fingerprint"]


def test_deleting_published_summary_makes_show_non_green(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "published", pytest_cmd()).returncode == 0
    path = run_dir(tmp_path, current_run(tmp_path))
    (path / "summary.json").unlink()
    (path / "summary.md").unlink()

    result = show(tmp_path, "current")
    assert result["verdict"] != "green"
    assert "published_summary_missing" in result["issues"]


def test_colliding_junit_keys_cannot_hide_a_not_run_unit(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, COLLISION_SUITE)
    result = do_run(repo, tmp_path, "collision", pytest_cmd("--import-mode=importlib"))
    assert result.returncode in {0, 2}, result.stdout + result.stderr

    summary = show(tmp_path, "current")
    assert summary["verdict"] != "green"
    assert summary["coverage"]["discovered"] == 2
    assert summary["counts"]["not_run"] >= 1


def test_tree_change_during_run_makes_run_and_show_agree(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, SLEEP_SUITE)
    env = observer_env(tmp_path)
    child = subprocess.Popen(
        [
            str(OBSERVE),
            "run",
            "midrun",
            "--",
            *[str(part) for part in pytest_cmd()],
        ],
        cwd=repo,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not (repo / "child-started").exists():
            time.sleep(0.02)
        assert (repo / "child-started").exists()
        (repo / "untracked-during-run.txt").write_text("changed\n", encoding="utf-8")
        stdout, stderr = child.communicate(timeout=30)
        assert child.returncode == 2, stdout + stderr
        assert "GREEN" not in stdout
        current = show(tmp_path, "current")
        assert current["verdict"] == "unknown"
        assert "candidate" in current["stale"]
    finally:
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=10)


def test_stale_summary_md_is_refused_without_a_self_heal(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "markdown", pytest_cmd()).returncode == 0
    path = run_dir(tmp_path, current_run(tmp_path))
    markdown = path / "summary.md"
    tampered = "GREEN stale claim\n"
    markdown.write_text(tampered, encoding="utf-8")

    for _ in range(2):
        result = show(tmp_path, "current")
        assert result["verdict"] == "unknown"
        assert "summary_md_mismatch" in result["issues"]
        assert markdown.read_text(encoding="utf-8") == tampered, "reader rewrote the claim"
        assert result["summary_md"]["observed_sha256"]
        assert result["summary_md"]["expected_sha256"]


def test_relative_parent_path_is_reduced_to_basename(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "paths", pytest_cmd()).returncode == 0
    path = run_dir(tmp_path, current_run(tmp_path))
    template = json.loads((path / "events.jsonl").read_text(encoding="utf-8").splitlines()[0])
    template["kind"] = "collection.finish"
    template["pid"] = 432198
    template["local_sequence"] = 9999
    template["phase"] = None
    template["phase_id"] = None
    template["payload"] = {
        "nodeid": "../private_work/test_secret.py::test_hidden",
        "file": "../private_work/test_secret.py",
        "line": 7,
    }
    with (path / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(template) + "\n")

    summary = show(tmp_path, "current")
    not_run = summary["coverage"]["not_run"]
    assert any(entry["file"] == "test_secret.py" for entry in not_run)
    assert ".." not in json.dumps(summary)
    assert ".." not in (path / "summary.md").read_text(encoding="utf-8")


def test_bare_pytest_token_is_detected_and_caller_junitxml_is_refused(
    tmp_path: Path,
) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "bare", ["pytest", "-q"]).returncode == 0
    assert show(tmp_path, "current")["verdict"] == "green"

    ambiguous = do_run(repo, tmp_path, "ambiguous", pytest_cmd("--junitxml=other.xml"))
    assert ambiguous.returncode == 2
    assert "--junitxml" in ambiguous.stderr
    assert not (repo / "other.xml").exists()


def test_replayed_events_are_idempotent_but_conflicting_reuse_is_unknown(
    tmp_path: Path,
) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "replay", pytest_cmd()).returncode == 0
    path = run_dir(tmp_path, current_run(tmp_path))
    original = (path / "events.jsonl").read_text(encoding="utf-8").splitlines()[0]

    with (path / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(original + "\n")
    assert show(tmp_path, "current")["verdict"] == "green"

    conflict = json.loads(original)
    conflict["payload"] = {"replayed": "different"}
    with (path / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(conflict) + "\n")
    result = show(tmp_path, "current")
    assert result["verdict"] == "unknown"
    assert any("conflicting_event" in issue for issue in result.get("issues", []))


def test_setup_error_points_current_at_incomplete_run(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, PASS_SUITE)
    assert do_run(repo, tmp_path, "before", pytest_cmd()).returncode == 0
    old_id = current_run(tmp_path)

    broken = run([OBSERVE, "run", "after"], cwd=repo, env=observer_env(tmp_path))
    assert broken.returncode == 2
    new_id = current_run(tmp_path)
    assert new_id != old_id
    assert run_dir(tmp_path, new_id).is_dir()
    assert show(tmp_path, "current")["verdict"] == "unknown"
    assert show(tmp_path, old_id)["verdict"] == "green"


@pytest.mark.parametrize(
    ("program", "expected"),
    [("import sys; sys.exit(7)", 7), ("pass", 2)],
)
def test_exit_status_rule(tmp_path: Path, program: str, expected: int) -> None:
    repo = make_repo(tmp_path, {"marker.txt": "x\n"})
    result = do_run(repo, tmp_path, "exit", [PY, "-c", program])
    assert result.returncode == expected, result.stdout + result.stderr
    summary = show(tmp_path, "current")
    if expected == 2:
        assert summary["verdict"] == "unknown"
        assert summary["observer_error"]


def test_child_gets_observer_namespace_handshake_without_observer_owned_tdt_vars(
    tmp_path: Path,
) -> None:
    repo = make_repo(tmp_path, ENV_PROBE_SUITE)
    env = {
        key: value
        for key, value in observer_env(tmp_path).items()
        if key == "TDT_VISIBILITY_HOME" or not key.startswith(("TDT", "TDTOBS"))
    }
    env["ENV_PROBE_PATH"] = str(tmp_path / "child-env.json")
    env["TDT_OBSERVER"] = str(OBSERVE)
    env["TDT_DATABASE_URL"] = "postgresql://probe.invalid/db"
    for key in (
        "TDT_RUN_DIR",
        "TDT_RUN_ID",
        "TDT_BINDING_ID",
        "TDT_STAGE",
        "TDT_ATTEMPT",
    ):
        env[key] = f"stale-parent-{key}"

    result = run(
        [OBSERVE, "run", "handshake", "--", *pytest_cmd()],
        cwd=repo,
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    run_id = current_run(tmp_path)
    path = run_dir(tmp_path, run_id)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    child_env = json.loads((tmp_path / "child-env.json").read_text(encoding="utf-8"))
    assert child_env == {
        "TDTOBS_RUN_DIR": str(path),
        "TDTOBS_RUN_ID": run_id,
        "TDTOBS_BINDING_ID": manifest["binding_id"],
        "TDTOBS_STAGE": "handshake",
        "TDTOBS_ATTEMPT": "1",
        "TDT_DATABASE_URL": "postgresql://probe.invalid/db",
    }

    # The plugin must consume the new names, not just receive them.
    record = events(path)
    assert any(event.get("kind") == "worker.identity" for event in record)
    assert any(event.get("kind") == "stage.exit" for event in record)
    assert show(tmp_path, "current")["verdict"] == "green"


def _common_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "tdt_visibility_retention_common",
        TOOL_DIR / "tdt_test_visibility" / "common.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fake_run_names() -> list[str]:
    return [f"20260101T{second:06d}-{'a' * 10}" for second in range(22)]


def _make_fake_run(root: Path, name: str) -> Path:
    path = root / name
    path.mkdir()
    (path / "native").mkdir()
    (path / "logs").mkdir()
    (path / "events.jsonl").write_text("", encoding="utf-8")
    return path


def test_prune_keeps_twenty_newest_and_preserves_pointer_targets(
    tmp_path: Path,
) -> None:
    common = _common_module()
    root = tmp_path / "runs"
    root.mkdir()
    names = _fake_run_names()
    for name in names:
        _make_fake_run(root, name)
    (root / "CURRENT").write_text(names[-1] + "\n", encoding="utf-8")
    (root / "LAST-verify-fast").write_text(names[-2] + "\n", encoding="utf-8")

    removed = common.prune_runs(root)

    remaining = sorted(path.name for path in root.iterdir() if path.is_dir())
    assert [path.name for path in removed] == names[:2]
    assert remaining == names[2:]
    assert (root / names[-1]).is_dir()
    assert (root / names[-2]).is_dir()


def test_prune_preserves_pointer_targets_even_when_oldest(tmp_path: Path) -> None:
    common = _common_module()
    root = tmp_path / "runs"
    root.mkdir()
    names = _fake_run_names()
    for name in names:
        _make_fake_run(root, name)
    (root / "CURRENT").write_text(names[0] + "\n", encoding="utf-8")
    (root / "LAST-verify-fast").write_text(names[1] + "\n", encoding="utf-8")

    removed = common.prune_runs(root)

    assert [path.name for path in removed] == names[2:4]
    assert (root / names[0]).is_dir() and (root / names[1]).is_dir()


def test_prune_respects_explicit_protection_and_unrelated_directories(
    tmp_path: Path,
) -> None:
    common = _common_module()
    root = tmp_path / "runs"
    root.mkdir()
    names = _fake_run_names()
    for name in names:
        _make_fake_run(root, name)
    unrelated = root / "scratch"
    unrelated.mkdir()
    lookalike = root / "20260101T000100-zzzzzzzzzz"
    lookalike.mkdir()

    removed = common.prune_runs(root, protected=[root / names[0], root / names[1]])

    assert [path.name for path in removed] == names[2:4]
    assert unrelated.is_dir() and lookalike.is_dir()
    runs = [path for path in root.iterdir() if common.RUN_DIR_NAME.fullmatch(path.name)]
    assert len(runs) == 20


def test_prune_is_bounded_and_idempotent(tmp_path: Path) -> None:
    common = _common_module()
    root = tmp_path / "runs"
    root.mkdir()
    names = _fake_run_names()[:21]
    for name in names:
        _make_fake_run(root, name)

    first = common.prune_runs(root, keep=20)

    assert [path.name for path in first] == [names[0]]
    assert common.prune_runs(root, keep=20) == []
    assert len([path for path in root.iterdir() if path.is_dir()]) == 20
