"""The rest-sheet night fixture: two stable nights share the validated compose cache."""

from __future__ import annotations

from pathlib import Path

CACHE_NIGHTS = ("day-2026-12-01", "day-2026-12-02")
REST_VARIANT = "rest_sheet"


def compose(day: str, **restyle):
    import sys

    import pytest

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts/edition_reel"))
    if not (root / f"harness-local/corpus/nightly/{day}.json").is_file():
        pytest.skip("corpus night absent")
    from compose_days import (
        DEFAULT_COMPOSE_CACHE,
        cached_compose,
        compose_one,
        engine_key,
        style_sha256,
    )

    nightly = root / "harness-local/corpus/nightly"
    measured = root / "harness-local/corpus/measured"
    if not restyle and day in CACHE_NIGHTS:
        result = cached_compose(
            day,
            corpus_dir=nightly,
            measured_dir=measured,
            engine_sha=engine_key(),
            style_hash=style_sha256(),
            cache_dir=DEFAULT_COMPOSE_CACHE,
            desks=True,
            strict=True,
            variant=REST_VARIANT,
        )
    else:
        result = compose_one(
            day,
            corpus_dir=nightly,
            measured_dir=measured,
            **restyle,
        )
    return result["bundle"]
