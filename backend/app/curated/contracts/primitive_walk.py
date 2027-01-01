"""Walk a block's primitive tree depth first."""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from .block_language import Primitive


def walk_primitives(children: Sequence[Primitive]) -> Iterator[Primitive]:
    for primitive in children:
        yield primitive
        yield from walk_primitives(primitive.children)
