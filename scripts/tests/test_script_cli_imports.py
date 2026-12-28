"""Every top-level `scripts/*.py` imports in a child with no `PYTHONPATH` — no import-time death.

A sweep on 16 Dec of every `scripts/*.py` module body in a child with `PYTHONPATH` stripped found
seven that died at import, all for the same reason: a `from harness…` or sibling-script import
ran before `ROOT` was on `sys.path`. Four were named in the brief (`brief_check`, `flake_report`,
`parameter_inputs_pages`, `unclaimed` — `No module named 'harness'`); three more only surfaced
because the sweep covered every module, not the named list: `engine_ab_index`,
`engine_ab_page` (`No module named 'plan_diff'`, in `scripts/edition_reel`) and `tip_inputs`
(`No module named 'tools.test_visibility'`, in `harness/bin`). Two looked green by accident:
`verdict` because importing `verdict_base` reached `lanes_ledger.py`'s `sys.path.insert` before
`verdict` reached `harness`, and `verdict_lake` because `verify_tally` did the same — agreement
by coincidence, not a guarantee; both now insert `ROOT` themselves.

So the class is one child per script with `PYTHONPATH` removed: the same `sys.path[0]` as
`python scripts/<name>.py`, no repo root inherited from pytest. **Every** top-level module counts:
`flake_report`, `parameter_inputs_pages` and `unclaimed` are imported helpers that fail like
commands.

The probe runs each module body with `__name__` not `__main__` rather than passing `--help`. That
is not a shortcut: a script with a `__main__` guard or `argparse` may still parse `sys.argv` by
hand, and `--help` in those would run real work (measured: `fetch_core_models.py` reads `--help`
as "download the models"; `gen_page_roles.py` rewrites its two generated files). Running the
module body executes the same top-level imports in the same child with no side effects.

The predicate is the child's exit code, not an exception's name: a module-level `RuntimeError` or
`SystemExit(1)` is an import-time death too, as is a killed child (`proc.TIMEOUT` 124, no streams).
`EXPECTED` pins the population: a new script reds the count until a lane confirms it is covered.
"""

from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: Every top-level script module except the package marker. Pin so a new one cannot go unchecked.
#: 168: 172 at `lane/followups-3` minus the five engine A/B modules moved to `scripts/probes/`
#: plus `scripts/check_sizes_paths.py` (169 since `lane/test-taxonomy-subset` added
#: `scripts/test_redundancy.py`; 168: `lane/config-explain`'s `config_explain.py`; 167:
#: `lane/followups-2`'s `check_sizes_guard.py`; 166: `lane/pin-collapse`'s `rederive.py`).
EXPECTED = 216
_MAX_WORKERS = min(8, os.cpu_count() or 1)

#: Run the module body (not `__main__`) in a fresh child whose `sys.path[0]` is its own directory.
_PROBE = (
    "import runpy, sys; "
    "sys.path[:] = [p for p in sys.path if p not in ('', '.')]; "
    "sys.path.insert(0, sys.argv[1]); "
    "runpy.run_path(sys.argv[2], run_name='__import_probe__')"
)


def _env() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}


def _scripts() -> list[Path]:
    return sorted(p for p in SCRIPTS.glob("*.py") if p.name != "__init__.py")


def _probe(script: Path, env: dict[str, str], *, timeout: float = 30.0) -> str | None:
    """Why one script failed in its child, or None only when it exited 0."""
    ran = proc.run(
        [sys.executable, "-c", _PROBE, str(script.parent), str(script)],
        cwd=REPO,
        env=env,
        timeout=timeout,
    )
    if ran.timed_out:
        return f"{script.name}: timed out after {timeout:g}s (exit {proc.TIMEOUT})"
    if ran.code != 0:
        lines = [line for line in str(ran.stderr).splitlines() if line.strip()]
        detail = lines[-1] if lines else f"exit {ran.code}, no stderr"
        return f"{script.name}: {detail}"
    return None


def test_every_scripts_module_imports_in_a_child_with_no_pythonpath() -> None:
    scripts = _scripts()
    if os.environ.get("DERIVED_GATE_MODE") != "source":
        assert len(scripts) == EXPECTED, (
            f"scripts/*.py population changed ({len(scripts)} != {EXPECTED}); add or remove the "
            "script and update EXPECTED once it is covered here"
        )
    env = _env()
    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as pool:
        failed = [why for why in pool.map(lambda script: _probe(script, env), scripts) if why]
    assert not failed, "these scripts fail in a child with PYTHONPATH stripped:\n" + "\n".join(
        failed
    )


def test_the_probe_refuses_a_module_level_crash(tmp_path: Path) -> None:
    crash = tmp_path / "zz_crash.py"
    crash.write_text("raise RuntimeError('planted crash at import time')\n")
    why = _probe(crash, _env())
    assert why is not None, "a module-level RuntimeError must red the guard, not pass"
    assert "RuntimeError: planted crash at import time" in why


def test_the_probe_names_a_timeout_as_a_failure(tmp_path: Path) -> None:
    hang = tmp_path / "zz_hang.py"
    hang.write_text("import time\ntime.sleep(5)\n")
    why = _probe(hang, _env(), timeout=0.5)
    assert why is not None, "a killed child has empty streams; it must still fail"
    assert "timed out" in why and str(proc.TIMEOUT) in why
