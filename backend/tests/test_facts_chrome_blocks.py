"""The page's own furniture, dropped from blocks that are already stored.

35 of 68 stories could not be fetched again (DK0402), so their stored bodies are the whole
page: the section bar, the text-size settings, the sign-in and comment loaders, the rights
footer, and a caption the page printed twice. At HEAD the FT lead printed all of them as
prose (`grep -c page_chrome backend/app/curated/facts/body.py` at HEAD is 0).

The blocks below are copied verbatim from `harness-local/corpus/real/live-2026-11-16.json`
(the item "Jensen Huang allies build a "war room" to get him back at Nvidia").
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.contracts.facts import BodyBlock
from app.curated.facts.body import (
    Body,
    _list_removal,
    _one_block,
    cleaned,
    without_furniture,
)
from app.curated.facts.body_chrome import page_chrome
from tests.curated_editor_fixtures import legacy_picture

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "harness-local" / "corpus" / "real"

#: The page's chrome, as the corpus stores it.
CHROME = {
    "ognav": (
        'Jensen Huang allies build a "war room" to get him back at Nvidia - Ars Technica Skip '
        "to content Ars Technica home Sections Forum Subscribe Search"
    ),
    "settings": (
        "Forum Subscribe Story text Size Small Standard Large Width * Standard Wide Links "
        "Standard Orange * Subscribers only"
    ),
    "theme": "Learn more Pin to story Theme",
    "comments": "Loading comments... Prev story Most Read",
    "rights": (
        "\u00a9 2026 The Financial Times Ltd. All rights reserved. Not to be redistributed, "
        "copied, or modified in any way."
    ),
    "digest": (
        "Posts from this author will be added to your daily email digest and your homepage feed."
    ),
    "signin": "Sign in to see your notifications or create an account to join the conversation.",
}

#: A picture's caption the page printed twice, then its own text-size bar.
CAPTION_TWICE = (
    "Nvidia's CEO Jensen Huang delivers his keystone speech ahead of Computex 2024 in Taipei on "
    "June 2, 2024. Credit: SAM YEH/AFP via Getty Images Nvidia's CEO Jensen Huang delivers his "
    "keystone speech ahead of Computex 2024 in Taipei on June 2, 2024. Credit: SAM YEH/AFP via "
    "Getty Images Text settings Story text Size Small Standard Large"
)

#: The article's own prose, which must survive.
PROSE = (
    "Jensen Huang is considering a comeback as Nvidia\u2019s chief executive, as allies in "
    "Silicon Valley pressure the company\u2019s board to reinstate him days after the tech "
    "executive resigned over reports he had affairs with a suspected Chinese spy and a "
    "subordinate."
)

#: Real one-line paragraphs from other days that the filter must keep.
REAL_LINES = [
    "This interview has been lightly edited for length and clarity.",
    "Khalil Gibran",
    "Jensen Huang\u2019s absence has left the AI industry in limbo.",
    "Work to replace old copper wire led to the FAA\u2019s ground stop",
]

#: A title the page printed as a paragraph, which is furniture however short it is.
TITLE_LINES = ["Contributing", "Most Popular"]

#: A product name is not a rail: "Qwen4-Max" is a model, and the line stays.
KEPT_MODEL_LINES = ["Qwen4-Max"]


@pytest.mark.parametrize("name", sorted(CHROME))
def test_the_pages_furniture_is_not_prose(name: str) -> None:
    assert page_chrome(CHROME[name]) is True


def test_a_sentence_the_page_printed_twice_is_a_caption() -> None:
    assert page_chrome(CAPTION_TWICE) is True


@pytest.mark.parametrize("line", TITLE_LINES)
def test_a_titles_remnant_is_not_a_paragraph(line: str) -> None:
    assert page_chrome(line) is True


@pytest.mark.parametrize("line", KEPT_MODEL_LINES)
def test_a_product_name_is_kept(line: str) -> None:
    assert page_chrome(line) is False


def test_the_article_itself_is_kept() -> None:
    assert page_chrome(PROSE) is False
    for line in REAL_LINES:
        assert page_chrome(line) is False, line


def test_a_real_list_of_places_is_kept() -> None:
    """The nav rule reads section names, not short words: a list of cities is the article."""
    block = _one_block(
        {
            "kind": "list",
            "items": ["Atlanta", "Austin", "NC Research Triangle", "San Francisco"],
            "ordered": False,
        }
    )
    assert block is not None
    assert _list_removal(block, []) is None


def test_a_contents_list_with_numbers_is_kept() -> None:
    """A table of contents repeats a page's structure and is still the article's own."""
    block = _one_block(
        {
            "kind": "list",
            "items": [
                "1Getting some Maps",
                "2Deploying to Bunny.net",
                "3Embedding the Map",
                "\u00b7Notes",
            ],
            "ordered": False,
        }
    )
    assert block is not None
    assert _list_removal(block, []) is None


#: The site menu the live day printed under a story on p. 16 (DK0411): three of the page's
#: own labels and the site's own name, stored as one list by the hnrss feed.
SITE_MENU = {"kind": "list", "items": ["Blog", "About", "Search", "Techdirt"], "ordered": False}

#: The same page's menu after a reader signs in, from the full-story capture.
ACCOUNT_MENU = {
    "kind": "list",
    "items": ["Settings", "Newsletters", "Topics you follow", "Sign out"],
    "ordered": False,
}


@pytest.mark.parametrize("raw", [SITE_MENU, ACCOUNT_MENU], ids=["site menu", "account menu"])
def test_a_page_menu_prints_none_of_its_lines(raw: dict) -> None:
    """Three of a menu's four items are the page's own labels: the list is furniture (DK0411).

    A menu is not made only of controls (the older rule): a page prints its own name in its
    own menu (`Blog About Search Techdirt`), and that one name does not make it prose.
    """
    block = _one_block(raw)
    assert block is not None
    assert _list_removal(block, []) == "chrome"


@pytest.mark.parametrize(
    "items",
    [
        ["Blogging is not journalism", "Reporting is not blogging"],
        ["Search", "and you will find the answer in the third paragraph"],
        ["Atlanta", "Austin", "NC Research Triangle", "San Francisco"],
    ],
    ids=["sentences", "one label then prose", "places"],
)
def test_a_real_list_of_words_is_kept(items: list[str]) -> None:
    """A false positive takes good copy out of the paper: only a menu of labels is refused."""
    block = _one_block({"kind": "list", "items": items, "ordered": False})
    assert block is not None
    assert _list_removal(block, []) is None


def test_the_section_bar_is_a_menu_the_first_time_it_prints() -> None:
    block = _one_block(
        {
            "kind": "list",
            "items": ["AI", "Biz & IT", "Cars", "Culture", "Gaming", "Health"],
            "ordered": False,
        }
    )
    assert block is not None
    assert _list_removal(block, []) == "chrome"


def test_the_lead_story_prints_only_its_own_words() -> None:
    """End to end on the corpus item: the furniture goes, the article stays, edits record it."""
    raw = _lead_body()
    if raw is None:
        pytest.skip("the owner's corpus is not in this checkout")
    body = cleaned(raw)
    printed = " ".join(block.text or "" for block in body.blocks if block.kind == "paragraph")
    assert "Skip to content" not in printed
    assert "Text settings" not in printed
    assert "All rights reserved" not in printed
    assert "Loading comments" not in printed
    assert "Huang is considering a comeback" in printed
    assert sum(1 for kind, _ in body.edits if kind == "chrome") >= 6


def _lead_body() -> list[dict] | None:
    path = CORPUS / "live-2026-11-16.json"
    if not path.is_file():
        return None
    doc = json.loads(path.read_text())
    for item in doc["items"]:
        if "war room" in (item.get("title") or ""):
            return (item.get("payload") or {}).get("body")
    return None


# --- the property: no day prints furniture, and clean sources lose almost nothing -------

CLEAN_SOURCES = frozenset(
    {
        "astralcodexten",
        "platformer",
        "velvetnoise",
        "switchedonpop",
        "theankler",
        "blackbirdspyplane",
    }
)


def _days() -> list[Path]:
    if not CORPUS.is_dir():
        return []
    return sorted(path for path in CORPUS.glob("*.json") if "refetched" not in path.name)


@pytest.mark.parametrize("path", _days(), ids=lambda path: path.stem)
def test_no_day_prints_page_furniture(path: Path) -> None:
    doc = json.loads(path.read_text())
    for item in doc["items"]:
        raw = (item.get("payload") or {}).get("body")
        if not isinstance(raw, list):
            continue
        for block in cleaned(raw).blocks:
            if block.kind == "paragraph":
                assert not page_chrome(block.text), f"{path.stem}: {block.text[:70]}"


@pytest.mark.parametrize("path", _days(), ids=lambda path: path.stem)
def test_a_clean_source_loses_under_five_percent(path: Path) -> None:
    doc = json.loads(path.read_text())
    before = after = 0
    for item in doc["items"]:
        if (item.get("source") or "") not in CLEAN_SOURCES:
            continue
        raw = (item.get("payload") or {}).get("body")
        if not isinstance(raw, list):
            continue
        before += sum(
            len(str(block.get("text") or " ".join(block.get("items") or [])).split())
            for block in raw
            if isinstance(block, dict)
        )
        body = cleaned(raw)
        kept, _edits = without_furniture(
            body.blocks, title=item.get("title") or "", url=item.get("url")
        )
        after += sum(block.words or 0 for block in kept)
    if not before:
        pytest.skip("no clean source on this day")
    assert (before - after) / before < 0.05


def _words(body: Body) -> int:
    return sum(block.words or 0 for block in body.blocks)


def test_a_caption_extracted_twice_prints_once() -> None:
    """A figure's alt and its figcaption can arrive as one paragraph setting it twice.

    The live desks day printed the same 17-word caption + credit twice on phone p10 and
    p13 (Direction4's sheet): the doubling is inside one paragraph block, so the page's
    own chrome rule (which needs a repeated whole sentence) missed a second copy whose
    tail carries the credit. The paper prints the caption once and says what it dropped.
    """
    one = "Remains of a Shahed drone at an exhibition. Credit: A Photographer/Getty Images"
    block = BodyBlock(kind="paragraph", text=f"{one} {one}", words=len((one + " " + one).split()))
    picture = BodyBlock(
        kind="image",
        text="",
        picture=legacy_picture(
            url="https://example.test/a.jpg", kind="photograph", px_w=1600, px_h=1000
        ),
    )
    kept, edits = without_furniture([picture, block], title="A title", url=None)
    assert [b.kind for b in kept] == ["image", "paragraph"]
    assert kept[1].text == one
    assert kept[1].words == len(one.split())
    assert edits == [("source_furniture", one)]


def test_a_writer_s_refrain_is_not_a_doubled_caption() -> None:
    """Only an EXACT half collapses: a refrain is the writer's, and it stays."""
    text = (
        "We came for the water and we stayed for the light. The town was quiet. "
        "We came back the next year and the light was still there, and the water was lower."
    )
    kept, edits = without_furniture(
        [BodyBlock(kind="paragraph", text=text, words=len(text.split()))], title="T", url=None
    )
    assert kept and kept[0].text == text
    assert edits == []
