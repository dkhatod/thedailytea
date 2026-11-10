"""The stance type scale: ten steps on a 2.5px baseline grid.

Docs: `docs/paper-stance-build.md` §"The stance file" and §"What to build"
(row 1). ADR: `docs/adr/0072-composition-architecture-draft.md` §6, F1.

Sizes are data; leading is derived. A stance declares the size of each step,
this module snaps the study's target leading to the baseline grid, and every
line of a stance page therefore occupies a whole number of baseline rows. That
is what lets the banker (F3) and the fit pass (F7) count rows without asking a
browser.

Not to be confused with `app.composition.typography`, which measures text
against the legacy composer's committed font metrics for the old page model.
The two modules share no code on purpose: a change to one must not move the
other, and both are called `typography` so the import says which paper you
mean.

A scale that breaks the ten-step set, the reader's floor, the order of the
steps or the grid is refused with `{kind, code, params}`, never reviewed by eye.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

# Nothing a reader reads is smaller (docs/paper-north-star.md, principle 7).
FLOOR_PX: Final = 10.5

# The grid every line box snaps to. 2.5px divides the 15px body's 22.5px line
# into nine rows and keeps the whole scale within half a row of the study's
# leading. It is internal: a stance does not set it, because a reader cannot
# perceive the grid, only a page that missed it.
BASELINE_PX: Final = 2.5

# Canonical order, small to large. The set is closed: a scale missing a step
# could drop `caption` and quietly escape the floor.
STEP_NAMES: Final[tuple[str, ...]] = (
    "caption",
    "brief",
    "body",
    "deck",
    "second",
    "section",
    "title",
    "feature",
    "display",
    "turn",
)

# What the study sets each step at (docs/studies/directions-scale.html, and the
# stance file in docs/paper-stance-build.md). A stance may change these; it may
# not change what they are for.
STUDY_PX: Final[Mapping[str, float]] = {
    "caption": 10.5,
    "brief": 13.5,
    "body": 15.0,
    "deck": 18.0,
    "second": 24.0,
    "section": 30.0,
    "title": 46.0,
    "feature": 68.0,
    "display": 104.0,
    "turn": 112.0,
}

# The leading each step asks for before the grid has its say. Display steps run
# tight; text steps run open. These are the study's ratios.
TARGET_LEADING: Final[Mapping[str, float]] = {
    "caption": 1.40,
    "brief": 1.45,
    "body": 1.50,
    "deck": 1.34,
    "second": 1.20,
    "section": 1.10,
    "title": 1.04,
    "feature": 0.96,
    "display": 0.86,
    "turn": 0.90,
}

STEP_USE: Final[Mapping[str, str]] = {
    "caption": "picture captions, credits, figure units",
    "brief": "index items, rail lines, one-line summaries",
    "body": "continuous reading",
    "deck": "the standfirst under a head",
    "second": "a second story's head on a shared page",
    "section": "a department or section head",
    "title": "a reading or feature page head",
    "feature": "a feature opener",
    "display": "the front page's lead",
    "turn": "the one turn of the edition",
}

# The closed set of refusal codes this module raises.
# `bad_size` is not "too small" (`below_floor` says that of a real size): it is
# "not a size" — zero, negative, or not finite. Checked before the leading is
# derived, because `derive_leading` divides by it (production-t5d, F1).
# `bad_baseline` is the same refusal for the grid itself: `baseline_px` is a
# public argument and every derived leading divides by it (production-t5e).
SCALE_CODES: Final[frozenset[str]] = frozenset(
    {
        "missing_step",
        "unknown_step",
        "below_floor",
        "out_of_order",
        "off_grid",
        "bad_measure",
        "bad_size",
        "bad_baseline",
    }
)

_TEXT_KINDS: Final = "type_scale"
_MEASURE_KINDS: Final = "measure"

# A derived leading is rounded for display, so its product can sit a few
# millionths of a row off the grid. A hand-written leading that missed the grid
# is off by at least half a row, so this tolerance cannot hide one.
_GRID_TOLERANCE: Final = 1e-3


@dataclass(frozen=True)
class ScaleError(Exception):
    """A refused scale or measure, as data.

    Same shape as every other refusal in the paper (`{kind, code, params}`), so
    a test and a build log read it the same way. `kind` says which part of the
    typography refused; `code` comes from `SCALE_CODES`; `params` carries the
    step name or the *file* key, so a reader can find it in the stance file.
    """

    code: str
    params: dict[str, object]
    kind: str = _TEXT_KINDS

    @property
    def reason(self) -> dict[str, object]:
        """The refusal as a plain dict, for a build log or an API body."""
        return {"kind": self.kind, "code": self.code, "params": dict(self.params)}

    def __str__(self) -> str:
        return f"{self.kind}/{self.code}: {self.params}"


@dataclass(frozen=True, slots=True)
class Step:
    """One row of the scale: a size, the leading the grid allowed it, its job."""

    name: str
    px: float
    leading: float
    use: str

    @property
    def line_px(self) -> float:
        """The line box this step occupies, in px."""
        return round(self.px * self.leading, 6)


@dataclass(frozen=True, slots=True)
class Measure:
    """How wide a column may be, and how many characters it must hold.

    `justify_floor_in` is the narrowest column that may be justified: below it
    the word spaces gape and the column is set ragged right instead.
    """

    justify_floor_in: float
    columns: tuple[int, ...]
    # Exactly two: the fewest and the most characters a column may hold.
    # `measure_errors` refuses any other length.
    characters: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Scale:
    """The ten steps, ordered, with the grid they snap to."""

    steps: tuple[Step, ...]
    baseline_px: float = BASELINE_PX

    def __getitem__(self, name: str) -> Step:
        for step in self.steps:
            if step.name == name:
                return step
        raise KeyError(name)

    def get(self, name: str) -> Step | None:
        for step in self.steps:
            if step.name == name:
                return step
        return None

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(step.name for step in self.steps)

    def size(self, name: str) -> float:
        return self[name].px

    def leading(self, name: str) -> float:
        return self[name].leading

    def grid_rows(self, name: str) -> int:
        """Whole baseline rows this step's line box occupies."""
        return round(self[name].line_px / self.baseline_px)


def derive_leading(px: float, step: str, *, baseline_px: float = BASELINE_PX) -> float:
    """Snap a step's target leading to the baseline grid.

    The grid wins over the target: a line box that sits half a row off the
    baseline makes every page above it drift. Rounding is monotone in the size,
    so two steps 1px apart cannot cross.
    """
    target = TARGET_LEADING[step]
    rows = max(1, round(px * target / baseline_px))
    return round(rows * baseline_px / px, 6)


def _size(px: object, step: str) -> float:
    """A step's size, or the refusal that says why it is not one.

    Checked before any leading is derived: `derive_leading` divides by the size,
    so zero used to arrive as a `ZeroDivisionError` and nan as a `ValueError`,
    and a stance of `caption_px = nan` was accepted with a nan line box. The
    check is here rather than in the file reader so every caller of
    `build_scale` gets it, and a build error is a reason, not a traceback.
    """
    if isinstance(px, bool) or not isinstance(px, int | float) or not math.isfinite(px):
        raise ScaleError(code="bad_size", params={"step": step, "px": str(px)})
    if px <= 0:
        raise ScaleError(code="bad_size", params={"step": step, "px": px})
    return float(px)


def _baseline(baseline_px: object) -> float:
    """The baseline grid every leading snaps to, or the refusal that says why not.

    Checked before any derivation: `derive_leading` divides by it, so zero used
    to arrive as a `ZeroDivisionError`, nan built a scale whose rows were nan
    (`nan < 0` is False, so it passed every range test), and a negative baseline
    built a scale that failed only later, in `grid_rows`.
    """
    if (
        isinstance(baseline_px, bool)
        or not isinstance(baseline_px, int | float)
        or not math.isfinite(baseline_px)
        or baseline_px <= 0
    ):
        raise ScaleError(
            code="bad_baseline", params={"baseline_px": str(baseline_px)}
        )
    return float(baseline_px)


def build_scale(sizes: Mapping[str, float], *, baseline_px: float = BASELINE_PX) -> Scale:
    """Assemble a scale from sizes alone.

    Unknown and missing names are kept, not dropped: `validate_scale` refuses
    them, and a refusal can only name what it can see. The grid and every size
    are checked first, so no step's leading can be derived from a number that is
    not one.
    """
    baseline = _baseline(baseline_px)
    order = {name: index for index, name in enumerate(STEP_NAMES)}
    known = sorted(sizes, key=lambda name: (order.get(name, len(order)), name))
    # Every size before any leading: a bad step cannot leave half a scale built.
    px = {name: _size(sizes[name], name) for name in known}
    steps = tuple(
        Step(
            name=name,
            px=px[name],
            leading=derive_leading(px[name], name, baseline_px=baseline)
            if name in TARGET_LEADING
            else 1.0,
            use=STEP_USE.get(name, ""),
        )
        for name in known
    )
    return Scale(steps=steps, baseline_px=baseline)


DEFAULT_SCALE: Final[Scale] = build_scale(STUDY_PX)
DEFAULT_MEASURE: Final[Measure] = Measure(
    justify_floor_in=2.4, columns=(2, 3, 4), characters=(52, 62)
)


def scale_errors(scale: Scale) -> tuple[ScaleError, ...]:
    """Every way this scale is wrong, in canonical step order.

    Empty means the scale may be used. The rules are the ones the paper cannot
    argue its way out of: the ten steps exist, none is below the floor, the
    order ascends, and every line box sits on the grid.
    """
    errors: list[ScaleError] = []
    if scale.baseline_px <= 0:
        errors.append(ScaleError(code="off_grid", params={"baseline_px": scale.baseline_px}))
        return tuple(errors)

    present = set(scale.names)
    for name in STEP_NAMES:
        if name not in present:
            errors.append(ScaleError(code="missing_step", params={"step": name}))
    for name in scale.names:
        if name not in STEP_NAMES:
            errors.append(ScaleError(code="unknown_step", params={"step": name}))

    previous: Step | None = None
    for name in STEP_NAMES:
        step = scale.get(name)
        if step is None:
            continue
        if step.px < FLOOR_PX:
            errors.append(
                ScaleError(
                    code="below_floor", params={"step": name, "px": step.px, "floor": FLOOR_PX}
                )
            )
        if previous is not None and step.px <= previous.px:
            errors.append(
                ScaleError(
                    code="out_of_order",
                    params={
                        "step": name,
                        "px": step.px,
                        "after": previous.name,
                        "after_px": previous.px,
                    },
                )
            )
        rows = step.line_px / scale.baseline_px
        if abs(rows - round(rows)) > _GRID_TOLERANCE:
            errors.append(
                ScaleError(
                    code="off_grid",
                    params={
                        "step": name,
                        "line_px": step.line_px,
                        "baseline_px": scale.baseline_px,
                    },
                )
            )
        previous = step
    return tuple(errors)


def validate_scale(scale: Scale) -> Scale:
    """Refuse a scale that cannot print, or return it for chaining."""
    errors = scale_errors(scale)
    if errors:
        raise errors[0]
    return scale


def measure_errors(measure: Measure) -> tuple[ScaleError, ...]:
    """Every way this measure is wrong. Empty means it may be used."""
    errors: list[ScaleError] = []

    def bad(field: str, value: object) -> None:
        errors.append(
            ScaleError(
                code="bad_measure", params={"field": field, "value": value}, kind=_MEASURE_KINDS
            )
        )

    if not math.isfinite(measure.justify_floor_in) or measure.justify_floor_in < 0.5:
        # Under ~12mm no justification survives: the word spaces gape. A floor
        # that is not a number is not a floor either (nan passes `< 0.5`).
        bad("justify_floor_in", measure.justify_floor_in)
    if not measure.columns or (
        list(measure.columns) != sorted(set(measure.columns))
        or measure.columns[0] < 1
        or measure.columns[-1] > 6
    ):
        bad("columns_body", list(measure.columns))
    if len(measure.characters) != 2:
        bad("characters", list(measure.characters))
    elif not (40 <= measure.characters[0] < measure.characters[1] <= 100):
        # Below 40 the eye hunts for the next line; above 100 it loses the return.
        bad("characters", list(measure.characters))
    return tuple(errors)


def validate_measure(measure: Measure) -> Measure:
    """Refuse a measure that cannot be read, or return it for chaining."""
    errors = measure_errors(measure)
    if errors:
        raise errors[0]
    return measure
