"""The style's faces: every cut that ships, the roles it fills, and the house hand.

`docs/art-direction.md` §1 and §8 state the rule this module holds: the house hand never
changes, a movement may bring its own display faces, and every face is a style row. So a
face is data — family, file, licence, cut weight and optical size, the roles it fills and
the scope it fills them in — and no Python names a family, a cut or a section.

Two shapes live here, and one refusal:

- **`Font`** is one cut that ships: the woff2 the reader draws, the width table the server
  measures it with, its licence, its bytes, and the roles it may fill.
- **`Faces`** is how a role becomes a cut: `roles[scope][role] -> cut id`. `house` is the
  paper's own hand, every other scope is a movement's. `fallback` is the tail of every
  stack, the reader's system faces for a character no shipped cut has.
- **`check_faces`** refuses a mapping no page could honour. The refusal that matters is the
  house hand: `body` and `furniture` are pinned to the `house` scope, so a movement may
  bring a title face and may never touch the running head, the folio, a caption or the body
  text (art-direction §1). A style that tries is refused with `faces.house_hand_pinned`.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, field_validator

from .common import CuratedModel, JsonScalar, Reason

FACE_ROLE_NAME = r"^[a-z][a-z0-9_-]*$"
type FaceRole = Annotated[str, Field(pattern=FACE_ROLE_NAME)]

#: The roles the house hand owns. A movement that remaps one is refused (art-direction §1).
PINNED_ROLES: tuple[str, ...] = ("body", "furniture")

#: The scope that states the house hand. Every other scope names a movement or a section.
HOUSE_SCOPE = "house"

#: An empty cut id means "no cut ships for this role here": the stack's tail sets it. The
#: house hand states `native` that way today, so a kana the shipped Mincho lacks, and every
#: kanji, is drawn by the platform's own CJK face (the tail names a Mincho before a gothic).
NO_CUT = ""

#: A scope id is a lower-case CSS word, because the reader names its variables with it
#: (`--curated-face-<scope>-<role>`). A dot would be an invalid ident, so a section id
#: that prints in its own scope states a word here.
SCOPE = r"^[a-z][a-z0-9-]*$"


class Font(CuratedModel):
    """One static cut that ships with the product, and the table that measures it.

    A cut is a file, not a family: the reader names the cut and nothing else, so a family's
    weight and optical size are baked in (implementation plan §2.6, decision 2.1). The row
    also states what a licence reviewer and a byte budget ask for: the licence, the file's
    size, and the roles the cut may fill.
    """

    file: str = Field(min_length=1, description="The woff2 under `static/fonts/curated/`.")
    family: Literal["text", "display"] = Field(
        default="text",
        description="Which of the frame's two scales sets this cut: the text faces or the display.",
    )
    metrics_id: str = Field(
        default="",
        description=(
            "The committed width table's id. Empty means unmeasured: the cut may fill a face "
            "role, and a type role that prints it is refused until a table ships "
            "(`check_style_fonts`)."
        ),
    )
    typeface: str = Field(
        default="",
        description=(
            "The family's own name, for the licence and the generated sheet's comment. Empty "
            "on a fixture style, which ships no file; the magazine's own test requires it."
        ),
    )
    licence: str = Field(
        default="",
        description=(
            "The licence the file ships under, as an SPDX id (`OFL-1.1`). Empty on a fixture "
            "style; a shipped row states one."
        ),
    )
    bytes: int = Field(
        default=0,
        ge=0,
        description="The shipped file's size. `0` states a row that names no shipped file.",
    )
    sha256: str = Field(
        default="",
        description=(
            "The shipped file's digest, so the committed cut can be checked against the row "
            "that names it (`scripts/instance_curated_fonts.py --check`, `make faces-check`). "
            "Empty on a fixture style, which ships no file."
        ),
    )
    weight: int = Field(default=400, ge=100, le=900, description="The cut's design weight.")
    opsz: float | None = Field(
        default=None, description="The optical size the cut was instanced for, when it states one."
    )
    roles: tuple[FaceRole, ...] = Field(
        default=(),
        description=(
            "The face roles this cut may fill. A mapping may name only a role the style "
            "declares in faces.role_names."
        ),
    )
    scope: str = Field(
        default=HOUSE_SCOPE,
        pattern=SCOPE,
        description="The scope the cut belongs to: `house`, or a movement's own word.",
    )
    source: str = Field(
        default="",
        description=(
            "The file the cut is struck from, under `typeset/sources/`: the build input the "
            "per-edition native face is cut from (`typeset/native_face.py`). It is not "
            "served, and `0` bytes means no source ships. Empty on a cut no edition "
            "extends, which is every face whose role is not `native`."
        ),
    )


class Faces(CuratedModel):
    """How a role becomes a cut: the house hand, and the scope a movement overrides.

    `roles` is read as `roles[scope][role] -> cut id`. The `house` scope states every role,
    so a page always resolves one. A movement's scope states only the roles it changes; a
    role it omits is the house hand's. `fallback` is the last entry of every stack: the
    reader's own system faces for the characters no shipped cut has (an emoji, an ideograph).
    """

    fallback: str = Field(
        default="sans-serif",
        min_length=1,
        description="The tail of every stack: the system faces for a character no cut has.",
    )
    role_names: tuple[FaceRole, ...] = Field(
        default=(),
        description=(
            "The face roles the style states, in export order. A pack may add a role by "
            "extending this row and mapping it under roles."
        ),
    )
    roles: dict[str, dict[FaceRole, str]] = Field(
        default_factory=dict,
        description=(
            "`scope -> role -> cut id`. `house` states every declared role; a movement "
            "states its own, and the empty cut id means no face ships for the role there."
        ),
    )

    @field_validator("role_names")
    @classmethod
    def _roles_are_named_once(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("faces.role_names names each role once")
        return value


class FaceError(ValueError):
    """A face mapping no page could honour, carrying the reason it states.

    The reason is the same `{kind, code, params}` every other refusal states, so a caller
    that shows a style's problem shows it in the art director's own vocabulary.
    """

    def __init__(self, reason: Reason, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def _refuse(code: str, params: dict[str, JsonScalar], body: str) -> FaceError:
    """A refusal whose message starts with its code, so a load log carries the reason."""
    return FaceError(Reason(kind="faces", code=code, params=params), f"{code}: {body}")


def check_faces(fonts: dict[str, Font], faces: Faces) -> None:
    """Refuse a faces row that names nothing, and a movement that remaps the house hand.

    Read at style load, before any page composes. Each refusal names the file, the key, the
    allowed set and the fix, because that sentence is the designer's whole contact with it.
    """
    declared = tuple(faces.role_names)
    if not declared and not faces.roles:
        return
    allowed = ", ".join(declared) or "none"
    house = faces.roles.get(HOUSE_SCOPE, {})
    for role in declared:
        if role not in house:
            raise _refuse(
                "faces.role_unmapped",
                {"scope": HOUSE_SCOPE, "role": role},
                f"styles/magazine/faces.json: faces.roles.house.{role} is missing; "
                f"allowed: {allowed}; "
                f"Fix: state the cut the house hand fills `{role}` with, or add `{role}` to "
                "faces.role_names.",
            )
    for scope, mapping in sorted(faces.roles.items()):
        for role in sorted(mapping):
            if role not in declared:
                raise _refuse(
                    "faces.role_unknown",
                    {"scope": scope, "role": role},
                    f"styles/magazine/faces.json: faces.roles.{scope}.{role} names an undeclared "
                    f"face role; declared: {allowed}; Fix: add `{role}` to faces.role_names or "
                    f"spell a declared role.",
                )
        if scope == HOUSE_SCOPE:
            continue
        for role in sorted(mapping):
            if role in PINNED_ROLES:
                raise _refuse(
                    "faces.house_hand_pinned",
                    {"scope": scope, "role": role, "cut": mapping[role]},
                    f"styles/magazine/faces.json: faces.roles.{scope}.{role} names "
                    f"{mapping[role]!r}; the house hand fixes `{role}` to the house scope "
                    f"(art-direction §1, §8); allowed in a movement: "
                    f"{', '.join(one for one in declared if one not in PINNED_ROLES)}; "
                    "Fix: move the cut to faces.roles.house, or give the movement a display, "
                    "numeral or billing role.",
                )
    for cut, font in sorted(fonts.items()):
        for role in font.roles:
            if role not in declared:
                raise _refuse(
                    "faces.role_unknown",
                    {"cut": cut, "role": role},
                    f"styles/magazine/faces.json: fonts.{cut}.roles names undeclared face role "
                    f"{role!r}; declared: {allowed}; Fix: add `{role}` to faces.role_names or "
                    f"drop it from fonts.{cut}.roles.",
                )
    for scope, mapping in sorted(faces.roles.items()):
        for role, cut in sorted(mapping.items()):
            if cut == NO_CUT:
                continue
            font = fonts.get(cut)
            if font is None:
                raise _refuse(
                    "faces.unknown_face",
                    {"scope": scope, "role": role, "cut": cut},
                    f"styles/magazine/faces.json: faces.roles.{scope}.{role} names {cut!r}, "
                    f"which no row of fonts states; allowed: {', '.join(sorted(fonts))}; "
                    f"Fix: add the face row, or name a cut the style ships.",
                )
            if role not in font.roles:
                raise _refuse(
                    "faces.role_not_stated",
                    {"scope": scope, "role": role, "cut": cut},
                    f"styles/magazine/faces.json: faces.roles.{scope}.{role} names {cut!r}, "
                    f"whose roles are ({', '.join(font.roles) or 'none stated'}); "
                    f"Fix: add `{role}` to that face row's roles.",
                )
            # A row states the scope that brought the face. The house hand is the house's
            # own type, so it never prints a movement's face; a movement may name its own
            # or point a role back at the house hand.
            if scope == HOUSE_SCOPE and font.scope != HOUSE_SCOPE:
                raise _refuse(
                    "faces.face_out_of_scope",
                    {"scope": scope, "role": role, "cut": cut, "face_scope": font.scope},
                    f"styles/magazine/faces.json: faces.roles.{scope}.{role} names {cut!r}, "
                    f"which is the {font.scope!r} scope's face; the house hand prints the "
                    f"house's own cuts; Fix: name a cut whose scope is {HOUSE_SCOPE!r}.",
                )
            if scope != HOUSE_SCOPE and font.scope not in (scope, HOUSE_SCOPE):
                raise _refuse(
                    "faces.face_out_of_scope",
                    {"scope": scope, "role": role, "cut": cut, "face_scope": font.scope},
                    f"styles/magazine/faces.json: faces.roles.{scope}.{role} names {cut!r}, "
                    f"which is the {font.scope!r} scope's face; allowed here: a "
                    f"{scope!r} cut or a {HOUSE_SCOPE!r} one; "
                    f"Fix: add the cut to that movement's rows, or name the house hand.",
                )


def face_cut(faces: Faces, role: FaceRole, scope: str = HOUSE_SCOPE) -> str | None:
    """The cut a role names in this scope, falling back to the house hand.

    A reader that has already validated a style has an answer for every role in every
    scope. This is the one lookup, so no caller walks the mapping twice. `None` means no
    cut ships for the role here and the stack's tail sets it.
    """
    own = faces.roles.get(scope, {})
    cut = own.get(role, faces.roles.get(HOUSE_SCOPE, {}).get(role))
    return cut or None


__all__ = [
    "FACE_ROLE_NAME",
    "HOUSE_SCOPE",
    "PINNED_ROLES",
    "FaceError",
    "FaceRole",
    "Faces",
    "Font",
    "check_faces",
    "face_cut",
]
