"""One measured-day resolver feeds every cache key, loader and metadata report."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "backend"))

import compose_days  # noqa: E402
import reel  # noqa: E402
from compose_days import (  # noqa: E402
    bundle_input_key,
    cached_compose,
    compose_one,
    resolve_day_input,
    write_bundle,
)

from app.curated.probes import day_source, measured, review  # noqa: E402

DAY = "watching-2026-11-28"
SOURCE = REPO / "harness-local" / "corpus" / "real" / f"{DAY}.json"


def _need_corpus() -> None:
    if not SOURCE.is_file():
        pytest.skip(f"the private corpus day is absent ({SOURCE})")


def _doc(title: str) -> dict[str, Any]:
    document = json.loads(SOURCE.read_text())
    document["items"][0]["title"] = title
    return document


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _inline_pool(records: list[tuple[tuple[Any, ...], dict[str, Any]]]):
    from concurrent.futures import Future

    class InlinePool:
        def __init__(self, max_workers: int) -> None:
            self.max_workers = max_workers

        def __enter__(self) -> InlinePool:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

        def submit(self, function, *args: Any, **kwargs: Any) -> Future:
            records.append((args, kwargs))
            future: Future = Future()
            try:
                future.set_result(function(*args, **kwargs))
            except BaseException as error:
                future.set_exception(error)
            return future

    return InlinePool


def _titles(pool: list[Any]) -> set[str]:
    return {one.title for one in pool}


def _warm(bundle: dict[str, Any], cache: Path) -> Path:
    cache.mkdir(parents=True, exist_ok=True)
    for frame in bundle["frames"]:
        for page in (frame.get("plan") or {}).get("pages") or ():
            for part in page.get("primitives") or ():
                src = part.get("src")
                if (
                    part.get("type") == "picture"
                    and isinstance(src, str)
                    and src.startswith(("http://", "https://"))
                ):
                    (cache / f"{hashlib.sha256(src.encode()).hexdigest()}.jpg").write_bytes(b"")
    return cache


def test_non_default_measured_selection_drives_every_reader_and_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _need_corpus()
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    capture = corpus / f"{DAY}.json"
    shutil.copy2(SOURCE, capture)
    measured_a = tmp_path / "a" / "measured"
    measured_b = tmp_path / "b" / "measured"
    measured.write(measured_a, f"{DAY}.json", _doc("A overlay"))
    shaped_b = measured.write(measured_b, f"{DAY}.json", _doc("B overlay"))
    plain_b = measured_b / f"{DAY}.json"
    plain_b.write_text(json.dumps(_doc("PLAIN competing")))
    os.utime(plain_b, (shaped_b.stat().st_mtime + 50, shaped_b.stat().st_mtime + 50))
    monkeypatch.setattr(day_source, "MEASURED", measured_a)
    monkeypatch.setattr(review, "MEASURED", measured_a)

    selected = resolve_day_input(DAY, corpus, measured_b)
    assert selected.selected == shaped_b
    assert selected.selected_role == "measured"
    assert selected.overlay_sha256 == _sha(shaped_b)
    assert selected.selected_filename == shaped_b.name
    expected_doc = json.loads(shaped_b.read_text())
    assert expected_doc["items"][0]["title"] == "B overlay"

    default = review.one_day_edition(DAY, directory=corpus, desks=True)
    assert "A overlay" in _titles(default.pool)
    direct_edition = review.one_day_edition(DAY, directory=corpus, desks=True, measured=measured_b)
    assert "B overlay" in _titles(direct_edition.pool)
    assert "PLAIN competing" not in _titles(direct_edition.pool)
    assert measured_a == day_source.MEASURED
    assert measured_a == review.MEASURED

    options = {
        "corpus_dir": corpus,
        "measured_dir": measured_b,
        "engine_sha": "engine",
        "style_hash": "style",
        "cache_dir": tmp_path / "cache",
        "desks": True,
        "strict": True,
    }
    direct = compose_one(DAY, corpus_dir=corpus, measured_dir=measured_b, desks=True, strict=True)
    assert direct["overlay_sha256"] == _sha(shaped_b)
    assert direct["corpus_sha256"] == _sha(capture)
    key = bundle_input_key(
        selected, engine_sha="engine", style_sha256_value="style", desks=True, strict=True
    )
    fresh = cached_compose(DAY, **options)
    assert fresh["cache_hit"] is False
    assert fresh["input_key"] == key
    assert fresh["overlay_sha256"] == direct["overlay_sha256"]
    assert fresh["bundle"] == direct["bundle"]
    hit = cached_compose(DAY, **options)
    assert hit["cache_hit"] is True
    assert hit["input_key"] == key
    assert hit["bundle_sha256"] == fresh["bundle_sha256"]

    other = cached_compose(DAY, **{**options, "measured_dir": measured_a})
    assert other["input_key"] != key
    assert other["overlay_sha256"] == _sha(measured_a / measured.named(f"{DAY}.json"))
    switched = cached_compose(DAY, **options)
    assert switched["cache_hit"] is True
    assert switched["input_key"] == key

    out = tmp_path / "out"
    out.mkdir()
    written = write_bundle(out, fresh)
    state = {
        "schema": "tdt.edition-reel.state.v1",
        "cold_compose_seconds": 0.0,
        "days": {
            DAY: {
                "input_key": fresh["input_key"],
                "bundle_sha256": written["bundle_sha256"],
                "timings": fresh.get("timings", {}),
                "pages": fresh.get("pages", {}),
            }
        },
    }
    (out / "STATE.json").write_text(json.dumps(state))
    records: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    monkeypatch.setattr(reel, "ProcessPoolExecutor", _inline_pool(records))
    results, reused, _seconds = reel.reuse_or_compose(
        [DAY],
        out=out,
        previous=out,
        corpus=corpus,
        measured=measured_b,
        engine_key="engine",
        style_hash="style",
        workers=1,
        cache_dir=tmp_path / "cache",
        picture_cache=_warm(fresh["bundle"], tmp_path / "pictures"),
        strict=True,
    )
    assert records == [], "the previous output should match B's resolved key"
    assert reused[DAY]["reused"] is True
    assert results[DAY]["input_key"] == key
    assert results[DAY]["overlay_sha256"] == _sha(shaped_b)

    shaped_b.write_text(json.dumps(_doc("B mutated")))
    mutated = cached_compose(DAY, **options)
    assert mutated["input_key"] != key
    assert mutated["cache_hit"] is False
    assert mutated["overlay_sha256"] == _sha(shaped_b)
    assert any(item.get("title") == "B mutated" for item in mutated["bundle"]["items"].values())
    assert cached_compose(DAY, **options)["cache_hit"] is True

    shaped_b.write_text(json.dumps({"unrelated": True}))
    fallback = resolve_day_input(DAY, corpus, measured_b)
    assert fallback.selected == capture
    assert fallback.selected_role == "capture"
    assert fallback.overlay_sha256 is None
    fallback_compose = cached_compose(DAY, **options)
    assert fallback_compose["cache_hit"] is False
    assert fallback_compose["overlay_sha256"] is None
    assert fallback_compose["input_key"] != mutated["input_key"]
    assert measured_a == day_source.MEASURED
    assert measured_a == review.MEASURED


def test_legacy_overlay_mtime_winner_moves_selection_key_and_loaded_bytes(
    tmp_path: Path,
) -> None:
    _need_corpus()
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    shutil.copy2(SOURCE, corpus / f"{DAY}.json")
    legacy = tmp_path / "measured"
    legacy.mkdir()
    plain = legacy / f"{DAY}.json"
    stamped = legacy / f"{DAY}-aaaaaaaaaaaa.json"
    plain.write_text(json.dumps(_doc("PLAIN winner")))
    stamped.write_text(json.dumps(_doc("LEGACY winner")))
    os.utime(plain, (1000, 1000))
    os.utime(stamped, (2000, 2000))
    first = resolve_day_input(DAY, corpus, legacy)
    assert first.selected == stamped
    first_key = bundle_input_key(first, engine_sha="engine", style_sha256_value="style", desks=True)
    first_doc = json.loads(first.selected.read_text())
    assert first_doc["items"][0]["title"] == "LEGACY winner"
    os.utime(plain, (3000, 3000))
    second = resolve_day_input(DAY, corpus, legacy)
    assert second.selected == plain
    second_key = bundle_input_key(
        second, engine_sha="engine", style_sha256_value="style", desks=True
    )
    assert second_key != first_key
    assert second.overlay_sha256 == _sha(plain)


def test_cached_compose_uses_the_selected_overlay_metadata_not_the_plain_file(
    tmp_path: Path,
) -> None:
    _need_corpus()
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    shutil.copy2(SOURCE, corpus / f"{DAY}.json")
    measured_dir = tmp_path / "measured"
    shaped = measured.write(measured_dir, f"{DAY}.json", _doc("SHAPED"))
    plain = measured_dir / f"{DAY}.json"
    plain.write_text(json.dumps(_doc("PLAIN")))
    result = cached_compose(
        DAY,
        corpus_dir=corpus,
        measured_dir=measured_dir,
        engine_sha="engine",
        style_hash="style",
        cache_dir=tmp_path / "cache",
        desks=True,
        strict=True,
    )
    assert result["overlay_sha256"] == _sha(shaped)
    assert result["overlay_sha256"] != _sha(plain)


def test_selection_drift_during_compose_publishes_no_cache_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _need_corpus()
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    shutil.copy2(SOURCE, corpus / f"{DAY}.json")
    measured_dir = tmp_path / "measured"
    shaped = measured.write(measured_dir, f"{DAY}.json", _doc("B before"))
    cache = tmp_path / "cache"
    original = compose_days.compose_one

    def compose_then_change(day: str, **kwargs: Any) -> dict[str, Any]:
        result = original(day, **kwargs)
        shaped.write_text(json.dumps(_doc("B during")))
        return result

    monkeypatch.setattr(compose_days, "compose_one", compose_then_change)
    result = cached_compose(
        DAY,
        corpus_dir=corpus,
        measured_dir=measured_dir,
        engine_sha="engine",
        style_hash="style",
        cache_dir=cache,
        desks=True,
        strict=True,
    )
    assert result["cache_hit"] is False
    assert not (cache / result["input_key"]).exists()
