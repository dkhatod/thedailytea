"""The closed reasons a picture offers no cut-out: one vocabulary, one owner.

`provenance_inconsistent` is a plate whose sidecar does not recompute to its own name (fail
closed); `inference_failed` is a model or child failure, never the same answer as an empty
subject (`no_subject`). Closed, so a page states the difference.
"""

from __future__ import annotations

from typing import Literal

type CutoutAbsent = Literal[
    "small_size",
    "over_budget",
    "model_absent",
    "no_subject",
    "not_eligible",
    "provenance_inconsistent",
    "inference_failed",
]


__all__ = ["CutoutAbsent"]
