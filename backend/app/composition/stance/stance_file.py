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

import re
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from app.composition.stance.fields import (
    count,
    flag,
    ink,
    ints,
    join,
    number,
    str_list,
)
from app.composition.stance.fields import (
    # `parse_stance(text, ...)` owns the name `text` in this module, so the reader comes in under
    # one that cannot shadow the file's own words.
    text as read_text,
)
from app.composition.stance.measure import Measure, validate_measure
from app.composition.stance.registry import ARCHETYPES, DEVICES, SHORT_EDITION_PAGES
from app.composition.stance.stances import GestureBudget, Stance, StanceError
from app.composition.stance.typography import (
    STEP_NAMES,
    Scale,
    ScaleError,
    build_scale,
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
# `title_italic` sits beside the sizes because it is a type fact and in a key of its own because it
# is not one of them: a face, not a step. The closed set still refuses a typo, which is why it is
# named here rather than read loosely.
TYPE_KEYS: Final[tuple[str, ...]] = (*tuple(f"{name}_px" for name in STEP_NAMES), "title_italic")
MEASURE_KEYS: Final[tuple[str, ...]] = (
    "justify_floor_in",
    "columns_body",
    "characters",
    # A multi-column body obeys a shorter range than a page-wide measure; the box derives the
    # column count from it (TASK-DK0298). `characters` stays the single-column rule.
    "characters_multi",
    "justify",
)
PAGES_KEYS: Final[tuple[str, ...]] = ("allowed", "refuses")
AIR_KEYS: Final[tuple[str, ...]] = ("gestures_up_to_6_pages", "gestures_up_to_16")

_NAME_RE: Final = re.compile(r"^[a-z][a-z0-9-]{1,31}$")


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

    name = read_text(data, "name")
    if not _NAME_RE.match(name):
        raise StanceError(code="bad_text", params={"key": "name", "value": name})
    inks = {key: ink(data, key) for key in ("ink", "paper", "accent")}

    type_table = _table(data, "type", TYPE_KEYS)
    scale = _scale(type_table)
    title_italic = flag(type_table, "title_italic", "type")
    measure_table = _table(data, "measure", MEASURE_KEYS)
    # The alignment is read beside the measure and kept on the voice: `measure_errors` can refuse a
    # floor or a character count, and has nothing to say about a choice between two alignments.
    justify = flag(measure_table, "justify", "measure")
    measure = _measure(measure_table)
    pages, refuses = _pages(_table(data, "pages", PAGES_KEYS))
    devices = _devices(_table(data, "devices", tuple(DEVICES)))
    air = _air(_table(data, "air", AIR_KEYS))

    for thing in sorted(set(pages) & set(refuses)):
        raise StanceError(code="contradiction", params={"field": "pages", "both": thing})
    for device in sorted(devices & set(refuses)):
        raise StanceError(code="contradiction", params={"field": "devices", "both": device})

    return Stance(
        name=name,
        label=read_text(data, "label"),
        thesis=read_text(data, "thesis"),
        ink=inks["ink"],
        paper=inks["paper"],
        accent=inks["accent"],
        scale=scale,
        measure=measure,
        pages=pages,
        refuses=refuses,
        devices=frozenset(devices),
        air=air,
        title_italic=title_italic,
        justify=justify,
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
    lines.append(f"title_italic = {'true' if stance.title_italic else 'false'}")
    lines.extend(
        [
            "",
            "[measure]",
            f"justify_floor_in = {_num(stance.measure.justify_floor_in)}",
            f"columns_body = {_ints(stance.measure.columns)}",
            f"characters = {_ints(stance.measure.characters)}",
            f"characters_multi = {_ints(stance.measure.characters_multi)}",
            f"justify = {'true' if stance.justify else 'false'}",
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
            raise StanceError(code="missing_key", params={"key": join(where, key)})
    for key in table:
        if key not in keys:
            raise StanceError(code="unknown_key", params={"key": join(where, key)})


def _table(data: Mapping[str, object], key: str, keys: Sequence[str]) -> Mapping[str, object]:
    value = data.get(key)
    if not isinstance(value, dict):
        raise StanceError(code="bad_value", params={"key": key, "want": list(keys)})
    _closed(value, keys, key)
    return value


def _scale(table: Mapping[str, object]) -> Scale:
    sizes = {name: number(table, f"{name}_px", "type") for name in STEP_NAMES}
    try:
        return validate_scale(build_scale(sizes))
    except ScaleError as error:
        # The typography's code is the true defect (`below_floor`, not
        # `bad_value`); it passes through with the file section alongside it.
        raise StanceError(code=error.code, params={"section": "type", **error.params}) from error


def _pair(values: tuple[int, ...]) -> tuple[int, int]:
    """A two-number range, or the measure's own refusal. `measure_errors` states the bounds."""
    if len(values) != 2:
        raise StanceError(
            code="bad_value",
            params={
                "key": "measure.characters_multi",
                "value": list(values),
                "want": "two numbers",
            },
        )
    return (values[0], values[1])


def _measure(table: Mapping[str, object]) -> Measure:
    measure = Measure(
        justify_floor_in=number(table, "justify_floor_in", "measure"),
        columns=ints(table, "columns_body", "measure"),
        characters=ints(table, "characters", "measure"),
        characters_multi=_pair(ints(table, "characters_multi", "measure")),
    )
    try:
        return validate_measure(measure)
    except ScaleError as error:
        raise StanceError(code=error.code, params=dict(error.params)) from error


def _pages(table: Mapping[str, object]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    allowed = str_list(table, "allowed", "pages")
    refuses = str_list(table, "refuses", "pages")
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
        short=count(table, "gestures_up_to_6_pages", "air"),
        long=count(table, "gestures_up_to_16", "air"),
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


def _num(value: float) -> str:
    """A number as TOML, with one decimal kept so a size reads as px."""
    text = f"{value:.6f}".rstrip("0")
    return f"{text}0" if text.endswith(".") else text


def _strings(values: Sequence[str]) -> str:
    return "[" + ", ".join(f'"{value}"' for value in values) + "]"


def _ints(values: Sequence[int]) -> str:
    return "[" + ", ".join(str(value) for value in values) + "]"
