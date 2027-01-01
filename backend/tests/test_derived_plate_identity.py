"""The derived plate's sidecar verification and request-identity lookup (F2)."""

from __future__ import annotations

import hashlib
import json

from app.services.derived_pictures import Store
from app.services.picture_sources import _derived

URL = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195516-x.jpg"
SOURCE = "a" * 64
OTHER = "b" * 64


def test_a_corrupt_plate_or_sidecar_is_a_miss(tmp_path) -> None:
    store = Store.at(tmp_path)
    plate = store.store(SOURCE, "enlarge-v3", b"the bytes")
    assert plate.artifact_digest == hashlib.sha256(b"the bytes").hexdigest()
    store.path(SOURCE, "enlarge-v3").write_bytes(b"not the bytes")
    assert store.read(SOURCE, "enlarge-v3") is None
    store.store(SOURCE, "enlarge-v3", b"the bytes", replace=True)
    record = json.loads(store.sidecar(SOURCE, "enlarge-v3").read_text())
    record["artifact_digest"] = "c" * 64
    store.sidecar(SOURCE, "enlarge-v3").write_text(json.dumps(record))
    assert store.read(SOURCE, "enlarge-v3") is None
    store.sidecar(SOURCE, "enlarge-v3").unlink()
    assert store.read(SOURCE, "enlarge-v3") is None


def test_the_lookup_requires_a_matching_request_digest_and_source_identity(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    store = Store.at(tmp_path)
    plate = store.store(SOURCE, "enlarge-v3", b"enlarged bytes")
    assert _derived(URL) is None, "no request: no derived plate"
    assert _derived(URL, transform="enlarge-v3") is None, "no artifact identity: no plate"
    assert (
        _derived(
            URL,
            transform="enlarge-v3",
            artifact_digest=plate.artifact_digest,
            source_digest=OTHER,
        )
        is None
    ), "another source digest cannot unlock the plate"
    assert (
        _derived(
            URL,
            transform="enlarge-v3",
            artifact_digest="c" * 64,
            source_digest=SOURCE,
        )
        is None
    ), "another artifact digest cannot unlock the plate"
    assert (
        _derived(
            URL,
            transform="enlarge-v3",
            artifact_digest=plate.artifact_digest,
            source_digest=SOURCE,
        )
        == b"enlarged bytes"
    )
