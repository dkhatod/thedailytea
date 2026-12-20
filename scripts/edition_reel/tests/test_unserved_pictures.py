"""What the shooter cannot serve, told to the composer that lays the page out.

The picture cache is the one place that knows which files a run can hand the reader. A plan that
asks for a missing one prints the loader's dashed `NO PICTURE` frame, and a reader reads that as
broken; so the run is read off the cache and handed to the composer (`compose(cannot_serve=...)`),
which re-negotiates: the cover takes its type front, a column picture drops out, the words take the
measure (ADR-0121 amendment 01).

These are the two answers this module must never get wrong: a warm cache withdraws nothing (the
pictured paper is the paper it was), and a cold one withdraws exactly the identities the plan prints.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from compose_days import input_key, unserved  # noqa: E402

from app.curated.contracts.absence import stem  # noqa: E402

STATED = "https://substackcdn.com/image/fetch/$s_!SIEz!,w_1456,c_limit,f_auto,q_auto:good"
PRINTED = "https://substackcdn.com/image/fetch/$s_!SIEz!,w_431,c_limit,f_auto,q_auto:good"
OTHER = "https://vedder.io/img/static/end_of_robot_learning/teaser.jpg"


def _bundle(*sources: str) -> dict[str, object]:
    """One frame whose page prints one picture primitive per source, as a plan states them."""
    return {
        "frames": [
            {
                "plan": {
                    "pages": [
                        {
                            "n": 1,
                            "primitives": [{"type": "picture", "src": source} for source in sources]
                            + [{"type": "text", "src": None}],
                        }
                    ]
                }
            }
        ]
    }


def _warm(cache: Path, *sources: str) -> Path:
    """A cache holding one resized file per address, named the way the shooter names it."""
    cache.mkdir(parents=True, exist_ok=True)
    for source in sources:
        digest = hashlib.sha256(source.encode()).hexdigest()
        (cache / f"{digest}.jpg").write_bytes(b"")
    return cache


def test_a_warm_cache_withdraws_nothing(tmp_path: Path) -> None:
    """Every address the plan prints is in the cache: the page keeps its picture."""
    cache = _warm(tmp_path / "cache", PRINTED, OTHER)
    assert unserved(_bundle(PRINTED, OTHER), cache) == frozenset()


def test_a_cold_cache_withdraws_the_identity_the_plan_prints(tmp_path: Path) -> None:
    """One missing file is withdrawn by identity, so any width of it is one absence."""
    cache = _warm(tmp_path / "cache", OTHER)
    assert unserved(_bundle(PRINTED, OTHER), cache) == frozenset({stem(STATED)})


def test_an_address_the_reader_never_fetches_is_not_a_withdrawal(tmp_path: Path) -> None:
    """A cut-out and an inline `data:` address are not cached files, and the shooter skips them."""
    cache = _warm(tmp_path / "cache", OTHER)
    plan = _bundle(OTHER, "/cutouts/abc123.webp", "data:image/svg+xml;charset=utf-8,%3Csvg")
    assert unserved(plan, cache) == frozenset()


def test_a_missing_cache_directory_withdraws_nothing(tmp_path: Path) -> None:
    """No cache at all is not every picture absent: the caller asked no question."""
    assert unserved(_bundle(PRINTED), tmp_path / "absent") == frozenset()


def test_the_absence_set_is_part_of_the_cache_key() -> None:
    """Two runs over one day, warm and cold, must never read each other's bundle."""
    warm = input_key(
        day="day-2026-12-01",
        engine_sha="e",
        corpus_sha256="c",
        overlay_sha256=None,
        style_sha256_value="s",
        desks=True,
    )
    cold = input_key(
        day="day-2026-12-01",
        engine_sha="e",
        corpus_sha256="c",
        overlay_sha256=None,
        style_sha256_value="s",
        desks=True,
        cannot_serve={stem(STATED)},
    )
    assert warm != cold
    assert warm == input_key(
        day="day-2026-12-01",
        engine_sha="e",
        corpus_sha256="c",
        overlay_sha256=None,
        style_sha256_value="s",
        desks=True,
        cannot_serve=frozenset(),
    )
    assert warm == input_key(
        day="day-2026-12-01",
        engine_sha="e",
        corpus_sha256="c",
        overlay_sha256=None,
        style_sha256_value="s",
        desks=True,
        strict=True,
    )
    lenient = input_key(
        day="day-2026-12-01",
        engine_sha="e",
        corpus_sha256="c",
        overlay_sha256=None,
        style_sha256_value="s",
        desks=True,
        strict=False,
    )
    assert lenient != warm
    assert cold != warm
