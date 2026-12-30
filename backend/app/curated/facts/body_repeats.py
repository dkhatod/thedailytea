"""Identify the narrow source-extraction repeat that is safe to state and remove."""

import re

from app.curated.contracts.facts import BodyBlock

# why: the extractor's pull-quote paragraph is not the writer's refrain · ADR-0121
CLAUSE_REPEAT_MIN_WORDS = 8

_CLAUSE_BREAK = re.compile(r"(?<=[.!?;:])\s+")
_WORD_EDGE = "".join(
    map(
        chr,
        (
            32,
            9,
            10,
            13,
            46,
            44,
            59,
            58,
            33,
            63,
            34,
            39,
            40,
            41,
            91,
            93,
            123,
            125,
            45,
            0x2026,
            0x2018,
            0x2019,
            0x201C,
            0x201D,
            0x2013,
            0x2014,
        ),
    )
)


def _words(text: str) -> tuple[str, ...]:
    """A text's words with case and edge punctuation folded, for whole-token comparison."""
    normal = (word.casefold().strip(_WORD_EDGE) for word in text.split())
    return tuple(word for word in normal if word)


def _clauses(text: str) -> list[str]:
    """The sentences and semicolon/colon clauses of one paragraph."""
    return [piece for piece in _CLAUSE_BREAK.split(text) if piece.strip()]


def is_adjacent_paragraph_copy(
    block: BodyBlock, previous: BodyBlock | None, *, adjacent: bool, minimum_words: int
) -> bool:
    """Preserve short refrains and separated repetitions; remove adjacent extraction copies.

    Two shapes are an extractor's copy, never the writer's refrain: an exact long paragraph
    repeated as the next paragraph, and a short paragraph that is a whole sentence or
    semicolon/colon clause of the paragraph just before it (a pull-quote the page typed as
    prose). Only paragraph blocks are candidates, so a quote block, which prints styled
    with its attribution, is never touched.
    """
    if not (
        adjacent
        and previous is not None
        and block.kind == previous.kind == "paragraph"
        and block.text
        and previous.text
    ):
        return False
    if block.text == previous.text:
        return len(block.text.split()) >= minimum_words
    words = _words(block.text)
    previous_words = _words(previous.text)
    if len(words) < CLAUSE_REPEAT_MIN_WORDS or len(words) >= len(previous_words):
        return False
    return any(words == _words(clause) for clause in _clauses(previous.text))
