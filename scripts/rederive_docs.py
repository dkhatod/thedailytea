"""The generated pins `scripts/rederive.py` rewrites: sizes, ADRs, concepts, quotes, inventory.

Each writer owns one file (or pair) and answers `--check` first: exit 0 means the committed copy
matches the tree and nothing is written; exit 1 means drift and `--write` rewrites it, followed by
a second `--check` so a writer that cannot satisfy its own check is caught. Exit 2 or any other
non-zero code is a refusal: the step is named and the run fails (2), never blanked.

**Order.** `size_pins` runs first: it compares the merged budget table with the tree and refuses a
raise before anything else rewrites a file (`scripts/size_budgets.json` does not feed the census).
`adr_index` and `concepts` rewrite docs the census reads as consumers, so `run` does them before
calling `census`; `projection_quotes` quotes the fresh `census.json`, so it runs after; the
`scripts_inventory` step reads the final docs and test files, so it runs last.

`PATHS` is the set of files these writers own -- the budget table and its pin test included -- and
is `rederive.DOC_PINS`, added to `land_train.DERIVED` so a train resolves a conflict on one of them
to `--ours` and lets the writer re-derive it from the merged tree.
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

import projection_quotes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts_inventory import INVENTORY  # noqa: E402  # pyrefly: ignore[missing-import]

ADR_WRITER, ADR_README = "scripts/adr_index.py", "docs/adr/README.md"
CONCEPTS_WRITER, CONCEPTS_MD = "scripts/concepts.py", "docs/concepts.md"
QUOTES_WRITER = "scripts/projection_quotes.py"
SIZE_WRITER = "scripts/size_pins.py"
SIZE_BUDGETS = "scripts/size_budgets.json"
SIZE_PINS_TEST = "scripts/tests/test_check_sizes_write_tree.py"
INVENTORY_WRITER = "scripts/scripts_inventory.py"

#: Every path these writers own; the train treats a conflict on one as mechanical.
PATHS = frozenset(
    {
        ADR_README,
        CONCEPTS_MD,
        projection_quotes.DOC,
        projection_quotes.VIEW,
        SIZE_BUDGETS,
        SIZE_PINS_TEST,
        INVENTORY,
    }
)

#: (step name, writer script, paths the writer owns, verify args). `concepts.py --check` reads
#: `HEAD`'s ledger by default, so the post-write check measures the working copy it just wrote;
#: the other checks already read the files on disk.
STEPS: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("size pins", SIZE_WRITER, (SIZE_BUDGETS, SIZE_PINS_TEST), ()),
    ("adr index", ADR_WRITER, (ADR_README,), ()),
    ("concepts", CONCEPTS_WRITER, (CONCEPTS_MD,), ("--worktree",)),
    ("projection quotes", QUOTES_WRITER, (projection_quotes.DOC, projection_quotes.VIEW), ()),
    ("scripts inventory", INVENTORY_WRITER, (INVENTORY,), ()),
)


def _step(
    root: Path,
    say: Callable[[str, str], None],
    name: str,
    script: str,
    paths: tuple[str, ...],
    verify: tuple[str, ...] = (),
) -> int:
    """`--check` first, `--write` only on drift (exit 1), then `--check` again; refusals are 2."""
    checked = proc.run([sys.executable, script, "--check"], cwd=root, timeout=300)
    if checked.code == 0:
        say(name, f"{', '.join(paths)} unchanged (--check green)")
        return 0
    if checked.code != 1:
        detail = str(checked.stderr).strip()[-400:] or str(checked.stdout).strip()[-400:]
        say(name, f"refused (--check exit {checked.code}): {detail}")
        return 2
    ran = proc.run([sys.executable, script, "--write"], cwd=root, timeout=300)
    if ran.code != 0:
        detail = str(ran.stderr).strip()[-400:] or str(ran.stdout).strip()[-400:]
        say(name, f"writer failed (exit {ran.code}): {detail}")
        return 2
    again = proc.run([sys.executable, script, "--check", *verify], cwd=root, timeout=300)
    if again.code != 0:
        say(name, f"still drifted after writing (--check exit {again.code})")
        return 2
    say(name, f"updated {', '.join(paths)} (--check drifted, now green)")
    return 0


#: The pins and docs rewritten before the census: its consumer counts read the doc files.
PRE = STEPS[:3]
#: The projection quotes read the fresh `census.json`, so they run after the census; the
#: scripts inventory reads the final docs, so it is last in POST.
POST = STEPS[3:]


def _run(root: Path, say: Callable[[str, str], None], steps: tuple[Any, ...]) -> int:
    return max(
        [_step(root, say, name, script, paths, verify) for name, script, paths, verify in steps]
    )


def run(root: Path, say: Callable[[str, str], None], census: Callable[[], int]) -> int:
    """Rewrite the docs census reads, run the census, then re-quote from the fresh census."""
    return max([_run(root, say, PRE), census(), _run(root, say, POST)])
