"""The bundle's picture facts: what a stored bundle states, and what a reader gets back.

The reel's bundle is the paper the reader gets (`ORDER.md` C2), and three of the art law's
rules can only be measured against pixels. So the bundle states the measured picture record of
every item the edition places, and the judge reads it back through one function.

The falsifiers: an item with no picture is not invented, an empty bundle reads as empty (a pass
over nothing is a lie, checklist 67), and a record that is not a picture is refused rather than
passed on as an unmeasured one.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast

import pytest
from pydantic import ValidationError

from app.curated.contracts.blocks import Picture
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import (
    PictureCapacity,
    PicturePalette,
    PictureQuietCell,
    PictureQuietRegion,
    facts_for,
)
from app.curated.probes import bundle_facts


def _facts(item_id: str, *, picture: Picture | None = None) -> ItemFacts:
    """One item's facts, optionally carrying a measured picture."""
    item = ItemFacts.model_construct(item_id=item_id, title="A title", picture=picture)
    return item


def _picture() -> Picture:
    """One measured picture, built the way ingest builds it."""
    cells = tuple(PictureQuietCell(edge=0.01, L=0.1) for _ in range(36))
    measured = facts_for(
        url="https://example.test/art.jpg",
        capacity=PictureCapacity(
            px_w=1200,
            px_h=1600,
            sharpness=0.7,
            contrast=0.5,
            quiet_cells=cells,
            quiet_region=PictureQuietRegion(share=0.4, box=(0.0, 0.0, 1.0, 0.4)),
            subject=None,
        ),
        palette=PicturePalette(night="#0b0d12", accent="#c9a227", ink="#f4f1e8", chroma=0.4),
        measured=True,
    )
    return Picture(kind="photograph", url="https://example.test/art.jpg", facts=measured)


def test_printed_states_the_pictures_of_the_items_the_edition_places() -> None:
    """Only the placed items, and only those with a picture: a bundle is not the pool."""
    pool = {
        "placed": _facts("placed", picture=_picture()),
        "pictureless": _facts("pictureless"),
        "unplaced": _facts("unplaced", picture=_picture()),
    }
    stated = bundle_facts.printed(pool, ["placed", "pictureless"])
    assert list(stated) == ["placed"]
    capacity = stated["placed"]["facts"]["capacity"]
    assert capacity["px_w"] == 1200
    assert len(capacity["quiet_cells"]) == 36
    assert capacity["quiet_region"]["share"] == 0.4


def test_a_bundle_with_no_pictures_reads_as_empty_never_as_a_pass() -> None:
    """Checklist 67: the same function must say nothing when there is nothing to say."""
    assert bundle_facts.printed({}, ["a"]) == {}
    assert bundle_facts.facts_of({}) == {}
    assert bundle_facts.facts_of({"pictures": {}}) == {}


def test_facts_of_gives_the_judge_its_picture_and_invents_nothing_else() -> None:
    """The one field the art law reads is the picture; the rest is absent, not guessed."""
    stated = bundle_facts.printed({"placed": _facts("placed", picture=_picture())}, ["placed"])
    bundle = {"pictures": {"placed": stated["placed"]}}
    restored = bundle_facts.facts_of(bundle)
    picture = restored["placed"].picture
    assert picture is not None
    assert picture.kind == "photograph"
    assert len(picture.facts.capacity.quiet_cells) == 36
    assert restored["placed"].picture is not None
    with pytest.raises(AttributeError):
        _ = restored["placed"].title


def test_a_record_that_is_not_a_picture_is_refused() -> None:
    """A shape this build cannot read is a refusal, never a silent unmeasured picture."""
    with pytest.raises(ValidationError):
        bundle_facts.facts_of({"pictures": {"broken": {"kind": 7}}})


def test_item_view_is_the_display_projection_and_not_the_text() -> None:
    """A bundle's `items` states a name for the station; the body never travels."""
    item = SimpleNamespace(
        title="A title",
        creator=SimpleNamespace(name="A creator"),
        kind="article",
        outlet="anoutlet",
        length=SimpleNamespace(value=4, unit="read"),
        body=("a paragraph",),
    )
    view = bundle_facts.item_view(cast(ItemFacts, item))
    assert set(view) == {"title", "creator", "kind", "outlet", "minutes", "unit", "has_body"}
    assert "body" not in view
