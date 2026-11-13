"""The committed metric tables: how wide a face draws a character (docs/composer-design.md §11).

Browser measurement depends on installed fonts, so the numbers come from committed tables
(``backend/app/composition/metrics``) and every calculation is integer arithmetic:

    width in milli-px = width_milli_em * size_px

That makes a compose reproducible on any host, which is what "frozen edition" requires. No I/O
here beyond reading a committed JSON file once, per family.

The **table** lives here and the **measurement** lives in `typography`: that module decides what
a run of text costs a page, this one only says how wide the letters are.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

METRICS_DIR = Path(__file__).with_name("metrics")

# The closed set of measurable faces. UI faces are included so chrome can be
# measured later; display faces join when a slice sets body type in them.
# The third key is the italic flag: the brief rail body prints italic, and
# italic advances differ from roman, so the composer measures each cut from
# its own table (scripts/gen_font_metrics.py emits the italic cut).
FACE_FILES: dict[tuple[str, int, bool], str] = {
    ("source-serif-4", 400, False): "source-serif-4-400.json",
    ("source-serif-4", 400, True): "source-serif-4-400-italic.json",
    ("source-serif-4", 700, False): "source-serif-4-700.json",
    ("inter", 400, False): "inter-400.json",
}

# Width used for a character the face does not cover. Average lowercase width
# is closer than a nominal 500, but a wrong guess must not silently win: an
# uncovered character is reported by `typography.uncovered()` so a test can catch
# a face that cannot render the pool.
FALLBACK_MILLI_EM = 500

# An em is 1000 thousandths by construction (see scripts/gen_font_metrics.py).
MILLI = 1000


class UnknownFaceError(LookupError):
    """A type spec named a face the composer cannot measure."""


@cache
def widths(family: str, weight: int, italic: bool = False) -> dict[int, int]:
    """Every advance the committed table states for one cut, in milli-em, by code point."""
    path = METRICS_DIR / FACE_FILES[(family, weight, italic)]
    try:
        payload = json.loads(path.read_text())
        return {int(cp): width for cp, width in payload["widths"].items()}
    except (OSError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
        # Committed data, shipped with the code: if it is missing or corrupt,
        # the build is broken and composing must stop, not guess.
        raise UnknownFaceError(
            f"metric table {path.name} is unreadable ({exc}); run scripts/gen_font_metrics.py"
        ) from exc


def width_of(text: str, family: str, weight: int, italic: bool = False) -> int:
    """Width of a string, in milli-em, with no kerning (see §11)."""
    table = widths(family, weight, italic)
    return sum(table.get(ord(ch), FALLBACK_MILLI_EM) for ch in text)
