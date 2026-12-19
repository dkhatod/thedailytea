"""A record that writes a whole path names a file that exists -- and its licences are pinned.

ADR-0095 specified the one resolver at `backend/app/core/sources/names.py`. Nobody ever wrote that
file, and the citation sweep read past it for a month: `_walk` yielded a citation only when a `:NN`
or a `::symbol` followed it, so a doc could write a whole location and have it checked by nothing.

The rule lives in `scripts/check_doc_citations.py`, which already owns "a doc's path points at code
that is there", so these tests live beside its gate and not in it: the sweep's own test file is at
its recorded size, and this rule is the thing that grew.

The ledger of absences is data (`scripts/doc_path_ledger.json`) and it may only **shrink**. Two
tests hold that, in both directions, because one alone is a green light: a pin without a walk lets a
ledger entry outlive the citation it licenses, and a walk without a pin lets a lane add a phantom
and its licence in the same commit and never show anybody the debt it just grew.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_sweep() -> Any:
    """`scripts/check_doc_citations.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "check_doc_citations_whole_paths", ROOT / "scripts" / "check_doc_citations.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def check() -> Any:
    return load_sweep()


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def doc(root: Path, line: str) -> None:
    write(root, "docs/adr/0001-a-record.md", f"# A record\n\n{line}\n")


# --- a record that writes a whole path is read even with no line and no symbol -------------------
#
# ADR-0095 specified the one resolver at `backend/app/core/sources/names.py`. Nobody ever wrote that
# file -- the resolver is `curated/contracts/facts.py::source_display_name` -- and the sweep read
# past it for a month, because `_walk` yielded a citation only when a `:NN` or a `::symbol` followed
# it. A lane following the ADR to that path found nothing and had to decide whether the ADR or the
# tree was wrong. The four tests below pin the two halves of the repaired rule: the whole path is
# read where a decision is recorded, and the shorthand beside it stays as lenient as it was.


def test_a_whole_path_in_a_decision_record_is_read_and_a_phantom_is_a_finding(
    check: Any, tmp_path: Path
) -> None:
    """The regression: ADR-0095's line, in the form that made it invisible."""
    write(tmp_path, "backend/app/curated/contracts/facts.py", "def source_display_name(): ...\n")
    doc(tmp_path, "# backend/app/core/sources/names.py  — the one resolver")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "missing file", finding
    assert finding.cited == "backend/app/core/sources/names.py", finding
    assert finding.line == 3, finding


def test_a_whole_path_in_an_operator_page_is_read_too(check: Any, tmp_path: Path) -> None:
    """`docs/harness/` is where an operator follows a path today, not a date: same rule."""
    write(tmp_path, "docs/harness/HOWTO-tooling.md", "# Tools\n\nrun `backend/app/tools/gone.py`\n")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "missing file", finding
    assert finding.doc == "docs/harness/HOWTO-tooling.md", finding


def test_the_whole_path_rule_reads_a_record_and_not_a_shorthand(check: Any, tmp_path: Path) -> None:
    """Positive control for scope, both halves on one tree.

    `flow/pour/pour.py` is a doc's shorthand, resolved by basename, and must stay no finding. A page
    outside the records keeps the old leniency, so the rule did not quietly turn every prose
    `something.py` in `docs/` into a citation: only a written location is held to being one.
    """
    write(tmp_path, "backend/app/curated/flow/pour/pour.py", "x = 1\n")
    doc(tmp_path, "the pour (`flow/pour/pour.py`) and `backend/app/core/sources/names.py`")
    write(
        tmp_path, "docs/notes.md", "# Notes\n\nthe resolver (`backend/app/core/sources/names.py`)\n"
    )
    findings = check.scan(tmp_path)
    assert [one.cited for one in findings] == ["backend/app/core/sources/names.py"], findings


def test_the_whole_path_reader_prints_its_count(check: Any) -> None:
    """A rule that reads nothing is green, so the count a skip would zero is asserted."""
    counted = check.read(ROOT)
    assert counted["docs/adr/"] > 200, counted
    assert set(counted) == set(check.RECORD_TREES), counted


#: The debt on 16 Dec, when the rule first read the tree: 40 absences in 18 ADRs, plus 14
#: files deliberately deleted by the S2 backend cutover (ADR-0088 am.09) whose accepted ADRs
#: still record them. The S3 cutover (ADR-0088 am.38) deleted the legacy composer, its tests and
#: its fixtures, adding 31 distinct whole-path citations across the ADRs that recorded them: the
#: accepted decisions stay, the files they measured are gone. A number, not a recount, because a
#: pin that recomputes itself pins nothing: a lane that adds a phantom path and its licence in
#: one commit leaves every other test in this file green.
LEDGER_LENGTH = 85


def test_the_ledger_length_is_pinned(check: Any) -> None:
    """The debt may not grow quietly: a licence is a decision, and a decision costs a reviewer."""
    assert len(check.BARE_PATH_LEDGER) == LEDGER_LENGTH, (
        f"the ledger holds {len(check.BARE_PATH_LEDGER)} licences, pinned at {LEDGER_LENGTH}: "
        "a new one is a phantom this change is choosing to keep, and the number is the only thing "
        "that says so. Fix the path, or raise the pin in a commit that argues for the absence."
    )


def test_every_licence_licenses_a_whole_path_the_sweep_still_reads(check: Any) -> None:
    """The other direction: a licence with no citation under it is a spare key.

    Read from `_walk`, not from the doc's text: an entry whose path still appears on a line the
    sweep no longer reads -- a `:NN` citation that resolves, a line inside a fence it skips -- would
    pass a substring test while licensing nothing at all. The walk is what `_check` consults, so a
    key it does not produce is dead the moment it is written.
    """
    walked = {
        (one.relative_to(ROOT).as_posix(), match.group(0))
        for one, _number, match in check._walk(ROOT)
        if match.re is check.FULL_PATH
    }
    spare = sorted(set(check.BARE_PATH_LEDGER) - walked)
    assert not spare, f"licences the sweep no longer reads: {spare}"
    returned = sorted(path for _doc, path in check.BARE_PATH_LEDGER if (ROOT / path).is_file())
    assert not returned, (
        f"these paths exist again, so their licences are false: {returned} "
        "-- drop the entry, the doc now names a file that is there"
    )
