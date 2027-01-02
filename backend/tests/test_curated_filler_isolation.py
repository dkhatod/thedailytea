"""The page filler's state: another pour starts from the edition's claims, not its pages."""

from __future__ import annotations

from typing import cast

from app.curated.flow.column_items import src_key
from app.curated.flow.compose_page import PageFiller
from app.curated.flow.paging_seam import _filler_state, _restore_filler
from app.curated.flow.route_item_pages import fresh_sections
from app.curated.flow.section_types import Section
from tests.test_curated_compose_page import ROOM_PX, _filler, _pool


def _pour_pictures(filler: PageFiller) -> list[str]:
    """Every picture file a filler draws in one pour, in page order."""
    keys: list[str] = []
    while not filler.done:
        page = filler.next(ROOM_PX)
        assert page is not None
        keys.extend(src_key(part.src) for part in page.parts if part.type == "picture" and part.src)
    return keys


def test_a_fresh_pour_does_not_inherit_the_stills_an_earlier_pour_drew() -> None:
    """Another pour of the same department starts from the edition's claims, not its pages.

    The recipe pass re-pours the built sections after the first pour consumed them. A fresh
    filler seeded with the edition's pre-pour claims (the cover) must draw the department's
    stills again; the first pour's page stills are not edition claims.
    """
    pool = _pool(12)
    claimed = pool["i0"].picture
    assert claimed is not None and claimed.url
    cover_key = src_key(claimed.url)
    filler = _filler(list(pool), pool=pool)
    filler.drawn.add(cover_key)
    section = Section(name="watching", section_id="watching", items=(), pages=filler)
    first = _pour_pictures(filler)
    assert first, "the first pour draws pictures"
    assert cover_key not in first, "the claimed cover still is never drawn by the department"
    registry = set(filler.drawn)
    fresh = fresh_sections((section,))
    clone = cast(PageFiller, fresh[0].pages)
    assert clone is not filler
    assert clone.drawn == {cover_key}, "the fresh pour starts from the pre-pour claim only"
    second = _pour_pictures(clone)
    assert second == first, "the second pour draws the department's pictures again"
    assert cover_key not in second, "the retained cover still stays claimed"
    assert filler.drawn == registry, "re-pouring the copy leaves the first pour's registry alone"


def test_restoring_a_filler_does_not_clear_its_registry_in_place() -> None:
    """The reserve trial restores a copy without clearing a registry another reader holds."""
    filler = _filler([f"i{index}" for index in range(5)])
    shared = filler.drawn
    shared.add("https://example.test/retained.jpg")
    state = _filler_state(filler)
    filler.drawn.add("https://example.test/trial.jpg")
    filler.fill_lines["i0"] = 2
    _restore_filler(filler, state)
    assert filler.drawn is not shared, "the restored copy owns a fresh registry"
    assert filler.drawn == {"https://example.test/retained.jpg"}
    assert "https://example.test/retained.jpg" in shared, "restoring did not clear the old set"
    assert filler.fill_lines == {}, "restoring resets the copied line counts"
