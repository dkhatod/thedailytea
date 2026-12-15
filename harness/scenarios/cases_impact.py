"""`impact` (``make impact`` / ``make impact-base``), case by case.

The known-good baseline is a small checkout that declares its own ``[visibility]`` topology, because
the graph reads that table and a tree that declares nothing gets an empty graph. Every case writes
its target module and its consumer from the same variables, so the label is the consumer it wrote --
not a sentence typed next to the plot. The cases are the ones that actually bit on 15 Dec: a plain
import chain, a conftest, a deletion, a dynamic import, a module loaded by path, a module nothing
imports, and a consumer more than ``MAX_TEST_DEPTH`` edges from a hub.
"""

from __future__ import annotations

import sys
from pathlib import Path

from harness.scenarios.cases import Case

if str(Path(__file__).resolve().parents[1] / "bin") not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tdt_test_visibility.selector_closure import LOAD_SITES, MAX_TEST_DEPTH

#: The checkout's own declaration: which directories are sys.path roots and which can hold an
#: importer. Written as data because the library refuses to guess (see its ``Layout``); a case that
#: forgot ``tests`` would measure an empty graph and call it a counterexample.
VISIBILITY = """[visibility]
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
        "harness/harness.toml": VISIBILITY,
        "app/__init__.py": "",
        CORE: "def value():\n    return 1\n",
        CORE_TEST: _imports(CORE, "value") + "\n\ndef test_value():\n    assert value() == 1\n",
        OLD: "OLD = 1\n",
        OLD_TEST: _imports(OLD, "OLD") + "\n\ndef test_old():\n    assert OLD == 1\n",
        CONFTEST: "import sys\n",
        HUB: "H = 1\n",
    }
    files[DEEP_TEST] = _imports(STEPS[0], "H") + "\n\ndef test_h():\n    assert H == 1\n"
    for index, step in enumerate(STEPS):
        downstream = STEPS[index + 1] if index + 1 < len(STEPS) else HUB
        files[step] = _imports(downstream, "H")
    files[LOAD_SITE.loader] = "def load(path):\n    return path\n"
    return files


BASELINE = _baseline()


def _select(
    name: str,
    mutation: str,
    files: dict[str, str],
    *,
    items: tuple[str, ...] | None = None,
    contains: tuple[str, ...] = (),
    fallback: str | None = None,
) -> Case:
    """A `--base` case: the selection, or the fallback that says why there is not one."""
    expect: dict[str, object] = {}
    if items is not None:
        expect["items"] = items
    if contains:
        expect["contains"] = contains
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
    return _select(
        "conftest-falls-back",
        "conftest.py edited: pytest loads it for every test under it, no import statement does",
        {CONFTEST: "import sys\nimport os\n"},
        fallback=f"conftest: {CONFTEST}",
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
    return Case(
        "deletion-falls-back",
        f"{OLD} deleted: an ACMR diff cannot see a removal, so the whole suite is the floor",
        {},
        {"sweep": "impact", "mode": "select"},
        {"fallback": f"deletion: {OLD} is gone"},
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


def _nothing_imports() -> Case:
    cold = "app/cold.py"
    return _select(
        "nothing-imports-falls-back",
        f"{cold} has no static importer: its only consumer may be a subprocess or nobody",
        {cold: "COLD = 1\n"},
        fallback=f"no importer: nothing static reaches {cold}",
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
    changed = _imports(CORE, "value") + "\n\ndef test_value():\n    assert value() == 1\n"
    changed += "\n\ndef test_more():\n    assert value() == 1\n"
    return _select(
        "test-only-change-is-not-a-pass",
        "only a test changed: the closure has no edge to the test itself, so the empty"
        " selection is said",
        {CORE_TEST: changed},
        items=(),
        contains=("an empty selection is not a pass",),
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
    _depth_cap(),
    _package_init(),
    _package_init_report(),
    _typing_only(),
    _relative_import(),
    _no_python(),
    _test_only_change(),
)
