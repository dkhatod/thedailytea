"""The image pipeline's one guarded decode: allowlisted formats, local bomb refusal.

Pillow is imported inside the guard so modules that import this helper stay usable without it.
"""

from __future__ import annotations

import io
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

ALLOWED_FORMATS: tuple[str, ...] = ("AVIF", "GIF", "JPEG", "PNG", "WEBP")


class ImageDecodeError(ValueError):
    """Bytes the pipeline refuses: not an allowlisted picture, a bomb, or a broken file."""


@contextmanager
def decode_image(body: bytes) -> Iterator[Any]:
    """Open `body` under the allowlist, raising a decompression-bomb warning as an error."""
    from PIL import Image, UnidentifiedImageError

    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            with Image.open(io.BytesIO(body), formats=ALLOWED_FORMATS) as image:
                yield image
        except (
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            RuntimeError,
            SyntaxError,
            UnidentifiedImageError,
            OSError,
            ValueError,
        ) as error:
            raise ImageDecodeError(str(error)) from error


def decode_rgb(body: bytes) -> Any | None:
    """The picture as an RGB copy, or `None` when the guarded decode refuses it."""
    try:
        with decode_image(body) as image:
            return image.convert("RGB")
    except ImageDecodeError:
        return None
