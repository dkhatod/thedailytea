"""The edition's structured findings: the layout a section chose and the glyphs it substituted.

One responsibility: collect the reasons composed sections hand up and return them as the
edition's `findings`. It holds no decisions of its own; the section owns its layout choice,
the typesetter owns glyph substitution, and the cover owns its picture choice (the book
merges that one from the sink it passes to `cover_page`).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.typeset import GLYPH_MISSING


def layout_findings(sections: Sequence[object]) -> list[Reason]:
    """Every layout choice a section states, as reasons: the template a department printed in.

    A composed department picks its page template from the ones its material can open on
    (`deskflow.TEMPLATE_ORDER`), and the choice is a decision a reader may want to see: the
    reason names the template and the share of the body box its opening band filled. It rides
    the section, so the edition states it beside its glyph, cover and arrangement reasons.
    """
    return [
        reason for section in sections if (reason := getattr(section, "finding", None)) is not None
    ]


def glyph_findings(sections: Sequence[object]) -> list[Reason]:
    """One reason for every character the edition had to substitute, merged from its parts.

    A text hands up one reason per text (a block, a row); the edition states one for the whole
    paper, with every codepoint and how often it appeared — `typeset.glyph_missing`. A paper
    may never refuse over a glyph its typeface lacks (the owner's rule, 16 November), so the
    edition says which characters it could not draw instead.
    """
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
    return [Reason(kind="limit", code=GLYPH_MISSING, params=dict(sorted(counts.items())))]
