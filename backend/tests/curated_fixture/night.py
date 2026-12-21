"""The fixture night's own pictures: synthetic stand-ins that let a picture-led page draw at once.

A corpus night is a minute's compose because its pictures are a warm cache of somebody else's
photographs; a page that is *about* pictures cannot be iterated that way. The fixture editions
(`build_fixture_bundles`) compose in about a second and a half for all eight, so what they lack
is the files: these are drawn from each picture's own address, materialised on demand into a
directory the shooter reads, and named `sha256(address).png` — the name the reel's picture cache
looks for (`scripts/edition_reel/pictures.mjs`).

They are **synthetic**: a light ground, a suggested figure and its shadow, no lettering. They are
evidence that a page draws, never evidence of how real art prints.

    from pathlib import Path
    from tests.curated_fixture import night

    night.render("days-reading", pages="1", frame="a4", out=Path(tmp_path))
"""

from __future__ import annotations

import hashlib
import struct
import zlib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

#: The edition a picture-led page is iterated on: a reading paper with a cover picture.
NIGHT = "days-reading"

#: The stand-ins' own shapes: a landscape plate and a portrait one.
LANDSCAPE = (480, 320)
PORTRAIT = (320, 400)


def editions() -> tuple[str, ...]:
    """Every fixture edition the composer states, in a stable order."""
    from app.curated.probes import review

    return tuple(sorted(review.build_fixture_bundles().keys()))


def bundle(edition: str = NIGHT) -> dict[str, Any]:
    """One fixture edition, composed from the repository's own fixture facts."""
    from app.curated.probes import review

    return review.build_fixture_bundles()[edition]


def addresses(one: dict[str, Any]) -> tuple[str, ...]:
    """Every picture address one composed bundle prints, in a stable order.

    Only `https://` addresses are pictures the shooter fetches: an edition whose item states
    no usable picture prints a `data:` URI it already holds, and that needs no file.
    """
    found: set[str] = set()
    for frame in one["frames"]:
        for page in (frame.get("plan") or {}).get("pages", []):
            for primitive in page.get("primitives", []):
                src = primitive.get("src")
                if (
                    primitive.get("type") == "picture"
                    and isinstance(src, str)
                    and src.startswith("https://")
                ):
                    found.add(src)
    return tuple(sorted(found))


def urls(edition: str | None = None) -> tuple[str, ...]:
    """Every picture address the fixture editions print (one edition when `edition` is named)."""
    from app.curated.probes import review

    bundles = review.build_fixture_bundles()
    chosen = {edition: bundles[edition]} if edition is not None else bundles
    found: set[str] = set()
    for one in chosen.values():
        found.update(addresses(one))
    return tuple(sorted(found))


def cache_name(url: str) -> str:
    """The file the shooter's cache looks for: the address's sha256, with an image extension."""
    return f"{hashlib.sha256(url.encode()).hexdigest()}.png"


def _png(width: int, height: int, rows: list[bytearray]) -> bytes:
    """One PNG: a header, the rows as one zlib stream, and the ended chunk."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body))
            + kind
            + body
            + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def stand_in(url: str) -> bytes:
    """The synthetic picture for one address, generated from that address alone.

    Deterministic, so two runs agree to the byte and two tips' pages can be compared. No
    lettering and no mark: a picture the paper may print whole.
    """
    seed = hashlib.sha256(url.encode()).digest()
    width, height = PORTRAIT if seed[9] % 3 == 0 else LANDSCAPE
    warm = (200 + seed[1] % 40, 120 + seed[2] % 60, 80 + seed[3] % 50)
    ground = (238 - seed[4] % 20, 232 - seed[5] % 20, 222 - seed[6] % 18)
    subject = (40 + (seed[0] * 2) % 120, 60 + seed[7] % 90, 70 + seed[8] % 90)
    left, right = int(width * 0.34), int(width * 0.66)
    head_y, shoulder_y, body_y = int(height * 0.22), int(height * 0.46), int(height * 0.92)
    centre, half = (left + right) // 2, int(width * 0.06)
    rows: list[bytearray] = []
    for y in range(height):
        share = y / max(1, height - 1)
        base = tuple(
            int(ground[channel] + (warm[channel] - ground[channel]) * share) for channel in range(3)
        )
        row = bytearray()
        for x in range(width):
            on_figure = head_y <= y < shoulder_y and centre - half <= x < centre + half
            in_body = shoulder_y <= y < body_y and left <= x < right
            row.extend(subject if on_figure or in_body else base)
        rows.append(row)
    return _png(width, height, rows)


def materialise(directory: Path, pictures: Iterable[str]) -> list[Path]:
    """Write each address's stand-in into `directory`, named for the shooter's cache."""
    directory.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for url in pictures:
        target = directory / cache_name(url)
        target.write_bytes(stand_in(url))
        written.append(target)
    return written


def render(
    edition: str = NIGHT, *, pages: str = "", frame: str = "a4", out: Path
) -> dict[str, Any]:
    """Draw the fixture edition's pages through the real reader, with its own stand-ins.

    `pages` is the shooter's own comma list (empty is every page). The report is
    `page.mjs`'s: each page's path and its picture tally, so a page that does not draw a
    picture is named rather than read as clean.
    """
    import importlib
    import sys

    root = Path(__file__).resolve().parents[3]
    scripts = root / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    # `page_png` is a command, not a package: it lives one directory above the reel's search
    # path, so the import is resolved at run time from the path the line above states.
    page_png = importlib.import_module("page_png")
    from compose_days import write_bundle

    staged = out / "bundle"
    staged.mkdir(parents=True, exist_ok=True)
    composed = bundle(edition)
    write_bundle(staged, {"day": edition, "bundle": composed, "timings": {}})
    cache = out / "pictures"
    materialise(cache, addresses(composed))
    return page_png.shoot(
        bundles=staged,
        out=out / frame,
        cache=cache,
        day=edition,
        frame=frame,
        pages=pages,
        port=page_png.free_port(),
        missing=False,
    )
