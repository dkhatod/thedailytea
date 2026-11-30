"""The style's eligibility rows: what a source may print as a story or hero.

The editor reads these rows; it never states a source-specific rule in Python. A
row names the source and the typed fact that must be present. The reason it gives
is a `{kind, code, params}` record, so a refused lead can explain itself in any
style without the editor inventing a sentence.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel
from .facts import ItemFacts


class EligibilityRule(CuratedModel):
    """One source's refusal, stated as data."""

    source_name: str = Field(min_length=1)
    requires_episode: bool = False
    code: str = Field(min_length=1)
    eligible: bool = False
    picture_ok: bool = False

    def matches(self, item: ItemFacts) -> bool:
        """Whether this row speaks for one fact document."""
        return (item.source_name or "") == self.source_name and (
            not self.requires_episode or item.episode is None
        )


class EligibilityRules(CuratedModel):
    """The closed set of rows a style states, in rule order."""

    rules: tuple[EligibilityRule, ...] = ()

    def for_item(self, item: ItemFacts) -> EligibilityRule | None:
        return next((rule for rule in self.rules if rule.matches(item)), None)
