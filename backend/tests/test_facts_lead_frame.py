"""The Ars lead of live 2026-11-16 printed its page frame. Every block below is real.

Owner's reading of the desks build (`r4-1.png`, `r4-2.png`), item "Millions of Americans are
not taking their GLP-1 drugs as prescribed": the deck was the site's own nav line, the body
opened with the section bar and a settings line, the title came back as a heading, a byline
stamp printed as prose, one photograph printed twice, the footer printed (author module,
comment count, "Most read" rail, "More from", contact links, the site's about blurb), and a
400x400 portrait of the writer was the item's picture.

At HEAD none of these rules exists (`grep -c without_furniture
backend/app/curated/facts/body.py` at 2a68571d is 0).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.contracts.facts import Picture
from app.curated.facts.body import Body, _list_removal, _one_block, cleaned, without_furniture
from app.curated.facts.body_chrome import page_chrome
from app.curated.facts.body_summary import deck
from app.curated.facts.pictures import is_author_portrait, same_photograph

ROOT_EVIDENCE = (
    Path(__file__).resolve().parents[2] / "harness-local" / "evidence" / "corpus-refetched"
)
URL = "https://arstechnica.com/health/2026/11/millions-of-americans-are-not-taking-their-glp-1-drugs-as-prescribed/"
TITLE = "Millions of Americans are not taking their GLP-1 drugs as prescribed"

#: 1. The feed's description is the page's frame, and it printed as the italic deck.
NAV_DECK = (
    f"{TITLE} - Ars Technica Skip to content Ars Technica home Sections Forum Subscribe Search"
)

#: 2. The body's opening: the section bar, a two-item bar, the settings line, the theme menu.
SECTION_BAR = ["AI", "Biz & IT", "Cars", "Culture", "Gaming", "Health", "Policy", "Science"]
FEATURE_BAR = ["Feature", "Reviews"]
SETTINGS = (
    "Forum Subscribe Story text Size Small Standard Large Width * Standard Wide Links Standard "
    "Orange * Subscribers only"
)
SIGN_IN = "Search Sign In Sign in dialog... Sign in Real-world use"

#: 3. The title as a heading, the dek, and the byline stamp.
BYLINE = "Beth Mole \u2013 Nov 13, 2026 4:59 pm | 100 ... ... ..."

#: 4. One photograph, two addresses.
PHOTO = "https://cdn.arstechnica.net/wp-content/uploads/2026/09/GettyImages-2291507729"
PHOTO_SMALL = f"{PHOTO}-640x427.jpg"
PHOTO_LARGE = f"{PHOTO}-1152x648.jpg"

#: 5. The footer.
AUTHOR_MODULE = (
    "Beth Mole Senior Health Reporter Beth Mole Senior Health Reporter Beth is Ars Technica\u2019s "
    "Senior Health Reporter. Beth has a Ph.D. in microbiology from the University of North "
    "Carolina at Chapel Hill."
)
COMMENTS = "100 Comments Comments Forum view"
MORE_FROM = "More from Ars"
CONTACT = ["Contact us", "Advertise with us", "Reprints"]
RAIL = [
    "1. Vulcan rocket fails during launch, dealing major blow to SpaceX competitors",
    "2. With Starship catch, SpaceX still shows it can dazzle the world",
    "3. FAA expands AI advice to manage air traffic congestion",
    "4. Windows 0-day dropped by disgruntled researcher",
    "5. In elephants, the resilience of communities",
]
ABOUT = (
    "Ars Technica has been separating the signal from the noise for over 25 years. With our "
    "unique combination of technical savvy and wide-ranging interest in the technological arts "
    "and sciences, Ars is the trusted source in a sea of information."
)

#: The writer's face, which must never be the item's picture.
PORTRAIT_ALT = "Photo of Beth Mole"


def blocks(*entries: dict) -> list:
    return cleaned(list(entries)).blocks


def text_block(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def list_block(items: list[str]) -> dict:
    return {"kind": "list", "items": items, "ordered": False}


def test_the_deck_is_not_the_sites_navigation_line() -> None:
    assert deck(NAV_DECK, []) is None
    assert deck("Cost and access barriers are pushing people to modified use.", []) == (
        "Cost and access barriers are pushing people to modified use."
    )


@pytest.mark.parametrize("text", [SETTINGS, SIGN_IN, BYLINE, AUTHOR_MODULE, COMMENTS, MORE_FROM])
def test_the_pages_furniture_does_not_print(text: str) -> None:
    assert page_chrome(text) is True


def test_the_section_bar_and_the_two_item_bar_are_menus() -> None:
    for items in (SECTION_BAR, FEATURE_BAR):
        block = _one_block(list_block(items))
        assert block is not None
        assert _list_removal(block, []) == "chrome"


@pytest.mark.parametrize("items", [CONTACT, ["Dashboard", "Edit Post"], RAIL])
def test_the_footers_lists_are_menus(items: list[str]) -> None:
    block = _one_block(list_block(items))
    assert block is not None
    assert _list_removal(block, []) == "chrome"


def test_a_real_list_of_places_is_still_the_article() -> None:
    block = _one_block(list_block(["Atlanta", "Austin", "NC Research Triangle", "San Francisco"]))
    assert block is not None
    assert _list_removal(block, []) is None


def test_one_photograph_in_two_sizes_is_one_picture() -> None:
    assert same_photograph(PHOTO_SMALL, PHOTO_LARGE) is True
    body = cleaned(
        [
            text_block("Copy."),
            {"kind": "image", "url": PHOTO_SMALL},
            {"kind": "image", "url": PHOTO_LARGE},
        ]
    )
    assert [block.kind for block in body.blocks] == ["paragraph", "image"]
    assert [kind for kind, _ in body.edits] == ["duplicate_picture"]


def test_the_title_and_the_sites_own_blurb_go_with_the_frame() -> None:
    """The two rules that need the item's own facts: its title and its address."""
    kept, edits = without_furniture(
        blocks(
            text_block("Copy that belongs to the story."),
            {"kind": "heading", "level": 1, "text": TITLE},
            text_block(ABOUT),
        ),
        title=TITLE,
        url=URL,
    )
    assert [block.kind for block in kept] == ["paragraph"]
    assert [kind for kind, _ in edits] == ["chrome", "chrome"]


def test_a_paragraph_that_names_another_site_is_kept() -> None:
    other = text_block("The Verge reported on the filing on Monday, and Ars Technica followed.")
    kept, edits = without_furniture(blocks(other), title=TITLE, url=URL)
    assert len(kept) == 1 and edits == []


def test_an_authors_portrait_is_not_a_picture() -> None:
    assert is_author_portrait(PORTRAIT_ALT) is True
    assert is_author_portrait("A woman using an obesity drug injection pen.") is False


def test_the_whole_lead_prints_only_its_story() -> None:
    """End to end on the escaped blocks the owner read: everything but the article goes."""
    raw = [
        text_block(NAV_DECK),
        list_block(SECTION_BAR),
        list_block(FEATURE_BAR),
        text_block(SETTINGS),
        text_block(SIGN_IN),
        {"kind": "heading", "level": 1, "text": TITLE},
        text_block("Cost and access barriers are pushing people to modified use."),
        text_block(BYLINE),
        {"kind": "image", "url": PHOTO_SMALL, "width": 640, "height": 427},
        {"kind": "image", "url": PHOTO_LARGE, "width": 1152, "height": 648},
        text_block("GLP-1 medications are everywhere these days, and the drugs are popular."),
        {"kind": "image", "url": "https://cdn.example.test/portrait.jpg", "alt": PORTRAIT_ALT},
        text_block(AUTHOR_MODULE),
        text_block(COMMENTS),
        list_block(RAIL),
        text_block(MORE_FROM),
        list_block(CONTACT),
        text_block(ABOUT),
    ]
    body = cleaned(raw)
    kept, more = without_furniture(body.blocks, title=TITLE, url=URL)
    assert [block.kind for block in kept] == ["paragraph", "image", "paragraph"]
    assert kept[0].text.startswith("Cost and access barriers")
    assert (kept[1].picture.url if kept[1].picture else "") == PHOTO_SMALL
    assert kept[2].text.startswith("GLP-1 medications are everywhere")
    assert len(body.edits) + len(more) >= 12
    assert all(isinstance(kind, str) for kind, _ in (*body.edits, *more))
    assert isinstance(body, Body)


# --- promoting the story's own photograph to the card ----------------------------------

CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "real"


def stored(day: str) -> list[dict]:
    """The corpus items of one day, from the re-captured copy when this lane has it."""
    for path in (ROOT_EVIDENCE / f"{day}-refetched.json", CORPUS / f"{day}.json"):
        if path.is_file():
            return json.loads(path.read_text())["items"]
    return []


def facts_of(item: dict):
    from app.curated.facts import build_facts
    from app.curated.facts.adapter_types import StoredVersion

    return build_facts(
        StoredVersion(
            item_id=item["item_id"],
            version_id=item.get("version_id") or item["item_id"],
            source_id=item.get("source") or "corpus",
            plugin_id=item.get("plugin") or "rss",
            type=item.get("kind") or "article",
            payload=dict(item.get("payload") or {}),
            title=item.get("title"),
            url=item.get("url"),
        )
    )


def test_a_refused_card_promotes_the_storys_own_photograph() -> None:
    """The Ars lead's card was the writer's portrait; the story's 640x427 photograph takes it."""
    items = stored("live-2026-11-16")
    item = next(
        (one for one in items if "not taking their GLP-1" in (one.get("title") or "")), None
    )
    if item is None:
        pytest.skip("this lane's re-captured corpus is not in this checkout")
    facts = facts_of(item)
    assert facts.picture is not None
    assert (facts.picture.px_w, facts.picture.px_h) == (640, 427)
    assert "GettyImages-2291507729-640x427" in (facts.picture.url or "")
    assert [block.kind for block in facts.body if block.kind == "image"] == [], (
        "one photograph prints once: the body copy goes with the card"
    )
    assert ("duplicate_picture", facts.picture.url) in [
        (edit.kind, edit.text) for edit in facts.body_edits
    ]


def test_no_qualifying_photograph_leaves_the_card_empty() -> None:
    """No picture is better than a bad one: small, tall and furniture pictures never qualify."""
    from app.curated.facts import build_facts
    from app.curated.facts.adapter_types import StoredVersion

    def card(body: list[dict]) -> Picture | None:
        found = build_facts(
            StoredVersion(
                item_id="i1",
                version_id="v1",
                source_id="s1",
                plugin_id="rss",
                type="article",
                payload={
                    "title": "A story",
                    "author": "A Writer",
                    "image": {"url": "https://cdn.test/writer.jpg", "alt": "Photo of A Writer"},
                    "body": body,
                },
                title="A story",
                url="https://cdn.test/story",
            )
        )
        return found.picture

    small = {"kind": "image", "url": "https://cdn.test/small.jpg", "width": 200, "height": 150}
    tall = {"kind": "image", "url": "https://cdn.test/tall.jpg", "width": 600, "height": 900}
    logo = {
        "kind": "image",
        "url": "https://cdn.test/x.jpg",
        "width": 800,
        "height": 400,
        "alt": "Logo",
    }
    unsized = {"kind": "image", "url": "https://cdn.test/unsized.jpg"}
    assert card([small]) is None
    assert card([tall]) is None
    assert card([logo]) is None
    assert card([unsized]) is None

    good = {"kind": "image", "url": "https://cdn.test/good.jpg", "width": 800, "height": 450}
    promoted = card([small, good])
    assert promoted is not None and (promoted.px_w, promoted.px_h) == (800, 450)


# --- picture quality: a spread needs one photograph that can hold half a page -----------


def test_a_wide_landscape_photograph_can_dominate_a_page() -> None:
    from app.curated.facts.pictures import can_dominate, sized

    wide = sized(url="https://cdn.test/a.jpg", width=1600, height=1000)
    assert wide is not None and can_dominate(wide) is True


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (640, 427),  # a column picture: too narrow for half a page
        (1200, 1800),  # a portrait: it cannot fill a half page without a crop
        (1600, 400),  # a band, not a photograph
    ],
)
def test_only_a_wide_landscape_photograph_dominates(width: int, height: int) -> None:
    from app.curated.facts.pictures import can_dominate, sized

    picture = sized(url="https://cdn.test/a.jpg", width=width, height=height)
    assert picture is not None and can_dominate(picture) is False


def test_an_unmeasured_picture_dominates_nothing() -> None:
    """The builder never guesses a measurement: no stated width, no claim."""
    from app.curated.facts.pictures import can_dominate, sized

    picture = sized(url="https://cdn.test/a.jpg")
    assert picture is not None and can_dominate(picture) is False


def test_a_soft_file_does_not_dominate_and_an_unmeasured_one_is_not_refused() -> None:
    from app.curated.facts.pictures import can_dominate, sized

    sharp = sized(url="https://cdn.test/a.jpg", width=1600, height=1000)
    assert sharp is not None
    soft = sized(url="https://cdn.test/a.jpg", width=1600, height=1000, sharpness=0.9)
    blurred = sized(url="https://cdn.test/a.jpg", width=1600, height=1000, sharpness=0.1)
    assert soft is not None and can_dominate(soft) is True
    assert blurred is not None and can_dominate(blurred) is False
