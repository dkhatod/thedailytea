"""A paper's treatment of one source: how it prints, not whether it prints.

The owner's decision (plan §8.0, "Settings at scale"; migration 0022) puts one treatment
on **the paper's link to a source** (`profile_sources.treatment`), so the same source can
be featured in one paper and listed in another (ADR-0092 amendment). Two values:

- **`list_only`** — the reader wants the source's items listed, not given room. The item
  is never a feature, never the lead, never a pairing line and never an end notice: it is
  a rundown row that states `treatment.list_only`.
- **`always_feature`** — the reader wants it featured first. It is the first **candidate**
  within its own desk's share, and it states `treatment.always_feature`. It is a
  preference, not a bigger sitting: the minute budget, the mode and every other rule
  still decide whether and how it prints, so a sixty-minute item in a five-minute
  sitting is still a row.

`None` is not a third treatment: it is a source the reader has said nothing about, and
the ordinary order applies. A value the contract does not carry is treated the same way,
so a drifted link never changes a paper.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts

from .types import Edition

#: A source prints as a rundown row, and says so.
LIST_ONLY = "list_only"

#: A source is a feature candidate before the rest.
ALWAYS_FEATURE = "always_feature"

#: The values a paper's link to a source may state (`repositories.library.TREATMENTS`).
TREATMENTS = frozenset({ALWAYS_FEATURE, LIST_ONLY})


def treatment_of(item: ItemFacts, edition: Edition) -> str | None:
    """The treatment this paper gives the item's source, or `None`."""
    stated = edition.source_treatment.get(item.source_id)
    return stated if stated in TREATMENTS else None


def may_feature(item: ItemFacts, edition: Edition) -> bool:
    """Whether the reader left this source free to be given room at all."""
    return treatment_of(item, edition) != LIST_ONLY


def always_first(item: ItemFacts, edition: Edition) -> bool:
    """Whether the reader asked for this source's items before the rest."""
    return treatment_of(item, edition) == ALWAYS_FEATURE


def feature_reason(item: ItemFacts, edition: Edition) -> Reason | None:
    """The reason an always-featured item states, or `None` when the reader said nothing."""
    if not always_first(item, edition):
        return None
    return Reason(kind="signal", code="treatment.always_feature")


def row_reason(item: ItemFacts, edition: Edition) -> Reason | None:
    """The reason a list-only item's row states, or `None` when the reader said nothing."""
    if may_feature(item, edition):
        return None
    return Reason(kind="limit", code="treatment.list_only")
