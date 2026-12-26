"""The closed reasons a picture offers no cut-out: one vocabulary, one owner.

`provenance_inconsistent` is a plate whose sidecar does not recompute to its own name or a supplied
asset whose bytes or source record contradict its pin (fail closed); `inference_failed` is a model
or child failure, never the same answer as an empty subject (`no_subject`); `asset_missing` is a
pinned supplied alpha absent from the pack folder; `alignment_mismatch` is a supplied alpha whose
frame is not the source picture's frame. Closed, so a page states the difference.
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
    "asset_missing",
    "alignment_mismatch",
]


__all__ = ["CutoutAbsent"]
