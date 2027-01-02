"""The generated pins `scripts/rederive.py` rewrites: check, write on drift, verify; 2 refuses."""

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
STYLE_ROWS_WRITER, STYLE_ROWS, KIND_ROWS = (
    "scripts/export_style_rows.py",
    "frontend/src/lib/settingsV5/generated/styleRows.ts",
    "frontend/src/lib/generated/kindPolicy.ts",
)
CURATED_FONTS_WRITER, CURATED_FONTS = (
    "scripts/export_faces.py",
    "frontend/src/lib/curated/curated-fonts.css",
)
CURATED_ASSET_PINS = "frontend/static/fonts/curated/shipped-assets-pins.json"

#: Every path these writers own; the train treats a conflict on one as mechanical.
PATHS = frozenset(
    {
        CONCEPTS_MD,
        CONCEPTS_JSON,
        SIZE_BUDGETS,
        SIZE_PINS_TEST,
        INVENTORY,
        STYLE_ROWS,
        KIND_ROWS,
        CURATED_FONTS,
        CURATED_ASSET_PINS,
    }
)

#: (step name, writer script, paths the writer owns, flags): flags reach check, write and verify.
STEPS: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("size pins", SIZE_WRITER, (SIZE_BUDGETS, SIZE_PINS_TEST), ()),
    ("concepts", CONCEPTS_WRITER, (CONCEPTS_MD, CONCEPTS_JSON), ("--worktree",)),
    ("scripts inventory", INVENTORY_WRITER, (INVENTORY,), ()),
    ("style rows", STYLE_ROWS_WRITER, (STYLE_ROWS, KIND_ROWS), ()),
    ("face css", CURATED_FONTS_WRITER, (CURATED_FONTS, CURATED_ASSET_PINS), ()),
)


def _run(root: Path, say: Callable[[str, str], None], steps: tuple[Any, ...]) -> int:
    return max(
        [_step(root, say, name, script, paths, flags) for name, script, paths, flags in steps]
    )


def run(root: Path, say: Callable[[str, str], None]) -> int:
    """Rewrite every generated pin this module owns."""
    return _run(root, say, STEPS)
