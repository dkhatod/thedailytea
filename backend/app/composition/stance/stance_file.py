"""The stance file: read it, validate it, write it back unchanged.

Docs: `docs/paper-stance-build.md` §"The stance file". ADR-0072 §6, F1. The
type is in `stances`; this module is the TOML it lives in, and nothing here
knows what a page does with a stance.

Three rules the format keeps:

- **closed keys.** A typo must not pass as a default, so a missing or unknown
  key is refused by name (`missing_key`, `unknown_key`).
- **leading is derived.** A stance declares sizes; `typography` snaps the
  line boxes to the baseline grid. Declaring leading here as well is how two
  sources of truth start.
- **round trip.** `dump_stance` writes what `parse_stance` reads, so an
  archived edition can re-render with the stance it was printed with.
"""

from __future__ import annotations

import math
import re
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from app.composition.stance.stances import (
    ARCHETYPES,
    DEVICES,
    SHORT_EDITION_PAGES,
    GestureBudget,
    Stance,
    StanceError,
)
from app.composition.stance.typography import (
    STEP_NAMES,
    Measure,
    Scale,
    ScaleError,
    build_scale,
    validate_measure,
    validate_scale,
)

STANCE_DIR: Final = Path(__file__).with_name("data")

# Read by the loader; anything else in the file is a typo.
SCALAR_KEYS: Final[tuple[str, ...]] = (
    "name",
    "label",
    "thesis",
    "ink",
    "paper",
    "accent",
)
TABLE_KEYS: Final[tuple[str, ...]] = ("type", "measure", "pages", "devices", "air")
TOP_KEYS: Final[tuple[str, ...]] = SCALAR_KEYS + TABLE_KEYS
TYPE_KEYS: Final[tuple[str, ...]] = tuple(f"{name}_px" for name in STEP_NAMES)
MEASURE_KEYS: Final[tuple[str, ...]] = ("justify_floor_in", "columns_body", "characters")
PAGES_KEYS: Final[tuple[str, ...]] = ("allowed", "refuses")
AIR_KEYS: Final[tuple[str, ...]] = ("gestures_up_to_6_pages", "gestures_up_to_16")

_NAME_RE: Final = re.compile(r"^[a-z][a-z0-9-]{1,31}$")
_INK_RE: Final = re.compile(r"^#[0-9a-f]{6}$")
_TEXT_MAX: Final = 80


# --- Loading ---------------------------------------------------------------


def load_stance(path: Path) -> Stance:
    """Read, parse and validate the stance file at `path`.

    The file's stem must equal the stance's name: a file called `ledger.toml`
    that declares `broadside` is a copy-paste defect, and the edition row
    records the name, not the path.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise StanceError(
            code="unreadable", params={"source": path.name, "why": error.strerror}
        ) from error
    stance = parse_stance(text, source=path.name)
    if stance.name != path.stem:
        raise StanceError(code="name_mismatch", params={"file": path.stem, "name": stance.name})
    return stance


def parse_stance(text: str, *, source: str = "<memory>") -> Stance:
    """Validate stance text and build the `Stance` it describes."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise StanceError(
            code="unreadable", params={"source": source, "why": str(error)}
        ) from error
    _closed(data, TOP_KEYS, "")

    name = _text(data, "name")
    if not _NAME_RE.match(name):
        raise StanceError(code="bad_text", params={"key": "name", "value": name})
    inks = {key: _ink(data, key) for key in ("ink", "paper", "accent")}

    scale = _scale(_table(data, "type", TYPE_KEYS))
    measure = _measure(_table(data, "measure", MEASURE_KEYS))
    pages, refuses = _pages(_table(data, "pages", PAGES_KEYS))
    devices = _devices(_table(data, "devices", tuple(DEVICES)))
    air = _air(_table(data, "air", AIR_KEYS))

    for thing in sorted(set(pages) & set(refuses)):
        raise StanceError(code="contradiction", params={"field": "pages", "both": thing})
    for device in sorted(devices & set(refuses)):
        raise StanceError(code="contradiction", params={"field": "devices", "both": device})

    return Stance(
        name=name,
        label=_text(data, "label"),
        thesis=_text(data, "thesis"),
        ink=inks["ink"],
        paper=inks["paper"],
        accent=inks["accent"],
        scale=scale,
        measure=measure,
        pages=pages,
        refuses=refuses,
        devices=frozenset(devices),
        air=air,
    )


# --- Writing ---------------------------------------------------------------

_HEADER: Final = (
    "# A stance of The Daily Tea. The whole design is here, not in code\n"
    "# (docs/paper-stance-build.md). Leading is not declared: it is derived from\n"
    "# the 2.5px baseline grid, because a value written twice drifts."
)


def dump_stance(stance: Stance) -> str:
    """Serialize a stance to TOML. `parse_stance` reads it back unchanged.

    Keys come out in the order a hand-written file uses, and every registered
    device appears with its boolean, so adding a device to the registry shows
    one line per stance on the next write instead of changing behaviour behind
    a default.
    """
    lines = [
        _HEADER,
        f'name = "{stance.name}"',
        f'label = "{stance.label}"',
        f'thesis = "{stance.thesis}"',
        f'ink = "{stance.ink}"',
        f'paper = "{stance.paper}"',
        f'accent = "{stance.accent}"',
        "",
        "[type]",
    ]
    lines.extend(f"{name}_px = {_num(stance.scale[name].px)}" for name in STEP_NAMES)
    lines.extend(
        [
            "",
            "[measure]",
            f"justify_floor_in = {_num(stance.measure.justify_floor_in)}",
            f"columns_body = {_ints(stance.measure.columns)}",
            f"characters = {_ints(stance.measure.characters)}",
            "",
            "[pages]",
            f"allowed = {_strings(stance.pages)}",
            f"refuses = {_strings(stance.refuses)}",
            "",
            "[devices]",
        ]
    )
    lines.extend(
        f"{device} = {'true' if stance.permits(device) else 'false'}" for device in DEVICES
    )
    lines.extend(
        [
            "",
            "[air]",
            f"gestures_up_to_6_pages = {stance.air.short}",
            f"gestures_up_to_16 = {stance.air.long}",
            "",
        ]
    )
    return "\n".join(lines)


# --- Parts -----------------------------------------------------------------


def _closed(table: Mapping[str, object], keys: Sequence[str], where: str) -> None:
    """Refuse a missing or an unknown key. A typo must not pass as a default."""
    for key in keys:
        if key not in table:
            raise StanceError(code="missing_key", params={"key": _join(where, key)})
    for key in table:
        if key not in keys:
            raise StanceError(code="unknown_key", params={"key": _join(where, key)})


def _join(where: str, key: str) -> str:
    return f"{where}.{key}" if where else key


def _table(data: Mapping[str, object], key: str, keys: Sequence[str]) -> Mapping[str, object]:
    value = data.get(key)
    if not isinstance(value, dict):
        raise StanceError(code="bad_value", params={"key": key, "want": list(keys)})
    _closed(value, keys, key)
    return value


def _text(data: Mapping[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > _TEXT_MAX:
        raise StanceError(
            code="bad_text", params={"key": key, "value": value, "max_length": _TEXT_MAX}
        )
    return value


def _ink(data: Mapping[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not _INK_RE.match(value):
        raise StanceError(code="bad_ink", params={"key": key, "value": value})
    return value


def _number(table: Mapping[str, object], key: str, where: str) -> float:
    value = table.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise StanceError(code="bad_value", params={"key": _join(where, key), "value": value})
    return float(value)


def _count(table: Mapping[str, object], key: str, where: str) -> int:
    """A whole number of gestures, not a float that happens to be near one.

    `gestures_up_to_6_pages = 2.9` used to be accepted and silently cut to 2,
    which is a budget the stance did not ask for (production-t5d, F1). A
    non-finite value is refused for the same reason: `int(nan)` is a crash.
    """
    value = _number(table, key, where)
    if not math.isfinite(value) or value != int(value):
        raise StanceError(
            code="bad_value",
            params={"key": _join(where, key), "value": table.get(key), "want": "a whole number"},
        )
    return int(value)


def _scale(table: Mapping[str, object]) -> Scale:
    sizes = {name: _number(table, f"{name}_px", "type") for name in STEP_NAMES}
    try:
        return validate_scale(build_scale(sizes))
    except ScaleError as error:
        # The typography's code is the true defect (`below_floor`, not
        # `bad_value`); it passes through with the file section alongside it.
        raise StanceError(code=error.code, params={"section": "type", **error.params}) from error


def _measure(table: Mapping[str, object]) -> Measure:
    measure = Measure(
        justify_floor_in=_number(table, "justify_floor_in", "measure"),
        columns=_int_tuple(table, "columns_body", "measure"),
        characters=_int_tuple(table, "characters", "measure"),
    )
    try:
        return validate_measure(measure)
    except ScaleError as error:
        raise StanceError(code=error.code, params=dict(error.params)) from error


def _int_tuple(table: Mapping[str, object], key: str, where: str) -> tuple[int, ...]:
    value = table.get(key)
    if not isinstance(value, list) or not all(
        isinstance(item, int) and not isinstance(item, bool) for item in value
    ):
        raise StanceError(code="bad_value", params={"key": _join(where, key), "value": value})
    return tuple(value)


def _pages(table: Mapping[str, object]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    allowed = _str_list(table, "allowed", "pages")
    refuses = _str_list(table, "refuses", "pages")
    if not allowed:
        raise StanceError(
            code="bad_value", params={"key": "pages.allowed", "want": sorted(ARCHETYPES)}
        )
    if len(set(allowed)) != len(allowed):
        raise StanceError(code="bad_value", params={"key": "pages.allowed", "value": list(allowed)})
    for page in allowed:
        if page not in ARCHETYPES:
            raise StanceError(
                code="unknown_archetype", params={"page": page, "known": sorted(ARCHETYPES)}
            )
    for thing in refuses:
        if thing not in ARCHETYPES and thing not in DEVICES:
            raise StanceError(code="unknown_refusal", params={"thing": thing})
    return allowed, refuses


def _devices(table: Mapping[str, object]) -> frozenset[str]:
    permitted = set()
    for device in DEVICES:
        value = table.get(device)
        if not isinstance(value, bool):
            raise StanceError(code="bad_value", params={"key": f"devices.{device}", "value": value})
        if value:
            permitted.add(device)
    return frozenset(permitted)


def _air(table: Mapping[str, object]) -> GestureBudget:
    budget = GestureBudget(
        short=_count(table, "gestures_up_to_6_pages", "air"),
        long=_count(table, "gestures_up_to_16", "air"),
    )
    if not 1 <= budget.short <= budget.long <= 4:
        raise StanceError(
            code="bad_value",
            params={
                "key": "air",
                "value": [budget.short, budget.long],
                "want": f"1 <= short <= long <= 4, cut at {SHORT_EDITION_PAGES} pages",
            },
        )
    return budget


def _str_list(table: Mapping[str, object], key: str, where: str) -> tuple[str, ...]:
    value = table.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise StanceError(code="bad_value", params={"key": _join(where, key), "value": value})
    return tuple(value)


def _num(value: float) -> str:
    """A number as TOML, with one decimal kept so a size reads as px."""
    text = f"{value:.6f}".rstrip("0")
    return f"{text}0" if text.endswith(".") else text


def _strings(values: Sequence[str]) -> str:
    return "[" + ", ".join(f'"{value}"' for value in values) + "]"


def _ints(values: Sequence[int]) -> str:
    return "[" + ", ".join(str(value) for value in values) + "]"
