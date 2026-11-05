"""Reading-unit measurement: how much text a unit prints, and its width.

Clipping the units of a reading unit to their line maxima, and the measure

of a block at the width its type is set to. The composer uses this to decide

what fits; the check uses it to say what a page may not print past

(`docs/page-contract.md` §4, §5).

"""



from __future__ import annotations

from dataclasses import dataclass

from app.composition.page_bounds import (
    BRIEF_BODY_LINES,
    BRIEF_HEADLINE_LINES,
    GRID_COLUMNS,
    GRID_GUTTER_PX,
    MIN_MEASURE_CHARS,
    POINTER_MAX_LINES,
    TEXT_COLUMNS_MIN_SPAN,
)
from app.composition.typography import TypeSpec, clip_to_lines, measure_chars

# --- Unit measurement ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Clip:
    """The text a reading unit prints, and what it cost."""

    text: str
    lines: int
    truncated: bool


def clip_lines(text: str, spec: TypeSpec, max_lines: int) -> Clip:
    """Clip `text` to at most `max_lines` at a word boundary, with an ellipsis.

    The measurement lives in `typography.clip_to_lines`; this function only
    names the contract's units on top of it, so there is one clipper, not two.
    """
    clipped, lines = clip_to_lines(text, spec, max_lines)
    return Clip(clipped, lines, truncated=clipped != text)


def brief_text(item_text: str, spec: TypeSpec) -> Clip:
    """The body text a brief prints: at most BRIEF_BODY_LINES lines."""
    return clip_lines(item_text, spec, BRIEF_BODY_LINES)


def brief_headline(title: str, spec: TypeSpec) -> Clip:
    """The headline a brief prints: at most BRIEF_HEADLINE_LINES lines."""
    return clip_lines(title, spec, BRIEF_HEADLINE_LINES)


def pointer_headline(title: str, spec: TypeSpec) -> Clip:
    """The headline a pointer prints: at most POINTER_MAX_LINES lines."""
    return clip_lines(title, spec, POINTER_MAX_LINES)


def text_columns(span: int, *, columns: int = GRID_COLUMNS) -> int:
    """How many text columns a block of this span sets."""
    return 2 if min(span, columns) >= TEXT_COLUMNS_MIN_SPAN else 1


def column_px_of(
    span: int,
    text_columns_count: int,
    *,
    content_width_px: int,
    columns: int = GRID_COLUMNS,
    gutter_px: int = GRID_GUTTER_PX,
) -> int:
    """The text width of one column inside a block covering `span` columns."""
    block_px = (content_width_px + gutter_px) * span // columns - gutter_px
    if text_columns_count <= 1:
        return block_px
    return max(1, (block_px - (text_columns_count - 1) * gutter_px) // text_columns_count)


def min_reading_span(
    spec: TypeSpec,
    *,
    content_width_px: int,
    columns: int = GRID_COLUMNS,
    gutter_px: int = GRID_GUTTER_PX,
) -> int:
    """The narrowest span whose one-column measure keeps MIN_MEASURE_CHARS.

    A block authored narrower than this is widened by the composer: a line of
    16 characters is not a reading line, whatever the layout asked for.
    """
    for span in range(1, columns + 1):
        if (
            measure_of(
                span,
                1,
                spec,
                content_width_px=content_width_px,
                columns=columns,
                gutter_px=gutter_px,
            )
            >= MIN_MEASURE_CHARS
        ):
            return span
    return columns


def measure_of(
    span: int,
    text_columns_count: int,
    spec: TypeSpec,
    *,
    content_width_px: int,
    columns: int = GRID_COLUMNS,
    gutter_px: int = GRID_GUTTER_PX,
) -> int:
    """Characters per line of a block, at the width its type is set to."""
    return measure_chars(
        spec,
        column_px_of(
            span,
            text_columns_count,
            content_width_px=content_width_px,
            columns=columns,
            gutter_px=gutter_px,
        ),
    )
