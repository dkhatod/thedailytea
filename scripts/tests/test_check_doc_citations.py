"""A doc's `path.py:NN` pointer must still name code that lives there.

Module splits moved code out of `reads.py` and `editions.py`, and the docs kept pointing at the
old file and the old line numbers: a citation that reads as evidence and proves nothing. The
sweep is `scripts/check_doc_citations.py`; this file is its gate, and it runs in `verify-fast`
because the rot arrives with a code move, not with a doc edit.

The durable form is the file plus the symbol — `repositories/read_state.py::forget` — so a later
split that moves the symbol fails here instead of quieting down. A bare line range still gets the
two mechanical checks (the file resolves, the range exists), which is all a number can be held to.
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
        "check_doc_citations_under_test", ROOT / "scripts" / "check_doc_citations.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # Registered before the body runs: a module that resolves its own annotations (the sweep's
    # `Finding` is a dataclass) looks itself up in `sys.modules`.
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


def test_every_citation_in_the_tree_points_at_code_that_is_there(check: Any) -> None:
    """The gate: the tree's own citations, today."""
    findings = check.scan(ROOT)
    assert not findings, "\n".join(check.format(findings))


def test_the_gate_itself_is_green_on_this_tree(check: Any) -> None:
    """`main()`, not `scan()`: the entry point a lane and `make quick` actually run.

    The floor lives in `main()`, so a blinded sweep whose `scan` still returns no findings made
    `make quick` print green on the tree where `make doc-citations` refused: quick ran `scan` and
    the gate ran `main`. This test runs the gate, so quick cannot be green where the gate is red.
    `main()` is asked for its exit code, not its prose: 0 is the only pass, and both `2` (below a
    floor) and `1` (a finding) fail here.
    """
    assert check.main() == 0


def test_the_sweep_reads_the_tree(check: Any) -> None:
    """Positive control: a collector that finds nothing is green forever, and worthless.

    The count is a floor, not a census: an edit that adds citations only raises it, and a wrong
    root, suffix or regex drops it to zero and fails here instead of passing quietly.
    """
    assert check.seen(ROOT) > 400


def test_a_citation_on_a_root_page_is_read_and_a_phantom_there_is_a_finding(
    check: Any, tmp_path: Path
) -> None:
    """The root is where a door lives, so a citation there is read: `README.md` and the two beside.

    The sweep read `docs/` and `scripts/` only, so a `Makefile::<target>` on a root page was a link
    a reader copies and nobody compares -- the same blind spot the mention gate had, one syntax
    over. Both halves are asserted on one tree: the root page is read at all, and a target it names
    that the Makefile does not define is named as the finding rather than skipped.
    """
    write(tmp_path, "Makefile", ".PHONY: verify-fast\nverify-fast:\n\t@echo fast\n")
    write(tmp_path, "README.md", "# The repo\n\n`Makefile::verify-turbo` is the fast gate.\n")
    (finding,) = check.scan(tmp_path)
    assert finding.doc == "README.md" and finding.line == 3, finding
    assert finding.problem == "no such target", finding
    assert check.seen(tmp_path) == 1, "the root page was not read at all"


def test_a_citation_with_no_file_is_a_finding(check: Any, tmp_path: Path) -> None:
    doc(tmp_path, "the reads (`repositories/gone.py:12`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "missing file"
    assert finding.cited == "repositories/gone.py:12"


def test_a_range_past_the_end_of_the_file_is_a_finding(check: Any, tmp_path: Path) -> None:
    write(tmp_path, "backend/app/services/tiny.py", "a = 1\nb = 2\n")
    doc(tmp_path, "the pair (`services/tiny.py:1-40`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "range past the file"


def test_a_symbol_that_left_the_module_is_a_finding(check: Any, tmp_path: Path) -> None:
    """The split this guard exists for: `reads.py` still exists, `forget` does not live in it."""
    write(
        tmp_path,
        "backend/app/repositories/read_state.py",
        "class ReadState:\n    def forget(self):\n",
    )
    write(tmp_path, "backend/app/repositories/reads.py", "class ReadRepository:\n    pass\n")
    doc(tmp_path, "the clears (`repositories/reads.py::forget`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "no such symbol"
    assert finding.cited == "repositories/reads.py::forget"


def test_a_bare_file_name_that_names_two_files_is_a_finding(check: Any, tmp_path: Path) -> None:
    """`reads.py` alone once meant four files; a pointer a reader cannot follow is not one."""
    write(tmp_path, "backend/app/api/reads.py", "x = 1\n")
    write(tmp_path, "backend/app/services/reads.py", "y = 1\n")
    doc(tmp_path, "the route (`reads.py:1`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "ambiguous file"


def test_a_symbol_named_only_in_a_docstring_is_a_finding(check: Any, tmp_path: Path) -> None:
    """A file that talks about `forget` while the method lives next door still proves nothing."""
    write(
        tmp_path,
        "backend/app/repositories/reads.py",
        'class ReadRepository:\n    """The clears moved to read_state, which holds `forget`."""\n',
    )
    doc(tmp_path, "the clears (`repositories/reads.py::forget`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "no such symbol"


def test_a_citation_that_holds_is_no_finding(check: Any, tmp_path: Path) -> None:
    """Positive control: the sweep can report nothing, so a green tree means something."""
    write(
        tmp_path,
        "backend/app/repositories/read_state.py",
        "class ReadState:\n    def forget(self):\n",
    )
    doc(tmp_path, "the clears (`repositories/read_state.py::forget`, `read_state.py:2`, `:1`)")
    assert check.scan(tmp_path) == []


# --- the Makefile is cited as a target, not as a line range ----------------------------------


MAKEFILE = "verify-fast:\n\tuv run pytest -q\nverify-docs:\n\tuv run python scripts/x.py\n"


def test_a_makefile_target_that_exists_is_no_finding(check: Any, tmp_path: Path) -> None:
    """The durable form for the one file everybody cites: a name you can type."""
    write(tmp_path, "Makefile", MAKEFILE)
    doc(tmp_path, "it runs (`Makefile::verify-fast`)")
    assert check.scan(tmp_path) == []


def test_a_makefile_target_that_does_not_exist_is_a_finding(check: Any, tmp_path: Path) -> None:
    """The whole point: `Makefile:3` read as `verify-fast` for months at a setup recipe."""
    write(tmp_path, "Makefile", MAKEFILE)
    doc(tmp_path, "it runs (`Makefile::verify-turbo`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem == "no such target", finding.problem
    assert finding.cited == "Makefile::verify-turbo"


def test_a_makefile_line_range_is_fragile_and_says_so(check: Any, tmp_path: Path) -> None:
    """A line number on a file every lane edits rots on the next insertion, so it is a finding."""
    write(tmp_path, "Makefile", MAKEFILE)
    doc(tmp_path, "it runs (`Makefile:1`)")
    (finding,) = check.scan(tmp_path)
    assert finding.problem.startswith("fragile"), finding.problem
    assert "Makefile::verify-fast" in finding.problem, finding.problem


def test_a_guard_string_is_a_mention_not_a_citation(check: Any, tmp_path: Path) -> None:
    """`Makefile::SCOPED_STATIC::uv run ruff` names a *variable* and a command, not a target:
    reading it as one turned the catalogue's own guard strings into findings."""
    write(
        tmp_path,
        "Makefile",
        "SCOPED_STATIC = uv run ruff check $(1)\nverify-static:\n\t$(call SCOPED_STATIC,x)\n",
    )
    write(
        tmp_path,
        "scripts/sabotage_catalogue.py",
        'GUARD = "Makefile::SCOPED_STATIC::uv run ruff"\n',
    )
    assert check.scan(tmp_path) == []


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

    `flow/pour.py` is a doc's shorthand, resolved by basename, and it must stay no finding. A page
    outside the records keeps the old leniency, so the rule did not quietly turn every prose
    `something.py` in `docs/` into a citation: only a written location is held to being one.
    """
    write(tmp_path, "backend/app/curated/flow/pour.py", "x = 1\n")
    doc(tmp_path, "the pour (`flow/pour.py`) and `backend/app/core/sources/names.py`")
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


def test_the_ledger_never_outlives_the_document_or_the_absence_it_licenses(check: Any) -> None:
    """The debt may only shrink, and it may not be spent twice.

    Two ways an entry goes bad, both silent without this test: the doc stops saying the path (the
    licence is now a spare key), or the path is written again (the entry licenses a phantom that is
    no longer here). Either way the entry is false and has to leave the ledger.
    """
    stale = []
    for relative, cited in check.BARE_PATH_LEDGER:
        text = (ROOT / relative).read_text(encoding="utf-8", errors="replace")
        if cited not in text:
            stale.append(f"{relative} no longer says {cited}")
        if (ROOT / cited).is_file():
            stale.append(f"{cited} exists again, so {relative} needs no licence for it")
    assert not stale, "\n".join(stale)
