"""What mode a feature prints in: full or notice (design §6.2, page kit §5).

Three rules decide it, and each is the owner's:

- **A notice is an item's native form.** A video, an episode, an album and a track
  print as a notice whatever the reader chose: their "text" is not prose.
- **An excerpt is never a full article or a preview.** A source that sent a
  summary, or a paywall that withheld the text, cannot be printed as the article.
  It is a notice when it has a picture to earn room, and a rundown row otherwise.
- **A feature earns its room.** An item under the style's `CutRule.short_max_minutes`
  is a rundown row; a 3-minute article still earns a full feature (ADR amendment 13).
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.body_cut import BodyCut, CutRule
from app.curated.contracts.common import Mode
from app.curated.contracts.editorial import (
    Preset,
    printed_minutes,
)
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import printed_words as printed_words

from .constants import COMING_UP_KINDS
from .cut import choose_cut

#: The composed text classes that count as reading (owner ruling 23 Nov): headline,
#: standfirst and body. Folios, running heads, kickers, bylines, sources and page
#: numbers are furniture and never enter an edition minute.
COUNTED_ROLES = frozenset({"title", "heading", "body"})

#: The body blocks that give a reader a way into a wall of text (design §6.2).
WAYS_IN_KINDS = frozenset({"heading", "quote", "image"})


def printed_cost(
    item: ItemFacts,
    mode: Mode,
    words_per_minute: int,
    *,
    cut: object = None,
) -> float:
    """What this item spends of the sitting, from the words its mode prints."""
    if mode == "notice" or item.length is None or item.length.unit != "read":
        return 0.0
    if cut is not None:
        return printed_minutes(getattr(cut, "body_words", 0), words_per_minute)
    return printed_minutes(words(item), words_per_minute)


def ways_in(item: ItemFacts) -> int:
    """How many ways in the source wrote: headings, quotes and pictures."""
    in_body = sum(1 for block in item.body if block.kind in WAYS_IN_KINDS)
    return in_body + (1 if item.picture is not None else 0)


def words(item: ItemFacts) -> int:
    """The body's own word count, from the facts, not from the text again."""
    return sum(block.words or 0 for block in item.body)


def minutes(item: ItemFacts) -> int:
    """The item's stated or counted length, or zero when it has none."""
    return item.length.value if item.length is not None else 0


def enough_to_read(item: ItemFacts, cut_rule: CutRule) -> bool:
    """Whether the item holds enough reading to be a full feature at all.

    A reading item under `FEATURE_MINIMUM_MINUTES` is a brief, not a feature: it
    is the crumbs that filled a 60-minute edition with 14 features (DK0378). Only
    reading is measured, so a video or a track keeps its notice: its length is
    watching time, and a notice costs the sitting no minutes.
    """
    if item.kind != "article" or item.length is None or item.length.unit != "read":
        return True
    return item.length.value >= cut_rule.short_max_minutes


def may_print(item: ItemFacts) -> bool:
    """Whether this item has a form the paper can print, before any floor is applied.

    An excerpt with no picture has no mode left: it cannot be the article, and a
    notice with no picture earns no room (design §6.2, page kit §5). It stays a
    rundown row, which is where the reader still finds it. An upcoming item is
    announced in the end panel, so it is never a feature either.
    """
    if item.kind == "event" or item.kind in COMING_UP_KINDS:
        return False
    if item.text_extent == "excerpt":
        return item.picture is not None
    return True


def can_trust_length(item: ItemFacts) -> bool:
    """Whether the item's length, or its absence, can be trusted.

    A length outside `facts.words`' bounds is an extraction or stream artefact: a body
    that counts as 2,496 minutes, a video that states 549 (DK0393, the two real cases).
    The item still prints — it is a rundown row — but the paper never gives it room,
    because a feature's minutes, its place in the sitting and its share of a desk would
    all rest on a number nobody can use (ADR-0093).
    """
    return item.length_issue is None


def can_feature(item: ItemFacts, cut_rule: CutRule) -> bool:
    """Whether the edition may give this item room at all.

    A printable item still has to earn a feature: under the floor it needs more to
    read than a preview prints, or it is a line in the rundown (`_one_brief` keeps
    one feature for a day where nothing clears the floor). An item with an impossible
    length is never a feature at all, so not even that one feature can be it.
    """
    if not may_print(item) or not can_trust_length(item):
        return False
    return enough_to_read(item, cut_rule)


def mode_of(item: ItemFacts, preset: Preset | None = None, *, remaining_minutes: int = 0) -> Mode:
    """The form gate only: a printable article prints as a body, never a preview.

    How much of that body prints is the editor's `BodyCut`; a sitting's room can
    change the arrangement, not the prose (ADR amendment 13 §4).
    """
    if item.unrecoverable is not None or item.kind != "article" or not item.body:
        return "notice"
    if item.text_extent != "full":
        return "notice"
    return "full"


def printed_cut(
    item: ItemFacts,
    mode: Mode,
    cut_rule: CutRule,
    words_per_minute: int,
    *,
    lead: bool = False,
) -> BodyCut | None:
    """The cut a placement at this mode would print, so the budget prices what is shown.

    One helper: the selector's remaining room, the desk plan's ledger and the feature's own
    cut all read it, so they cannot disagree about what a full feature prints (owner, 30
    November 2026). `lead` states the role the cut is chosen for: a lead's window is wider
    than a featured story's, and the same role decides the rule and the page fit.
    """
    if mode != "full":
        return None
    role = "lead" if lead else "featured"
    return choose_cut(item, cut_rule.for_role(role), words_per_minute, role=role)


def read_cost(item: ItemFacts, mode: Mode, *, cut: Any = None, words_per_minute: int = 238) -> int:
    """Whole minutes the selector reserves for what the paper will show.

    A feature with a chosen cut costs its cut, never the source's full length (owner, 30 Nov).
    Without a cut — a notice, or a pre-cut candidate — the source's stated length remains the
    estimate, so a 200-word brief does not become a one-minute feature (DK0405).
    """
    if mode == "notice":
        return 0
    if cut is not None:
        body_words = getattr(cut, "body_words", 0)
        return max(1, round(body_words / max(1, words_per_minute))) if body_words else 0
    if item.length is None or item.length.unit != "read":
        return 0
    return item.length.value
