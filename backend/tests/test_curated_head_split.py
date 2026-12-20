"""An oversized head is cut between items, never through one (the 2 Dec phone p28 orphan).

The News suite's head ran past a phone page, so `head_pages` cut it at a text line. The last
row's credit ("12 min to watch") landed alone on the next page with its rule. Parts that share a
group are one item: when the item fits a page, the cut moves above it.
"""

from __future__ import annotations

from typing import Literal

from app.curated.flow.block_parts import Part
from app.curated.flow.head_split import head_pages


def _part(
    group: str,
    y: int,
    h: int,
    kind: Literal["marks", "picture", "rows", "rule", "shape", "text"] = "rule",
) -> Part:
    return Part(
        type=kind,
        role="credit",
        tone="ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=100,
        height_px=h,
        y_px=y,
        group_id=group,
    )


def _row(group: str, top: int) -> list[Part]:
    return [_part(group, top, 60), _part(group, top + 60, 30), _part(group, top + 90, 18)]


def test_a_row_the_page_cannot_finish_moves_whole_to_the_next_page() -> None:
    rows = [*_row("rundown:a", 0), *_row("rundown:b", 120), *_row("rundown:c", 240)]
    # A page of 350 px would cut row c (240..348) at 350 - fine; of 300 px it would cut inside c.
    pages = list(head_pages(rows, 300, 300))
    assert [{p.group_id for p in page} for page, _ in pages] == [
        {"rundown:a", "rundown:b"},
        {"rundown:c"},
    ]


def test_an_item_taller_than_a_page_is_still_cut() -> None:
    tall = [_part("rundown:z", 0, 200), _part("rundown:z", 200, 200)]
    assert len(list(head_pages(tall, 300, 300))) == 2
