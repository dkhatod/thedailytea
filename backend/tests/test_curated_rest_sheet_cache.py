"""The rest-sheet cache: two nights, validated hits, direct overrides and parity."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/edition_reel"))

import compose_days  # noqa: E402

from tests.rest_sheet_cache import CACHE_NIGHTS, REST_VARIANT  # noqa: E402
from tests.rest_sheet_cache import compose as _compose  # noqa: E402

NIGHTLY = ROOT / "harness-local" / "corpus" / "nightly"


def _need(*days: str) -> None:
    missing = [day for day in days if not (NIGHTLY / f"{day}.json").is_file()]
    if missing:
        pytest.skip(f"corpus nights absent: {missing}")


def test_only_the_two_stable_unoverridden_nights_use_the_rest_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _need("day-2026-12-02", "day-2026-11-30")
    cached_calls: list[tuple[str, dict[str, Any]]] = []
    direct_calls: list[tuple[str, dict[str, Any]]] = []

    def cached(day: str, **kwargs: Any) -> dict[str, Any]:
        cached_calls.append((day, kwargs))
        return {"bundle": {"which": "cached", "day": day}}

    def direct(day: str, **kwargs: Any) -> dict[str, Any]:
        direct_calls.append((day, kwargs))
        return {"bundle": {"which": "direct", "day": day}}

    monkeypatch.setattr(compose_days, "cached_compose", cached)
    monkeypatch.setattr(compose_days, "compose_one", direct)
    for day in CACHE_NIGHTS:
        assert _compose(day)["which"] == "cached"
    assert [day for day, _kwargs in cached_calls] == list(CACHE_NIGHTS)
    for _day, kwargs in cached_calls:
        assert kwargs["corpus_dir"] == NIGHTLY
        assert kwargs["measured_dir"] == ROOT / "harness-local" / "corpus" / "measured"
        assert kwargs["desks"] is True
        assert kwargs["strict"] is True
        assert kwargs["variant"] == REST_VARIANT
        assert "picture_cache" not in kwargs
    assert _compose("day-2026-12-01", strict=False)["which"] == "direct"
    assert _compose("day-2026-11-30")["which"] == "direct"
    assert [day for day, _kwargs in direct_calls] == ["day-2026-12-01", "day-2026-11-30"]
    assert direct_calls[0][1]["strict"] is False


def _relabel(bundle: dict[str, Any], day: str) -> dict[str, Any]:
    clone = copy.deepcopy(bundle)
    clone["edition_id"] = day
    clone["date"] = day.removeprefix("day-")
    for frame in clone["frames"]:
        if frame["plan"] is not None:
            frame["plan"]["edition_id"] = day
    return clone


def _stub_composer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    base = compose_days.compose_one(
        "watching-2026-11-28",
        corpus_dir=ROOT / "harness-local" / "corpus" / "real",
        measured_dir=tmp_path / "cheap-measured",
        desks=True,
        strict=True,
    )["bundle"]
    calls: list[str] = []

    def compose(day: str, **_kwargs: Any) -> dict[str, Any]:
        calls.append(day)
        bundle = _relabel(base, day)
        return {
            "day": day,
            "bundle": bundle,
            "corpus_sha256": "corpus",
            "overlay_sha256": None,
            "timings": {},
            "pages": {
                frame["frame"]["frame_id"]: len(frame["plan"]["pages"]) if frame["plan"] else 0
                for frame in bundle["frames"]
            },
        }

    monkeypatch.setattr(compose_days, "compose_one", compose)
    return calls, compose


def test_two_passes_over_both_nights_pay_two_composes_and_match_direct_frames(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _need(*CACHE_NIGHTS)
    cache = tmp_path / "cache"
    monkeypatch.setattr(compose_days, "DEFAULT_COMPOSE_CACHE", cache)
    calls, direct_compose = _stub_composer(monkeypatch, tmp_path)
    cached: dict[str, dict[str, Any]] = {}
    for _pass in range(2):
        for day in CACHE_NIGHTS:
            bundle = _compose(day)
            if day in cached:
                assert bundle == cached[day]
            cached[day] = bundle
    assert calls == list(CACHE_NIGHTS)
    for day in CACHE_NIGHTS:
        direct = direct_compose(day)["bundle"]
        assert cached[day] == direct
        entries = [entry for entry in cache.iterdir() if (entry / f"{day}.json").is_file()]
        assert len(entries) == 1
        for frame in direct["frames"]:
            frame_id = frame["frame"]["frame_id"]
            stored = json.loads((entries[0] / f"{day}-{frame_id}.json").read_text())
            assert stored == frame["plan"]


def test_a_malformed_rest_hit_is_missed_and_recomposed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _need("day-2026-12-01")
    cache = tmp_path / "cache"
    monkeypatch.setattr(compose_days, "DEFAULT_COMPOSE_CACHE", cache)
    calls, _direct_compose = _stub_composer(monkeypatch, tmp_path)
    first = _compose("day-2026-12-01")
    entries = [entry for entry in cache.iterdir() if (entry / "day-2026-12-01.json").is_file()]
    assert len(entries) == 1
    (entries[0] / "day-2026-12-01.json").write_text("{broken")
    second = _compose("day-2026-12-01")
    assert second == first
    assert calls == ["day-2026-12-01", "day-2026-12-01"]
