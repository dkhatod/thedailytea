"""The rest page is a whole sheet (`beat.sheet_sections`), judged on the real nights.

The rest is the paper's one earned page of air (`flow/furniture/breather.py`): the biggest still
the edition has not printed yet, else the run's own quote. Two nights print the two variants, so
each law is judged where the paper states it — the plate bleeds to the trim on 1 Dec, and 2 Dec
sets its own phrase, centred on the sheet, after the desk split printed both dominating stills on
the desks' own pages (7 December 2026; the test used to demand a plate of every night).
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


def test_the_plate_bleeds_to_the_trim_on_the_night_it_prints() -> None:
    """1 Dec's rest: a plate at the trim's own edge, its words in the measure, no running head."""
    rest, frame = _rest(_compose("day-2026-12-01"))
    assert not any(one.get("group_id") == "head:page" for one in rest["primitives"])
    picture = next(one for one in rest["primitives"] if one["type"] == "picture")
    # The picture crosses the margin and stops inside the trim: the plate is the page's edge.
    assert picture["x_px"] == 0, "the plate starts at the paper's own edge"
    assert picture["w_px"] >= frame["width_px"] - 2, "the plate spans the trim"
    # Its words keep the column the reader knows, so the plate breaks the margin and the type
    # does not.
    words = [
        one
        for one in rest["primitives"]
        if one["type"] == "text" and one.get("role") in ("title", "credit")
    ]
    assert words, "the plate states the words that made it"
    assert all(one["x_px"] == frame["margin_left_px"] for one in words)
    # A sheet is composed about its middle: the plate hangs inside the sheet and never past
    # the content foot.
    foot = frame["height_px"] - frame["margin_bottom_px"]
    assert picture["y_px"] >= frame["margin_top_px"]
    assert picture["y_px"] + picture["h_px"] <= foot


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
    block = [
        one
        for one in rest["primitives"]
        if one.get("role") in ("body", "title", "credit") and one.get("type") == "text"
    ]
    top = min(one["y_px"] for one in block)
    bottom = max(one["y_px"] + one["h_px"] for one in block)
    above = top - frame["margin_top_px"]
    below = frame["height_px"] - frame["margin_bottom_px"] - bottom
    assert abs(above - below) <= frame["line_px"], (
        f"the phrase is not composed about the middle: {above} px above, {below} px below"
    )


def test_the_sheet_is_a_style_row() -> None:
    """Parameter test: with no sheet sections the rest keeps its running head and sits at the head.

    The row is `beat.sheet_sections`. A rest page named there prints no running head and composes
    its block about the middle of the sheet; a rest page named nowhere keeps the running head and
    starts at the head edge. One data change, one different page.
    """
    sheet, frame = _rest(_compose("day-2026-12-01"))
    restyle = lambda style: with_beat(style, sheet_sections=())  # noqa: E731 - one parameter
    plain_bundle = _compose("day-2026-12-01", restyle=restyle)
    plain, _ = _rest(plain_bundle)
    assert not any(one.get("group_id") == "head:page" for one in sheet["primitives"])
    assert any(one.get("group_id") == "head:page" for one in plain["primitives"]), (
        "a rest page that names no sheet keeps its running head"
    )
    hanging = next(one for one in sheet["primitives"] if one["type"] == "picture")
    head = next(one for one in plain["primitives"] if one["type"] == "picture")
    assert head["y_px"] < hanging["y_px"], "a sheet hangs its plate; a page without one does not"
    # The plate crosses the margin in both: the sheet decides the head and the middle, not the
    # bleed (art-direction §1: a picture crosses anything).
    assert head["x_px"] == 0 and hanging["x_px"] == 0
    assert head["w_px"] >= frame["width_px"] - 2
