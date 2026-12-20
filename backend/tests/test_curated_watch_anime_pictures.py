"""Watching pages draw their cover art as watch-grid cards; the Anime fallback draws covers.

The owner's visual compare of preview b3e8f25b0 against main found live-2026-11-16 a4 p27 Anime
(66 primitives / 15 items, 0 pictures) and p28/p29 Watching (2 aired episodes, 0 pictures, slack
727 and 849 px). The plan emitted no picture primitive: the Watching desk's `watch_grid` format
stated `body_shape: program`, so the Screening Room printed the type marquee and std slate rows
(no picture), and the Anime desk's chosen `page.atelier` plate stated `plate.unavailable`
because the night named no form direction, leaving the text digest as the page.

The proof reads the product composer on the real measured corpus. On live-2026-11-16 (a4 and
phone) every Watching item prints a picture from the style's `watch-grid-cell` block (260-306 px)
and no Watching page leaves more than 600 px of slack; the Anime page prints a picture for every
item that states a usable cover; and on the refetched night the atelier plate still prints
(page.atelier chosen, page.covers refused). A pictureless or refused day keeps the Screening Room
the programme tests pin.
"""

from __future__ import annotations

from functools import cache

import pytest

from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.facts import ItemFacts, refusal_of
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.probes import review
from app.curated.probes.day_source import MEASURED as CORPUS
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

pytestmark = pytest.mark.slow

FURNITURE = frozenset({"credit", "folio"})
LIVE_NIGHTS = ("live-2026-11-16", "live-2026-11-16-refetched")
ATELIER_NIGHT = "day-2026-12-01-refetched"
NIGHTS = (*LIVE_NIGHTS, ATELIER_NIGHT)
REASON = "the measured corpus is absent; harness-local/corpus/measured is not carried by a worktree"


@cache
def _night(name: str) -> tuple[dict[str, PagePlan], dict[str, ItemFacts], dict[str, DeskPlan]]:
    if any(not (CORPUS / f"{one}.json").is_file() for one in NIGHTS):
        pytest.skip(REASON)
    review.MEASURED = CORPUS
    one = one_day_edition(name, directory=CORPUS, desks=True)
    facts = {item.item_id: item for item in one.pool}
    plans = compose_plans(
        style=load_style(), editorial=one.plan, facts=facts, frames=("a4", "phone")
    ).page_plans
    desks = {desk.desk_id: desk for desk in one.plan.desks}
    return dict(plans), facts, desks


def _pages(plan: PagePlan, desk_id: str) -> list[Page]:
    return [page for page in plan.pages if page.desk == desk_id and page.role == "body"]


def _slack(page: Page, frame) -> int:
    ink = [one for one in page.primitives if one.role not in FURNITURE]
    if not ink:
        return frame.height_px
    return frame.height_px - frame.margin_bottom_px - max(one.y_px + one.h_px for one in ink)


def _source_urls(item: ItemFacts) -> set[str]:
    picture = item.picture
    assert picture is not None
    urls: set[str] = set()
    if picture.url:
        urls.add(picture.url)
    for one in picture.facts.renditions:
        if one.url:
            urls.add(one.url)
    return urls


def _item_pages(plan: PagePlan, desk_id: str, ids: list[str]) -> dict[str, set[int]]:
    seen: dict[str, set[int]] = {one: set() for one in ids}
    for page in _pages(plan, desk_id):
        for primitive in page.primitives:
            if primitive.item_id in seen:
                seen[primitive.item_id].add(page.n)
    return seen


@pytest.mark.parametrize("frame", ["a4", "phone"])
@pytest.mark.parametrize("name", LIVE_NIGHTS)
def test_watching_prints_a_watch_grid_card_picture_for_every_item(name: str, frame: str) -> None:
    plans, facts, desks = _night(name)
    plan = plans[frame]
    frame_row = next(one for one in load_style().frames if one.frame_id == frame)
    watching = desks["watching"]
    assert watching.format == "watch_grid"
    pictures = [
        one for page in _pages(plan, "watching") for one in page.primitives if one.type == "picture"
    ]
    assert len(pictures) >= len(watching.item_ids), (
        f"{name} {frame}: {len(pictures)} Watching pictures for {len(watching.item_ids)} items"
    )
    printed: set[str] = set()
    for picture in pictures:
        assert picture.item_id is not None
        printed.add(picture.item_id)
        item = facts[picture.item_id]
        assert refusal_of(item) is None, f"{name} {frame}: {picture.item_id} is refused"
        assert picture.src and picture.src in _source_urls(item), (
            f"{name} {frame}: {picture.item_id} src {picture.src!r} is not its own file"
        )
        assert 260 <= picture.w_px <= 306, (
            f"{name} {frame}: {picture.item_id} printed {picture.w_px}px, outside watch-grid-cell"
        )
        assert str(picture.group_id).startswith("rundown:desk:watching:"), picture.group_id
    assert printed == set(watching.item_ids), (
        f"{name} {frame}: Watching pictures miss {sorted(set(watching.item_ids) - printed)}"
    )
    for page in _pages(plan, "watching"):
        assert _slack(page, frame_row) <= 600, (
            f"{name} {frame} p{page.n}: Watching page leaves {_slack(page, frame_row)} px slack"
        )
        assert page.slack_px <= 600, f"{name} {frame} p{page.n}: page.slack_px is {page.slack_px}"
    print_pages = _item_pages(plan, "watching", watching.item_ids)
    for item_id, pages in print_pages.items():
        assert len(pages) == 1, (
            f"{name} {frame}: watching {item_id} prints on pages {sorted(pages)}"
        )
    templates = [one.params.get("name") for one in plan.findings if one.code == "page.template"]
    assert "card_grid" in templates, f"{name} {frame}: no card grid template printed: {templates}"


@pytest.mark.parametrize("frame", ["a4", "phone"])
@pytest.mark.parametrize("name", LIVE_NIGHTS)
def test_the_anime_fallback_prints_a_cover_for_every_item_with_a_picture(
    name: str, frame: str
) -> None:
    plans, facts, desks = _night(name)
    plan = plans[frame]
    anime = desks["anime"]
    covered = [
        one
        for one in anime.item_ids
        if one in facts
        and (picture := facts[one].picture) is not None
        and bool((picture.url or "").strip())
    ]
    assert len(covered) == 15, f"{name} {frame}: {len(covered)} Anime covers, expected 15"
    pictures = [
        (page.n, one)
        for page in _pages(plan, "anime")
        for one in page.primitives
        if one.type == "picture" and one.item_id is not None and one.item_id in anime.item_ids
    ]
    printed: set[str] = set()
    for _n, picture in pictures:
        assert picture.item_id is not None
        printed.add(picture.item_id)
        item = facts[picture.item_id]
        assert picture.src and picture.src in _source_urls(item), (
            f"{name} {frame}: Anime {picture.item_id} src {picture.src!r} is not its own file"
        )
    assert printed == set(covered), (
        f"{name} {frame}: Anime pictures miss {sorted(set(covered) - printed)}"
    )
    print_pages = _item_pages(plan, "anime", anime.item_ids)
    for item_id, pages in print_pages.items():
        assert len(pages) == 1, f"{name} {frame}: anime {item_id} prints on pages {sorted(pages)}"
    needs = [
        one
        for one in plan.findings
        if one.code == "composition.needs_unmet" and one.params.get("desk") == "anime"
    ]
    assert any(
        one.params.get("name") == "page.atelier" and one.params.get("path") == "plan.form_direction"
        for one in needs
    ), f"{name} {frame}: the atelier was not refused for a missing direction: {needs}"
    chosen = [
        one
        for one in plan.findings
        if one.code == "page.composition" and one.params.get("desk") == "anime"
    ]
    assert [one.params.get("name") for one in chosen] == ["page.covers"], chosen
    assert all(one.code != "plate.unavailable" for page in plan.pages for one in page.reasons), (
        f"{name} {frame}: the old plate.unavailable fallback came back"
    )


@pytest.mark.parametrize("frame", ["a4", "phone"])
def test_the_refetched_night_keeps_the_atelier_page(frame: str) -> None:
    plans, facts, desks = _night(ATELIER_NIGHT)
    plan = plans[frame]
    chosen = [
        one.params.get("name")
        for one in plan.findings
        if one.code == "page.composition" and one.params.get("desk") == "anime"
    ]
    assert "page.atelier" in chosen, f"{ATELIER_NIGHT} {frame}: atelier lost: {chosen}"
    assert "page.covers" not in chosen, f"{ATELIER_NIGHT} {frame}: covers fallback printed"
    atelier = [
        page
        for page in _pages(plan, "anime")
        if any(one.type == "picture" for one in page.primitives) and str(page.section) == "cover"
    ]
    assert atelier, f"{ATELIER_NIGHT} {frame}: no atelier cover page draws a picture"
    assert any(
        one.params.get("name") == "page.covers" and one.params.get("path") == "plan.form_direction"
        for one in plan.findings
        if one.code == "composition.needs_unmet"
    ), f"{ATELIER_NIGHT} {frame}: the covers fallback was not refused on the directed night"
    assert desks["anime"].item_ids, "the query desk holds no items"
    assert facts, "the query night holds no facts"


def _folio_words(page: Page) -> list[str]:
    return [
        " ".join(line.text for line in (one.lines or [])).strip()
        for one in page.primitives
        if one.role == "folio" and one.type == "text"
    ]


def _printed_item_words(page: Page, facts: dict[str, ItemFacts]) -> dict[str, set[str]]:
    printed: dict[str, set[str]] = {}
    for one in page.primitives:
        if one.type != "text" or not one.item_id or one.item_id not in facts:
            continue
        words = " / ".join(line.text for line in (one.lines or [])).strip()
        printed.setdefault(one.item_id, set()).add(words)
    return printed


@pytest.mark.parametrize("frame", ["a4", "phone"])
@pytest.mark.parametrize("name", LIVE_NIGHTS)
def test_each_composed_desk_page_names_its_owner_in_the_folio(name: str, frame: str) -> None:
    plans, _facts, desks = _night(name)
    plan = plans[frame]
    for desk_id in ("anime", "watching", "youtube"):
        pages = _pages(plan, desk_id)
        assert pages, f"{name} {frame}: {desk_id} composed no body page"
        for page in pages:
            words = _folio_words(page)
            assert len(words) >= 3, (
                f"{name} {frame} p{page.n}: folio lacks a section label: {words}"
            )
            expected = desks[desk_id].name
            assert words[2].casefold() == expected.casefold(), (
                f"{name} {frame} p{page.n} desk={desk_id}: folio says {words[2]!r}, "
                f"expected page owner {expected!r}"
            )


@pytest.mark.parametrize("frame", ["a4", "phone"])
@pytest.mark.parametrize("name", LIVE_NIGHTS)
def test_repeated_titles_and_episodes_are_visibly_distinguished(name: str, frame: str) -> None:
    plans, facts, _desks = _night(name)
    plan = plans[frame]
    for desk_id in ("anime", "watching"):
        for page in _pages(plan, desk_id):
            printed = _printed_item_words(page, facts)
            by_title: dict[str, list[str]] = {}
            for item_id in printed:
                title = (facts[item_id].title or "").strip().casefold()
                if title:
                    by_title.setdefault(title, []).append(item_id)
            for item_id in printed:
                item = facts[item_id]
                if item.kind != "episode" or item.episode is None:
                    continue
                words = " ".join(sorted(printed[item_id]))
                assert str(item.episode) in words or "Episode" in words, (
                    f"{name} {frame} p{page.n}: episode {item_id} shows no episode marker: {words}"
                )
            for title, ids in by_title.items():
                if len(ids) < 2:
                    continue
                shapes = {frozenset(printed[item_id]) for item_id in ids}
                assert len(shapes) == len(ids), (
                    f"{name} {frame} p{page.n}: distinct items {sorted(ids)} share title "
                    f"{title!r} with identical visible words"
                )
