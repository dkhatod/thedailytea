"""Which author decides an edition's type, and the plan's own pair when it does.

Two authors can state a body size. The **saved layout** may state `type` — and an archived
edition must keep exactly what it was set in. The **plan** states the box it laid the paper out
in, and its `geometry` carries that box's own size and step.

The order is written down once, here, because the failure it prevents is invisible: a layout
that states no `type` reads as the legacy default pair (17/26), and a paper composed at 15/22.5
then froze the other paper's type — its rows, its capacity and the reader's grid all inherited
from a paper this engine did not compose.

Nothing here measures text. `typography` measures at a spec; this module only says whose spec
an edition gets, and records the answer (`type.source`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from app.composition.typography import PLAN, TypeSpec


def record(spec: TypeSpec) -> dict[str, object]:
    """The edition's `type` as it is stored: the pair, and the author that decided it.

    A record that holds only the numbers cannot say whether a paper was set by its layout or
    by the plan it was composed from, and the two can state different pairs. `source` travels
    on the spec (`PLAN` or `LAYOUT`), so the record is a projection of one object and not a
    second opinion about it.
    """
    return {**spec.to_json(), "source": spec.source}


def layout_states_type(layout: Mapping[str, object]) -> bool:
    """Whether a saved layout states its own body type.

    `type_spec_from_layout` cannot answer this. It returns the default pair for a layout that
    states nothing, which is the same shape as a layout that stated that pair — so a caller that
    has to record *which* author decided the type must ask, not infer.
    """
    return isinstance(layout.get("type"), Mapping)


def _stated(value: object) -> float | None:
    """A positive length a plan stated, or `None` when it stated nothing usable."""
    if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
        return None
    return float(value)


def from_plan(spec: TypeSpec, geometry: Mapping[str, object]) -> TypeSpec:
    """`spec` set at the size and the step the plan's own geometry states.

    `geometry.font_px` is the size the page **draws** and `geometry.line_px` is the step its rows
    are charged in (22.5 at A4). A layout that states no `type` has made no typographic decision,
    so those two numbers are the edition's type and `source` says the plan decided it.

    The face, the weight and the measure stay as the caller read them: a plan states sizes, not a
    family. A plan that states nothing leaves `spec` untouched, `source` included — the pair is
    then the caller's, and saying otherwise would be the silent default this function removes.
    """
    size = _stated(geometry.get("font_px"))
    leading = _stated(geometry.get("line_px"))
    if size is None or leading is None:
        return spec
    return replace(spec, size_px=size, leading_px=leading, source=PLAN)
