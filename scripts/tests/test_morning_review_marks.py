"""NX2: a page judged with an unknown fault says so where the reader is looking.

1 Dec's review header named seven uuid prefixes and the per-spread mark sat inside the
"Why this spread was made" disclosure, collapsed. A reviewer cannot check art they cannot see,
and a uuid is not a story.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "morning_review"))

import build  # noqa: E402  # pyrefly: ignore[missing-import]
import gallery  # noqa: E402  # pyrefly: ignore[missing-import]


def _plan() -> dict:
    return {
        "pages": [
            {"n": 1, "section": "cover", "desk": "", "primitives": []},
            {"n": 2, "section": "exhibit", "desk": "news", "primitives": []},
        ]
    }


def _missing() -> dict:
    return {
        "a4:2": [
            {
                "item": "28e5d302-d07f-4e1f-b965-d50223ecf4c6",
                "title": "The real reason your taste matters",
                "desk": "long_reads",
                "name": "The real reason your taste matters (Long reads)",
                "cause": "http-404",
            }
        ]
    }


def test_the_mark_names_the_story_and_its_desk_and_stays_out_of_the_disclosure() -> None:
    rows, _flagged, _count, marks = build.spread_rows(
        _plan(),
        {"_day": "day-2026-12-01", "_manifest": []},
        [],
        (2,),
        {},
        is_more=False,
        missing_pages=_missing(),
    )

    assert marks, "the spread carries its own warning"
    names, sentence = marks
    assert names == "p2 The real reason your taste matters (Long reads) · http-404", names
    assert "Do not judge its art." in sentence
    assert all(heading != "Picture missing" for heading, _ in rows), rows
    assert all("28e5d302" not in text for _, text in rows), "no uuid reaches the disclosure"


def test_the_rendered_spread_puts_the_mark_beside_its_title() -> None:
    exhibit = gallery.Exhibit(
        1,
        "A page + one exhibit",
        (2,),
        (gallery.Note("Why it is here", "it is the lead."),),
        (),
        False,
        "TUESDAY 01 DECEMBER 2026",
        "",
        "2026-12-01",
        "01 Dec",
        ("p2 The real reason your taste matters (News) · http-404", "that frame is empty."),
    )
    truth = gallery.Truth("2026-12-01", "before edition 1", "9f73490612", "one line")
    page = gallery.render(truth, (exhibit,), 5, static=True)

    head = page.index("<h1>A page + one exhibit</h1>")
    mark = page.index('class="mark"')
    disclosure = page.index("Why this spread was made")
    assert head < mark < disclosure, "the mark stands beside the title, not inside the disclosure"
    assert "The real reason your taste matters (News)" in page
    assert "28e5d302" not in page
