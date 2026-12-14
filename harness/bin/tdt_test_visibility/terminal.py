"""Lake text, made safe for a terminal.

A lake row is data from a test run, not a page: it can hold ANSI colour that
repaints the line after it, an OSC-8 hyperlink, a NUL or a BEL. Printing it
raw has already cost this repo a verdict (9e4ea688: colour defeated a regex
and a red tree read as clean), so every rendered cell passes through
:func:`scrub_control` on its way out.

One scrubber, one colour pattern: the ANSI/OSC-8 regex is the repo's own,
loaded from ``scripts/static_delta.py`` rather than re-derived, because a
second copy already drifted into ``vitest_list``.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

__all__ = ["scrub_control"]


def _load_ansi() -> re.Pattern[str] | None:
    """``scripts/static_delta.ANSI``: the repo's one ANSI/OSC-8 stripper.

    Loaded by path because scripts/ is not an importable package. If it cannot
    be read (a packaged tool, a moved script) this returns None; the escape
    below still renders ESC visibly, so colour can never be live either way.
    """
    script = Path(__file__).resolve().parents[3] / "scripts" / "static_delta.py"
    try:
        spec = importlib.util.spec_from_file_location("_tdt_static_delta", script)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.ANSI
    except Exception:  # pragma: no cover - the fallback keeps output safe
        return None


_ANSI = _load_ansi()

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
    if _ANSI is not None:
        text = _ANSI.sub("", text)
    return _CONTROL.sub(lambda match: f"\\x{ord(match.group()):02x}", text)
