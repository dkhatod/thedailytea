"""The derived plate: keyed by source and transform, stored once, served instead of the original.

A 460x652 cover is enlarged at ingest because the page needs 1600 px. The bytes are what a
renderer prints, so they are stored once and the picture route serves them: a re-enlargement per
view would be a second of CPU for every reader who opens the same show.
"""

from __future__ import annotations

import pytest

from app.services.derived_pictures import TRANSFORMS, Store, key_for

URL = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195516-x.jpg"


def test_the_key_is_the_source_and_the_transform(tmp_path) -> None:
    store = Store.at(tmp_path)
    assert store.path(URL, "enlarge-v3") == store.path(URL, "enlarge-v3")
    assert store.path(URL, "enlarge-v3") != store.path(URL, "enlarge-anime6b")
    assert key_for(URL, "enlarge-v3") != key_for(URL + "?w=2", "enlarge-v3"), "a query is identity"


def test_an_unknown_transform_or_address_is_refused() -> None:
    with pytest.raises(ValueError):
        key_for(URL, "upscale-by-magic")
    with pytest.raises(ValueError):
        key_for("", "enlarge-v3")


def test_a_plate_round_trips_and_a_missing_one_is_cold(tmp_path) -> None:
    store = Store.at(tmp_path)
    assert store.read(URL, "enlarge-v3") is None
    store.store(URL, "enlarge-v3", b"the bytes")
    assert store.read(URL, "enlarge-v3") == b"the bytes"


def test_a_stored_plate_is_never_replaced_by_another_run(tmp_path) -> None:
    store = Store.at(tmp_path)
    store.store(URL, "enlarge-v3", b"first")
    with pytest.raises(FileExistsError):
        store.store(URL, "enlarge-v3", b"second")
    store.store(URL, "enlarge-v3", b"second", replace=True)
    assert store.read(URL, "enlarge-v3") == b"second"


def test_the_route_finds_any_transform_for_an_address(tmp_path) -> None:
    store = Store.at(tmp_path)
    assert store.any_for(URL) is None
    store.store(URL, "crop-frame", b"cropped")
    assert store.any_for(URL) == "crop-frame"
    store.store(URL, "enlarge-v3", b"enlarged")
    assert store.any_for(URL) == "enlarge-v3", "the enlargement is the plate the page wants first"


def test_the_transforms_are_a_closed_set() -> None:
    assert TRANSFORMS == ("enlarge-v3", "enlarge-anime6b", "crop-frame")
