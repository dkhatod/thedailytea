"""Lake text, made safe for a terminal.

A lake row is data from a test run, not a page: it can hold ANSI colour that
repaints the line after it, an OSC-8 hyperlink, a NUL or a BEL. Printing it
raw has already cost this repo a verdict (9e4ea688: colour defeated a regex
and a red tree read as clean), so every rendered cell passes through
:func:`scrub_control` on its way out.

One scrubber, one colour pattern: the ANSI/OSC-8 regex is `text.ANSI`, this
package's own, because ``scripts/`` is a product directory and a library that
reads into it passes every linter (13 Dec: the path load here would have
returned ``None`` and stopped stripping colour silently).
"""

from __future__ import annotations

import re

from .text import ANSI

__all__ = ["scrub_control"]

# Everything a lake row can carry that a terminal obeys instead of showing:
# ESC colour/OSC-8 (stripped above when they form a sequence), NUL, BEL, tab,
# DEL, C1. Line breaks are flattened by the caller first (one cell is one
# table row), so they arrive here already gone.
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def scrub_control(text: str) -> str:
    """One cell of lake data, safe to print or diff.

    Colour and hyperlink sequences are removed (they are invisible, so showing
    them would only add noise); every other control character becomes its
    visible ``\\xNN`` escape. A row can therefore never repaint a verdict
    line, hide a byte from a regex, or ring a terminal bell.
    """
    text = ANSI.sub("", text)
    return _CONTROL.sub(lambda match: f"\\x{ord(match.group()):02x}", text)
