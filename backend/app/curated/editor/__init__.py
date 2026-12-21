"""The editor pass: the lead, the features, the order and a reason for each.

`edit(edition)` is the whole surface (plan step 4). It reads facts, the reader's
four choices, the favourites and a history, and it writes one `EditorialPlan`. It
knows no pixels (design §7.1), and it prints no word of its own: every sentence a
reason becomes is the style's (`styles/magazine/words.json`), and every value in
it is a fact or a measured number.

The points system is one function per signal (`editor.signals`) with every weight
and threshold in `editor.constants`, so a later decision model can replace it by
returning the same narrow output: an item, its weight, and its reasons
(design §7.3).
"""

from __future__ import annotations

from .constants import (
    DEFAULT_PRESET,
    FEATURES_PER_SITTING,
    GROUP_ORDER,
    PRESETS,
    RUNDOWN_GROUPS,
    SITTING_MINUTES,
)
from .edition_plan import make_plan
from .types import EditError, Edition, History, Placement, PreviewPresetRefused, Printed

#: The editor pass, as one call.
edit = make_plan

__all__ = [
    "DEFAULT_PRESET",
    "FEATURES_PER_SITTING",
    "GROUP_ORDER",
    "PRESETS",
    "RUNDOWN_GROUPS",
    "SITTING_MINUTES",
    "EditError",
    "Edition",
    "History",
    "Placement",
    "PreviewPresetRefused",
    "Printed",
    "edit",
    "make_plan",
]
