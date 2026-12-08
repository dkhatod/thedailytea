"""The closed set of roles a block can print as, and the rule that picks one.

A role is the type a block prints, and it is the **vocabulary** of the paper rather than a
measurement: `measure.py` decides how tall a row is *for* a role and a column. The two change for
different reasons — a role arrives with the design, a height arrives with the type — and
`measure.py` had grown past its 700-line ceiling carrying both (`TASK-DK0332`).

`role_of` is the one author of "which role is this block": a style and a span answer it, so a block
that names no role and a block that names a retired one cannot be read two ways.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.composition.page_contract import ROLE_TYPE_PX

#: A plate's aspect. The front page's plate is the same shape as any story's (`3:2`).
LEAD_ASPECT = (3, 2)
FRONT_PLATE_ASPECT = (3, 2)
#: The span a narrow block takes: at or below it, a block that names no role is a brief beside the
#: story rather than the story itself (`measure.RAIL_SPAN`, where the layout reads it).
RAIL_SPAN = 4


@dataclass(frozen=True, slots=True)
class Role:
    """The type a block prints, which is the type the composer measures.

    `name` is the role's own key, so a role can say what it is without a caller
    comparing object identity (design §15 T1). Two roles with the same name are
    the same role; a constructed equal value still answers with its name.
    """

    name: str = field(default="story", compare=False)
    title_px: int = 22
    title_leading: float = 1.12
    plate_aspect: tuple[int, int] = LEAD_ASPECT
    kicker: bool = False
    deck: bool = True
    byline: bool = True


# The closed set of roles. `story` is the default a block falls back to.
ROLES: dict[str, Role] = {
    "lead": Role(
        name="lead",
        title_px=ROLE_TYPE_PX["lead"],
        title_leading=1.04,
        plate_aspect=FRONT_PLATE_ASPECT,
        kicker=True,
    ),
    "story": Role(name="story", title_px=ROLE_TYPE_PX["story"]),
    "brief": Role(
        name="brief", title_px=ROLE_TYPE_PX["brief"], title_leading=1.2, deck=False, byline=False
    ),
    "rail": Role(
        name="rail", title_px=ROLE_TYPE_PX["rail"], title_leading=1.2, deck=False, byline=False
    ),
    "panel": Role(
        name="panel", title_px=ROLE_TYPE_PX["panel"], title_leading=1.2, deck=False, byline=False
    ),
}


def role_name(role: Role) -> str:
    """The name of the reading unit a Role object stands for.

    The composer stores this on the placement, so the checker, the CLI and the
    renderer read the unit the composer measured instead of re-deriving it from
    an authored style that may not exist (the paper's opening block is a lead
    by position, not by authoring).

    Name-keyed: a role that knows its name answers with it, and a role
    constructed by hand is matched by value, so an equal role is never renamed
    (`test_roles_are_name_keyed`).
    """
    if ROLES.get(role.name) == role:
        return role.name
    for name, known in ROLES.items():
        if known == role:
            return name
    return role.name if role.name in ROLES else "story"


def role_of(style: str | None, span: int) -> Role:
    """The role a block prints at, from its authored style or its span.

    An unauthored block is a brief when it is narrow enough to be a rail entry,
    and a story otherwise. The renderer derives the same role from the layout
    frozen with the edition, so both sides set the same type.
    """
    if style in ROLES:
        return ROLES[style]
    return ROLES["brief"] if span <= RAIL_SPAN else ROLES["story"]


# --- Measuring -------------------------------------------------------------
