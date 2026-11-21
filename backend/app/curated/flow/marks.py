"""The natural width of a marks row."""

#: A marks part's drawing: a square for each episode and the space between two of them. The
#: reader draws the same numbers (`Primitive.svelte`, `.curated-mark`), and the plan states
#: the row's natural width so a row can give it exactly that much.
MARKS_PX = 12
MARKS_GAP_PX = 6


def marks_width(of: int | None) -> int:
    """The width a row of `of` marks draws: the squares and the spaces between them."""
    if not of or of < 1:
        return 0
    return MARKS_PX * of + MARKS_GAP_PX * (of - 1)
