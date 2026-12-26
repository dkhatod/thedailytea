"""The landing floor runs its cheap stages before owner-tests and stops at the first red."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
for _path in (str(SCRIPTS), str(TESTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from test_land_check import _repo  # noqa: E402  # pyrefly: ignore[missing-import]

PARITY_FILES = (
    "scripts/tests/test_static_argv_parity.py",
    "harness/tests/test_selftest.py",
    "harness/tests/test_primitive_duplication.py",
)
ORDER = [
    "wall-signal",
    "parity trio",
    "sizes",
    "static delta",
    "comments",
    "pins",
    "tip-audit",
    "owner-tests",
]
PARITY_OWNED_ENV = "TDTOBS_PARITY_TRIO_OWNED"


def _stage_of(argv: tuple[str, ...]) -> str:
    joined = " ".join(argv)
    if "tip_stamps.py" in joined:
        return "wall-signal"
    if "verify_changed.py" in joined:
        return "owner-tests"
    if "test_static_argv_parity.py" in joined:
        return "parity trio"
    if "check_sizes.py" in joined:
        return "sizes"
    if "static_delta.py" in joined:
        return "static delta"
    if "check_comments.py" in joined:
        return "comments"
    if "rederive.py" in joined:
        return "pins"
    if argv[0] == "make" and "tip-audit" in argv:
        return "tip-audit"
    raise AssertionError(argv)


def _fake(
    sha: str,
    red_stage: str | None,
    calls: list[str],
    seen: dict[str, tuple[tuple[str, ...], dict[str, str]]] | None = None,
):
    def run(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        name = _stage_of(argv)
        calls.append(name)
        if seen is not None:
            seen[name] = (argv, dict(env or {}))
        code = 1 if name == red_stage else 0
        return Ran(code, "ok\n", "", argv)

    return run


@pytest.fixture(autouse=True)
def _isolated_floor_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(PARITY_OWNED_ENV, raising=False)
    monkeypatch.delenv(land_check.OWNER_TESTS_CAP_ENV, raising=False)


@pytest.fixture
def root_and_sha(tmp_path: Path) -> tuple[Path, str]:
    root = _repo(tmp_path)
    return root, land_check.head_sha(root)


def test_green_floor_runs_every_stage_cheap_first_and_keeps_every_witness(
    root_and_sha: tuple[Path, str], capsys: pytest.CaptureFixture[str]
) -> None:
    root, sha = root_and_sha
    calls: list[str] = []
    seen: dict[str, tuple[tuple[str, ...], dict[str, str]]] = {}
    assert land_check.run_checks(sha, root=root, run=_fake(sha, None, calls, seen)) == 0
    assert calls == ORDER, calls
    parity_argv, parity_env = seen["parity trio"]
    assert parity_argv[1:] == ("-m", "pytest", *PARITY_FILES, "-q"), parity_argv
    assert PARITY_OWNED_ENV not in parity_env
    _, owner_env = seen["owner-tests"]
    assert owner_env.get(PARITY_OWNED_ENV) == "1", owner_env
    assert owner_env.get(land_check.OWNER_TESTS_CAP_ENV) == "1500", owner_env
    comments_argv, _ = seen["comments"]
    assert comments_argv[1:] == ("scripts/check_comments.py",), comments_argv
    out = capsys.readouterr().out
    assert "measured green — 8 of 9 step(s); NOT MEASURED: corpus-quality" in out, out


@pytest.mark.parametrize("red_stage", ORDER[:-1])
def test_each_cheap_stage_red_stops_before_owner_tests(
    root_and_sha: tuple[Path, str],
    red_stage: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, sha = root_and_sha
    calls: list[str] = []
    assert land_check.run_checks(sha, root=root, run=_fake(sha, red_stage, calls)) == 1
    assert "owner-tests" not in calls, calls
    assert calls == ORDER[: ORDER.index(red_stage) + 1], calls
    out = capsys.readouterr().out
    assert f"red — 1 of 9 step(s) red against {sha}" in out, out
    assert f"stopped at {red_stage}" in out, out
    for later in ORDER[ORDER.index(red_stage) + 1 :]:
        assert f"land-check: {later}" in out and "skipped — earlier stage red" in out, out
