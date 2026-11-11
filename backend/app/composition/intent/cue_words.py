"""The two words a cue is read against: the label it names, and the label a folio prints.

A cue is checked against the page it points at, and both sides are strings the renderer wrote:

* `cue_label` — the page label a cue names, parsed from the drawn text ("Continued on A7" → A7),
  because the check compares what the reader meets with what the destination page prints;
* `folio_label` — the label a folio prints ("A7 / 12" → A7), the first word before the slash.

They are here, not in `report.py`, because they are one rule with two directions: the label a page
*names* and the label a page *prints*. Read from one another's behaviour they cannot be the check
they exist to be — a phone folio printing "1 / 16" while the cue said "continued on S2" was exactly
that. `cues.py` is the other half: the fields the plan states, and how they are decided.
"""

from __future__ import annotations

from typing import Any


def cue_label(cue: str) -> str:
    """The page label a cue names: the last word of "Continued on A7" / "continued from A5".

    Parsed from the drawn text, not from the plan, because the check compares what the reader
    meets on this page with what the destination page prints on its own folio.
    """
    return cue.strip().rsplit(" ", 1)[-1] if cue.strip() else ""


def folio_label(printed: Any) -> str | None:
    """The label a folio prints: "A7 / 12" and "S7 / 16" name their page as A7 and S7.

    The first word is the label; the part after the slash is the edition's length.
    """
    text = str(printed or "").strip()
    if not text:
        return None
    return text.split("/", 1)[0].strip().split(" ", 1)[0] or None
