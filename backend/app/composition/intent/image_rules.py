"""Which pictures print, and which are advertisements: the picture rules.

Extracted from `segments` (TASK-DK0331), which held the page model and its pictures both, and
had one line of headroom when the banner rule arrived. Nothing here changed in the move: the
functions, their order and their records are the ones `segments` had, so the plans a build
writes are byte-identical (`sha256` of `plan-a4.json` taken before and after).

`segments` imports this module, so the helpers it owns — `picture_identity`, `divider_evidence`,
`_exclusion`, `_divider_exclusion`, `NAMED_DIVIDER_SIGNALS` — are imported at call time here;
a top-level import back would cycle.
"""

from __future__ import annotations

from collections.abc import Container, Mapping, Sequence
from typing import Any, Final

from app.composition.intent.dividers import NAMED_DIVIDER_SIGNALS, divider_evidence
from app.composition.intent.records import Exclusion
from app.composition.intent.terms import Reason
from app.composition.page_bounds import image_size

__all__ = ["BANNER_ASPECT", "banner_exclusion", "find_picture_exclusions"]

#: A picture at least this much wider than it is tall — eleven times, in `long-read`'s ad banner
#: — is a banner rather than a plate a story needs. The shape fact; the position fact sits beside
#: it and neither is enough alone (ADR-0085 amendment 01, TASK-DK0331).
BANNER_ASPECT: Final[float] = 6.0


def head_until(body: Sequence[Mapping[str, Any]]) -> int:
    """Where an item's head ends: its first block of words. A picture above it is a banner."""
    return next(
        (
            at
            for at, block in enumerate(body)
            if str(block.get("kind") or "") in ("paragraph", "heading", "quote", "list")
        ),
        len(body),
    )


def banner_exclusion(
    index: int,
    shape: tuple[int, int] | None,
    body: Sequence[Mapping[str, Any]],
    sponsored: bool = False,
) -> Exclusion | None:
    """The exclusion for an advertisement's picture, or None.

    Two facts, and neither is enough alone: the **shape** is a banner (an extreme ratio), and
    the **position** is where an ad sits — over the item's head, or in a run the sponsor
    detection already claimed. A 16:9 plate at a head prints: its ratio is 1.78.
    """
    from app.composition.intent.segments import _exclusion  # cycle: see this module's docstring

    # The size is the measured one, or the one the source states in the file's own name
    # (`page_bounds.image_size`, the helper the picture rules already trust). `long-read`'s ad
    # banner has no measurement in the store and its name says `1100x100`: the fact is in the
    # source either way, and the rule does not invent a third.
    size = shape or image_size(body[index])
    ratio = (size[0] / size[1]) if size and size[1] else 0.0
    if ratio < BANNER_ASPECT:
        return None
    at = "sponsor-run" if sponsored else ("item-head" if index < head_until(body) else "")
    if not at:
        return None
    params = {"block": index, "aspect": round(ratio, 2), "at": at}
    return _exclusion("sponsor-banner", "excluded.sponsor-banner", index, params)


def find_picture_exclusions(
    body: Sequence[Mapping[str, Any]],
    *,
    suppressed: Container[int] = (),
    shapes: Mapping[int, tuple[int, int]] | None = None,
    column_w: float = 0.0,
    sponsor_identities: Mapping[str, int] | None = None,
) -> tuple[tuple[Exclusion, ...], tuple[Reason, ...]]:
    """The pictures that do not print, and the repeats that print because sameness is uncertain.

    Three rules, in this order, each needing different evidence (ADR-0075 amendment 03, Q26):

    0. **the advertiser's artwork is not printed again** (Q26): an identity the sponsor detection
       already excluded is `excluded.sponsor-repeat` wherever else it appears, with
       `first_excluded_at_block`. Not a divider: the reader does not see it because we do not print
       advertisements;
    1. **a known divider is removed wherever it appears** (item 1): the block's `alt`, its `role`,
       or the asset's identity path names a linebreak, divider, separator, rule or ornament.
       Recorded `separator.divider` with `evidence` = `alt`, `role` or `name`, and the measured
       height and ratio riding along. Shape and repetition are **not** evidence of intent, so a
       wide screenshot that repeats is not called a divider;
    2. **a picture prints at most once per article** (item 2): a later occurrence of an identity
       that already printed is `picture.repeat` with `first_printed_at_block` - a picture the
       reader already has. An occurrence another rule excluded never printed, so it is not the
       first print a later copy repeats. Nothing is suppressed across articles (item 3).

    Identity suppresses, so it must not collide (item 4, Q34): when the normalisation cannot prove
    two occurrences are one picture, the occurrence **prints** and records
    `picture.identity-uncertain` with `why`. Every suppressed occurrence is recorded: a divider,
    a repeat and a sponsor repeat are all on the excluded side of `printed + excluded = source`,
    so the source audit keeps each one (item 5).
    """
    from app.composition.intent.segments import (
        _divider_exclusion,
        _exclusion,
        picture_identity,
    )

    sponsors = sponsor_identities or {}
    printed: dict[str, int] = {}
    dropped: list[Exclusion] = []
    kept: list[Reason] = []
    for index, block in enumerate(body):
        ident = picture_identity(block)
        if ident is None or index in suppressed:
            continue
        evidence = divider_evidence(block, ident, (shapes or {}).get(index), column_w)
        earlier = printed.get(ident.asset)
        first_excluded = sponsors.get(ident.asset)
        named = evidence is not None and evidence.signal in NAMED_DIVIDER_SIGNALS
        banner = banner_exclusion(
            index, (shapes or {}).get(index), body, first_excluded is not None
        )
        if named:
            # The publisher said what this asset is, and that outranks where it was excluded before:
            # a paid run may carry the publisher's own `linebreak` asset.
            dropped.append(_divider_exclusion(index, ident.asset, evidence))
        elif first_excluded is not None:
            dropped.append(
                _exclusion(
                    "sponsor-repeat",
                    "excluded.sponsor-repeat",
                    index,
                    {"identity": ident.asset, "first_excluded_at_block": first_excluded},
                )
            )
        elif banner is not None:
            # An advertisement's picture is the same class as its text (ADR-0085 amendment 01).
            # Asked **after** the identity facts: one block, one reason, and the reason names the
            # most specific fact that holds. A sponsor's own identity (it was excluded as the
            # sponsor's artwork already) is more specific than "wide and near the head", so
            # `sponsor-repeat` wins there and the banner code keeps firing for a wide picture no
            # sponsor detection claimed — page 9's row 0.
            dropped.append(banner)
        elif earlier is None:
            printed[ident.asset] = index
        elif ident.why is None:
            dropped.append(
                _exclusion(
                    "repeat",
                    "picture.repeat",
                    index,
                    {"identity": ident.asset, "first_printed_at_block": earlier},
                )
            )
        else:
            kept.append(
                Reason(
                    "repeat",
                    "picture.identity-uncertain",
                    {"identity": ident.asset, "block": index, "why": ident.why},
                )
            )
    return tuple(dropped), tuple(kept)


