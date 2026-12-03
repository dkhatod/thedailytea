"""How a picture is shown, chosen by a fact: one vocabulary entry, one predicate, one row.

ADR-0113 §3. A treatment is a way of printing a picture — a column beside the type, a plate
across the frame, a pair side by side, a loupe on a detail, a duotone for an archive frame.
Which one a picture gets is data, not a branch in a desk: the style states rows, each row a
treatment plus the predicates that earn it, and the flow asks this module for the first row
that holds. A picture that no row earns prints in the column, which is the honest default.

The rows speak the one predicate language (`form_route.FormPredicate`), so a path here is a
typed fact path and a typo fails at load, not at eleven o'clock on press night.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from .common import CODE, CuratedModel, Reason
from .form_route import FormPredicate, ItemFacts, passes_predicate, resolve_fact
from .page_draw import ClipBy
from .picture_scale import PictureTreatment

#: Where a picture sits in its piece, which some treatments need to know.
PicturePlace = Literal["any", "adjacent", "page_start", "section_break"]

#: The treatment a picture prints in when no row earns it: the column beside the type.
DEFAULT_TREATMENT: PictureTreatment = "column"


class PictureTreatmentRow(CuratedModel):
    """One treatment a style allows, and the facts that earn it.

    `when` is read in order and every predicate must hold. `at` narrows the row to one place
    in a piece: `adjacent` is a picture the author set against another, `section_break` one
    that stands where the story turns. `rank` breaks ties between rows that both hold: the
    higher rank wins, and equal ranks keep the style's own order.
    """

    treatment: PictureTreatment
    when: tuple[FormPredicate, ...] = ()
    at: PicturePlace = "any"
    code: str = Field(min_length=1, pattern=CODE)
    rank: int = 0
    clip: ClipBy | None = Field(
        default=None,
        description="The ink this move needs cut from the picture: a matte or a subject mask.",
    )


def holds(row: PictureTreatmentRow, item: ItemFacts, place: str) -> bool:
    """Whether one row earns its treatment for this picture, in this place."""
    if row.at not in ("any", place):
        return False
    return all(
        passes_predicate(predicate, resolve_fact(predicate.path, [item], []))
        for predicate in row.when
    )


def choose_treatment(
    rows: Sequence[PictureTreatmentRow],
    item: ItemFacts,
    *,
    place: str = "any",
) -> tuple[PictureTreatment, Reason | None]:
    """The first row that holds, and the reason it states; the column when none does.

    `None` is not a failure: a picture that no row earns is a picture printed plainly, and
    the caller states `picture.column_plain` rather than inventing a treatment for it.
    """
    ordered = sorted(enumerate(rows), key=lambda pair: (-pair[1].rank, pair[0]))
    for _index, row in ordered:
        if not holds(row, item, place):
            continue
        return row.treatment, Reason(
            kind="art",
            code=row.code,
            params={"treatment": row.treatment, "at": row.at},
        )
    return DEFAULT_TREATMENT, None


def style_treatments(treatments: Sequence[PictureTreatment]) -> str:
    """The treatments a style allows, as one sentence for a load refusal."""
    return ", ".join(sorted(treatments))


__all__ = [
    "DEFAULT_TREATMENT",
    "PicturePlace",
    "PictureTreatmentRow",
    "choose_treatment",
    "holds",
    "style_treatments",
]
