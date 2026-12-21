"""No desk page is letterhead-only: a page carrying only its furniture is not a page.

The owner saw live-2026-11-16 a4 p27 / phone p52: an Anime digest page carrying only the paper
name, page number and desk label (3 folio primitives, zero items). The chosen `page.atelier`
plate stated `plate.unavailable` (the night gave the desk no form direction) and the drawer
replaced the page's own content with the empty plate; on a4 the desk's items disappeared with it.
The proof: every body page carries a non-furniture primitive, and the Anime desk either prints
its items on a4 and phone or has no page when the desk holds no items.
"""

from __future__ import annotations

from functools import cache

import pytest

from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.probes.day_source import MEASURED as CORPUS
from tests.night_compose_shared import night_frames

pytestmark = pytest.mark.slow

FURNITURE = frozenset({"credit", "folio"})

NIGHTS = ("live-2026-11-16", "live-2026-11-16-refetched")

REASON = "the measured corpus is absent; harness-local/corpus/measured is not carried by a worktree"


@cache
def _night(name: str) -> tuple[dict[str, PagePlan], dict[str, ItemFacts], dict[str, DeskPlan]]:
    if any(not (CORPUS / f"{one}.json").is_file() for one in NIGHTS):
        pytest.skip(REASON)
    return night_frames(name)


@pytest.mark.parametrize("frame", ["a4", "phone"])
@pytest.mark.parametrize("name", NIGHTS)
def test_no_body_page_is_letterhead_only(name: str, frame: str) -> None:
    plans, _facts, _desks = _night(name)
    plan = plans[frame]
    empty = [
        (page.n, page.desk, page.section, [one.role for one in page.primitives])
        for page in plan.pages
        if page.role == "body" and all(one.role in FURNITURE for one in page.primitives)
    ]
    assert not empty, f"{name} {frame}: letterhead-only pages: {empty}"


@pytest.mark.parametrize("frame", ["a4", "phone"])
@pytest.mark.parametrize("name", NIGHTS)
def test_the_anime_desk_prints_its_items_or_has_no_page(name: str, frame: str) -> None:
    plans, _facts, desks = _night(name)
    anime = desks["anime"]
    pages = [page for page in plans[frame].pages if page.desk == "anime"]
    if not anime.item_ids:
        assert not pages, f"{name} {frame}: empty desk printed pages {[page.n for page in pages]}"
        return
    assert pages, f"{name} {frame}: Anime holds {len(anime.item_ids)} items and has no page"
    for page in pages:
        assert any(one.item_id in anime.item_ids for one in page.primitives), (
            f"{name} {frame} p{page.n}: Anime page carries no item "
            f"({len(page.primitives)} primitives)"
        )
