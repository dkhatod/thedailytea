"""The impact graph read as a closure, and the two numbers beside a selection.

The import channel used to select only test files whose own AST imports name a
changed module (one hop). A test importing ``A`` where ``A`` imports the
changed ``C`` was invisible, and that is a false skip: the shape that made the
receipt necessary (19 failures surfaced weeks later in CI). These tests pin

* the reverse closure ``C <- B <- A`` with the depth printed per candidate
  (``import:app.comp.deep.c (depth 3)``), and the cap that stops a deep chain
  from selecting everything;
* the graph's own build beside a selection (``graph: n source file(s) with
  edges of m recordable``), because a 1.4 % graph must not read as a verdict;
* the escape line, and that it says ``NOT REPORTED`` instead of ``0 %`` when
  no selection has been scored by a later run.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import (  # noqa: E402
    impact_numbers,
    selector,
    selector_closure,
    selector_imports,
)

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
    _write(root, "harness/harness.toml", "[seam_checks]\n")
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


def _impact_module() -> Any:
    """``scripts/impact.py`` loaded as its own module (it is a script, not a package)."""
    script = importlib.util.spec_from_file_location("impact_script", ROOT / "scripts" / "impact.py")
    assert script is not None and script.loader is not None
    module = importlib.util.module_from_spec(script)
    script.loader.exec_module(module)
    return module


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


# --- the closure: three levels, red before the change -----------------------


def test_three_level_import_selects_test_at_depth_three(tmp_path: Path) -> None:
    """test -> a -> b -> changed c: one hop selects nothing, the closure picks
    the test up at depth 3 and says so."""
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)

    sel = selector.select_tests(conn, base, head_sha=head, root=root)

    assert sel.mode == "fallback"  # cold-start lake: no coverage to lean on
    assert DEEP_NODEID in sel.selected, sel.selected
    assert "import:app.comp.deep.c (depth 3)" in sel.selected[DEEP_NODEID]
    assert sel.stats["import_closure_depth"] == 3
    assert sel.stats["import_closure_cap_hit"] == []


def test_depth_cap_stops_a_deep_chain_and_says_so(tmp_path: Path) -> None:
    """A five-level chain exceeds the cap (4): the test is NOT selected, and
    the cap is reported rather than the answer being "everything"."""
    root, base = _repo(tmp_path)

    def add_chain(r: Path) -> None:
        # test_cap_chain -> d -> e2 -> e3 -> e4 -> changed c  (depth 5)
        _write(r, "backend/app/comp/deep/e4.py", "from app.comp.deep.c import c_1\n")
        _write(r, "backend/app/comp/deep/e3.py", "from app.comp.deep.e4 import c_1\n")
        _write(r, "backend/app/comp/deep/e2.py", "from app.comp.deep.e3 import c_1\n")
        _write(r, "backend/app/comp/deep/d.py", "from app.comp.deep.e2 import c_1\n")
        _write(
            r,
            CAP_TEST,
            "from app.comp.deep.d import c_1\n\n\ndef test_cap_chain():\n    assert c_1\n",
        )

    add_chain(root)
    base = _commit(root, "chain")  # the chain is in the base: not a new test file
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)

    sel = selector.select_tests(conn, base, head_sha=head, root=root)

    assert CAP_NODEID not in sel.selected, sel.selected.get(CAP_NODEID)
    assert "app.comp.deep.a" not in sel.selected.get(CAP_NODEID, [])
    assert sel.stats["import_closure_cap_hit"], sel.stats
    assert selector_closure.MAX_TEST_DEPTH == 4


def test_graph_fan_in_and_fan_out_are_the_same_graph_read_backwards(tmp_path: Path) -> None:
    root, _base = _repo(tmp_path)
    graph = selector_closure.ModuleGraph(root)

    assert graph.fan_in("backend/app/comp/deep/c.py") == ["backend/app/comp/deep/b.py"]
    # Loading ``app.comp.deep.b`` runs ``app/comp/deep/__init__.py`` first, so
    # that package is one of the files ``b.py`` reaches. The graph is one set
    # of files read both ways -- fan-in of the package is what makes a change
    # to it safe to judge, and it is the same edges.
    assert graph.fan_out("backend/app/comp/deep/b.py") == [
        "backend/app/comp/deep/__init__.py",
        "backend/app/comp/deep/c.py",
    ]
    # The test file is a file too, and it is what imports the outermost hop.
    assert graph.fan_in("backend/app/comp/deep/a.py") == [DEEP_TEST]
    # Nothing imports the lonely module: a change there cannot reach a
    # consumer, and that sentence is what makes a deletion safe.
    assert graph.fan_in("backend/app/comp/lonely.py") == []
    assert graph.fan_in("backend/app/comp/deep/absent.py") == []


def test_package_init_edge_survives_the_importer_prefilter(tmp_path: Path) -> None:
    """A package ``__init__`` is imported by its *directory* name, not by ``__init__``.

    ``importers_of`` used to prefilter candidate files on the basename, and for
    ``app/comp/__init__.py`` that basename is the literal string ``__init__``,
    so no file was ever a candidate: fan-in read 0 and ``make impact`` printed
    "nothing imports this; a change here cannot reach a consumer" for 13 of the
    50 package ``__init__`` files in this repository. The edge is one hop
    (``service.py`` -> the package), so the closure reaches the test at depth 3.
    """
    root, _base = _repo(tmp_path)
    _add_package_reexport(root)
    base = _commit(root, "package")
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)

    graph = selector_closure.ModuleGraph(root)
    assert SERVICE in graph.fan_in("backend/app/comp/__init__.py")
    assert graph.fan_in(SERVICE) == [SERVICE_TEST]

    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    assert SERVICE_NODEID in sel.selected, sel.selected
    # Through the package, not by any other channel: the reason names the
    # closure and its depth. Two edges, not three: importing
    # `app.comp.service` runs `comp/__init__.py` too, so the test reaches the
    # package in one hop and the changed module in two.
    assert "import:app.comp.deep.c (depth 2)" in sel.selected[SERVICE_NODEID]
    assert sel.stats["import_closure_depth"] == 2


def test_impact_script_prints_fan_in_fan_out_and_tests(tmp_path: Path, capsys: Any) -> None:
    root, _base = _repo(tmp_path)
    script = importlib.util.spec_from_file_location("impact_script", ROOT / "scripts" / "impact.py")
    assert script is not None and script.loader is not None
    module = importlib.util.module_from_spec(script)
    script.loader.exec_module(module)

    assert module.main(["--root", str(root), "backend/app/comp/deep/c.py"]) == 0
    printed = capsys.readouterr().out
    assert "module: app.comp.deep.c" in printed
    assert "fan-in 1: backend/app/comp/deep/b.py" in printed
    assert "fan-out 0:" in printed
    assert DEEP_TEST in printed
    assert "(depth 3)" in printed

    assert module.main(["--root", str(root), "backend/app/comp/lonely.py"]) == 0
    printed = capsys.readouterr().out
    assert "fan-in 0" in printed
    assert "tests 0" in printed
    assert "nothing imports this; a change here cannot reach a consumer" in printed


# --- the two numbers printed beside a selection ----------------------------


def test_graph_size_line_counts_edges_recordable_files_and_manifest(tmp_path: Path) -> None:
    root, _base = _repo(tmp_path)
    _write(root, "backend/app/comp/extra.py", _module("extra"))
    _write(root, "frontend/src/lib/tea/types.ts", "export type Tea = 1\n")
    _write(root, "frontend/src/lib/tea/types.css", ".tea { color: red }\n")
    conn = seed_conn()
    _seed_history(conn)
    insert_row(
        conn,
        "test_coverage",
        run_id="cov-1",
        nodeid=DEEP_NODEID,
        source_file="backend/app/comp/deep/c.py",
        line_ranges=[1, 5],
        sha="sha-c",
    )

    size = impact_numbers.graph_size(conn, root)
    # recordable = backend/app/**/*.py + frontend/src/**/*.{ts,tsx,js,svelte}:
    # six python files (incl. the package __init__), the .ts counts, the
    # .css does not (a coverage run records no lines for it).
    recordable = impact_numbers.recordable_files(root)
    assert "frontend/src/lib/tea/types.ts" in recordable
    assert "frontend/src/lib/tea/types.css" not in recordable
    assert size["recordable"] == len(recordable) == 7, recordable
    assert size["sources_with_edges"] == 1
    assert size["nodeids_with_coverage"] == 1
    assert size["manifest_tests"] == len(FILLERS)
    line = impact_numbers.graph_line(size)
    assert line.startswith("graph: 1 source file(s) with edges of 7 recordable (14.3 %)")
    assert f"1 nodeid(s) of {len(FILLERS)} manifest tests" in line


def test_escape_line_is_not_reported_without_a_scored_selection(tmp_path: Path) -> None:
    conn = seed_conn()
    _seed_history(conn)

    report = impact_numbers.escape_report(conn)
    assert report["scored"] == 0
    line = impact_numbers.escape_line(report)
    assert line.startswith("escapes: NOT REPORTED (n=0 selections scored)")
    assert "observe affected --record" in line  # the command that would produce it
    assert "0 %" not in line


def test_escape_line_reports_a_real_rate_with_its_denominator(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    run_id = selector.record_selection(conn, sel, "9")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    insert_run(
        conn,
        run_id="later-1",
        started_at=later,
        finished_at=later,
        stage="verify",
        exit_code=1,
        verdict="red",
        passed=0,
        failed=2,
        skipped=0,
        xfail=0,
        host="test-host",
    )
    escaped = "backend/tests/test_typing_faces.py::test_face"
    for nodeid, file in ((escaped, "backend/tests/test_typing_faces.py"), (DEEP_NODEID, DEEP_TEST)):
        insert_result(
            conn,
            run_id="later-1",
            nodeid=nodeid,
            file=file,
            line=1,
            outcome="failed",
            reason_code=None,
            signature="sig-" + nodeid,
            setup_ms=1,
            call_ms=1,
            teardown_ms=1,
            total_ms=3,
            attempt=1,
            skip_reason=None,
        )

    report = impact_numbers.escape_report(conn, persist=True)
    assert report["selections"] == 1 and report["scored"] == 1
    assert report["escaped"] == 1 and report["pairs"] == 1  # DEEP_NODEID was selected
    assert report["rate"] == 1.0
    assert impact_numbers.escape_line(report).startswith(
        "escapes: 1/1 pairs (100.0 %) · 1 selection(s) scored"
    )
    assert conn.execute(
        "SELECT escaped_nodeids FROM selection_runs WHERE run_id = ?", [run_id]
    ).fetchone()[0] == [escaped]


def test_escape_report_is_read_only_safe(tmp_path: Path) -> None:
    """`observe affected` opens the lake read-only; scoring must not write."""
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    selector.record_selection(conn, sel, "10")

    report = impact_numbers.escape_report(conn, persist=False)
    assert report["scored"] == 0
    assert (
        conn.execute("SELECT escaped_nodeids FROM selection_runs WHERE pr = '10'").fetchone()[0]
        is None
    )


@pytest.mark.parametrize("path", ["backend/app/comp/deep/c.py"])
def test_impact_script_refuses_a_missing_file(tmp_path: Path, path: str, capsys: Any) -> None:
    root, _base = _repo(tmp_path)
    script = importlib.util.spec_from_file_location("impact_script", ROOT / "scripts" / "impact.py")
    assert script is not None and script.loader is not None
    module = importlib.util.module_from_spec(script)
    script.loader.exec_module(module)
    (root / path).unlink()
    assert module.main(["--root", str(root), path]) == 2
    assert "no such file" in capsys.readouterr().err


def test_impact_on_a_conftest_is_not_a_permission_to_delete(tmp_path: Path, capsys: Any) -> None:
    """pytest loads ``conftest.py`` for every test in its directory: fan-in 0
    there is a blind spot, not an absence of consumers."""
    root, _base = _repo(tmp_path)
    _write(root, "backend/tests/conftest.py", "def pytest_configure(config):\n    pass\n")
    script = importlib.util.spec_from_file_location("impact_script", ROOT / "scripts" / "impact.py")
    assert script is not None and script.loader is not None
    module = importlib.util.module_from_spec(script)
    script.loader.exec_module(module)

    assert module.main(["--root", str(root), "backend/tests/conftest.py"]) == 0
    printed = capsys.readouterr().out
    assert "nothing imports this; a change here cannot reach a consumer" not in printed
    assert "loaded implicitly by pytest for every test under backend/tests" in printed


def test_a_submodule_import_is_an_importer_of_the_package_init(
    tmp_path: Path, capsys: Any
) -> None:
    """``from app.comp.sub import x`` executes ``app/comp/__init__.py``.

    Nothing writes the package's name, so a name-resolved graph has no edge to
    it and ``make impact`` printed "nothing imports this; a change here cannot
    reach a consumer" for ``backend/app/schemas/__init__.py`` (19 importers)
    and ``backend/app/onboarding/__init__.py`` (6) -- and ``tests 0`` under it.
    Importing a submodule *is* importing the package, one hoisted link: the
    edge belongs to the importer, so the closure reaches the package's tests.
    """
    root, _base = _repo(tmp_path)
    _add_submodule_only(root)
    _commit(root, "submodule")

    graph = selector_closure.ModuleGraph(root)
    assert SUB_TEST in graph.fan_in("backend/app/comp/__init__.py")
    # Every importer of a submodule is also an importer of the package above it:
    # the deep chain reaches `comp/__init__.py` although it names `comp.deep`.
    assert "backend/app/comp/deep/b.py" in graph.fan_in("backend/app/comp/__init__.py")
    # The nested package too: ``app.comp.deep.c`` runs ``deep/__init__.py``.
    assert "backend/app/comp/deep/b.py" in graph.fan_in("backend/app/comp/deep/__init__.py")

    module = _impact_module()
    assert module.main(["--root", str(root), "backend/app/comp/__init__.py"]) == 0
    printed = capsys.readouterr().out
    assert "fan-in 0:" not in printed
    assert SUB_TEST in printed
    assert "nothing imports this; a change here cannot reach a consumer" not in printed
    # Both importers reach the package at one edge: the module importer and the
    # deep chain that only ever names `app.comp.deep`.
    assert f"  - {SUB_TEST} (depth 1)" in printed
    assert f"  - {DEEP_TEST} (depth 1)" in printed


def test_a_module_imported_only_by_a_test_is_named_not_called_unimported(
    tmp_path: Path, capsys: Any
) -> None:
    """A test is a consumer: fan-in 1, the test named, no "nothing imports this".

    The sentence makes a deletion safe, so it must stay reserved for the file
    that really has no importer -- which is why the package above and this
    module are checked together.
    """
    root, _base = _repo(tmp_path)
    _write(root, "backend/tests/connect_support.py", _module("support"))
    _write(
        root,
        "backend/tests/test_connections_db.py",
        "from tests.connect_support import support_1\n\n\ndef placeholder():\n    pass\n",
    )
    graph = selector_closure.ModuleGraph(root)
    assert "backend/tests/test_connections_db.py" in graph.fan_in(
        "backend/tests/connect_support.py"
    )

    module = _impact_module()
    assert module.main(["--root", str(root), "backend/tests/connect_support.py"]) == 0
    printed = capsys.readouterr().out
    assert "fan-in 1: backend/tests/test_connections_db.py" in printed
    assert "nothing imports this" not in printed
    assert "tests 1 reached" in printed


def test_a_package_that_is_itself_a_sys_path_root_has_a_module_name(
    tmp_path: Path, capsys: Any
) -> None:
    """``harness/__init__.py`` is ``harness``, not "not a python module".

    ``_module_of`` strips the ``harness/`` sys.path root and was left with
    nothing, so ``make impact harness/__init__.py`` printed "module: none --
    not a python module, so the import graph cannot answer fan-in for it" for a
    file with 95 static importers. One word, one wrong answer.
    """
    root, _base = _repo(tmp_path)
    _write(root, "harness/__init__.py", "")
    _write(root, "harness/core/__init__.py", "")
    _write(root, "harness/core/capacity.py", _module("capacity"))
    _write(
        root,
        "backend/tests/test_harness_root.py",
        "from harness.core.capacity import capacity_1\n\n\ndef placeholder():\n    pass\n",
    )
    graph = selector_closure.ModuleGraph(root)
    assert graph.fan_in("harness/__init__.py") == ["backend/tests/test_harness_root.py"]
    assert selector_imports._module_of("harness/__init__.py") == "harness"

    module = _impact_module()
    assert module.main(["--root", str(root), "harness/__init__.py"]) == 0
    printed = capsys.readouterr().out
    assert "module: harness" in printed
    assert "not a python module" not in printed


def test_impact_script_says_a_directory_is_a_directory(tmp_path: Path, capsys: Any) -> None:
    root, _base = _repo(tmp_path)
    script = importlib.util.spec_from_file_location("impact_script", ROOT / "scripts" / "impact.py")
    assert script is not None and script.loader is not None
    module = importlib.util.module_from_spec(script)
    script.loader.exec_module(module)

    assert module.main(["--root", str(root), "backend/app/comp"]) == 2
    err = capsys.readouterr().err
    assert "is a directory" in err
    assert "no such file" not in err


def test_typing_only_import_is_disclosed_not_reported_as_a_runtime_consumer(
    tmp_path: Path, capsys: Any
) -> None:
    """``if TYPE_CHECKING: import x`` is a real import-time edge and a typing-only
    one: the reader must see which, because no runtime consumer exists."""
    root, _base = _repo(tmp_path)
    _write(root, "backend/app/comp/annotated.py", _module("annotated"))
    _write(
        root,
        "backend/tests/test_typing_faces.py",
        "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n"
        "    from app.comp.annotated import annotated_1\n\n\ndef placeholder():\n    pass\n",
    )
    graph = selector_closure.ModuleGraph(root)
    assert graph.fan_in("backend/app/comp/annotated.py") == [
        "backend/tests/test_typing_faces.py"
    ]
    assert graph.typing_only_importers_of("backend/app/comp/annotated.py") == [
        "backend/tests/test_typing_faces.py"
    ]

    script = importlib.util.spec_from_file_location("impact_script", ROOT / "scripts" / "impact.py")
    assert script is not None and script.loader is not None
    module = importlib.util.module_from_spec(script)
    script.loader.exec_module(module)

    assert module.main(["--root", str(root), "backend/app/comp/annotated.py"]) == 0
    printed = capsys.readouterr().out
    assert "fan-in 1 (1 typing-only)" in printed
    assert "nothing imports this; a change here cannot reach a consumer" not in printed
    assert "no runtime consumer" in printed


def test_the_safety_valve_does_not_judge_a_universe_the_closure_inflated(tmp_path: Path) -> None:
    """The valve asks "is this selection most of what we know?".

    A cold lake knows 4 nodeids; the closure discovers 4 more on disk and adds
    them to ``universe`` before the check, so the same 4 tests got counted on
    both sides of the fraction. 4 of 4 known tests is a refusal to say
    anything; 4 of 8 where the extra 4 are the closure's own answer is not a
    smaller fraction.
    """
    root, _base = _repo(tmp_path)

    def add_four(r: Path) -> None:
        for index in range(4):
            rel = f"backend/tests/test_pipeline_extra{index}.py"
            _write(
                r,
                rel,
                "from app.comp.deep.a import c_1\n\n\n"
                f"def test_extra_{index}():\n    assert c_1 == 1\n",
            )

    add_four(root)
    base = _commit(root, "four")
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)

    sel = selector.select_tests(conn, base, head_sha=head, root=root)

    # 4 extras + the deep chain, none of them ever run by this lake.
    assert sel.stats["import_closure_discovered"] == 5, sel.stats
    assert sel.stats["import_closure_nodeids"] == 0, sel.stats  # none were known
    assert sel.stats["universe"] == len(FILLERS)  # the lake's own tests, not 4 + 5
    assert sel.stats["safety_valve"] is True, sel.stats
    assert sel.mode == "all"


def test_cli_plain_mode_prints_graph_escape_and_cap(tmp_path, monkeypatch, capsys) -> None:
    """The three honesty lines are printed on every selection, not only in JSON."""
    root, _base = _repo(tmp_path)
    _write(root, "backend/app/comp/deep/e4.py", "from app.comp.deep.c import c_1\n")
    _write(root, "backend/app/comp/deep/e3.py", "from app.comp.deep.e4 import c_1\n")
    _write(root, "backend/app/comp/deep/e2.py", "from app.comp.deep.e3 import c_1\n")
    _write(root, "backend/app/comp/deep/d.py", "from app.comp.deep.e2 import c_1\n")
    _write(
        root,
        CAP_TEST,
        "from app.comp.deep.d import c_1\n\n\ndef test_cap_chain():\n    assert c_1\n",
    )
    base = _commit(root, "chain")
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility import cli, lake

    conn = lake.connect()
    try:
        _seed_history(conn)
    finally:
        conn.close()
    head = _head(root, _rewrite_c)
    monkeypatch.chdir(root)

    assert cli.main(["affected", "--base", base, "--head", head]) == 0
    captured = capsys.readouterr()
    assert "graph: 0 source file(s) with edges of" in captured.err
    assert "recordable (0.0 %) · 0 nodeid(s) of 4 manifest tests" in captured.err
    assert "escapes: NOT REPORTED (n=0 selections scored)" in captured.err
    assert "import closure: cap hit at 4 edges" in captured.err
    assert "graph:" not in captured.out  # stdout stays pipeable nodeids
