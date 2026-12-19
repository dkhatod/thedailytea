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
# `REPO` first: `harness/bin/harness.py` shadows the `harness` package whenever `harness/bin`
# precedes the root on sys.path (13 Dec, and `test_explain.py`'s import order). The static import
# is also the edge `scripts/impact.py` reads: loading by path left this test out of the selection
# for a change to `harness/core/ids.py` (impact-recall false negative, `bool@73#0`).
sys.path.insert(0, str(REPO))

from harness.core import ids  # noqa: E402  # pyrefly: ignore[missing-import] - after REPO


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
