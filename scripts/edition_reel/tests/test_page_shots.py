"""The shot is paint-ready: a page taken right after a cold compose draws its own words.

NR1g reproduced, three times, a fresh-compose page shot with **every word missing** (only rules
and marks drew), and 2 of 65 pages of the FD1 baseline differed by a CSS background that had not
decoded. `page.mjs`'s `settle` now waits for `document.fonts.ready`, every `<img>`, every
background url and two animation frames. This file is that fix's falsifier, run on a real night
through the real reader:

    uv run pytest scripts/edition_reel/tests/test_page_shots.py -q -m slow

It is marked `slow` (a cold compose plus a browser, about 40 s) and runs in `make verify-full`.
The measurement is calibrated on a known answer both ways: the same counter reads **zero** on the
same page with its text boxes erased (a page that *did* lose its words) and reads a printed
number of ink pixels on the shot the reader produced.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"
#: A real night and a page that prints words and no pictures: its ink can only be type.
DAY = "2026-11-28"
PAGE = 2
#: The night whose colophon page is the largest record (the section-selected falsifier's day).
SECTION_DAY = "2026-12-01"
#: A pixel is ink when a channel is this far from the page's own ground.
INK_DISTANCE = 40
#: A page of this size prints thousands of ink pixels; a lost-text shot prints none.
FLOOR = 200


def _shot(tmp_path: Path) -> tuple[Path, dict[str, object]]:
    """One page through the real reader, composed from scratch (`--no-cache`)."""
    out = tmp_path / "shot"
    done = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "page_png.py"),
            "--day",
            DAY,
            "--pages",
            str(PAGE),
            "--frames",
            "a4",
            "--no-cache",
            "--allow-missing-pictures",
            "--out",
            str(out),
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
        timeout=420,
    )
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    plan = json.loads((out / "plan.json").read_text())
    return out / "a4" / f"page-{PAGE:02d}.png", plan


def _page_of(plan: dict[str, object], page_n: int = PAGE) -> dict[str, object]:
    frames = plan["frames"]
    a4 = next(one for one in frames if one["frame"]["frame_id"] == "a4")  # type: ignore[union-attr]
    return next(page for page in a4["plan"]["pages"] if page["n"] == page_n)


def _shot_page(tmp_path: Path, selection: list[str]) -> tuple[Path, dict[str, object], int] | None:
    """One page chosen by name or by section; None when the night prints none."""
    out = tmp_path / "shot"
    subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "page_png.py"),
            "--day",
            SECTION_DAY,
            *selection,
            "--frames",
            "a4",
            "--no-cache",
            "--allow-missing-pictures",
            "--out",
            str(out),
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )
    shots = sorted((out / "a4").glob("page-*.png"))
    if not shots:
        return None
    plan = json.loads((out / "plan.json").read_text())
    return shots[0], plan, int(shots[0].stem.split("-")[1])


def _rgb(colour: object) -> tuple[int, int, int]:
    """One pixel as three channels: an RGB image gives a tuple, a grey one a bare value."""
    if isinstance(colour, tuple):
        return (int(colour[0]), int(colour[1]), int(colour[2]))
    level = int(colour) if isinstance(colour, (int, float)) else 0
    return (level, level, level)


def _ground(image: Image.Image) -> tuple[int, int, int]:
    """The page's own colour: its most common pixel, which a page of ink cannot outvote."""
    colours = image.convert("RGB").getcolors(maxcolors=1 << 24) or []
    return _rgb(max(colours)[1])


def _ink_inside(
    image: Image.Image, boxes: list[tuple[int, int, int, int]], ground: tuple[int, int, int]
) -> int:
    """How many pixels inside these boxes differ from the page's ground: the printed ink."""
    picture = image.convert("RGB")
    pixels = picture.load()
    assert pixels is not None, "a loaded Pillow image exposes its pixels"
    found = 0
    for x, y, w, h in boxes:
        for py in range(max(0, y), min(picture.height, y + h)):
            for px in range(max(0, x), min(picture.width, x + w)):
                pixel = _rgb(pixels[px, py])
                if max(abs(pixel[at] - ground[at]) for at in range(3)) >= INK_DISTANCE:
                    found += 1
    return found


def _text_boxes(page: dict[str, object]) -> list[tuple[int, int, int, int]]:
    return [
        (one["x_px"], one["y_px"], one["w_px"], one["h_px"])
        for one in page["primitives"]  # type: ignore[union-attr]
        if one["type"] == "text" and one["lines"]
    ]


def _rule_boxes(page: dict[str, object]) -> list[tuple[int, int, int, int]]:
    """The page's rules: the ink that is not type, drawn by the same reader."""
    return [
        (one["x_px"], one["y_px"], one["w_px"], one["h_px"])
        for one in page["primitives"]  # type: ignore[union-attr]
        if one["type"] in ("rule", "line")
    ]


@pytest.mark.slow
def test_a_page_selected_by_section_draws_its_words(tmp_path: Path) -> None:
    """`--sections colophon` must draw the same page as `--pages 25` (NX3's defect, 2 Dec).

    A section-selected shot reached the page through the same `--pages` argument, so a page that
    lost its type only when a section named it points at the document, not at the wait: the shot
    is taken from a plan whose page numbers the section filter resolved. This falsifier shoots
    the colophon by section and by number and compares the two PNGs' ink.
    """
    section = _shot_page(tmp_path / "section", ["--sections", "colophon"])
    assert section is not None, "the night prints a colophon page"
    png, plan, page_n = section
    image = Image.open(png).convert("RGB")
    ground = _ground(image)
    boxes = _text_boxes(_page_of(plan, page_n))
    assert boxes, "the colophon page prints type"
    assert _ink_inside(image, boxes, ground) >= FLOOR, (
        f"the section-selected colophon page ({page_n}) lost its words"
    )
    direct = _shot_page(tmp_path / "direct", ["--pages", str(page_n)])
    assert direct is not None
    other = Image.open(direct[0]).convert("RGB")
    assert other.tobytes() == image.tobytes(), "section and number draw one page"


@pytest.mark.slow
def test_a_cold_compose_shoots_a_page_that_draws_its_words(tmp_path: Path) -> None:
    """Red on a page that lost its words, green on the reader's own shot."""
    png, plan = _shot(tmp_path)
    page = _page_of(plan)
    boxes = _text_boxes(page)
    assert boxes, "the page states text primitives to measure"
    image = Image.open(png).convert("RGB")
    ground = _ground(image)
    printed = _ink_inside(image, boxes, ground)
    assert printed >= FLOOR, (
        f"only {printed} ink pixels inside the type boxes: the words are missing"
    )
    # The known-answer red: the same page with its type boxes erased reads zero, so the counter
    # is measuring the words and not a rule, a tint or an antialiased edge.
    erased = image.copy()
    for x, y, w, h in boxes:
        erased.paste(ground, (x, y, x + w, y + h))
    assert _ink_inside(erased, boxes, ground) == 0, "an erased page must read zero"
    # A page is not blank: its rules are drawn by the same reader, so a measured zero in the
    # type boxes means the words are missing, not that the screenshot is empty.
    assert _ink_inside(image, _rule_boxes(page), ground) > 0, "the page's rules are drawn"
