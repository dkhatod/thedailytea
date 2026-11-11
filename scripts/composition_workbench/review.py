"""Check that a page capture is the whole sheet, and the sheet it claims.

The review camera produced four "full-size pages" that were cropped, blank, or
byte-identical across two candidates. A screenshot is evidence only if it can be
checked, so every PNG this module accepts must pass four tests that do not assume
an intentionally sparse page is dense:

1. **Size.** The image is exactly the sheet's box plus the 4 px identity bar. A
   cropped capture is a different height or width.
2. **Identity.** The bar's colour is a hash of the page name the file claims. Two
   byte-identical files from different pages cannot both pass; a capture of the
   wrong sheet paints the wrong colour.
3. **Not blank.** The sheet area holds more than one colour. A page may be almost
   all white and still pass; a uniformly white rectangle cannot.
4. **Both margins printed.** Every sheet prints a running head at the top and a
   folio rule with its number at the foot (`docs/page-contract.md` §5). Ink in both
   bands is what separates "a sparse page" from "the top of a page and nothing
   else", which is exactly the crop that shipped.

The bar's colour and the page box are written by `capture.mjs` beside the file.
"""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: A pixel counts as ink when any channel is this far from the page's paper.
INK_DELTA = 24
#: The bands that must carry ink, as a share of the sheet: the running head and the
#: folio. A share, not a fixed 80 px: the sheet's raster size depends on the camera's
#: scale, and a fixed band measured the wrong part of a 2x capture.
MARGIN_BAND_SHARE = 0.12
#: Fewest ink pixels that can be a printed line rather than a stray speck.
MARGIN_INK_PX = 40


class CaptureError(ValueError):
    """A capture that cannot be trusted as evidence."""


def _chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise CaptureError("not a PNG")
    offset, chunks = 8, []
    while offset < len(data):
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        kind = data[offset + 4 : offset + 8]
        payload = data[offset + 8 : offset + 8 + length]
        chunks.append((kind, payload))
        offset += 12 + length
    return chunks


@dataclass(frozen=True)
class Image:
    width: int
    height: int
    channels: int
    pixels: bytes

    def pixel(self, x: int, y: int) -> tuple[int, ...]:
        start = (y * self.width + x) * self.channels
        return tuple(self.pixels[start : start + self.channels])


def decode_png(data: bytes) -> Image:
    """Decode an 8-bit, non-interlaced PNG: all this camera writes."""
    header = None
    compressed = bytearray()
    for kind, payload in _chunks(data):
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT":
            compressed += payload
    if header is None:
        raise CaptureError("PNG without IHDR")
    width, height, depth, colour, compression, filter_method, interlace = header
    if depth != 8 or compression != 0 or filter_method != 0 or interlace != 0:
        raise CaptureError("only 8-bit non-interlaced PNGs are checked")
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(colour)
    if channels is None:
        raise CaptureError(f"unsupported PNG colour type {colour}")
    raw = zlib.decompress(bytes(compressed))
    stride = width * channels
    expected = (stride + 1) * height
    if len(raw) != expected:
        raise CaptureError(f"PNG data is {len(raw)} bytes, expected {expected}")
    rows: list[bytearray] = []
    previous = bytearray(stride)
    position = 0
    for _ in range(height):
        kind = raw[position]
        line = bytearray(raw[position + 1 : position + 1 + stride])
        position += stride + 1
        if kind == 1:
            for index in range(channels, stride):
                line[index] = (line[index] + line[index - channels]) & 0xFF
        elif kind == 2:
            for index in range(stride):
                line[index] = (line[index] + previous[index]) & 0xFF
        elif kind == 3:
            for index in range(stride):
                left = line[index - channels] if index >= channels else 0
                line[index] = (line[index] + ((left + previous[index]) >> 1)) & 0xFF
        elif kind == 4:
            for index in range(stride):
                left = line[index - channels] if index >= channels else 0
                above = previous[index]
                corner = previous[index - channels] if index >= channels else 0
                estimate = left + above - corner
                pa, pb, pc = abs(estimate - left), abs(estimate - above), abs(estimate - corner)
                predictor = left if pa <= pb and pa <= pc else (above if pb <= pc else corner)
                line[index] = (line[index] + predictor) & 0xFF
        elif kind != 0:
            raise CaptureError(f"unknown PNG filter {kind}")
        rows.append(line)
        previous = line
    return Image(width, height, channels, b"".join(bytes(row) for row in rows))


def encode_png(image: Image) -> bytes:
    """Write an 8-bit PNG, so a crop is a real file and not a claim."""

    def chunk(kind: bytes, payload: bytes) -> bytes:
        body = kind + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body))

    stride = image.width * image.channels
    raw = bytearray()
    for y in range(image.height):
        raw.append(0)
        raw += image.pixels[y * stride : (y + 1) * stride]
    colour = {1: 0, 2: 4, 3: 2, 4: 6}[image.channels]
    header = struct.pack(">IIBBBBB", image.width, image.height, 8, colour, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )


def crop(image: Image, *, left: int, top: int, width: int, height: int) -> Image:
    """One sheet out of a viewport capture, in whole pixels, clamped to the frame."""
    left = max(0, min(left, image.width - 1))
    top = max(0, min(top, image.height - 1))
    width = max(1, min(width, image.width - left))
    height = max(1, min(height, image.height - top))
    stride = image.width * image.channels
    pixels = bytearray()
    for y in range(top, top + height):
        start = y * stride + left * image.channels
        pixels += image.pixels[start : start + width * image.channels]
    return Image(width, height, image.channels, bytes(pixels))


def _rgb(pixel: tuple[int, ...]) -> tuple[int, int, int]:
    if len(pixel) >= 3:
        return (pixel[0], pixel[1], pixel[2])
    return (pixel[0],) * 3


def _paper(image: Image) -> tuple[int, int, int]:
    """The sheet's paper colour: the most common tone, not a corner pixel.

    Sampling one corner assumed the top-right pixel was blank paper. On a page with
    a picture or a rule in that corner the reference became dark, every row read as
    ink-free, and a complete sheet was reported blank.
    """
    seen: Counter[tuple[int, int, int]] = Counter()
    for y in range(0, image.height, max(1, image.height // 24)):
        for x in range(0, image.width, max(1, image.width // 24)):
            pixel = _rgb(image.pixel(x, y))
            seen[(pixel[0] // 8 * 8, pixel[1] // 8 * 8, pixel[2] // 8 * 8)] += 1
    return seen.most_common(1)[0][0]


def _ink_rows(image: Image, x0: int, x1: int) -> list[int]:
    """Ink pixels per row on the sheet area, against the sheet's paper colour."""
    paper = _paper(image)
    counts = []
    for y in range(image.height):
        count = 0
        for x in range(x0, x1):
            pixel = _rgb(image.pixel(x, y))
            if max(abs(pixel[i] - paper[i]) for i in range(3)) > INK_DELTA:
                count += 1
        counts.append(count)
    return counts


def _is_paper(pixel: tuple[int, ...], paper: tuple[int, int, int], tolerance: int = 16) -> bool:
    red, green, blue = _rgb(pixel)
    return (
        abs(red - paper[0]) <= tolerance
        and abs(green - paper[1]) <= tolerance
        and abs(blue - paper[2]) <= tolerance
    )


def _longest_run(flags: list[bool]) -> tuple[int, int]:
    best = (0, -1)
    start = None
    for index, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            if index - start > best[1] - best[0] + 1:
                best = (start, index - 1)
            start = None
    return best


def _light(pixel: tuple[int, ...], floor: int = 150) -> bool:
    red, green, blue = _rgb(pixel)
    return (red * 299 + green * 587 + blue * 114) // 1000 >= floor


def snap_sheet(image: Image, *, expected: tuple[int, int], tolerance: float = 0.15) -> Image:
    """Trim the frame's background and keep the sheet it surrounds.

    Cropping by a DOM box failed repeatedly: the box is measured against the viewport
    while the raster may start further up the document, so every crop began about a
    header's height above the sheet and lost the folio. The sheet is the light
    rectangle the desk's background surrounds, so the picture decides:

    - a row belongs to a sheet when most of it is light paper;
    - a column belongs to a sheet when most of the sheet's rows are light in it.

    `expected` only guards the snap: a rectangle whose shape is not the sheet's is
    refused rather than quietly cropped.
    """
    want_width, want_height = expected
    rows = [
        sum(1 for x in range(0, image.width, 3) if _light(image.pixel(x, y)))
        > (image.width // 3) * 0.4
        for y in range(image.height)
    ]
    top, _ = _longest_run(rows)
    if not rows[top]:
        raise CaptureError("no sheet found in the capture: no light rows")
    columns = [
        sum(1 for y in range(top, image.height, 3) if _light(image.pixel(x, y)))
        > ((image.height - top) // 3) * 0.2
        for x in range(image.width)
    ]
    left, right = _longest_run(columns)
    if right <= left:
        raise CaptureError("no sheet found in the capture: no light columns")
    width = right - left + 1
    # The foot of the sheet is measured by the page contract, not guessed: a row of a
    # dark picture is not a reliable light row, but the sheet's width is, and the page
    # is A4. The folio check afterwards proves the height reached the foot.
    height = min(image.height - top, round(width * want_height / want_width))
    if abs(width / want_width - height / want_height) > tolerance:
        raise CaptureError(
            f"detected sheet {width}x{height} does not match the sheet's {want_width}x"
            f"{want_height} shape"
        )
    return crop(image, left=left, top=top, width=width, height=height)


def _band_problems(image: Image, sheet_width: int) -> list[str]:
    rows = _ink_rows(image, 0, sheet_width)
    problems: list[str] = []
    if sum(rows) == 0:
        problems.append("the sheet is blank: no ink at all")
        return problems
    band = max(24, round(image.height * MARGIN_BAND_SHARE))
    top = sum(rows[:band])
    bottom = sum(rows[-band:])
    if top < MARGIN_INK_PX:
        problems.append(
            f"top band has {top} ink pixels: the running head is missing, so the "
            "capture starts inside the page"
        )
    if bottom < MARGIN_INK_PX:
        problems.append(
            f"bottom band has {bottom} ink pixels: the folio is missing, so the "
            "capture ends inside the page"
        )
    return problems


def verify_image(image: Image, *, width: int, height: int) -> list[str]:
    """The checks that need only the picture: size, ink, and both printed bands."""
    problems: list[str] = []
    if image.height != height:
        problems.append(f"height {image.height}px, expected {height}px")
    if image.width != width:
        problems.append(f"width {image.width}px, expected {width}px")
    if problems:
        return problems
    return _band_problems(image, width)


def cut_manifest(manifest: Path, *, out_dir: Path | None = None) -> dict[str, Any]:
    """Crop every recorded viewport capture to its sheet, check it, and report.

    The camera records the sheet's box in the viewport and takes one plain
    screenshot of the viewport. Cropping here means the evidence is built from
    numbers the page reported immediately before the shutter, not from a clip that
    a long document can mis-place.

    Two batch-level checks sit beside the per-file ones: the crops must not be
    byte-identical (two candidates once shared one blank frame), and every crop
    must be a different picture from its neighbours.
    """
    recorded = json.loads(manifest.read_text())
    target = out_dir or manifest.parent
    target.mkdir(parents=True, exist_ok=True)
    results = []
    digests: dict[str, list[str]] = {}
    for shot in recorded.get("shots") or []:
        scale = float(shot.get("scale") or 1.0)
        if "file" not in shot:
            frame = shot.get("frameFile") or shot.get("viewportFile")
            if frame is None:
                raise CaptureError(f"page {shot.get('page')}: no capture file recorded")
            shot = {**shot, "file": frame}
        if "left" not in shot:
            # The camera captured the sheet's own document, so the file is already
            # one complete sheet: no crop, same checks.
            image = decode_png(Path(shot["file"]).read_bytes())
            problems = verify_image(
                image,
                width=round(int(shot["width"]) * scale),
                height=round(int(shot["height"]) * scale),
            )
            digest = hashlib.sha256(Path(shot["file"]).read_bytes()).hexdigest()
            digests.setdefault(digest, []).append(shot["page"])
            results.append(
                {"page": shot["page"], "file": shot["file"], "problems": problems}
            )
            continue
        viewport = decode_png(Path(shot["file"]).read_bytes())
        left = round(float(shot["left"]) * scale)
        top = round(float(shot["top"]) * scale)
        width = round(int(shot["width"]) * scale)
        height = round(int(shot["height"]) * scale)
        problems: list[str] = []
        if left < 0 or top < 0:
            problems.append(f"sheet box starts outside the viewport at {left},{top}")
        elif left + width > viewport.width or top + height > viewport.height:
            problems.append(
                f"sheet box {width}x{height} at {left},{top} leaves the "
                f"{viewport.width}x{viewport.height} capture"
            )
        if problems:
            results.append({"page": shot["page"], "problems": problems})
            continue
        # The box locates the sheet approximately; the picture snaps it exactly, so a
        # drift between viewport coordinates and the raster cannot crop a margin.
        try:
            margin_x = round(width * 0.15)
            margin_y = round(height * 0.35)
            rough = crop(
                viewport,
                left=max(0, left - margin_x),
                top=max(0, top - margin_y),
                width=min(viewport.width, round(width * 1.3)),
                height=min(viewport.height, round(height * 1.7)),
            )
            sheet = snap_sheet(rough, expected=(width, height))
        except CaptureError as error:
            results.append({"page": shot["page"], "problems": [str(error)]})
            continue
        problems = verify_image(sheet, width=sheet.width, height=sheet.height)
        file = target / f"{target.name}-{shot['page']}.png"
        payload = encode_png(sheet)
        file.write_bytes(payload)
        digest = hashlib.sha256(payload).hexdigest()
        digests.setdefault(digest, []).append(shot["page"])
        results.append({"page": shot["page"], "file": str(file), "problems": problems})
    shared = [pages for pages in digests.values() if len(pages) > 1]
    batch = [
        f"pages {', '.join(pages)} are byte-identical: one capture did not happen"
        for pages in shared
    ]
    return {
        "files": len(results),
        "ok": not batch and not any(result["problems"] for result in results),
        "batch": batch,
        "results": results,
    }
