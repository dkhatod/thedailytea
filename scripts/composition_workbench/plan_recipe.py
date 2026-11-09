"""A paper recipe: the settings a reader may change, and what the composer does with them.

A recipe is *not* a layout. It is the smallest set of choices a reader can make that changes
what the paper is: how many stories lead, how many are teased, which sections appear and in
what order, whether pictures print, and which voice draws the page. Pixels stay in the format;
page breaks stay in the composition.

Every knob maps to one perceivable outcome, and every budget the material cannot meet comes
back as a structured reason instead of a silent surprise:

    Recipe.from_preset("spread").build(items) -> Intent + budget reasons

Presets are muscle memory; knobs are freedom. Both write the same `Intent`, so a preset and a
hand-tuned paper go through one composer, one ledger and one measurement.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from composition_workbench.directions import Item
from composition_workbench.plan_compose import Intent, intent_for

SECTIONS = ("lead", "briefs", "features")
PICTURE_POLICIES = ("one-per-story", "lead-only", "none")


@dataclass(frozen=True)
class Recipe:
    """What a reader chose. One sentence per field, or it does not belong here."""

    preset: str = "spread"
    # How many stories open the paper with a display and a plate.
    lead_stories: int = 1
    # How many of the remaining stories get a pointer row on the briefs pages.
    # 0 removes the section entirely.
    briefs: int = 0
    # Which stories get a picture: all of them, only the lead, or none.
    pictures: str = "one-per-story"
    # The order of the sections that exist in this recipe.
    order: tuple[str, ...] = ("lead", "briefs", "features")
    # The voice the page is drawn in. One pack today; the seam for more.
    voice: str = "spread"
    # A ceiling on reading pages. Past it, stories become pointers, not omissions.
    pages: int = 0
    # An article longer than this is degraded by default: it is held for the briefs list or
    # the next edition instead of taking reading pages. 6,000 words is three long reads.
    long_item_words: int = 6000
    # Pages a single source may take. Empty means no per-source share.
    source_limits: dict[str, int] = field(default_factory=dict)

    def validate(self) -> None:
        if self.pictures not in PICTURE_POLICIES:
            raise ValueError(f"pictures must be one of {PICTURE_POLICIES}")
        if not set(self.order) <= set(SECTIONS):
            raise ValueError(f"order must come from {SECTIONS}")
        if self.lead_stories < 1:
            raise ValueError("a paper needs at least one lead story")
        if self.briefs < 0:
            raise ValueError("briefs cannot be negative")

    def build(
        self, items: list[Item], edition: str = "edition", *, keep_order: bool = False
    ) -> tuple[Intent, list[dict]]:
        """Intent plus the budgets the material could not meet."""
        self.validate()
        intent = intent_for(items, edition, keep_order=keep_order)
        intent.voice = self.voice
        intent.sections = [section for section in self.order if self._exists(section)]
        intent.lead_stories = self.lead_stories
        intent.briefs = self.briefs
        intent.pictures = self.pictures
        intent.page_budget = self.pages
        intent.long_item_words = self.long_item_words
        intent.source_limits = dict(self.source_limits)
        reasons: list[dict] = []
        order = intent.order
        if self.lead_stories > len(order):
            reasons.append(
                {
                    "kind": "budget",
                    "code": "lead-underfilled",
                    "params": {"asked": self.lead_stories, "got": len(order)},
                }
            )
        features = len(order) - min(self.lead_stories, len(order))
        if "briefs" in intent.sections and self.briefs > features:
            reasons.append(
                {
                    "kind": "budget",
                    "code": "briefs-underfilled",
                    "params": {"asked": self.briefs, "got": features},
                }
            )
        if self.pictures == "none":
            reasons.append(
                {
                    "kind": "budget",
                    "code": "pictures-off",
                    "params": {"stories": len(order)},
                }
            )
        intent.reasons.extend(reasons)
        intent.notes.append(
            f"Recipe {self.preset}: {self.lead_stories} lead, {self.briefs} briefs, "
            f"pictures {self.pictures}."
        )
        return intent, reasons

    def _exists(self, section: str) -> bool:
        if section == "briefs":
            return self.briefs > 0
        return True

    def as_json(self) -> dict:
        return asdict(self)


PRESETS: dict[str, Recipe] = {
    # The owner's direction: one lead, no briefs page, pictures where they earn the page.
    "spread": Recipe(preset="spread", lead_stories=1, briefs=0),
    # A digest desk: a lead, a briefs page that teases the next six, the rest in full.
    "digest": Recipe(
        preset="digest",
        lead_stories=1,
        briefs=6,
        order=("lead", "briefs", "features"),
    ),
    # A wire desk: short lead budget, a long briefs page, pictures only on the lead.
    "briefs-forward": Recipe(
        preset="briefs-forward",
        lead_stories=2,
        briefs=8,
        pictures="lead-only",
        order=("lead", "briefs", "features"),
    ),
}


def preset(name: str) -> Recipe:
    if name not in PRESETS:
        raise ValueError(f"unknown preset {name!r}; choose from {sorted(PRESETS)}")
    return PRESETS[name]
