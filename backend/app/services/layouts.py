"""A paper's layout: validate it once, store it once (ADR-0038; TASK-DK0098).

The editor's save path, and the only writer of `profiles.layout`. Validation
happens here, not in the route, so a later control (a look, a width, a
holdover setting) reaches the same rules by calling `set_layout`.

The validator is the authoring half of the vocabulary the composer reads
(`composition.arrange`, `composition.measure`, `rankers`). It refuses what the
composer would otherwise have to guess at: unknown keys, a value outside a
closed set, a window the pipeline cannot parse, a page budget past the
edition ceiling, and a dynamic budget anywhere but the last section. A layout
the composer can only half-read would print a page the reader never authored.

**`look` and `width` are the reader's, and closed sets** (design §2, §11;
TASK-DK0094). Both are `"auto"` or a name from the catalogue the composer
prints (`composition.looks`, `composition.widths`). A value outside the set is
refused here, so it can never reach a page; the read path still falls back to
Automatic for a layout that was hand-edited.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.composition.arrange import HEIGHTS
from app.composition.looks import LOOK_NAMES
from app.composition.measure import BLOCK_STYLES, PANEL_MEDIA
from app.composition.page_bounds import edition_pages_max
from app.composition.pipeline import window_delta
from app.composition.sheet import (
    MARGIN_MAX_MM,
    MARGIN_MIN_MM,
    PAGE_SIZES_MM,
    Margins,
    PageGeometry,
)
from app.composition.typography import FACE_FILES, TypeSpec
from app.composition.widths import WIDTHS
from app.core.errors import AppError
from app.rankers import RANKERS

# --- The vocabulary the composer reads -------------------------------------

LAYOUT_KEYS = frozenset({"schema", "name", "type", "sections", "overflow"})
# What a section does when it runs past its page allowance (ADR-0047). Absent
# means "strict", so a paper saved before the key existed keeps its shape:
# `continue` prints the extra items at the back of the paper instead of cutting
# them.
OVERFLOW_VALUES = frozenset({"strict", "continue"})
# `span` and `style` are schema-2 leftovers. A schema-3 composer ignores both on
# a section (the block names the role), but every layout created from the
# `front_page` preset still carries them, so a save must not refuse a paper the
# reader already owns. Their values are not checked: nothing reads them.
SECTION_KEYS = frozenset(
    {
        "key",
        "title",
        "pages",
        "feed",
        "window",
        "rank",
        "cap",
        "repeat",
        "empty",
        "blocks",
        "span",
        "style",
    }
)
BLOCK_KEYS = frozenset(
    {
        "key",
        "selection",
        "max",
        "style",
        "allow_archive",
        "look",
        "width",
        "height",
        # A contents block's targets (ADR-0045).
        "from",
        "tags",
    }
)
# `feed.types` was schema 2's facet for article/video/audio. The composer reads
# none of it — a source carries tags and a tag routes an item, so a stored key is
# ignored (`composition.feed`) — but the validator refuses a key it does not know,
# so a paper saved before that change could not be re-saved at all. A caller's
# layout is therefore normalised before it is validated, and the normalised copy
# is the one stored: the drop is a migration, not a tolerance, so the key cannot
# survive the save that accepted it.
LEGACY_FEED_KEYS = frozenset({"types"})

FEED_KEYS = frozenset({"aliases", "tags", "groups"})
BLOCK_SELECTION_KEYS = frozenset({"aliases", "tags", "groups", "media"})
TYPE_KEYS = frozenset(
    {"family", "weight", "size_px", "leading_px", "column_px", "page", "margin_mm"}
)

# A section's page budget, or this, for the last section only (design §13).
DYNAMIC = "dynamic"


# Bounds a reader can reach from the settings surface (docs/composer-extensibility.md §9).
TITLE_MAX = 60
EMPTY_MAX = 120
ELEMENT_MAX = 40
NAME_MAX = 80
PAGES_MIN = 1
BLOCK_MAX_MIN = 1
BLOCK_MAX_MAX = 30
SELECTION_MAX = 8
MAX_ITEMS_PER_EDITION = 200

LAYOUT_SCHEMA = 3


class InvalidLayoutError(AppError):
    """A layout the validator refuses.

    `errors` is a list of `{field, code}`. `field` names the place in the
    layout (`sections[1].pages`); `code` is one of `unknown_key`, `type`,
    `required`, `out_of_range`, `bad_value`, `duplicate_key`, `not_last`.
    The value is never echoed.
    """

    code = "invalid_layout"
    http_status = 422

    def __init__(self, errors: list[dict[str, str]]) -> None:
        super().__init__("the layout is not valid")
        self.errors = errors


def without_legacy_feed_keys(layout: Mapping[str, Any]) -> dict[str, Any]:
    """`layout` without the `feed` keys schema 3 no longer reads.

    A copy, so the caller's draft is untouched. Everything else is returned as
    it was, including a section or `feed` of the wrong type: those are the
    validator's to report.
    """
    clean = dict(layout)
    sections = clean.get("sections")
    if not isinstance(sections, Sequence) or isinstance(sections, (str, bytes)):
        return clean
    kept: list[Any] = []
    for section in sections:
        if not isinstance(section, Mapping):
            kept.append(section)
            continue
        copy = dict(section)
        feed = copy.get("feed")
        if isinstance(feed, Mapping):
            copy["feed"] = {k: v for k, v in feed.items() if k not in LEGACY_FEED_KEYS}
        kept.append(copy)
    return {**clean, "sections": kept}


# --- The validator ---------------------------------------------------------


def validate_layout(layout: object) -> None:
    """Raise `InvalidLayoutError` unless `layout` is a schema-3 layout.

    Collects every fault, so a form can mark all its bad fields at once.
    """
    errors: list[dict[str, str]] = []
    if not isinstance(layout, Mapping):
        raise InvalidLayoutError([{"field": "layout", "code": "type"}])

    _nul_strings(layout, "", errors)
    _keys(layout, LAYOUT_KEYS, "", errors)
    if layout.get("schema") != LAYOUT_SCHEMA:
        errors.append({"field": "schema", "code": "bad_value"})
    _text(layout.get("name"), "name", NAME_MAX, errors, required=True)
    _type_spec(layout.get("type"), errors)
    if "overflow" in layout and layout.get("overflow") not in OVERFLOW_VALUES:
        errors.append({"field": "overflow", "code": "bad_value"})

    sections = layout.get("sections")
    if not isinstance(sections, Sequence) or isinstance(sections, (str, bytes)):
        errors.append({"field": "sections", "code": "required"})
        raise InvalidLayoutError(_without_duplicates(errors))
    if not sections:
        errors.append({"field": "sections", "code": "required"})

    seen_keys: set[str] = set()
    fixed_pages = 0
    for index, section in enumerate(sections):
        field = f"sections[{index}]"
        if not isinstance(section, Mapping):
            errors.append({"field": field, "code": "type"})
            continue
        _keys(section, SECTION_KEYS, field, errors)
        _key(section.get("key"), field, seen_keys, errors)
        _text(section.get("title"), f"{field}.title", TITLE_MAX, errors, required=True)
        fixed = _pages(section.get("pages"), f"{field}.pages", index == len(sections) - 1, errors)
        fixed_pages += fixed
        _feed(section.get("feed"), f"{field}.feed", errors)
        _window(section.get("window"), f"{field}.window", errors)
        _rank(section.get("rank"), f"{field}.rank", errors)
        _cap(section.get("cap"), f"{field}.cap", errors)
        _flag(section.get("repeat"), f"{field}.repeat", errors)
        _text(section.get("empty"), f"{field}.empty", EMPTY_MAX, errors, required=False)
        _blocks(section.get("blocks"), field, errors, later=_later_keys(sections, index))

    if fixed_pages > edition_pages_max():
        errors.append({"field": "sections", "code": "out_of_range"})

    if errors:
        raise InvalidLayoutError(_without_duplicates(errors))


def _without_duplicates(errors: list[dict[str, str]]) -> list[dict[str, str]]:
    """Drop an exact `{field, code}` repeated once the NUL scan and a field
    rule have both reported the same fault (e.g. a closed-set value carrying
    a NUL is `bad_value` to both). Order is kept."""
    seen: set[tuple[str, str]] = set()
    unique: list[dict[str, str]] = []
    for error in errors:
        pair = (error["field"], error["code"])
        if pair not in seen:
            seen.add(pair)
            unique.append(error)
    return unique


def _nul_strings(value: object, field: str, errors: list[dict[str, str]]) -> None:
    """Refuse a NUL byte in any string in the document, keys included.

    Postgres text/jsonb cannot store NUL (`\\u0000` cannot be converted to
    text), and a validated layout is stored verbatim — legacy `span`/`style`
    values included, which no field rule reads. One whole-document scan
    reports each `bad_value` at its field instead of letting it reach the
    insert as a 500; the value itself is never reported.
    """
    if isinstance(value, str):
        if "\x00" in value:
            errors.append({"field": field, "code": "bad_value"})
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            at = f"{field}.{key}" if field else str(key)
            if isinstance(key, str) and "\x00" in key:
                errors.append({"field": at, "code": "bad_value"})
            _nul_strings(item, at, errors)
        return
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        for index, item in enumerate(value):
            _nul_strings(item, f"{field}[{index}]", errors)


def _keys(
    value: Mapping[str, object], allowed: frozenset[str], field: str, errors: list[dict[str, str]]
) -> None:
    for key in value:
        if key not in allowed:
            errors.append({"field": f"{field}.{key}" if field else str(key), "code": "unknown_key"})


def _text(
    value: object,
    field: str,
    limit: int,
    errors: list[dict[str, str]],
    *,
    required: bool,
) -> bool:
    if value is None and not required:
        return True
    if not isinstance(value, str):
        errors.append({"field": field, "code": "type"})
        return False
    if required and not value.strip():
        errors.append({"field": field, "code": "required"})
        return False
    if len(value) > limit:
        errors.append({"field": field, "code": "out_of_range"})
        return False
    return True


def _key(value: object, field: str, seen: set[str], errors: list[dict[str, str]]) -> None:
    if not isinstance(value, str) or not value:
        errors.append({"field": f"{field}.key", "code": "required"})
        return
    if len(value) > ELEMENT_MAX:
        errors.append({"field": f"{field}.key", "code": "out_of_range"})
        return
    if value in seen:
        errors.append({"field": f"{field}.key", "code": "duplicate_key"})
        return
    seen.add(value)


def _pages(value: object, field: str, last: bool, errors: list[dict[str, str]]) -> int:
    """The fixed pages this section promises; 0 for a dynamic budget."""
    if value == DYNAMIC:
        if not last:
            errors.append({"field": field, "code": "not_last"})
        return 0
    if value is None:
        # Absent is a dynamic budget too, which only the last section may have.
        if not last:
            errors.append({"field": field, "code": "not_last"})
        return 0
    if not isinstance(value, int) or isinstance(value, bool):
        errors.append({"field": field, "code": "type"})
        return 0
    if value < PAGES_MIN or value > edition_pages_max():
        errors.append({"field": field, "code": "out_of_range"})
        return 0
    return value


def _feed(value: object, field: str, errors: list[dict[str, str]]) -> None:
    if value is None:
        return
    if not isinstance(value, Mapping):
        errors.append({"field": field, "code": "type"})
        return
    _keys(value, FEED_KEYS, field, errors)
    for key in FEED_KEYS - {"groups"}:
        _names(value.get(key), f"{field}.{key}", errors)
    _groups(value.get("groups"), f"{field}.groups", errors)


def _groups(value: object, field: str, errors: list[dict[str, str]]) -> None:
    """A list of term lists, each a conjunction (ADR-0052).

    The outer list is OR, as a flat `tags` list is; every term inside one group
    must match. Each group is validated as a list of short names, so a group is
    never empty and never a bare string.
    """
    if value is None:
        return
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        errors.append({"field": field, "code": "type"})
        return
    if len(value) > SELECTION_MAX:
        errors.append({"field": field, "code": "out_of_range"})
        return
    for index, group in enumerate(value):
        at = f"{field}[{index}]"
        if not isinstance(group, Sequence) or isinstance(group, (str, bytes)):
            errors.append({"field": at, "code": "type"})
            continue
        if not group:
            errors.append({"field": at, "code": "out_of_range"})
            continue
        _names(group, at, errors)


def _names(value: object, field: str, errors: list[dict[str, str]]) -> None:
    """A list of short names. Absent is fine; a bare string is not a list."""
    if value is None:
        return
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        errors.append({"field": field, "code": "type"})
        return
    if len(value) > SELECTION_MAX:
        errors.append({"field": field, "code": "out_of_range"})
        return
    for index, name in enumerate(value):
        if not isinstance(name, str) or not name.strip() or len(name) > ELEMENT_MAX:
            errors.append({"field": f"{field}[{index}]", "code": "type"})


def _window(value: object, field: str, errors: list[dict[str, str]]) -> None:
    if value is None:
        return
    if not isinstance(value, str):
        errors.append({"field": field, "code": "type"})
        return
    try:
        window_delta(value)
    except ValueError:
        errors.append({"field": field, "code": "bad_value"})


def _rank(value: object, field: str, errors: list[dict[str, str]]) -> None:
    if value is None:
        return
    if not isinstance(value, str):
        errors.append({"field": field, "code": "type"})
        return
    if value not in RANKERS:
        errors.append({"field": field, "code": "bad_value"})


def _cap(value: object, field: str, errors: list[dict[str, str]]) -> None:
    if value is None:
        return
    if not isinstance(value, int) or isinstance(value, bool):
        errors.append({"field": field, "code": "type"})
        return
    if value < 0 or value > MAX_ITEMS_PER_EDITION:
        errors.append({"field": field, "code": "out_of_range"})


def _flag(value: object, field: str, errors: list[dict[str, str]]) -> None:
    if value is not None and not isinstance(value, bool):
        errors.append({"field": field, "code": "type"})


def _later_keys(sections: Sequence[object], index: int) -> frozenset[str]:
    """The section keys that print at or after this one.

    A contents pointer names a page the reader has not turned to yet, so a
    section that printed earlier cannot be a target (ADR-0045 §2).
    """
    keys: set[str] = set()
    for section in sections[index:]:
        if isinstance(section, Mapping):
            key = section.get("key")
            if isinstance(key, str):
                keys.add(key)
    return frozenset(keys)


def _blocks(
    value: object,
    section_field: str,
    errors: list[dict[str, str]],
    *,
    later: frozenset[str],
) -> None:
    """A section's blocks. Absent is legal: the composer prints one `main` block."""
    if value is None:
        return
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        errors.append({"field": f"{section_field}.blocks", "code": "type"})
        return
    if not value:
        errors.append({"field": f"{section_field}.blocks", "code": "required"})
        return
    seen: set[str] = set()
    for index, block in enumerate(value):
        field = f"{section_field}.blocks[{index}]"
        if not isinstance(block, Mapping):
            errors.append({"field": field, "code": "type"})
            continue
        _keys(block, BLOCK_KEYS, field, errors)
        _key(block.get("key"), field, seen, errors)
        _block_selection(block.get("selection"), f"{field}.selection", errors)
        _block_max(block.get("max"), f"{field}.max", errors)
        if block.get("style") is not None and block.get("style") not in BLOCK_STYLES:
            errors.append({"field": f"{field}.style", "code": "bad_value"})
        _choice(block.get("look"), f"{field}.look", LOOK_NAMES, errors)
        _choice(block.get("width"), f"{field}.width", WIDTHS, errors)
        _choice(block.get("height"), f"{field}.height", HEIGHTS, errors)
        _flag(block.get("allow_archive"), f"{field}.allow_archive", errors)
        _contents(block, field, later=later, errors=errors)


def _contents(
    block: Mapping[str, object],
    field: str,
    *,
    later: frozenset[str],
    errors: list[dict[str, str]],
) -> None:
    """A contents block's targets: required on that look, refused on any other.

    Two selection rules for one block is the drift this repository keeps paying
    for, so `from` and `tags` exist only where they mean something (ADR-0045 §2).
    """
    is_contents = block.get("look") == "contents"
    names = block.get("from")
    tags = block.get("tags")
    if is_contents and block.get("allow_archive") is True:
        # A pointer names a story another section prints in full, so a contents
        # block has no items of its own to fill from the archive (ADR-0059).
        # Only `true` is refused: papers saved before this rule carry the key
        # as `false` on every block, and refusing them would fail a valid save.
        errors.append({"field": f"{field}.allow_archive", "code": "bad_value"})
    if not is_contents:
        for key in ("from", "tags"):
            if block.get(key) is not None:
                errors.append({"field": f"{field}.{key}", "code": "bad_value"})
        return
    if names is None or names == []:
        # A contents block with no target is nothing: it would print an empty
        # band and the reader would read a bug (ADR-0045, Consequences).
        errors.append({"field": f"{field}.from", "code": "required"})
        return
    _names(names, f"{field}.from", errors)
    _names(tags, f"{field}.tags", errors)
    if not isinstance(names, Sequence) or isinstance(names, (str, bytes)):
        return
    for index, name in enumerate(names):
        if isinstance(name, str) and name not in later:
            errors.append({"field": f"{field}.from[{index}]", "code": "bad_value"})


def _block_selection(value: object, field: str, errors: list[dict[str, str]]) -> None:
    if value is None:
        return
    if not isinstance(value, Mapping):
        errors.append({"field": field, "code": "type"})
        return
    _keys(value, BLOCK_SELECTION_KEYS, field, errors)
    for key in BLOCK_SELECTION_KEYS - {"media", "groups"}:
        _names(value.get(key), f"{field}.{key}", errors)
    _groups(value.get("groups"), f"{field}.groups", errors)
    media = value.get("media")
    if media is not None and media not in PANEL_MEDIA | {"any", "text"}:
        errors.append({"field": f"{field}.media", "code": "bad_value"})


def _choice(
    value: object, field: str, allowed: frozenset[str], errors: list[dict[str, str]]
) -> None:
    """A name from a closed set. Absent is legal: the default applies."""
    if value is None:
        return
    if not isinstance(value, str):
        errors.append({"field": field, "code": "type"})
        return
    if value not in allowed:
        errors.append({"field": field, "code": "bad_value"})


def _block_max(value: object, field: str, errors: list[dict[str, str]]) -> None:
    if value is None:
        return
    if not isinstance(value, int) or isinstance(value, bool):
        errors.append({"field": field, "code": "type"})
        return
    if value < BLOCK_MAX_MIN or value > BLOCK_MAX_MAX:
        errors.append({"field": field, "code": "out_of_range"})


def _type_spec(value: object, errors: list[dict[str, str]]) -> None:
    """The edition's frozen type. Absent keeps the defaults; present must print.

    The closed sets here are the ones the renderer already owns: a bundled face
    (`typography.FACE_FILES`) and a page size (`sheet.PAGE_SIZES_MM`).
    """
    if value is None:
        return
    if not isinstance(value, Mapping):
        errors.append({"field": "type", "code": "type"})
        return
    _keys(value, TYPE_KEYS, "type", errors)
    family = value.get("family", TypeSpec().family)
    weight = value.get("weight", TypeSpec().weight)
    if (family, weight, False) not in FACE_FILES:
        errors.append({"field": "type.family", "code": "bad_value"})
    else:
        try:
            TypeSpec(
                family=family,
                weight=weight,
                size_px=value.get("size_px", TypeSpec().size_px),
                leading_px=value.get("leading_px", TypeSpec().leading_px),
                column_px=value.get("column_px", TypeSpec().column_px),
            )
        except (ValueError, LookupError, TypeError):
            errors.append({"field": "type", "code": "bad_value"})
    if value.get("page", "a4") not in PAGE_SIZES_MM:
        errors.append({"field": "type.page", "code": "bad_value"})
    margins = value.get("margin_mm")
    if margins is not None:
        whole = (
            isinstance(margins, Mapping)
            and not set(margins) - {"top", "right", "bottom", "left"}
            and all(isinstance(v, int) and not isinstance(v, bool) for v in margins.values())
        )
        if not whole:
            errors.append({"field": "type.margin_mm", "code": "bad_value"})
        elif not all(MARGIN_MIN_MM <= v <= MARGIN_MAX_MM for v in margins.values()):
            # A margin the page cannot hold is refused here, not at compose: a
            # paper printed with no room for type has no page to draw.
            errors.append({"field": "type.margin_mm", "code": "bad_value"})
        else:
            try:
                PageGeometry(page="a4", margin_mm=Margins(**margins))  # type: ignore[arg-type]
            except (ValueError, TypeError):
                errors.append({"field": "type.margin_mm", "code": "bad_value"})
