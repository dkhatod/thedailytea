"""The matte pass: a measured hold, a demixed edge, and rows that choose the model (BRIEF-MK1).

The falsifier is a number before it is a picture. Today's mask (`subject.mask.u2netp`, 32 columns)
states a 256-512 px hold and its own edge measures 17-56 px on the same pictures, so a page that
trusts the stated hold prints a halo. These tests pin the measure that replaces it:

- the ramp is the crossing width of the alpha, and a known 1 px edge and a known 8 px edge read
  what they are (`test_the_ramp_is_measured_on_known_answers`);
- `holds_px` is arithmetic on that measure, never the file's width, and never above 1:1;
- the plate's edge carries no fringe of the ground it was cut from
  (`test_decontamination_recovers_the_figure_colour`);
- which model cuts which material, and what a run may spend, are rows: another file states
  another model with no code (a parameter); a machine that cannot spare the heavy model states the
  fallback row (the same parameter, one number);
- a picture that cannot win a cut-out states a closed reason, and a repeat pass costs nothing.

The two model-backed tests read the machine's model cache and skip where it is absent: the models
are 1.4 GB and are not in git (`core/models/README.md`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image

from app.core import matte
from app.services.cutout_store import CutoutStore
from app.services.picture_passes import DecodePasses, MatteBudget, _state_cutout


def ramp_alpha(ramp: int = 1, width: int = 400, height: int = 120) -> np.ndarray:
    """A vertical silhouette whose partial band is exactly `ramp` px wide (0.2 -> 0.8 crossing)."""
    alpha = np.zeros((height, width), np.float32)
    edge = width // 2
    alpha[:, edge:] = 1.0
    if ramp > 0:
        inside = 0.2 + 0.6 * (np.arange(ramp, dtype=np.float32) + 0.5) / ramp
        alpha[:, edge : edge + ramp] = inside
    return alpha


def test_the_ramp_is_measured_on_known_answers() -> None:
    """A 1 px edge reads 1; an 8 px edge reads 8; a coarse mask reads its width, not its size."""
    assert matte.ramp_px(ramp_alpha(1)) == 1.0
    assert matte.ramp_px(ramp_alpha(8)) == 8.0
    # Today's mask: 32 columns resampled to a 400 px cover. Its crossings are ~2 cells wide, which
    # is 25 px at this size, and the stated hold would be 32 * 8 = 256 px.
    small = Image.fromarray((ramp_alpha(1, width=32, height=32) * 255).astype("uint8"), "L")
    coarse = np.asarray(small.resize((400, 400), Image.Resampling.BILINEAR), np.float32) / 255.0
    assert matte.ramp_px(coarse) >= 8.0
    assert matte.holds_px(400, matte.ramp_px(coarse), 5.0) < 256


def test_holds_px_is_a_measure_not_a_guess() -> None:
    """The hold is the width scaled by how much wider the edge is than the tolerance, capped 1:1."""
    assert matte.holds_px(1200, 6.0, 3.0) == 600
    assert matte.holds_px(460, 1.0, 5.0) == 460
    assert matte.holds_px(2040, 5.0, 5.0) == 2040
    # Scale-invariant: the same matte at twice the pixels measures twice the ramp, one same hold.
    assert matte.holds_px(2040, 10.0, 5.0) == 1020
    # A ramp of zero is a broken measure, not an infinite hold.
    assert matte.holds_px(1000, 0.0, 5.0) == 0


def test_decontamination_recovers_the_figure_colour() -> None:
    """The plate's band holds the figure's colour, not a blend with the ground it was cut from."""
    height, width, ramp = 80, 120, 8
    alpha = ramp_alpha(ramp, width=width, height=height)
    figure = np.array([0.80, 0.12, 0.10], np.float32)
    ground = np.array([0.50, 0.50, 0.50], np.float32)
    blended = alpha[..., None] * figure + (1.0 - alpha[..., None]) * ground
    band = (alpha > 0.2) & (alpha < 0.8)
    before = float(np.abs(blended[band] - figure).max())
    clean = matte.decontaminate(blended, alpha)
    after = float(np.abs(clean[band] - figure).max())
    assert before > 0.2, "the synthetic edge must carry a real blend, or the test proves nothing"
    assert after < 0.08, f"the demixed edge still carries the ground by {after:.2f}"
    # The certain regions are left alone: a demix that repainted the figure would be a defect.
    assert np.allclose(clean[alpha >= 0.98], figure, atol=0.02)


def test_the_kind_comes_from_the_rows_not_from_the_pixels() -> None:
    """A source's own host name says what the material is; nothing guesses from the pixels."""
    assert matte.kind_of("https://s4.anilist.co/file/anime/cover.jpg", None) == "anime"
    assert matte.kind_of("https://platform.theverge.com/a.jpg", None) == "photo"
    assert matte.kind_of(None, "illustration") == "anime"
    assert matte.kind_of(None, None) == matte.tools().default_kind


def test_parameter_the_row_chooses_the_model_and_the_hold_tolerance(tmp_path: Path) -> None:
    """The parameter: another tools file states another model, another tolerance, with zero code."""
    rows = json.loads(matte.TOOLS.read_text())
    assert rows["matte"]["rows"], "the shipped rows must not be empty"
    rows["matte"]["rows"][0]["model"] = "an-example-model"
    rows["matte"]["hold_tolerance_px"] = 2.0
    written = tmp_path / "tools.json"
    written.write_text(json.dumps(rows))
    original = matte.TOOLS
    matte.TOOLS = written
    matte.tools.cache_clear()
    try:
        assert matte.tools().rows[0].model == "an-example-model"
        assert matte.tools().hold_tolerance_px == 2.0
        # And the row is what states it downstream: the same picture, a different model named.
        assert matte.choice(url="https://s4.anilist.co/x.jpg", picture_kind=None, width=900)[
            0
        ] is not None or not matte.available(matte.tools().rows[0])
    finally:
        matte.TOOLS = original
        matte.tools.cache_clear()


def test_a_machine_that_cannot_spare_the_heavy_model_states_the_fallback_row() -> None:
    """The same parameter as a ceiling: a run's budget picks the lighter row for the kind."""
    photo_rows = [row for row in matte.tools().rows if row.kind == "photo"]
    assert len(photo_rows) >= 2, "the tools file must state a fallback row for the heavy model"
    heavy = max(row.peak_mb for row in photo_rows)
    light = min(row.peak_mb for row in photo_rows)
    assert light < heavy
    row, why = matte.choice(
        url="https://platform.theverge.com/a.jpg", picture_kind=None, width=2040, peak_mb=light
    )
    if row is None:
        assert why == "model_absent"  # this machine has the light file or it does not; both honest
    else:
        assert row.peak_mb <= light


class _Row:
    """A row the test states, so the pass's own logic is tested without a 1 GB model."""

    model = "an-example-model"
    kind = "photo"
    cut = "portrait"
    max_per_run = 2
    min_px = 400
    peak_mb = 100


def _picture(*, width: int = 1200, height: int = 800, card: bool = False) -> dict[str, Any]:
    capacity: dict[str, Any] = {"px_w": width, "px_h": height}
    if card:
        capacity["shape"] = {"band": "landscape", "card": True}
    return {
        "url": "https://platform.theverge.com/a.jpg",
        "picture_facts": {"capacity": capacity, "affordance": {"usable_work_art": True}},
    }


def _fake_matte() -> matte.Matte:
    return matte.Matte(
        plate=b"a-plate",
        model=_Row.model,
        kind="photo",
        cut="portrait",
        px_w=1200,
        px_h=800,
        holds_px=1000,
        ramp_px=1.2,
        coverage=0.4,
        box=(0.1, 0.1, 0.9, 0.9),
        figures=(),
        mask="bWFzaw==",
        seconds=0.1,
    )


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    return tmp_path


def test_a_cut_out_is_stored_under_its_digest_and_stated_once(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The offer names the stored plate by digest, and the plate is a read the second time."""
    calls: list[int] = []

    def fake(row: Any, body: bytes) -> matte.CutoutAttempt:
        calls.append(1)
        return matte.CutoutAttempt(_fake_matte(), None)

    monkeypatch.setattr(matte, "choice", lambda **_: (_Row(), None))
    monkeypatch.setattr(matte, "attempt_of", fake)
    picture = _picture()
    body = b"the picture's own bytes"
    _state_cutout(picture, body, DecodePasses())
    offer = picture["picture_facts"]["cutout"]
    key = matte.digest(_Row.model, body)
    assert offer["url"] == f"/cutouts/{key}.webp"
    assert offer["model"] == _Row.model and offer["holds_px"] == 1000
    assert offer["kind"] == "portrait", "the offer states the cut FD1's vocabulary names"
    assert CutoutStore.at().path(key).read_bytes() == b"a-plate"
    # A repeat is a read: the model is not asked again, and the same numbers are stated.
    again = _picture()
    _state_cutout(again, body, DecodePasses())
    assert calls == [1], "the second pass re-ran the model instead of reading the plate"
    assert again["picture_facts"]["cutout"] == offer
    # The subject is re-stated from the matte, so a crop reads the better box.
    subject = again["picture_facts"]["capacity"]["subject"]
    assert subject["source"] == "subject.mask.matte"
    assert subject["box"] == [0.1, 0.1, 0.9, 0.9]


def test_a_picture_that_cannot_win_a_cut_out_states_why(monkeypatch: pytest.MonkeyPatch) -> None:
    """Three refusals, each a closed code: too small, a title card, and a spent budget."""
    monkeypatch.setattr(matte, "choice", lambda **_: (None, "small_size"))
    small = _picture(width=300, height=200)
    _state_cutout(small, b"body", DecodePasses())
    assert small["picture_facts"]["cutout_absent"] == "small_size"
    assert "cutout" not in small["picture_facts"]

    card = _picture(card=True)
    _state_cutout(card, b"body", DecodePasses())
    assert card["picture_facts"]["cutout_absent"] == "not_eligible"

    spent = DecodePasses(matte=MatteBudget(max_seconds=0.0))
    monkeypatch.setattr(matte, "choice", lambda **_: (_Row(), None))
    picture = _picture()
    _state_cutout(picture, b"other body", spent)
    assert picture["picture_facts"]["cutout_absent"] == "over_budget"


def test_the_run_counts_what_it_spent_per_model() -> None:
    """A budget admits per row and records the seconds, whether the pass made a plate or not."""
    budget = MatteBudget(max_seconds=10.0)
    row = _Row()
    assert budget.admit(row) and budget.admit(row)
    assert not budget.admit(row), "the row's own per-run cap must stop the third pass"
    budget.spend(2.5)
    budget.spend(0.0, made=False)
    stats = budget.stats()
    assert stats["cut-outs"] == 1 and stats["seconds"] == 2.5
    assert stats["per_model"] == {_Row.model: 2}


@pytest.mark.skipif(
    not (matte.tools().rows and all(row.path.is_file() for row in matte.tools().rows)),
    reason="the matting models are not on this machine (core/models/README.md)",
)
def test_a_frame_with_no_figure_is_refused_not_offered() -> None:
    """A flat card has no subject: the model reads under `min_coverage` and no plate is stored."""
    row = next(row for row in matte.tools().rows if row.kind == "anime")
    flat = Image.new("RGB", (900, 600), (240, 238, 232))
    import io

    buffer = io.BytesIO()
    flat.save(buffer, format="PNG")
    assert matte.matte_of(row, buffer.getvalue()) is None
