"""The fixture desk a wall test hands the composer: a desk of pictures, its row, and its items.

One factory per thing, so a test names the rule it checks. Two modules import these
(`test_curated_proof_sheet.py` for the sheet, `test_curated_desk_forms.py` for the forms and the
wall), which is why the desk rows and the item builder live here and not inside one of them: a
second consumer must be able to state its own wall row without a Python line naming it.

The style is the house style plus the fixture desk, so a test that prints a wall proves the
engine reads a row — never that a desk was added to the product.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

from app.curated.contracts.blocks import Picture
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.contracts.style import Style
from app.curated.styles import style_document
from tests.curated_editor_fixtures import facts
from tests.curated_picture_fixtures import stated_picture

#: One 320x180 mqdefault still: the size every warm-cache YouTube still states.
STILL_URL = "https://i.ytimg.com/vi/fixture/mqdefault.jpg"


def still(**capacity_changes: Any) -> Picture:
    """The 320x180 mqdefault still, its capacity changed only where a test asks."""
    return stated_picture(
        url=STILL_URL,
        kind="video still",
        capacity=PictureCapacity(px_w=320, px_h=180).model_copy(update=capacity_changes),
    )


#: A desk of pictures: the house row's values, and nothing that names it in code.
CLIPS_DESK: dict[str, Any] = {
    "id": "clips",
    "name": "Clips",
    "format": "watch_channels",
    "position": 20,
    "claim": [{"path": "facts.kind", "op": "eq", "value": "video"}],
    "stock": True,
    "look": "watch",
    "section": "clips",
    "continuation": True,
    "plane": "plane.watch",
}

#: The same desk of pictures, but its remainder is a wall sized by running time.
WALLED_DESK: dict[str, Any] = {
    **CLIPS_DESK,
    "form": "wall",
    "wall": {
        "weight": "facts.length",
        "floor_px": {"a4": 160, "phone": 120},
        "mullion_px": 3,
    },
}

#: The feature page and the wall on two pages of one desk: the budget a stated form draws on.
FORM_DESK: dict[str, Any] = {
    **WALLED_DESK,
    "page_cap": 2,
    "feature": {
        "plane": "plane.watch",
        "kicker": "feature.kicker",
        "strip_floor_px": {"a4": 120, "phone": 96},
    },
}

#: The second consumer: a board of pictures sized by the copy's own length, two pages of wall.
MOODBOARD_DESK: dict[str, Any] = {
    "id": "moodboard",
    "name": "Moodboard",
    "format": "watch_grid",
    "position": 21,
    "claim": [{"path": "facts.kind", "op": "eq", "value": "article"}],
    "stock": True,
    "look": "watch",
    "section": "moodboard",
    "continuation": True,
    "plane": "plane.watch",
    "form": "wall",
    "page_cap": 3,
    "wall": {
        "weight": "facts.words",
        "floor_px": {"a4": 160, "phone": 120},
        "mullion_px": 3,
        "pages": 2,
    },
}


def walled_style(*desks: dict[str, Any]) -> Style:
    """The house style plus the walled desk, which prints a wall only when its row says so."""
    document = copy.deepcopy(style_document())
    for desk in desks or (WALLED_DESK,):
        document["desks"].append(copy.deepcopy(desk))
    return Style.model_validate(document)


def videos(
    count: int,
    *,
    desk_claim: str = "video",
    minutes: Sequence[int] | None = None,
    words: Sequence[int] | None = None,
) -> list[ItemFacts]:
    """`count` items of one desk, each with a stated length and a 320x180 still."""
    out = []
    for index in range(count):
        item = facts(
            f"v{index}",
            kind=desk_claim,
            title=f"Frame {index} of the tape, a title long enough to wrap",
            minutes=(minutes[index] if minutes else 3 + index),
            words=(words[index] if words else 200),
            source="src1",
            creator=f"Channel {index % 3}",
            outlet="YouTube",
        )
        out.append(item.model_copy(update={"picture": still()}))
    return out
