"""One parser for test identity (`harness/core/ids.py`).

What the parser has to get right is the thing twenty-one files each re-derived:

- where the file ends and the test begins (`::`), and that this is the *last* separator, not the
  first: a parametrised id carries its parameters verbatim, braces, spaces and `::` included;
- that a file alone names no test at all, which is how pytest reports a collection error;
- that pytest's own short summary is a source of node ids, not something to re-regex per tool.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load(name: str):
    """Load harness/core/<name>.py by path.

    `harness/bin/harness.py` shadows the `harness` package as soon as any test puts
    `harness/bin` on sys.path -- `import harness` then finds that file, not the package
    (13 Dec: a full `pytest harness/tests` could not import `harness.core`). Loading by
    path keeps the primitive testable without depending on sys.path order. The structural
    fix is to move `tdt_test_visibility` out of `bin/` so `bin/` never needs the path.
    """
    import importlib.util as _ilu

    path = REPO / "harness" / "core" / f"{name}.py"
    spec = _ilu.spec_from_file_location(f"harness_core_{name}", path)
    # Two statements, not one `and`: pyrefly narrows on each assert, not across a conjunction.
    assert spec is not None, path
    assert spec.loader is not None, path
    module = _ilu.module_from_spec(spec)
    sys.modules.setdefault(f"harness_core_{name}", module)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(REPO))

ids = _load("ids")


def test_a_nodeid_splits_into_its_file_its_classes_and_its_name() -> None:
    ident = ids.parse("backend/tests/test_a.py::TestDesk::test_one")

    assert ident.file == "backend/tests/test_a.py"
    assert ident.classes == ("TestDesk",)
    assert ident.name == "test_one"
    assert ident.address == "TestDesk::test_one"


def test_a_top_level_test_has_no_class() -> None:
    ident = ids.parse("backend/tests/test_a.py::test_one")

    assert ident.classes == ()
    assert ident.address == "test_one"


def test_parameters_are_kept_verbatim_even_when_they_contain_a_separator() -> None:
    """`test_one[1-a::b - x]` is one test: splitting on every `::` would make it three."""
    ident = ids.parse("backend/tests/test_a.py::TestDesk::test_one[1-a::b - x]")

    assert ident.classes == ("TestDesk",)
    assert ident.name == "test_one[1-a::b - x]"
    assert ident.address == "TestDesk::test_one[1-a::b - x]"


def test_a_file_alone_names_no_test() -> None:
    ident = ids.parse("backend/tests/test_a.py")

    assert (ident.file, ident.classes, ident.name, ident.address) == (
        "backend/tests/test_a.py",
        (),
        "",
        "",
    )


def test_the_file_is_everything_before_the_first_separator() -> None:
    assert ids.file_of("backend/tests/test_a.py::TestDesk::test_one[1]") == (
        "backend/tests/test_a.py"
    )
    assert ids.file_of("Makefile::SCOPED_STATIC::make x") == "Makefile"


def test_pytests_short_summary_names_the_nodeids_and_the_bare_files_alike() -> None:
    output = (
        "FAILED backend/tests/test_a.py::TestDesk::test_one[1-a::b] - assert 0\n"
        "ERROR backend/tests/test_b.py - TypeError: fixture gone\n"
        "1 failed, 1 error in 2.0s\n"
    )

    spotted = ids.spotted_nodeids(output)

    assert spotted == [
        "backend/tests/test_a.py::TestDesk::test_one[1-a::b]",
        "backend/tests/test_b.py",
    ]
    assert [one for one in spotted if ids.parse(one).address], "only one names a test"
