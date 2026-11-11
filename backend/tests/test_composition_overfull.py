"""A page taller than its room is not a plan (TASK-DK0321 review).

The over-full page is built **first**, so the refusal meets a real failure rather than being a
check that has only ever passed: a plan whose page states `overflow_px = 300` refuses by name, and
the same plan without that page passes. Delete `refuse_overfull` and this file goes red — which is
the property that failed the last time a field recorded a defect nobody read.

The half-charge is the other half: a page holding half a continued paragraph is charged for its
half, so a page the paginator made fit cannot be recorded as overflowing by the boundary pass.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.composition.intent.pagination import PAGE_FIT_TOLERANCE_PX, OverfullPlan, refuse_overfull


def plan(overflow: float) -> dict[str, Any]:
    return {
        "pages": [
            {"number": 1, "role": "front", "overflow_px": 0.0},
            {"number": 2, "role": "reading", "overflow_px": overflow},
        ]
    }


def test_an_over_full_page_refuses_and_names_the_page_and_the_number():
    """Falsifier (b): the build refuses, and the message carries both facts."""
    with pytest.raises(OverfullPlan) as refused:
        refuse_overfull(plan(300.0))
    message = str(refused.value)
    assert "page 2" in message and "reading" in message, message
    assert "300" in message, message


def test_a_plan_within_the_tolerance_passes():
    """The valid case, or the test above proves only that it can raise."""
    refuse_overfull(plan(0.0))
    refuse_overfull(plan(PAGE_FIT_TOLERANCE_PX))


def test_the_check_is_what_refuses_not_something_else():
    """The test of the test: the same dict with the number cleared is accepted."""
    broken = plan(300.0)
    assert broken["pages"][1]["overflow_px"] == 300.0
    broken["pages"][1]["overflow_px"] = 0.0
    refuse_overfull(broken)
