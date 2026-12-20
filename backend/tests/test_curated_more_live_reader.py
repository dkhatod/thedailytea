"""Fake-source checks for the live-day fixture's skip and exact-key contract."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.curated.probes import bundle_snapshot, real_cache, review
from tests.test_curated_more_live import LIVE_DESK_DAY, live_house_bundles

CALL = live_house_bundles._get_wrapped_function()


def _fixture(monkeypatch: pytest.MonkeyPatch, corpus: Path, refetched: Path, reader: Any):
    monkeypatch.setattr(review, "CORPUS", corpus)
    monkeypatch.setattr(review, "REFETCHED", refetched)
    monkeypatch.setattr(review, "read_house_bundles", reader)
    return CALL()


def test_absent_corpus_dirs_skip_but_present_empty_dirs_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    absent = tmp_path / "absent"
    calls: list[tuple[str, ...]] = []

    def reader(names: tuple[str, ...]) -> dict[str, dict[str, object]]:
        calls.append(names)
        return {}

    with pytest.raises(pytest.skip.Exception):
        _fixture(monkeypatch, absent, absent, reader)
    assert calls == []
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(AssertionError):
        _fixture(monkeypatch, empty, absent, reader)
    assert calls == [(LIVE_DESK_DAY,)]


def test_missing_or_duplicate_live_keys_fail_instead_of_picking_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = tmp_path / "real"
    corpus.mkdir()

    def missing(names: tuple[str, ...]) -> dict[str, dict[str, object]]:
        return {"other-day": {"edition_id": "other-day"}}

    with pytest.raises(AssertionError):
        _fixture(monkeypatch, corpus, tmp_path / "absent", missing)

    def duplicate(names: tuple[str, ...]) -> dict[str, dict[str, object]]:
        return {f"{LIVE_DESK_DAY}-abc123": {"edition_id": "duplicate"}}

    with pytest.raises(AssertionError):
        _fixture(monkeypatch, corpus, tmp_path / "absent", duplicate)


def test_named_read_requests_the_tuple_and_matches_the_full_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = tmp_path / "real"
    corpus.mkdir()
    full: dict[str, dict[str, object]] = {
        LIVE_DESK_DAY: {"edition_id": LIVE_DESK_DAY},
        "other-day": {"edition_id": "other-day"},
    }
    calls: list[tuple[str, ...]] = []

    def source(*, names: tuple[str, ...] = ()) -> dict[str, dict[str, object]]:
        calls.append(names)
        if names:
            return {name: full[name] for name in names if name in full}
        return dict(full)

    reader = bundle_snapshot.reader(source)
    named = _fixture(monkeypatch, corpus, tmp_path / "absent", reader)
    assert calls == [(LIVE_DESK_DAY,)]
    assert list(named) == [LIVE_DESK_DAY]
    whole = reader()
    assert named[LIVE_DESK_DAY] == whole[LIVE_DESK_DAY]
    assert "other-day" in whole


def test_named_station_builder_receives_only_the_live_day_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus, refetched, measured = (tmp_path / name for name in ("real", "refetched", "measured"))
    for directory in (corpus, refetched, measured):
        directory.mkdir()
    monkeypatch.setattr(review, "CORPUS", corpus)
    monkeypatch.setattr(review, "REFETCHED", refetched)
    monkeypatch.setattr(review, "MEASURED", measured)
    monkeypatch.setattr(real_cache, "_house", None)
    monkeypatch.setattr(
        review,
        "real_day_plans",
        lambda: [
            ("other-day", None, ()),
            (LIVE_DESK_DAY, None, ()),
        ],
    )
    seen: list[list[str]] = []

    def station(plans, **_kwargs):
        seen.append([name for name, _plan, _pool in plans])
        return {}

    monkeypatch.setattr(real_cache, "station_bundles", station)
    assert real_cache.build_real_bundles(names=(LIVE_DESK_DAY,)) == {}
    assert seen == [[LIVE_DESK_DAY]]
    monkeypatch.setattr(real_cache, "_house", None)
    assert real_cache.build_real_bundles() == {}
    assert seen[-1] == ["other-day", LIVE_DESK_DAY]
