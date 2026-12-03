"""A page exists only when it prints something (ADR-0128).

The engine inserted pages to honour a desk's `page_cap` before it knew what would fill them
(`flow/desk_forms.py::_budgeted`), and a desk that poured into fewer pages kept the surplus. On
the real paper edition 6 that was pages 15 and 16 (`desk: youtube`, 0 blocks, 0 refs) plus two
more body pages with no block, in a 20-page book — the material was never asked.
"""

from __future__ import annotations

from app.curated.contracts.page_plan import Page
from app.curated.flow.ground import pages_that_print


def page(n: int, *, primitives: int = 1, role: str = "body", desk: str = "") -> Page:
    return Page(
        n=n,
        role=role,  # type: ignore[arg-type]
        desk=desk,
        slack_px=0,
        primitives=[
            {"type": "rule", "role": "rule", "x_px": 0, "y_px": 0, "w_px": 10, "h_px": 1}
            for _ in range(primitives)
        ],
    )


def test_a_page_with_no_block_is_not_printed() -> None:
    kept, dropped = pages_that_print([page(1), page(2, primitives=0, desk="youtube"), page(3)])
    assert [one.n for one in kept] == [1, 3]
    assert len(dropped) == 1
    assert dropped[0].code == "page.dropped_empty"
    assert dropped[0].params == {"page": 2, "desk": "youtube", "role": "body"}


def test_a_paper_whose_every_page_prints_is_untouched() -> None:
    kept, dropped = pages_that_print([page(1), page(2)])
    assert [one.n for one in kept] == [1, 2]
    assert dropped == []


def test_the_cover_and_the_colophon_are_printed_when_they_hold_something() -> None:
    """Furniture is deliberate: it is dropped for the same reason as any page — printing nothing."""
    kept, _dropped = pages_that_print(
        [
            page(1, role="cover"),
            page(2, primitives=0, role="colophon"),
            page(3, role="colophon"),
        ]
    )
    assert [one.role for one in kept] == ["cover", "colophon"]
