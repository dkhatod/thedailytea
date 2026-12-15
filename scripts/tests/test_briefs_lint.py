"""The briefs gate: a brief that says what it predicts, or says it predicts nothing.

`harness-local/` is not versioned, so this file is the versioned half of a local tool. Where the
manager checkout is absent (CI, a fresh clone) the whole module skips with that reason; where it is
present every rule below is proven **failing before it is proven passing**, because a gate nobody
has seen go red is a gate that might be matching anything.

Four ways a claims gate could look right and be useless, each with its test:
1. **It accepts prose.** A brief with neither form must be red and the message must name the file.
2. **Only one form works.** The `## CLAIMS` block and the `Predicts nothing (reason: …)` line are
   both green, separately, and a brief carrying both is red — it cannot predict nothing and
   something.
3. **A row it cannot score passes.** No confidence, a confidence outside 0-1, a missing falsifier,
   a non-date expiry, zero rows and four rows are each red.
4. **A green over an empty set.** A directory with no briefs exits 2 (`measured nothing`), not 0.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LINT = ROOT / "harness-local" / "agent-workflow" / "briefs" / "lint.py"

if not LINT.exists():
    pytest.skip(
        "harness-local/ is not versioned: the briefs gate lives only in a manager checkout",
        allow_module_level=True,
    )

_spec = importlib.util.spec_from_file_location("briefs_lint", LINT)
assert _spec is not None and _spec.loader is not None
briefs_lint = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(briefs_lint)

BASE = """> **Standard:** `docs/harness/HEAD.md`

# A brief under test

Measured: the same input twice, `wc -c` on both.

## Proof
the run named below, before and after.

Budget: 5 min. Claim the files with `make lanes`, work in a worktree.
"""

BLOCK = (
    "\n## CLAIMS\n\n"
    "- the gate names every brief with neither form · 0.9 · "
    "a brief with neither form that exits 0 · 2026-12-21\n"
)
OPT_OUT = "\nPredicts nothing (reason: this brief measures a parser, not a product).\n"


def _defects(text: str) -> list[str]:
    return briefs_lint.claims_defects(text)


# --- 1. prose is not a claim ---------------------------------------------------------------


def test_a_brief_with_neither_form_is_red_and_says_what_is_missing() -> None:
    defects = _defects(BASE)
    assert len(defects) == 1
    assert "## CLAIMS" in defects[0]
    assert "Predicts nothing (reason: …)" in defects[0]


def test_the_gate_names_the_file_it_failed(tmp_path: pathlib.Path, capsys) -> None:
    (tmp_path / "naked.md").write_text(BASE, encoding="utf-8")
    assert _lint_dir(tmp_path) == 1
    assert "naked.md: no `## CLAIMS` block" in capsys.readouterr().out


# --- 2. two forms, and never both ----------------------------------------------------------


def test_the_claims_block_alone_is_green() -> None:
    assert _defects(BASE + BLOCK) == []


def test_the_opt_out_line_alone_is_green() -> None:
    assert _defects(BASE + OPT_OUT) == []


def test_both_forms_together_is_red() -> None:
    defects = _defects(BASE + BLOCK + OPT_OUT)
    assert len(defects) == 1
    assert "cannot predict nothing and something" in defects[0]


def test_an_opt_out_with_no_reason_is_red() -> None:
    defects = _defects(BASE + "\nPredicts nothing (reason: )\n")
    assert len(defects) == 1
    assert "no reason" in defects[0]


def test_the_opt_out_twice_is_red() -> None:
    defects = _defects(BASE + OPT_OUT + OPT_OUT)
    assert len(defects) == 1
    assert "one line, once" in defects[0]


# --- 3. every row must be scoreable ---------------------------------------------------------


@pytest.mark.parametrize(
    "row, expected",
    [
        ("a claim · 0.8 · a run · ", "is not YYYY-MM-DD"),
        ("a claim · nope · a run · 2026-12-21", "is not a number"),
        ("a claim · 1.4 · a run · 2026-12-21", "outside 0-1"),
        ("a claim · 0.8 ·  · 2026-12-21", "no falsifier"),
        ("a claim · 0.8 · a run", "not 4"),
        ("· 0.8 · a run · 2026-12-21", "no claim"),
    ],
)
def test_a_row_the_register_could_not_score_is_red(row: str, expected: str) -> None:
    defects = _defects(BASE + f"\n## CLAIMS\n\n- {row}\n")
    assert any(expected in defect for defect in defects), defects


def test_zero_rows_under_the_heading_is_prose_not_a_block() -> None:
    defects = _defects(BASE + "\n## CLAIMS\n")
    assert len(defects) == 1
    assert "carries 0 row(s)" in defects[0]


def test_four_rows_is_over_the_cap() -> None:
    rows = "".join(f"- claim {n} · 0.5 · refuted by {n} · 2026-12-21\n" for n in range(4))
    defects = _defects(BASE + "\n## CLAIMS\n\n" + rows)
    assert len(defects) == 1
    assert "carries 4 row(s)" in defects[0]


def test_three_rows_is_inside_the_cap() -> None:
    rows = "".join(f"- claim {n} · 0.5 · refuted by {n} · 2026-12-21\n" for n in range(3))
    assert _defects(BASE + "\n## CLAIMS\n\n" + rows) == []


def test_a_fenced_example_is_not_a_claim() -> None:
    """A brief that documents the shape must not be read as making a claim: the first brief to
    explain the gate would otherwise fail it, and the fix would be to stop explaining it."""
    fenced = "```text\n## CLAIMS\n- not a claim · nope · nothing · later\n```\n"
    assert len(_defects(BASE + fenced)) == 1  # fenced only: still nothing said
    assert _defects(BASE + fenced + OPT_OUT) == []
    assert _defects(BASE + fenced + BLOCK) == []


def test_the_heading_ends_at_the_next_section() -> None:
    text = BASE + BLOCK + "\n## Proof, again\n\n- not a claim · nope · nothing · 2026-12-21\n"
    assert _defects(text) == []


# --- 4. a green over an empty set -----------------------------------------------------------


def test_a_directory_with_no_briefs_is_measured_nothing_not_green(
    tmp_path: pathlib.Path, capsys
) -> None:
    _scaffold(tmp_path)
    assert _lint_dir(tmp_path) == 2
    assert "measured nothing" in capsys.readouterr().out


def _scaffold(root: pathlib.Path) -> None:
    """The read-first docs and the exempt names, so only the briefs under test decide the code."""
    for name in briefs_lint.READ_FIRST:
        (root / name).write_text("> **Standard:** itself\n", encoding="utf-8")
    for name in briefs_lint.NOT_A_BRIEF:
        path = root / name
        if not path.exists():
            path.write_text("# exempt\n", encoding="utf-8")


def _lint_dir(root: pathlib.Path) -> int:
    _scaffold(root)
    return briefs_lint.main(root)
