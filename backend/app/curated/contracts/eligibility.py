"""The style's eligibility rows: what a source may print as a story or hero.

A row is one `FormPredicate` conjunction and two verdicts: whether the story may be a
reading-page feature and whether its own art may fill a hero slot. It is the same rule
language a section claim, a cover family and a form route use, so an art director learns
one vocabulary and the editor has one evaluator. A row states a source-specific refusal;
the typed reason it carries is `{kind, code, params}`, so a refused story explains itself.
"""

from __future__ import annotations

from pydantic import Field, model_validator

from .common import CuratedModel
from .facts import ItemFacts
from .form_route import ROW_PATHS, FormPredicate, passes_predicate, resolve_fact

ELIGIBILITY_FILE = "styles/magazine/rules.json"


class EligibilityRule(CuratedModel):
    """One source's rule, stated as data: every predicate must hold."""

    predicates: tuple[FormPredicate, ...] = Field(min_length=1)
    code: str = Field(min_length=1)
    eligible: bool = False
    picture_ok: bool = False

    @model_validator(mode="after")
    def _paths_are_typed(self) -> EligibilityRule:
        """A row names a path the contracts hold, or the style fails at load."""
        for predicate in self.predicates:
            if predicate.path not in ROW_PATHS:
                raise ValueError(
                    f"{ELIGIBILITY_FILE}: eligibility.rules[{self.code!r}].predicates.path: "
                    f"unknown fact path {predicate.path!r}. "
                    f"Allowed: {', '.join(sorted(ROW_PATHS))}. "
                    "Fix: name a typed fact path, or add the facet to the typed facts contract."
                )
        return self

    def matches(self, item: ItemFacts) -> bool:
        """Whether this row speaks for one fact document: every predicate holds."""
        return all(
            passes_predicate(predicate, resolve_fact(predicate.path, [item], ()))
            for predicate in self.predicates
        )


class EligibilityRules(CuratedModel):
    """The closed set of rows a style states, in rule order."""

    rules: tuple[EligibilityRule, ...] = ()

    def for_item(self, item: ItemFacts) -> EligibilityRule | None:
        """The first row that holds for this story, or None when the style states none."""
        return next((rule for rule in self.rules if rule.matches(item)), None)
