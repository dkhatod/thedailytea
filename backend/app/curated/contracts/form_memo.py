"""One item's printed form, read from facts alone, memoised by content and by item identity.

Split out of `contracts/form.py` (which sat at its recorded budget) so the content memo and
the item identity fast path stay one small module; `form.py` imports `form_of` back.
"""

from __future__ import annotations

import weakref

from app.curated.contracts.facts import ItemFacts

from .form import Form, judge_form

#: A bounded memo for a pure rule: many callers judge the same immutable item version.
#: `item_versions` are append-only (docs/data-model.md §4, §8), and facts are built from one
#: version (facts/build.py), so the id is stable; the content part also keeps hand-made facts
#: that reuse an id from borrowing an answer. Only the printed form is stored.
_FORM_MAX = 4096
_FORMS: dict[tuple[object, ...], Form] = {}
#: Fast path by the item object itself: the same immutable facts object asks for its form
#: many times in one editorial pass (a weak reference, so no facts are kept alive here).
_ITEM_FORMS: dict[int, tuple[weakref.ReferenceType[ItemFacts], Form]] = {}


def _form_key(item: ItemFacts) -> tuple[object, ...]:
    """The values `judge_form` reads, in a hashable form."""
    length = item.length
    return (
        item.version_id,
        item.title,
        item.deck,
        tuple((b.kind, b.text, b.words, tuple(b.items)) for b in item.body),
        item.kind,
        item.source_id,
        None if length is None else (length.value, length.unit, length.source),
        item.url,
        item.form,
    )


def form_of(item: ItemFacts) -> Form:
    """One item's form, read from facts alone, for the editor and the composer.

    Both layers read this rule: the editor refuses a commerce lead, and the composer
    names the same form on a printed row. One function keeps them from disagreeing.
    """
    hit = _ITEM_FORMS.get(id(item))
    if hit is not None and hit[0]() is item:
        return hit[1]
    key = _form_key(item)
    form = _FORMS.get(key)
    if form is None:
        form = judge_form(
            title=item.title,
            deck=item.deck,
            body=item.body,
            kind=item.kind,
            platform=item.source_id,
            length=item.length,
            url=item.url,
            declared_form=item.form,
        ).form
        if len(_FORMS) >= _FORM_MAX:
            _FORMS.clear()
        _FORMS[key] = form
    if len(_ITEM_FORMS) >= _FORM_MAX:
        _ITEM_FORMS.clear()
    _ITEM_FORMS[id(item)] = (weakref.ref(item), form)
    return form
