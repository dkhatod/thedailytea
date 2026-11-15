"""Scoring a cut against the owner's answer key (design §7.3).

The answer key is the outside judge: for a few real days the owner marks the lead
and the items they would feature. The points system is scored against it now, and
a decision model that replaces the points system is scored against the same key
later — which is the only reason these numbers are worth printing.

The key is `harness-local/answer-key/answers.json`:

``` json
{"schema": 1, "days": [{"day": "<corpus day>", "lead": "<item id>",
                        "features": ["<item id>"], "note": "..."}]}
```

It is private and untracked; nothing in the product reads it.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.editorial import EditorialPlan


@dataclass(frozen=True)
class DayScore:
    """How one cut agrees with what the owner marked for that day."""

    day: str
    lead_agreed: bool
    agreed: int
    featured: int
    marked: int

    @property
    def precision(self) -> float:
        """Of the items the paper featured, the share the owner would have."""
        return self.agreed / self.featured if self.featured else 0.0

    @property
    def recall(self) -> float:
        """Of the items the owner marked, the share the paper featured."""
        return self.agreed / self.marked if self.marked else 0.0

    def line(self) -> str:
        """One row: the day, whether the lead agreed, and both shares."""
        lead = "lead yes" if self.lead_agreed else "lead no "
        return (
            f"{self.day:<22} {lead} | precision {self.precision:5.2f} "
            f"({self.agreed}/{self.featured}) | "
            f"recall {self.recall:5.2f} ({self.agreed}/{self.marked})"
        )


def score_day(plan: EditorialPlan, *, lead: str | None, features: list[str]) -> DayScore:
    """Score one cut against the owner's marks for the same day."""
    chosen = {feature.item_id for feature in plan.features}
    marked = set(features)
    return DayScore(
        day=plan.edition_id,
        lead_agreed=lead is not None and plan.lead == lead,
        agreed=len(chosen & marked),
        featured=len(chosen),
        marked=len(marked),
    )
