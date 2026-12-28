"""Printed word ownership keeps zero owners and the body-only filter."""

from __future__ import annotations

from app.curated.contracts.minutes import printed_words_by_item
from app.curated.contracts.page_plan import Page, Primitive, TextLine


def _page(*primitives: Primitive) -> Page:
    return Page.model_construct(n=1, role="body", section="body", primitives=list(primitives))


def _text(role="body", kind="paragraph", group="body:0", item="i1", text="one two") -> Primitive:
    return Primitive.model_construct(
        type="text",
        role=role,
        kind=kind,
        group_id=group,
        item_id=item,
        picture_item_id=None,
        lines=[TextLine(text=text, width_px=1)],
    )


def test_printed_words_by_item_keeps_zero_owners_and_body_filter() -> None:
    pages = [
        _page(
            _text(text="one two three"),
            _text(role="credit", kind="code", group="body:1", item="i2", text="ignored body"),
            _text("body", kind="paragraph", group="tail", item="i3", text="ignored tail"),
            _text(item=None, text="nobody"),
        )
    ]
    assert printed_words_by_item(pages) == {"i1": 3, "i2": 2}
    assert printed_words_by_item(pages, body_only=True) == {"i1": 3, "i2": 0}
