"""F1: every closed cut-out absence word round-trips, and model failure is not an empty subject."""

from __future__ import annotations

from typing import Any, get_args

import pytest

from app.core import matte
from app.curated.contracts.picture_facts import CutoutAbsent, PictureFacts
from app.curated.facts.pictures import _stored_facts, sized
from app.services import picture_passes
from app.services.cutout_store import CutoutStore
from app.services.picture_owed_state import OwedStateStore, cutout_params
from app.services.picture_passes import DecodePasses, MatteBudget, SubjectBudget

COVER = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx195516-MJpUZlOberqH.jpg"
BODY = b"the bytes of one cover"


def picture() -> dict[str, Any]:
    return {
        "url": COVER,
        "kind": "illustration",
        "picture_facts": {"capacity": {"px_w": 460, "px_h": 652}},
    }


@pytest.fixture
def store(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> CutoutStore:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    monkeypatch.setenv("MATTE_MODEL_DIR", str(tmp_path / "models"))
    for row in matte.tools().rows:
        row.path.parent.mkdir(parents=True, exist_ok=True)
        row.path.touch()
    return CutoutStore.at()


def test_every_cutout_absence_word_round_trips_through_the_stored_facts() -> None:
    """A closed producer reason survives the stored record; the whole measurement is kept."""
    words = set(get_args(CutoutAbsent.__value__))
    assert {"provenance_inconsistent", "inference_failed"} <= words
    for word in sorted(words):
        stored = {
            "capacity": {"px_w": 460, "px_h": 652, "sharpness": 0.5},
            "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
            "cutout_absent": word,
        }
        facts = PictureFacts.model_validate(stored)
        assert facts.cutout_absent == word
        kept = _stored_facts(stored)
        assert kept is not None, f"{word} dropped the whole measured record"
        assert kept.capacity.px_w == 460 and kept.capacity.sharpness == 0.5
        picture_sized = sized(
            url="https://example.test/cover.jpg",
            width=460,
            height=652,
            picture_facts=stored,
        )
        assert picture_sized is not None, word
        assert picture_sized.facts.cutout_absent == word
        assert (picture_sized.facts.capacity.px_w, picture_sized.facts.capacity.sharpness) == (
            460,
            0.5,
        )


def test_a_cold_store_measures_and_states_a_closed_reason(
    store: CutoutStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No plate, no bytes to prove: the pass measures, and a model that sees no figure says so."""
    monkeypatch.setattr(
        matte, "attempt_of", lambda *_a, **_k: matte.CutoutAttempt(None, "no_subject")
    )
    record = picture()
    picture_passes._state_cutout(record, BODY, DecodePasses(SubjectBudget(), MatteBudget()))
    facts = record["picture_facts"]
    assert "cutout" not in facts and facts["cutout_absent"] == "no_subject"
    assert store.read(matte.digest("isnet-anime", BODY)) is None


def test_an_inference_failure_is_stated_distinctly_from_an_empty_subject(
    store: CutoutStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A child failure is not 'the model saw no figure': the reason says inference failed."""
    monkeypatch.setattr(
        matte, "attempt_of", lambda *_a, **_k: matte.CutoutAttempt(None, "inference_failed")
    )
    record = picture()
    picture_passes._state_cutout(record, BODY, DecodePasses(SubjectBudget(), MatteBudget()))
    facts = record["picture_facts"]
    assert "cutout" not in facts and facts["cutout_absent"] == "inference_failed"
    state = OwedStateStore.at().read(COVER, cutout_params("isnet-anime"))
    assert state is not None and state.reason is not None
    assert state.reason["code"] == "inference_failed"
    assert store.read(matte.digest("isnet-anime", BODY)) is None


def test_a_body_that_does_not_reproduce_the_name_does_not_inherit_the_plate(
    store: CutoutStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The key is model+bytes: two bodies are two plates, and the old one is never borrowed."""
    digest = matte.digest("isnet-anime", BODY)
    store.write(digest, b"plate", {"cutout": {"url": f"/cutouts/{digest}.webp"}, "px": [1, 1]})
    monkeypatch.setattr(
        matte, "attempt_of", lambda *_a, **_k: matte.CutoutAttempt(None, "no_subject")
    )
    record = picture()
    picture_passes._state_cutout(
        record, b"other bytes", DecodePasses(SubjectBudget(), MatteBudget())
    )
    assert "cutout" not in record["picture_facts"]
    assert store.read(digest) is not None
    assert store.read(matte.digest("isnet-anime", b"other bytes")) is None
