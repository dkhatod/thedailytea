"""Red-first proofs for `scripts/land_precheck.py` — the merged-tree precheck (rot #4).

Two layers, because a precheck has two ways to be wrong: it can hand a stage the wrong command
(cheap, an injected runner), or it can be unable to *see* a defect on a real tree (expensive, a
real worktree). The five scratch-tree cases are the rot's own list — an E501, an expired doc page,
a stale derived pin, a failing owning test, and a clean tree — each built by committing into a
detached worktree of this repo at HEAD, so the precheck measures a real diff against a real base
with the tools a lander runs.

A test that mutated the tree it lives in would red its own suite; every case commits on a fresh
branch in one worker-local synced worktree, reset to the base before the next case, and the
worktree is removed when the module ends.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

#: Set by `_precheck` on the child. A precheck measuring a scratch worktree whose diff reached
#: this file would otherwise run these five worktree cases from inside one and spawn five more:
#: the measurement would become the defect. Proven once, from the lane; this is the boundary.
DEPTH_ENV = "LAND_PRECHECK_DEPTH"
if os.environ.get(DEPTH_ENV):
    pytest.skip("inside a scratch tree's precheck run", allow_module_level=True)

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
#: The bound on one stage line's own printed seconds (`_stage_seconds`), used by the depth case:
#: its defect is a 240 s budget kill against a 4.7 s green stage, so 60 s keeps 12x headroom. The
#: stale-pin and clean-tree cases assert *details* instead (no skipped stage, owning tests ran
#: green, pins-only mode), not a wall-clock second: under load average 43 the stale-pin
#: derived-pins stage printed 62.6 s and `_precheck` wall 90.3 s, so a seconds bound there is not
#: contention-proof (review land-precheck-merged-1-pass2 saw the wall flake at 90 s), while a
#: fallback, skip or full-rederive defect shows in the detail or stdout whatever the load.
STAGE_SECONDS = 60.0
for _path in (str(REPO), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_check  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import land_precheck  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402
from harness.core.ran import TIMEOUT, Ran  # noqa: E402


def _green(code: int = 0, out: str = "ok") -> Ran:
    return Ran(code=code, stdout=out, stderr="")


def _boom(*_args: object, **_kwargs: object) -> Ran:
    raise AssertionError("no child should have been run")


def _git(cwd: Path, *args: str) -> str:
    ran = proc.run(("git", *args), cwd=cwd, timeout=180)
    assert ran.code == 0, f"git {' '.join(args)}: {ran.stderr}"
    return str(ran.stdout)


def _commit(tree: Path, message: str) -> None:
    _git(tree, "add", "-A")
    _git(tree, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", message)


def _uv_sync(tree: Path) -> None:
    offline = proc.run(("uv", "sync", "--offline", "--no-progress", "-q"), cwd=tree, timeout=300)
    if offline.code != 0:  # a cold cache needs the network, once
        online = proc.run(("uv", "sync", "--no-progress", "-q"), cwd=tree, timeout=900)
        assert online.code == 0, f"uv sync: {online.stderr}"


class ScratchPool:
    """One worker-local detached worktree, synced once, with a fresh branch and state per case.

    Its own `.venv` is not a convenience: `scripts/static_delta.py` measures the current side in
    the tree's own environment, and a borrowed venv carries another tree's editable install — the
    phantom-half bug `scripts/static_delta_env.py` documents (measured here: 13 phantom "new"
    findings and a FAIL on an untouched tree). `uv sync --offline` links it from the cache.
    """

    def __init__(self, root: Path) -> None:
        self.tree = root / "scratch-tree"
        self.base = _git(REPO, "rev-parse", "HEAD").strip()
        self.branches: set[str] = set()
        self.opened = False

    def open(self) -> None:
        if self.opened:
            return
        _git(REPO, "worktree", "add", "--detach", str(self.tree), self.base)
        self.opened = True
        _uv_sync(self.tree)

    @contextmanager
    def case(self, name: str) -> Iterator[tuple[Path, str]]:
        self.open()
        base = _git(REPO, "rev-parse", "HEAD").strip()
        self.base = base
        branch = f"lpm-scratch-{name}-{os.getpid()}"
        self.branches.add(branch)
        _git(self.tree, "checkout", "--force", "-b", branch, base)
        try:
            yield self.tree, base
        finally:
            try:
                _git(self.tree, "reset", "--hard", base)
                _git(self.tree, "clean", "-ffd")
                _git(self.tree, "checkout", "--force", "--detach", base)
            finally:
                _git(REPO, "branch", "-D", branch)
                self.branches.discard(branch)

    def close(self) -> None:
        if not self.opened:
            return
        _git(REPO, "worktree", "remove", "--force", str(self.tree))
        for branch in sorted(self.branches):
            _git(REPO, "branch", "-D", branch)
        self.branches.clear()
        self.opened = False


@pytest.fixture(scope="module")
def scratch_pool(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ScratchPool]:
    pool = ScratchPool(tmp_path_factory.mktemp("lpm-scratch"))
    try:
        yield pool
    finally:
        pool.close()


def _precheck(tree: Path, base: str) -> tuple[Ran, float]:
    """Run the precheck as a lander does — no `LAND_PRECHECK_DEPTH` in the environment.

    The precheck itself owes that variable to its `owning-tests` child; a test that set it here
    would hide the exact defect this pass fixes (a scratch diff selecting `test_land_precheck.py`
    running these worktree cases from inside one).
    """
    env = {key: value for key, value in os.environ.items() if key != "UV_PROJECT_ENVIRONMENT"}
    started = time.monotonic()
    ran = proc.run(
        (sys.executable, "scripts/land_precheck.py", "--base", base),
        cwd=tree,
        env=env,
        timeout=600,
    )
    return ran, time.monotonic() - started


def _rederive(tree: Path) -> None:
    """The lander's own step before the precheck (QUEUE-PLAN checklist 1): re-derive the pins.

    A lane lands with its derived pins already re-derived; a merge resolution that changes a
    script's line count or last-change day makes `scripts/scripts_inventory.json` stale, and the
    precheck's sixth stage is what says so. The clean case therefore re-derives first, exactly as
    a lander does, and `size_pins --write` records the line count the resolution moved.
    """
    python = str(tree / ".venv" / "bin" / "python")
    pins = proc.run(
        (
            python,
            "-c",
            "import sys; sys.path.insert(0, 'scripts'); sys.path.insert(0, '.');"
            " import land_precheck as lp; print(lp.tree_pins()[0])",
        ),
        cwd=tree,
        timeout=600,
    )
    assert pins.code == 0, pins.stderr
    sized = proc.run((python, "scripts/size_pins.py", "--write"), cwd=tree, timeout=300)
    assert sized.code == 0, sized.stderr


def _stage_line(ran: Ran, name: str) -> str:
    rows = [
        one for one in str(ran.stdout).splitlines() if one.startswith(f"land-precheck: {name} ")
    ]
    assert rows, f"no {name!r} line in:\n{ran.stdout}"
    return rows[-1]


def _stage_seconds(ran: Ran, name: str) -> float:
    """A stage line's own printed seconds, not `_precheck`'s wall clock around the whole run."""
    return float(_stage_line(ran, name).rsplit("(", 1)[1].split(" s")[0])


def _says(ran: Ran) -> str:
    return str(ran.stdout) + str(ran.stderr)


# --- the shape of the run, with an injected runner --------------------------------------------


def test_no_base_refuses_rather_than_guessing(capsys: pytest.CaptureFixture[str]) -> None:
    assert land_precheck.run_precheck(None, run=lambda *a, **k: _green()) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_a_base_that_is_not_a_sha_refuses(capsys: pytest.CaptureFixture[str]) -> None:
    ran = Ran(code=128, stdout="", stderr="fatal: not a commit")
    assert land_precheck.run_precheck("notasha", run=lambda *a, **k: ran) == 2
    assert "is not a commit sha" in capsys.readouterr().out


def test_the_seven_stages_run_in_order_and_stop_at_the_first_red(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    def fake(name: str, code: int):
        def action(*_args: object, **_kwargs: object) -> tuple[int, str]:
            seen.append(name)
            return code, f"{name} detail"

        return action

    codes = {"doc-freshness": 1}
    for name, attr in _ATTR.items():
        monkeypatch.setattr(land_precheck, attr, fake(name, codes.get(name, 0)))
    assert land_precheck.run_precheck("0" * 40, root=tmp_path, run=lambda *a, **k: _green()) == 1
    out = capsys.readouterr().out
    assert seen == ["merge-audit", "static", "doc-freshness"], "a stage after the red one ran"
    assert "stopped at doc-freshness" in out
    assert "land-precheck: static        · exit 0" in out


def test_the_linters_are_the_scoped_static_trio_on_the_touched_files() -> None:
    argv = land_precheck._linters(["scripts/a.py", "scripts/b.py"])
    assert [label for _argv, label in argv] == ["ruff check", "ruff format", "pyrefly check"]
    assert argv[0][0][2:] == ("ruff", "check", "scripts/a.py", "scripts/b.py")
    assert argv[1][0][2:6] == ("ruff", "format", "--check", "scripts/a.py")
    assert argv[2][0][-4:] == land_precheck.PYREFLY_EXCLUDES[-4:]


def test_a_red_static_line_names_the_file_and_the_rule(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(land_precheck.static_changed, "changed_python", lambda base, root: ["a.py"])
    said = Ran(
        code=1, stdout="a.py:3:101: E501 Line too long (120 > 100)\nFound 1 error.\n", stderr=""
    )
    code, detail = land_precheck.stage_static("0" * 40, tmp_path, run=lambda *a, **k: said)
    assert code == 1
    assert "ruff check" in detail and "E501" in detail and "a.py:3" in detail


def _selection(**overrides: object) -> object:
    from scripts import impact

    fields: dict[str, Any] = {
        "base": "0" * 40,
        "changed": ("a.py",),
        "tests": ("scripts/tests/test_a.py",),
        "universe": 10,
        "importers": 1,
        "rule": "imports",
    }
    fields.update(overrides)
    return impact.Selection(**fields)


def test_a_fallback_selection_runs_no_test_and_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import impact

    fallback = "no importer: a.py"
    monkeypatch.setattr(impact, "select", lambda root, base: _selection(fallback=fallback))
    code, detail = land_precheck.stage_owning_tests("0" * 40, tmp_path, run=_boom)
    assert code == 0 and detail.startswith(land_precheck.SKIP)
    assert fallback in detail


def test_a_selection_past_the_precheck_cap_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import impact

    tests = tuple(f"scripts/tests/test_{n:02d}.py" for n in range(land_precheck.MAX_TEST_FILES + 1))
    monkeypatch.setattr(impact, "select", lambda root, base: _selection(tests=tests, universe=900))
    code, detail = land_precheck.stage_owning_tests("0" * 40, tmp_path, run=_boom)
    assert code == 0 and detail.startswith(land_precheck.SKIP)
    assert f"{len(tests)} of 900 test file(s)" in detail


def test_a_budget_kill_in_owning_tests_is_skipped_not_a_red_defect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import impact

    monkeypatch.setattr(impact, "select", lambda root, base: _selection())
    code, detail = land_precheck.stage_owning_tests(
        "0" * 40, tmp_path, run=lambda *a, **k: Ran(code=TIMEOUT, stdout="", stderr="")
    )
    assert code == 0 and detail.startswith(land_precheck.SKIP)
    assert "precheck budget" in detail and "make land-suite" in detail
    assert "owns" in detail


def test_a_budget_kill_leaves_the_precheck_green_with_one_skipped_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit 124 from the stage's own budget is a skip, not exit 1: the precheck stays green."""
    from scripts import impact

    monkeypatch.setattr(impact, "select", lambda root, base: _selection())
    for name, attr in _ATTR.items():
        if name != "owning-tests":
            monkeypatch.setattr(land_precheck, attr, lambda *a, **k: (0, "green"))

    def run(argv: tuple[str, ...], **_kwargs: object) -> Ran:
        if argv[:2] == ("git", "rev-parse"):
            return _green(0, "0" * 40)
        assert argv[1:4] == ("-m", "pytest", "scripts/tests/test_a.py"), argv
        return Ran(code=TIMEOUT, stdout="", stderr="")

    assert land_precheck.run_precheck("0" * 40, root=tmp_path, run=run) == 0
    out = capsys.readouterr().out
    owning = [one for one in out.splitlines() if one.startswith("land-precheck: owning-tests")]
    assert owning and "exit 0" in owning[0] and "skipped —" in owning[0]
    assert "red —" not in out
    assert "green — 7 of 7" in out and "1 skipped" in out


def test_owning_tests_child_gets_the_precheck_depth_and_no_colour_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import impact

    tests = ("scripts/tests/test_a.py", "scripts/tests/test_b.py")
    monkeypatch.setattr(impact, "select", lambda root, base: _selection(tests=tests, universe=20))
    seen: list[dict[str, object]] = []
    argv_seen: list[tuple[str, ...]] = []

    def run(argv: tuple[str, ...], **kwargs: object) -> Ran:
        argv_seen.append(tuple(argv))
        seen.append(kwargs)
        return _green()

    assert land_precheck.stage_owning_tests("0" * 40, tmp_path, run=run)[0] == 0
    assert argv_seen[0][argv_seen[0].index("-n") + 1] == land_check.clamped_workers()
    assert argv_seen[0][-4:] == ("--dist", "loadfile", "-p", "no:randomly")
    env = seen[0].get("env")
    assert isinstance(env, dict)
    assert env.get("LAND_PRECHECK_DEPTH") == "1", "a nested precheck would rerun its scratch trees"
    assert env.get("NO_COLOR") == "1"
    assert "PATH" in env, "the child inherits the environment, not a bare dict"


def test_the_scoped_linters_child_gets_no_colour(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(land_precheck.static_changed, "changed_python", lambda base, root: ["a.py"])
    seen: list[dict[str, object]] = []

    def run(argv: tuple[str, ...], **kwargs: object) -> Ran:
        seen.append(kwargs)
        return _green()

    assert land_precheck.stage_static("0" * 40, tmp_path, run=run)[0] == 0
    env = seen[0].get("env")
    assert isinstance(env, dict) and env.get("NO_COLOR") == "1"


def test_the_one_line_red_item_has_no_colour_escapes() -> None:
    says = Ran(
        code=1,
        stdout="\x1b[1m\x1b[91mE501\x1b[0m Line too long (120 > 100)\n"
        "\x1b[1mscripts/zz_precheck_probe.py:3:101\x1b[0m E501\n",
        stderr="",
    )
    item = land_precheck._item(says)
    said = land_precheck._says(says, "static_delta:")
    assert "\x1b" not in item and "\x1b" not in said
    assert "E501" in item and "zz_precheck_probe.py:3" in item


def test_owning_tests_that_all_skip_inside_the_precheck_are_skipped_not_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import impact

    monkeypatch.setattr(impact, "select", lambda root, base: _selection())
    ran = Ran(
        code=5,
        stdout="SKIPPED [1] scripts/tests/test_land_precheck.py:30: inside a scratch tree's run\n"
        "1 skipped in 0.08s\n",
        stderr="",
    )
    code, detail = land_precheck.stage_owning_tests("0" * 40, tmp_path, run=lambda *a, **k: ran)
    assert code == 0 and detail.startswith(land_precheck.SKIP)
    assert "collected no tests" in detail and "make land-suite" in detail


def test_a_failing_owning_test_is_named_in_the_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import impact

    monkeypatch.setattr(impact, "select", lambda root, base: _selection())
    failed = Ran(
        code=1, stdout="FAILED scripts/tests/test_a.py::test_x - assert 1 == 2\n", stderr=""
    )
    ran_argv: list[tuple[str, ...]] = []

    def run(argv: tuple[str, ...], **_kwargs: object) -> Ran:
        ran_argv.append(tuple(argv))
        return failed

    code, detail = land_precheck.stage_owning_tests("0" * 40, tmp_path, run=run)
    assert code == 1
    assert "test_a.py::test_x" in detail
    assert ran_argv[0][1:4] == ("-m", "pytest", "scripts/tests/test_a.py")
    assert "-n" not in ran_argv[0]


def test_a_rewritten_pin_is_red_naming_every_file_it_moved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The `git diff` half of `land_check.pins`: a rederive that writes is a red, not a fix."""
    moved = "scripts/reachable_pins.json\nevidence/projection/census.json\n"
    monkeypatch.setattr(land_check, "dirty", lambda root, run: False)
    monkeypatch.setattr(
        land_precheck, "tree_pins", lambda root: (0, "rederive: reachable — pinned live 343")
    )

    def run(argv: tuple[str, ...], **_kwargs: object) -> Ran:
        assert argv[:3] == ("git", "diff", "--name-only"), argv
        return Ran(code=0, stdout=moved, stderr="")

    code, detail = land_check.pins(tmp_path, run=run, pins_only=True)
    assert code == 1
    assert "stale pin(s) rewritten" in detail
    assert "scripts/reachable_pins.json" in detail and "census.json" in detail


def test_the_pins_stage_is_land_check_pins_in_pins_only_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[dict[str, object]] = []

    def fake_pins(root: Path, run: object, **kwargs: object) -> tuple[int, str]:
        seen.append(kwargs)
        return 0, "pins match this tree"

    monkeypatch.setattr(land_check, "pins", fake_pins)
    assert land_precheck.stage_pins(tmp_path, run=_boom) == (0, "pins match this tree")
    assert seen[0]["pins_only"] is True, "not the commit-pinned report and wall stamps"


_ATTR = {
    "merge-audit": "stage_merge_audit",
    "static": "stage_static",
    "doc-freshness": "stage_doc_freshness",
    "static-delta": "stage_static_delta",
    "sizes": "stage_sizes",
    "owning-tests": "stage_owning_tests",
    "derived-pins": "stage_pins",
}
_STAGES = land_precheck.stages
_OBLIGATION_ROW = {
    "merge-audit": "merge-audit",
    "static": "static-changed",
    "doc-freshness": "doc-freshness",
}


@pytest.mark.parametrize("dropped", list(_ATTR))
def test_removing_one_stage_makes_that_defect_green(
    dropped: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The mutation: a defect is red only while its own stage is in the list."""
    for name, attr in _ATTR.items():
        code = 1 if name == dropped else 0
        monkeypatch.setattr(land_precheck, attr, lambda *a, c=code, n=name, **k: (c, f"{n} detail"))
    assert land_precheck.run_precheck("0" * 40, root=tmp_path, run=lambda *a, **k: _green()) == 1
    capsys.readouterr()
    monkeypatch.setattr(
        land_precheck,
        "stages",
        lambda base, root, run: [
            (name, action) for name, action in _STAGES(base, root, run) if name != dropped
        ],
    )
    row_id = _OBLIGATION_ROW.get(dropped)
    assert land_precheck.run_precheck("0" * 40, root=tmp_path, run=lambda *a, **k: _green()) == (
        1 if row_id else 0
    )
    out = capsys.readouterr().out
    if row_id:
        assert f"land-precheck: obligations red — blocking: {row_id}" in out
    else:
        assert "land-precheck: green — 6 of 6" in out


def test_land_check_routes_precheck_and_refuses_a_mixed_mode(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(land_precheck, "run_precheck", lambda base, **k: 0 if base else 2)
    assert land_check.main(["--base", "0" * 40, "--precheck"]) == 0
    assert land_check.main(["--base", "0" * 40, "--precheck", "--suite"]) == 2
    assert "differ in mode" in capsys.readouterr().out


def test_the_precheck_report_passes_its_three_obligation_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for _name, attr in _ATTR.items():
        monkeypatch.setattr(land_precheck, attr, lambda *a, **k: (0, "green"))
    assert land_precheck.run_precheck("0" * 40, root=tmp_path, run=lambda *a, **k: _green()) == 0
    out = capsys.readouterr().out
    for row_id in _OBLIGATION_ROW.values():
        assert f"land-precheck: obligation {row_id} · PASSED" in out
    assert "land-precheck: obligations — 3 PASSED, 0 FAILED, 16 UNKNOWN" in out
    assert "land-precheck: green — 7 of 7" in out


def test_the_precheck_report_reds_a_failing_obligation_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, attr in _ATTR.items():
        code = 1 if name == "static" else 0
        monkeypatch.setattr(land_precheck, attr, lambda *a, c=code, **k: (c, "detail"))
    assert land_precheck.run_precheck("0" * 40, root=tmp_path, run=lambda *a, **k: _green()) == 1
    out = capsys.readouterr().out
    assert "land-precheck: obligation merge-audit · PASSED" in out
    assert (
        "land-precheck: obligation static-changed · FAILED · land-precheck:static exited 1" in out
    )
    assert "land-precheck: obligations red — blocking: static-changed (FAILED:" in out
    assert "doc-freshness" not in out, "a stage after the red one is not reported"


# --- the real tree: a defect a lander could actually meet ---------------------------------------


def test_an_e501_in_a_touched_file_reds_the_static_stage(scratch_pool: ScratchPool) -> None:
    with scratch_pool.case("e501") as (tree, base):
        probe = tree / "scripts" / "zz_precheck_probe.py"
        probe.write_text('"""probe."""\n\nLONG = "' + "a" * 120 + '"\n', encoding="utf-8")
        _commit(tree, "probe: a line past 100 columns")
        ran, took = _precheck(tree, base)
        assert ran.code == 1, _says(ran)
        line = _stage_line(ran, "static")
        assert "E501" in line and "zz_precheck_probe.py" in line
        assert "doc-freshness" not in str(ran.stdout), "the precheck ran past its own red"
        assert took < 60, f"the precheck spent {took:.1f} s on a one-line lint red"


def test_an_expired_doc_page_reds_the_freshness_stage(scratch_pool: ScratchPool) -> None:
    """The page's own `Partly expired (DATE)` notice is the source a date bump can fake cheaply.

    `EXPIRY_DAYS` is 14 and `behind()` counts from the day the evidence says the page stopped being
    true, not from `verified:` — so a fresh worktree's one-day-old commits can only ever make a page
    STALE (a printed pointer). A banner dated five weeks back is the real expiry, and it is a fact
    the gate fails on rather than a date.
    """
    with scratch_pool.case("fresh") as (tree, base):
        page = tree / "docs" / "data-model.md"
        banner = (
            "> **Partly expired (13 November 2026).** These sections describe the last shape.\n\n"
        )
        page.write_text(banner + page.read_text(encoding="utf-8"), encoding="utf-8")
        _commit(tree, "probe: a page whose own notice is past its window")
        ran, took = _precheck(tree, base)
        assert ran.code == 1, _says(ran)
        line = _stage_line(ran, "doc-freshness")
        assert "data-model.md: EXPIRED" in line and "past the 14-day window" in line
        assert "static-delta" not in str(ran.stdout), "the precheck ran past its own red"
        assert took < 60


def test_a_new_script_with_a_stale_expected_pin_reds_the_pins_stage(
    scratch_pool: ScratchPool,
) -> None:
    with scratch_pool.case("pin") as (tree, base):
        probe = tree / "scripts" / "zz_precheck_probe.py"
        probe.write_text('"""probe: one more top-level script than EXPECTED counts."""\n')
        _commit(tree, "probe: a script the derived pins have not counted")
        ran, _took = _precheck(tree, base)
        assert ran.code == 1, _says(ran)
        line = _stage_line(ran, "derived-pins")
        assert "stale pin(s) rewritten" in line and "test_script_cli_imports.py" in line
        # Load-independent: `stage_pins` runs `tree_pins` in-process (pins-only) and prints
        # rederive's own lines; the full `rederive.py` subprocess (150-280 s) is captured and
        # prints none of them. The stage's own seconds reached 62.6 s at load 43, so no wall bound.
        assert "rederive: reachable" in str(ran.stdout), _says(ran)


def test_a_failing_owning_test_reds_the_owning_tests_stage(scratch_pool: ScratchPool) -> None:
    with scratch_pool.case("owning") as (tree, base):
        # why: leaf probe selects one 4 s test instead of a 5-file 79 s set · r12-ci-time
        module = tree / "scripts" / "land_floor.py"
        module.write_text(module.read_text(encoding="utf-8").replace("landing", "land1ng", 1))
        owner = tree / "scripts" / "tests" / "test_land_floor.py"
        text = owner.read_text(encoding="utf-8").replace(
            "def test_", 'def test_probe_fails():\n    assert 1 == 2, "probe red"\n\n\ndef test_', 1
        )
        lines = text.splitlines()
        owner.write_text("\n".join(lines[:2] + lines[6:]) + "\n", encoding="utf-8")
        _commit(tree, "probe: a failing test in a file that owns a touched module")
        ran, took = _precheck(tree, base)
        assert ran.code == 1, _says(ran)
        line = _stage_line(ran, "owning-tests")
        assert "test_probe_fails" in line
        assert "derived-pins" not in str(ran.stdout)
        assert took < 90


def test_a_clean_tree_is_green_on_all_seven_stages(scratch_pool: ScratchPool) -> None:
    with scratch_pool.case("clean") as (tree, base):
        # why: leaf probe keeps clean_tree under the 300 s CI timeout · r12-ci-time
        module = tree / "scripts" / "land_floor.py"
        lines = module.read_text(encoding="utf-8").splitlines()
        module.write_text("\n".join(lines[:2] + lines[3:]) + "\n", encoding="utf-8")
        _commit(tree, "docs(pin): shrink one module by a docstring line")
        # Source mode defers integration pins; exact mode re-derives from the committed tree.
        if os.environ.get("DERIVED_GATE_MODE") != "source":
            _rederive(tree)
            _commit(tree, "chore(derived): re-derive the pins before the suite")
        ran, _took = _precheck(tree, base)
        assert ran.code == 0, _says(ran)
        assert "land-precheck: green — 7 of 7" in str(ran.stdout)
        for name in _ATTR:
            line = _stage_line(ran, name)
            assert line.split("·")[1].strip() == "exit 0"
            assert "skipped —" not in line, f"{name} is skipped on a clean tree: {line}"
        # Load-independent detail checks: the clean tree actually ran its owning tests and its
        # tree-derived pins (not a fallback, a budget kill, or the full rederive 150-280 s away).
        assert "test file(s) attributable, green" in _stage_line(ran, "owning-tests")
        pins_line = _stage_line(ran, "derived-pins")
        if os.environ.get("DERIVED_GATE_MODE") == "source":
            assert "derived-source: source derived checks green" in pins_line
        else:
            assert "pins match this tree (rederive --pins-only byte-identical)" in pins_line


def test_a_diff_that_selects_this_file_skips_it_inside_the_precheck(
    scratch_pool: ScratchPool,
) -> None:
    """The precheck's child owes `LAND_PRECHECK_DEPTH=1`: without it a scratch diff that selects
    `test_land_precheck.py` runs these worktree cases from inside one and burns the 240 s budget
    (measured 259.7 s, exit 1 on the lane's own landing diff)."""
    with scratch_pool.case("depth") as (tree, base):
        probe = tree / "scripts" / "tests" / "test_land_precheck.py"
        probe.write_text(
            probe.read_text(encoding="utf-8").replace("Red-first", "Red-f1rst", 1), encoding="utf-8"
        )
        _commit(tree, "probe: a test file the selector runs itself")
        ran, _took = _precheck(tree, base)
        assert ran.code == 0, _says(ran)
        line = _stage_line(ran, "owning-tests")
        assert line.split("·")[1].strip() == "exit 0", line
        assert "green (pytest (1 changed test file(s) run themselves) + declared (" in line, line
        seconds = _stage_seconds(ran, "owning-tests")
        assert seconds < STAGE_SECONDS, (
            f"the nested precheck tests ran inside the precheck: {seconds:.1f} s"
        )


def test_scratch_cases_share_one_synced_tree(
    scratch_pool: ScratchPool, monkeypatch: pytest.MonkeyPatch
) -> None:
    syncs: list[Path] = []
    original = _uv_sync

    def counting(tree: Path) -> None:
        syncs.append(tree)
        original(tree)

    monkeypatch.setattr(sys.modules[__name__], "_uv_sync", counting)
    with scratch_pool.case("share-a") as (first, base_a):
        probe = first / "scripts" / "zz_share_probe.py"
        probe.write_text('"""probe."""\n', encoding="utf-8")
        _commit(first, "probe: state on the shared tree")
        branch_a = _git(first, "rev-parse", "--abbrev-ref", "HEAD").strip()
    with scratch_pool.case("share-b") as (second, base_b):
        assert second == first
        assert base_b == base_a
        assert not (second / "scripts" / "zz_share_probe.py").exists()
        assert _git(second, "status", "--porcelain").strip() == ""
        assert _git(second, "rev-parse", "HEAD").strip() == base_a
        branch_b = _git(second, "rev-parse", "--abbrev-ref", "HEAD").strip()
    assert branch_a == f"lpm-scratch-share-a-{os.getpid()}"
    assert branch_b == f"lpm-scratch-share-b-{os.getpid()}"
    assert _git(REPO, "branch", "--list", branch_a).strip() == ""
    assert _git(REPO, "branch", "--list", branch_b).strip() == ""
    assert len(syncs) <= 1
    assert all(tree == first for tree in syncs)
