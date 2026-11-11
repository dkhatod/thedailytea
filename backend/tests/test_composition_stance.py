"""The stance type scale and the stance files (ADR-0072 §6, milestone F1).

F1 is data plus a refusal, so these tests pin three things:

1. the scale is the study's, and its leading is on the grid — so a later pass
   can count rows instead of asking a browser;
2. a stance round-trips through load → validate → serialize unchanged, because
   an archived edition must re-render with the stance it was printed with;
3. the refusals are codes, not messages: below the floor, out of order, a page
   or device the registry does not have.

The old composer's `app.composition.typography` is not imported here on
purpose: the two scales must be able to move independently.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.composition.stance import (
    ARCHETYPES,
    BASELINE_PX,
    DEFAULT_SCALE,
    DEVICES,
    FLOOR_PX,
    SCALE_CODES,
    STANCE_CODES,
    STANCE_DIR,
    STEP_NAMES,
    GestureBudget,
    ScaleError,
    StanceError,
    build_scale,
    dump_stance,
    load_stance,
    parse_stance,
    validate_scale,
)

SHIPPED = sorted(STANCE_DIR.glob("*.toml"))


# --- The scale -------------------------------------------------------------


def test_scale_is_ten_steps_in_reading_order() -> None:
    assert (
        DEFAULT_SCALE.names
        == STEP_NAMES
        == (
            "caption",
            "brief",
            "body",
            "deck",
            "second",
            "section",
            "title",
            "feature",
            "display",
            "turn",
        )
    )
    assert DEFAULT_SCALE.size("body") == 15.0
    assert DEFAULT_SCALE.leading("body") == 1.5


def test_every_line_box_is_whole_baseline_rows() -> None:
    for name in STEP_NAMES:
        step = DEFAULT_SCALE[name]
        rows = step.line_px / BASELINE_PX
        assert rows == pytest.approx(round(rows)), f"{name} sits off the grid"
        assert DEFAULT_SCALE.grid_rows(name) == round(rows)


def test_no_step_is_below_the_reading_floor() -> None:
    assert DEFAULT_SCALE.size("caption") == FLOOR_PX
    assert min(DEFAULT_SCALE.size(name) for name in STEP_NAMES) >= FLOOR_PX


def test_a_scale_below_the_floor_is_refused_with_its_code() -> None:
    sizes = {name: DEFAULT_SCALE.size(name) for name in STEP_NAMES}
    sizes["caption"] = 9.0
    with pytest.raises(ScaleError) as refused:
        validate_scale(build_scale(sizes))
    assert refused.value.code == "below_floor"
    assert refused.value.params["step"] == "caption"
    assert refused.value.reason["kind"] == "type_scale"


def test_a_scale_out_of_order_is_refused_with_its_code() -> None:
    sizes = {name: DEFAULT_SCALE.size(name) for name in STEP_NAMES}
    sizes["deck"], sizes["second"] = sizes["second"], sizes["deck"]
    with pytest.raises(ScaleError) as refused:
        validate_scale(build_scale(sizes))
    assert refused.value.code in {"out_of_order"}
    assert refused.value.params["step"] == "second"


def test_a_scale_missing_a_step_is_refused() -> None:
    sizes = {name: DEFAULT_SCALE.size(name) for name in STEP_NAMES if name != "caption"}
    with pytest.raises(ScaleError) as refused:
        validate_scale(build_scale(sizes))
    assert refused.value.code == "missing_step"
    assert refused.value.params["step"] == "caption"


@pytest.mark.parametrize("px", [0.0, -4.0, float("nan"), float("inf")], ids=str)
def test_a_size_that_is_not_a_size_is_refused_before_leading(px: float) -> None:
    """Zero used to be a ZeroDivisionError and nan a ValueError, from
    `derive_leading` dividing by a size nobody had checked (production-t5d F1)."""
    sizes = {name: DEFAULT_SCALE.size(name) for name in STEP_NAMES} | {"caption": px}
    with pytest.raises(ScaleError) as refused:
        build_scale(sizes)
    assert refused.value.code == "bad_size"
    assert refused.value.params["step"] == "caption"
    assert refused.value.kind == "type_scale"


@pytest.mark.parametrize("baseline", [0.0, -4.0, float("nan"), float("inf")], ids=str)
def test_a_baseline_that_is_not_a_length_is_refused_before_leading(baseline: float) -> None:
    """`baseline_px` is a public argument and `derive_leading` divides by it.

    Zero was a ZeroDivisionError, nan passed every range test and built a scale
    whose rows were nan, and a negative baseline built a scale that only failed
    later, in `grid_rows`. It is the same class of check as `bad_size`, so it
    raises before any leading is derived (production-t5e).
    """
    sizes = {name: DEFAULT_SCALE.size(name) for name in STEP_NAMES}
    with pytest.raises(ScaleError) as refused:
        build_scale(sizes, baseline_px=baseline)
    assert refused.value.code == "bad_baseline"
    assert refused.value.kind == "type_scale"
    # A finite baseline is shown as the number, nan and inf as text, so the
    # refusal stays a JSON body a build log can print.
    assert "baseline_px" in refused.value.params
    assert "bad_baseline" in SCALE_CODES


# --- The stance files ------------------------------------------------------

def test_the_shipped_stances_are_the_ones_we_ship() -> None:
    """In name order. `signal` (TASK-DK0344) is not the default and states a band of its own."""
    assert [path.stem for path in SHIPPED] == ["broadside", "field-notes", "signal"]


@pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.stem)
def test_shipped_stance_validates(path: Path) -> None:
    stance = load_stance(path)
    assert stance.name == path.stem
    assert stance.label
    assert stance.thesis
    assert stance.pages, "a stance with no page archetype can print nothing"
    assert all(page in ARCHETYPES for page in stance.pages)
    assert all(device in DEVICES for device in stance.devices)
    assert stance.scale.size("body") == 15.0
    assert stance.measure.characters == (52, 62)


@pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.stem)
def test_shipped_stance_round_trips_unchanged(path: Path) -> None:
    stance = load_stance(path)
    text = dump_stance(stance)
    assert parse_stance(text) == stance
    assert dump_stance(parse_stance(text)) == text, "serialize is idempotent"


def test_broadside_encodes_the_study() -> None:
    stance = load_stance(STANCE_DIR / "broadside.toml")
    assert stance.thesis == "type is the picture"
    assert stance.permits("band")
    assert stance.permits("placard_index")
    assert stance.permits("pull_quote")
    assert stance.permits("statistic")
    assert not stance.permits("picture")
    assert "photo_essay" in stance.refuses
    assert stance.measure.columns == (2, 3, 4)


def test_field_notes_encodes_the_study() -> None:
    stance = load_stance(STANCE_DIR / "field-notes.toml")
    assert stance.permits("margin_note")
    assert stance.permits("picture")
    assert not stance.permits("plate")
    assert not stance.permits("band")
    assert stance.measure.columns == (1, 2)


def test_gesture_budget_grows_with_the_edition_and_stops() -> None:
    air = GestureBudget(short=2, long=3)
    assert air.gestures(pages=1) == 2
    assert air.gestures(pages=6) == 2
    assert air.gestures(pages=7) == 3
    assert air.gestures(pages=40) == 3


# --- Refusals --------------------------------------------------------------

GOOD = (STANCE_DIR / "broadside.toml").read_text(encoding="utf-8")


def refused(text: str) -> StanceError:
    with pytest.raises(StanceError) as caught:
        parse_stance(text)
    return caught.value


def test_a_stance_below_the_floor_is_refused_with_the_typography_code() -> None:
    error = refused(GOOD.replace("caption_px = 10.5", "caption_px = 9.0"))
    assert error.code == "below_floor"
    assert error.params == {"section": "type", "step": "caption", "px": 9.0, "floor": FLOOR_PX}


def test_a_device_the_registry_lacks_is_refused() -> None:
    error = refused(GOOD.replace("[devices]\n", "[devices]\nhologram = true\n"))
    assert error.code == "unknown_key"
    assert error.params["key"] == "devices.hologram"


def test_a_missing_device_is_refused_so_no_stance_silently_defaults() -> None:
    error = refused(GOOD.replace("cover_rack = false\n", ""))
    assert error.code == "missing_key"
    assert error.params["key"] == "devices.cover_rack"


def test_an_archetype_the_registry_lacks_is_refused() -> None:
    error = refused(GOOD.replace('"close"]', '"close", "spread"]'))
    assert error.code == "unknown_archetype"
    assert error.params["page"] == "spread"


def test_a_stance_that_permits_and_refuses_the_same_thing_is_refused() -> None:
    # Broadside refuses `plate`; permitting it in the same file is a contradiction.
    error = refused(GOOD.replace("plate = false", "plate = true"))
    assert error.code == "contradiction"
    assert error.params == {"field": "devices", "both": "plate"}
    assert "plate" in DEVICES


def test_a_stance_whose_file_name_disagrees_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "ledger.toml"
    path.write_text(GOOD, encoding="utf-8")
    with pytest.raises(StanceError) as caught:
        load_stance(path)
    assert caught.value.code == "name_mismatch"
    assert caught.value.params == {"file": "ledger", "name": "broadside"}


def test_a_bad_ink_is_refused() -> None:
    error = refused(GOOD.replace('ink = "#12100d"', 'ink = "black"'))
    assert error.code == "bad_ink"
    assert error.params["key"] == "ink"


def test_a_bad_gesture_budget_is_refused() -> None:
    error = refused(GOOD.replace("gestures_up_to_6_pages = 2", "gestures_up_to_6_pages = 5"))
    assert error.code == "bad_value"
    assert error.params["key"] == "air"


@pytest.mark.parametrize(
    "value", ["2.9", "0.5", "nan", "inf"], ids=["fractional", "half", "nan", "inf"]
)
def test_a_gesture_budget_that_is_not_a_whole_number_is_refused(value: str) -> None:
    """`2.9` was accepted and silently cut to 2: a budget the file did not ask for."""
    error = refused(GOOD.replace("gestures_up_to_6_pages = 2", f"gestures_up_to_6_pages = {value}"))
    assert error.code == "bad_value"
    assert error.params["key"] == "air.gestures_up_to_6_pages"


@pytest.mark.parametrize("value", ["nan", "inf"], ids=["nan", "inf"])
def test_a_measure_floor_that_is_not_a_number_is_refused(value: str) -> None:
    """`nan < 0.5` is False, so a nan floor passed every range test it met."""
    error = refused(GOOD.replace("justify_floor_in = 2.4", f"justify_floor_in = {value}"))
    assert error.code == "bad_measure"
    assert error.params["field"] == "justify_floor_in"


@pytest.mark.parametrize(
    "value", ["0.0", "-4.0", "nan", "inf"], ids=["zero", "negative", "nan", "inf"]
)
def test_a_step_size_that_is_not_a_size_is_refused_with_its_code(value: str) -> None:
    error = refused(GOOD.replace("caption_px = 10.5", f"caption_px = {value}"))
    assert error.code == "bad_size"
    assert error.params["section"] == "type"
    assert error.params["step"] == "caption"
    # A finite zero or negative is shown as the number; nan and inf as text, so
    # the refusal stays a JSON body a build log can print.
    assert "px" in error.params


def test_unreadable_toml_is_a_code_not_a_traceback() -> None:
    error = refused("name = ")
    assert error.code == "unreadable"


@pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.stem)
def test_every_code_a_stance_raises_is_in_a_closed_set(path: Path) -> None:
    """A new refusal code must be declared, or a caller cannot switch on it."""
    text = path.read_text(encoding="utf-8")
    assert {"below_floor", "out_of_order"} <= (STANCE_CODES | SCALE_CODES)
    for error in (
        refused(text.replace("ink = ", "ink = x")),
        refused(text.replace("body_px = 15.0", "body_px = 1.0")),
    ):
        assert error.code in STANCE_CODES | SCALE_CODES
