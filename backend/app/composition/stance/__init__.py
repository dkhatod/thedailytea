"""The stance package: the paper's design as data (ADR-0072 §6, milestone F1).

Import from here, not from the modules: `typography`, `stances` (the type)
and `stance_file` (its TOML) are three names a caller should not have to
remember. Neither the legacy composer nor the
reader imports this package yet — F2..F5 do.

    stance = load_stance(STANCE_DIR / "broadside.toml")
    stance.scale.grid_rows("body")      # 9 rows of 2.5px
    stance.permits("pull_quote")        # True: the study's device
    stance.air.gestures(pages=8)        # 3 for a long edition, 2 for a short one
"""

from __future__ import annotations

from app.composition.stance.measure import Measure, measure_errors, validate_measure
from app.composition.stance.registry import (
    ARCHETYPES,
    DEVICES,
    SHORT_EDITION_PAGES,
)
from app.composition.stance.stance_file import (
    STANCE_DIR,
    dump_stance,
    load_stance,
    parse_stance,
)
from app.composition.stance.stances import (
    STANCE_CODES,
    GestureBudget,
    Stance,
    StanceError,
)
from app.composition.stance.typography import (
    BASELINE_PX,
    DEFAULT_SCALE,
    FLOOR_PX,
    SCALE_CODES,
    STEP_NAMES,
    Scale,
    ScaleError,
    Step,
    build_scale,
    scale_errors,
    validate_scale,
)

__all__ = [
    "ARCHETYPES",
    "BASELINE_PX",
    "DEFAULT_SCALE",
    "DEVICES",
    "FLOOR_PX",
    "SCALE_CODES",
    "SHORT_EDITION_PAGES",
    "STANCE_CODES",
    "STANCE_DIR",
    "STEP_NAMES",
    "GestureBudget",
    "Measure",
    "Scale",
    "ScaleError",
    "Stance",
    "StanceError",
    "Step",
    "build_scale",
    "dump_stance",
    "load_stance",
    "measure_errors",
    "parse_stance",
    "scale_errors",
    "validate_measure",
    "validate_scale",
]
