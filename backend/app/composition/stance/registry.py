"""The closed sets a stance may name: the page archetypes, the devices, the short-edition cut.

These are not a stance's voice; they are what the *paper* can print, and a stance chooses from
them. They live here, apart from the `Stance` model and apart from the file format, because both
read them and neither owns them: the loader refuses a name that is not here, a page renderer asks
which roles exist, and adding an archetype is a deliberate act in one place.

A stance may permit a device that no renderer draws yet. The registry records what the paper can
print, not what today's renderer happens to implement; refusing an unimplemented device here would
mean editing every stance file when a renderer lands, which is data churn for a code fact.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

# The seven page archetypes and what earns each (docs/paper-pages.md). F2 owns their furniture and
# refusals; naming them here is what lets a stance say which pages it may print, and lets the
# loader refuse a page that does not exist.
ARCHETYPES: Final[Mapping[str, str]] = {
    "front": "page one: one lead, a deck, a rail of the day, at most one figure",
    "feature": "a read that deserves a page, with a plate or a pull quote",
    "reading": "a continuation with enough text to hold the measure",
    "catch-up": "two or more stories in flight, continuations only",
    "briefs": "five or more short items, or a digest",
    "department": "a block with a media scope: tiles, a count, one line of context",
    "close": "the last page: an end mark, what was spent, what was held",
}

# The closed set of devices a page may carry. A banker (F3) may offer only these; a stance decides
# which of them this paper's voice will use.
DEVICES: Final[Mapping[str, str]] = {
    "band": "the reversed band that carries one sentence",
    "placard_index": "the placard index at the foot: what else is on the sheet",
    "pull_quote": "a sentence from the story set across the measure",
    "statistic": "one figure the story states, lifted out with its unit",
    "margin_note": "a note in the outer margin, beside the text it serves",
    "picture": "a photograph inside the measure",
    "plate": "a photograph that fills the measure",
    "photo_essay": "a page whose reading is its pictures",
    "cover_rack": "a rack of small covers, for a day of many sources",
}

# The stance file has two gesture keys, `gestures_up_to_6_pages` and `gestures_up_to_16`, so where
# a short edition becomes a long one is part of the file format, not a per-stance setting.
SHORT_EDITION_PAGES: Final = 6
