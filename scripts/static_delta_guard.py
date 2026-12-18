"""Which side did not run: an empty set from a failed environment is not a clean read.

`static_delta` compares the failure signatures of two checkouts as sets. A tool that never ran
returns an empty set, and an empty set on both sides subtracts to `0 introduced, 0 pre-existing`
— a PASS over nothing measured. The tools answer 0 (clean) or 1 (findings); `uv` exits 2 when
it cannot build or find the environment (a bare worktree whose `.venv` was never synced), and
`None` is the size gate's own "not run".

The guard used to inspect only the base side's environment, on the theory that a fresh base
checkout was the one that could fail. In a bare worktree with no synced `.venv`, the *current*
side's `uv run --no-sync --project . ruff/format/pyrefly` also exits 2; its three empty sets were
accepted as a clean tree and the delta printed PASS with 0 introduced, 0 pre-existing. Both sides
are measured, so both sides are guarded here: a check on either side that did not answer 0 or 1 is
`NOT-MEASURED`, exit 2, never a verdict on the diff.

This lives in its own module because `scripts/static_delta.py` sits exactly on its size budget
(341 lines), and deciding whether a measurement exists is a different job from parsing a tool's
output and printing the page.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping

#: The signature set a check reported and the tool exit code behind it (`None` = not run).
Signature = tuple[set[str], int | None]


def answered(code: int | None) -> bool:
    """Whether a tool produced a measurement: findings are 1 and clean is 0."""
    return code in (0, 1)


def unmeasured(results: Mapping[str, Signature]) -> list[str]:
    """Check names whose tool did not answer 0 or 1, sorted for a stable message."""
    return sorted(name for name, (_items, code) in results.items() if not answered(code))


def refuse_unmeasured(
    side: str, results: Mapping[str, Signature], ref: str | None = None
) -> int | None:
    """Print NOT-MEASURED and return the environment exit 2 when `side` did not run.

    `None` means every check on that side answered, so the caller may read its sets.
    """
    missing = unmeasured(results)
    if not missing:
        return None
    detail = ", ".join(
        f"{name} ({'not run' if results[name][1] is None else f'exit {results[name][1]}'})"
        for name in missing
    )
    where = f" at {ref}" if ref else ""
    print(
        f"static_delta: NOT-MEASURED — the {side} side of {detail}{where} could not run"
        " (its environment failed), so nothing was measured and this is not a verdict on the diff",
        file=sys.stderr,
    )
    return 2
