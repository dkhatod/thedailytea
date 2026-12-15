"""Read the validity axis: what a test asserts that is no longer true.

`test_value.py` judges whether a test proves anything; this module reads the four things a value
model cannot see, and returns one `Citation` per reason. It only *reads* the tree - judging,
ranking and printing live in `test_health.py`, the same split `value_signals.py` and
`test_value.py` keep, so a reader can tell a measurement from an opinion by the file it is in.

    stale-golden   a module constant pinned with `pytest.approx` that is the *mean* of a declared
                   sample, when the pin is tighter than one draw's own standard error (sd/sqrt(n)).
                   Re-derived from the same samples the report prints a band, not one number.
    orphaned       an import from `app.` that resolves to no module or name, or an HTTP path not
                   in `openapi.json`: the docs' citation checker, pointed at tests.
    never-killed   `test-value`'s `unproven` rows the lake does not name as failing.
    aged-fixture   a dated corpus day pinned in a module-level constant, older than the fixture
                   lifetime, with no `expires:` in its comment block.

A reader returns an empty list when nothing is wrong; it never raises for absent data. What each
one cannot see is stated in `test_health.py`'s report and in docs/test-value.md, not hidden here.
"""

from __future__ import annotations

import ast
import re
import statistics
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # a string annotation: a reader never imports the judge at runtime
    import test_value  # pyrefly: ignore[missing-import]

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

#: Same lifetime as `harness/quarantine.toml` (`MAX_DAYS`): a month is the longest a captured
#: fixture may be pinned without a new decision. Policy, not measurement — the report says so.
LIFETIME_DAYS = 30
DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")
EXPIRES = re.compile(r"expires:\s*(20\d\d-\d\d-\d\d)")
PROVENANCE = re.compile(r"provenance|captured|recorded|measured|re-?pinned", re.IGNORECASE)
MEANISH = re.compile(r"MEAN|AVG")
VERBS = frozenset({"get", "post", "put", "patch", "delete", "request", "head", "options"})
SIGNALS = ("stale-golden", "orphaned", "never-killed", "aged-fixture")


@dataclass(frozen=True)
class Citation:
    """One reason a test is not trustworthy today. `line` is where the tree says it."""

    nodeid: str
    signal: str
    detail: str
    line: int = 0


# --- stale golden: a mean pinned as one number -----------------------------------------------


def _floats(node: ast.expr) -> list[float] | None:
    """The float literals of a mapping or sequence, in source order; None when it holds none."""
    values = node.values if isinstance(node, ast.Dict) else getattr(node, "elts", ())
    found = [
        float(value.value)
        for value in values
        if isinstance(value, ast.Constant) and isinstance(value.value, (int, float))
    ]
    return found if found else None


def _abs_tolerance(call: ast.Call) -> float:
    """`abs=` when written; `rel=` as a conservative stand-in; pytest's 1e-6 default."""
    for keyword in call.keywords:
        if (
            keyword.arg in {"abs", "rel"}
            and isinstance(keyword.value, ast.Constant)
            and isinstance(keyword.value.value, (int, float))
        ):
            return float(keyword.value.value)
    return 1e-6


def stale_goldens(rel: str, tree: ast.Module) -> list[Citation]:
    """A pinned value that is the *mean* of a spread, or of a single unstated sample.

    Two shapes, one lie: one number stands in for a distribution, so re-deriving it from the
    same data gives a band, not that number. A pin of one *observation* is left alone — the
    composition is deterministic, so an exact value is a determinism claim, not a mean.
    """
    constants: dict[str, float] = {}
    samples: dict[str, list[float]] = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, float):
            constants[target.id] = node.value.value
        found = _floats(node.value)
        if found and len(found) > 1:
            samples[target.id] = found
    spans = _test_spans(tree)
    found_again: list[Citation] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        if node.func.attr != "approx" or not node.args or len(node.args) > 1:
            continue
        pinned = node.args[0]
        if not isinstance(pinned, ast.Name) or pinned.id not in constants:
            continue
        value, tol = constants[pinned.id], _abs_tolerance(node)
        match = next(
            (
                (name, values)
                for name, values in samples.items()
                if abs(statistics.fmean(values) - value) <= 5e-3
            ),
            None,
        )
        if match:
            name, values = match
            n = len(values)
            error = statistics.stdev(values) / n**0.5
            if error <= 10 * max(tol, 1e-6):
                continue  # reproducible to the pin: a band would say nothing more
            detail = (
                f"{pinned.id} = {value:.5g} is the mean of {name} (n={n}, span "
                f"{min(values):.3f}..{max(values):.3f}) but is pinned ±{tol:g}; one draw's own "
                f"standard error is {error:.3f} ({error / max(tol, 1e-6):.0f}x the pin). A band "
                f"re-derived from those {n} samples: "
                f"{value - 2 * error:.3f}..{value + 2 * error:.3f}"
            )
        elif MEANISH.search(pinned.id) and 0.0 <= value <= 1.0:
            detail = (
                f"{pinned.id} = {value:.5g} is a mean with no n and no band in this module: one "
                "composition run recorded it. Re-derive it from the corpus and assert the band"
            )
        else:
            continue
        found_again.append(
            Citation(_owner(rel, spans, node.lineno), "stale-golden", detail, node.lineno)
        )
    return found_again


# --- orphaned: a citation that no longer resolves ---------------------------------------------


def _top_names(path: Path) -> set[str] | None:
    """Module-level names, or None when the module is gone. Type aliases count (`type X = …`)."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return None
    names: set[str] = set()

    def scan(body: Iterable[ast.stmt]) -> None:
        for node in body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                names.update(t.id for t in node.targets if isinstance(t, ast.Name))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
            elif isinstance(node, ast.ImportFrom):
                names.update(alias.asname or alias.name for alias in node.names)
            elif isinstance(node, ast.Import):
                names.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
            elif hasattr(ast, "TypeAlias") and isinstance(node, ast.TypeAlias):
                names.add(node.name.id)
            elif isinstance(node, ast.If | ast.Try):
                scan(node.body + node.orelse)
                for handler in getattr(node, "handlers", ()):
                    scan(handler.body)

    scan(tree.body)
    return names


def module_names(app: Path) -> Callable[[str], set[str] | None]:
    """`app.x.y` -> its module-level names, or None when the file does not exist. Cached."""
    cache: dict[str, set[str] | None] = {}

    def resolve(module: str) -> set[str] | None:
        if module not in cache:
            base = app.parent / Path(*module.split("."))
            for candidate in (base.with_suffix(".py"), base / "__init__.py"):
                if candidate.is_file():
                    cache[module] = _top_names(candidate)
                    break
            else:
                cache[module] = None
        return cache[module]

    return resolve


def _segments(path: str) -> list[str] | None:
    """A route literal's segments, or None when the string is not a route."""
    path = path.split("?")[0]
    if not (path.startswith("/") and ("/v1/" in path or path.startswith("/api/"))):
        return None
    return [one for one in path.split("/") if one]


def _route_ok(path: str, routes: Sequence[Sequence[str]]) -> bool:
    mine = _segments(path)
    if mine is None:
        return True
    for theirs in routes:
        if len(mine) == len(theirs) and all(
            one == other or "{" in one or "{" in other
            for one, other in zip(mine, theirs, strict=True)
        ):
            return True
    return False


def _request_template(call: ast.Call) -> str | None:
    """The path of `client.get(...)`, with an f-string's fields written `{}`."""
    if not call.args or not isinstance(call.func, ast.Attribute) or call.func.attr not in VERBS:
        return None
    first = call.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return first.value
    if isinstance(first, ast.JoinedStr):
        return "".join(
            "{}" if isinstance(part, ast.FormattedValue) else str(getattr(part, "value", ""))
            for part in first.values
        )
    return None


def orphans(
    rel: str,
    tree: ast.Module,
    names: Callable[[str], set[str] | None],
    routes: Sequence[Sequence[str]],
) -> list[Citation]:
    """Imports from `app.` that resolve to nothing, and HTTP paths not in `openapi.json`."""
    spans = _test_spans(tree)
    found: list[Citation] = []

    def cite(lineno: int, detail: str) -> None:
        found.append(Citation(_owner(rel, spans, lineno), "orphaned", detail, lineno))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app."):
            defined = names(node.module)
            if defined is None:
                cite(node.lineno, f"module gone: {node.module}")
                continue
            for alias in node.names:
                missing = (
                    alias.name != "*"
                    and alias.name not in defined
                    and names(f"{node.module}.{alias.name}") is None
                )
                if missing:
                    cite(node.lineno, f"{node.module}.{alias.name} is not defined there")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("app.") and names(alias.name) is None:
                    cite(node.lineno, f"module gone: {alias.name}")
        elif isinstance(node, ast.Call):
            path = _request_template(node)
            if path is not None and not _route_ok(path, routes):
                cite(node.lineno, f"route not in openapi.json: {path}")
    return found


# --- aged fixture: a date whose provenance has expired ----------------------------------------


def _comment_block(lines: Sequence[str], lineno: int) -> str:
    """The contiguous `#` comment block immediately above line `lineno` (1-based)."""
    collected: list[str] = []
    index = lineno - 2
    while index >= 0 and lines[index].lstrip().startswith("#"):
        collected.append(lines[index])
        index -= 1
    return "\n".join(reversed(collected))


def aged_fixtures(
    rel: str, tree: ast.Module, source: str, today: date, lifetime: int
) -> list[Citation]:
    """Dated corpus days pinned in a module-level constant, and what their comments state.

    A test *body* may hold a date as input; only a module-level constant is a pin, and only a
    pin is a fixture. The constant's comment block carries provenance and lifetime, or it does
    not — the citation says which.
    """
    lines = source.splitlines()
    spans = _test_spans(tree)
    found: list[Citation] = []
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        segment = ast.get_source_segment(source, node.value) or ""
        days = sorted(set(DATE.findall(segment)))
        if not days:
            continue
        block = _comment_block(lines, node.lineno)
        expiry = EXPIRES.search(block)
        expires_on = "" if expiry is None else expiry.group(1)
        lapsed = bool(expires_on) and date.fromisoformat(expires_on) < today
        aged = [one for one in days if (today - date.fromisoformat(one)).days > lifetime]
        if expiry and not lapsed:
            continue  # a stated lifetime that has not run out settles the pin
        if not aged and not lapsed:
            continue
        oldest = min(days, key=date.fromisoformat)
        age = (today - date.fromisoformat(oldest)).days
        said = (
            f"provenance {'stated' if PROVENANCE.search(block) else 'absent'}, "
            f"lifetime {'stated' if expiry else 'absent'}"
        )
        if lapsed:
            detail = f"{target.id} pins {len(days)} day(s); expires {expires_on} is past ({said})"
        else:
            detail = (
                f"{target.id} pins {len(days)} day(s), oldest {oldest} "
                f"({age} d > {lifetime} d); {said}"
            )
        found.append(Citation(_owner(rel, spans, node.lineno), "aged-fixture", detail, node.lineno))
    return found


# --- never-killed: unproven by the value model, unnamed by the lake ---------------------------


def never_killed(rows: dict[str, test_value.Row]) -> list[Citation]:
    """`unproven` rows the lake does not name as ever failing.

    `unmeasured` is never accused: no kill map covers its module, and blindness is not a verdict.
    A single recorded run reads `unknown` in the flake map, so "the lake names no failure" is the
    claim — not "it has never failed".
    """
    found: list[Citation] = []
    for nodeid, row in sorted(rows.items()):
        if row.klass != "unproven":
            continue
        failed = row.flake.endswith("failed") and not row.flake.startswith("0/")
        if failed:
            continue
        lake = "no failure named" if row.flake == "unknown" else row.flake
        found.append(
            Citation(
                nodeid,
                "never-killed",
                f"no mutant dies only for it and the lake says {lake} (cost "
                f"{'unknown' if row.seconds is None else f'{row.seconds:.1f}s'})",
            )
        )
    return found


def _test_spans(tree: ast.Module) -> dict[str, tuple[int, int]]:
    return {
        node.name: (node.lineno, node.end_lineno or node.lineno)
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test")
    }


def _owner(rel: str, spans: dict[str, tuple[int, int]], lineno: int) -> str:
    """The test function a line falls inside, else the file — never a whole-file blur."""
    for name, (low, high) in spans.items():
        if low <= lineno <= high:
            return f"{rel}::{name}"
    return rel
