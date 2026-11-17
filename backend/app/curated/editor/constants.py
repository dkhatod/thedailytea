"""Every number the editor uses, in one place.

Design §7.3 asks for a selector a later decision model can replace. A model can
only be swapped for a rule whose numbers are visible, so no weight, threshold or
sitting lives beside the code that uses it: they all live here, with the sentence
that justifies each one. A number without a reason in this file is a number
nobody can review.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import Preset
from app.curated.contracts.facts import ItemKind

#: The three sittings, in reading minutes (owner, plan §8.0: "5, 20 and 60").
SITTING_MINUTES: Mapping[str, int] = {"short": 5, "medium": 20, "long": 60}

#: How many **reading** features a sitting fills with its minutes. The mockup's own
#: plans are the evidence: the five-minute edition features 2 items, the long
#: editions 5 to 10. "Medium" is interpolated and is the first number to revisit
#: with real days.
FEATURES_PER_SITTING: Mapping[str, int] = {"short": 2, "medium": 5, "long": 10}

#: How many **notices** a sitting gives room to (owner, plan §8.0 "Features and
#: notices"). A notice costs no minutes, so it needs a count of its own: without
#: one, a watching day fills every slot with videos and the sitting has no text.
NOTICES_PER_SITTING: Mapping[str, int] = {"short": 1, "medium": 2, "long": 4}

#: A catch-up reader wants more rundown than features, so both quotas are halved
#: (rounded up, and never below one of each).
CATCH_UP_FEATURE_SHARE = 0.5

#: What each signal is worth (design §7.2). A favourite outranks everything,
#: because the owner says it is what they reach for first; continuity is memory
#: of a series the reader follows; freshness peaks at a today item and decays;
#: rarity is small, because it says the source is unusual, not the item.
POINTS: Mapping[str, int] = {
    "favourite": 40,
    "continuity": 35,
    "freshness": 20,
    "rarity": 12,
    "fit": 10,
}

#: Freshness loses this much per day of age, and is worth nothing after
#: `FRESHNESS_DAYS`, which is the same window the carry-over rule uses.
FRESHNESS_STEP = 4
FRESHNESS_DAYS = 5

#: Variety: after a pick, another item from the same source and another item of
#: the same kind are worth less, so one publication cannot fill the edition.
VARIETY_PENALTY_SOURCE = 15
VARIETY_PENALTY_KIND = 8

#: An article is "fast" at or under this many minutes, and "slow" above it. This
#: is the tempo band of design §2 (fast front, slow middle, fast back).
FAST_MINUTES = 5

#: "Sits well" (design §6.2): the reading time fits the room left **and** the text
#: has enough ways in. A wall of text is one way in per `WAYS_IN_WORDS` words or
#: worse; one heading, picture or quote per this many words is enough to break it.
#: Provisional: calibrate on real days at step 5, and never expose it as a setting.
WAYS_IN_WORDS = 300

#: What a preview costs the sitting, provisionally. A preview prints the opening and then says
#: "12 minutes more" (design §6.2), so it does not spend the article's whole
#: length. The editor cannot know how many paragraphs the composer prints, so the
#: opening is priced at one fixed small cost and the composer works within it.
PREVIEW_MINUTES = 2

#: Nothing longer than this prints in full, however roomy the sitting. An article
#: this long is what the reader view is for (design §6.2).
SITS_WELL_MINUTES = 15

#: The least reading time that earns a full feature. A shorter item is a brief:
#: the paper gives it a preview when the source sent more text than the opening,
#: and a rundown line when it did not (`modes.can_feature`). Provisional, and the
#: owner's figure to change: on the real days it is what separates an article from
#: a one-paragraph post (DK0378, 16 November 2026: a 60-minute Weekend featured 9
#: full items, 8 of them under three minutes, for 22 of its 60 minutes).
FEATURE_MINIMUM_MINUTES = 3

#: The least a preview must hold back for its own sentence to be true: it prints the
#: opening and says how much remains, so an item with less than this much left is a
#: rundown line (`modes.more_to_read`). Two guards stand here, and the numbers are
#: read together: below the feature floor an item is a preview or a row, and below
#: this it is a row. With the values set as they are the second guard can never
#: fire, which is the point — a crumb earns no head whichever number moves. It is
#: named because a later model must see it, and because lowering the feature floor
#: must not bring a one-minute preview back. Provisional (owner, 16 November 2026).
PREVIEW_MINIMUM_MINUTES = 2

#: The least reading time that may take the cover. A cover is a promise that there
#: is something to sit down with, so the lead below this is the longest thing the
#: day has instead (`order.choose_lead`). Provisional, like the feature floor:
#: four minutes is the first reading a reader would call a piece.
LEAD_MINIMUM_MINUTES = 4

#: Carry-over (owner, plan §8.0): an item this many days old may be featured once,
#: if the paper never featured it and the reader never opened it.
CARRY_OVER_DAYS = 7

#: How many items may travel beside their feature (page kit §5 "pairing").
PAIRING_ITEMS = 2

#: A source's publishing cadence, as a band of days between its items, and the
#: words the rarity reason prints ("{who} publishes about {every}"). The cadence is
#: only ever stated from a measured history; a pool of one day cannot measure it.
RARITY_BANDS: tuple[tuple[int, str], ...] = (
    (1, "every day"),
    (3, "a few times a week"),
    (10, "once a week"),
    (20, "twice a month"),
)
RARITY_SLOWEST = "once a month"

#: How many briefs one briefing desk lists, and how many a sitting's share allows.
#: A briefing is a quick format: its briefs are a column of short lines a reader scans, so
#: the count, not the sitting's minutes, is what makes the desk long. Measured on
#: `live-2026-11-16-refetched-desks`: News alone planned 49 briefs and 35 of a 48-minute
#: sitting, and the paper printed 37 A4 pages. Ten briefs is the owner's "about 8-12", and
#: a one-minute brief is what a share of minutes buys at the least; the rest print as that
#: desk's "N more" line, so every item stays reachable and none is printed twice.
BRIEFS_PER_DESK = 10

#: How many rows the rundown lists, in total across its groups. The rest prints as one
#: line per source ("BBC News, 31 more"), so a paper that arrives with 300 items is not
#: 68 pages long (measured: live-2026-11-16, DK0380). Provisional, and measured rather
#: than derived: on the nopictures day 12 rows fill one a4 rundown page, so two pages is
#: 24. The alternative — deriving it from the style's row height — couples the editor to
#: a look, and the plan says the editor knows no pixels.
RUNDOWN_ROWS = 24

#: How the rundown groups items (page kit §4 "To read", "To watch", "To listen").
RUNDOWN_GROUPS: Mapping[str, tuple[ItemKind, ...]] = {
    "read": ("article", "event"),
    "watch": ("video", "episode"),
    "listen": ("album", "track", "podcast"),
}
GROUP_ORDER: tuple[str, ...] = ("read", "watch", "listen")

#: The kinds that print in the end panel's "Coming up", not in the rundown.
COMING_UP_KINDS: tuple[ItemKind, ...] = ("upcoming",)

#: The three named presets (design §6) and the paper's default. The owner chose
#: Weekend as the default for now (plan §8.0), so a new reader gets a good paper
#: without touching a setting.
PRESETS: Mapping[str, Preset] = {
    "Morning tea": Preset(time="short", lean="catch up", articles="preview", medium="screen"),
    "Weekend": Preset(time="long", lean="read", articles="auto", medium="screen"),
    "Print": Preset(time="long", lean="read", articles="full", medium="print"),
}
DEFAULT_PRESET = "Weekend"
