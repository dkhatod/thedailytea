"""`make land-check BASE=<tip>` at an empty diff (HEAD == BASE) must read the vacuous green.

The defect (q67): `land_check.py` ran `check_sizes.py --changed <base>` without `--base <base>`,
so at HEAD == BASE the child saw no diff, no claim and no base and refused with exit 2 instead of
`size: green (vacuous: nothing changed)`. The stubbed-runner test pins the exact argv against the
one owner's spelling (`verdict_sources.SIZES_COMMAND`); the scratch-repo tests run the real child
through `run_checks` at HEAD == BASE (vacuous green) and on a non-empty diff (measured).
"""

from __future__ import annotations

import shlex
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import ops_queue  # noqa: E402  # pyrefly: ignore[missing-import]
import quick  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_sources  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

#: What the real size gate needs to run in a scratch repository at HEAD == BASE.
GATE_FILES = (
    "scripts/check_sizes.py",
    "scripts/check_sizes_paths.py",
    "scripts/check_sizes_base.py",
    "scripts/verdict_base.py",
    "scripts/lanes_ledger.py",
    "harness/core/__init__.py",
    "harness/core/proc.py",
    "harness/core/ran.py",
)


def _git(root: Path, *args: str) -> None:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)


def _gate_repo(tmp_path: Path) -> tuple[Path, str]:
    """A real git repo carrying the real gate, committed, so its HEAD is the base."""
    root = tmp_path / "repo"
    for rel in GATE_FILES:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SCRIPTS.parent / rel, target)
    (root / ".gitignore").write_text("__pycache__/\n*.pyc\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base: the size gate at HEAD")
    head = proc.run(("git", "rev-parse", "HEAD"), cwd=root, timeout=60)
    assert head.ok, head.stderr
    return root, head.text_out.strip()


def _run_checks(root: Path, base: str, *, real_sizes: bool) -> tuple[int, list[tuple[str, ...]]]:
    """`run_checks` with git real, other stages stubbed, the sizes stage optionally real."""
    seen: list[tuple[str, ...]] = []

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        is_sizes = any(Path(arg).name == "check_sizes.py" for arg in argv)
        if is_sizes:
            seen.append(argv)
        if argv[0] == "git" or (is_sizes and real_sizes):
            return proc.run(argv, cwd=cwd, timeout=timeout)
        return Ran(0, "ok\n", "", argv)

    return land_check.run_checks(base, root=root, run=fake), seen


def test_run_checks_passes_the_sizes_stage_one_base_for_change_set_and_floor(
    tmp_path: Path,
) -> None:
    """The sizes argv must spell `--changed <base> --base <base>`, the one owner's spelling."""
    root, sha = _gate_repo(tmp_path)
    code, seen = _run_checks(root, sha, real_sizes=False)
    assert code == 0
    assert len(seen) == 1, seen
    one_owner = shlex.split(verdict_sources.SIZES_COMMAND.format(base=sha))[3:]
    assert seen[0] == (sys.executable, *one_owner), seen[0]
    assert seen[0][-4:] == ("--changed", sha, "--base", sha)


def test_an_empty_diff_at_the_base_is_the_vacuous_green_not_a_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The q67 red: HEAD == BASE ran `--changed <base>` alone and the child exited 2."""
    root, sha = _gate_repo(tmp_path)
    code, seen = _run_checks(root, sha, real_sizes=True)
    assert code == 0
    assert seen[0][-4:] == ("--changed", sha, "--base", sha)
    out = capsys.readouterr().out
    assert "size: green (vacuous: nothing changed, so nothing was checked)" in out, out
    assert "refused" not in out, out
    assert f"green — 6 of 6 step(s) green against {sha}" in out, out


def test_a_non_empty_diff_still_measures_the_change_set_against_the_base(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Adding --base must not turn a real breach green: one line past the ceiling still reds."""
    root, base = _gate_repo(tmp_path)
    grown = root / "backend" / "tests" / "grown.py"
    grown.parent.mkdir(parents=True)
    grown.write_text("".join(f"x{index} = {index}\n" for index in range(701)), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "one line past the 700 ceiling")
    code, seen = _run_checks(root, base, real_sizes=True)
    assert code == 1
    assert seen[0][-4:] == ("--changed", base, "--base", base)
    out = capsys.readouterr().out
    assert "1 changed file(s) checked, 1 over budget, 1 over ceiling" in out, out
    assert "red — 1 of 6 step(s) red against" in out, out


def test_the_other_size_gate_callers_pair_changed_with_the_same_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Same defect, same fix: land_gate, quick and ops_queue name one base for both flags."""
    gates = {name: (script, flags) for name, script, flags in land_gate.GATES}
    script, gate_flags = gates["check_sizes"]
    assert script == "scripts/check_sizes.py"
    assert gate_flags == ("--changed", "{base}", "--base", "{base}")
    seen: list[tuple[str, ...]] = []
    monkeypatch.setattr(quick, "sh", lambda argv, **_kw: (seen.append(tuple(argv)) or 0, ""))
    quick.stage_sizes(base="abc1234")
    assert seen[-1][-4:] == ("--changed", "abc1234", "--base", "abc1234"), seen[-1]

    class _Ok:
        missing = None
        timed_out = False
        code = 0

    def fake_run(argv, **_kw):
        seen.append(tuple(argv))
        return _Ok()

    monkeypatch.setattr(ops_queue.ops, "run", fake_run)
    status, _ = ops_queue.branch_gates("lane/x", "abc1234", tmp_path, 60)
    assert status == ops_queue.ops.OK
    sizes = [argv for argv in seen if "scripts/check_sizes.py" in argv][-1]
    assert sizes[-5:] == ("--changed", "abc1234", "--base", "abc1234", "--quiet")


def test_the_makefile_size_callers_pair_changed_with_the_same_base() -> None:
    """The same q67 refusal hit `make check-sizes-changed` and `verify-static-changed`."""
    recipe = (SCRIPTS.parent / "Makefile").read_text(encoding="utf-8")
    assert "check_sizes.py --changed $(BASE) $(if $(BASE),--base $(BASE))" in recipe, (
        "check-sizes-changed must pass BASE as both floor and change set"
    )
    assert 'check_sizes.py --changed "$$base" --base "$$base"' in recipe, (
        "verify-static-changed must pass its resolved base as both floor and change set"
    )
