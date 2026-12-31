"""The From More candidate pool and the compose's blurb cache (page end)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from app.curated.contracts.editorial import EditorialPlan

from .page_end_words import _blurb_key


@dataclass
class MoreWords:
    """One compose's blurb verdicts, each read once for the material that earns it.

    The page end asks `blurb_of` for every candidate on every hole of every re-compose: 25,632
    times for one real night, against 72 distinct inputs. The verdict depends only on the item's
    own words (the key above), so one reading per key is the same answer. The object is created
    by the caller that owns the compose and never shared between requests.
    """

    min_chars: int
    """The threshold the compose that owns this cache stated; `more_pool` refuses another."""
    verdicts: dict[bytes, str] = field(default_factory=dict)
    digests: dict[int, tuple[object, bytes]] = field(default_factory=dict)

    def of(self, item: object) -> str:
        """The item's blurb, or the empty string when its own words do not state one."""
        token = id(item)
        seen = self.digests.get(token)
        if seen is None or seen[0] is not item:
            seen = (item, _blurb_key(item, self.min_chars))
            self.digests[token] = seen
        key = seen[1]
        found = self.verdicts.get(key)
        if found is None:
            found = _blurb(item, self.min_chars)
            self.verdicts[key] = found
        return found


def _blurb(item: object, min_chars: int) -> str:
    from . import page_end

    return page_end.blurb_of(item, min_chars)


def more_pool(
    plan: EditorialPlan,
    printed: frozenset[str] | set[str],
    limit: int,
    facts: Mapping[str, object] | None = None,
    *,
    min_blurb_chars: int = 0,
    kinship: frozenset[str] | set[str] = frozenset(),
    words: MoreWords | None = None,
    eligible_ids: set[str] | None = None,
) -> list[str]:
    """The stories a band may spotlight: More's pool, in the editor's own rank (D172).

    The caller can restrict offers to the reading story's own desk. `plan.order` is the editor's
    rank: every item the paper placed,
    feature or row. A story prints once: anything already printed (a read, a row, a brief, an
    earlier band) is out. Kinship to the read's topic breaks a NEAR tie — a related story may pass
    one a single rank above it, never a rank gap.

    The eligibility gate and a cached verdict must read one threshold: a cache made for another
    is refused, never read under this call's number.
    """
    from ..more_entries import unprinted_pool

    ranked: list[tuple[int, int, str]] = []
    for rank, item_id in enumerate(unprinted_pool(plan)):
        if item_id in printed or (eligible_ids is not None and item_id not in eligible_ids):
            continue
        if facts is not None and item_id in facts and min_blurb_chars:
            if words is None:
                earned = _blurb(facts[item_id], min_blurb_chars)
            else:
                if words.min_chars != min_blurb_chars:
                    raise ValueError(
                        "the blurb cache answers a different threshold: "
                        f"made for {words.min_chars} characters, asked for {min_blurb_chars}"
                    )
                earned = words.of(facts[item_id])
            if not earned:
                continue
        near = 1 if item_id in kinship else 0
        ranked.append((rank - near, rank, item_id))
    ranked.sort()
    return [item_id for _, _, item_id in ranked[:limit]]
