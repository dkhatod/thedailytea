"""The stored payload body indices behind the facts blocks a page prints.

The facts cleaner drops page chrome and joins blocks, so its own index is not the
index a saved highlight's `block_index` names. The stored payload body is the one
identity both the printed `body:N` group and the saved mark point at; these helpers
carry that index from the untouched payload through the source-furniture filter and
the adapter's body. It is a facts-only handoff: the block field is excluded from
every stored plan and reader wire projection.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.facts import BodyBlock


def stored_body_positions(original: object, stripped: object) -> tuple[int, ...] | None:
    """The original index of each payload body entry the source-furniture filter kept."""
    if not isinstance(original, list) or not isinstance(stripped, list):
        return None
    by_object: dict[int, list[int]] = {}
    for index, entry in enumerate(original):
        by_object.setdefault(id(entry), []).append(index)
    positions: list[int] = []
    used: set[int] = set()
    for entry in stripped:
        candidates = by_object.get(id(entry), [])
        found = next((one for one in candidates if one not in used), None)
        if found is None:
            found = next(
                (
                    index
                    for index, candidate in enumerate(original)
                    if index not in used and candidate == entry
                ),
                None,
            )
        if found is None:
            return None
        used.add(found)
        positions.append(found)
    return tuple(positions)


def with_stored_indices(
    blocks: Sequence[BodyBlock], positions: tuple[int, ...] | None
) -> list[BodyBlock]:
    """The adapter's blocks labelled with their index in the untouched stored payload body."""
    if positions is None:
        return list(blocks)
    out: list[BodyBlock] = []
    for block in blocks:
        index = block.source_index
        if index is not None and 0 <= index < len(positions):
            out.append(block.model_copy(update={"source_index": positions[index]}))
        else:
            out.append(block)
    return out
