"""A fetched page prints its article's pictures, not its rail of other stories' cards.

Live 2026-11-16 (DK0402): a 5-block The Verge story came back as 36 blocks, 23 of them
the pictures of the page's "Most Popular" rail — each file twice, once per crop query —
plus the writer's 36 px avatar. The paper drew eight of them to an A4 page for five
words of text, eleven times.

The extractor already answers the question: with `include_images=True` it names the
pictures it kept. These tests pin that its answer decides, and that its silence does not.
"""

from __future__ import annotations

from thedailytea_sdk.blocks import html_to_blocks
from thedailytea_sdk.feedparse import _picture_belongs, _picture_keys, article_blocks

PAGE = """<!doctype html><html><head><title>Glasses</title></head><body>
<nav><a href="/">Home</a><a href="/tech">Tech</a></nav>
<article>
<h1>The company's smart glasses are coming together</h1>
<p>The company's Siri-powered eyewear is set to be announced at its developer conference
next year, people familiar with the plan said on Monday.</p>
<figure><img src="/pictures/glasses-main.jpg?crop=0%2C0%2C100%2C100&w=2400"
 alt="A pair of smart glasses on a table"><figcaption>The glasses, last year.</figcaption></figure>
<p>Key to their success will be the rebuilt voice assistant, which is adding fine-grained
control over apps that the older one could not reach, the people said.</p>
<p>The prototypes are running a pared-down system, and the company plans to ship them
before the end of next year, according to two people who asked not to be named.</p>
</article>
<div class="content-cards">
<div class="content-card"><img src="/pictures/other-story.jpg?crop=16.6%2C0%2C66.6%2C100&amp;w=2400"
 alt="Another story's headline"><a href="/other">Another story's headline</a></div>
<div class="content-card"><img src="/pictures/other-story.jpg?crop=0%2C0%2C100%2C100&amp;w=2400"
 alt="Another story's headline"><a href="/other">Another story's headline</a></div>
<div class="content-card"><img src="https://cdn.example.test/pictures/third-story.jpg?w=2400"
 alt="A third story's headline"><a href="/third">A third story's headline</a></div>
</div>
<footer><p>© Example.</p></footer></body></html>"""


def pictures(blocks: list[dict[str, object]]) -> list[str]:
    return [str(block["url"]) for block in blocks if block["kind"] == "image"]


def test_a_page_keeps_only_the_pictures_its_extract_names() -> None:
    """The extract names the article's photograph; the rail's three copies are dropped."""
    blocks = article_blocks(PAGE, url="https://example.test/tech/glasses", page=True)
    assert pictures(blocks) == ["/pictures/glasses-main.jpg?crop=0%2C0%2C100%2C100&w=2400"]
    assert any(block["kind"] == "paragraph" for block in blocks)


def test_the_same_file_under_two_queries_is_one_address() -> None:
    """A card's picture is the same photograph twice, once per crop: the path decides."""
    assert _picture_keys('<img src="https://cdn.test/a/b.jpg?crop=1,0,2,100">') == {"a/b.jpg"}
    assert _picture_keys('<img src="/a/b.jpg?w=2400">') == {"a/b.jpg"}


def test_when_the_extract_names_no_picture_every_picture_stays() -> None:
    """Negative control: silence is not a no (a five-picture Substack body extracts none)."""
    block: dict[str, object] = {"kind": "image", "url": "https://cdn.test/a/photo.jpg"}
    assert _picture_belongs(block, set()) is True


def test_a_page_with_no_extract_keeps_the_conversions_blocks() -> None:
    """A fragment short enough not to be a page is never trimmed by a picture list."""
    short = '<p>Copy.</p><img src="https://cdn.test/a/photo.jpg">'
    assert pictures(article_blocks(short)) == ["https://cdn.test/a/photo.jpg"]
    assert len(html_to_blocks(short)) == 2
