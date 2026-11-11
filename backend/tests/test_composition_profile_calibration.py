"""The calibration: 20 real items, the sentence I would pull, and where the rule disagrees.

A record, not a score. It lives beside the unit tests instead of in them because it says
something different: the unit tests hold properties (a slice reproduces its offsets, an unknown
aspect is kept), and this one holds a *reading* of real material that a future change has to
justify changing. It skips where the frozen corpus is absent, because `harness-local/` is not
tracked.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent.profile import MaterialProfile, profile_item

FIXTURE = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures" / "synthetic.json"
FROZEN = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"


# The calibration: 20 real items, and where I disagree ----------------------

#: `(edition, id, shape, the quotation's first 44 characters or None, figures kept)`. The
#: quotation prefix is enough to catch a different sentence being chosen and short enough to
#: read: a change here is a change of pick, and the next reader has to justify it.
RECORDED = [
    ('directory', 'item-00', 'single-subject', 'These vital facilities transform crude oil, ', 0),
    ('directory', 'item-01', 'single-subject', 'True successionism says that AIs should take', 3),
    ('directory', 'item-02', 'single-subject', 'The first place I (Jonah) like to hit up whe', 3),
    ('directory', 'item-03', 'single-subject', 'ACX has an unofficial subreddit, Discord, an', 0),
    ('directory', 'item-04', 'single-subject', 'Jünger fought throughout World War I in the ', 3),
    ('directory', 'item-05', 'directory', 'Twice a year, Scott advertises upcoming meet', 3),
    ('directory', 'item-06', 'digest', 'Since I (Jonah) am magnanimous and love Fath', 0),
    ('directory', 'item-07', 'single-subject', 'In response, cynical commentators have sugge', 3),
    ('directory', 'item-08', 'single-subject', 'On Wednesday, state attorneys general sued O', 3),
    ('image-heavy', 'item-00', 'digest', 'First off, I gotta say, embrace your twentie', 0),
    ('image-heavy', 'item-01', 'digest', None, 0),
    ('image-heavy', 'item-02', 'single-subject', 'In the final weeks of 2025, such financial w', 3),
    ('image-heavy', 'item-03', 'single-subject', 'After a series of delays in new model releas', 3),
    ('image-heavy', 'item-04', 'digest', 'Blackbird Spyplane back once again, kicking ', 1),
    ('long-read', 'item-00', 'single-subject', 'The first place I (Jonah) like to hit up whe', 3),
    ('long-read', 'item-09', 'digest', 'Since I (Jonah) am magnanimous and love Fath', 0),
    ('long-read', 'item-12', 'single-subject', 'On Wednesday, state attorneys general sued O', 3),
    ('long-read', 'item-26', 'single-subject', 'In perusing the hyperbolic coverage that has', 1),
    ('sparse', 'item-00', 'single-subject', 'These vital facilities transform crude oil, ', 0),
    ('fixture', 'item-00', 'single-subject', 'We walked the length of the seawall before d', 1),
]

#: Where my own read disagrees with the rule. Recorded, because a rule that agrees with one
#: reader is not more true — it is more like that reader. None of these was tuned away: the only
#: changes made after this read were `two-sentences` (a slice holding two sentences is not a
#: sentence) and `figure-block` (a statistic and a pull quote do not come from one paragraph).
DISAGREEMENTS = {
    ("directory", "item-02"): "a newsletter aside from the interview list; I would pull from "
    "the stillness passage, or not at all",
    ("directory", "item-03"): "housekeeping in an open thread; I would have no pull quote",
    ("directory", "item-04"): "the figure claimed the paragraph with the better sentence, so the "
    "pick moved to a biographical line; I preferred the book's",
    ("directory", "item-07"): "opens on 'In response', whose referent is the previous sentence",
    ("image-heavy", "item-00"): "a greeting ('First off, I gotta say'); I would not pull it",
    ("image-heavy", "item-04"): "a masthead greeting, not a statement the story makes",
}


def _calibration_rows() -> list[tuple[str, str, str, str | None, int]]:
    """The 20 real items, in a fixed order: the four frozen editions, then the tracked fixture."""
    sources: list[tuple[str, dict]] = []
    if FROZEN.is_dir():
        for edition in sorted(FROZEN.iterdir()):
            material = edition / "material.json"
            if not material.is_file():
                continue
            for source in json.loads(material.read_text(encoding="utf-8"))["items"]:
                sources.append((edition.name, source))
    for source in json.loads(FIXTURE.read_text(encoding="utf-8"))["items"]:
        sources.append(("fixture", source))

    rows = []
    for edition, source in sources[: len(RECORDED)]:
        profile: MaterialProfile = profile_item(source)
        quotation = profile.quotation
        rows.append(
            (
                edition,
                profile.id,
                profile.shape.kind,
                None if quotation is None else quotation.text[:44],
                min(len(profile.figures), 3),
            )
        )
    return rows


@pytest.mark.skipif(not FROZEN.is_dir(), reason="the frozen corpus is git-ignored")
def test_twenty_real_items_keep_the_recorded_picks():
    """The calibration record: a moved pick is a diff the next reader has to justify."""
    assert _calibration_rows() == RECORDED


@pytest.mark.skipif(not FROZEN.is_dir(), reason="the frozen corpus is git-ignored")
def test_every_recorded_disagreement_still_names_a_profile():
    """A disagreement about an item that no longer exists is a stale note, not a record."""
    known = {(edition, ident) for edition, ident, _, _, _ in RECORDED}

    for key in DISAGREEMENTS:
        assert key in known


@pytest.mark.skipif(not FROZEN.is_dir(), reason="the frozen corpus is git-ignored")
def test_the_slices_composed_quotation_is_the_profiles_for_one_real_item():
    """The handshake: `intent/profile.py` is the only author of "quotable" (`Q79.3`).

    The slice composes its pull quote through the contract's device table. For the `sparse`
    edition that device and this profile must name the same sentence — the day they differ, one
    of the two has grown a second rule, and this test says so before a reader does.
    """
    from app.composition.intent.contract import build_intent

    material = json.loads((FROZEN / "sparse" / "material.json").read_text(encoding="utf-8"))
    contract = build_intent(material)
    device = contract.devices["pull_quote"]
    assert device.used and device.payload is not None

    profile = profile_item(material["items"][0])
    assert profile.quotation is not None
    assert getattr(device.payload, "text", None) == profile.quotation.text
