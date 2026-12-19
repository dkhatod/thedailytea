"""Distinct review plans or fact pools sharing one edition name stay distinct bundles."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.curated.dev import real_cache, review
from app.curated.dev.bundle_keys import plan_digest, station_keys
from app.curated.dev.fixture_inputs import fixture_editions, fixture_facts
from app.curated.styles import load_style


def test_two_plans_sharing_a_name_get_two_bundle_keys_and_two_cached_composes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first, second = fixture_editions()[:2]
    corpus, refetched, measured = (
        tmp_path / "corpus",
        tmp_path / "refetched",
        tmp_path / "measured",
    )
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
    assert set(review._unclashing(bundles, {})) == set(bundles)


def test_corpus_plans_key_by_path_not_inner_edition_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first = tmp_path / "live-2026-11-28-repaired.json"
    second = tmp_path / "live-2026-11-28.json"
    for path in (first, second):
        path.write_text("{}")
    keys: list[str] = []

    def fake_edited_day(edition: Any, tag: str, key: str = "") -> tuple[str, Any, list[Any]]:
        keys.append(key)
        return (f"{key}{tag}", edition, [])

    monkeypatch.setattr(review, "_edition_from_path", lambda path, **_kwargs: path)
    monkeypatch.setattr(review, "_edited_day", fake_edited_day)
    names = [
        name for name, _plan, _pool in review._corpus_plans(tmp_path, tag="-desks", desks=True)
    ]
    assert keys == [first.stem, second.stem]
    assert names == [f"{first.stem}-desks", f"{second.stem}-desks"]

def test_one_plan_two_fact_pools_get_two_station_keys_and_written_bundles(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    plan = fixture_editions()[0]
    facts = fixture_facts()
    one = next(iter(facts.values()))
    pool_one = tuple(facts.values())
    pool_two = tuple(
        item.model_copy(update={"version_id": "another"})
        if item.item_id == one.item_id
        else item
        for item in pool_one
    )
    assert plan_digest(plan, pool_one)[:12] == plan_digest(plan, pool_two)[:12]
    assert plan_digest(plan, pool_one) != plan_digest(plan, pool_two)
    plans = [("same", plan, pool_one), ("same", plan, pool_two)]
    keys = station_keys(plans)
    assert keys[0] != keys[1]
    assert all(key.startswith("same-") for key in keys)

    def fake_cached_bundle(name: str, plan: Any, pool: Any, **_kwargs: Any) -> dict[str, Any]:
        return {
            "edition_id": plan.edition_id,
            "label": name,
            "kind": "real",
            "frames": [],
            "badness": {},
            "findings": [],
            "critic": {"status": "ok"},
        }

    monkeypatch.setattr(real_cache, "cached_bundle", fake_cached_bundle)
    bundles = real_cache.station_bundles(
        plans,
        paths=(tmp_path, tmp_path, tmp_path),
        answers={},
        style=load_style(),
        cuts={},
    )
    assert sorted(bundles) == sorted(keys)
    assert len(bundles) == 2
    written = review.write_bundles(bundles, tmp_path / "written")
    assert sorted(path.stem for path in written[:-1]) == sorted(keys)
