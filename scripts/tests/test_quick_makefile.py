"""The Makefile legend `make quick` prints: exit 2 is not a dirty tree.

Split from `test_quick.py` when the legacy-composer cutover's budget sweep found the file at
704 lines > its 700-line ceiling.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_the_makefile_legend_does_not_call_exit_2_a_dirty_tree() -> None:
    """`make quick`'s own banner said `2 = dirty tree`; a dirty tree is reported, never fatal.

    One sentence for both legends: `2 = could not be measured (and no stage is red) — see the
    named stage; 1 = red`.
    """
    text = (REPO / "Makefile").read_text()
    recipe = next(
        line for line in text.splitlines() if "scripts/quick.py" in line and "uv run" in line
    )
    assert "dirty tree" not in recipe, recipe
    assert "could not be measured" in recipe, recipe
    assert "1 = red" in recipe, recipe
