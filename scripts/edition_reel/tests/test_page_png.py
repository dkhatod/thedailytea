"""Falsifiers for the one-page command: day lookup, the cache verdict, a picture's name.

The command is the lane's instrument, so its failures are the expensive kind: a day that resolves
to the wrong file draws the wrong paper, and a cache verdict that says `hit` for a fresh compose
tells a lane its change had no effect. These tests use small directories and plan documents, not a
live browser and not the corpus: the shot itself is proved by the command's own output.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REEL = Path(__file__).resolve().parents[1]
SCRIPTS = REEL.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import page_png  # noqa: E402  # pyrefly: ignore[missing-import]


def _day(directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    path.write_text("{}\n", encoding="utf-8")
    return path


def test_a_day_is_found_by_name_in_the_directory_that_holds_it(tmp_path: Path) -> None:
    real, refetched = tmp_path / "real", tmp_path / "refetched"
    _day(real, "live-2026-11-16")
    path = _day(refetched, "live-2026-11-16-refetched")
    found = page_png.resolve_day("live-2026-11-16-refetched", roots=(real, refetched))
    assert found.name == "live-2026-11-16-refetched"
    assert found.corpus_dir == refetched
    assert path.is_file()


def test_a_nightly_day_is_found_under_its_day_prefix(tmp_path: Path) -> None:
    """The export writes `day-<date>.json`: a lane naming that date must reach it."""
    measured = tmp_path / "measured"
    _day(measured, "day-2026-12-01")
    found = page_png.resolve_day("2026-12-01", roots=(measured,))
    assert (found.name, found.corpus_dir) == ("day-2026-12-01", measured)


def test_a_bare_date_must_name_exactly_one_day(tmp_path: Path) -> None:
    real, measured = tmp_path / "real", tmp_path / "measured"
    _day(real, "live-2026-11-16")
    alone = page_png.resolve_day("2026-11-16", roots=(real, measured))
    assert alone.name == "live-2026-11-16", "one match resolves to it"
    _day(real, "live-2026-11-16-repaired")
    with pytest.raises(SystemExit) as many:
        page_png.resolve_day("2026-11-16", roots=(real, measured))
    assert "names 2 days" in str(many.value), "two matches is a question, never a guess"


def test_the_measured_overlay_is_read_beside_the_corpus(tmp_path: Path) -> None:
    real, measured = tmp_path / "real", tmp_path / "measured"
    _day(real, "live-2026-11-16")
    measured.mkdir()
    assert page_png.resolve_day("live-2026-11-16", roots=(real,)).measured_dir == measured
    bare = tmp_path / "lonely" / "real"
    _day(bare, "live-2026-11-16")
    found = page_png.resolve_day("live-2026-11-16", roots=(bare,))
    assert found.measured_dir == bare / "measured", "a corpus with no overlay is still a day"


def test_the_cache_verdict_names_the_axis_that_moved(tmp_path: Path) -> None:
    """`hit` or `miss (<axis>)`: an absent entry is an input that moved, not a shrug."""
    from compose_days import file_sha256, input_key

    corpus, cache = tmp_path / "real", tmp_path / "cache"
    _day(corpus, "day-2026-12-01")
    day = page_png.Day("day-2026-12-01", corpus, tmp_path / "measured")
    key = input_key(
        day=day.name,
        engine_sha="e1",
        corpus_sha256=file_sha256(corpus / f"{day.name}.json"),
        overlay_sha256=None,
        style_sha256_value="s1",
        desks=True,
    )
    assert "no entry" in page_png.miss_reason(
        day, no_cache=False, cache_dir=cache, engine_sha="e1", style="s1"
    )
    entry = cache / key
    entry.mkdir(parents=True)
    (entry / f"{day.name}.json").write_text(
        json.dumps({"frames": [{"frame": {"frame_id": "a4"}, "plan": {"pages": []}}]}),
        encoding="utf-8",
    )
    reason = page_png.miss_reason(day, no_cache=False, cache_dir=cache, engine_sha="e1", style="s1")
    assert reason == "incomplete entry (a4 plan absent)", reason
    assert (
        page_png.miss_reason(day, no_cache=True, cache_dir=cache, engine_sha="e1", style="s1")
        == "--no-cache"
    ), "an asked-for recompose is not a stale cache"


def test_a_missing_picture_is_named_from_the_plan() -> None:
    """The shooter reports a hash; the plan knows which story the picture belongs to."""
    bundle = {
        "frames": [
            {
                "frame": {"frame_id": "a4"},
                "plan": {
                    "pages": [
                        {
                            "n": 1,
                            "primitives": [
                                {
                                    "type": "picture",
                                    "src": "https://c.test/a.jpg",
                                    "alt": None,
                                    "item_id": "i1",
                                    "picture_item_id": "i1",
                                },
                                {"type": "text", "lines": [{"text": "words"}]},
                            ],
                        }
                    ]
                },
            }
        ]
    }
    import hashlib

    hash_ = hashlib.sha256(b"https://c.test/a.jpg").hexdigest()[:16]
    assert page_png.picture_names(bundle) == {hash_: "i1"}


def test_the_command_shares_the_reels_one_composer() -> None:
    """One compose path: a second one is what let a bundle and a PNG disagree (PG1 DESIGN)."""
    from compose_days import cached_compose, engine_key, style_sha256

    assert page_png.cached_compose is cached_compose
    assert page_png.engine_key is engine_key
    assert page_png.style_sha256 is style_sha256
