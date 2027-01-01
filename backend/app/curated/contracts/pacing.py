"""The pacing thresholds and offer facts shared by the editor and flow."""

from __future__ import annotations

import weakref

from app.curated.contracts.facts import ItemFacts, Picture, can_dominate
from app.curated.contracts.form import judge_form
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_facts import src_key as src_key

DENSE_SECTION_ITEMS = 8
TEXT_RUN_WORDS = 2600
TEXT_RUN_ARTICLES = 2

_COMMERCE: dict[int, tuple[weakref.ReferenceType[ItemFacts], bool]] = {}


def is_commerce(item: ItemFacts) -> bool:
    hit = _COMMERCE.get(id(item))
    if hit is not None and hit[0]() is item:
        return hit[1]
    answer = (
        judge_form(
            title=item.title,
            deck=item.deck,
            body=item.body,
            kind=item.kind,
            declared_form=item.form,
        ).form
        == "commerce"
    )
    if len(_COMMERCE) >= 4096:
        _COMMERCE.clear()
    _COMMERCE[id(item)] = (weakref.ref(item), answer)
    return answer


def rest_still_rank(item_id: str, item: ItemFacts) -> tuple[int, float, str] | None:
    picture: Picture | None = item.picture
    if picture is None or not (picture.url or "").strip() or not src_key(picture.url):
        return None
    if not can_dominate(picture):
        return None
    capacity = of(picture).capacity
    shape = capacity.shape
    aspect = (
        shape.aspect
        if shape is not None and shape.aspect is not None
        else capacity.px_w / capacity.px_h
        if capacity.px_w and capacity.px_h
        else _aspect_label(capacity.aspect_label)
    )
    return ((capacity.px_w or 0) * (capacity.px_h or 0), aspect, item_id)


def _aspect_label(label: str | None) -> float:
    text = (label or "").replace(" ", "")
    if ":" not in text:
        return 0.0
    width, _, height = text.partition(":")
    try:
        return float(width) / float(height) if float(height) else 0.0
    except ValueError:
        return 0.0
