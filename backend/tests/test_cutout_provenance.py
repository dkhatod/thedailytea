"""The cut-out's key and its recorded origin: one formula, one verifier, no guessing.

ADR-0125 serves a matte plate only where the server can prove which original it cut. Two things
must therefore be true and are proven here, red first:

* **the key's formula did not move** when it was split so a verifier could recompute it from a
  record (`expected_digest`) — byte-for-byte the expression the store always used, on several
  bodies, several models, and both sides of a facts-version bump;
* **the sidecar's record is verified, never trusted**: a record that does not recompute to the
  plate's own name, that names another model, or that carries a malformed content hash is refused,
  and two legitimate addresses of one picture are both kept.
"""

from __future__ import annotations

import hashlib

import pytest

from app.core import matte

BODIES = [b"", b"not a picture", bytes(range(256)) * 8]
MODELS = ["isnet-anime", "birefnet-portrait"]


def _as_the_store_always_did(model: str, body: bytes, version: str) -> str:
    """The key's expression before ADR-0125's refactor, character for character."""
    return hashlib.sha256(
        model.encode() + b"\0" + version.encode() + b"\0" + hashlib.sha256(body).digest()
    ).hexdigest()


@pytest.mark.parametrize("body", BODIES)
@pytest.mark.parametrize("model", MODELS)
def test_golden_the_split_formula_is_the_expression_the_store_used(model: str, body: bytes) -> None:
    """The refactor is a move, not a rewrite: the old expression and the new helper agree."""
    old = _as_the_store_always_did(model, body, matte.FACTS_VERSION)
    assert matte.digest(model, body) == old
    assert matte.expected_digest(model, matte.content_digest(body)) == old


def test_golden_the_facts_version_moves_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """A facts-version bump makes a different plate: the version is part of the identity."""
    body = b"a cover"
    before = matte.digest("isnet-anime", body)
    monkeypatch.setattr(matte, "FACTS_VERSION", matte.FACTS_VERSION + "-next")
    assert matte.digest("isnet-anime", body) != before


def test_golden_the_model_moves_the_key() -> None:
    """Two models on one picture are two plates (MK1's rule: a model change re-measures loudly)."""
    body = b"a cover"
    assert matte.digest("isnet-anime", body) != matte.digest("birefnet-portrait", body)


def test_a_record_recomputes_only_to_its_own_key() -> None:
    """The verifier is the key's own arithmetic: right key passes, any other refuses."""
    from app.services.cutout_store import Provenance

    body = b"a cover"
    key = matte.digest("isnet-anime", body)
    record = Provenance(
        model="isnet-anime",
        facts_version=matte.FACTS_VERSION,
        content_digest=matte.content_digest(body),
        sources=("https://example.test/cover.jpg",),
    )
    assert record.states(key)
    assert not record.states(matte.digest("birefnet-portrait", body))
    assert not record.states("0" * 64)
    assert not record.states("not-a-digest")


def test_a_malformed_or_absent_record_is_refused() -> None:
    """Fail closed: no record, a short record, a bad hash, no sources — every one is `None`."""
    from app.services.cutout_store import provenance

    body = b"a cover"
    good = {
        "model": "isnet-anime",
        "facts_version": matte.FACTS_VERSION,
        "content_digest": matte.content_digest(body),
        "sources": ["https://example.test/cover.jpg"],
    }
    assert provenance({"provenance": good}) is not None
    assert provenance({}) is None
    assert provenance({"provenance": "isnet-anime"}) is None
    assert provenance({"provenance": {**good, "model": ""}}) is None
    assert provenance({"provenance": {**good, "facts_version": None}}) is None
    assert provenance({"provenance": {**good, "content_digest": "abc"}}) is None
    assert provenance({"provenance": {**good, "sources": []}}) is None
    assert provenance({"provenance": {**good, "sources": [1]}}) is None


def test_two_addresses_of_one_picture_are_both_kept() -> None:
    """The record is a list of verified sources: the second does not revoke the first."""
    from app.services.cutout_store import provenance

    body = b"a cover"
    fact = {
        "provenance": {
            "model": "isnet-anime",
            "facts_version": matte.FACTS_VERSION,
            "content_digest": matte.content_digest(body),
            "sources": ["https://a.test/cover.jpg", "https://b.test/cover.jpg", "https://a.test/x"],
        }
    }
    record = provenance(fact)
    assert record is not None
    assert record.sources == (
        "https://a.test/cover.jpg",
        "https://b.test/cover.jpg",
        "https://a.test/x",
    )
