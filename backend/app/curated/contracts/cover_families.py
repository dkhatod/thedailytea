"""Typed cover families: the chooser's names, thresholds and blocks as style.

The editor measures the day; this record says which measured facts admit a cover and
what the cover is called. There is no new expression language: a family reuses
`FormPredicate` over the plan's typed measures.
"""

from __future__ import annotations

from collections.abc import Collection

from pydantic import Field

from .common import CuratedModel
from .form_route import ROW_PATHS, FormPredicate

COVER_FILE = "styles/magazine/covers.json"


class CoverFamily(CuratedModel):
    """One cover the day may draw, with the floor that admits it and the rank it holds."""

    #: Cover ids keep their folio spelling (video-lead); no code branch depends on it.
    family_id: str = Field(pattern=r"^[a-z][a-z0-9_-]*(\.[a-z0-9_-]+)*$")
    lead_block: str = Field(min_length=1)
    match_code: str = Field(min_length=1)
    name_key: str = Field(min_length=1)
    #: The editor's rank among the covers the day admits: the higher value wins. One
    #: number per row states both its floor and its rank, so adding a family edits no look.
    precedence: int = Field(
        default=0, description="Higher wins; a tie falls to the Look's stated order."
    )
    picture: bool = False
    list_rows: int | None = Field(default=None, ge=1)
    contents: bool = False
    floor: bool = False
    predicates: tuple[FormPredicate, ...] = ()

    @property
    def name(self) -> str:
        """The id flow uses to name the cover it drew."""
        return self.family_id


class CoverFamilyError(ValueError):
    """A cover row that cannot be honoured; the message names file, key and fix."""

    def __init__(self, *, key: str, problem: str, allowed: Collection[str], fix: str) -> None:
        self.key = key
        self.problem = problem
        self.allowed = tuple(allowed)
        self.fix = fix
        choices = ", ".join(str(one) for one in self.allowed) or "none"
        super().__init__(f"{COVER_FILE}: {key}: {problem}. Allowed: {choices}. Fix: {fix}")


def validate_cover_families(
    families: Collection[CoverFamily],
    *,
    groups: Collection[tuple[str, tuple[str, ...]]],
    blocks: Collection[str],
    labels: Collection[str],
) -> None:
    """Refuse a cover document no chooser could draw, naming the row and the fix."""
    seen: set[str] = set()
    floors: list[str] = []
    for family in families:
        key = f"families[{family.family_id!r}]"
        if family.family_id in seen:
            raise CoverFamilyError(
                key=key,
                problem=f"cover family {family.family_id!r} is stated twice",
                allowed=sorted(seen),
                fix="Give each cover family a unique id.",
            )
        seen.add(family.family_id)
        if family.lead_block not in blocks:
            raise CoverFamilyError(
                key=f"{key}.lead_block",
                problem=f"no block named {family.lead_block!r}",
                allowed=sorted(blocks),
                fix="Name a block in covers.json, or add that drawing.",
            )
        if family.name_key not in labels:
            raise CoverFamilyError(
                key=f"{key}.name_key",
                problem=f"no word row named {family.name_key!r}",
                allowed=sorted(labels),
                fix="State the folio sentence in words.json.",
            )
        for predicate in family.predicates:
            if predicate.path not in ROW_PATHS:
                raise CoverFamilyError(
                    key=f"{key}.predicates.path",
                    problem=f"unknown measured path {predicate.path!r}",
                    allowed=sorted(ROW_PATHS),
                    fix="Name a measured plan fact, or add the measurement as a named capability.",
                )
        if family.floor:
            floors.append(family.family_id)
    for group_id, members in groups:
        for member in members:
            if member not in seen:
                raise CoverFamilyError(
                    key=f"look_families[{group_id!r}]",
                    problem=f"unknown cover family {member!r}",
                    allowed=sorted(seen),
                    fix="Name a cover family row, or add that row.",
                )
    if len(floors) != 1:
        raise CoverFamilyError(
            key="families",
            problem=f"exactly one cover family is the floor (found {floors})",
            allowed=["one family with floor: true"],
            fix="Mark one family, usually type-only, as the floor.",
        )
