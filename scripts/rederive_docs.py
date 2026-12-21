"""The generated pins `scripts/rederive.py` rewrites: sizes, ADRs, concepts, inventory.

Each writer owns one file (or pair) and answers `--check` first: exit 0 means the committed copy
matches the tree and nothing is written; exit 1 means drift, so `--write` rewrites it and a
second `--check` catches a writer that cannot satisfy its own check; any other exit names it, 2.

**Order.** `size_pins` runs first: it compares the merged budget table with the tree and refuses a
raise before anything else rewrites a file. `adr_index`, `concepts` and `scripts_inventory`
rewrite their own tracked outputs.

`PATHS` is the files these writers own (budgets, their pin test), `rederive.DOC_PINS`:
`land_train.DERIVED` merges it so a train resolves a conflict on one to `--ours` and re-derives.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core.rederive_step import step as _step  # noqa: E402 # pyrefly: ignore[missing-import]
from scripts_inventory import INVENTORY  # noqa: E402  # pyrefly: ignore[missing-import]

CONCEPTS_WRITER, CONCEPTS_MD = "scripts/concepts.py", "docs/concepts.md"
CONCEPTS_JSON = "scripts/concepts.json"
SIZE_WRITER = "scripts/size_pins.py"
SIZE_BUDGETS = "scripts/size_budgets.json"
SIZE_PINS_TEST = "scripts/tests/test_check_sizes_write_tree.py"
INVENTORY_WRITER = "scripts/scripts_inventory.py"

#: Every path these writers own; the train treats a conflict on one as mechanical.
PATHS = frozenset(
    {
        CONCEPTS_MD,
        CONCEPTS_JSON,
        SIZE_BUDGETS,
        SIZE_PINS_TEST,
        INVENTORY,
    }
)

#: (step name, writer script, paths the writer owns, flags): flags reach check, write and verify.
STEPS: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("size pins", SIZE_WRITER, (SIZE_BUDGETS, SIZE_PINS_TEST), ()),
    ("concepts", CONCEPTS_WRITER, (CONCEPTS_MD, CONCEPTS_JSON), ("--worktree",)),
    ("scripts inventory", INVENTORY_WRITER, (INVENTORY,), ()),
)


def _run(root: Path, say: Callable[[str, str], None], steps: tuple[Any, ...]) -> int:
    return max(
        [_step(root, say, name, script, paths, flags) for name, script, paths, flags in steps]
    )


def run(root: Path, say: Callable[[str, str], None]) -> int:
    """Rewrite every generated pin this module owns."""
    return _run(root, say, STEPS)
