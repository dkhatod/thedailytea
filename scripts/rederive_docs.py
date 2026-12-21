"""The generated pins `scripts/rederive.py` rewrites: sizes, ADRs, concepts, quotes, map.

Each writer owns one file (or pair) and answers `--check` first: exit 0 means the committed copy
matches the tree and nothing is written; exit 1 means drift, so `--write` rewrites it and a
second `--check` catches a writer that cannot satisfy its own check; any other exit names it, 2.

**Order.** `size_pins` runs first: it compares the merged budget table with the tree and refuses a
raise before anything else rewrites a file (`scripts/size_budgets.json` does not feed the census).
`adr_index` and `concepts` rewrite docs the census reads as consumers, `scripts_inventory`
writes a file naming page tools that the census counts, and `context_map` writes the path/link
index inside `evidence/`, which the census counts as a record, so `run` does all four before
calling `census`; `projection_quotes` quotes the fresh `census.json`, so it runs after.

`PATHS` is the files these writers own (budgets, their pin test, the map), `rederive.DOC_PINS`:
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

import context_map  # noqa: E402  # pyrefly: ignore[missing-import]
import projection_quotes  # noqa: E402  # pyrefly: ignore[missing-import]
from rederive_step import step as _step  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts_inventory import INVENTORY  # noqa: E402  # pyrefly: ignore[missing-import]

ADR_WRITER, ADR_README = "scripts/adr_index.py", "docs/adr/README.md"
CONCEPTS_WRITER, CONCEPTS_MD = "scripts/concepts.py", "docs/concepts.md"
CONCEPTS_JSON = "scripts/concepts.json"
QUOTES_WRITER = "scripts/projection_quotes.py"
SIZE_WRITER = "scripts/size_pins.py"
SIZE_BUDGETS = "scripts/size_budgets.json"
SIZE_PINS_TEST = "scripts/tests/test_check_sizes_write_tree.py"
INVENTORY_WRITER = "scripts/scripts_inventory.py"
CONTEXT_WRITER, CONTEXT_MAP = "scripts/context_map.py", context_map.DEFAULT_MAP

#: Every path these writers own; the train treats a conflict on one as mechanical.
PATHS = frozenset(
    {
        ADR_README,
        CONCEPTS_MD,
        CONCEPTS_JSON,
        projection_quotes.DOC,
        projection_quotes.VIEW,
        SIZE_BUDGETS,
        SIZE_PINS_TEST,
        INVENTORY,
        CONTEXT_MAP,
    }
)

#: (step name, writer script, paths the writer owns, flags): flags reach check, write and verify.
STEPS: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("size pins", SIZE_WRITER, (SIZE_BUDGETS, SIZE_PINS_TEST), ()),
    ("adr index", ADR_WRITER, (ADR_README,), ()),
    ("concepts", CONCEPTS_WRITER, (CONCEPTS_MD, CONCEPTS_JSON), ("--worktree",)),
    ("scripts inventory", INVENTORY_WRITER, (INVENTORY,), ()),
    ("context map", CONTEXT_WRITER, (CONTEXT_MAP,), ()),
    ("projection quotes", QUOTES_WRITER, (projection_quotes.DOC, projection_quotes.VIEW), ()),
)


#: The pins and docs rewritten before the census: its consumer counts read them.
PRE = STEPS[:5]
#: The projection quotes read the fresh `census.json`, so they run after the census.
POST = STEPS[5:]


def _run(root: Path, say: Callable[[str, str], None], steps: tuple[Any, ...]) -> int:
    return max(
        [_step(root, say, name, script, paths, flags) for name, script, paths, flags in steps]
    )


def run(root: Path, say: Callable[[str, str], None], census: Callable[[], int]) -> int:
    """Rewrite the docs census reads, run the census, then re-quote from the fresh census."""
    return max([_run(root, say, PRE), census(), _run(root, say, POST)])
