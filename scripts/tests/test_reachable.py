"""`scripts/reachable_pins.json` is the ratchet, and a scratch tree proves which way it turns.

Three things this file guards, and the third is the one the lane exists for:

1. **the counts and the set hold** on this tree: live, manual and orphan match the pins exactly, so
   a count that grows is red in words and a row that heals is red too (it must be deleted);
2. **every `manual` row carries a reason and a date**, and a date in the past is red -- "a person
   runs this" is a decision with an expiry, not with a memory;
3. **a module may not be born manual or orphan.** A scratch tree is handed a module nothing names
   and the guard reds *with its path*; the same module, once a make recipe runs it, comes back
   `live`. Proving it on the real tree would mean committing a dead module, so the tree is built
   here -- and the second half of the proof is that this is the only way the answer can change.

The states themselves are `scripts/reachable.py`'s; the graph is `scripts/reachable_graph.py`'s.
Nothing here re-derives an edge: a guard that reimplements the code it guards cannot see that code
break. What it does own is the *direction*: false liveness is the expensive mistake, so the tests
below also pin that a docstring, a comment and a bare `Path("...")` stay out of the graph.
"""

from __future__ import annotations

import ast
import json
import os
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO))

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import reachable  # noqa: E402  # pyrefly: ignore[missing-import]
import reachable_edges  # noqa: E402  # pyrefly: ignore[missing-import]
import reachable_graph  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def _tree(root: Path, modules: dict[str, str], recipes: str = "", pins: dict | None = None) -> Path:
    """A scratch checkout: `harness.toml` for the roots, a Makefile, and the modules asked for."""
    (root / "harness").mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["harness/", "scripts/", ""]\n'
    )
    for rel, text in modules.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (root / "Makefile").write_text(recipes)
    if pins is not None:
        (root / "scripts").mkdir(parents=True, exist_ok=True)
        (root / "scripts" / "reachable_pins.json").write_text(json.dumps(pins))
    return root


def _pins(live: int, manual: int, orphan: int, one_shot: int = 0, **tables: dict) -> dict:
    return {
        "pinned": {"live": live, "manual": manual, "one-shot": one_shot, "orphan": orphan},
        **tables,
    }


def test_this_tree_is_as_pinned() -> None:
    """The real tree: no problem line at all. The gate `verify-static` runs, re-stated as a test."""
    if not derive_gate.integration_mode():
        assert derive_gate.reachable_problems(REPO) == []
        return
    verdicts, live = reachable.judged()
    assert reachable.check_lines(verdicts, reachable.pins_of(), live) == []


def test_every_state_is_counted_and_named() -> None:
    """Four counts that sum to the universe, and one line per non-live module in the page."""
    verdicts, live = reachable.judged()
    table = reachable.counts(verdicts)
    assert sum(table.values()) == len(reachable_graph.modules())
    if not derive_gate.integration_mode():
        assert derive_gate.reachable_problems(REPO) == []
        return
    page = reachable.report_lines(verdicts, reachable.pins_of(), live)
    assert page[0].startswith(f"live {table[reachable.LIVE]}")
    named = ("manual ", "one-shot ", "orphan ")
    non_live = table[reachable.MANUAL] + table[reachable.ONE_SHOT] + table[reachable.ORPHAN]
    assert non_live == len([line for line in page if line.startswith(named)])
    assert len(page) - 1 == non_live


def test_a_module_nothing_names_is_born_dead(tmp_path: Path) -> None:
    """The planted case, first half: a new module no target runs reds, naming its path."""
    root = _tree(
        tmp_path,
        {
            "scripts/live_one.py": "",
            "scripts/born_dead.py": "VALUE = 1\n",
        },
        recipes="gate:\n\tuv run python scripts/live_one.py\n",
        pins=_pins(live=1, manual=0, orphan=0),
    )
    verdicts, live = reachable.judged(root, entry_targets=("gate",))
    problems = reachable.check_lines(verdicts, reachable.pins_of(root), live)
    assert any("scripts/born_dead.py" in line for line in problems), problems
    assert any("born" in line for line in problems), problems


def test_a_module_a_target_runs_is_live(tmp_path: Path) -> None:
    """The planted case, second half: once a gate's recipe runs it, the module is `live` and green.

    The pin is raised by one in the same edit -- that is what a decision looks like on the real
    tree, and the point of the pair is that the *module* changed nothing about itself.
    """
    root = _tree(
        tmp_path,
        {
            "scripts/live_one.py": "",
            "scripts/born_dead.py": "VALUE = 1\n",
        },
        recipes=(
            "gate:\n\tuv run python scripts/live_one.py\n\tuv run python scripts/born_dead.py\n"
        ),
        pins=_pins(live=2, manual=0, orphan=0),
    )
    verdicts, live = reachable.judged(root, entry_targets=("gate",))
    assert reachable.check_lines(verdicts, reachable.pins_of(root), live) == []
    assert {v.module: v.state for v in verdicts}["scripts/born_dead.py"] == reachable.LIVE


def test_prose_is_not_an_invocation(tmp_path: Path) -> None:
    """The direction that costs: no docstring, comment or `Path("...")` may bless a module."""
    root = _tree(
        tmp_path,
        {
            "scripts/live_one.py": (
                '"""Runs next to scripts/quiet.py, which is named here and nowhere else."""\n'
                "# scripts/quiet.py is the module this comment is about\n"
                "from pathlib import Path\n"
                'PATH = Path("scripts/quiet.py")\n'
                'MESSAGE = "the fix is scripts/quiet.py"\n'
            ),
            "scripts/quiet.py": "",
        },
        recipes="gate:\n\tuv run python scripts/live_one.py\n",
        pins=_pins(live=1, manual=0, orphan=1, orphan_rows={}),
    )
    verdicts, _ = reachable.judged(root)
    states = {v.module: v.state for v in verdicts}
    assert states["scripts/quiet.py"] == reachable.ORPHAN


def test_a_command_line_is_an_invocation(tmp_path: Path) -> None:
    """The other half: a launcher's argument list is an edge, so a subprocess run is not a death."""
    root = _tree(
        tmp_path,
        {
            "scripts/live_one.py": (
                "import subprocess\n"
                "def go():\n"
                '    return subprocess.run(["uv", "run", "python", "scripts/quiet.py"])\n'
            ),
            "scripts/quiet.py": "",
        },
        recipes="gate:\n\tuv run python scripts/live_one.py\n",
        pins=_pins(live=2, manual=0, orphan=0),
    )
    verdicts, _ = reachable.judged(root, entry_targets=("gate",))
    assert {v.module: v.state for v in verdicts}["scripts/quiet.py"] == reachable.LIVE


def test_a_manual_row_needs_a_date_and_lapses(tmp_path: Path) -> None:
    """A manual row without an expiry is red, and so is one whose date has passed."""
    root = _tree(
        tmp_path,
        {"scripts/kept.py": ""},
        recipes="inspect:\n\tuv run python scripts/kept.py\n",
        pins={
            "pinned": {"live": 0, "manual": 1, "orphan": 0},
            "manual": {"scripts/kept.py": {"why": "a person runs `make inspect`"}},
        },
    )
    verdicts, live = reachable.judged(root)
    problems = reachable.check_lines(verdicts, reachable.pins_of(root), live)
    assert any("no expiry" in line for line in problems), problems

    pins = reachable.pins_of(root)
    pins["manual"]["scripts/kept.py"]["expires"] = "2026-12-14"
    problems = reachable.check_lines(verdicts, pins, live)
    assert any("expiry 2026-12-14 has passed" in line for line in problems), problems


def test_a_declared_row_must_hang_from_a_live_module() -> None:
    """A dynamic-entry row blesses a module, so the loader it names must be reached by a gate."""
    pins = reachable.pins_of()
    pins = {
        **pins,
        "declared": {
            **pins["declared"],
            "scripts/quiet.py": {
                "reason": "loaded by importlib",
                "via": "scripts/nothing_runs_this.py",
            },
        },
    }
    verdicts, live = reachable.judged()
    problems = reachable.check_lines(verdicts, pins, live)
    assert any("scripts/nothing_runs_this.py" in line for line in problems), problems


@pytest.mark.parametrize("state", ["manual", "orphan"])
def test_a_row_for_a_module_that_healed_is_red(state: str) -> None:
    """The ratchet turns both ways: a row that no longer holds is a stale pin, not a silence."""
    verdicts, live = reachable.judged()
    pins = reachable.pins_of()
    healed = "scripts/nothing_is_here.py"
    pins = {**pins, state: {**pins[state], healed: {"why": "planted", "expires": "2027-01-01"}}}
    problems = reachable.check_lines(verdicts, pins, live)
    assert any(healed in line and "does not hold" in line for line in problems), problems


def test_the_pins_name_every_non_live_module() -> None:
    """A row for every module a gate cannot reach, and none for one it can: no blanket catch-all."""
    verdicts, _ = reachable.judged()
    pins = reachable.pins_of()
    non_live = {v.module for v in verdicts if v.state != reachable.LIVE}
    pinned = (
        set(pins[reachable.MANUAL]) | set(pins[reachable.ONE_SHOT]) | set(pins[reachable.ORPHAN])
    )
    assert non_live == pinned
    assert not non_live & set(pins["declared"])


def test_a_launcher_is_followed_by_origin_not_by_name(tmp_path: Path) -> None:
    """`from harness.core.proc import run as proc_run` is a launcher under any name, the alias read.

    `scripts/tests/test_tests_cmd.py` runs `scripts/pytest_counts.py` through exactly that alias,
    and a hardcoded name list put a live module in the deletion queue -- with a reason (`a command
    string is not a command`) that the tree then refuted.
    """
    root = _tree(
        tmp_path,
        {
            "harness/core/proc.py": "def run(argv):\n    return argv\n",
            "scripts/live_one.py": (
                "from harness.core.proc import run as proc_run\n"
                "def go():\n"
                '    return proc_run(["uv", "run", "python", "scripts/quiet.py"])\n'
            ),
            "scripts/quiet.py": "",
        },
        recipes="gate:\n\tuv run python scripts/live_one.py\n",
        pins=_pins(live=2, manual=0, orphan=0),
    )
    verdicts, _ = reachable.judged(root, entry_targets=("gate",))
    assert {v.module: v.state for v in verdicts}["scripts/quiet.py"] == reachable.LIVE


def test_every_callable_proc_py_exports_is_a_launcher_by_construction(tmp_path: Path) -> None:
    """The launcher list is *read* from `harness/core/proc.py`, so a second entry point is an edge
    the day it lands rather than a literal somebody has to remember to add.

    Two halves: the set this tool holds equals the module's public callables (parsed, never
    imported -- the tool does not execute what it scans), and each one, imported under an alias this
    test invents, is an argv edge. The frozen `{"run"}` this replaces was a comment that happened to
    be true: the review found it with `proc_run` in `tests_cmd.py`'s argv the whole time.
    """
    source = (REPO / "harness" / "core" / "proc.py").read_text(encoding="utf-8")
    exported = {
        node.name
        for node in ast.parse(source).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not node.name.startswith("_")
    }
    assert exported, "harness/core/proc.py defines no public callable the scan could read"
    assert set(reachable_edges.LAUNCHER_ORIGINS["harness.core.proc"]) == exported
    for name in sorted(exported):
        root = _tree(
            tmp_path / name,
            {
                "scripts/live_one.py": (
                    f"from harness.core.proc import {name} as whatever\n"
                    "def go():\n"
                    '    return whatever(["uv", "run", "python", "scripts/quiet.py"])\n'
                ),
                "scripts/quiet.py": "",
            },
            recipes="gate:\n\tuv run python scripts/live_one.py\n",
            pins=_pins(live=2, manual=0, orphan=0),
        )
        verdicts, _ = reachable.judged(root, entry_targets=("gate",))
        states = {v.module: v.state for v in verdicts}
        assert states["scripts/quiet.py"] == reachable.LIVE, name


def test_a_launcher_through_the_full_dotted_path_is_an_edge(tmp_path: Path) -> None:
    """`import harness.core.proc`, then `harness.core.proc.run([...])`: the attribute form."""
    root = _tree(
        tmp_path,
        {
            "harness/core/proc.py": "def run(argv):\n    return argv\n",
            "scripts/live_one.py": (
                "import harness.core.proc\n"
                "def go():\n"
                '    return harness.core.proc.run(["uv", "run", "python", "scripts/quiet.py"])\n'
            ),
            "scripts/quiet.py": "",
        },
        recipes="gate:\n\tuv run python scripts/live_one.py\n",
        pins=_pins(live=2, manual=0, orphan=0),
    )
    verdicts, _ = reachable.judged(root, entry_targets=("gate",))
    assert {v.module: v.state for v in verdicts}["scripts/quiet.py"] == reachable.LIVE


def test_a_module_level_path_constant_a_launcher_passes_is_an_edge(tmp_path: Path) -> None:
    """`SCRIPT = REPO / "scripts" / "x.py"`, then `subprocess.run([..., str(SCRIPT)])`: an edge.

    That is `harness/tests/test_seam_impact.py` verbatim, and it is the same class as a path built
    inside a call -- so the constant is read, and a constant no launcher passes is still not one.
    """
    root = _tree(
        tmp_path,
        {
            "scripts/live_one.py": (
                "import subprocess\nfrom pathlib import Path\nREPO = Path(__file__).parents[1]\n"
                'SCRIPT = REPO / "scripts" / "quiet.py"\n'
                'def go():\n    return subprocess.run(["uv", "run", "python", str(SCRIPT)])\n'
            ),
            "scripts/quiet.py": "",
        },
        recipes="gate:\n\tuv run python scripts/live_one.py\n",
        pins=_pins(live=2, manual=0, orphan=0),
    )
    verdicts, _ = reachable.judged(root, entry_targets=("gate",))
    assert {v.module: v.state for v in verdicts}["scripts/quiet.py"] == reachable.LIVE


def test_a_doc_command_is_one_shot_and_still_needs_a_date(tmp_path: Path) -> None:
    """A document telling a human to run a module is a state of its own, dated like a manual row.

    `backend/app/core/models/README.md` tells a human to fetch 1.4 GB of models with
    `scripts/fetch_models.py`. No gate can own that, and "nothing names it" was not true either:
    the row is pinned, carries a reason, and lapses.
    """
    root = _tree(
        tmp_path,
        {"scripts/quiet.py": "", "README.md": "fetch once: `uv run python scripts/quiet.py`\n"},
        recipes="",
        pins=_pins(live=0, manual=0, orphan=1),
    )
    verdicts, live = reachable.judged(root, entry_targets=())
    states = {v.module: v.state for v in verdicts}
    assert states["scripts/quiet.py"] == reachable.ONE_SHOT
    problems = reachable.check_lines(verdicts, reachable.pins_of(root), live)
    assert any("scripts/quiet.py is one-shot" in line for line in problems), problems
    dated = {
        "pinned": {"live": 0, "manual": 0, "one-shot": 1, "orphan": 0},
        "one-shot": {"scripts/quiet.py": {"why": "docs say so", "expires": "2026-12-14"}},
        "declared": {},
    }
    problems = reachable.check_lines(verdicts, dated, live)
    assert any("expiry 2026-12-14 has passed" in line for line in problems), problems


def test_a_doc_that_only_discusses_a_module_is_not_a_command(tmp_path: Path) -> None:
    """The other side of that line: prose about a file is not a doc telling anyone to run it."""
    root = _tree(
        tmp_path,
        {
            "scripts/quiet.py": "",
            "NOTES.md": "`scripts/quiet.py` emitted the table that is committed in the repo.\n",
        },
        recipes="",
        pins=_pins(live=0, manual=0, orphan=1),
    )
    verdicts, _ = reachable.judged(root, entry_targets=())
    assert {v.module: v.state for v in verdicts}["scripts/quiet.py"] == reachable.ORPHAN


def test_the_expiries_are_dated_ahead() -> None:
    """No manual row may be late on the tree that lands this: the count that lapses is 0."""
    assert reachable._expiry_problems(reachable.pins_of()) == []


def test_expiring_soon_names_the_seven_day_boundary() -> None:
    """The review warning is the inclusive seven-day window, with no ambient clock."""
    pins = {"manual": {"scripts/kept.py": {"why": "planted", "expires": "2027-01-05"}}}
    assert reachable.expiring_soon(pins, today=date(2026, 12, 28)) == []
    assert reachable.expiring_soon(pins, today=date(2026, 12, 29)) == [
        "scripts/kept.py expires in 7 day(s), on 2027-01-05"
    ]
    assert reachable.expiring_soon(pins, today=date(2027, 1, 5)) == [
        "scripts/kept.py expires in 0 day(s), on 2027-01-05"
    ]
    assert reachable.expiring_soon(pins, today=date(2027, 1, 6)) == []


def test_expiry_lapses_on_its_utc_day_and_ignores_host_timezone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The gate turns over on the UTC day and does not read the host's local date."""
    pins = {"manual": {"scripts/kept.py": {"why": "planted", "expires": "2027-01-05"}}}
    assert reachable._expiry_problems(pins, today=date(2027, 1, 4)) == []
    lapsed = reachable._expiry_problems(pins, today=date(2027, 1, 5))
    assert any("expiry 2027-01-05 has passed" in line for line in lapsed), lapsed

    class UtcClock:
        @staticmethod
        def now(tz: object) -> datetime:
            assert tz is UTC
            return datetime(2026, 12, 29, 0, 30, tzinfo=UTC)

    monkeypatch.setattr(reachable, "datetime", UtcClock)
    assert reachable.expiring_soon(pins) == ["scripts/kept.py expires in 7 day(s), on 2027-01-05"]
    assert reachable._expiry_problems(pins) == []


def _cache_tree(root: Path, live_one: str) -> Path:
    (root / "harness").mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["harness/", "scripts/", ""]\n'
    )
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "scripts" / "live_one.py").write_text(live_one)
    (root / "scripts" / "quiet.py").write_text("")
    (root / "Makefile").write_text("gate:\n\tuv run python scripts/live_one.py\n")
    return root


def _cache_states(root: Path) -> dict[str, str]:
    verdicts, _live = reachable.judged(root, entry_targets=("gate",))
    return {v.module: v.state for v in verdicts}


def test_pass_cache_same_size_mtime_restored_edit_invalidates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A same-size content edit with mtime put back still reruns: no stale orphan or live state."""
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setenv("TDT_PASS_CACHE_DIR", str(cache))
    root = _cache_tree(tmp_path / "repo", "import json   \n")
    target = root / "scripts" / "live_one.py"
    before = target.stat()
    assert _cache_states(root)["scripts/quiet.py"] == reachable.ORPHAN
    assert len(list(cache.glob("judged-*.json"))) == 1
    target.write_text("import quiet  \n")
    os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
    after = target.stat()
    assert after.st_size == before.st_size
    assert after.st_mtime_ns == before.st_mtime_ns
    assert _cache_states(root)["scripts/quiet.py"] == reachable.LIVE
    assert not list(cache.glob("*.tmp"))


def test_pass_cache_distinct_roots_and_same_size_content_do_not_collide(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Identical rel/size/mtime in two roots gets distinct keys; different content reruns."""
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setenv("TDT_PASS_CACHE_DIR", str(cache))
    first = _cache_tree(tmp_path / "first", "import json   \n")
    second = _cache_tree(tmp_path / "second", "import json   \n")
    stamp = (first / "scripts" / "live_one.py").stat()
    os.utime(second / "scripts" / "live_one.py", ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert _cache_states(first)["scripts/quiet.py"] == reachable.ORPHAN
    assert _cache_states(second)["scripts/quiet.py"] == reachable.ORPHAN
    assert len(list(cache.glob("judged-*.json"))) == 2
    edited = second / "scripts" / "live_one.py"
    edited.write_text("import quiet  \n")
    os.utime(edited, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert edited.stat().st_size == (first / "scripts" / "live_one.py").stat().st_size
    assert _cache_states(second)["scripts/quiet.py"] == reachable.LIVE
    assert _cache_states(first)["scripts/quiet.py"] == reachable.ORPHAN


def test_pass_cache_directory_is_removed_at_scope_exit() -> None:
    """A pass scope leaves no cache directory or environment variable behind when it ends."""
    env = {k: v for k, v in os.environ.items() if k != "TDT_PASS_CACHE_DIR"}
    code = (
        "import os, sys; sys.path.insert(0, 'scripts'); import reachable\n"
        "with reachable.pass_cache():\n"
        "    d = os.environ['TDT_PASS_CACHE_DIR']\n"
        "    print(d, os.path.isdir(d), sep='|')\n"
        "print(os.environ.get('TDT_PASS_CACHE_DIR') is None)\n"
    )
    run = proc.run([sys.executable, "-c", code], cwd=REPO, env=env, timeout=30)
    assert run.code == 0, run.stderr
    lines = run.stdout.strip().splitlines()
    directory, present = lines[0].split("|")
    assert present == "True"
    assert lines[-1] == "True"
    assert Path(directory).name.startswith("tdt-rederive-pass-")
    assert not Path(directory).exists()


def test_a_rederive_step_restores_pass_cache_env_for_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rederive step run in-process must not leak TDT_PASS_CACHE_DIR into Settings."""
    monkeypatch.delenv("TDT_PASS_CACHE_DIR", raising=False)
    backend = REPO / "backend"
    if str(backend) not in sys.path:
        sys.path.append(str(backend))
    from harness.core.rederive_step import step  # pyrefly: ignore[missing-import]

    from app.config import Settings

    script = tmp_path / "scripts" / "green.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text("raise SystemExit(0)\n", encoding="utf-8")
    assert step(tmp_path, lambda *_: None, "x", "scripts/green.py", ("p",)) == 0
    assert "TDT_PASS_CACHE_DIR" not in os.environ
    assert (
        Settings(
            telemetry_dir="",
            database_url="postgresql://user:pass@dead.invalid/db",
            database_direct_url="postgresql://user:pass@dead.invalid/db",
            secrets_key="k" * 32,
        ).environment
        == "development"
    )
