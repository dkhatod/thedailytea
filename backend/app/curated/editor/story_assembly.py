"""Turn grouped stories into editor inputs and the plan's ALSO lines.

One story is scored once: only its principal reaches the selector. The members stay in
this record so the plan can print them under that principal, count the ones it does not
set, and still account for every item exactly once (ADR a10 §4).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time

from app.curated.contracts.editorial import ALSO_PRINT_LIMIT, AlsoLine
from app.curated.contracts.facts import ItemFacts

from .stories import Story, also_lines, coverage_points, group_stories, source_count


@dataclass(frozen=True)
class PreparedStories:
    """What the selection and the plan need from one day's grouping."""

    stories: tuple[Story, ...]
    principals: tuple[ItemFacts, ...]
    coverage: Mapping[str, int]
    lines: Mapping[str, tuple[AlsoLine, ...]]

    def lines_for(
        self, feature_ids: Sequence[str]
    ) -> tuple[
        dict[str, tuple[AlsoLine, ...]],
        dict[str, tuple[AlsoLine, ...]],
        frozenset[str],
    ]:
        """The printed lines, the whole story for the ledger, and what goes to More.

        Every member of a featured story is consumed by its principal, so none returns as
        a rundown row. Only the first three print; the rest, and every member of a story
        the paper did not feature, are counted in More instead.
        """
        chosen = set(feature_ids)
        # The ledger writes these keys in mapping order. A set here would let
        # PYTHONHASHSEED decide the bytes of the paper's record.
        ordered = dict.fromkeys(feature_ids)
        printed = {principal: self.lines[principal][:ALSO_PRINT_LIMIT] for principal in ordered}
        whole = {principal: self.lines[principal] for principal in ordered}
        consumed: set[str] = set()
        remainder: set[str] = set()
        for story in self.stories:
            lines = self.lines[story.principal_id]
            # Only the principal may return as a row or a pairing. Every other member is
            # consumed by the story, whether the page sets it under ALSO or counts it in More.
            consumed.update(line.item_id for line in lines)
            if story.principal_id in chosen:
                remainder.update(line.item_id for line in lines[ALSO_PRINT_LIMIT:])
            else:
                remainder.update(line.item_id for line in lines)
        return printed, whole, frozenset(remainder)


#: How many days one process remembers; a compose groups one, and its plans re-ask for it.
PREPARED_MAX = 16

#: The pool's own objects -> (its day, its grouping, the pool). Keyed by `id(item)` for each
#: item, and the pool itself is held beside its answer: while it is held no id can be handed to
#: another object, so an id tuple names exactly one pool. Two captures of one day that reuse an
#: item id but hold different words are different objects, so they cannot borrow an answer.
_PREPARED: dict[tuple[int, ...], tuple[date, PreparedStories, tuple[ItemFacts, ...]]] = {}


def prepare(pool: Sequence[ItemFacts], *, day: date) -> PreparedStories:
    """Group one cut of a day, with a deterministic clock for items that state no time.

    One day's grouping is a fact about its pool, so one compose groups it once: every form and
    every lead re-cuts the same pool through `make_desk_plan`, and grouping a reader's
    3,253-item pool was the plan set's largest cost — ten groups of one pool in 76 s of 93 s
    (evidence/press-speed/compose-offline.txt). `facts/once.py` states the reasoning for one
    item; this is the same reading keyed by a pool.
    """
    ids = tuple(id(item) for item in pool)
    entry = _PREPARED.get(ids)
    if entry is not None and entry[0] == day:
        return entry[1]
    prepared = _group(pool, day=day)
    if len(_PREPARED) >= PREPARED_MAX:
        _PREPARED.clear()
    _PREPARED[ids] = (day, prepared, tuple(pool))
    return prepared


def _group(pool: Sequence[ItemFacts], *, day: date) -> PreparedStories:
    """The grouping itself, read once per pool."""
    by_id = {item.item_id: item for item in pool}
    stories = group_stories(pool, now=datetime.combine(day, time.min, tzinfo=UTC))
    return PreparedStories(
        stories=stories,
        principals=tuple(by_id[story.principal_id] for story in stories),
        coverage={
            story.principal_id: coverage_points(source_count(story, by_id)) for story in stories
        },
        lines={story.principal_id: also_lines(story, by_id) for story in stories},
    )
