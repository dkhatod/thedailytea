"""Recipe picture-fact identity covers every picture and replay only reads frozen facts."""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.curated.contracts.blocks import BodyBlock, Picture
from app.curated.contracts.picture_facts import PictureCapacity, facts_for
from app.services.curated_recipe import picture_facts_from_facts
from app.services.picture_facts_resolve import with_stored_facts
from app.services.picture_facts_store import PictureFactsStore
from tests.curated_editor_fixtures import facts as item_facts

LEAD = "https://example.test/lead.jpg"
BODY = "https://example.test/body.jpg"


def _address(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def _picture(url: str, px_w: int) -> Picture:
    return Picture(
        url=url,
        facts=facts_for(
            url=url,
            capacity=PictureCapacity(px_w=px_w, px_h=800, sharpness=0.5, contrast=0.4),
            measured=True,
            content_hash="c" * 64,
        ),
    )


def test_recipe_identity_covers_lead_and_body_pictures() -> None:
    item = item_facts("i1", picture=True)
    item = item.model_copy(
        update={
            "picture": _picture(LEAD, 1200),
            "body": [BodyBlock(kind="image", picture=_picture(BODY, 900))],
        }
    )
    facts = picture_facts_from_facts({"i1": item})
    assert {one.address_sha256 for one in facts} == {_address(LEAD), _address(BODY)}


def test_recipe_identity_digest_changes_when_a_body_picture_fact_changes() -> None:
    item = item_facts("i1", picture=True)
    first = item.model_copy(
        update={
            "picture": _picture(LEAD, 1200),
            "body": [BodyBlock(kind="image", picture=_picture(BODY, 900))],
        }
    )
    second = item.model_copy(
        update={
            "picture": _picture(LEAD, 1200),
            "body": [BodyBlock(kind="image", picture=_picture(BODY, 901))],
        }
    )
    first_facts = picture_facts_from_facts({"i1": first})
    second_facts = picture_facts_from_facts({"i1": second})
    assert [one.facts_digest for one in first_facts] != [one.facts_digest for one in second_facts]


def test_with_stored_facts_accepts_only_a_matching_frozen_fact(tmp_path: Path) -> None:
    store = PictureFactsStore.at(tmp_path / "derived")
    address = "https://example.test/skipped.jpg"
    content_digest = "d" * 64
    measured = facts_for(
        url=address,
        capacity=PictureCapacity(px_w=1200, px_h=800, sharpness=0.5, contrast=0.4),
        measured=True,
        content_hash=content_digest,
    ).model_dump(mode="json")
    store.write(address, measured, content_digest=content_digest)
    payload = {"image": {"url": address, "unmeasured_reason": "skipped"}}
    frozen = {_address(address): content_digest}

    filled = with_stored_facts(payload, store, frozen=frozen)
    assert filled["image"]["picture_facts"]["capacity"]["px_w"] == 1200

    stale = with_stored_facts(payload, store, frozen={_address(address): "e" * 64})
    assert "picture_facts" not in stale["image"]

    unfrozen = with_stored_facts(payload, store, frozen={})
    assert "picture_facts" not in unfrozen["image"]


def test_with_stored_facts_does_not_fill_a_fact_the_recipe_froze_unmeasured(
    tmp_path: Path,
) -> None:
    store = PictureFactsStore.at(tmp_path / "derived")
    address = "https://example.test/unmeasured-at-publish.jpg"
    measured = facts_for(
        url=address,
        capacity=PictureCapacity(px_w=1200, px_h=800, sharpness=0.5, contrast=0.4),
        measured=True,
        content_hash="f" * 64,
    ).model_dump(mode="json")
    store.write(address, measured, content_digest="f" * 64)
    payload = {"image": {"url": address, "unmeasured_reason": "skipped"}}
    frozen = {_address(address): ""}
    assert "picture_facts" not in with_stored_facts(payload, store, frozen=frozen)["image"]
