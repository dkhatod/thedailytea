"""What a default-tag change would do to a reader's sources, before it happens.

The owner approved default origin and kind tags, and approved converting a
custom tag that collides with a kind word into a renameable source label
(ADR-0088 am.30, `docs/composition-engine.md`). A change like that can alter what a
stored section selects, so it runs behind a deterministic, per-user report. This module
computes the report's per-source half. It is pure: the caller supplies the sources and
the kinds each plugin declares. It reads nothing and writes nothing.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.curated.contracts.kind_policy import KIND_WORDS

# A converted label keeps the reader's word where possible, so a section that
# used it still finds the source. This suffix marks the label as the reader's.
LABEL_SUFFIX = "-label"
LABEL_TRIES = 20


@dataclass(frozen=True, slots=True)
class TagChange:
    """One source's tags before and after, with the reason for each move."""

    source_id: uuid.UUID
    alias: str
    before: tuple[str, ...]
    after: tuple[str, ...]
    # Tags whose meaning changes: a kind word the source does not declare.
    converted: tuple[str, ...]
    # Declared kinds the source should carry but does not.
    added: tuple[str, ...]

    @property
    def changed(self) -> bool:
        return self.before != self.after


def plan_tag_changes(
    sources: list[tuple[uuid.UUID, str, tuple[str, ...]]],
    declared: dict[uuid.UUID, tuple[str, ...]],
) -> tuple[TagChange, ...]:
    """Plan the tag edit for every source, in alias order.

    `sources` carries `(source_id, alias, tags)` and `declared` the kinds each
    source's plugin can emit. A declared kind is added when missing. A kind word
    the source does not declare is a collision: it did not mean "this kind"
    before, and it cannot be allowed to start meaning that, so it becomes a
    label instead. Custom tags that are not kind words are never touched.
    """
    planned: list[TagChange] = []
    for source_id, alias, tags in sorted(sources, key=lambda row: (row[1], str(row[0]))):
        kinds = tuple(kind.casefold() for kind in declared.get(source_id, ()))
        present = tuple(tag.casefold() for tag in tags)
        taken = set(present)

        converted: list[str] = []
        kept: list[str] = []
        for tag in present:
            if tag in KIND_WORDS and tag not in kinds:
                label = _free_label(tag, taken)
                taken.add(label)
                converted.append(tag)
                kept.append(label)
            else:
                kept.append(tag)

        added = tuple(kind for kind in kinds if kind not in taken)
        planned.append(
            TagChange(
                source_id=source_id,
                alias=alias,
                before=present,
                after=(*kept, *added),
                converted=tuple(converted),
                added=added,
            )
        )
    return tuple(planned)


def _free_label(tag: str, taken: set[str]) -> str:
    """A label that keeps the reader's word and is not already on the source."""
    for index in range(LABEL_TRIES):
        candidate = f"{tag}{LABEL_SUFFIX}" if index == 0 else f"{tag}{LABEL_SUFFIX}-{index}"
        if candidate not in taken:
            return candidate
    raise ValueError(f"no free label for {tag!r}")


__all__ = ["LABEL_SUFFIX", "TagChange", "plan_tag_changes"]
