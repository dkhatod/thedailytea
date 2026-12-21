"""A cache HIT verifies and can backfill a plate's origin — without re-running the model.

ADR-0125's second decision: `_state_cutout` used to skip everything on a hit, so a plate written
before the record existed could never be served. The pass always holds the bytes, so it recomputes
the plate's own name from the model and the content hash and:

* **backfills** a missing record (an old plate becomes servable, no model run);
* **widens** a valid record with a second verified address of the same bytes, keeping the first;
* **refuses** an inconsistent record (`provenance_inconsistent`, no offer) rather than repairing it.

The manifest is a tmp store under `DERIVED_PICTURE_DIR`; `matte_of` is replaced by a failure so a
green run proves no inference happened.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.core import matte
from app.services import picture_passes
from app.services.cutout_store import CutoutStore
from app.services.picture_passes import DecodePasses, MatteBudget, SubjectBudget

COVER = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx195516-MJpUZlOberqH.jpg"
ALIAS = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195516-MJpUZlOberqH.jpg"
BODY = b"the bytes of one cover"


def picture() -> dict[str, Any]:
    """One AniList item's picture record, as the measurement pass receives it."""
    return {
        "url": COVER,
        "kind": "illustration",
        "picture_facts": {"capacity": {"px_w": 460, "px_h": 652}},
    }


@pytest.fixture
def store(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> CutoutStore:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    # `choice()` refuses when the model file is absent from the machine-local
    # cache (~/.cache/thedailytea/models is outside git, so CI has none) — and
    # a cache hit never runs the model (matte_of below fails the test if
    # called), so empty model files state the choice's precondition here.
    monkeypatch.setenv("MATTE_MODEL_DIR", str(tmp_path / "models"))
    for row in matte.tools().rows:
        row.path.parent.mkdir(parents=True, exist_ok=True)
        row.path.touch()
    monkeypatch.setattr(
        matte, "matte_of", lambda *_a, **_k: pytest.fail("a cache hit must not run the model")
    )
    return CutoutStore.at()


def fact_without_provenance(digest: str) -> dict[str, Any]:
    """A sidecar as a pre-ADR-0125 measurement wrote it: the offer and the subject, no origin."""
    return {
        "cutout": {
            "url": f"/cutouts/{digest}.webp",
            "model": "isnet-anime",
            "kind": "general",
            "px_w": 460,
            "px_h": 652,
            "holds_px": 460,
        },
        "holds_px": 460,
        "px": [460, 652],
        "ramp_px": 2.0,
    }


def key() -> str:
    return matte.digest("isnet-anime", BODY)


def test_a_legacy_plate_is_backfilled_on_a_hit(store: CutoutStore) -> None:
    """An old sidecar gains its origin from the bytes in hand, and the picture gets its offer."""
    digest = key()
    store.write(digest, b"plate", fact_without_provenance(digest))
    record = picture()

    picture_passes._state_cutout(record, BODY, DecodePasses(SubjectBudget(), MatteBudget()))

    stored = store.read(digest)
    assert stored is not None
    _plate, fact = stored
    from app.services.cutout_store import provenance

    written = provenance(fact)
    assert written is not None, "the hit wrote the record the route re-derives the key from"
    assert written.content_digest == matte.content_digest(BODY)
    assert written.sources == (COVER,)
    assert written.states(digest)
    assert record["picture_facts"]["cutout"]["url"].endswith(f"{digest}.webp")


def test_a_second_verified_address_is_kept_beside_the_first(store: CutoutStore) -> None:
    """Two addresses of one picture share one plate; the second does not revoke the first."""
    digest = key()
    store.write(digest, b"plate", fact_without_provenance(digest))
    picture_passes._state_cutout(picture(), BODY, DecodePasses(SubjectBudget(), MatteBudget()))

    other = picture()
    other["url"] = ALIAS
    picture_passes._state_cutout(other, BODY, DecodePasses(SubjectBudget(), MatteBudget()))

    stored = store.read(digest)
    assert stored is not None
    from app.services.cutout_store import provenance

    written = provenance(stored[1])
    assert written is not None
    assert set(written.sources) == {COVER, ALIAS}, "both addresses survive"


def test_an_inconsistent_record_is_refused_not_repaired(store: CutoutStore) -> None:
    """A record that does not recompute to the plate's name states the reason and offers nothing."""
    digest = key()
    fact = fact_without_provenance(digest)
    fact["provenance"] = {
        "model": "isnet-anime",
        "facts_version": matte.FACTS_VERSION,
        "content_digest": matte.content_digest(b"another picture entirely"),
        "sources": [COVER],
    }
    store.write(digest, b"plate", fact)
    record = picture()

    picture_passes._state_cutout(record, BODY, DecodePasses(SubjectBudget(), MatteBudget()))

    facts = record["picture_facts"]
    assert "cutout" not in facts, "a plate nobody can vouch for is not offered"
    assert facts["cutout_absent"] == "provenance_inconsistent"
    stored = store.read(digest)
    assert stored is not None, "the plate is left for a later pass, not deleted"


def test_a_cold_store_measures_and_states_a_closed_reason(
    store: CutoutStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No plate, no bytes to prove: the pass measures, and a model that sees no figure says so."""
    monkeypatch.setattr(matte, "matte_of", lambda *_a, **_k: None)
    record = picture()

    picture_passes._state_cutout(record, BODY, DecodePasses(SubjectBudget(), MatteBudget()))

    facts = record["picture_facts"]
    assert "cutout" not in facts and facts["cutout_absent"] == "no_subject"
    assert store.read(key()) is None, "a failed measurement writes no plate"


def test_a_body_that_does_not_reproduce_the_name_does_not_inherit_the_plate(
    store: CutoutStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The key is model+bytes: two bodies are two plates, and the old one is never borrowed."""
    digest = key()
    store.write(digest, b"plate", fact_without_provenance(digest))
    monkeypatch.setattr(matte, "matte_of", lambda *_a, **_k: None)
    record = picture()

    picture_passes._state_cutout(
        record, b"other bytes", DecodePasses(SubjectBudget(), MatteBudget())
    )

    assert "cutout" not in record["picture_facts"]
    assert store.read(digest) is not None, "the first plate is untouched"
    assert store.read(matte.digest("isnet-anime", b"other bytes")) is None
