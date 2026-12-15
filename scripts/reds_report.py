"""The reds the suites report, read out of pytest's JUnit XML: the ledger's input, and only that.

`scripts/reds.py` is the record -- the rule a row must satisfy, the verdict it prints, the three
exits. This module is the other side of the comparison, what the run said, so the one thing that
parses XML is a file a reader can hold in their head and the ledger rule never sits next to a
parser. It reads a report and nothing else: no suite is run here and no ledger is opened.

FALSIFIER: hand `discover` a report whose testcase names a module that could not be imported
(`classname=""`, `name="harness.tests.test_x"`); a reader that insists on `file=` drops the worst
red a tree can carry, and `test_a_collection_error_is_a_red_named_by_its_file` reds.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, order=True)
class Red:
    """One failing test, by the suite it ran in and its function name (params stripped)."""

    suite: str
    test: str

    def __str__(self) -> str:
        return f"{self.suite}::{self.test}"


def bare(name: str) -> str:
    """`test_x[arm-1]` -> `test_x`: a cause belongs to the test, not to one parametrised arm."""
    return name.split("[", 1)[0]


def red_of(case: ET.Element) -> Red:
    """The red one testcase names, from whichever of the three shapes pytest wrote.

    1. `file="scripts/tests/test_x.py"` -- a test that ran; the suite is the file's directory.
    2. `classname="scripts.tests.test_x"` -- the same, from the dotted name (pytest here writes
       `classname` and `name` and **no** `file` attribute at all: measured on this repo's report).
    3. `classname="" name="harness.tests.test_capacity"` -- a module that could not even be
       imported (`--continue-on-collection-errors`), named by *file*: a whole tree's red, and the
       one shape a ledger must not have a hole where the worst red is.
    """
    name = case.get("name") or "unknown"
    classname = case.get("classname") or ""
    file = case.get("file") or ""
    if classname and "." in classname:
        return Red(suite=classname.rsplit(".", 1)[0].replace(".", "/"), test=bare(name))
    if not classname and "." in name:
        suite, module = name.rsplit(".", 1)
        return Red(suite=suite.replace(".", "/"), test=f"{module}.py")
    if "/" in file:
        return Red(suite=str(Path(file).parent.as_posix()), test=bare(name))
    return Red(suite=file or classname or "unknown", test=bare(name))


def discover(report: Path) -> set[Red]:
    """The reds in one pytest JUnit report: a `failure`, an `error` or a collection error."""
    # The report is pytest's own output from this tree, never a file from elsewhere: S314's
    # vulnerable-parser warning is about untrusted XML, and this reader is handed our own run.
    tree = ET.parse(report).getroot()  # noqa: S314 - our own run's report, not untrusted input
    found: set[Red] = set()
    for case in tree.iter("testcase"):
        if not any(case.find(tag) is not None for tag in ("failure", "error")):
            continue
        found.add(red_of(case))
    return found
