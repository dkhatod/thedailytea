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
- **A feature earns its room.** An item under `constants.FEATURE_MINIMUM_MINUTES`
  of reading is not a full feature at all: it prints a preview when the source
  sent more than the opening, and it is a rundown line when it did not. The rule
  runs before the reader's setting, because a one-minute item printed in full is
  the thing that made a real edition 23 pages long (DK0378, 16 November 2026).
"""

from __future__ import annotations

from app.curated.contracts.common import Mode
from app.curated.contracts.editorial import (
    Preset,
    printed_minutes,
)
from app.curated.contracts.facts import ItemFacts

from .constants import (
    COMING_UP_KINDS,
    FEATURE_MINIMUM_MINUTES,
    PREVIEW_MINIMUM_MINUTES,
    PREVIEW_MINUTES,
    SITS_WELL_MINUTES,
    WAYS_IN_WORDS,
)

#: The composed text classes that count as reading (owner ruling 23 Nov): headline,
#: standfirst and body. Folios, running heads, kickers, bylines, sources and page
#: numbers are furniture and never enter an edition minute.
COUNTED_ROLES = frozenset({"title", "heading", "body"})

#: The body blocks that give a reader a way into a wall of text (design §6.2).
WAYS_IN_KINDS = frozenset({"heading", "quote", "image"})


def preview_words(item: ItemFacts, preview_paragraphs: int) -> int:
    """The words the preview really prints, from the same cut the flow uses.

    A preview keeps leading paragraphs only: the first heading, quote or picture ends
    the opening. When the body opens with no paragraph, the cut still prints that first
    block, so the estimator prices what prints. Flow keeps the fit scale's lever and
    later reports the words it really printed, so the settled cost is priced from them
    (ruling of 22 November, ADR amendment 10 §1).
    """
    if preview_paragraphs <= 0:
        return 0
    leading = 0
    for block in item.body:
        if block.kind != "paragraph":
            break
        leading += 1
    count = max(1, min(preview_paragraphs, leading))
    return sum(block.words or 0 for block in item.body[:count])


def printed_words(
    item: ItemFacts,
    mode: Mode,
    preview_paragraphs: int,
) -> int:
    """The words this item puts on the page in its slot (owner decision 26).

    A feature contributes the words its mode really prints: its own headline and line
    plus the body blocks the mode keeps. A row or a notice contributes its headline
    and line only; the article behind it is not in the reader's hand. Body words are
    the counted facts, never a re-read of the source text.
    """
    line = len(item.title.split()) + len((item.deck or "").split())
    if mode == "full":
        body = words(item)
    elif mode == "preview":
        body = preview_words(item, preview_paragraphs)
    else:
        body = 0
    return line + body


def printed_cost(
    item: ItemFacts,
    mode: Mode,
    words_per_minute: int,
    *,
    preview_paragraphs: int = 3,
) -> float:
    """What this item spends of the sitting, from the words its mode prints."""
    if mode == "notice" or item.length is None or item.length.unit != "read":
        return 0.0
    body = preview_words(item, preview_paragraphs) if mode == "preview" else words(item)
    return printed_minutes(body, words_per_minute)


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


def enough_to_read(item: ItemFacts) -> bool:
    """Whether the item holds enough reading to be a full feature at all.

    A reading item under `FEATURE_MINIMUM_MINUTES` is a brief, not a feature: it
    is the crumbs that filled a 60-minute edition with 14 features (DK0378). Only
    reading is measured, so a video or a track keeps its notice: its length is
    watching time, and a notice costs the sitting no minutes.
    """
    if item.kind != "article" or item.length is None or item.length.unit != "read":
        return True
    return item.length.value >= FEATURE_MINIMUM_MINUTES


def more_to_read(item: ItemFacts) -> bool:
    """Whether the source sent more than the preview prints (design §6.2).

    Two facts, and both must hold: the item holds back at least
    `constants.PREVIEW_MINIMUM_MINUTES` of reading, so the preview's own sentence
    ("N minutes more") is true, and its body is more than one paragraph, so there
    is an opening to break at. An item that fails either is a rundown line.
    """
    if minutes(item) <= PREVIEW_MINIMUM_MINUTES:
        return False
    return sum(1 for block in item.body if (block.words or 0) > 0) > 1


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


def can_feature(item: ItemFacts) -> bool:
    """Whether the edition may give this item room at all.

    A printable item still has to earn a feature: under the floor it needs more to
    read than a preview prints, or it is a line in the rundown (`_one_brief` keeps
    one feature for a day where nothing clears the floor). An item with an impossible
    length is never a feature at all, so not even that one feature can be it.
    """
    if not may_print(item) or not can_trust_length(item):
        return False
    if not enough_to_read(item):
        return more_to_read(item)
    return True


def mode_of(item: ItemFacts, preset: Preset, *, remaining_minutes: int) -> Mode:
    """The mode this item prints in, given the room left in the sitting."""
    if item.unrecoverable is not None or item.kind != "article" or not item.body:
        return "notice"
    if item.text_extent != "full":
        return "notice"
    if not enough_to_read(item):
        return "preview"
    if preset.articles == "preview":
        return "preview"
    if preset.articles == "full":
        return "full"
    return "full" if sits_well(item, remaining_minutes) else "preview"


def read_cost(
    item: ItemFacts,
    mode: Mode,
    *,
    words_per_minute: int = 238,
    preview_paragraphs: int = 3,
) -> int:
    """Whole minutes the selector reserves for an item, not what the ledger prints.

    The source's stated length is the estimate's reservation: a preview claims at most
    `PREVIEW_MINUTES`. Pricing a 200-word brief at `ceil(words / 238)` would reserve one
    minute for it, so 49 briefs would each become a feature and break the cast of equals
    (DK0405). The exact printed cost lives in the ledger; this budget never prints.
    """
    if mode == "notice" or item.length is None or item.length.unit != "read":
        return 0
    if mode == "preview":
        return min(PREVIEW_MINUTES, item.length.value)
    return item.length.value
