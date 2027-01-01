"""The derived plate: keyed by source content digest and transform, with a sidecar identity."""

from __future__ import annotations

import hashlib

import pytest

from app.services.derived_pictures import TRANSFORMS, Store, key_for

SOURCE = "a" * 64
OTHER = "b" * 64


def test_the_key_is_the_source_digest_and_the_transform() -> None:
    assert TRANSFORMS == ("enlarge-v3",)
    assert key_for(SOURCE, "enlarge-v3") == key_for(SOURCE, "enlarge-v3")
    assert key_for(SOURCE, "enlarge-v3") != key_for(OTHER, "enlarge-v3")
    for bad in ("crop-frame", "enlarge-anime6b"):
        with pytest.raises(ValueError):
            key_for(SOURCE, bad)


def test_an_unknown_transform_or_missing_digest_is_refused() -> None:
    with pytest.raises(ValueError):
        key_for(SOURCE, "upscale-by-magic")
    with pytest.raises(ValueError):
        key_for("", "enlarge-v3")
    with pytest.raises(ValueError):
        key_for("not-a-digest", "enlarge-v3")


def test_a_plate_round_trips_with_identity_and_a_missing_one_is_cold(tmp_path) -> None:
    store = Store.at(tmp_path)
    plate = store.store(
        SOURCE,
        "enlarge-v3",
        b"the bytes",
        fact={"model": "realesr-general-x4v3", "sharpness": 0.41},
    )
    assert plate.artifact_digest == hashlib.sha256(b"the bytes").hexdigest()
    assert store.read(SOURCE, "enlarge-v3") == b"the bytes"
    assert store.read(OTHER, "enlarge-v3") is None


def test_a_stored_plate_is_never_replaced_by_another_run(tmp_path) -> None:
    store = Store.at(tmp_path)
    store.store(SOURCE, "enlarge-v3", b"first")
    with pytest.raises(FileExistsError):
        store.store(SOURCE, "enlarge-v3", b"second")
