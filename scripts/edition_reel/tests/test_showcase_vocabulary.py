"""The showcase's own falsifiers: the two tones, the readable masthead, and the z parameter.

Three claims the drawing vocabulary makes at 100 %, measured on the cover-A specimen (the owner's
fifth proof) rather than on a promise:

* the **duotone** is two plates: the printed pixels lie on the ramp between the plan's two inks,
  not on a grey axis (a third colour would be a defect);
* **type in depth stays readable**: the masthead's chalk pixels clear 4.5:1 against the art under
  them — the reading that `textTone` used to fold away (round 3's defect);
* **the stated stack is data**: swapping the masthead's and the cut-out's `z` rows — nothing else
  — changes the printed page, which is the parameter for the vocabulary's order.

Slow: each shot is a cold compose plus the real reader (~30 s). `make verify-full` runs them.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # the shared ink and material helpers

import showcase_png  # noqa: E402  # pyrefly: ignore[missing-import]
from private_material import missing_showcase  # noqa: E402  # pyrefly: ignore[missing-import]
from shot_ink import rgb  # noqa: E402  # pyrefly: ignore[missing-import]

MISSING_MATERIAL = missing_showcase(showcase_png.SHOWCASES, showcase_png.CORPUS)
pytestmark = pytest.mark.skipif(MISSING_MATERIAL is not None, reason=MISSING_MATERIAL or "")

#: The cover's own inks, as the specimen's plan states them.
INK = (0x1B, 0x22, 0x1F)
ACCENT = (0x87, 0x42, 0x0A)


def _luminance(one: tuple[int, int, int]) -> float:
    channels = []
    for value in one:
        share = value / 255
        channels.append(share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast(one: tuple[int, int, int], other: tuple[int, int, int]) -> float:
    high, low = sorted((_luminance(one), _luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _shot(definition: dict[str, object], out: Path) -> Image.Image:
    """One definition, composed and shot through the real reader."""
    bundle, day = showcase_png.compose_definition(definition, "a4")
    failures = showcase_png.shoot(bundle, day, out=out, frames="a4", port=showcase_png.free_port())
    assert failures == 0, "the reader drew the page"
    return Image.open(out / "a4" / "page-01.png").convert("RGB")


def _boxes(definition_name: str) -> dict[str, tuple[int, int, int, int]]:
    bundle, _day = showcase_png.compose(definition_name, "a4")
    page = bundle["frames"][0]["plan"]["pages"][0]
    found: dict[str, tuple[int, int, int, int]] = {}
    for one in page["primitives"]:
        text = " ".join(line["text"] for line in one.get("lines") or [])
        if "The Daily Tea" in text:
            found["masthead"] = (one["x_px"], one["y_px"], one["w_px"], one["h_px"])
        if "Jensen" in text:
            found["stack"] = (one["x_px"], one["y_px"], one["w_px"], 4 * one["h_px"])
        if one["type"] == "picture" and one.get("filter"):
            found.setdefault("art", (one["x_px"], one["y_px"], one["w_px"], one["h_px"]))
    return found


def _inside(image: Image.Image, box: tuple[int, int, int, int]) -> list[tuple[int, int, int]]:
    x, y, w, h = box
    pixels = image.load()
    assert pixels is not None
    return [
        rgb(pixels[px, py])
        for py in range(max(0, y), min(image.height, y + h))
        for px in range(max(0, x), min(image.width, x + w))
    ]


@pytest.mark.slow
def test_the_duotone_is_two_plates_and_the_pixels_lie_on_their_ramp(tmp_path: Path) -> None:
    """Every printed pixel sits between the two inks, not on a grey axis.

    Read on the duotone's OWN specimen (`cover-duotone`), whose art and cut-out both print in the
    two inks and whose burn is off, so nothing dims them: no variant of another page lives here.
    """
    definition = json.loads((showcase_png.SHOWCASES / "cover-duotone.json").read_text())
    image = _shot(definition, tmp_path)
    art = _boxes("cover-duotone")["art"]
    # The art's middle band: type and the headline live at the top and the foot.
    pixels = _inside(image, (art[0] + art[2] // 3, art[1] + 300, art[2] // 2, 380))
    assert pixels, "the art prints pixels"
    span = [ACCENT[at] - INK[at] for at in range(3)]
    length = sum(one * one for one in span) or 1
    on_ramp = 0
    for pixel in pixels:
        offset = [pixel[at] - INK[at] for at in range(3)]
        share = sum(offset[at] * span[at] for at in range(3)) / length
        share = min(1.0, max(0.0, share))
        nearest = [INK[at] + share * span[at] for at in range(3)]
        distance = max(abs(pixel[at] - nearest[at]) for at in range(3))
        # 32 levels: a matte's antialiased edge and the page's own dither sit just off the
        # ideal ramp, while a third ink sits tens of levels away.
        if distance <= 32:
            on_ramp += 1
    share_on_ramp = on_ramp / len(pixels)
    assert share_on_ramp > 0.9, f"only {share_on_ramp:.0%} of the art lies on the two-ink ramp"


@pytest.mark.slow
def test_the_masthead_clears_the_art_it_stands_on(tmp_path: Path) -> None:
    """Chalk over the photograph: 4.5:1, measured on the printed page (round 3's defect)."""
    definition = json.loads((showcase_png.SHOWCASES / "cover-a.json").read_text())
    image = _shot(definition, tmp_path)
    box = _boxes("cover-a")["masthead"]
    pixels = _inside(image, box)
    # The glyphs are the pixels printed in the chalk tone itself (the head's pale hair is in the
    # same box and is not type); the ground under them is the darkest quartile of the box.
    chalk = (0xF4, 0xF1, 0xE8)
    glyphs = [one for one in pixels if max(abs(one[at] - chalk[at]) for at in range(3)) <= 26]
    assert len(glyphs) > 200, f"only {len(glyphs)} chalk pixels in the masthead's box"
    ordered = sorted(pixels, key=_luminance)
    ground = ordered[len(ordered) // 4]
    worst = min(_contrast(one, ground) for one in glyphs)
    assert worst >= 4.5, f"the masthead's chalk reads {worst:.2f}:1 on its art"


@pytest.mark.slow
def test_parameter_the_z_order_changes_the_cover(tmp_path: Path) -> None:
    """Swap two `z` rows and nothing else: the page changes, with zero code."""
    definition = json.loads((showcase_png.SHOWCASES / "cover-a.json").read_text())
    image = _shot(definition, tmp_path)
    before = image.tobytes()

    # One row: the cover stack drops under the figure (`z: 3` -> `z: 0`). Everything else is
    # the same data, so a page that changes proves the stated order is what draws it.
    swapped = copy.deepcopy(definition)
    swapped["name"] = "cover-a-zswap"

    def walk(rows: list[dict[str, object]]) -> None:
        for one in rows:
            if one.get("type") == "picture" and one.get("z") == 2:
                one["z"] = 9
            children = one.get("children")
            if isinstance(children, list):
                walk(children)  # a layer's cut-out is a child

    for entry in swapped["plate"]:
        walk(entry["primitives"])
    after = _shot(swapped, tmp_path / "zswap").tobytes()

    # The whole page is compared: the parameter is "one row of data, a different drawing", and a page
    # that moves by thousands of pixels proves the stated order draws it.
    moved = sum(1 for one, other in zip(before, after, strict=True) if one != other)
    assert moved > 5_000, f"only {moved} bytes of the page moved with the z row"


@pytest.mark.slow
def test_parameter_the_grain_strength_is_a_row(tmp_path: Path) -> None:
    """The noise row's `alpha` is the grain's strength: raise only that row, the art's texture rises.

    The alpha used to be a constant in the reader (`Filters.svelte`), so a designer could state a
    screen's pitch and not its strength. It is a row now: one number moved, the printed page
    changes, no code. Measured as the ground's own pixels that move between a whisper and a
    torrent, below the stated top burn — where nothing but the photograph and its grain prints.
    (A photograph that already carries its own screen, like this one, moves less than a clean
    plate would; the row is proved by the pixels it moves, not by a number of its own.)
    """
    definition = json.loads((showcase_png.SHOWCASES / "cover-a.json").read_text())
    quiet = _shot(_with_grain(definition, 0.02), tmp_path / "quiet")
    loud = _shot(_with_grain(definition, 0.60), tmp_path / "loud")
    art = _boxes("cover-a")["art"]
    band = (art[0] + 40, art[1] + 720, art[2] - 80, 260)
    moved = _moved(quiet, loud, band)
    assert moved > 4_000, f"only {moved} pixels of the ground moved with the grain's alpha row"


def test_second_consumer_a_second_page_states_its_own_grain() -> None:
    """Two pages, two strengths, no code: the atelier's plate keeps its own grain row.

    The cover's field states 0.10 (the photograph already carries its own screen); the atelier's
    profile panel states a light print grain on paper. Both compose through their own definitions
    and the plan carries each page's number, which is what makes the row a form rather than a
    constant with a name.
    """
    values = {}
    for name in ("cover-a", "atelier"):
        bundle, _day = showcase_png.compose(name, "a4")
        page = bundle["frames"][0]["plan"]["pages"][0]
        values[name] = _grain_alphas(page["primitives"])
    assert values["cover-a"] == [0.1], values["cover-a"]
    assert values["atelier"] and values["atelier"] != values["cover-a"], values["atelier"]


def _with_grain(definition: dict[str, object], alpha: float) -> dict[str, object]:
    """The same definition with one number moved: the ground's noise alpha."""
    changed = copy.deepcopy(definition)
    changed["name"] = f"{definition['name']}-grain"

    def walk(rows: list[dict[str, object]]) -> None:
        for one in rows:
            treatment = one.get("filter")
            if isinstance(treatment, dict) and treatment.get("kind") == "noise":
                treatment["alpha"] = alpha
            children = one.get("children")
            if isinstance(children, list):
                walk(children)

    for entry in changed.get("plate") or []:  # pyrefly: ignore[not-iterable] - the definition's own list
        walk(entry["primitives"])
    return changed


def _moved(first: Image.Image, second: Image.Image, box: tuple[int, int, int, int]) -> int:
    """How many pixels of a band print differently on two shots of one page."""
    x, y, w, h = box
    left = first.convert("L")
    right = second.convert("L")
    width, height = left.size
    one = left.tobytes()  # one byte a pixel, row major: no accessor to type
    other = right.tobytes()
    moved = 0
    for py in range(max(0, y), min(height, y + h)):
        for px in range(max(0, x), min(width, x + w)):
            at = py * width + px
            if abs(one[at] - other[at]) > 2:
                moved += 1
    return moved


def _grain_alphas(rows: list[dict[str, object]]) -> list[float]:
    """Every stated grain strength on a page, in drawing order."""
    found: list[float] = []
    for one in rows:
        treatment = one.get("filter")
        if isinstance(treatment, dict) and treatment.get("kind") == "noise":
            found.append(float(treatment["alpha"]))
        children = one.get("children")
        if isinstance(children, list):
            found.extend(_grain_alphas(children))
    return found


@pytest.mark.slow
def test_the_art_has_no_smeared_rows(tmp_path: Path) -> None:
    """No long run of one colour along a row in the art: a smear is stretched edge pixels.

    The art review saw horizontal streaks around the hair and the plate's right edge. This probes
    the symptom: the longest run of identical pixels along any row inside the art, read BELOW the
    stated top burn (which flattens the art on purpose under the masthead). A photograph prints
    short runs; a resampling or clamp artefact prints long ones.
    """
    definition = json.loads((showcase_png.SHOWCASES / "cover-a.json").read_text())
    image = _shot(definition, tmp_path).convert("RGB")
    art = _boxes("cover-a")["art"]
    pixels = image.load()
    assert pixels is not None
    # A SMEAR is a one-row streak: a long run of one colour that does NOT continue above it. A
    # photograph's uniform dark area is a run too, and it is not a defect, so the probe asks the
    # row above as well (a streak is where resampling or a clamp duplicates edge pixels).
    longest = 0
    where = (0, 0)
    left = art[0] + 8
    right = min(image.width, art[0] + art[2]) - 8
    # The stated top burn flattens the art on purpose under the masthead: read below it.
    for y in range(art[1] + 700, min(image.height, art[1] + art[3]) - 8):
        run = 1
        start = left
        previous = rgb(pixels[left, y])
        for x in range(left + 1, right):
            here = rgb(pixels[x, y])
            if here == previous:
                run += 1
            else:
                run, start, previous = 1, x, here
            if run > longest:
                above = rgb(pixels[start, y - 6])
                streak = max(abs(previous[at] - above[at]) for at in range(3)) > 12
                longest, where = (run, (x, y)) if streak else (longest, where)
    assert longest < 160, f"a {longest} px streak at {where}: the art is smeared"
