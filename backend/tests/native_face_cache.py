"""Cached native-face cuts for the face tests.

A cut parses and subsets the 3 MB source (~5-10 s here); the face witnesses ask
for the same cut several times. Cache by the product's own key (style, scope,
glyph set) so every distinct cut, refusal and plan path still calls the real
function; this module also gives `plan_assemble` the same cached callable
because `page_plan` calls it by name.
"""

from __future__ import annotations

from collections.abc import Iterable

from app.curated.contracts.faces import HOUSE_SCOPE
from app.curated.contracts.page_plan import NativeFace
from app.curated.contracts.style import Style
from app.curated.flow import plan_assemble
from app.curated.typeset.native_face import SOURCES, extra_glyphs
from app.curated.typeset.native_face import native_face as _cut

_CUTS: dict[tuple[str, str, str], NativeFace | None] = {}


def native_face(
    style: Style, titles: Iterable[str | None], scope: str = HOUSE_SCOPE
) -> NativeFace | None:
    """The real cut, memoised on the glyph set it produces."""
    listed = list(titles)
    key = (scope, extra_glyphs(listed), style.model_dump_json())
    if key not in _CUTS:
        _CUTS[key] = _cut(style, listed, scope=scope)
    return _CUTS[key]


plan_assemble.native_face = native_face

__all__ = ["SOURCES", "native_face"]
