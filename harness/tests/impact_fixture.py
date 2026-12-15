"""The real-repo fixture `test_visibility_impact*` builds: git, files, commits.

Split out when the module hit the 700-line ceiling, not for its own sake: one
responsibility per file, and the fixture is the thing the two impact test
modules share. Everything here writes **real** files into a real `git init`
repo and commits them, because the point of the impact graph is that it reads
a checkout, not a dict -- `git show`/`git rev-parse` on the fixture is how a
test proves the commit it reasoned about exists.

Load it beside the test module (``harness/tests`` is not on ``sys.path``)::

    sys.path.insert(0, str(HERE))
    from impact_fixture import _repo, _write
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timedelta
from itertools import count
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_result = _seedutil.insert_result
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

#: The test file's name desk token must NOT be the changed module's desk
#: ("comp"), or the filename-desk fallback would select it for the wrong
#: reason and the closure would not be what is being measured.
DEEP_TEST = "backend/tests/test_pipeline_deep.py"
DEEP_NODEID = f"{DEEP_TEST}::test_deep_chain"
CAP_TEST = "backend/tests/test_pipeline_cap.py"
CAP_NODEID = f"{CAP_TEST}::test_cap_chain"
#: The package `__init__` chain: test -> service -> `comp/__init__.py` -> changed c.
SERVICE = "backend/app/comp/service.py"
SERVICE_TEST = "backend/tests/test_package_reaches.py"
SERVICE_NODEID = f"{SERVICE_TEST}::test_via_package"
#: A test that imports a *module inside* the package, never the package.
SUB_TEST = "backend/tests/test_module_reaches.py"

FILLER_FILES = (
    "backend/tests/test_api_users.py",
    "backend/tests/test_plugins_blocks.py",
    "backend/tests/test_typing_faces.py",
    "backend/tests/test_issues_flow.py",
)
FILLERS = {f"{path}::test_placeholder": path for path in FILLER_FILES}


def _git(root: Path, *args: str) -> str:
    import subprocess

    proc = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, timeout=30, check=True
    )
    return proc.stdout.strip()


def _commit(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _module(name: str) -> str:
    """A python module body with 60 numbered lines (room for a changed range)."""
    return "".join(f"{name}_{n} = {n}\n" for n in range(1, 61))


def _repo(tmp_path: Path) -> tuple[Path, str]:
    """Mini repo whose base commit already holds the import chain.

    ``test_pipeline_deep.py`` -> ``app.comp.deep.a`` -> ``app.comp.deep.b``
    -> ``app.comp.deep.c``; the head commit changes ``c`` only.
    """
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "impact@" + "test.invalid")
    _git(root, "config", "user.name", "Impact Test")
    _write(root, "backend/app/comp/deep/__init__.py", "")
    _write(root, "backend/app/comp/deep/c.py", _module("c"))
    # Nobody imports this: the decoupling answer a lane needs before a deletion.
    _write(root, "backend/app/comp/lonely.py", _module("lonely"))
    _write(root, "backend/app/comp/deep/b.py", "from app.comp.deep.c import c_1\n")
    _write(root, "backend/app/comp/deep/a.py", "from app.comp.deep.b import c_1\n")
    _write(
        root,
        DEEP_TEST,
        "from app.comp.deep.a import c_1\n\n\ndef test_deep_chain():\n    assert c_1 == 1\n",
    )
    _write(root, "docs/decisions.md", "# Decisions\n\nline one\n")
    _write(
        root,
        "harness/harness.toml",
        # A checkout declares where its own python lives (`[visibility]`); the graph library
        # holds no product directory in a constant, so a fixture repo has to say, exactly as
        # this repository does in `harness/harness.toml`.
        '[visibility]\npath_roots = ["backend/", "harness/", ""]\n'
        'scan_roots = ["backend", "harness"]\n\n[seam_checks]\n',
    )
    for rel in FILLERS.values():
        _write(root, rel, "def placeholder():\n    pass\n")
    return root, _commit(root, "base")


def _rewrite_c(root: Path, lines: int = 5) -> None:
    path = root / "backend/app/comp/deep/c.py"
    lines_text = path.read_text(encoding="utf-8").splitlines()
    for n in range(lines):
        lines_text[n] = f"changed_{n} = {n}"
    path.write_text("\n".join(lines_text) + "\n", encoding="utf-8")


def _add_package_reexport(root: Path) -> None:
    """A re-exporting package ``__init__``, and a service that imports the package.

    Real files in a real commit, like the deep chain: the point of the fixture
    is the shape every package in this repository has (``from app.comp import
    x`` names the *directory*, never a file called ``__init__``).
    """
    _write(root, "backend/app/comp/__init__.py", "from app.comp.deep.c import c_1\n")
    _write(root, SERVICE, "from app.comp import c_1\n")
    _write(
        root,
        SERVICE_TEST,
        "from app.comp.service import c_1\n\n\ndef test_via_package():\n    assert c_1 == 1\n",
    )


def _add_submodule_only(root: Path) -> None:
    """A module imported by its *own* name under a package, plus a subpackage.

    The shape every first-party package in this repository has and no fixture
    had: ``from app.comp.sub import sub_1`` and ``from app.comp.deep.c import
    c_1`` name a module, never ``app.comp`` -- yet python executes
    ``app/comp/__init__.py`` before either, so the package has a consumer
    while its own name is written nowhere in the tree.
    """
    _write(root, "backend/app/comp/__init__.py", "")
    _write(root, "backend/app/comp/sub.py", _module("sub"))
    _write(
        root,
        SUB_TEST,
        "from app.comp.sub import sub_1\n\n\ndef test_via_submodule():\n    assert sub_1 == 1\n",
    )


#: How many scripts this module has loaded, so each one gets its own name.
_LOADED = count()


def _load_script(path: Path, name: str = "impact_script") -> Any:
    """A script loaded from ``path`` as its own module, registered while it runs.

    ``module_from_spec`` + ``exec_module`` is not a load on its own: the real
    import machinery also puts the module in ``sys.modules`` first, and a
    ``@dataclass`` resolves its field annotations through
    ``sys.modules[cls.__module__]`` as the class is created -- unregistered, it
    raises ``AttributeError: 'NoneType' object has no attribute '__dict__'``.
    The per-load suffix keeps a second load from making the first module's
    classes resolve against the second module.
    """
    spec = importlib.util.spec_from_file_location(f"{name}_{next(_LOADED)}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _impact_module() -> Any:
    """``scripts/impact.py`` loaded as its own module (it is a script, not a package)."""
    return _load_script(ROOT / "scripts" / "impact.py")


def _head(root: Path, mutate: Any) -> str:
    mutate(root)
    return _commit(root, "head")


def _seed_history(conn: Any) -> None:
    """Other desks only: the cold-start fallback must not select the deep test."""
    started = datetime(2026, 1, 1)
    for index, (nodeid, file) in enumerate(sorted(FILLERS.items())):
        run_id = f"hist-{index:02d}"
        insert_run(
            conn,
            run_id=run_id,
            started_at=started + timedelta(days=index + 1),
            finished_at=started + timedelta(days=index + 1),
            stage="verify",
            exit_code=0,
            verdict="green",
            passed=1,
            failed=0,
            skipped=0,
            xfail=0,
            host="test-host",
        )
        insert_result(
            conn,
            run_id=run_id,
            nodeid=nodeid,
            file=file,
            line=1,
            outcome="passed",
            reason_code=None,
            signature=None,
            setup_ms=1,
            call_ms=1,
            teardown_ms=1,
            total_ms=3,
            attempt=1,
            skip_reason=None,
        )
