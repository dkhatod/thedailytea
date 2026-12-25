"""Every size-gate caller pairs `--changed <base>` with `--base <base>`, and the floor reads green.

The defect (q67): `land_check.py`, `verify_commit.py` and `land_train.py` ran
`check_sizes.py --changed <base>` without `--base <base>`, so at HEAD == BASE the child saw no
diff, no claim and no base and refused with exit 2 instead of `size: green (vacuous: nothing
changed)`. The stubbed-runner tests pin each caller's exact argv against the one owner
(`verdict_sources.sizes_argv`), the scratch-repo tests run the real child at HEAD == BASE
(vacuous green) and on a non-empty diff (measured), and the sweep reads every script/Makefile so
a new unpaired caller cannot arrive silently.
"""

from __future__ import annotations

import ast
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
import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
import ops_queue  # noqa: E402  # pyrefly: ignore[missing-import]
import quick  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_sources  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_commit  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

#: What the real size gate needs to run in a scratch repository at HEAD == BASE.
GATE_FILES = (
    "scripts/check_sizes.py",
    "scripts/check_sizes_guard.py",
    "scripts/check_sizes_paths.py",
    "scripts/base_refusal.py",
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

    def fake(argv, *, cwd=None, env=None, timeout=None):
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
    expected = f"measured green — 8 of 9 step(s); NOT MEASURED: corpus-quality against {sha}"
    assert expected in out, out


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
    assert "red — 1 of 9 step(s) red against" in out, out


def test_land_precheck_tree_pins_defers_the_size_pins_step_in_source_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import land_precheck  # pyrefly: ignore[missing-import] - a sibling script
    import rederive  # pyrefly: ignore[missing-import] - a sibling script
    import rederive_docs  # pyrefly: ignore[missing-import] - a sibling script

    seen: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        rederive_docs,
        "_run",
        lambda root, say, steps: seen.append(tuple(step[0] for step in steps)) or 0,
    )
    monkeypatch.setattr(rederive, "_script_count", lambda root: 0)
    monkeypatch.setattr(rederive, "_reachable", lambda root: 0)
    monkeypatch.setenv("DERIVED_GATE_MODE", "source")
    assert land_precheck.tree_pins(tmp_path)[0] == 0
    monkeypatch.setenv("DERIVED_GATE_MODE", "integration")
    assert land_precheck.tree_pins(tmp_path)[0] == 0
    assert "size pins" not in seen[0] and "size pins" in seen[1]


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
    assert (
        "check_sizes.py --changed $(if $(filter command line,$(origin BASE)),'$(BASE)',)"
        " $(if $(filter command line,$(origin BASE)),--base '$(BASE)',)" in recipe
    ), (
        "check-sizes-changed must pass a command-line BASE as both floor and change set, "
        "and never a guessed default"
    )
    assert 'check_sizes.py --changed "$$base" --base "$$base"' in recipe, (
        "verify-static-changed must pass its resolved base as both floor and change set"
    )


def test_sizes_argv_is_the_one_owner_of_the_pair() -> None:
    """One helper spells the pair for every caller; no second copy may drift."""
    assert verdict_sources.sizes_argv("abc1234") == (
        "scripts/check_sizes.py",
        "--changed",
        "abc1234",
        "--base",
        "abc1234",
    )


def test_land_train_default_per_branch_pairs_changed_with_the_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A per-branch merge with an empty net diff must read vacuous green, not exit 2."""
    seen: list[tuple[str, ...]] = []

    def fake_run(argv, **_kw):
        seen.append(tuple(str(one) for one in argv))
        return Ran(0, "ok\n", "", tuple(argv))

    monkeypatch.setattr(land_train.proc, "run", fake_run)
    assert land_train.default_per_branch(tmp_path, "abc1234") == 0
    assert seen[-1][1:] == (
        "scripts/check_sizes.py",
        "--changed",
        "abc1234",
        "--base",
        "abc1234",
    ), seen[-1]
    assert seen[-1][0] == sys.executable


def test_verify_commit_sizes_proof_is_the_vacuous_green_at_head_equal_base(
    tmp_path: Path,
) -> None:
    """At HEAD == BASE the proof row is PASS/vacuous, not RED `no summary line` from exit 2."""
    root, sha = _gate_repo(tmp_path)
    seen: list[tuple[str, ...]] = []

    def run_child(argv, *, cwd=None, timeout=None):
        argv = tuple(str(one) for one in argv)
        if any(Path(one).name == "check_sizes.py" for one in argv):
            seen.append(argv)
            start = next(i for i, one in enumerate(argv) if Path(one).name == "check_sizes.py")
            return proc.run((sys.executable, *argv[start:]), cwd=cwd, timeout=timeout)
        return Ran(0, "ok\n", "", argv)

    ctx = verify_commit.Ctx(tree=root, base=sha)
    proof = next(one for one in verify_commit.PROOFS if one.label(ctx).startswith("check_sizes "))
    row = verify_commit.measure(proof, ctx, run=run_child, timeout=60, index=1)
    assert row.status == "PASS", (row.detail, row.red, row.text)
    assert row.detail == "nothing changed, so nothing was checked"
    assert "vacuous: nothing changed" in row.text
    assert seen[-1][-4:] == ("--changed", sha, "--base", sha), seen[-1]


def _unpaired_size_callers(root: Path) -> list[str]:
    """Scripts and Makefile lines that spell check_sizes `--changed` without `--base`."""
    offenders: list[str] = []
    for path in sorted((root / "scripts").glob("*.py")):
        if path.name == "check_sizes.py":
            continue  # the gate defines the flag; it is not a caller
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        docstrings = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        }
        strings: list[tuple[ast.expr, str]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if id(node) not in docstrings:
                    strings.append((node, node.value))
            elif isinstance(node, ast.JoinedStr):
                text = "".join(
                    part.value
                    for part in node.values
                    if isinstance(part, ast.Constant) and isinstance(part.value, str)
                )
                strings.append((node, text))
        if not (
            any("check_sizes.py" in text for _, text in strings)
            or any(
                isinstance(node, ast.Import)
                and any(alias.name == "check_sizes" for alias in node.names)
                for node in ast.walk(tree)
            )
        ):
            continue
        parents = {
            child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)
        }
        for node, text in strings:
            if "--changed" not in text or text.startswith("Makefile::"):
                continue
            scope = node
            while scope in parents and not isinstance(
                scope, (ast.Call, ast.List, ast.Tuple, ast.Set, ast.Dict)
            ):
                scope = parents[scope]
            segment = ast.get_source_segment(source, scope) or text
            if "--base" not in segment:
                offenders.append(f"{path.relative_to(root)}:{node.lineno}: {segment.strip()}")
    makefile = root / "Makefile"
    if makefile.is_file():
        for lineno, line in enumerate(makefile.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if "check_sizes" in line and "--changed" in line and "--base" not in line:
                offenders.append(f"Makefile:{lineno}: {line.strip()}")
    return offenders


def test_every_check_sizes_changed_caller_pairs_changed_with_the_base() -> None:
    """The class fix: no script or Makefile recipe calls the gate unpaired."""
    offenders = _unpaired_size_callers(SCRIPTS.parent)
    assert offenders == [], "\n".join(offenders)


def test_the_sweep_flags_an_unpaired_caller_in_a_scratch_tree(tmp_path: Path) -> None:
    """The sweep is not vacuous: a new unpaired script or Makefile line is named."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "bad.py").write_text(
        'ARGV = ["scripts/check_sizes.py", "--changed", "abc"]\n', encoding="utf-8"
    )
    (tmp_path / "scripts" / "good.py").write_text(
        'ARGV = ["scripts/check_sizes.py", "--changed", "abc", "--base", "abc"]\n',
        encoding="utf-8",
    )
    (tmp_path / "Makefile").write_text(
        "check:\n\tuv run python scripts/check_sizes.py --changed abc\n", encoding="utf-8"
    )
    found = _unpaired_size_callers(tmp_path)
    assert any("bad.py" in one for one in found), found
    assert any("Makefile" in one for one in found), found
    assert not any("good.py" in one for one in found), found
