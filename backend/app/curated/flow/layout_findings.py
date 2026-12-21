"""The edition's structured findings: the layout a section chose.

One responsibility: collect the reasons composed sections hand up and return them as the
edition's `findings`. It holds no decisions of its own; the section owns its layout choice.
The glyph substitution reasons are `glyphs.glyph_findings`'s, and the cover's picture choice
is merged from the sink `book` passes to `cover_page`.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Reason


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
