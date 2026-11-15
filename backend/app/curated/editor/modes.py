"""What mode a feature prints in: full, preview or notice (design §6.2, page kit §5).

Three rules decide it, and each is the owner's:

- **A notice is an item's native form.** A video, an episode, an album and a track
  print as a notice whatever the reader chose: their "text" is not prose.
- **An excerpt is never a full article or a preview.** A source that sent a
  summary, or a paywall that withheld the text, cannot be printed as the article.
  It is a notice when it has a picture to earn room, and a rundown row otherwise.
- **`auto` prints the article in full only when it sits well.** That is measured,
  not judged: the reading time must fit the room left *and* the text must have
  enough ways in. Thresholds are `constants.WAYS_IN_WORDS` and
  `constants.SITS_WELL_MINUTES`, both provisional.
"""

from __future__ import annotations

from app.curated.contracts.common import Mode
from app.curated.contracts.editorial import Preset
from app.curated.contracts.facts import ItemFacts

from .constants import COMING_UP_KINDS, PREVIEW_MINUTES, SITS_WELL_MINUTES, WAYS_IN_WORDS

#: The body blocks that give a reader a way into a wall of text (design §6.2).
WAYS_IN_KINDS = frozenset({"heading", "quote", "image"})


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


def sits_well(item: ItemFacts, remaining_minutes: int) -> bool:
    """Whether this article may print in full (design §6.2, both conditions)."""
    if minutes(item) > min(remaining_minutes, SITS_WELL_MINUTES):
        return False
    return words(item) <= max(ways_in(item), 1) * WAYS_IN_WORDS


def can_feature(item: ItemFacts) -> bool:
    """Whether the edition may give this item room at all.

    An excerpt with no picture has no mode left: it cannot be the article, and a
    notice with no picture earns no room (design §6.2, page kit §5). It stays a
    rundown row, which is where the reader still finds it. An upcoming item is
    announced in the end panel, so it is never a feature either.
    """
    if item.kind in COMING_UP_KINDS:
        return False
    if item.text_extent == "excerpt":
        return item.picture is not None
    return True


def mode_of(item: ItemFacts, preset: Preset, *, remaining_minutes: int) -> Mode:
    """The mode this item prints in, given the room left in the sitting."""
    if item.kind != "article" or not item.body:
        return "notice"
    if item.text_extent != "full":
        return "notice"
    if preset.articles == "preview":
        return "preview"
    if preset.articles == "full":
        return "full"
    return "full" if sits_well(item, remaining_minutes) else "preview"


def read_cost(item: ItemFacts, mode: Mode) -> int:
    """How many of the sitting's reading minutes this feature spends.

    A notice spends none: it is a title, a maker and a length. Watching and
    listening time is printed apart from the sitting (design §12.5), and a preview
    spends only its opening (design §6.2), which is `PREVIEW_MINUTES`.
    """
    if mode == "notice" or item.length is None or item.length.unit != "read":
        return 0
    if mode == "preview":
        return min(PREVIEW_MINUTES, item.length.value)
    return item.length.value
