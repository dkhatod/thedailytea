"""A body's own numbers: where its story starts, its words to a block, its paragraphs.

Three readers ask the same questions of the same body while one paper is built — the cut prices
an ending, the ledger prices a seat, the direction prices a line — and each of them used to walk
the body again from its first block. That is why a reader with 4,463 items spent 25 minutes
pricing them (evidence/press-speed/compose-stages.txt): the selector asked for the same prefix
sum thousands of times.

The numbers here are exact, not estimates. `printed_atom_words`'s body view adds a block's words
when the block prints prose (`PROSE_KINDS`), so a running total over the body is the same sum
taken once; `paragraphs` counts the block kinds the reader sees as paragraphs, which is a count,
so its prefixes are exact too. `start` is the one reading that is not arithmetic: the story
begins after a newsletter's signed preamble and the chrome at the head of a page
(`body_text.legal_start`).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import PROSE_KINDS

from .body_text import legal_start
from .once import once


@dataclass(frozen=True)
class BodyIndex:
    """One body, read once: its story's first block and its prefixes."""

    start: int
    blocks: int
    #: Story words through block `i - 1`, for every `i` in `0..blocks`. Not from `start`: the
    #: prefix is a property of the body, and one subtraction answers every prefix of it.
    counted: tuple[int, ...]
    #: Word-bearing paragraphs through block `i - 1`, for every `i` in `0..blocks`.
    explained: tuple[int, ...]

    def _end(self, upto: int | None) -> int:
        """The block a prefix stops after, as every cut caller states it: inclusive."""
        return self.blocks if upto is None else min(upto + 1, self.blocks)

    def words(self, upto: int | None = None) -> int:
        """Story words through block `upto`, past the head chrome."""
        end = self._end(upto)
        return self.counted[end] - self.counted[self.start] if end > self.start else 0

    def paragraphs(self, upto: int | None = None) -> int:
        """Word-bearing paragraphs through block `upto`, past the head chrome."""
        end = self._end(upto)
        return self.explained[end] - self.explained[self.start] if end > self.start else 0

    @property
    def total(self) -> int:
        """Story words in the whole body."""
        return self.words()

    @classmethod
    def of(cls, item: ItemFacts) -> BodyIndex:
        """Read one body: one pass for the prefixes, one reading for the story's start."""
        counted = [0]
        explained = [0]
        for block in item.body:
            words = block.words or 0
            counted.append(counted[-1] + (words if block.kind in PROSE_KINDS else 0))
            explained.append(
                explained[-1] + (1 if block.kind == "paragraph" and words > 0 else 0)
            )
        return cls(
            start=legal_start(item.body),
            blocks=len(item.body),
            counted=tuple(counted),
            explained=tuple(explained),
        )


def body_index(item: ItemFacts) -> BodyIndex:
    """This item's body index, read once for the compose.

    Keyed by the item alone: no rule, role or speed can change where a story starts or how long
    its prefix is, so there is nothing else to name.
    """
    return once(item, "body_index", lambda: BodyIndex.of(item))
