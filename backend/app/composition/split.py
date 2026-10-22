"""Splitting a story between blocks (docs/composer-design.md §8, §12).

A story that does not fit its space continues elsewhere. The composer never
rewrites it to fit: it cuts **between blocks** — a paragraph, a list item, a
heading — and never inside a sentence. A block that cannot fit on its own means
the story cannot start in that space at all; the caller decides where it goes
instead of clipping a sentence.

The result is a range of blocks, not a string, because the row that prints
part 2 has to be able to say which blocks it shows (`block_start`,
`block_end`). A part that could not name its own text would be a row the
renderer cannot draw.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.composition.typography import TypeSpec, lines_of


@dataclass(frozen=True, slots=True)
class Split:
    """The blocks that print here, and the blocks that continue elsewhere.

    `head` and `tail` concatenate back to the original block list, in order:
    nothing is dropped, nothing is invented.
    """

    head: tuple[str, ...] = ()
    tail: tuple[str, ...] = ()

    @property
    def split(self) -> bool:
        return bool(self.head) and bool(self.tail)


def split_blocks(
    blocks: Sequence[str],
    *,
    title: str | None,
    capacity_lines: int,
    spec: TypeSpec,
) -> Split:
    """The longest run of whole blocks that fits `capacity_lines`.

    The title prints with the first part, so its lines are charged before any
    block is. `capacity_lines` is a hard ceiling: the head is measured with the
    same measurer the page was laid out with, so it cannot overflow the space
    the caller reserved.
    """
    if capacity_lines < 1:
        raise ValueError("capacity_lines must be at least one")
    if not blocks:
        return Split()

    remaining = capacity_lines - (lines_of(title, spec) if title else 0)
    if remaining < 1:
        return Split(head=(), tail=tuple(blocks))

    taken = 0
    for index in range(len(blocks)):
        candidate = "\n".join(blocks[: index + 1])
        if lines_of(candidate, spec) > remaining:
            break
        taken = index + 1

    return Split(head=tuple(blocks[:taken]), tail=tuple(blocks[taken:]))
