"""The matte refusals, the tools defaults and the plate's own size (mutation holes).

The mutation probe (`make mutation-score MODULE=backend/app/core/matte.py`) reported that the
suite executes `choice()`, `tools()` and `matte_of()` without noticing when they break: the three
eligibility refusals were never reached *by name*, no test omitted a block so every
``block.get(...) or default`` could flip to ``and``, and no test read the stored plate's
dimensions. Each test below names the break it holds down, by the probe's own id
(``literal@136#0`` is line 136, first break on that line).

A refusal is a code the UI states to a reader, so these assert the code — ``not_eligible``,
``small_size`` — and never the prose around it. A tools file the test writes is the parameter: it
changes the row and the plate moves, with no code.

Two fakes bound what these tests prove, and both are named where they are used: the model's
forward (``_alpha``) is stubbed because the real weights are 1.4 GB and not in git, and the
decoder is stubbed for the no-pixels guard because PNG cannot state an empty image.
"""

from __future__ import annotations

import io
import json
import os
import sys
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image

from app.core import matte

#: A row's `file` is only ever asked for existence here; the forward is stubbed per test.
MODEL_BYTES = b"presence is the model, for a test that never runs it"


def _model(tmp_path: Path, name: str) -> str:
    """State the row's model file on this machine, so `available()` tells the truth."""
    (tmp_path / "models" / name).write_bytes(MODEL_BYTES)
    return name


def _row(file: str, **overrides: Any) -> dict[str, Any]:
    """One complete row: a test overrides only the number it is about."""
    row: dict[str, Any] = {
        "kind": "photo",
        "model": "photo-light",
        "file": file,
        "md5": "0" * 32,
        "bytes": 1,
        "licence": "test-only",
        "url": "https://example.test/model.onnx",
        "input_px": 32,
        "mean": [0.0, 0.0, 0.0],
        "std": [1.0, 1.0, 1.0],
        "sigmoid": False,
        "min_px": 100,
        "peak_mb": 2600,
    }
    row.update(overrides)
    return row


def _bare_row() -> dict[str, Any]:
    """A row that states only what the tools file must state: every other key is a default."""
    return {
        "kind": "photo",
        "model": "bare",
        "file": "bare.onnx",
        "md5": "0" * 32,
        "bytes": 1,
        "licence": "test-only",
        "url": "https://example.test/bare.onnx",
        "input_px": 32,
        "mean": [0.0, 0.0, 0.0],
        "std": [1.0, 1.0, 1.0],
        "sigmoid": False,
    }


@pytest.fixture()
def tools_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., Path]]:
    """Point `matte.TOOLS` at a tools file this test states, and forget the cached read."""
    models = tmp_path / "models"
    models.mkdir()
    monkeypatch.setenv("MATTE_MODEL_DIR", str(models))
    written: list[Path] = []

    def write(rows: list[dict[str, Any]], **block: Any) -> Path:
        payload = {
            "matte": {
                "hold_tolerance_px": 5.0,
                "min_coverage": 0.01,
                "plate_max_px": 2400,
                **block,
                "rows": rows,
            }
        }
        path = tmp_path / f"tools-{len(written)}.json"
        path.write_text(json.dumps(payload))
        written.append(path)
        monkeypatch.setattr(matte, "TOOLS", path)
        matte.tools.cache_clear()
        return path

    yield write
    matte.tools.cache_clear()


# --- the three refusals: each a code the page states ------------------------------------------


def test_a_kind_no_row_serves_states_not_eligible(
    tools_file: Callable[..., Path], tmp_path: Path
) -> None:
    """`early-return@206#0`: a material no row names is `not_eligible`, not a crash in `min()`."""
    tools_file([_row(_model(tmp_path, "anime.onnx"), kind="anime", model="anime")])
    assert matte.choice(url=None, picture_kind=None, width=2040) == (None, "not_eligible")


def test_a_body_picture_states_not_eligible_while_rows_serve_leads(
    tools_file: Callable[..., Path], tmp_path: Path
) -> None:
    """`early-return@208#0`: with `lead_only`, a non-lead picture is refused by that name."""
    photo = _row(_model(tmp_path, "photo.onnx"))
    tools_file([photo], lead_only=True)
    assert matte.choice(url=None, picture_kind=None, width=2040, lead=False) == (
        None,
        "not_eligible",
    )
    # The same picture, with the parameter off, earns the row: it was `lead_only` that refused it.
    tools_file([photo], lead_only=False)
    row, why = matte.choice(url=None, picture_kind=None, width=2040, lead=False)
    assert (row, why) == (matte.tools().rows[0], None)


def test_a_picture_below_the_minimum_states_small_size(
    tools_file: Callable[..., Path], tmp_path: Path
) -> None:
    """`early-return@210#0`: under every row's `min_px`, the code is `small_size`."""
    tools_file([_row(_model(tmp_path, "photo.onnx"))])  # min_px 100
    assert matte.choice(url=None, picture_kind=None, width=99) == (None, "small_size")


def test_a_picture_exactly_at_the_minimum_is_eligible(
    tools_file: Callable[..., Path], tmp_path: Path
) -> None:
    """`cmp@209#0`: the boundary is `<`, so a picture at the minimum still earns its row."""
    tools_file([_row(_model(tmp_path, "photo.onnx"))])  # min_px 100
    row, why = matte.choice(url=None, picture_kind=None, width=100)
    assert (row, why) == (matte.tools().rows[0], None)


def test_the_minimum_is_the_most_permissive_row_not_the_strictest(
    tools_file: Callable[..., Path], tmp_path: Path
) -> None:
    """`minmax@209#0`: `min(row.min_px)` — `max` refuses a picture a heavier row could cut."""
    light = _row(_model(tmp_path, "light.onnx"), model="photo-light", min_px=100)
    heavy = _row(_model(tmp_path, "heavy.onnx"), model="photo-heavy", min_px=400, peak_mb=12000)
    tools_file([light, heavy])
    row, why = matte.choice(url=None, picture_kind=None, width=200)
    assert row is not None  # matte.choice refuses with (None, reason); a row here is the claim
    assert (row.model, why) == ("photo-light", None)


def test_a_row_exactly_at_the_machines_ceiling_is_a_row_it_can_spare(
    tools_file: Callable[..., Path], tmp_path: Path
) -> None:
    """`cmp@212#0`: the ceiling is `>`, so a row that costs exactly the budget still runs."""
    tools_file([_row(_model(tmp_path, "photo.onnx"), peak_mb=2600)])
    row, why = matte.choice(url=None, picture_kind=None, width=2040, peak_mb=2600)
    assert row is not None, why
    assert (row.model, why) == ("photo-light", None)


# --- the defaults a tools file may leave out --------------------------------------------------


def test_a_tools_file_without_the_optional_blocks_states_the_defaults(
    tools_file: Callable[..., Path],
) -> None:
    """`bool@127#0`..`literal@159#0`: every optional key's default, so `or` cannot become `and`."""
    tools_file([_bare_row()])  # no refine, no night, no lead_only, no default_kind, no parameters
    stated = matte.tools()
    assert (stated.refine, stated.refine_radius, stated.refine_eps) == ("none", 2, 0.01)
    assert (stated.peak_mb, stated.max_seconds) == (12000, 240)
    assert (stated.lead_only, stated.default_kind) == (True, "photo")
    row = stated.rows[0]
    assert (row.cut, row.hosts, row.picture_kinds) == ("general", (), ())
    assert (row.min_px, row.lead_px, row.peak_mb, row.max_per_run) == (1, 640, 12000, 4)


def test_a_tools_file_that_states_the_blocks_is_read_verbatim(
    tools_file: Callable[..., Path],
) -> None:
    """`bool@128#0`..`bool@159#0`: a stated value wins; the default is never used instead."""
    tools_file(
        [
            _row(
                "m.onnx",
                cut="portrait",
                hosts=["example.com"],
                picture_kinds=["sleeve"],
                min_px=250,
                lead_px=300,
                peak_mb=900,
                max_per_run=2,
            )
        ],
        refine={"method": "guided", "radius": 5, "eps": 0.05},
        night={"peak_mb": 8000, "max_seconds": 90},
        lead_only=False,
        default_kind="anime",
    )
    stated = matte.tools()
    assert (stated.refine, stated.refine_radius, stated.refine_eps) == ("guided", 5, 0.05)
    assert (stated.peak_mb, stated.max_seconds) == (8000, 90)
    assert (stated.lead_only, stated.default_kind) == (False, "anime")
    row = stated.rows[0]
    assert (row.cut, row.hosts, row.picture_kinds) == ("portrait", ("example.com",), ("sleeve",))
    assert (row.min_px, row.lead_px, row.peak_mb, row.max_per_run) == (250, 300, 900, 2)


# --- the plate: the size it is stored at, and who may measure it ------------------------------


def _png(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (24, 96, 200)).save(buffer, format="PNG")
    return buffer.getvalue()


def _silhouette(width: int, height: int) -> np.ndarray:
    """The model's answer, at the size it was asked for: a figure with a 1 px soft band."""
    alpha = np.zeros((height, width), np.float32)
    alpha[:, width // 2 :] = 1.0
    alpha[:, width // 2] = 0.5
    return alpha


@pytest.fixture()
def forward_stubbed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bound: the forward is stubbed, so the test is about the size the plate is stored at."""
    monkeypatch.setattr(
        matte,
        "_alpha",
        lambda row, picture, size, chosen: _silhouette(size[0], size[1]),
    )


def test_the_plate_is_scaled_down_to_the_plate_ceiling(
    tools_file: Callable[..., Path], tmp_path: Path, forward_stubbed: None
) -> None:
    """`minmax@325#0`, `minmax@326#0`: `plate_w = min(width, cap)`, and the height keeps ratio."""
    tools_file([_row(_model(tmp_path, "photo.onnx"))], plate_max_px=100)
    cut = matte.measure_plate(matte.tools().rows[0], _png(400, 200))
    assert cut is not None
    assert (cut.px_w, cut.px_h) == (100, 50)


def test_a_picture_smaller_than_the_ceiling_keeps_its_own_width(
    tools_file: Callable[..., Path], tmp_path: Path, forward_stubbed: None
) -> None:
    """`minmax@325#0` the other way: below the ceiling the plate is the picture, not the cap."""
    tools_file([_row(_model(tmp_path, "photo.onnx"))], plate_max_px=100)
    cut = matte.measure_plate(matte.tools().rows[0], _png(50, 40))
    assert cut is not None
    assert (cut.px_w, cut.px_h) == (50, 40)


def test_a_plate_is_never_thinner_than_one_pixel(
    tools_file: Callable[..., Path], tmp_path: Path, forward_stubbed: None
) -> None:
    """`literal@326#0`: `max(1, round(...))` — a 400x1 picture prints, it does not round to 0."""
    tools_file([_row(_model(tmp_path, "photo.onnx"))], plate_max_px=100)
    cut = matte.measure_plate(matte.tools().rows[0], _png(400, 1))
    assert cut is not None
    assert (cut.px_w, cut.px_h) == (100, 1)


def test_a_row_whose_model_is_missing_is_never_run(
    tools_file: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`early-return@316#0`: an absent model is a refusal, not a forward on a missing file."""
    tools_file([_row("not-on-this-machine.onnx")])
    monkeypatch.setattr(matte, "_alpha", lambda *args: pytest.fail("the pass must not run"))
    assert matte.measure_plate(matte.tools().rows[0], _png(20, 20)) is None


class _NoPixels:
    """A decoded picture that states no size: PNG cannot, but a decoder could."""

    def __init__(self, width: int, height: int) -> None:
        self.size = (width, height)

    def convert(self, mode: str) -> _NoPixels:
        return self

    def __enter__(self) -> _NoPixels:
        return self

    def __exit__(self, *reason: object) -> bool:
        return False


@pytest.mark.parametrize(("width", "height"), [(0, 40), (40, 0)])
def test_a_picture_with_no_pixels_is_refused_not_divided_by(
    tools_file: Callable[..., Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    width: int,
    height: int,
) -> None:
    """`cmp@323#0`, `cmp@323#1`, `early-return@324#0`: zero pixels stop here, not at line 326."""
    tools_file([_row(_model(tmp_path, "photo.onnx"))])
    monkeypatch.setattr(Image, "open", lambda *args, **kwargs: _NoPixels(width, height))
    monkeypatch.setattr(matte, "_alpha", lambda *args: pytest.fail("the pass must not run"))
    assert matte.measure_plate(matte.tools().rows[0], b"the decoder's own bytes") is None


def test_a_session_takes_at_most_eight_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    """`minmax@283#0`, `minmax@283#1`: the bound is `max(1, min(8, cpus))`, not the machine.

    The runtime is faked here (a stub in `sys.modules`), so this proves the bound we state to
    onnxruntime, not that onnxruntime honours it.
    """
    seen: dict[str, Any] = {}

    class Options:
        intra_op_num_threads: int | None = None
        enable_cpu_mem_arena = True

    class Session:
        def __init__(self, path: str, sess_options: object, providers: list[str]) -> None:
            seen["threads"] = getattr(sess_options, "intra_op_num_threads", None)
            seen["arena"] = getattr(sess_options, "enable_cpu_mem_arena", None)

    runtime = types.SimpleNamespace(SessionOptions=Options, InferenceSession=Session)
    monkeypatch.setitem(sys.modules, "onnxruntime", runtime)
    matte.release()
    try:
        matte._session("a-model.onnx")
    finally:
        matte.release()
    assert seen["threads"] == max(1, min(8, os.cpu_count() or 1))
    assert seen["arena"] is False, "one matte's arena must not stack behind the next"
