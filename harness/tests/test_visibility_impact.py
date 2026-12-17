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

sys.path.insert(0, str(HERE))

from impact_fixture import (  # noqa: E402
    CAP_NODEID,
    CAP_TEST,
    DEEP_NODEID,
    DEEP_TEST,
    FILLERS,
    SERVICE,
    SERVICE_NODEID,
    SERVICE_TEST,
    SUB_TEST,
    _add_package_reexport,
    _add_submodule_only,
    _commit,
    _head,
    _impact_module,
    _load_script,
    _module,
    _repo,
    _rewrite_c,
    _seed_history,
    _write,
    insert_result,
    insert_row,
    insert_run,
    seed_conn,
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


def test_a_loaded_script_reports_the_name_it_is_registered_under() -> None:
    """A script loaded by path must be a module the import machinery can see.

    ``module_from_spec`` sets ``__name__`` and registers nothing, so a loader
    built from those two calls alone hands back a module ``sys.modules`` has
    never heard of -- and a ``@dataclass`` in the script resolves its field
    annotations through ``sys.modules[cls.__module__]`` while the class is
    created, so it dies with ``AttributeError: 'NoneType' object has no
    attribute '__dict__'``. And two loads must not share one synthetic name:
    the second would then answer for the first one's classes.
    """
    first = _load_script(ROOT / "scripts" / "impact.py")
    second = _load_script(ROOT / "scripts" / "impact.py")

    assert first.__name__.startswith("impact_script")
    assert sys.modules[first.__name__] is first
    assert sys.modules[second.__name__] is second
    assert first.__name__ != second.__name__


def test_impact_script_prints_fan_in_fan_out_and_tests(tmp_path: Path, capsys: Any) -> None:
    root, _base = _repo(tmp_path)
    module = _load_script(ROOT / "scripts" / "impact.py")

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


def _truth_run(conn: Any, run_id: str, sha: str, at: datetime, *, verdict: str = "green") -> None:
    """A trusted observed run whose clean snapshot names ``sha``."""
    insert_run(
        conn,
        run_id=run_id,
        started_at=at,
        finished_at=at,
        stage="land-suite",
        exit_code=0 if verdict == "green" else 1,
        verdict=verdict,
        passed=0,
        failed=0 if verdict == "green" else 1,
        skipped=0,
        xfail=0,
        host="test-host",
    )
    insert_row(conn, "git_snapshots", run_id=run_id, sha=sha, branch="main", dirty=False)


def _result(
    conn: Any, run_id: str, nodeid: str, file: str, outcome: str, signature: str | None
) -> None:
    insert_result(
        conn,
        run_id=run_id,
        nodeid=nodeid,
        file=file,
        line=1,
        outcome=outcome,
        reason_code=None,
        signature=signature,
        setup_ms=1,
        call_ms=1,
        teardown_ms=1,
        total_ms=3,
        attempt=1,
        skip_reason=None,
    )


def test_escape_line_is_not_measured_without_a_recorded_selection(tmp_path: Path) -> None:
    conn = seed_conn()
    _seed_history(conn)

    report = impact_numbers.escape_report(conn)
    assert report["selections"] == 0 and report["judged"] == 0
    line = impact_numbers.escape_line(report)
    assert line.startswith("escapes: NOT MEASURED (n=0 selections judged)")
    assert "observe affected --record" in line  # the command that would produce it
    assert "0 %" not in line


def test_escape_line_is_not_measured_without_a_truth_run_at_the_selection_sha(
    tmp_path: Path,
) -> None:
    """A recorded selection with only a run at another sha is not judged at all:
    a different-sha run never counts (the old code scored any later run)."""
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    selector.record_selection(conn, sel, "11")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _truth_run(conn, "other-sha", "a" * 40, later)
    _result(
        conn,
        "other-sha",
        "backend/tests/test_typing_faces.py::test_face",
        "backend/tests/test_typing_faces.py",
        "failed",
        "sig-other",
    )

    report = impact_numbers.escape_report(conn)
    assert report["selections"] == 1 and report["judged"] == 0 and report["pairs"] == 0
    line = impact_numbers.escape_line(report)
    assert line.startswith("escapes: NOT MEASURED (n=0 selections judged of 1 recorded)")
    assert "0 %" not in line


def test_escape_line_judges_a_green_truth_run_as_zero_escapes(tmp_path: Path) -> None:
    """The live defect: a recorded selection with a truth run at its sha and no
    not-selected failure printed NOT REPORTED because `scored` counted selections
    with >=1 failure pair. It is judged: 0 not-selected failure pairs, plus
    over-selection (selected tests the run contained and that passed)."""
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    selector.record_selection(conn, sel, "12")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _truth_run(conn, "truth-1", head, later)
    _result(conn, "truth-1", DEEP_NODEID, DEEP_TEST, "passed", None)
    _result(
        conn,
        "truth-1",
        "backend/tests/test_typing_faces.py::test_face",
        "backend/tests/test_typing_faces.py",
        "passed",
        None,
    )

    report = impact_numbers.escape_report(conn)
    assert report["selections"] == 1 and report["judged"] == 1
    assert report["pairs"] == 0 and report["escaped"] == 0
    assert report["selected_in_run"] == 1 and report["selected_passed"] == 1
    line = impact_numbers.escape_line(report)
    assert line.startswith(
        "escapes: judged — 0 not-selected failure pairs · 1 selection(s) judged"
        " · over-selection 1/1"
    )
    assert "NOT MEASURED" not in line


def test_escape_line_reports_a_real_rate_with_its_denominator(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    run_id = selector.record_selection(conn, sel, "9")

    # Base-sha failure: the same nodeid failed on the base tree, so its failure
    # at head is pre-existing, not an escape.
    earlier = datetime(2026, 1, 6)
    _truth_run(conn, "base-1", base, earlier, verdict="red")
    pre = "backend/tests/test_typing_faces.py::test_face_base"
    _result(conn, "base-1", pre, "backend/tests/test_typing_faces.py", "failed", "sig-base")
    # Signature seen before the selection: excused, not an escape.
    seen = "backend/tests/test_api_users.py::test_seen"
    _truth_run(conn, "hist-seen", "b" * 40, earlier, verdict="red")
    _result(conn, "hist-seen", seen, "backend/tests/test_api_users.py", "failed", "sig-seen")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _truth_run(conn, "later-1", head, later, verdict="red")
    escaped = "backend/tests/test_typing_faces.py::test_face"
    _result(conn, "later-1", escaped, "backend/tests/test_typing_faces.py", "failed", "sig-new")
    _result(conn, "later-1", pre, "backend/tests/test_typing_faces.py", "failed", "sig-base-2")
    _result(conn, "later-1", seen, "backend/tests/test_api_users.py", "failed", "sig-seen")
    _result(conn, "later-1", DEEP_NODEID, DEEP_TEST, "failed", "sig-deep")

    report = impact_numbers.escape_report(conn, persist=True)
    assert report["selections"] == 1 and report["judged"] == 1
    assert report["escaped"] == 1 and report["pairs"] == 3  # DEEP_NODEID was selected
    assert report["excused"] == 1 and report["pre_existing"] == 1
    assert report["selected_in_run"] == 1 and report["selected_passed"] == 0
    assert report["rate"] == pytest.approx(1 / 3)
    line = impact_numbers.escape_line(report)
    assert line.startswith(
        "escapes: 1/3 not-selected failure pairs (33.3 %) · excused 1 · pre-existing 1"
        " · 1 selection(s) judged · over-selection 0/1"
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
    assert report["selections"] == 1 and report["judged"] == 0
    assert (
        conn.execute("SELECT escaped_nodeids FROM selection_runs WHERE pr = '10'").fetchone()[0]
        is None
    )


@pytest.mark.parametrize("path", ["backend/app/comp/deep/c.py"])
def test_impact_script_refuses_a_missing_file(tmp_path: Path, path: str, capsys: Any) -> None:
    root, _base = _repo(tmp_path)
    module = _load_script(ROOT / "scripts" / "impact.py")
    (root / path).unlink()
    assert module.main(["--root", str(root), path]) == 2
    assert "no such file" in capsys.readouterr().err


def test_impact_on_a_conftest_is_not_a_permission_to_delete(tmp_path: Path, capsys: Any) -> None:
    """pytest loads ``conftest.py`` for every test in its directory: fan-in 0
    there is a blind spot, not an absence of consumers."""
    root, _base = _repo(tmp_path)
    _write(root, "backend/tests/conftest.py", "def pytest_configure(config):\n    pass\n")
    module = _load_script(ROOT / "scripts" / "impact.py")

    assert module.main(["--root", str(root), "backend/tests/conftest.py"]) == 0
    printed = capsys.readouterr().out
    assert "nothing imports this; a change here cannot reach a consumer" not in printed
    assert "loaded implicitly by pytest for every test under backend/tests" in printed


def test_a_submodule_import_is_an_importer_of_the_package_init(tmp_path: Path, capsys: Any) -> None:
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
    module = _load_script(ROOT / "scripts" / "impact.py")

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
    assert graph.fan_in("backend/app/comp/annotated.py") == ["backend/tests/test_typing_faces.py"]
    assert graph.typing_only_importers_of("backend/app/comp/annotated.py") == [
        "backend/tests/test_typing_faces.py"
    ]

    module = _load_script(ROOT / "scripts" / "impact.py")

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
    assert "escapes: NOT MEASURED (n=0 selections judged)" in captured.err
    assert "import closure: cap hit at 4 edges" in captured.err
    assert "graph:" not in captured.out  # stdout stays pipeable nodeids


# --- where the graph gets its roots: the checkout's declaration, not the library ---------------
#
# `selector_closure` held two tuples naming `scripts/` -- a library reaching into a product
# directory through a string no import statement shows and no linter sees, which
# `test_seam_paths.py::test_no_library_module_reaches_into_scripts` refuses. The topology moved
# to the repository's own `harness/harness.toml` `[visibility]`, so the direction is
# product -> library and the library owns only the algorithm. These two pin the move: the
# checkout's declaration is the one live copy, and the graph follows the data.


def test_this_checkout_declares_where_its_python_lives() -> None:
    """Deleting or drifting the declaration is a red test, never a quietly emptier graph.

    `layout_of` cannot tell "this checkout has no python roots" from "someone dropped the
    table", and an empty layout answers `nothing imports this` about every file in the tree --
    the sentence that makes a deletion look safe. So the repository's own numbers are pinned
    here, beside the graph that reads them.
    """
    layout = selector_closure.layout_of(ROOT)

    assert layout.scan_roots == ("backend", "harness", "scripts", "plugins"), layout
    assert layout.path_roots == (
        "backend/",
        "harness/bin/",
        "harness/",
        "scripts/",
        "scripts/probes/",
        "plugins/",
        "",
    ), layout


def test_the_layout_is_data_so_the_graph_follows_the_declaration(tmp_path: Path) -> None:
    """Change the data alone and the answer changes: the parameter the seam forced has a wire.

    The same tree twice -- `lib/uses.py` imports `lonely` -- with only `scan_roots` differing.
    Declared, the file has its importer and `make impact` names it; undeclared, the graph is
    empty and the honest answer is `nothing imports this`. That second answer is why no
    constant in the library may stand in for a checkout that says nothing. The second consumer
    is `scripts/impact.py`, which builds the same graph from the same table (`_impact_module`).
    """
    for name, scan_roots in (("declared", '["lib"]'), ("undeclared", "[]")):
        root = tmp_path / name
        (root / "lib").mkdir(parents=True)
        (root / "harness").mkdir()
        (root / "lib" / "lonely.py").write_text("x = 1\n", encoding="utf-8")
        (root / "lib" / "uses.py").write_text("from lonely import x\n", encoding="utf-8")
        (root / "harness" / "harness.toml").write_text(
            f'[visibility]\npath_roots = ["lib/"]\nscan_roots = {scan_roots}\n',
            encoding="utf-8",
        )

        graph = selector_closure.ModuleGraph(root)

        if name == "declared":
            assert graph.layout.scan_roots == ("lib",), graph.layout
            assert graph.fan_in("lib/lonely.py") == ["lib/uses.py"], graph.files()
        else:
            assert graph.layout.scan_roots == (), graph.layout
            assert graph.fan_in("lib/lonely.py") == [], graph.files()
