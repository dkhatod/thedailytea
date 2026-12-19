"""Which tests can even execute a module — the lake first, the import graph when it is silent.

Split out of `mutation_probe.py` because it is a different question with a different cost: the
probe asks *did a test notice a break*, this asks *which tests could have*. The answer decides
whether a mutant's survivor means anything, so both the probe and a reader of a kill map should be
able to find it without reading the mutation machinery.

**The lake is per line and stays per line.** A mutation on a line no recorded test executed is a
survivor even though other tests import the module — falling back to the import graph *there* would
hide the uncovered line behind a green run. The fallback is only for a module the lake has never
seen, and the probe prints `source=importers` when it happens so the reader knows the selection was
guessed from the import graph rather than measured.

Populate the lake once per module with

    TDT_COVERAGE_NIGHTLY=1 uv run python harness/bin/observe run coverage -- uv run pytest <files>
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "harness" / "bin"

sys.path.insert(0, str(ROOT))

from harness.core import ids  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from mutation_catalogue import Mutation  # noqa: E402  # pyrefly: ignore[missing-import]


def _harness() -> tuple[Any, Callable[[list[int]], set[int]]]:
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    from tdt_test_visibility import coverage_collect, lake

    return lake, coverage_collect.expand_lines


def lake_connection(read_only: bool = True) -> object:
    lake, _expand = _harness()
    return lake.connect(read_only=read_only)  # type: ignore[attr-defined]


def memory_lake(rows: Iterable[tuple[str, str, Sequence[int]]]) -> object:
    """An in-memory lake with the real schema: the reader is tested against the writer's DDL."""
    import duckdb

    lake, _expand = _harness()
    conn = duckdb.connect(":memory:")
    lake.ensure_schema(conn)  # type: ignore[attr-defined]
    for nodeid, source_file, ranges in rows:
        conn.execute(
            "INSERT INTO test_coverage (run_id, nodeid, source_file, line_ranges, runner)"
            " VALUES ('r', ?, ?, ?, 'pytest')",
            [nodeid, source_file, list(ranges)],
        )
    return conn


def lake_files(conn: object, source_file: str, line: int) -> tuple[str, ...]:
    """The test *files* whose rows executed `line` of `source_file`."""
    _lake, expand = _harness()
    rows = conn.execute(  # type: ignore[attr-defined]
        "SELECT DISTINCT nodeid, line_ranges FROM test_coverage"
        " WHERE source_file = ? AND (runner IS NULL OR runner = 'pytest')",
        [source_file],
    ).fetchall()
    files = {ids.file_of(str(nodeid)) for nodeid, ranges in rows if line in expand(ranges or [])}
    return tuple(sorted(files))


def has_lake_rows(conn: object, source_file: str) -> bool:
    row = conn.execute(  # type: ignore[attr-defined]
        "SELECT 1 FROM test_coverage WHERE source_file = ? LIMIT 1", [source_file]
    ).fetchone()
    return row is not None


def imports_of(path: Path) -> set[str]:
    """Every module name the file imports, including `from pkg import name` as `pkg.name`."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except SyntaxError:
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def module_name(path: str) -> str:
    """`backend/app/core/matte.py` -> `app.core.matte` (the name a test imports)."""
    return path.removeprefix("backend/").removesuffix(".py").replace("/", ".")


def importer_files(root: Path, source_file: str, depth: int = 2) -> tuple[str, ...]:
    """Every test file that can execute `source_file`, directly or through `depth - 1` hops.

    One hop is the difference between a measurement and a flattering one: `plan.py` is imported by
    nine test files and reached by nineteen more that import `app.composition.layout`, which imports
    it. A net of only the nine would report holes the other nineteen fill.
    """
    reached = {module_name(source_file), Path(source_file).stem}
    modules = {
        module_name(path.relative_to(root).as_posix()): imports_of(path)
        for path in sorted((root / "backend" / "app").rglob("*.py"))
    }
    for _hop in range(max(depth - 1, 0)):
        reached |= {name for name, edges in modules.items() if edges & reached}
    tests = [
        *sorted((root / "backend" / "tests").rglob("test_*.py")),
        *sorted((root / "scripts" / "tests").rglob("test_*.py")),
    ]
    return tuple(path.relative_to(root).as_posix() for path in tests if imports_of(path) & reached)


def select_files(
    conn: object, root: Path, module: Path, mutation: Mutation
) -> tuple[tuple[str, ...], str]:
    """(test files to run, where that answer came from).

    The lake is per line and stays per line: a mutation on a line no recorded test executed is a
    survivor even though other tests import the module — falling back to the importers there would
    hide the uncovered line behind a green run.
    """
    source_file = module.resolve().relative_to(root.resolve()).as_posix()
    if has_lake_rows(conn, source_file):
        return lake_files(conn, source_file, mutation.line), "lake"
    return importer_files(root, source_file), "importers"
