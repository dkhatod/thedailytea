"""Two receipt words `verify_changed` prints: its verdict and its unattributed reason.

Split out of `scripts/verify_changed.py` for the 700-line ceiling so the gate keeps room for the
`--shard-plan` mode; `verify_changed` re-exports both names so existing callers keep one entry
point.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.impact import Selection  # noqa: E402


def verdict(code: int) -> str:
    """`green`, or `red, exit N (make's code, not a count)`.

    Both children here are `make` targets, and make returns 2 for any recipe that failed: the
    parenthesised number read as a failure count, and a lane reported `verify-changed: red (2)` to
    its manager as "two failures" (14 Dec). The counts are the child's own summary line, printed
    above this receipt because the child inherits stdio; this line must not look like them.
    """
    return "green" if code == 0 else f"red, exit {code} (make's code, not a count)"


def unattributed(found: Selection) -> str:
    """Why no single test file is attributable, in the words the plan prints.

    Three shapes, and each is a measurement rather than a gap: the graph refused to attribute the
    change (its own reason), the branch changed nothing the selection reads (no python, no
    deletion, no declared data edge), or the graph named no test.
    """
    if found.fallback:
        return found.fallback
    if not found.changed and not found.removed and not found.data:
        return "no python changed against the base — the static stage is the whole answer"
    return "empty selection: no test reaches these files through an import"
