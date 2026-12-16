"""The portability claim as a test: the harness primitives on a project that is not this one.

`docs/harness/FRAMEWORK.md` §11 names the adapter — `harness/harness.toml`,
`harness/bin/env.py::configure(root)` and `harness/selftest.toml` — and this file runs it against
`harness/tests/fixtures/p8-toy/` (a project that shares nothing with the daily tea). The copy is
the boundary: `harness/core/` and `harness/bin/` top level, never `harness/bin/tdt_test_visibility/`
(the tea's test-visibility product) and never `harness/corpus/` (the tea's scenarios).

Every probe below was green on the toy with **zero edits to harness code**; a red here means the
second-project seam broke, not that the toy needs a change.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import ids, proc  # noqa: E402  # pyrefly: ignore[missing-import]

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "p8-toy"
#: What a second project copies: the primitives, and the adapters that read its own config.
COPIED = ("app.py", "check.py", "Makefile", "README.md", ".gitignore")
#: The one module of `bin/tdt_test_visibility/` that `harness/core` imports (`HOME_ENV`,`run_root`).
#: Copying the whole package would copy the tea's test-visibility product; this is the leak.
LEAKED_HOME = ("__init__.py", "home.py")


def _git(repo: Path, *args: str) -> str:
    ran = proc.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=repo, timeout=30
    )
    assert ran.ok, ran.stderr
    return str(ran.stdout).strip()


def _toy(tmp_path: Path, *, adapter: bool = True) -> Path:
    """The fixture wired to a copy of `harness/core` + `harness/bin` top level, committed."""
    toy = tmp_path / "toy"
    toy.mkdir()
    for name in COPIED:
        shutil.copy(FIXTURE / name, toy / name)
    ignore = shutil.ignore_patterns("__pycache__")
    shutil.copytree(ROOT / "harness" / "core", toy / "harness" / "core", ignore=ignore)
    (toy / "harness" / "bin").mkdir(parents=True)
    for module in sorted((ROOT / "harness" / "bin").glob("*.py")):
        shutil.copy(module, toy / "harness" / "bin" / module.name)
    visibility = toy / "harness" / "bin" / "tdt_test_visibility"
    visibility.mkdir()
    for name in LEAKED_HOME:
        shutil.copy(ROOT / "harness" / "bin" / "tdt_test_visibility" / name, visibility / name)
    shutil.copy(FIXTURE / "selftest.toml", toy / "harness" / "selftest.toml")
    if adapter:
        shutil.copy(FIXTURE / "harness.toml", toy / "harness" / "harness.toml")
    _git(toy, "init", "-q", "-b", "main")
    _git(toy, "add", "-A")
    _git(toy, "commit", "-q", "-m", "toy")
    return toy


def _harness(toy: Path, *args: str) -> proc.Ran:
    return proc.run([sys.executable, "harness/bin/harness.py", *args], cwd=toy, timeout=30)


def test_the_copy_boundary_leaves_the_teas_product_behind(tmp_path: Path) -> None:
    toy = _toy(tmp_path)
    copied = sorted(p.name for p in (toy / "harness" / "bin" / "tdt_test_visibility").iterdir())
    assert copied == sorted(LEAKED_HOME)
    assert not (toy / "harness" / "corpus").exists()
    assert (toy / "harness" / "core" / "proc.py").is_file()


def test_proc_run_returns_the_toys_own_exit_code_and_a_timeout_sentinel(tmp_path: Path) -> None:
    toy = _toy(tmp_path)
    ran = proc.run([sys.executable, "app.py"], cwd=toy, timeout=20)
    assert ran.code == 0, ran.stderr
    assert str(ran.stdout).strip() == "5"
    slow = proc.run([sys.executable, "-c", "import time; time.sleep(5)"], cwd=toy, timeout=0.4)
    assert slow.code == proc.TIMEOUT == 124


def test_ids_parse_splits_a_node_id_that_does_not_name_a_tea_test() -> None:
    node = ids.parse("test_app.py::test_add[3]")
    assert node.file == "test_app.py"
    assert node.name == "test_add[3]"


def test_env_configure_falls_back_when_the_project_has_no_harness_toml(tmp_path: Path) -> None:
    toy = _toy(tmp_path, adapter=False)
    probe = (
        "import sys; from pathlib import Path; sys.path.insert(0, 'harness/bin'); import env;"
        "env.configure(Path('.')); print(env.paths('corpus'));"
        "print(env.CFG['seam_warn']['enabled'])"
    )
    ran = proc.run([sys.executable, "-c", probe], cwd=toy, timeout=20)
    assert ran.code == 0, ran.stderr
    lines = str(ran.stdout).splitlines()
    assert lines == [str(toy.resolve() / "harness" / "corpus"), "False"]


def test_the_seam_gate_refuses_a_project_with_no_adapter(tmp_path: Path) -> None:
    toy = _toy(tmp_path, adapter=False)
    ran = _harness(toy, "check", "--base", "HEAD", "--fail-on-seam")
    assert ran.code == 2
    assert "[seam_warn]" in str(ran.stderr)


def test_the_seam_gate_runs_the_projects_own_check_from_its_adapter(tmp_path: Path) -> None:
    toy = _toy(tmp_path)
    app = toy / "app.py"
    app.write_text(app.read_text() + "\n# a seam edit\n", encoding="utf-8")
    ran = _harness(toy, "check", "--base", "HEAD", "--fail-on-seam")
    assert ran.code == 0, ran.stderr
    assert "seam gate passed" in str(ran.stdout)
    assert "app.py" in str(ran.stderr)


def test_selftest_is_all_green_on_the_toy_with_data_alone(tmp_path: Path) -> None:
    toy = _toy(tmp_path)
    ran = proc.run([sys.executable, "-m", "harness.core.selftest"], cwd=toy, timeout=90)
    assert ran.code == 0, str(ran.stdout) + str(ran.stderr)
    assert "all green" in str(ran.stdout)
    assert "1 instrument \u00b7 1 answer \u00b7 1 refuse \u00b7 1 invoked" in str(ran.stdout)
