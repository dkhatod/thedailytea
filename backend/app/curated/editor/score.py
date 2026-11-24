"""Scoring a cut against what the owner said about it (design §7.3).

Two outside judges live here, and neither is a runtime input: a test reads the
file, scores the cut, and prints the result, so every editor change can say
whether it moved toward the owner's taste.

- **The verdicts** (owner, 15 November 2026: replaces the answer key). The review
  station records one tap per feature, `right` or `would_not`, in
  `harness-local/review/verdicts.json`:

  ``` json
  [{"edition": "<plan edition id>", "item": "<item id>", "verdict": "right"}]
  ```

  This is the measure that exists, because a verdict is cheap and a tick list is
  not. It can only see one half of the truth: an item the owner would not print.
  An item the owner would have printed and the cut left out has no verdict, so it
  stays invisible here and shows up in what readers open once step 5 ships.

- **The answer key** (superseded on 15 November, kept for the days it holds):
  `harness-local/answer-key/answers.json`, with the lead and the features the
  owner would have marked.

Both files are private and untracked; nothing in the product reads either.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.editorial import EditorialPlan

#: What the owner's one tap says about a feature (plan §8.0).
type Verdict = Literal["right", "would_not"]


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


@dataclass(frozen=True)
class VerdictScore:
    """How one cut stands against the owner's verdicts for the same edition."""

    edition: str
    agreed: int
    judged: int
    disagreements: tuple[str, ...]

    @property
    def share(self) -> float:
        """Of the features the owner judged, the share he would print."""
        return self.agreed / self.judged if self.judged else 0.0

    def line(self) -> str:
        """One row: the edition, the share, and each item he would not print."""
        said = "; ".join(self.disagreements) or "none"
        return (
            f"{self.edition:<22} right {self.share:5.2f} ({self.agreed}/{self.judged})"
            f" | would not print: {said}"
        )


def score_verdicts(plan: EditorialPlan, verdicts: Mapping[str, Verdict]) -> VerdictScore:
    """Score one cut against the owner's verdicts, keyed by the items of that edition.

    A disagreement names the item and the structured reasons the editor gave it, so
    the row says which signal the owner overruled rather than only that he did.
    """
    reasons = {feature.item_id: feature.reasons for feature in plan.features}
    agreed = 0
    disagreements: list[str] = []
    for item_id, verdict in verdicts.items():
        if verdict != "would_not":
            if verdict == "right":
                agreed += 1
            continue
        # The row names the SIGNAL the owner overruled. Art craft (`art.long_read` and the
        # bold moves) is the page's decision, not the editor's fitness claim, so it is not a
        # signal a verdict can overrule.
        codes = (
            ",".join(reason.code for reason in reasons.get(item_id, ()) if reason.kind != "art")
            or "no reason"
        )
        disagreements.append(f"{item_id} ({codes})")
    return VerdictScore(
        edition=plan.edition_id,
        agreed=agreed,
        judged=len(verdicts),
        disagreements=tuple(disagreements),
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
