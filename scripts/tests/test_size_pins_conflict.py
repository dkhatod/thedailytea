"""size_pins.py refuses conflict markers in the pin test or budget table, writing nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import size_pins  # noqa: E402  # pyrefly: ignore[missing-import]

BUDGETS = "scripts/size_budgets.json"
TEST_REL = "scripts/tests/test_check_sizes_write_tree.py"


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "root"
    (root / "scripts/tests").mkdir(parents=True)
    (root / BUDGETS).write_text("{}\n", encoding="utf-8")
    pin = size_pins.pin([])
    table = size_pins.table_pin({})
    (root / TEST_REL).write_text(
        f'PINNED_ROWS_50 = "{pin}"\nPINNED_WRITTEN_50 = "{pin}"\nPINNED_BUDGETS = "{table}"\n',
        encoding="utf-8",
    )
    assert size_pins.run(root, write=False) == 0
    return root


@pytest.mark.parametrize("rel", [TEST_REL, BUDGETS])
@pytest.mark.parametrize("write", [False, True])
def test_conflict_markers_refuse_and_write_nothing(
    tmp_path: Path, rel: str, write: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _root(tmp_path)
    current = (root / rel).read_text(encoding="utf-8")
    if rel == TEST_REL:
        current = current.replace(size_pins.pin([]), "a" * 64)
    (root / rel).write_text(
        f"<<<<<<< HEAD\n{current}=======\n{current}>>>>>>> lane/b\n", encoding="utf-8"
    )
    before = {p: (root / p).read_bytes() for p in (BUDGETS, TEST_REL)}

    assert size_pins.run(root, write=write) == 2
    err = capsys.readouterr().err
    assert "conflict markers" in err and rel in err
    assert {p: (root / p).read_bytes() for p in (BUDGETS, TEST_REL)} == before
