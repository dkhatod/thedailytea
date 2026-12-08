"""Merge the glyph substitutions a composed edition had to make into one finding.

A part records the characters its cut could not draw; the edition states one reason with
every codepoint and count. No page may refuse over a missing glyph, so this is the only
place that turns those small refusals into the paper's own account of them.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.typeset import GLYPH_MISSING


def glyph_findings(sections: Sequence[object]) -> list[Reason]:
    """One reason for every character the edition had to substitute, merged from its parts."""
    counts: Counter[str] = Counter()
    for section in sections:
        items = list(getattr(section, "items", ()))
        parts = [
            *getattr(section, "head", ()),
            *(part for item in items for part in getattr(item, "parts", ())),
        ]
        reasons = [
            *(reason for part in parts for reason in getattr(part, "glyphs", ())),
            *(reason for item in items for reason in getattr(item, "glyphs", ())),
        ]
        for reason in reasons:
            for code, count in reason.params.items():
                counts[code] += int(count)
    if not counts:
        return []
    return [
        Reason(kind="limit", code=GLYPH_MISSING, params=dict(sorted(counts.items()))),
    ]
