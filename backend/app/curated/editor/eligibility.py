"""The editor's one eligibility rule for a hero: the art and the form of the story.

The owner's rule is "chrome screenshots, logos and ads are NEVER heroes" and "no
transcripts". A refused picture is refused as art, not as a story: the item may still run
as text or as a row. A transcript is refused as a reading-page feature, so it goes to More.
This module is the one place that states both verdicts and the typed reason for each; the
selector, the lead cascade, the long-read record and the rundown all read it.

`flow` never imports this module (import-linter). Hero picture sites there ask the picture
desk's `has_still`, which reads the same recorded refusal, so there is one fact and one
decision rather than two authorities that can disagree.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.eligibility import EligibilityRules
from app.curated.contracts.facts import ItemFacts, recorded_refusal
from app.curated.contracts.form import form_of


@dataclass(frozen=True)
class Eligibility:
    """What the editor may give this item today, with one reason for a refusal.

    `eligible` answers whether the story may be a reading-page feature. `picture_ok`
    answers whether its own art may fill a hero slot. A text-only story has no refused
    picture, so a missing address never refuses the story.
    """

    eligible: bool
    picture_ok: bool
    reason: Reason | None


#: Bounded identity fast path: the same immutable item and rule object asked first by the
#: form check and then by every desk's selection pass. Weak to the item, so nothing leaks.
_ELIGIBLE: dict[tuple[int, int], tuple[object, object, Eligibility]] = {}
_ELIGIBLE_MAX = 4096


def eligibility_of(item: ItemFacts, rules: EligibilityRules | None = None) -> Eligibility:
    """The one verdict, from recorded facts: a style row, a form, then the picture.

    The style row speaks for a source the owner limited to aired episodes. It
    refuses both the feature and the hero, with one structured reason; the item
    may still be counted in More.

    A transcript states the form that withheld a feature. A refused still states the code
    the picture desk recorded; the story keeps its place in the paper. The two verdicts
    carry one reason each, so no caller has to invent a sentence.
    """
    hit = _ELIGIBLE.get((id(item), id(rules)))
    if hit is not None and hit[0]() is item and hit[1] is rules:  # type: ignore[operator]
        return hit[2]
    verdict = _eligibility(item, rules)
    if len(_ELIGIBLE) >= _ELIGIBLE_MAX:
        _ELIGIBLE.clear()
    import weakref

    _ELIGIBLE[(id(item), id(rules))] = (weakref.ref(item), rules, verdict)
    return verdict


def _eligibility(item: ItemFacts, rules: EligibilityRules | None = None) -> Eligibility:
    stated = (rules or EligibilityRules()).for_item(item)
    if stated is not None:
        return Eligibility(
            eligible=stated.eligible,
            picture_ok=stated.picture_ok,
            reason=Reason(
                kind="limit",
                code=stated.code,
                params={"source": item.source_name or "", "shape": item.shape},
            ),
        )
    if form_of(item) == "transcript":
        # The commerce exception is the editor's form refusal; a conversation from a
        # show is the same decision with another form, not a new reason vocabulary.
        return Eligibility(
            eligible=False,
            picture_ok=True,
            reason=Reason(kind="editor", code="lead_refused", params={"form": "transcript"}),
        )
    refusal = recorded_refusal(item)
    if refusal is not None and refusal != "no_picture":
        return Eligibility(
            eligible=True,
            picture_ok=False,
            reason=Reason(kind="editor", code="hero_picture_refused", params={"refusal": refusal}),
        )
    return Eligibility(eligible=True, picture_ok=True, reason=None)
