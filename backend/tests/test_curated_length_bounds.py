"""Extreme extracted lengths must not be presented as credible timings."""

from app.curated.facts.words import reading_minutes, stated_minutes


def test_impossible_extracted_lengths_are_unknown() -> None:
    # Coffeehouses and the Rise of Science PDF; NASA live-stream artefact.
    assert reading_minutes(2496 * 238) is None
    assert stated_minutes(550 * 60) is None


def test_length_boundaries_remain_inclusive() -> None:
    assert reading_minutes(180 * 238) == 180
    assert reading_minutes(180 * 238 + 1) is None
    assert stated_minutes(360 * 60) == 360
    assert stated_minutes(360 * 60 + 1) is None
