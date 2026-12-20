"""Plan-level measured fact paths: values a consumer measures before a row may name them.

A route never reads one; a section, cover or eligibility record does. The measure is named once
here, so a typo fails at load and a new measured capability is one row rather than a new branch.
"""

from __future__ import annotations

MEASURED_PATHS: frozenset[str] = frozenset(
    {
        # why: flow/furniture/covers.py measures the day for the cover chooser · ADR-0088
        "plan.lead_present",
        "plan.printed_count",
        "plan.brief_count",
        "plan.desk_count",
        "plan.lead_kind",
        "plan.lead_picture",
        # why: plan.form_direction answers a desk plate's need, not a route · ADR-0121
        "plan.form_direction",
    }
)
