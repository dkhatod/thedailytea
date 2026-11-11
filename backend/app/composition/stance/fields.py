"""Reading a stance field as the type the stance declares, or the refusal that says why not.

`stance_file` owns the file: the closed key sets, the sections, and the round trip.
`typography` owns the types a scale and a measure are. This module is the step between them, and
it is its own module because it has one job: turn a value out of a TOML table into a Python value
of the type the stance says it is, or raise `{kind, code, params}` naming the field.

`flag` is the reason it is separate. Until a stance could say `title_italic = true` and
`justify = false`, every field was a number or a list of them and the readers were six private
helpers in the file module. A boolean is a different kind of field — `"false"` is a string, and a
truthy one — and the refusal it raises is the same shape as the file's others. Keeping the readers
beside the format encouraged reading a flag loosely; keeping them apart says what they are for.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Final

from app.composition.stance.stances import StanceError

# The longest text a stance may declare: a thesis, a label, a name.
TEXT_MAX: Final = 80

# A stance's ink, paper and accent. Lower case, six digits, one spelling of one colour.
INK_RE: Final = re.compile(r"^#[0-9a-f]{6}$")


def join(where: str, key: str) -> str:
    """A field's full name in the file: `type.body_px`, or `name` at the top."""
    return f"{where}.{key}" if where else key


def text(table: Mapping[str, object], key: str) -> str:
    """A non-empty, bounded string."""
    value = table.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > TEXT_MAX:
        raise StanceError(
            code="bad_text", params={"key": key, "value": value, "max_length": TEXT_MAX}
        )
    return value


def ink(table: Mapping[str, object], key: str) -> str:
    """A colour, in the one spelling the loader accepts."""
    value = table.get(key)
    if not isinstance(value, str) or not INK_RE.match(value):
        raise StanceError(code="bad_ink", params={"key": key, "value": value})
    return value


def number(table: Mapping[str, object], key: str, where: str) -> float:
    """A finite number. A boolean is not one: `true` is not a length."""
    value = table.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise StanceError(code="bad_value", params={"key": join(where, key), "value": value})
    return float(value)


def count(table: Mapping[str, object], key: str, where: str) -> int:
    """A whole number of gestures, not a float that happens to be near one.

    `gestures_up_to_6_pages = 2.9` used to be accepted and silently cut to 2,
    which is a budget the stance did not ask for (production-t5d, F1). A
    non-finite value is refused for the same reason: `int(nan)` is a crash.
    """
    value = number(table, key, where)
    if not math.isfinite(value) or value != int(value):
        raise StanceError(
            code="bad_value",
            params={"key": join(where, key), "value": table.get(key), "want": "a whole number"},
        )
    return int(value)


def flag(table: Mapping[str, object], key: str, where: str) -> bool:
    """A boolean, refused by name when it is not one.

    `title_italic = "false"` is a string, and a truthy one: reading it loosely
    would print an italic head for a stance that asked for roman.
    """
    value = table.get(key)
    if not isinstance(value, bool):
        raise StanceError(
            code="bad_value",
            params={"key": join(where, key), "value": value, "want": "a boolean"},
        )
    return value


def ints(table: Mapping[str, object], key: str, where: str) -> tuple[int, ...]:
    """A list of whole numbers. `true` is a bool, which is an int in Python and not one here."""
    value = table.get(key)
    if not isinstance(value, list) or not all(
        isinstance(item, int) and not isinstance(item, bool) for item in value
    ):
        raise StanceError(code="bad_value", params={"key": join(where, key), "value": value})
    return tuple(value)


def str_list(table: Mapping[str, object], key: str, where: str) -> tuple[str, ...]:
    """A list of names."""
    value = table.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise StanceError(code="bad_value", params={"key": join(where, key), "value": value})
    return tuple(value)
