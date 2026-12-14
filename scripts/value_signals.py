"""Read the four signals a test's value comes from, and nothing else.

This module only *reads* the world: the kill maps `mutation_probe.py --keep-kills` writes, the
defect corpus `defect_replay.py` replayed, the refusal-code census's own AST rules, and the lake's
per-test cost. Judging, ranking and printing live in `test_value.py`, so a reader can tell a
measurement from an opinion by the file it is in — the same split `defect_replay` (replay) and
`mutation_probe` (generate) already keep.

Every reader returns an empty mapping rather than raising when the data is simply absent: "no
rows" is a *measured zero*, and `test_value.main` is the one place that turns an absent signal
into exit 2. A reader that quietly substituted a default would be the exact bug this split
prevents.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import statistics
import sys
import time
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

if str(SCRIPTS) not in sys.path:  # `make test-value` runs from the repo root, the tests do not
    sys.path.insert(0, str(SCRIPTS))

import kill_map  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]

CACHE = ROOT / ".cache" / "tdt-visibility" / "test-value"
LAKE = ROOT / ".cache" / "tdt-visibility" / "visibility.duckdb"
MEMORY = ROOT / ".cache" / "tdt-visibility" / "memory.jsonl"
CORPUS = SCRIPTS / "defect_corpus.json"
CENSUS = ROOT / "backend" / "tests" / "test_reason_coverage.py"
TESTS = (ROOT / "backend" / "tests", ROOT / "scripts" / "tests", ROOT / "harness" / "tests")
APP = ROOT / "backend" / "app"

#: The declaration syntax, read from a real `tokenize` comment: a string documenting the syntax
#: is not a declaration, and a regex over raw text once exempted 19 tests of this tool's own suite.
DECLARED = re.compile(
    "#\\s*test-value:\\s*declare\\s+(smoke|perf|oracle)\\s*[\\u2014\\u2013-]\\s*(\\S.*)"
)
LITERAL = "[\"']{code}[\"']"

#: Refusal code -> the test nodeids (or the one file) that assert it, and which granularity found
#: them: `("nodeid" | "file")`. One name because three annotations spelled this `tuple[str, str]`
#: while the code has always passed a tuple of owners -- the declaration, not the behaviour.
type CodeOwners = dict[str, tuple[tuple[str, ...], str]]


class Missing(Exception):
    """A signal that is absent. Never a zero: the report refuses rather than flatters."""

    def __init__(self, signal: str, why: str, command: str) -> None:
        super().__init__(f"{signal}: {why}")
        self.signal = signal
        self.why = why
        self.command = command


# --- the four signals, each read where it is already written ---------------------------------


def load_maps(paths: Iterable[Path]) -> tuple[list[dict[str, Any]], set[str]]:
    """Kill maps, plus every test file that ran a mutant (the model's blast radius)."""
    documents: list[dict[str, Any]] = []
    measured: set[str] = set()
    for path in paths:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as reason:
            raise Missing(
                "kill-map",
                f"{path} is not readable JSON ({reason})",
                f"uv run python scripts/mutation_probe.py <module> --keep-kills {path.parent}",
            ) from reason
        documents.append(document)
        for one in document.get("mutants", []):
            measured.update(one.get("files") or ())
    return documents, measured


def load_corpus(path: Path) -> tuple[dict[str, tuple[str, ...]], dict[str, int]]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as reason:
        raise Missing(
            "defect",
            f"{path} is not readable ({reason})",
            f"uv run python scripts/defect_replay.py --sample 20 --control --corpus {path}",
        ) from reason
    catches: dict[str, list[str]] = {}
    caught = 0
    for one in document.get("defects", []):
        if one.get("verdict") != "caught":
            continue
        caught += 1
        for nodeid in (one.get("evidence") or {}).get("failed") or ():
            catches.setdefault(nodeid, []).append(str(one.get("sha", ""))[:8])
    return {key: tuple(value) for key, value in catches.items()}, {
        "caught": caught,
        "replayed": len(document.get("defects", [])),
    }


def load_cost(lake: Path) -> tuple[dict[str, float], dict[str, str], dict[str, int]]:
    """(nodeid -> median seconds, nodeid -> flake, counts). Zero rows is the caller's exit 2.

    A missing lake is not an error here: it is a *measured zero*, and `main` refuses to report
    one. Reporting an unmeasured suite as "free" is the lie this module exists to prevent.
    """
    if not lake.is_file():
        return {}, {}, {"rows": 0, "known": 0}
    import duckdb

    conn = duckdb.connect(str(lake), read_only=True)
    try:
        rows = conn.execute("SELECT nodeid, total_ms, outcome FROM test_results").fetchall()
    finally:
        conn.close()
    durations: dict[str, list[int]] = {}
    outcomes: dict[str, list[str]] = {}
    for nodeid, total_ms, outcome in rows:
        outcomes.setdefault(str(nodeid), []).append(str(outcome or ""))
        if total_ms:
            durations.setdefault(str(nodeid), []).append(int(total_ms))
    seconds = {nodeid: statistics.median(values) / 1000 for nodeid, values in durations.items()}
    flake = {}
    for nodeid, seen in outcomes.items():
        failed = sum(1 for one in seen if one not in {"passed", "skipped", "xfailed"})
        flake[nodeid] = f"{failed}/{len(seen)} failed" if len(seen) > 1 else "unknown"
    return seconds, flake, {"rows": len(rows), "known": len(seconds)}


def load_memory(path: Path) -> dict[str, int]:
    """file -> peak MB. A missing or empty file is an empty map; `main` refuses to report it."""
    if not path.is_file():
        return {}
    peaks: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("peak_mb"):
            peaks[str(row["file"])] = max(peaks.get(str(row["file"]), 0), int(row["peak_mb"]))
    return peaks


def _tree_key(root: Path, tests: Sequence[Path]) -> str:
    """A cheap fingerprint of the scanned tree, so a cache cannot outlive an edit."""
    parts: list[str] = []
    for base in (root, *tests):
        for path in sorted(base.rglob("*.py")):
            stat = path.stat()
            parts.append(f"{path}:{stat.st_size}:{int(stat.st_mtime)}")
    return f"{len(parts)}:{hash(tuple(parts)) & 0xFFFFFFFF:08x}"


def census_owners(app: Path, tests: Sequence[Path], cache: Path) -> CodeOwners:
    """code -> (owners, "nodeid" | "file"): what a reader is shown, and what asserts it.

    The rule for *what counts as asserted* is `backend/tests/test_reason_coverage.py`'s, reused
    by import: this module never grows a second opinion on which literals are witnesses. What is
    new here is only the *location* — a code asserted inside exactly one test function belongs to
    that nodeid; anywhere else it belongs to the file, and the row says which.
    """
    key = f"v2:{_tree_key(app, tests)}"
    cached = cache / "census.json"
    if cached.is_file():
        try:
            stored = json.loads(cached.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            stored = {}
        if stored.get("key") == key:
            return {code: (tuple(owners), kind) for code, owners, kind in stored["owners"]}
    spec = importlib.util.spec_from_file_location("tdt_reason_census", CENSUS)
    if spec is None or spec.loader is None:
        raise Missing(
            "refusal", f"cannot load {CENSUS}", "ls backend/tests/test_reason_coverage.py"
        )
    census = importlib.util.module_from_spec(spec)
    # dataclasses resolves `sys.modules[cls.__module__]`, so the module must be registered
    # before it executes: without this the census dies with 'NoneType has no __dict__'.
    sys.modules["tdt_reason_census"] = census
    spec.loader.exec_module(census)
    product = set(census.universe(app))
    owners: CodeOwners = {}
    for base in tests:
        for path in sorted(base.rglob("test_*.py")):
            if path.resolve() == CENSUS.resolve():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            asserted = census._covering_in(path) & product
            if not asserted:
                continue
            spans = _spans(text)
            relative = _relative(path, base)
            lines = text.splitlines()
            for code in sorted(asserted):
                pattern = re.compile(LITERAL.format(code=re.escape(code)))
                where = [
                    name
                    for name, (low, high) in spans.items()
                    if any(pattern.search(line) for line in lines[low - 1 : high])
                ]
                if where:
                    # Every function that contains the asserting literal owns the code: two
                    # tests asserting one sentence are two witnesses, not one file-level blur.
                    owners[code] = (tuple(f"{relative}::{name}" for name in where), "nodeid")
                else:
                    # The literal sits outside every test function (a module-level assert, a
                    # helper): the file is the smallest honest owner.
                    owners[code] = ((relative,), "file")
    cache.mkdir(parents=True, exist_ok=True)
    cached.write_text(
        json.dumps({"key": key, "owners": [[c, list(o), k] for c, (o, k) in owners.items()]}),
        encoding="utf-8",
    )
    return owners


def _spans(text: str) -> dict[str, tuple[int, int]]:
    """Top-level test functions: name -> (first line, last line) in the file."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    found: dict[str, tuple[int, int]] = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
            "test"
        ):
            found[node.name] = (node.lineno, node.end_lineno or node.lineno)
    return found


def declarations(tests: Sequence[Path]) -> dict[str, str]:
    """file -> the reason it is exempt. A declaration without a reason exempts nothing.

    Read from `tokenize` COMMENT tokens, not from the file's text: a *string* documenting the
    syntax (this tool's own test file has one) is not a declaration, and a regex over raw text
    exempted all 19 of those tests on the first run — a declaration must be a comment by someone
    who meant it.
    """
    declared: dict[str, str] = {}
    for base in tests:
        for path in sorted(base.rglob("test_*.py")):
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for token in _comments(text):
                match = DECLARED.search(token)
                if match:
                    declared[_relative(path, base)] = f"{match.group(1)}: {match.group(2).strip()}"
                    break
    return declared


def _comments(text: str) -> list[str]:
    """Every real comment in a source file, in order."""
    import io
    import tokenize

    found: list[str] = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                found.append(token.string)
    except (tokenize.TokenError, IndentationError):
        return found
    return found


def collect(
    tests: Sequence[Path], cache: Path, *, refresh: bool = False
) -> tuple[list[str], float]:
    """Every nodeid in the tree. The denominator is measured, never guessed."""
    stored = cache / "collected.json"
    if stored.is_file() and not refresh:
        document = json.loads(stored.read_text(encoding="utf-8"))
        if document.get("roots") == [str(one) for one in tests]:
            return list(document["nodeids"]), float(document.get("seconds", 0.0))
    began = time.monotonic()
    ran = proc.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            *[str(one.relative_to(ROOT) if one.is_relative_to(ROOT) else one) for one in tests],
        ],
        cwd=ROOT,
        timeout=900,
    )
    nodeids = [
        line.strip()
        for line in ran.output.splitlines()
        if "::" in line and not line.startswith(("=", "_", " "))
    ]
    seconds = time.monotonic() - began
    if not nodeids:
        raise Missing(
            "collection",
            f"pytest collected nothing from {[str(one) for one in tests]} (exit {ran.code})",
            "uv run python -m pytest backend/tests scripts/tests harness/tests --collect-only -q",
        )
    cache.mkdir(parents=True, exist_ok=True)
    stored.write_text(
        json.dumps(
            {
                "at": datetime.now(UTC).isoformat(timespec="seconds"),
                "roots": [str(one) for one in tests],
                "seconds": round(seconds, 2),
                "nodeids": nodeids,
            }
        ),
        encoding="utf-8",
    )
    return nodeids, seconds


def read_collected(path: Path) -> list[str]:
    """The cached nodeids, or nothing. A cache that cannot be read is not a zero."""
    if not path.is_file():
        return []
    try:
        return list(json.loads(path.read_text(encoding="utf-8")).get("nodeids", ()))
    except (json.JSONDecodeError, OSError):
        return []


def _relative(path: Path, base: Path) -> str:
    """A path as a nodeid spells it: relative to the repo, or to the test root given."""
    if path.is_relative_to(ROOT):
        return path.relative_to(ROOT).as_posix()
    return path.relative_to(base).as_posix() if path.is_relative_to(base) else path.name


def kill_maps_in(directory: Path) -> list[Path]:
    """The kill maps in a directory, by the shape a kill map has (never by its file name).

    The corpus, the collection cache and a memory report may sit in the same directory; reading
    one of those as a kill map would report a missing signal that is not missing.

    *Which* files are candidates is `kill_map.maps`' question: it owns the layout (a map sits at
    the module's own path, so three `plan.py` files are three maps) and it keeps one document per
    module, so a cache that still holds a stem-keyed map beside its replacement counts the module
    once. The shape stays checked here.
    """
    found: list[Path] = []
    for path in kill_map.maps(directory):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(document, dict) and "mutants" in document and "module" in document:
            found.append(path)
    return found
