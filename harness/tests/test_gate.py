"""Seam gate: a touched seam passes only when its configured executable check passes.

Receipts prove nothing: an unrelated task's recall record, a task Definition,
or any other administrative history in the tree must not satisfy the gate.
The harness resolves ROOT from its own location, so each test builds a
fixture repo with a copy of the real script and config and drives the real
CLI through subprocess.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
BAD_BASE = "deadbeef" * 5


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return r.stdout.strip()


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def _set_seam_checks(repo: Path, checks: dict[str, list[str]]) -> None:
    """Replace the [seam_checks] table in the fixture copy of harness.toml."""
    config = repo / "harness" / "harness.toml"
    text = config.read_text()
    text = re.sub(r"\[seam_checks\].*?(?=\n\[|\Z)", "", text, flags=re.S)
    lines = ["[seam_checks]"]
    for key, commands in checks.items():
        lines.append(f"{json.dumps(key)} = {json.dumps(commands)}")
    config.write_text(text.rstrip() + "\n\n" + "\n".join(lines) + "\n")


def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD")


def _touch_seam(repo: Path, content: str = "# seam file\n") -> Path:
    p = repo / "backend" / "app" / "plugins" / "foo.py"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return p


def _unrelated_receipt(repo: Path) -> None:
    """An old-style recall receipt in a task unrelated to this diff."""
    f = repo / "harness" / "tasks" / "active" / "TASK-9999-unrelated.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# Unrelated\n\n## Recall\n\n### 2026-01-01 plugins: RULE-001.\n")


@pytest.fixture()
def harness_repo(tmp_path: Path) -> Path:
    (tmp_path / "harness").mkdir()
    shutil.copytree(
        REPO / "harness" / "bin",
        tmp_path / "harness" / "bin",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(REPO / "harness" / "harness.toml", tmp_path / "harness")
    (tmp_path / "README.md").write_text("fixture\n")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def test_only_relevant_guidance_appears_once_even_outside_executable_seams(
    harness_repo: Path,
) -> None:
    for name in ("one.py", "two.py"):
        path = harness_repo / "backend/app/core/auth" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    r = _run(harness_repo, "check")
    assert r.returncode == 0
    assert r.stderr.count("[gated]") == 1
    assert "Review docs/auth-and-api.md" in r.stderr
    assert "Plugin boundary" not in r.stderr


def test_plugin_touch_passes_no_gate_via_unrelated_recall_receipt(harness_repo: Path) -> None:
    """Falsifier: the probe that passed on an unrelated task's receipt now fails."""
    _set_seam_checks(harness_repo, {})  # no executable check configured for plugins
    _touch_seam(harness_repo)
    _unrelated_receipt(harness_repo)
    r = _run(harness_repo, "check", "--fail-on-seam", "--base", _head(harness_repo))
    assert r.returncode == 1
    assert "plugins" in r.stderr
    assert "no executable seam check" in r.stderr


def test_executable_check_must_pass_on_the_seam_material(harness_repo: Path) -> None:
    script = harness_repo / "seam_contract.py"
    script.write_text(
        "import pathlib, sys\n"
        "p = pathlib.Path('backend/app/plugins/foo.py')\n"
        "sys.exit(0 if p.exists() and 'CONTRACT_OK' in p.read_text() else 1)\n"
    )
    _set_seam_checks(harness_repo, {"backend/app/plugins/": [f"{sys.executable} seam_contract.py"]})
    _unrelated_receipt(harness_repo)
    _touch_seam(harness_repo, "# seam file without the contract marker\n")
    gate = ("check", "--fail-on-seam", "--base", _head(harness_repo))
    assert _run(harness_repo, *gate).returncode == 1

    _touch_seam(harness_repo, "# seam file\nCONTRACT_OK = True\n")
    r = _run(harness_repo, *gate)
    assert r.returncode == 0, r.stderr
    assert "seam gate passed" in r.stdout


def test_failing_executable_check_fails_gate(harness_repo: Path) -> None:
    _set_seam_checks(harness_repo, {"backend/app/plugins/": ["false"]})
    _touch_seam(harness_repo)
    r = _run(harness_repo, "check", "--fail-on-seam", "--base", _head(harness_repo))
    assert r.returncode == 1
    assert "false" in r.stderr


def test_missing_base_fails_closed_in_gate_mode(harness_repo: Path) -> None:
    _touch_seam(harness_repo)
    # No --base at all: the gate refuses rather than guessing a comparison.
    r = _run(harness_repo, "check", "--fail-on-seam")
    assert r.returncode == 2
    assert "--base is required" in r.stderr
    assert "--base HEAD" in r.stderr
    for base in ("", BAD_BASE, "0" * 40, "no-such-ref"):
        r = _run(harness_repo, "check", "--fail-on-seam", "--base", base)
        assert r.returncode == 2, (base, r.stderr)
        assert "base" in r.stderr
    # Even a clean tree must not pass on an unresolvable base.
    _git(harness_repo, "add", "-A")
    _git(harness_repo, "commit", "-q", "-m", "touch seam")
    r = _run(harness_repo, "check", "--fail-on-seam", "--base", BAD_BASE)
    assert r.returncode == 2


def test_gate_outside_a_git_checkout_fails_closed(harness_repo: Path) -> None:
    shutil.rmtree(harness_repo / ".git")
    r = _run(harness_repo, "check", "--fail-on-seam", "--base", "HEAD")
    assert r.returncode == 2
    assert "base" in r.stderr
    assert _run(harness_repo, "check").returncode == 0


def test_advisory_mode_never_fails(harness_repo: Path) -> None:
    _set_seam_checks(harness_repo, {"backend/app/plugins/": ["false"]})
    _touch_seam(harness_repo)
    r = _run(harness_repo, "check")
    assert r.returncode == 0
    assert "seam touches detected" in r.stderr
    # A bad base is a warning in advisory mode, never a failure.
    r = _run(harness_repo, "check", "--base", BAD_BASE)
    assert r.returncode == 0
    assert "seam touches detected" in r.stderr


def test_no_seam_touch_passes_without_any_check(harness_repo: Path) -> None:
    _set_seam_checks(harness_repo, {})
    (harness_repo / "README.md").write_text("changed\n")
    r = _run(harness_repo, "check", "--fail-on-seam", "--base", _head(harness_repo))
    assert r.returncode == 0, r.stderr
    assert "no seam touches detected" in r.stdout


def test_check_has_no_task_option(harness_repo: Path) -> None:
    r = _run(harness_repo, "check", "--task", "TASK-0001", "--fail-on-seam")
    assert r.returncode == 2
    assert "--task" in r.stderr


def test_disabled_seam_warn_fails_closed_in_gate_mode(harness_repo: Path) -> None:
    config = harness_repo / "harness" / "harness.toml"
    config.write_text(config.read_text().replace("enabled = true", "enabled = false", 1))
    _touch_seam(harness_repo)
    r = _run(harness_repo, "check", "--fail-on-seam", "--base", _head(harness_repo))
    assert r.returncode == 2
    assert "[seam_warn]" in r.stderr
    # Advisory mode still never fails.
    assert _run(harness_repo, "check").returncode == 0


def test_ci_passes_an_explicit_base_for_pr_and_push() -> None:
    text = (REPO / ".github" / "workflows" / "verify.yml").read_text()
    assert "check --fail-on-seam --base" in text
    assert "pull_request.base.sha" in text
    assert "github.event.before" in text
    assert "fetch-depth: 0" in text
