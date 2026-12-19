"""The base side must be measured in an environment that belongs to it.

`static_delta --base` checks out the base ref into a throwaway worktree and runs the same four
checks there. That checkout used to borrow *this* tree's venv (`uv run --project ROOT`), and that
venv carries the editable install whose `.pth`
(`.venv/lib/python3.13/site-packages/_editable_impl_thedailytea.pth`) holds one line: the absolute
path to **this** worktree's `backend`. So the base probe's interpreter listed this tree as a site
path and resolved every module twice — `app.curated.…` through the borrowed path,
`backend.app.curated.…` from the tree it was actually checking. Two module names for one class
are two classes to a type checker, so the base side reported
**26 signatures against this tree's 12** and an untouched tree printed `fixed: 14` (measured
15 Dec, `static_delta.py --base HEAD` on a clean checkout).

`fixed` is not a cosmetic number: it is the set difference that lets a *new* row hide — a real
`path|code` that collides with a phantom is subtracted as "fixed at the base", a silent pass inside
the instrument whose whole subject is silent passes. So the property is pinned here, twice:

* the same tree measured on both sides reports the same set (and the set is not empty, so the
  equality cannot be satisfied by two broken probes);
* a real removal is still a removal — the base probe sees errors disappearing, so the count that
  says "you fixed something" is not swallowed by whatever isolates the environment.

The two real probes run the actual `pyrefly` binary; the third pins the argv/env rule without a
tool, so it holds even on a tree whose working copy differs from its HEAD.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import types
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import static_delta  # noqa: E402  # pyrefly: ignore[missing-import]
import static_delta_env  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - the one runner

ROOT = static_delta.ROOT
#: The paths the pyrefly probe reads. A difference in any of them is a real difference between this
#: tree and a checkout of HEAD, not a defect in the instrument, so the equality test says so.
_PROBED = ("backend", "pyproject.toml", "uv.lock", "pyrightconfig.json")


@contextmanager
def head_checkout() -> Iterator[Path]:
    """A throwaway worktree of this tree's HEAD, which is what `--base` builds."""
    path = Path(tempfile.mkdtemp(prefix="static-delta-base-"))
    added = proc.run(("git", "worktree", "add", "--detach", str(path), "HEAD"), cwd=ROOT)
    assert added.code == 0, added.stderr
    try:
        yield path
    finally:
        proc.run(("git", "worktree", "remove", "--force", str(path)), cwd=ROOT)
        shutil.rmtree(path, ignore_errors=True)


def _working_tree_is_head_where_it_matters() -> bool:
    dirty = proc.run(("git", "status", "--porcelain", "--", *_PROBED), cwd=ROOT)
    assert dirty.code == 0, dirty.stderr
    return not dirty.stdout.strip()


def test_the_base_side_measures_the_same_tree_the_current_side_does() -> None:
    """`fixed: 0` on an unmodified tree, with real tools in real checkouts.

    Before the fix this test reads 26 signatures at the base against 12 here: the 14 extra are the
    borrowed editable path, and the delta prints them as `fixed` — work this tree did not do.
    Both sides are throwaway checkouts of HEAD: the floor runs on a clean tree, and planting the
    probe in this tree would dirty it for any test reading the real tree beside this one.
    """
    if not _working_tree_is_head_where_it_matters():
        pytest.skip("this tree's working copy differs from HEAD in the probed paths")
    # Non-vacuity on a green tree: plant the same defect on both sides, so a probe that sees
    # nothing cannot pass by matching two empty sets.
    probe = Path("harness/bin/_static_delta_probe.py")
    defect = 'x: int = "s"\n'
    with head_checkout() as current, head_checkout() as base:
        for tree in (current, base):
            (tree / probe).write_text(defect, encoding="utf-8")
        current_sigs, cur_code = static_delta.pyrefly_signatures(current, None)
        base_sigs, base_code = static_delta.pyrefly_signatures(base, None)
    want = {"harness/bin/_static_delta_probe.py|bad-assignment"}
    assert current_sigs == want, sorted(current_sigs)
    assert cur_code == base_code == 1
    assert base_sigs == current_sigs, sorted(base_sigs - current_sigs)


def test_a_real_removal_is_still_a_removal(tmp_path: Path) -> None:
    """The other half: the base probe must still see an error go away, or `fixed` is deaf.

    A tree that owns its environment by isolating it is one edit away from a tree whose probe
    reads nothing — so the removal leg is measured on real `pyrefly` output, not on a fake set.
    """
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "pyrefly.toml").write_text('project-includes = ["."]\npreset = "default"\n')
    source = tree / "a.py"
    source.write_text('x: int = "s"\n', encoding="utf-8")
    broken, _code = static_delta.pyrefly_signatures(tree, None)
    source.write_text("x: int = 1\n", encoding="utf-8")
    fixed, _code = static_delta.pyrefly_signatures(tree, None)
    assert broken == {"a.py|bad-assignment"}, broken
    assert broken - fixed == {"a.py|bad-assignment"}, fixed


def test_a_caller_environment_cannot_lend_the_base_this_tree_s_venv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The mechanism, pinned without a tool: no inherited path may point at this tree's venv.

    `UV_PROJECT_ENVIRONMENT` in the caller's environment is what `uv` would otherwise obey, and it
    is exactly how a base probe borrows this tree's editable install again. The base side states
    its own venv instead of inheriting one.
    """
    base = tmp_path / "base"
    base.mkdir()
    (base / "pyproject.toml").write_text("[project]\nname = 'fixture'\n", encoding="utf-8")
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", str(ROOT / ".venv"))
    assert static_delta_env.owns_project(base, ROOT)
    prefix = static_delta_env.uv_prefix(base, ROOT)
    assert prefix == ["uv", "run", "--project", str(base)], prefix
    assert static_delta_env.tool_env(base, ROOT)["UV_PROJECT_ENVIRONMENT"] == str(base / ".venv")


def test_this_tree_still_measures_itself_without_syncing() -> None:
    """The current side is the working tree: it keeps its venv and never syncs under the gate."""
    assert not static_delta_env.owns_project(ROOT, ROOT)
    assert static_delta_env.uv_prefix(ROOT, ROOT) == [
        "uv",
        "run",
        "--no-sync",
        "--project",
        str(ROOT),
    ]


def test_a_base_side_that_could_not_run_is_an_environment_error_not_a_verdict(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty base set is not a clean base: `uv` exits 2 when it cannot build the env.

    The tools answer 0 or 1, so a 2 from the base side is "nothing was measured". Counting it as a
    clean base would report every pre-existing failure as this tree's ("introduced") — and the row
    would blame the diff for the toolchain. The documented exit for an environment error is 2.
    """

    def check(cwd: Path, _base_ref: str | None) -> tuple[set[str], int | None]:
        return ({"a.py|E501"}, 1 if cwd == static_delta.ROOT else 2)

    monkeypatch.setattr(static_delta, "CHECKS", {"fake": ("fake tool", check)})
    monkeypatch.setattr(
        static_delta.subprocess,
        "run",
        lambda *_a, **_k: types.SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    assert static_delta.main(["--base", "origin/main"]) == 2
    captured = capsys.readouterr()
    assert "could not run" in captured.err, captured.err
    assert "new:" not in captured.out, captured.out


def test_a_current_side_that_could_not_run_is_not_measured_never_pass(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bare worktree's current `uv run --no-sync` exits 2; its empty sets are not a PASS.

    Measured: without a synced `.venv`, `uv run --no-sync --project . ruff check` exits 2 (it
    creates an empty venv, then cannot spawn ruff). The guard checked only the base side, so the
    current side's empty sets read as a clean tree and the delta printed PASS with
    `0 introduced, 0 pre-existing` — the tools never ran.
    """

    def fake_run(args: list[str], cwd: Path) -> tuple[int, str]:
        del args
        return (2, "error: Failed to spawn: ruff\n") if cwd == static_delta.ROOT else (0, "")

    monkeypatch.setattr(static_delta, "run", fake_run)
    monkeypatch.setattr(
        static_delta.subprocess,
        "run",
        lambda *_a, **_k: types.SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    assert static_delta.main(["--base", "origin/main"]) == 2
    captured = capsys.readouterr()
    assert "NOT-MEASURED" in captured.err, captured.err
    assert "could not run" in captured.err, captured.err
    assert "PASS" not in captured.out, captured.out
    assert "introduced" not in captured.out, captured.out


def test_without_a_base_a_current_side_that_could_not_run_still_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No-base mode measures the current side too: a failed environment is never `0 failing`."""
    monkeypatch.setattr(static_delta, "run", lambda _args, _cwd: (2, "error: Failed to spawn"))
    assert static_delta.main([]) == 2
    captured = capsys.readouterr()
    assert "NOT-MEASURED" in captured.err, captured.err
    assert "failing" not in captured.out, captured.out
