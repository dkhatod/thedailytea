"""A test that walks the real corpus and composes must compose through the shared cache.

The cost this owns: a day-loop that calls `compose` directly re-pays, per test file and per
`--dist loadfile` worker, a compose that costs 0.1-55 s; `live-2026-11-16` alone is 54.85 s and
32 `test_curated_*.py` files name it (`evidence/corpus-econ/DESIGN.md`). A rule with no teeth is
prose, so this guard reads the tree.

It names the **file, the test and the line** and never a count: a count says "8 problems" and
leaves the reader to `grep`; a name says which file to open.
"""

from __future__ import annotations

import ast
import pathlib

TESTS = pathlib.Path(__file__).resolve().parent
CORPUS_LOADERS = frozenset({"real_day_plans", "_real_days"})
SHARED = "day_page"

#: Days whose compose may stay bare, each with the fact that makes the sharing wrong.
ALLOWED: dict[str, str] = {
    "test_curated_truth_minutes.py::composed_days": (
        'already composed once by a `scope="module"` fixture in that file; routing it through '
        "the shared cache as well would make two owners of one page"
    ),
    "test_curated_crown.py::test_a_small_desk_keeps_the_equal_form_byte_identical": (
        "composes the equal-form counterfactual under a monkeypatched `arrange._search_crowned`, "
        "so a key of (day, style, frame, parameters) would return the same object twice and the "
        "byte-identical assertion would compare a value with itself"
    ),
    "test_curated_crown.py::test_a_crown_stands_only_on_a_page_the_walk_cleared": (
        "the two plans it compares differ only in monkeypatched engine state, which no key can see"
    ),
    "test_curated_crown.py::test_a_crown_never_raises_the_cast_penalty_or_costs_a_passing_spread": (
        "the two plans it compares differ only in monkeypatched engine state, which no key can see"
    ),
    "test_curated_spine.py::test_the_corpus_pages_have_no_band_hole_over_the_limit": (
        "observes the composer through a patched `PageFiller._measure` and asserts on what the "
        "patch collected: measured 4853 measurements on a compose and 0 on a cache hit "
        "(heavy-2026-11-14-desks), so a shared page makes its assertion vacuous"
    ),
    "test_curated_spine_rules.py::_desk_pages": (
        "a generator over the composed pages, read by tests that patch the filler and the crown "
        "pass: a shared page would skip the observation the calling test asserts on, as "
        "test_curated_spine.py measured (4853 measurements on a compose, 0 on a hit)"
    ),
}


def _loops_the_corpus(node: ast.FunctionDef) -> ast.For | None:
    """The first `for ... in real_day_plans()` / `_real_days()` in this function, if any."""
    for inner in ast.walk(node):
        if (
            isinstance(inner, ast.For)
            and isinstance(inner.iter, ast.Call)
            and isinstance(inner.iter.func, ast.Name)
            and inner.iter.func.id in CORPUS_LOADERS
        ):
            return inner
    return None


def _composes(node: ast.AST, name: str) -> ast.Call | None:
    """The first bare call to `name` in this subtree, if any."""
    for inner in ast.walk(node):
        if (
            isinstance(inner, ast.Call)
            and isinstance(inner.func, ast.Name)
            and inner.func.id == name
        ):
            return inner
    return None


def offenders(source: str, module: str) -> list[str]:
    """Every function in `source` that walks the corpus and composes without the shared cache."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.FunctionDef):
            continue
        loop = _loops_the_corpus(node)
        if loop is None:
            continue
        bare = _composes(node, "compose")
        if bare is None:
            continue
        if f"{module}::{node.name}" in ALLOWED:
            continue
        found.append(
            f"{module}::{node.name}: walks the corpus at line {loop.lineno} and calls `compose` "
            f"at line {bare.lineno}; compose it once through `compose_cache.{SHARED}` or add an "
            f"ALLOWED entry saying which fact makes sharing wrong"
        )
    return found


def test_the_guard_names_a_corpus_loop_that_composes_directly() -> None:
    """Positive control: the rule fires, and the message names file, test and line."""
    source = (
        "def test_a_day(compose):\n"
        "    for name, plan, pool in real_day_plans():\n"
        "        compose(style=None, plan=plan)\n"
    )
    found = offenders(source, "test_example.py")
    assert len(found) == 1, found
    assert "test_example.py::test_a_day" in found[0]
    assert "line 2" in found[0] and "line 3" in found[0]


def test_the_guard_passes_a_loop_that_uses_the_shared_cache() -> None:
    """Negative control: the same loop through `day_page` is not an offender."""
    source = (
        "def test_a_day(entry, style):\n"
        "    for entry in real_day_plans():\n"
        "        day_page(entry, style=style)\n"
    )
    assert offenders(source, "test_example.py") == []


def test_the_guard_reads_a_loop_inside_a_helper_too() -> None:
    """A helper is where the loop actually lives twice today: it must be scanned as well."""
    source = (
        "def _days():\n"
        "    for name, plan, pool in _real_days():\n"
        "        compose(style=None, plan=plan)\n"
    )
    found = offenders(source, "test_example.py")
    assert len(found) == 1 and "_days" in found[0]


def test_every_allowlist_entry_names_a_real_test_and_a_reason() -> None:
    """An exemption without a fact, or naming a test that no longer exists, is a dropped thread."""
    for key, reason in ALLOWED.items():
        module, _, function = key.partition("::")
        source = (TESTS / module).read_text()
        tree = ast.parse(source)
        names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        assert function in names, f"{key} names no function in {module}"
        assert len(reason.split()) >= 12, f"{key}'s reason is a label, not a fact: {reason!r}"


def test_no_corpus_test_composes_a_day_without_the_shared_cache() -> None:
    """The rule over the real tree: every offender is named, none is counted."""
    failures: list[str] = []
    for path in sorted(TESTS.glob("test_curated_*.py")):
        source = path.read_text()
        if not any(loader in source for loader in CORPUS_LOADERS):
            continue
        failures.extend(offenders(source, path.name))
    assert not failures, "\n".join(failures)
