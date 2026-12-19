"""Two distinct review plans sharing one edition name stay two bundles and two cache entries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.curated.dev import real_cache, review
from app.curated.dev.fixture_inputs import fixture_editions
from app.curated.styles import load_style


def test_two_plans_sharing_a_name_get_two_bundle_keys_and_two_cached_composes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first, second = fixture_editions()[:2]
    corpus, refetched, measured = tmp_path / "corpus", tmp_path / "refetched", tmp_path / "measured"
    corpus.mkdir()
    (corpus / "live-2026-11-28.json").write_text("{}")
    helper = real_cache._compose_days()
    original = helper.cached_compose
    calls: list[tuple[str, str]] = []
    cache = tmp_path / "compose"

    def spy(day: str, **kwargs: Any) -> dict[str, Any]:
        calls.append((day, kwargs["variant"]))
        return original(day, **{**kwargs, "cache_dir": cache})

    seen: list[str] = []

    def fake_bundle_of(**kwargs: Any) -> dict[str, Any]:
        plan = kwargs["plan"]
        seen.append(plan.edition_id)
        return {"kind": kwargs["kind"], "edition_id": plan.edition_id, "frames": []}

    monkeypatch.setattr(helper, "cached_compose", spy)
    monkeypatch.setattr(review, "bundle_of", fake_bundle_of)
    bundles = real_cache.station_bundles(
        [("live-2026-11-28", first, ()), ("live-2026-11-28", second, ())],
        paths=(corpus, refetched, measured),
        answers={},
        style=load_style(),
        cuts={},
    )
    assert len(bundles) == 2
    assert sorted(bundle["edition_id"] for bundle in bundles.values()) == sorted(
        [first.edition_id, second.edition_id]
    )
    assert sorted(seen) == sorted([first.edition_id, second.edition_id])
    assert len(calls) == 2
    assert len({variant for _day, variant in calls}) == 2
    assert len(list(cache.iterdir())) == 2
