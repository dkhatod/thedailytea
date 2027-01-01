"""The four contracts of the curated composition engine.

`facts` describes an item, `editorial` describes the edition's choices, `style`
describes the paper, and `page_plan` describes the frozen pages. `rules` holds
the checks that span two of them. The live contract is
`docs/composition-engine.md`.

Import one from its own module (`from app.curated.contracts.facts import
ItemFacts`) so a reader can see which contract a name belongs to.
"""

from __future__ import annotations

from .common import SCHEMA_VERSION, CuratedModel, FitCode, Reason

__all__ = ["SCHEMA_VERSION", "CuratedModel", "FitCode", "Reason"]
