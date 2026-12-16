"""Parameter-change guardrail: tests must state their parameters, not inherit defaults.

History: the edition ceiling default moved 24 -> 100 and silently broke
oracle after oracle (tests sized to the old default stopped overflowing).
The fix pattern is the `page_ceiling` fixture (backend/tests/conftest.py):
the test pins the parameter it exercises. This guard makes any NEW test file that
references the ceiling symbol justify itself in the allowlist below, so the
next default change starts from a complete, reviewed list — not CI archaeology.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND_TESTS = ROOT / "backend" / "tests"

# Files allowed to name EDITION_PAGES_MAX, each with its reason. Anything new
# must either use the page_ceiling fixture without naming the symbol, or be
# added here with a reason a reviewer can argue with.
ALLOWLIST: dict[str, str] = {
    # The tail test fills EDITION_PAGES_MAX-1 pages by design (dynamic vs the
    # constant); converted when the tail-loss wording was pinned.
    "test_layout_pages.py": "dynamic fill relative to the constant (tail test)",
    # Compares against page_bounds values symbolically (EDITION_PAGES_MAX + 1).
    "test_layout_service.py": "symbolic comparisons (max+1 / == max)",
    # The subprocess probe that proves the *env parameter* drives the resolver in a
    # fresh interpreter; naming the symbol is the point (in-process it is inert
    # under the conftest strip — drills D3 finding).
    "test_ceiling_env_parameter.py": "fresh-process env-parameter probe; naming the symbol is the subject",
    # Inequality assertions (<= ceiling) on small fixtures; name listed in doc.
    "test_page_contract.py": "inequality assertions, not sized to the default",
    # Sketch test pins page_ceiling(2); remaining references are an arbitrary
    # LayoutPlan page_count value and the overfull-layout helper.
    "test_edition_preview_modes.py": "arbitrary plan values; ceiling pinned by fixture",
    # Mentions the ceiling only in prose/docstring (simulated error trigger).
    "test_hand_back_limits.py": "prose mention; trigger is simulated, not sized",
}

SYMBOL = re.compile(r"\bEDITION_PAGES_MAX\b")


def test_no_new_ceiling_bound_oracles_without_allowlist() -> None:
    offenders: dict[str, int] = {}
    for path in sorted(BACKEND_TESTS.glob("test_*.py")):
        hits = len(SYMBOL.findall(path.read_text(encoding="utf-8")))
        if hits and path.name not in ALLOWLIST:
            offenders[path.name] = hits
    assert not offenders, (
        "tests naming EDITION_PAGES_MAX without an allowlist reason: "
        f"{offenders}. Pin the parameter with the page_ceiling fixture instead, "
        "or add the file to ALLOWLIST in harness/tests/test_parameter_guards.py "
        "with a reason."
    )


def test_allowlist_is_exact_and_live() -> None:
    """The scan must actually see the symbol, and the list must not rot."""
    seen = {
        path.name
        for path in BACKEND_TESTS.glob("test_*.py")
        if SYMBOL.search(path.read_text(encoding="utf-8"))
    }
    assert seen, "scan found no EDITION_PAGES_MAX references — scanner broken?"
    stale = set(ALLOWLIST) - seen
    assert not stale, f"allowlist entries naming nothing any more: {sorted(stale)}"
