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
from typing import Any

from app.composition.intent.dividers import NAMED_DIVIDER_SIGNALS, divider_evidence
from app.composition.intent.records import Exclusion
from app.composition.intent.terms import Reason

__all__ = ["find_picture_exclusions"]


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
        if evidence is not None and evidence.signal in NAMED_DIVIDER_SIGNALS:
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


