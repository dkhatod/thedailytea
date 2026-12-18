"""Pixel measurements shared by the edition-reel shot tests: ink, ground and a run count."""

from __future__ import annotations

from PIL import Image

#: A pixel is ink when a channel is this far from the page's own ground.
INK_DISTANCE = 40


def rgb(colour: object) -> tuple[int, int, int]:
    """One pixel as three channels: an RGB image gives a tuple, a grey one a bare value."""
    if isinstance(colour, tuple):
        return (int(colour[0]), int(colour[1]), int(colour[2]))
    level = int(colour) if isinstance(colour, (int, float)) else 0
    return (level, level, level)


def page_ground(image: Image.Image) -> tuple[int, int, int]:
    """The page's own colour: its most common pixel, which a page of ink cannot outvote."""
    colours = image.convert("RGB").getcolors(maxcolors=1 << 24) or []
    return rgb(max(colours)[1])


def ink_inside(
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
                pixel = rgb(pixels[px, py])
                if max(abs(pixel[at] - ground[at]) for at in range(3)) >= INK_DISTANCE:
                    found += 1
    return found
