from __future__ import annotations

from collections.abc import Iterable

from app.curated.contracts.faces import HOUSE_SCOPE
from app.curated.contracts.page_plan import NativeFace
from app.curated.contracts.style import Style
from app.curated.typeset import native_face as product
from app.curated.typeset.native_face import SOURCES


class NativeFaceCache:
    def __init__(self) -> None:
        self._cuts: dict[tuple[str, str, str, int], NativeFace | None] = {}

    def __call__(
        self, style: Style, titles: Iterable[str | None], scope: str = HOUSE_SCOPE
    ) -> NativeFace | None:
        listed = list(titles)
        current = product.native_face
        key = (scope, product.extra_glyphs(listed), style.model_dump_json(), id(current))
        if key not in self._cuts:
            self._cuts[key] = current(style, listed, scope=scope)
        return self._cuts[key]

    def clear(self) -> None:
        self._cuts.clear()


uncached_native_face = product.native_face

__all__ = ["SOURCES", "NativeFaceCache", "uncached_native_face"]
