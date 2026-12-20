"""Cached plans key and load the measured directory they are given."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from app.curated.probes import measured, real_cache, review

DAY = "watching-2026-11-28"
REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "harness-local" / "corpus" / "real" / f"{DAY}.json"


def _need() -> None:
    if not SOURCE.is_file():
        pytest.skip(f"the private corpus day is absent ({SOURCE})")


def _doc(title: str) -> dict[str, Any]:
    document = json.loads(SOURCE.read_text())
    document["items"][0]["title"] = title
    return document


def _titles(pool: list[Any] | tuple[Any, ...]) -> set[str]:
    return {one.title for one in pool}


def test_corpus_plans_load_the_explicit_measured_directory(tmp_path: Path) -> None:
    _need()
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    shutil.copy2(SOURCE, corpus / f"{DAY}.json")
    measured_a = tmp_path / "a" / "measured"
    measured_b = tmp_path / "b" / "measured"
    measured.write(measured_a, f"{DAY}.json", _doc("A overlay"))
    measured.write(measured_b, f"{DAY}.json", _doc("B overlay"))
    a = review._corpus_plans(corpus, tag="-desks", desks=True, measured=measured_a)
    b = review._corpus_plans(corpus, tag="-desks", desks=True, measured=measured_b)
    assert "A overlay" in _titles(a[0][2])
    assert "B overlay" in _titles(b[0][2])


def test_cached_plans_key_and_loader_follow_the_same_measured_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _need()
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    shutil.copy2(SOURCE, corpus / f"{DAY}.json")
    refetched = tmp_path / "refetched"
    refetched.mkdir()
    measured_a = tmp_path / "a" / "measured"
    measured_b = tmp_path / "b" / "measured"
    measured.write(measured_a, f"{DAY}.json", _doc("A overlay"))
    measured.write(measured_b, f"{DAY}.json", _doc("B overlay"))
    monkeypatch.setattr(review, "CORPUS", corpus)
    monkeypatch.setattr(review, "REFETCHED", refetched)
    monkeypatch.setattr(real_cache, "COMPOSE_CACHE", tmp_path / "cache")
    review.real_day_plans.cache_clear()
    try:
        monkeypatch.setattr(review, "MEASURED", measured_b)
        b = next(one for one in review.real_day_plans() if one[0] == f"{DAY}-desks")
        assert "B overlay" in _titles(b[2])
        b_key = (tmp_path / "cache" / "plans").glob("*.pkl")
        first_files = {path.name for path in b_key}
        assert len(first_files) == 1

        monkeypatch.setattr(review, "MEASURED", measured_a)
        review.real_day_plans.cache_clear()
        a = next(one for one in review.real_day_plans() if one[0] == f"{DAY}-desks")
        assert "A overlay" in _titles(a[2])
        second_files = {path.name for path in (tmp_path / "cache" / "plans").glob("*.pkl")}
        assert second_files != first_files
    finally:
        review.real_day_plans.cache_clear()
