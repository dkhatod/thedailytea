"""Seam checks config: present tables load, missing or malformed config refuses exit 2."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
BIN = REPO / "harness" / "bin"
sys.path.insert(0, str(REPO))
sys.path.append(str(BIN))

import seam_config  # noqa: E402  # pyrefly: ignore[missing-import]

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

PYPROJECT = '[tool.tdt.seam_checks]\n"backend/app/plugins/" = ["true"]\n'


def test_a_present_table_is_loaded(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    merged = seam_config.with_seam_checks({"paths": {"corpus": "harness/corpus"}}, tmp_path)
    assert merged["seam_checks"] == {"backend/app/plugins/": ["true"]}
    assert merged["paths"] == {"corpus": "harness/corpus"}


def test_missing_pyproject_raises_config_error(tmp_path: Path) -> None:
    with pytest.raises(seam_config.ConfigError, match=r"pyproject\.toml"):
        seam_config.read_seam_checks(tmp_path)


def test_missing_table_raises_config_error(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[tool.tdt.visibility]\npath_roots = []\n")
    with pytest.raises(seam_config.ConfigError, match=r"missing \[tool\.tdt\.seam_checks\]"):
        seam_config.read_seam_checks(tmp_path)


def test_malformed_toml_raises_config_error(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[tool.tdt.seam_checks\n")
    with pytest.raises(seam_config.ConfigError, match="malformed TOML"):
        seam_config.read_seam_checks(tmp_path)


def _gate_repo(tmp_path: Path, pyproject: str | None) -> Path:
    repo = tmp_path / "repo"
    (repo / "harness").mkdir(parents=True)
    shutil.copytree(BIN, repo / "harness" / "bin", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(REPO / "harness" / "harness.toml", repo / "harness")
    if pyproject is not None:
        (repo / "pyproject.toml").write_text(pyproject)
    seam = repo / "backend" / "app" / "plugins" / "foo.py"
    seam.parent.mkdir(parents=True)
    seam.write_text("# seam\n")
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "base"]):
        ran = proc.run(
            ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=repo, timeout=30
        )
        assert ran.ok, ran.stderr
    seam.write_text("# seam edit\n")
    return repo


@pytest.mark.parametrize(
    ("pyproject", "message"),
    [
        (None, "cannot read"),
        ("[tool.tdt.visibility]\npath_roots = []\n", "missing [tool.tdt.seam_checks]"),
        ("[tool.tdt.seam_checks\n", "malformed TOML"),
    ],
)
def test_the_gate_refuses_missing_or_malformed_seam_config(
    tmp_path: Path, pyproject: str | None, message: str
) -> None:
    repo = _gate_repo(tmp_path, pyproject)
    argv = [
        sys.executable,
        "harness/bin/harness.py",
        "check",
        "--fail-on-seam",
        "--base",
        "HEAD",
    ]
    ran = proc.run(argv, cwd=repo, timeout=30)
    assert ran.code == 2, ran.stderr
    assert message in str(ran.stderr)
