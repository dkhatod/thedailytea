"""`impact` (``make impact`` / ``make impact-base``), case by case.

The known-good baseline is a small checkout that declares its own ``[visibility]`` topology, because
the graph reads that table and a tree that declares nothing gets an empty graph. Every case writes
its target module and its consumer from the same variables, so the label is the consumer it wrote --
not a sentence typed next to the plot. The cases are the ones that actually bit on 15 Dec: a plain
import chain, a conftest, a deletion, a dynamic import, a module loaded by path, a module nothing
imports, an empty selection, and a consumer more than ``MAX_TEST_DEPTH`` edges from a hub.

**An answer is half a contract; its consumer is the other half.** `empty-selection-is-not-a-pass`
labels both renderings of one selection: the sentence ``report_base`` prints (``contains``) and the
fallback ``verify-changed`` takes instead of running nothing (``caller``, read by
``observe._caller`` with a green stub runner, so only the decision can vary). A label that pinned
only the sentence would be green on a page whose gate treated emptiness as a pass.

**Three of these label the ladder, so read the label's date, not the code's.** Until the evening of
15 Dec a `conftest.py` and a deletion each forced a whole-suite fallback (`conftest: conftest.py`,
`deletion: app/old.py is gone`). The `impact` lane then made both attributable -- R1: a conftest
covers every test under it, a changed test file runs itself, and a helper pytest loads from the
importing file's own directory is a real `sys.path[0]` edge; R2: a deletion selects the tests that
reach its named importers. The question this file had to answer is whether the new path is as loud
as the old one. It is: a fallback printed one line and ran the suite; an attribution names the rule
that chose the tests in the verdict line (`by pytest (conftest covers 4 test file(s) under it)`),
prints the depth cap's cost beside it, and `scripts/verify_changed.py` repeats the rule in both its
selected-N-of-M line and its receipt. So the labels moved to the new contract rather than the gate
moving back, and every affected case now names its rule in ``contains`` -- a case that stops
announcing its rule goes red, not quietly green.
"""

from __future__ import annotations

import sys
from pathlib import Path

from harness.scenarios.cases import Case

if str(Path(__file__).resolve().parents[1] / "bin") not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tools.test_visibility.selector import _is_test_file
from tools.test_visibility.selector_closure import LOAD_SITES, MAX_TEST_DEPTH

#: The checkout's own declaration: which directories are sys.path roots and which can hold an
#: importer. Written as data because the library refuses to guess (see its ``Layout``); a case that
#: forgot ``tests`` would measure an empty graph and call it a counterexample.
VISIBILITY = """[tool.tdt.visibility]
path_roots = ["", "app/", "backend/", "plugins/"]
scan_roots = ["app", "backend", "plugins", "tests"]
"""

CORE = "app/core.py"
CORE_TEST = "tests/test_core.py"
OLD = "app/old.py"
OLD_TEST = "tests/test_old.py"
CONFTEST = "conftest.py"
HUB = "app/hub.py"
DEEP_TEST = "tests/test_depth.py"
#: R1's hardest rung: a test loads a sibling helper from its own directory (`sys.path[0]`), so the
#: bare name `factories` is a real edge to `tests/factories.py` and no package path spells it. The
#: helper is the *only* consumer of `app/factory.py`, so a graph that cannot resolve the bare name
#: reports `app/factory.py` as exercised by nobody.
FACTORY = "app/factory.py"
HELPER = "tests/factories.py"
HELPER_TEST = "tests/test_factories.py"
#: The empty-selection pair: `UNREACHED` has one importer, that importer has none, and no test
#: reaches either -- so a change here is *attributed* and reaches nothing. `app/y.py`'s consumer
#: must be in the baseline, not the mutation: a mutation that added the importer would add *two*
#: changed files, and the new one would be blind (`no importer:`), which is the fallback case.
UNREACHED = "app/unreached.py"
UNREACHED_USER = "app/unreached_user.py"

#: The loader declared in LOAD_SITES, and one concrete plugin package built from that row: the
#: glob's `*` segments become one desk, and the row's `needs` file sits beside the folder.
LOAD_SITE = LOAD_SITES[0]
_PLUGIN_PARTS = LOAD_SITE.glob.split("/")
_PLUGIN_FOLDER = "/".join("demo" if part == "*" else part for part in _PLUGIN_PARTS[:-1])
LOADED = f"{_PLUGIN_FOLDER}/{_PLUGIN_PARTS[-1]}"
LOADED_NEEDS = f"{'/'.join(_PLUGIN_FOLDER.split('/')[:-1])}/{LOAD_SITE.needs}"

#: `MAX_TEST_DEPTH + 1` edges from the test to the hub: one file per edge, each importing the next.
STEPS = [f"app/step{number}.py" for number in range(1, MAX_TEST_DEPTH + 1)]


def _module(rel: str) -> str:
    """The dotted name an importer writes for this file."""
    return rel[: -len(".py")].replace("/", ".")


def _imports(rel: str, symbol: str) -> str:
    return f"from {_module(rel)} import {symbol}\n"


def _baseline() -> dict[str, str]:
    """The known-good tree each mutation is applied over: one import chain, one deletion pair,
    one deep chain, and the loader the load-site row names."""
    files = {
        "pyproject.toml": VISIBILITY,
        "app/__init__.py": "",
        CORE: "def value():\n    return 1\n",
        CORE_TEST: _imports(CORE, "value") + "\n\ndef test_value():\n    assert value() == 1\n",
        OLD: "OLD = 1\n",
        OLD_TEST: _imports(OLD, "OLD") + "\n\ndef test_old():\n    assert OLD == 1\n",
        CONFTEST: "import sys\n",
        HUB: "H = 1\n",
        FACTORY: "def build():\n    return 1\n",
        HELPER: _imports(FACTORY, "build"),
        UNREACHED: "U = 1\n",
        UNREACHED_USER: _imports(UNREACHED, "U"),
        # The bare name is the point: `sys.path[0]` is the test's own directory, so python and
        # pytest both resolve `factories` to `tests/factories.py` -- and a resolver that did not
        # know that rule would miss the edge that makes FACTORY attributable.
        HELPER_TEST: (
            "from factories import build\n\n\ndef test_build():\n    assert build() == 1\n"
        ),
    }
    files[DEEP_TEST] = _imports(STEPS[0], "H") + "\n\ndef test_h():\n    assert H == 1\n"
    for index, step in enumerate(STEPS):
        downstream = STEPS[index + 1] if index + 1 < len(STEPS) else HUB
        files[step] = _imports(downstream, "H")
    files[LOAD_SITE.loader] = "def load(path):\n    return path\n"
    return files


BASELINE = _baseline()

#: Every test file in the baseline, by the predicate the selector itself uses -- so a root
#: `conftest.py`'s expected coverage cannot disagree with the rung that computes it.
BASELINE_TESTS = tuple(sorted(path for path in BASELINE if _is_test_file(path)))


def _select(
    name: str,
    mutation: str,
    files: dict[str, str],
    *,
    items: tuple[str, ...] | None = None,
    contains: tuple[str, ...] = (),
    caller: tuple[str, ...] = (),
    fallback: str | None = None,
) -> Case:
    """A `--base` case: the selection, or the fallback that says why there is not one."""
    expect: dict[str, object] = {}
    if items is not None:
        expect["items"] = items
    if contains:
        expect["contains"] = contains
    if caller:
        expect["caller"] = caller
    if fallback is not None:
        expect["fallback"] = fallback
    return Case(name, mutation, files, {"sweep": "impact", "mode": "select"}, expect)


def _report(
    name: str,
    mutation: str,
    files: dict[str, str],
    rel: str,
    *,
    items: tuple[str, ...] = (),
    contains: tuple[str, ...] = (),
) -> Case:
    """A FILE case: fan-in, the tests that reach it, and the sentence a reader acts on."""
    return Case(
        name,
        mutation,
        files,
        {"sweep": "impact", "mode": "file", "file": rel},
        {"items": items, "contains": contains},
    )


def _plain_import() -> Case:
    lib, test = "app/lib.py", "tests/test_lib.py"
    files = {
        lib: "def thing():\n    return 2\n",
        test: _imports(lib, "thing") + "\n\ndef test_thing():\n    assert thing() == 2\n",
    }
    return _select("plain-import-chain", f"{test} imports {lib}", files, items=(test,))


def _conftest() -> Case:
    """R1: a root `conftest.py` is the suite by another name, and the rule says so.

    Before R1 this printed `conftest: conftest.py` and handed the whole suite back. The selection is
    the same set of tests either way -- a root conftest is loaded for every test -- so the named
    rule is as safe as the fallback *and* tells the reader which rule chose the tests. `pytest`
    scopes a conftest to the directory subtree (measured 15 Dec: a `pytest_collection_modifyitems`
    in `tests/conftest.py` emptied `tests/` and left `backend/tests/` collected), which is what
    makes "under it" the whole suite at the root and a precise subtree one directory down.
    """
    return _select(
        "conftest-covers-the-tests-under-it",
        "conftest.py edited: pytest loads it for every test under it, no import statement does",
        {CONFTEST: "import sys\nimport os\n"},
        items=BASELINE_TESTS,
        contains=(f"pytest (conftest covers {len(BASELINE_TESTS)} test file(s) under it)",),
    )


def _deletion_report() -> Case:
    return _report(
        "deletion-name-its-importers",
        "before the deletion, the deleted path's importer is the answer to `make impact FILE=`",
        {},
        OLD,
        items=(OLD_TEST,),
        contains=("fan-in 1",),
    )


def _deletion_select() -> Case:
    """R2: the statements that named the deleted path name the files that now break.

    Before R2 this printed `deletion: app/old.py is gone` over the whole suite. The import
    statement survives the removal, so the graph names `tests/test_old.py`: one test for one
    deletion. `removed 1:` stays in the output because an ACMR diff cannot show a removal, and the
    rule names itself so a reader knows a deletion rung chose this.
    """
    return Case(
        "deletion-selects-the-tests-that-import-it",
        f"{OLD} deleted: an ACMR diff cannot see a removal, so the importers name the breakage",
        {},
        {"sweep": "impact", "mode": "select"},
        {
            "items": (OLD_TEST,),
            "contains": (f"removed 1: {OLD}", "deletion (1 importer(s) named it)"),
        },
        remove=(OLD,),
    )


def _dynamic() -> Case:
    dyn, test = "app/dyn.py", "tests/test_dyn.py"
    files = {
        dyn: "VALUE = 1\n",
        test: (
            "import importlib\n\n"
            "VALUE = getattr(importlib.import_module('app.dyn'), 'VALUE')\n\n"
            "def test_value():\n    assert VALUE == 1\n"
        ),
    }
    return _select(
        "dynamic-import-falls-back",
        "a module bound through importlib is invisible to a static AST, so the graph must say so",
        files,
        fallback=f"no importer: nothing static reaches {dyn}",
    )


def _loaded_by_path_select() -> Case:
    files = {LOADED: "def run():\n    pass\n", LOADED_NEEDS: 'id = "demo"\n'}
    return _select(
        "load-site-falls-back",
        f"{LOADED} is opened by path per LOAD_SITES, so no import edge exists to select on",
        files,
        fallback=f"load site: {LOADED} is opened by path",
    )


def _loaded_by_path_report() -> Case:
    files = {LOADED: "def run():\n    pass\n", LOADED_NEEDS: 'id = "demo"\n'}
    return _report(
        "load-site-is-declared",
        "the same file read alone: fan-in is 0 as an import and 1 as a declared path consumer",
        files,
        LOADED,
        contains=("declared load site", LOAD_SITE.loader, "loaded by path"),
    )


def _loaded_by_a_test_helper() -> Case:
    """R1's `sys.path[0]` edge: the changed file's only consumer is a helper pytest loads.

    `app/factory.py` is imported by `tests/factories.py`, and the only thing that imports *the
    helper* is `from factories import build` -- a bare name no package path spells, resolved
    because python (and pytest's prepend import mode) puts the importing file's own directory first
    on `sys.path`. Without that edge a change here read as "exercised by nobody" and the page said
    nothing was left unattributed. The rung is `imports` and the case pins the word, because the
    directory-superset helper rule would also select this test and would hide the lost edge.
    """
    return _select(
        "only-consumer-is-a-pytest-loaded-helper",
        f"{FACTORY} changed; {HELPER} imports it, and only a bare-name import names {HELPER}",
        {FACTORY: "def build():\n    return 2\n"},
        items=(HELPER_TEST,),
        contains=("by imports",),
    )


def _nothing_imports() -> Case:
    cold = "app/cold.py"
    return _select(
        "nothing-imports-falls-back",
        f"{cold} has no static importer: its only consumer may be a subprocess or nobody",
        {cold: "COLD = 1\n"},
        fallback=f"no importer: nothing static reaches {cold}",
    )


def _empty_selection() -> Case:
    """The one shape that reaches `report_base`'s last sentence, and the caller that acts on it.

    `app/unreached.py` is imported by `app/unreached_user.py` and nothing imports the user: every
    changed file is attributed (`by imports`), so no fallback is printed -- and no test reaches
    either file, so the selection is empty. That is the only path to "an empty selection is not a
    pass", and it had no case: the *safety* was proven downstream (`verify_changed.py` falls back
    on `not tests`, `scripts/tests/test_verify_changed.py`), while the *sentence* was not, so a page
    that printed a green for an empty selection would have passed every label here.

    Both halves are labelled, because either alone is the wrong claim: `contains` pins the line a
    lane reads, and `caller` pins what the gate does with it -- the whole suite, never a short
    green. `items: ()` is the third: a selection that named a test here would be a red, and so
    would a fallback line (`fallback` is omitted, which `run.judge` counts as "no fallback").
    """
    return _select(
        "empty-selection-is-not-a-pass",
        f"{UNREACHED} is imported by {UNREACHED_USER}; no test reaches either one",
        {UNREACHED: "U = 2\n"},
        items=(),
        contains=("by imports", "nothing is left unattributed", "an empty selection is not a pass"),
        caller=(
            "fell back to the whole suite",
            "empty selection: no test reaches these files through an import",
        ),
    )


def _depth_cap() -> Case:
    return _select(
        "depth-cap-is-reported",
        f"{DEEP_TEST} is {MAX_TEST_DEPTH + 1} import edges from {HUB}: past the cap, never silent",
        {HUB: "H = 1\nMORE = 2\n"},
        items=(),
        contains=("cap hit:", DEEP_TEST),
    )


def _package_init() -> Case:
    package, mod, test = "app/pkg/__init__.py", "app/pkg/mod.py", "tests/test_pkg.py"
    files = {
        package: "VALUE = 1\n",
        mod: _imports(package, "VALUE"),
        test: _imports(mod, "VALUE") + "\n\ndef test_value():\n    assert VALUE == 1\n",
    }
    return _select(
        "package-init-is-attributed",
        "a package __init__.py has no sound name to prefilter on; the prefilter hole hid 13 of 50",
        files,
        items=(test,),
    )


def _package_init_report() -> Case:
    package, mod, test = "app/pkg/__init__.py", "app/pkg/mod.py", "tests/test_pkg.py"
    files = {
        package: "VALUE = 1\n",
        mod: _imports(package, "VALUE"),
        test: _imports(mod, "VALUE") + "\n\ndef test_value():\n    assert VALUE == 1\n",
    }
    fan_in = ", ".join(sorted((mod, test)))
    return _report(
        "package-init-fan-in-is-not-zero",
        "the same hole read alone: `fan-in 0` was printed for packages half the tree used",
        files,
        package,
        items=(test,),
        contains=(f"fan-in 2: {fan_in}",),
    )


def _typing_only() -> Case:
    typed, test = "app/typed.py", "tests/test_typed.py"
    files = {
        typed: "X = 1\n",
        test: (
            "from typing import TYPE_CHECKING\n\n"
            "if TYPE_CHECKING:\n"
            "    from app.typed import X\n\n"
            "def test_x():\n    assert True\n"
        ),
    }
    return _report(
        "typing-only-has-no-runtime-consumer",
        "a TYPE_CHECKING import is a real edge and not a runtime consumer; the reader needs both",
        files,
        typed,
        items=(test,),
        contains=("fan-in 1 (1 typing-only)", "no runtime consumer"),
    )


def _relative_import() -> Case:
    package, sibling, user, test = (
        "app/rel/__init__.py",
        "app/rel/sibling.py",
        "app/rel/user.py",
        "tests/test_rel.py",
    )
    files = {
        package: "",
        sibling: "S = 1\n",
        user: "from .sibling import S\n",
        test: _imports(user, "S") + "\n\ndef test_s():\n    assert S == 1\n",
    }
    return _select(
        "relative-import-is-an-edge",
        "from .sibling import S inside app/rel resolves to app/rel/sibling.py, not to nothing",
        files,
        items=(test,),
    )


def _no_python() -> Case:
    return _select(
        "no-python-changed-is-not-a-pass",
        "a tree identical to its base: nothing was measured, and the page says that",
        {},
        items=(),
        contains=("changed 0 python file(s)", "nothing was measured"),
    )


def _test_only_change() -> Case:
    """R1, and the case that named tonight's defect before it was fixed: a test is a leaf.

    Nothing has to import the changed file -- it *is* the runnable unit -- so the reverse closure
    can never see it, and this case used to label the empty selection as the honest answer. Six of
    the 30 commits the `impact` lane measured were test-only, so the label was wrong and the graph
    was right: pytest runs a changed test file by name, and the rung says which rule did it.
    """
    changed = _imports(CORE, "value") + "\n\ndef test_value():\n    assert value() == 1\n"
    changed += "\n\ndef test_more():\n    assert value() == 1\n"
    return _select(
        "changed-test-file-runs-itself",
        "only a test changed: nothing imports a leaf, so pytest runs the changed file by name",
        {CORE_TEST: changed},
        items=(CORE_TEST,),
        contains=("pytest (1 changed test file(s) run themselves)",),
    )


CASES: tuple[Case, ...] = (
    _plain_import(),
    _conftest(),
    _deletion_report(),
    _deletion_select(),
    _dynamic(),
    _loaded_by_path_select(),
    _loaded_by_path_report(),
    _nothing_imports(),
    _empty_selection(),
    _depth_cap(),
    _package_init(),
    _package_init_report(),
    _typing_only(),
    _relative_import(),
    _loaded_by_a_test_helper(),
    _no_python(),
    _test_only_change(),
)
