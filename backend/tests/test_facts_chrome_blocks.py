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
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.facts.body import (
    Body,
    _list_removal,
    _one_block,
    cleaned,
    without_furniture,
)
from app.curated.facts.body_chrome import page_chrome
from app.curated.facts.body_summary import BRIEF_LABELS
from app.curated.probes.review import CORPUS
from tests.curated_picture_fixtures import stated_picture

ROOT = Path(__file__).resolve().parents[2]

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
        picture=stated_picture(
            url="https://example.test/a.jpg",
            kind="photograph",
            capacity=PictureCapacity(px_w=1600, px_h=1000),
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


# --- the page's words welded to the writer's: cut the words, never the sentence ---------
#
# A fetched page writes its controls and its newsletter line inside the article's own
# paragraph (`<div>` runs, no `<p>`), so the words arrive welded: "...public trust.Posts
# from this author will be added to your daily email digest...Thirty minutes outside
# Atlanta". `page_chrome` convicts the whole paragraph, and dropping it takes the writer's
# sentences with it (measured on the Ars Mercedes body: "Mercedes-Benz provided flights
# from Washington, DC..." went with a "Learn more Minimize to nav" control).

WELDED_DISCLOSURE = (
    "Learn more Minimize to nav Mercedes-Benz provided flights from Washington, DC, to San "
    "Francisco, and accommodation so Ars could try its new driver assistance systems. Ars "
    "does not accept paid editorial content."
)

WELDED_NEWSLETTER = (
    "Inside the Friday the 13th telecommunications breakdown that stranded 1.5 million "
    "flyers, and the chaotic briefings that fueled conspiracy theories instead of public "
    "trust.Posts from this author will be added to your daily email digest and your "
    "homepage feed.Thirty minutes outside Atlanta, the pilot got on the intercom to "
    "announce that something was wrong."
)


def _paragraph(text: str) -> dict[str, object]:
    return {"kind": "paragraph", "text": text}


def _printed_paragraphs(raw: list[dict[str, object]]) -> list[str]:
    return [block.text or "" for block in cleaned(raw).blocks if block.kind == "paragraph"]


def test_a_welded_page_control_leaves_the_writers_disclosure() -> None:
    """The control goes; the disclosure it was welded to is the writer's, and stays."""
    printed = _printed_paragraphs([_paragraph(WELDED_DISCLOSURE)])
    assert printed == [
        "Mercedes-Benz provided flights from Washington, DC, to San Francisco, and "
        "accommodation so Ars could try its new driver assistance systems. Ars does not "
        "accept paid editorial content."
    ]
    body = cleaned([_paragraph(WELDED_DISCLOSURE)])
    assert body.edits == (("chrome", "Learn more Minimize to nav"),)


def test_a_newsletter_line_between_two_sentences_is_cut() -> None:
    """The Verge's digest line, welded: both author sentences print, the line does not."""
    printed = _printed_paragraphs([_paragraph(WELDED_NEWSLETTER)])
    assert len(printed) == 1
    text = printed[0]
    assert "fueled conspiracy theories instead of public trust." in text
    assert "Thirty minutes outside Atlanta, the pilot got on the intercom" in text
    assert "daily email digest" not in text
    assert "homepage feed" not in text


def test_the_writers_own_sentence_about_subscribing_is_kept() -> None:
    """A sentence that is *about* the machinery is the writer's own, and it stays."""
    for line in (
        "Substack, in particular, pisses me off because it forces authors to write in the "
        "most strict plaintext I've ever seen.",
        "This is The Stepback, a weekly newsletter breaking down one essential story from "
        "the tech world.",
    ):
        assert _printed_paragraphs([_paragraph(line)]) == [line]


def test_a_source_s_sentence_printed_twice_prints_once() -> None:
    """The page printed the same caption sentence twice; the writer wrote it once."""
    one = (
        "The main instrument display gives you a good idea of what the car perceives around "
        "it. Note the green wheel icon in the top right\u2014the As on either side mean "
        "hands-free mode."
    )
    printed = _printed_paragraphs([_paragraph(f"{one} {one} Credit: Jonathan Gitlin")])
    assert printed == [f"{one} Credit: Jonathan Gitlin"]


def test_a_writers_short_refrain_is_not_a_doubled_sentence() -> None:
    """A refrain is the writer's: only a whole sentence of eight words or more collapses."""
    text = "The road goes on. The road goes on. And then it stops."
    assert _printed_paragraphs([_paragraph(text)]) == [text]


def test_a_page_written_in_divs_keeps_its_paragraph_breaks() -> None:
    """The Verge writes one `<div>` per paragraph with no space between; they are two.

    Before the block-level flush the SDK welded the run into one paragraph, so the page's
    digest line landed in the middle of the writer's sentences and the whole paragraph
    was furniture.
    """
    from thedailytea_sdk.blocks import html_to_blocks

    raw = html_to_blocks(
        "<div><div>The city woke to sirens, and the airport closed its western runway "
        "for the morning.</div>"
        "<div>Posts from this author will be added to your daily email digest and your "
        "homepage feed.</div>"
        "<div>Thirty minutes outside Atlanta, the pilot got on the intercom to announce "
        "that something was wrong.</div></div>"
    )
    assert [block["text"] for block in raw] == [
        "The city woke to sirens, and the airport closed its western runway for the morning.",
        "Posts from this author will be added to your daily email digest and your homepage feed.",
        "Thirty minutes outside Atlanta, the pilot got on the intercom to announce that "
        "something was wrong.",
    ]
    printed = _printed_paragraphs(raw)
    assert printed == [
        "The city woke to sirens, and the airport closed its western runway for the morning.",
        "Thirty minutes outside Atlanta, the pilot got on the intercom to announce that "
        "something was wrong.",
    ]


def test_a_div_inside_a_list_item_does_not_split_the_item() -> None:
    """A list item is one item whatever divs it holds."""
    from thedailytea_sdk.blocks import html_to_blocks

    raw = html_to_blocks("<ul><li><div>Atlanta</div></li><li><div>Austin</div></li></ul>")
    assert [(block["kind"], block.get("items")) for block in raw] == [
        ("list", ["Atlanta", "Austin"])
    ]


def test_a_caption_printed_twice_is_not_rescued_by_a_cut() -> None:
    """The cut must not turn a page's doubled caption into a paragraph of the paper.

    Measured on the stored Ars Mercedes body: the figure's words twice, then the page's
    text-size bar. The bar is cut, and the doubled words are still the page's, so the block
    goes whole — the picture's own caption is the harvest's job (`body_pictures`), not a
    paragraph's.
    """
    caption = (
        "Mercedes' new point-to-point driving assist was quite at home on the chaotic streets "
        "of San Francisco."
    )
    block = f"{caption} Credit: Mercedes-Benz {caption} Credit: Mercedes-Benz Text settings"
    assert _printed_paragraphs([_paragraph(block)]) == []


# --- the page's pointer to the rest of the story (BRIEF-FX2 §1) -------------------
#
# A feed that carries a teaser prints the last line as the page's own instruction to
# leave ("Read the full story at The Verge."). It is a whole paragraph, one sentence, so
# the excising cut (`facts.chrome_cut._page_sentence`) never examined it: it needs a
# second sentence to have something left. 11 paragraphs a day printed it on each of the
# four measured nights.

#: The pointer as the four nights state it, one shape.
POINTER = "Read the full story at The Verge."

#: A writer's paragraph that *mentions* a pointer label inside real prose (substack,
#: 1 December 2026, verbatim). Every word of it is the writer's.
MENTIONING = (
    "On sabbatical, with entire days available, I kept myself busy. I volunteered, "
    "freelanced, taught, read more than I had in years. On paper, the days were full, but at "
    "some point I began joking that I missed creating shareholder value. The joke was "
    "partially absurd and partially true. What I mostly missed was a reliable sense of "
    "contribution, working with others toward something larger than myself"
)

#: A writer's paragraph whose second sentence only mentions the label (rss, 1 December).
MENTIONING_SECOND = (
    "You can read more about this answer here. But in short, this tool checks that the "
    "theorem stated in a trusted file and the theorem proved via untrusted imports are "
    "identical, and that only the axioms of mathematics are used in the proof."
)


def test_a_one_sentence_pointer_paragraph_is_the_page_s() -> None:
    """The feed's teaser line prints nowhere, and the body says what it dropped."""
    assert _printed_paragraphs([_paragraph(POINTER)]) == []
    assert cleaned([_paragraph(POINTER)]).edits == (("chrome", POINTER),)


def test_the_page_s_pointer_prints_nowhere_on_a_stored_day() -> None:
    """The whole stored night, through the engine: not one pointer paragraph survives.

    The rule is a property of the shape, not of the one line: the four measured nights
    state it 11 times each, and a fifth day tests it without editing this file.
    """
    nights = sorted((ROOT / "harness-local" / "corpus" / "nightly").glob("day-*.json"))
    if not nights:
        pytest.skip("the private nights are not in this clone")
    for path in nights:
        doc = json.loads(path.read_text())
        printed: list[str] = []
        for item in doc["items"]:
            for block in cleaned((item.get("payload") or {}).get("body")).blocks:
                if block.kind == "paragraph" and block.text and _pointer_shaped(block.text):
                    printed.append(block.text[:90])
        assert printed == [], f"{path.stem}: {printed[:2]}"


def _pointer_shaped(text: str) -> bool:
    """A printed paragraph of one sentence that opens with a pointer label and ends.

    Stated as a reader reads the shape, not as the rule reads it: the nights print
    "Read the full story at The Verge." (one sentence, a full stop, seven words). The
    colon lines the rule spares ("Read more about US intervention in Venezuela:") end
    where their list begins, so they are not this shape.
    """
    flat = " ".join(text.split())
    low = flat.casefold()
    return (
        any(low.startswith(f"{label} ") for label in BRIEF_LABELS)
        and len(flat.split()) <= 20
        and flat.endswith(".")
    )


def test_a_writer_s_paragraph_that_mentions_a_label_keeps_its_words() -> None:
    """The falsifier: a sentence that merely *says* the words is the writer's, and stays.

    Three real paragraphs, and the line a page prints before a list of links: a pointer
    ends the sentence it prints, so a colon ("Read more about US intervention in
    Venezuela:") is a pointer whose content is still to come — the writer's list, not the
    page's instruction to leave.
    """
    for line in (MENTIONING, MENTIONING_SECOND, "Read more about US intervention in Venezuela:"):
        assert _printed_paragraphs([_paragraph(line)]) == [line]


def test_a_writer_s_tease_is_not_the_page_s_pointer() -> None:
    """The falsifier the corpus found: a pointer-shaped *sentence* inside a paragraph stays.

    Measured on the 1 December night, eight items, The Ankler's own paragraph: the
    newsletter teases its reader with a sentence shaped like the page's pointer, and the
    first version of this rule cut it (it was read as a page sentence). The pointer is the
    page's *paragraph*, printed as a line of its own; a writer's sentence is the writer's.
    """
    text = (
        "But heyyy, Hollywood, the shows must go on! And Team Ankler took the stage at two "
        "standout events this week that were all about great storytelling \u2014 first, on "
        "Wednesday, our Prestige Junkie Live screening and Q&A with the stars and showrunner "
        "of Prime Video\u2019s Spider-Noir, hosted by Christopher Rosen; and then, on Friday "
        "evening, YouTube\u2019s FYC-palooza, where Katey Rich \u2014 introduced by Janice Min "
        "\u2014 sat down with top creators Brittany Broski, Kareem Rahma, Julian Shapiro-Barnum "
        "and Cleo Abram. Read more about both happenings in Prestige Junkie this week as Emmy "
        "campaigning heats up."
    )
    assert _printed_paragraphs([_paragraph(text)]) == [text]


def test_a_sentence_that_names_where_to_go_is_not_a_pointer() -> None:
    """The destination is a name: an instruction with no name after it is the writer's.

    "Read more books this year." is advice, not a link; the label names where the story
    continues and nothing else ("at The Verge", "on example.com", "here").
    """
    for line in ("Read more books this year.", "Read more, and think about it."):
        assert _printed_paragraphs([_paragraph(line)]) == [line]


def test_a_writer_s_one_sentence_that_compares_is_not_a_pointer() -> None:
    """The falsifier the corpus cannot state: a writer's short paragraph that compares.

    Every mention of a label in the four stored nights sits inside a longer paragraph, so
    a whole-paragraph rule cuts none of them. This sentence is the shape the rule would
    still cut: one sentence, seven words, opens with "read more", and names a capital
    "I". A pointer names where the story continues, so the destination follows a word of
    place ("at", "on", "here"); "than" compares, and nothing follows it to point at.
    """
    line = "Read more than I had in years."
    assert _printed_paragraphs([_paragraph(line)]) == [line]


def test_a_page_pointer_names_its_place_with_a_word_of_place() -> None:
    """The page's own shapes, each convicted: a place, an address, or the link's pronoun."""
    for line in (
        "Read more at The Verge.",
        "Continue reading on example.com.",
        "Read more here.",
    ):
        assert _printed_paragraphs([_paragraph(line)]) == []


# --- a source's link row and its address (FX4) -----------------------------------
#
# The rows below are copied verbatim from the Show HN: OpenTodo story's stored body
# (`harness-local/corpus/measured/day-2026-11-28.json`, item 141e0c72-2171-41ce-af3a-3f6bd9df3c67):
# the page prints its control bar and its addresses as paragraphs of their own, and the story's
# own sentences must survive them.

ROW = "Try the demo · Install · Docs · Website"
ADDRESSES = ("docs/openapi.json", "open-todo.app", "/api/v1/openapi.json")
SENTENCE = (
    "OpenTodo is a free, open-source to-do app you run on your own server or have hosted for you."
)
WELDED_ROW = f"{SENTENCE} {ROW}"


@pytest.mark.parametrize("row", (ROW, *ADDRESSES))
def test_a_source_s_link_row_is_not_prose(row: str) -> None:
    """The page's control bar and its addresses are furniture, not the writer's words."""
    assert page_chrome(row) is True


def test_a_sentence_before_a_link_row_keeps_its_words() -> None:
    """The row goes; the sentence the page welded it to is the writer's, and it stays."""
    printed = _printed_paragraphs([_paragraph(WELDED_ROW)])
    assert printed == [SENTENCE]
    assert cleaned([_paragraph(WELDED_ROW)]).edits == (("chrome", ROW),)


@pytest.mark.parametrize("row", (ROW, *ADDRESSES))
def test_a_row_carried_whole_prints_nothing(row: str) -> None:
    assert _printed_paragraphs([_paragraph(row)]) == []


def test_a_writer_s_sentence_that_names_an_address_keeps_its_words() -> None:
    """An address inside a sentence is the writer's: only a paragraph that *is* one is cut."""
    for line in (
        "Every server describes its API at docs/openapi.json (OpenAPI 3.1, from the code).",
        "The same pages are in docs/openapi.json, an asset of every release.",
    ):
        assert page_chrome(line) is False, line
        assert _printed_paragraphs([_paragraph(line)]) == [line]


def test_a_writer_s_list_of_places_to_run_it_is_kept() -> None:
    """A list the writer built is not a control bar: every part has to be a known label."""
    line = (
        "Ways to run it: PikaPods (hosted, no server needed) · Docker · Umbrel (coming soon) · "
        "Unraid · Home Assistant · Kubernetes (Helm) · Single binary"
    )
    assert page_chrome(line) is False
    assert _printed_paragraphs([_paragraph(line)]) == [line]


def test_a_row_never_opens_inside_a_sentence() -> None:
    """A row is cut at a sentence's edge: a bar of labels mid-sentence is the writer's."""
    line = "The bar reads Install · Docs · Website and nothing else on the page."
    assert page_chrome(line) is False


def test_a_row_is_read_from_the_data_file() -> None:
    """One vocabulary, in a file: the same row with a label the table does not name stays."""
    from app.curated.contracts.chrome_labels import ChromeLabels
    from app.curated.facts.chrome_vocab import load_labels, row_span

    table = load_labels()
    assert row_span(ROW, table) == (0, len(ROW))
    narrower = ChromeLabels.model_validate({**table.model_dump(), "labels": ("install", "docs")})
    assert row_span(ROW, narrower) is None


def test_a_file_name_is_not_a_host() -> None:
    """A host is printed in lower case; a mixed-case token with an unknown extension stays.

    Measured on the five days: the one paragraph this rule would newly cut is `Jack.cab`, a
    file in a disc's listing — the writer's own material, not the page's address. A file name
    whose extension the table names (`MANUAL.TXT`) is the ruling's other half and does go.
    """
    for line in ("Jack.cab", "WINUDF.EXE"):
        assert page_chrome(line) is False, line
    for line in ("open-todo.app", "MANUAL.TXT", "docs/openapi.json"):
        assert page_chrome(line) is True, line
