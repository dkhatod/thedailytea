"""The flow: what pours an editorial plan through a style's columns onto pages.

Plan §2.4: the procedure is code, its numbers and its blocks are data. Step 1 composes
one section — the lead of page kit §7.2 — because that is what proves decision 2.1 in a
browser. `compose_lead` is the whole public surface: a page plan, measured once, that
the reader draws and breaks nothing.
"""

from __future__ import annotations

from .book import compose, cuts_for
from .placement_errors import FlowError
from .lead_section import compose_lead

__all__ = ["FlowError", "compose", "compose_lead", "cuts_for"]
