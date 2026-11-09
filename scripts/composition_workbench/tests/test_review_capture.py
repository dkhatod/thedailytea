"""The capture verifier: a page capture must be provably the whole sheet.

The review camera once shipped four "full-size pages" that were cropped, blank, or
byte-identical across two candidates. These tests build small synthetic images — no
browser, no private material — and require the verifier to tell a complete sparse
page from a blank one, a cropped one, and a duplicate.
"""

from __future__ import annotations

import json
from pathlib import Path

from composition_workbench import review

WIDTH, HEIGHT = 60, 84
PAPER = (245, 242, 232)
INK = (40, 36, 31)


def _blank(width: int = WIDTH, height: int = HEIGHT) -> review.Image:
    return review.Image(width, height, 3, bytes(PAPER * (width * height)))


def _with_bands(
    image: review.Image,
    *,
    top: bool = True,
    bottom: bool = True,
    middle: bool = False,
) -> review.Image:
    """Paint ink where a real sheet prints it: a running head, a folio, a body."""
    pixels = bytearray(image.pixels)
    stride = image.width * 3

    def paint(y: int) -> None:
        for x in range(6, image.width - 6):
            start = y * stride + x * 3
            pixels[start : start + 3] = bytes(INK)

    if top:
        for y in range(4, 10):
            paint(y)
    if middle:
        for y in range(image.height // 2, image.height // 2 + 6):
            paint(y)
    if bottom:
        for y in range(image.height - 10, image.height - 4):
            paint(y)
    return review.Image(image.width, image.height, 3, bytes(pixels))


def test_a_sparse_but_complete_page_passes() -> None:
    """A page may be almost all paper; the margins are what prove it is whole."""
    image = _with_bands(_blank())
    assert review.verify_image(image, width=WIDTH, height=HEIGHT) == []


def test_a_blank_capture_fails() -> None:
    problems = review.verify_image(_blank(), width=WIDTH, height=HEIGHT)
    assert any("blank" in problem for problem in problems), problems


def test_a_capture_missing_the_foot_fails() -> None:
    """The crop that shipped lost the folio: the bottom band had no ink."""
    image = _with_bands(_blank(), bottom=False, middle=True)
    problems = review.verify_image(image, width=WIDTH, height=HEIGHT)
    assert any("folio" in problem for problem in problems), problems


def test_a_capture_missing_the_running_head_fails() -> None:
    image = _with_bands(_blank(), top=False, middle=True)
    problems = review.verify_image(image, width=WIDTH, height=HEIGHT)
    assert any("running head" in problem for problem in problems), problems


def test_a_cropped_capture_fails_on_its_size() -> None:
    image = _with_bands(review.Image(WIDTH, HEIGHT - 8, 3, bytes(PAPER * (WIDTH * (HEIGHT - 8)))))
    problems = review.verify_image(image, width=WIDTH, height=HEIGHT)
    assert any("height" in problem for problem in problems), problems


def test_png_round_trip_keeps_every_pixel() -> None:
    image = _with_bands(_blank(), middle=True)
    again = review.decode_png(review.encode_png(image))
    assert (again.width, again.height, again.channels) == (image.width, image.height, 3)
    assert again.pixels == image.pixels


def test_a_crop_is_the_box_it_names() -> None:
    image = _with_bands(_blank(40, 30), middle=True)
    cut = review.crop(image, left=10, top=5, width=20, height=10)
    assert (cut.width, cut.height) == (20, 10)
    assert cut.pixel(0, 0) == image.pixel(10, 5)


def test_a_crop_clamps_to_the_frame_instead_of_reading_past_it() -> None:
    image = _blank(10, 10)
    cut = review.crop(image, left=5, top=5, width=20, height=20)
    assert (cut.width, cut.height) == (5, 5)


def test_two_identical_captures_fail_the_batch(tmp_path: Path) -> None:
    """Two candidates once shared one blank frame: equal bytes are not a capture."""
    image = _with_bands(_blank(40, 56), middle=True)
    payload = review.encode_png(image)
    files = []
    for page in ("A1", "A2"):
        path = tmp_path / f"{page}.png"
        path.write_bytes(payload)
        files.append(path)
    manifest = tmp_path / "shots.json"
    manifest.write_text(
        json.dumps(
            {
                "shots": [
                    {
                        "page": page,
                        "file": str(path),
                        "width": 40,
                        "height": 56,
                        "scale": 1,
                    }
                    for page, path in zip(("A1", "A2"), files, strict=True)
                ]
            }
        )
    )
    report = review.cut_manifest(manifest, out_dir=tmp_path / "cut")
    assert report["ok"] is False
    assert report["batch"], report


def test_a_captured_page_that_is_not_the_claimed_size_is_refused(tmp_path: Path) -> None:
    image = _with_bands(_blank(40, 56), middle=True)
    path = tmp_path / "A1.png"
    path.write_bytes(review.encode_png(image))
    manifest = tmp_path / "shots.json"
    manifest.write_text(
        json.dumps(
            {
                "shots": [
                    {
                        "page": "A1",
                        "file": str(path),
                        "width": 40,
                        "height": 70,
                        "scale": 1,
                    }
                ]
            }
        )
    )
    report = review.cut_manifest(manifest, out_dir=tmp_path / "cut")
    assert report["ok"] is False

