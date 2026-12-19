"""The rest page is a whole sheet (`beat.sheet_sections`), judged on the real nights.

The rest is the paper's one earned page of air (`flow/furniture/breather.py`): the biggest still
the edition has not printed yet, else the run's own quote. On 1 Dec the run's only dominating still
prints on its story's page, so both nights set their own phrase, centred on the sheet; the plate
bleed and share are judged by `test_curated_rest_plate`.
"""

from __future__ import annotations

import pytest

from tests.beat_style import with_beat


def _compose(day: str, **restyle):
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts/edition_reel"))
    if not (root / f"harness-local/corpus/nightly/{day}.json").is_file():
        pytest.skip("corpus night absent")
    from compose_days import compose_one

    result = compose_one(
        day,
        corpus_dir=root / "harness-local/corpus/nightly",
        measured_dir=root / "harness-local/corpus/measured",
        **restyle,
    )
    return result["bundle"]


def _rest(bundle: dict, frame_id: str = "a4") -> tuple[dict, dict]:
    """The one page of air, and its frame: a night states one rest and never two."""
    drawn = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == frame_id)
    rests = [one for one in drawn["plan"]["pages"] if one["section"] == "breather"]
    assert len(rests) == 1, f"the night printed {len(rests)} pages of air"
    return rests[0], drawn["frame"]


def _quote_block(rest: dict) -> list[dict]:
    block = [one for one in rest["primitives"] if one.get("role") in ("body", "title", "credit")]
    return [one for one in block if one.get("type") == "text"]


def test_the_rest_sets_the_runs_quote_when_its_only_still_has_printed() -> None:
    """1 Dec's rest: its one dominating still printed on the story, so the quote holds the sheet."""
    bundle = _compose("day-2026-12-01")
    rest, frame = _rest(bundle)
    assert not any(one.get("group_id") == "head:page" for one in rest["primitives"])
    assert not [one for one in rest["primitives"] if one["type"] == "picture"]
    air = {
        one["group_id"].split(":", 1)[1]
        for one in rest["primitives"]
        if (one.get("group_id") or "").startswith("air:")
    }
    assert len(air) == 1
    still = next(iter(air))
    drawn = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == "a4")
    assert [
        page["n"]
        for page in drawn["plan"]["pages"]
        if any(
            one["type"] == "picture" and one.get("item_id") == still for one in page["primitives"]
        )
    ], "the run's dominating still printed on its story's page"
    block = _quote_block(rest)
    top = min(one["y_px"] for one in block)
    bottom = max(one["y_px"] + one["h_px"] for one in block)
    above = top - frame["margin_top_px"]
    below = frame["height_px"] - frame["margin_bottom_px"] - bottom
    assert abs(above - below) <= frame["line_px"]


def test_a_rest_with_no_unprinted_still_sets_its_own_quote_about_the_middle() -> None:
    """2 Dec's rest: no dominating still is left, so the run's phrase holds the sheet."""
    rest, frame = _rest(_compose("day-2026-12-02"))
    assert not any(one.get("group_id") == "head:page" for one in rest["primitives"])
    assert not [one for one in rest["primitives"] if one["type"] == "picture"], (
        "the rest shows only a file no other page printed, and this night printed them all"
    )
    # The phrase is set about the middle of the sheet: the air above the block and the air
    # below it differ by less than a line, where it used to sit at the head edge and leave two
    # thirds of the sheet empty. The folio belongs to the page's furniture, not the block.
    block = _quote_block(rest)
    top = min(one["y_px"] for one in block)
    bottom = max(one["y_px"] + one["h_px"] for one in block)
    above = top - frame["margin_top_px"]
    below = frame["height_px"] - frame["margin_bottom_px"] - bottom
    assert abs(above - below) <= frame["line_px"], (
        f"the phrase is not composed about the middle: {above} px above, {below} px below"
    )


def test_the_sheet_is_a_style_row() -> None:
    """A style that names no sheet keeps the rest's running head and sits at the head edge."""
    sheet, frame = _rest(_compose("day-2026-12-01"))
    restyle = lambda style: with_beat(style, sheet_sections=())  # noqa: E731 - one parameter
    plain_bundle = _compose("day-2026-12-01", restyle=restyle)
    plain, _ = _rest(plain_bundle)
    assert not any(one.get("group_id") == "head:page" for one in sheet["primitives"])
    assert any(one.get("group_id") == "head:page" for one in plain["primitives"]), (
        "a rest page that names no sheet keeps its running head"
    )
    hanging = min(one["y_px"] for one in _quote_block(sheet))
    head = min(one["y_px"] for one in _quote_block(plain))
    assert head < hanging, "a sheet hangs its block; a page without one does not"
    assert hanging - frame["margin_top_px"] >= frame["line_px"]
