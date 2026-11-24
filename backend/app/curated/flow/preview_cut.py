"""Select the body material printed for a feature."""

from collections.abc import Mapping

from app.curated.contracts.editorial import Feature, PullQuote
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .columns import Item
from .pieces import body_items


def feature_body(
    style: Style,
    feature: Feature,
    item: ItemFacts,
    cuts: Mapping[str, Cut],
    column_width: int,
    type_scale: TypeScale,
    scale: float,
    drawn: set[str],
    pull: PullQuote | None = None,
) -> list[Item]:
    """Print the whole body or the opening paragraphs of a preview."""
    if feature.mode == "full":
        return body_items(
            style,
            item,
            cuts,
            column_width,
            type_scale,
            drawn=drawn,
            pull=pull,
        )
    count = _preview_paragraphs(style, item, scale)
    body = list(item.body[:count])
    # A preview can stop on an author's mark. It separates nothing at this new edge,
    # so the cut drops it; the full body still holds the break in its own place.
    while body and body[-1].kind == "divider":
        body.pop()
    return body_items(
        style,
        item.model_copy(update={"body": body}),
        cuts,
        column_width,
        type_scale,
        drawn=drawn,
    )


def _preview_paragraphs(style: Style, item: ItemFacts, scale: float) -> int:
    """How many paragraphs a preview prints: the style's row, one more or one fewer."""
    base = int(style.fit.moves[2].params.get("preview_paragraphs", 3))
    count = base + (1 if scale > 0.25 else -1 if scale < -0.25 else 0)
    paragraphs = 0
    for block in item.body:
        if block.kind != "paragraph":
            break
        paragraphs += 1  # a preview keeps its opening paragraphs and stops at a heading
    return max(1, min(count, paragraphs))
