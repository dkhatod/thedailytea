"""Style-declared judge axes and their typed page-fact checks.

A new department arrives as a style row: it names where candidates come from and which
page facts the critic reads to decide between them. No flow or critic module names a
department. `Style` keeps one defaulted field for these rows; the vocabulary here stays
closed so a new *fact kind* is a capability with its own ADR and two callers.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from .common import CODE, CuratedModel
from .form_route import FormPredicate

#: The page facts the generic checks reader can resolve. `form.mark` names a form code
#: by its `<code>` suffix; the other paths are whole-plan readings.
CheckPath = Literal[
    "lead.stated",
    "lead.dominant",
    "lead.not_repeated",
    "page.owns_one_feature",
    "picture.native_aspect",
    "picture.whole_frame",
    "picture.focus_known",
    "form.mark",
    "form.effect",
]


class CheckPredicate(FormPredicate):
    """One typed test on a page fact, reusing the route predicate's operators."""

    path: CheckPath  # type: ignore[assignment]


class AxisSpec(CuratedModel):
    """One judge axis: its name, candidate source, reader key and admitted checks."""

    name: str = Field(min_length=1, pattern=CODE)
    source: Literal["plan_variant", "cover_layout", "treatment"]
    domain: str = ""
    reader: Literal["form", "cover", "checks"] = "checks"
    checks: tuple[CheckPredicate, ...] = ()
    slot: int = Field(default=11, ge=8)
