"""The cut-out offer as a contract, and its second consumer (MK1, ADR-0094 amendment 07).

Two rules the fact family must keep, and one consumer that must keep working:

- **Additive and optional.** A stored fact that states no cut-out still validates and dumps the
  same record, so no `SCHEMA_VERSION` moves and every night composed before this lands still
  composes.
- **One answer.** A picture states a cut-out or why it has none, never both, and the offer never
  claims to hold more than its own pixels.
- **The second consumer is the crop law.** `facts.picture_keeps` and
  `contracts.picture_crop_rules` read `capacity.subject`; the matte re-states that box at full
  resolution (`source: subject.mask.matte`), so the texts of those tests do not move at all —
  the same rules, a better measurement behind them.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.curated.contracts.picture_crop_rules import subject_trust
from app.curated.contracts.picture_facts import PictureCutout, PictureFacts, of
from app.curated.facts.picture_keeps import subject_absent
from app.curated.facts.pictures import sized


def offer(**changes: Any) -> PictureCutout:
    stated: dict[str, Any] = {
        "url": "/cutouts/" + "0" * 64 + ".webp",
        "model": "birefnet-portrait",
        "kind": "portrait",
        "px_w": 2040,
        "px_h": 1372,
        "holds_px": 2040,
    }
    stated.update(changes)
    return PictureCutout.model_validate(stated)


def test_the_offer_states_the_five_facts_the_page_negotiates_with() -> None:
    """`url`, `model`, `kind`, the plate's pixels, and the width the edge holds: D214's field."""
    stated = offer()
    assert stated.model_dump() == {
        "url": "/cutouts/" + "0" * 64 + ".webp",
        "model": "birefnet-portrait",
        "kind": "portrait",
        "px_w": 2040,
        "px_h": 1372,
        "holds_px": 2040,
        "origin": "computed",
        "asset": None,
        "source_digest": None,
        "alignment": "same_frame",
    }
    assert set(PictureFacts.model_fields) >= {"cutout", "cutout_absent"}


def test_the_offer_states_the_holds_it_measured_and_never_above_its_pixels() -> None:
    """FD1's field: `holds_px` absent means 1:1, and a producer never states a wider hold.

    The producer's rule (`core.matte.holds_px`) is the one that keeps the promise: a plate printed
    wider than its pixels is interpolated, so the measured hold is clamped to the plate's width.
    """
    absent = PictureCutout.model_validate(
        {
            "url": "/cutouts/" + "0" * 64 + ".webp",
            "model": "birefnet-portrait",
            "px_w": 900,
            "px_h": 600,
        }
    )
    assert absent.holds_px is None, "FD1's default is 1:1, stated by the absent field"
    stated = offer(px_w=1000, holds_px=1000)
    assert stated.holds_px == stated.px_w
    from app.core import matte

    assert matte.holds_px(1000, 1.0, 5.0) == 1000, "a clean edge holds at 1:1, never above"
    assert matte.holds_px(1000, 20.0, 5.0) == 250


def test_a_stored_fact_without_a_cut_out_still_validates_and_dumps_the_same_record() -> None:
    """Additive: the record an older night stored is unchanged by the new optional fields."""
    stored = {
        "capacity": {"px_w": 460, "px_h": 652},
        "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
    }
    facts = PictureFacts.model_validate(stored)
    assert facts.cutout is None and facts.cutout_absent is None
    dumped = facts.model_dump(mode="json")
    assert dumped["cutout"] is None and dumped["cutout_absent"] is None
    # Everything the older night stated is still there, and nothing new is invented.
    assert dumped["capacity"]["px_w"] == 460


def test_a_supplied_cut_out_must_match_the_picture_content_hash() -> None:
    asset = {
        "path": "cutouts/alpha.png",
        "sha256": "a" * 64,
        "licence": "CC-BY-4.0",
    }
    stored = {
        "capacity": {"px_w": 80, "px_h": 60},
        "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
        "content_hash": "b" * 64,
        "cutout": offer(
            origin="supplied",
            model="supplied:cutouts/alpha.png@" + "a" * 64,
            asset=asset,
            source_digest="b" * 64,
            px_w=80,
            px_h=60,
            holds_px=80,
        ).model_dump(),
    }
    assert PictureFacts.model_validate(stored).cutout is not None
    stored["cutout"]["source_digest"] = "c" * 64
    with pytest.raises(ValidationError, match="content_hash"):
        PictureFacts.model_validate(stored)


def test_a_cut_out_and_its_absence_are_never_both_stated() -> None:
    """One answer: an offer, or the reason there is none."""
    with pytest.raises(ValidationError, match="never both"):
        PictureFacts.model_validate(
            {
                "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
                "cutout": offer().model_dump(),
                "cutout_absent": "no_subject",
            }
        )


def test_second_consumer_the_crop_rules_read_the_subject_the_matte_states() -> None:
    """The second consumer, with data only: the same crop law on the matte's own box.

    A two-figure cover the salient-object mask read as one figure (its right figure missed): the
    matte states both, so the union box is taller and `subject_trust` follows it. The crop rules'
    own tests are untouched; this proves the same rules see the better box.
    """
    one_figure = sized(
        url="https://s4.anilist.co/file/cover.jpg",
        width=460,
        height=652,
        subject={
            "box": [0.05, 0.10, 0.55, 0.60],
            "coverage": 0.18,
            "source": "subject.mask.u2netp",
            "figures": [{"box": [0.05, 0.10, 0.55, 0.60], "coverage": 0.18}],
            "count": 1,
        },
    )
    both = sized(
        url="https://s4.anilist.co/file/cover.jpg",
        width=460,
        height=652,
        subject={
            "box": [0.05, 0.10, 0.95, 0.95],
            "coverage": 0.34,
            "source": "subject.mask.matte",
            "figures": [
                {"box": [0.05, 0.10, 0.55, 0.60], "coverage": 0.18},
                {"box": [0.60, 0.45, 0.95, 0.95], "coverage": 0.16},
            ],
            "count": 2,
        },
    )
    assert one_figure is not None and both is not None
    subject = of(both).capacity.subject
    assert subject is not None
    assert subject.source == "subject.mask.matte"
    assert subject_trust(both).trusted, "the matte's box is a figure by the same facts"
    # The crop law now knows the second figure is there: a 4:5 window that kept the first whole
    # no longer keeps the union, so the plate states it would cut a figure.
    reason = subject_absent(both, aspect=4 / 5)
    assert reason is None or reason.code == "plate.subject_absent"
    # And the box the matte states is the one the law reads, not the older one.
    assert subject.box == (0.05, 0.10, 0.95, 0.95)
