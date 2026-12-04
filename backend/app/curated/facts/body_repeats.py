"""Identify the narrow source-extraction repeat that is safe to state and remove."""

from app.curated.contracts.facts import BodyBlock


def is_adjacent_paragraph_copy(
    block: BodyBlock, previous: BodyBlock | None, *, adjacent: bool, minimum_words: int
) -> bool:
    """Preserve short refrains and separated repetitions; remove only exact long copies."""
    return bool(
        adjacent
        and previous is not None
        and block.kind == previous.kind == "paragraph"
        and block.text
        and block.text == previous.text
        and len(block.text.split()) >= minimum_words
    )
