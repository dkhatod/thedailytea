"""Red-row legibility for floor and verify-changed failures.

The floor row printed `verify-changed: static red after N s` with no failing sub-check and
`verify-changed: base ...` for a derived red. These witnesses pin the static sub-check
classifier, the derived-red summary priority, bounded child diagnostics and nodeid dedupe.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

BASE_LINE = "verify-changed: base abc1234 - given by --base\n"
STATIC_RED_LINE = (
    "verify-changed: static red after 10.0 s — "
    "the suite is not run until the static stage is green\n"
)
MAKE_ERROR = "make: *** [Makefile:371: verify-static-changed] Error 1\n"

STATIC_CASES = [
    (
        "census tests",
        "FAILED scripts/tests/test_tool_inventory.py::test_x - AssertionError: 1 != 2\n"
        "E   AssertionError: 1 != 2\n",
        "test_tool_inventory.py::test_x",
    ),
    (
        "doc headings",
        'docs/x.md: heading removed with no replacement: "Lost"\n'
        "doc-headings: 1 heading(s) removed with no replacement — 1 of 2 tracked doc(s)"
        " compared against base (abc1234)\n",
        "heading removed with no replacement",
    ),
    (
        "doc freshness",
        "docs/x.md: EXPIRED — verified 2026-01-01, docs/y.md moved 2026-06-01 (40 d ago)\n"
        "  re-read the page against that file, then set `verified: 2026-12-25`; or delete"
        " the page\n"
        "doc-freshness: 1 page(s) past the 30-day window — 1 doc(s) verified, 1 expired,"
        " 0 unverified, 0 partly expired, measured 2026-12-25\n",
        "docs/x.md: EXPIRED",
    ),
    (
        "doc citations",
        "docs/x.md:12  scripts/gone.py  — no such file\n"
        "\n2 citations name code that is not there (docs`5 whole paths read). Write the file"
        " and the symbol, or `Makefile::target`.\n",
        "2 citations name code that is not there",
    ),
    (
        "vocab",
        "vocabulary: 426 files · 72 claims · 1 red(s)\n"
        "  RED docs/x.md:3 `make nope` — no such target; did you mean `make who`?\n",
        "RED docs/x.md:3",
    ),
    (
        "reachable",
        "reachable: dead.module is live but not pinned\nreachable-source: 1 red\n",
        "reachable: dead.module",
    ),
    (
        "ruff check",
        "scripts/x.py:2:8: F401 [*] `os` imported but unused\nFound 1 error.\n",
        "scripts/x.py:2:8: F401",
    ),
    (
        "ruff check",
        "F401 [*] `os` imported but unused\n --> scripts/x.py:2:8\n  |\n2 | import os\n"
        "\nFound 1 error.\n",
        "scripts/x.py:2:8",
    ),
    (
        "ruff format",
        "Would reformat: scripts/x.py\n1 file would be reformatted\n",
        "Would reformat: scripts/x.py",
    ),
    (
        "pyrefly",
        "ERROR Returned type `str` is not assignable to declared return type\n"
        "  --> backend/app/x.py:12:5\n",
        "Returned type",
    ),
    (
        "pyrefly",
        "backend/app/x.py:12:5: error: Invalid assignment\n",
        "backend/app/x.py:12:5",
    ),
    (
        "sizes",
        "size: scripts/x.py: 704 lines, over budget 700\n"
        "size: 1 file(s) over budget / over ceiling in source mode — integration records the"
        " merged budget\n",
        "scripts/x.py: 704 lines",
    ),
    (
        "comments",
        "comments: scripts/x.py:4: unmarked comment added: # todo\n"
        "  fix: delete it, or mark the constraint '# why: <reason> · <owner>'\n"
        "comments: 1 unmarked comment(s) added since abc\n",
        "unmarked comment added",
    ),
    (
        "contracts",
        "import-contracts: 1 introduced, 0 pre-existing, 0 fixed"
        " (uv run lint-imports exit 1, base exit 0)\n"
        "  INTRODUCED:\n    script -> seed\n"
        "import-contracts: FAIL — this diff breaks 1 contract row(s) the base at abc keeps\n",
        "import-contracts: FAIL",
    ),
    (
        "vulture",
        "::error title=vulture @60 ratchet::1 new dead-code finding(s) vs"
        " backend/vulture_baseline.txt:\n"
        "NEW backend/app/x.py:1: unused function 'dead'\n",
        "new dead-code finding",
    ),
]

MARKERS = {
    "scripts/check_doc_headings.py": ("heading removed with no replacement",),
    "scripts/check_doc_freshness.py": ("doc-freshness: ", "EXPIRED"),
    "scripts/check_doc_citations.py": ("citations name code that is not there",),
    "scripts/vocab.py": ("RED {claim.page}:{claim.line}",),
    "scripts/derive_gate.py": (
        "reachable-source:",
        "reachable: ",
        "over budget",
        "outside every size scope",
    ),
    "scripts/vulture_ratchet.py": (
        "vulture @60 ratchet:",
        "title=vulture @60 ratchet",
    ),
    "scripts/check_comments.py": ("unmarked comment added", "comments: "),
    "scripts/import_contracts.py": ("import-contracts: FAIL", "import-contracts: RED"),
    "Makefile": (
        "scripts/tests/test_tool_inventory.py",
        "scripts/tests/test_explain_targets.py",
        "harness/tests/test_primitive_duplication.py",
    ),
}


@pytest.mark.parametrize(("label", "child", "needle"), STATIC_CASES)
def test_static_red_row_names_the_failing_subcheck(
    tmp_path: Path, label: str, child: str, needle: str
) -> None:
    output = BASE_LINE + child + STATIC_RED_LINE + MAKE_ERROR
    assert len(land_rows.static_red_detail(output)) <= 2, output

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(1, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    assert f"static: {label}:" in detail, detail
    assert needle in detail, detail
    assert all(len(line) <= 220 for line in detail.splitlines()), detail


def test_classifier_markers_are_pinned_to_their_owner_scripts() -> None:
    root = SCRIPTS.parent
    for rel, markers in MARKERS.items():
        text = (root / rel).read_text(encoding="utf-8")
        for marker in markers:
            assert marker in text, (rel, marker)


def test_derived_red_owner_tests_row_is_chosen_over_the_base_line(tmp_path: Path) -> None:
    output = (
        BASE_LINE
        + "verify-changed: derived check uv run python scripts/size_pins.py --check — red,"
        " exit 1 · 2.0 s\n"
        + "verify-changed: derived red — exit 1 (the check's own code, not make's); the suite"
        " is not run until derived checks are green; deferred: none\n"
    )

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(1, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    first = detail.splitlines()[0]
    assert first.startswith("verify-changed: derived red"), detail
    assert "verify-changed: base" not in first, detail
    assert "derived: derived check" in detail, detail
    assert "derived: derived red" in detail, detail
    assert len(first) <= 180, detail


def test_exit_one_owner_tests_prints_bounded_child_diagnostic_and_nodeids(
    tmp_path: Path,
) -> None:
    output = (
        "verify-changed: base abc1234 - given\n"
        "FAILED scripts/tests/test_view.py::test_x - AssertionError: 412 == 413\n"
        "E   AssertionError: 412 == 413\n"
        "verify-changed: red, exit 1 (make's code, not a count) · 0 passed, 1 failed,"
        " 0 skipped · static 1.0 s + tests 2.0 s = 3.0 s\n"
    )

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(1, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    assert detail.splitlines()[0].startswith("verify-changed: red, exit 1")
    assert "red: scripts/tests/test_view.py::test_x" in detail, detail
    assert "assertion: AssertionError: 412 == 413" in detail, detail
    assert all(len(line) <= 220 for line in detail.splitlines()), detail


def test_red_detail_dedupes_repeated_nodeid_assertion_and_static_lines() -> None:
    output = (
        "FAILED scripts/tests/test_view.py::test_x - boom\n"
        "FAILED scripts/tests/test_view.py::test_x - boom\n"
        "E   AssertionError: boom\n"
        "E   AssertionError: boom\n"
        "Would reformat: scripts/x.py\n"
        "Would reformat: scripts/x.py\n" + STATIC_RED_LINE + MAKE_ERROR
    )
    detail = land_rows.red_detail(output)
    assert detail.count("red: scripts/tests/test_view.py::test_x") == 1, detail
    assert detail.count("assertion: AssertionError: boom") == 1, detail
    assert detail.count("static: ruff format: Would reformat: scripts/x.py") == 1, detail


def test_matched_static_and_derived_lines_redact_secret_values() -> None:
    comments = land_rows.static_red_detail(
        "comments: scripts/x.py:4: unmarked comment added: # token=abc123 Bearer xyz\n" + MAKE_ERROR
    )
    assert comments[0].startswith("static: comments: scripts/x.py:4:"), comments
    assert "static: comments: comments:" not in comments[0], comments
    assert "token=abc123" not in comments[0] and "Bearer xyz" not in comments[0], comments
    assert "token=***" in comments[0] and "Bearer ***" in comments[0], comments

    ruff = land_rows.static_red_detail(
        "scripts/y.py:2:8: F401 api_key=zzz imported but unused\n" + MAKE_ERROR
    )
    assert "api_key=zzz" not in ruff[0] and "api_key=***" in ruff[0], ruff

    detail = land_rows.red_detail(
        "verify-changed: derived check cmd --token=derivedsecret — red, exit 1 · 0.1 s\n"
        "verify-changed: derived red — exit 1; token=derivedsecret\n"
    )
    assert "derivedsecret" not in detail, detail
    assert detail.count("derived: derived check") == 1, detail
    assert detail.count("derived: derived red") == 1, detail
    assert detail.count("token=***") == 2, detail


def test_non_fatal_doc_freshness_stale_pointer_does_not_mask_a_failing_static_check() -> None:
    output = (
        "docs/testing-visibility.md: STALE — verified 2026-12-25, tools/test_visibility/ moved"
        " 2026-12-26 (0 d ago)\n"
        "  re-read the page against that file, then set `verified: 2026-12-26`; or delete"
        " the page\n"
        "doc-freshness: look here, 1 page(s) to re-read — 21 doc(s) verified, 0 expired, 0"
        " unverified, 0 partly expired, measured 2026-12-26\n"
        "comments: scripts/x.py:4: unmarked comment added: # todo\n"
        "  fix: delete it, or mark the constraint '# why: <reason> · <owner>'\n"
        "comments: 1 unmarked comment(s) added since abc\n" + STATIC_RED_LINE + MAKE_ERROR
    )
    lines = land_rows.static_red_detail(output)
    assert len(lines) == 1, lines
    assert lines[0].startswith("static: comments: scripts/x.py:4:"), lines
    assert "doc freshness" not in lines[0], lines


def test_static_red_detail_falls_back_without_logging_raw_output() -> None:
    output = (
        "starting\n"
        "observer: noise\n"
        "mystery diagnostic line one\n"
        "mystery diagnostic line two token=abc123\n" + STATIC_RED_LINE + MAKE_ERROR
    )
    lines = land_rows.static_red_detail(output)
    assert len(lines) == 1, lines
    assert lines[0].startswith("static: verify-static-changed exited 1:"), lines
    assert "mystery diagnostic line two" in lines[0], lines
    assert "\n" not in lines[0]
    assert "token=abc123" not in lines[0], lines
    assert "token=***" in lines[0], lines
    assert len(lines[0]) <= 216, lines
