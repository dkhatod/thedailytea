"""The checks that tie one style document's rows together, kept out of `style.py`.

`style.py` states the paper, the Looks, the type, the routes and the page kit; this module
holds the refusals that need several of those parts at once: a section row's format, a
cover family's blocks and words, a route rung's block, a diptych drawer's floors. They are
here because the aggregate crossed its 700-line ceiling and the checks are the one
responsibility in it that is not a field.

Each check raises `ValueError` (pydantic turns it into a load refusal) whose message names
the file, the key, the allowed set and the fix: that sentence is the art director's whole
contact with this code, so it is the interface.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Annotated

from pydantic import AfterValidator, Field, ValidationInfo

from .common import CuratedModel
from .cover_families import CoverFamily, validate_cover_families
from .desk_records import (
    DeskRecord,
    FormatSpec,
    SourceClaim,
    validate_desk_records,
    validate_format_words,
    validate_formats,
)
from .form_route import FormRoute, form_routes_with_known_tokens


def check_section_rows(
    *,
    desks: Collection[DeskRecord],
    formats: Mapping[str, FormatSpec],
    routes: Collection[str],
    desk_rules: Collection[SourceClaim],
    cover_families: Collection[CoverFamily],
    look_families: Mapping[str, tuple[str, ...]],
    looks: Collection[tuple[str, str]],
    blocks: Collection[str],
    labels: Mapping[str, str],
) -> None:
    """Refuse a desk, format, cover or claim row that no chooser could honour.

    `looks` is each Look's `(look_id, lead group)`: a Look may name only a group the cover
    rows state. `desk_rules` is the source claims, each naming a section that exists.
    """
    validate_formats(formats)
    validate_format_words([one.detail_key for one in formats.values()], labels)
    validate_desk_records(desks, formats=formats, routes=routes)
    ids = tuple(sorted((row.id for row in desks), key=lambda one: one))
    stated = {look_id for look_id, _ in looks}
    for row in desks:
        if row.look is not None and row.look not in stated:
            raise ValueError(
                f"styles/magazine/desks.json: desks[{row.id!r}].look: no Look "
                f"{row.look!r}; allowed: {', '.join(sorted(stated))}; "
                "Fix: name a stated Look, or add that row in looks.json."
            )
        if row.continuation and row.plane is None:
            raise ValueError(
                f"styles/magazine/desks.json: desks[{row.id!r}].continuation: the list "
                "prints with a form plane's floors; Fix: state the plane the desk continues on."
            )
    validate_cover_families(
        cover_families,
        groups=tuple(look_families.items()),
        blocks=blocks,
        labels=labels,
    )
    for look_id, lead in looks:
        if lead not in look_families:
            raise ValueError(
                f"styles/magazine/covers.json: look_families: Look {look_id!r} "
                f"names {lead!r}; allowed: {', '.join(sorted(look_families))}; "
                "Fix: name a cover group or add that row."
            )
    for rule in desk_rules:
        if rule.desk not in ids:
            raise ValueError(
                f"styles/magazine/desks.json: desk_rules[{rule.source_name!r}]: "
                f"unknown desk {rule.desk!r}; allowed: {', '.join(ids)}; "
                "Fix: name a desk id, or add that section row."
            )


def rungs_name_stated_blocks(
    routes: tuple[FormRoute, ...], info: ValidationInfo
) -> tuple[FormRoute, ...]:
    """A rung may name only a block the style states (forms.json to blocks.json)."""
    blocks = info.data.get("blocks") or {}
    for route in routes:
        for index, rung in enumerate(route.rungs):
            names = [rung.composition, *(rule.composition for rule in rung.shapes)]
            for name in names:
                if name is not None and name not in blocks:
                    raise ValueError(
                        f"forms.json route {route.route_id} rung {index} names no block "
                        f"`{name}` in blocks.json"
                    )
    return routes


#: Routes whose rungs name only blocks the style states, and whose grammar names only tokens
#: the sheet holds. Both checks run at load, where the style's own block and token maps are
#: already known (`ValidationInfo.data`); one field type carries both, because a route is
#: one record and a style that gets either wrong is not loadable (`forms.json`).
NamedRungBlocks = Annotated[
    tuple[FormRoute, ...],
    AfterValidator(rungs_name_stated_blocks),
    AfterValidator(form_routes_with_known_tokens),
]


#: The floors a diptych drawer reads, on both frames. A drawer never falls back to a number
#: written in Python, so a style that composes one must state them all.
DIPTYCH_FLOORS = (
    "diptych_numeral_x",
    "diptych_numeral_y",
    "diptych_numeral_w",
    "diptych_numeral_h",
    "diptych_numeral_size",
    "diptych_title_x",
    "diptych_title_y",
    "diptych_title_size",
)


def check_diptych_floors(floors: Mapping[str, object]) -> None:
    """Every diptych floor the watch plane needs, on both frames, or a named refusal."""
    for key in DIPTYCH_FLOORS:
        for name in (key, f"{key}_phone"):
            if name not in floors:
                raise ValueError(
                    f"tokens.json plane.watch.floor_px.{name} is missing; "
                    "add the diptych value, not a Python default"
                )


class InitialRow(CuratedModel):
    """The one optional text row a type role adds: the initials a main's opening sets.

    Both fields are the style's to state and both are measured by the composer, so the role
    stays a row of values: a cap over three lines, and how many words of its own line follow
    in small caps. They live here, beside the other cross-row checks, because `style.py`
    states the paper and these are the one responsibility it does not own.
    """

    initial_lines: int | None = Field(
        default=None,
        ge=1,
        description=(
            "How many opening lines the first letter occupies. One role, one initial: the "
            "composer reserves its measured width and the reader draws `::first-letter`."
        ),
    )
    initial_caps_words: int | None = Field(
        default=None,
        ge=1,
        description=(
            "How many words after the initial are set in small caps: the rest of the first "
            "line, as Board A prints it. Small caps here are capitals at `size_px` (the face "
            "ships no small-cap cut), so the composer uppercases those words and measures them."
        ),
    )
