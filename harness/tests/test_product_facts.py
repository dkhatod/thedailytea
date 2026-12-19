"""The harness's product facts, pinned: the count must fall and may never grow.

`docs/harness/FRAMEWORK.md` §11 defines the measurement. The regex is the P8 brief's own:

    backend|frontend|scripts/|evidence/|thedailytea|Tea

counted as **occurrences** (not lines: `grep -rEoh`/`rg -o`), over the raw text of every file
under `harness/core/` and `harness/bin/`, `__pycache__` excluded, docstrings included — a docstring
that names `scripts/memguard.sh` is still the harness knowing one project's paths.

Measured 16 Dec 2026 on `5cb7626ec`: **147** = core 48 · bin top level 2 · tdt_test_visibility 97.
After `home.py` moved into `harness/core/` (P8 pass 3), its one `backend/` path fact went with it
and was reworded, leaving **146** = core 48 · bin top level 2 · tdt_test_visibility 96.
Floor commit `e1f84d3a4` touched `harness/core` without lowering the pin; measured 17 Dec 2026:
**145** = core **47** · bin top level 2 · tdt_test_visibility 96.
A new product fact reds here. The fix is data in `harness/harness.toml` (`[paths]`, `[capacity]`,
`[seam_checks]`), or the project's own plugin boundary — never a wider regex, never a comment. A
fact removed lowers its pin in the same commit: the number only ever falls.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: The brief's regex, kept verbatim: the denominator is only honest with the pattern beside it.
PRODUCT_FACT = re.compile(r"backend|frontend|scripts/|evidence/|thedailytea|Tea")

#: Measured 16 Dec 2026. Shrink-only: lower a number when a fact is removed, never raise one.
PINNED: dict[str, int] = {
    "harness/core": 47,
    "harness/bin top level": 2,
    "harness/bin/tdt_test_visibility": 96,
}


def _counted_files() -> dict[str, list[Path]]:
    """The denominator: every source file under the two roots, split by where a fact would live."""
    core = ROOT / "harness" / "core"
    bin_dir = ROOT / "harness" / "bin"
    visibility = bin_dir / "tdt_test_visibility"

    def files(base: Path, exclude: Path | None = None) -> list[Path]:
        found: list[Path] = []
        for path in sorted(base.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if exclude is not None and path.is_relative_to(exclude):
                continue
            found.append(path)
        return found

    return {
        "harness/core": files(core),
        "harness/bin top level": files(bin_dir, exclude=visibility),
        "harness/bin/tdt_test_visibility": files(visibility),
    }


def _occurrences(paths: list[Path]) -> int:
    return sum(
        len(PRODUCT_FACT.findall(path.read_text(encoding="utf-8", errors="replace")))
        for path in paths
    )


def test_the_denominator_is_not_empty() -> None:
    """A green over a moved or renamed directory would measure nothing."""
    counted = _counted_files()
    assert all(counted.values()), {name: len(paths) for name, paths in counted.items()}
    assert len(counted["harness/core"]) >= 10
    assert len(counted["harness/bin/tdt_test_visibility"]) >= 20


def test_the_product_fact_count_only_falls() -> None:
    measured = {name: _occurrences(paths) for name, paths in _counted_files().items()}
    grown = {
        name: (PINNED[name], count) for name, count in measured.items() if count > PINNED[name]
    }
    fell = {name: (PINNED[name], count) for name, count in measured.items() if count < PINNED[name]}
    assert not grown, (
        f"a new product fact landed in the harness: {grown} (pinned, measured). "
        "Move it into harness/harness.toml as data — FRAMEWORK.md §11."
    )
    assert not fell, (
        f"the product-fact count fell: {fell} (pinned, measured). "
        "Lower the pin in the same commit; the count only ever falls."
    )
    assert sum(PINNED.values()) == 145
