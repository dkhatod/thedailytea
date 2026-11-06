"""The feed HTML-to-blocks converter (ADR-0010). No network.

It moved from the RSS plugin into the SDK (`app.plugins.feedparse`,
docs/adr/0043) unchanged; these tests did not change with it.
"""

from __future__ import annotations

import pytest

from app.plugins import feedparse


@pytest.fixture(scope="module")
def rss():
    return feedparse


def test_paragraph(rss) -> None:
    assert rss.html_to_blocks("<p>Hello <b>world</b></p>") == [
        {"kind": "paragraph", "text": "Hello world"}
    ]


def test_headings(rss) -> None:
    assert rss.html_to_blocks("<h2>Section</h2><p>text</p>") == [
        {"kind": "heading", "level": 2, "text": "Section"},
        {"kind": "paragraph", "text": "text"},
    ]


def test_image_with_alt(rss) -> None:
    assert rss.html_to_blocks(
        '<p>a</p><figure><img src="https://x.test/y.png" alt="pic"></figure>'
    ) == [
        {"kind": "paragraph", "text": "a"},
        {"kind": "image", "url": "https://x.test/y.png", "alt": "pic"},
    ]


def test_lists_ordered_and_nested_flatten(rss) -> None:
    assert rss.html_to_blocks("<ol><li>one<ul><li>sub</li></ul></li><li>two</li></ol>") == [
        {"kind": "list", "ordered": True, "items": ["one", "sub", "two"]}
    ]


def test_quote_and_code(rss) -> None:
    assert rss.html_to_blocks(
        "<blockquote><p>quoted</p></blockquote><pre>def x():\n    return 1</pre>"
    ) == [
        {"kind": "quote", "text": "quoted"},
        {"kind": "code", "text": "def x():\n    return 1"},
    ]


def test_link_text_kept_url_dropped(rss) -> None:
    assert rss.html_to_blocks('<p>see <a href="https://t.co/x">this tweet</a></p>') == [
        {"kind": "paragraph", "text": "see this tweet"}
    ]


def test_entities_decoded(rss) -> None:
    assert rss.html_to_blocks("<p>Tom &amp; Jerry</p>") == [
        {"kind": "paragraph", "text": "Tom & Jerry"}
    ]


def test_malformed_html_does_not_raise(rss) -> None:
    assert rss.html_to_blocks("<p>unclosed <b>bold & amp") == [
        {"kind": "paragraph", "text": "unclosed bold & amp"}
    ]


def test_empty_and_wrapper_only(rss) -> None:
    assert rss.html_to_blocks("") == []
    assert rss.html_to_blocks("<div><section></section></div>") == []


def test_transparent_wrappers(rss) -> None:
    assert rss.html_to_blocks("<div><section><p>text</p></section></div>") == [
        {"kind": "paragraph", "text": "text"}
    ]


# --- Boilerplate removal (Trafilatura) --------------------------------------

_PAGE = """
<html><body>
  <nav><a href="/">Home</a><a href="/about">About</a></nav>
  <div class="promo">Get 20% off. Subscribe now to our newsletter!</div>
  <article>
    <h2>1 - Sacred margins</h2>
    <p>The first place I like to hit up whenever I come back to New York is a
       little wetlands tucked beside the Howard Beach A station.</p>
    <p>I saw these wetlands last week, when I returned to my native soil.</p>
    <figure><img src="https://x.test/marsh.jpg" alt="marsh"></figure>
  </article>
  <div class="share">Share this post. Give a gift subscription.</div>
  <footer>Copyright 2026</footer>
</body></html>
"""


def test_article_blocks_drops_the_page_around_the_story(rss) -> None:
    blocks = rss.article_blocks(_PAGE)
    text = " ".join(str(block.get("text", "")) for block in blocks)
    assert "Sacred margins" in text
    assert "Howard Beach" in text
    for noise in ("Subscribe", "gift subscription", "Share this post", "Copyright", "About"):
        assert noise not in text, f"{noise!r} should not reach the reader"
    assert any(block["kind"] == "image" for block in blocks)


def test_article_blocks_keeps_every_picture_the_extractor_drops(rss) -> None:
    """A picture is never boilerplate.

    A real Substack body of five images came back from the extractor with none:
    its image handling is not a reason to lose a photo, so the plain conversion
    keeps the pictures and the extraction only decides which text belongs.
    """
    body = "".join(
        f"<p>{'word ' * 40} paragraph {index}.</p>"
        f'<figure><img src="https://x.test/photo-{index}.jpg" alt="photo {index}"></figure>'
        for index in range(3)
    )
    page = (
        "<html><body><nav>Home About</nav>"
        f"<article>{body}</article>"
        "<div>Subscribe now. Give a gift subscription.</div></body></html>"
    )
    blocks = rss.article_blocks(page)
    images = [block["url"] for block in blocks if block["kind"] == "image"]
    assert images == [
        "https://x.test/photo-0.jpg",
        "https://x.test/photo-1.jpg",
        "https://x.test/photo-2.jpg",
    ]
    text = " ".join(str(block.get("text", "")) for block in blocks)
    assert "paragraph 2" in text
    assert "Subscribe now" not in text


def test_article_blocks_keeps_a_paragraph_the_extractor_rewrapped(rss) -> None:
    # A punchline the extractor re-wraps must not vanish from the story.
    quote = (
        "\u201cAn essential component is the constant feeling that you\u2019re left behind.\u201d"
    )
    page = (
        "<html><body><article>"
        "<p>" + "The story runs long enough to read as an article, " * 8 + "</p>"
        f"<p>{quote}</p>"
        "</article></body></html>"
    )
    blocks = rss.article_blocks(page)
    assert any("left behind" in str(block.get("text", "")) for block in blocks)


def test_a_title_set_entirely_in_bold_becomes_a_subhead(rss) -> None:
    # Newsletters write section titles as a bold paragraph. A subhead is a
    # heading block, so the page can set it apart instead of printing a wall.
    blocks = rss.html_to_blocks(
        "<p><strong>1 &#8212; Sacred margins</strong></p><p>Body copy follows.</p>"
        "<p><strong>Has it struck you</strong> that this sentence is mostly not bold?</p>"
    )
    assert blocks[0] == {"kind": "heading", "level": 3, "text": "1 \u2014 Sacred margins"}
    assert blocks[1]["kind"] == "paragraph"
    assert blocks[2]["kind"] == "paragraph"


def test_article_blocks_falls_back_when_there_is_no_article(rss) -> None:
    # A body the extractor cannot isolate still prints, rather than vanishing.
    assert rss.article_blocks("<p>Hello <b>world</b></p>") == [
        {"kind": "paragraph", "text": "Hello world"}
    ]
    assert rss.article_blocks("") == []


# --- Image policy ------------------------------------------------------------


def test_belong_treats_images_as_undecided(rss) -> None:
    # Images are not decided by text membership: the image policy is their gate,
    # so a promo-strip banner must not ride the text filter through unexamined.
    assert rss._belongs({"kind": "image", "url": "https://x.test/a.png"}, "the article") is None


def test_two_adjacent_images_do_not_support_each_other(rss) -> None:
    # A pair of banners is not an article: images inside a run are not
    # editorial support, so a run with no copy next to it goes away.
    assert (
        rss.article_blocks('<img src="https://x.test/a.png"><img src="https://x.test/b.png">') == []
    )


def test_image_run_survives_with_adjacent_prose(rss) -> None:
    blocks = rss.article_blocks(
        "<p>Before the pair.</p>"
        '<img src="https://x.test/a.png"><img src="https://x.test/b.png">'
        "<p>After the pair.</p>"
    )
    assert [block["url"] for block in blocks if block["kind"] == "image"] == [
        "https://x.test/a.png",
        "https://x.test/b.png",
    ]


# --- Card image -------------------------------------------------------------

_BANNER_PAGE = """
<html><body>
  <div class="sponsor"><img src="https://x.test/sponsor-banner.png"></div>
  <div class="promo">A message from our sponsors. Acme gives 20% off.</div>
  <article>
    <h2>1 - Sacred margins</h2>
    <p>The first place I like to hit up whenever I come back to New York is a
       little wetlands tucked beside the Howard Beach A station.</p>
    <p>I saw these wetlands last week, when I returned to my native soil.</p>
    <figure><img src="https://x.test/marsh.jpg" alt="marsh"></figure>
    <p>The trail loops around the marsh and back to the station.</p>
  </article>
  <footer>Copyright 2026</footer>
</body></html>
"""


def _rss_body(content: str) -> bytes:
    document = (
        '<?xml version="1.0"?><rss version="2.0" '
        'xmlns:content="http://purl.org/rss/1.0/modules/content/">'
        "<channel><item><title>Post</title>"
        "<link>https://card.test/p/1</link><guid>card-1</guid>"
        "<content:encoded><![CDATA[" + content + "]]></content:encoded>"
        "</item></channel></rss>"
    )
    return document.encode()


def test_sponsor_banner_first_image_is_not_the_card_image(rss) -> None:
    # The banner survives cleaning (it sits next to the article's first
    # heading), but it is not the card image: the described editorial photo is.
    item = rss.parse_feed(_rss_body(_BANNER_PAGE))[0]
    body = item["payload"]["body"]
    assert body[0]["kind"] == "image" and body[0]["url"].endswith("sponsor-banner.png")
    assert item["payload"]["image"] == {"url": "https://x.test/marsh.jpg", "alt": "marsh"}


def test_ad_scored_image_with_alt_is_skipped(rss) -> None:
    page = (
        "<html><body><article>"
        '<img src="https://x.test/banner.png" alt="Sponsored by Acme">'
        "<h2>Story</h2>" + "<p>" + "The story runs long enough to read as an article, " * 8 + "</p>"
        '<img src="https://x.test/marsh.jpg" alt="marsh">'
        "</article></body></html>"
    )
    item = rss.parse_feed(_rss_body(page))[0]
    assert item["payload"]["image"] == {"url": "https://x.test/marsh.jpg", "alt": "marsh"}


def test_lead_image_without_alt_falls_back_to_first(rss) -> None:
    assert (
        rss._lead_image([{"kind": "image", "url": "a"}, {"kind": "image", "url": "b"}])["url"]
        == "a"
    )
    assert (
        rss._lead_image(
            [{"kind": "image", "url": "a", "alt": "Sponsored by X"}, {"kind": "image", "url": "b"}]
        )["url"]
        == "b"
    )
    assert (
        rss._lead_image(
            [
                {"kind": "image", "url": "a"},
                {"kind": "image", "url": "b", "alt": "marsh"},
            ]
        )["url"]
        == "b"
    )
    assert rss._lead_image([]) is None


def test_summary_from_blocks_reads_first_readable_block(rss) -> None:
    assert (
        rss._summary_from_blocks(
            [{"kind": "paragraph", "text": "First words."}, {"kind": "paragraph", "text": "Later."}]
        )
        == "First words."
    )
    assert rss._summary_from_blocks([{"kind": "code", "text": "x = 1"}]) == ""
    assert (
        rss._summary_from_blocks([{"kind": "list", "ordered": False, "items": ["one", "two"]}])
        == "one two"
    )


# --- Marker pruning ---------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "A message from our sponsors",
        "Before our sponsor",
        "Now a word from our sponsor",
        "A word from our sponsor",
        "This post is supported by",
        "Affiliate link",
        "Affiliate links",
        "Promo code",
        "Promo code: SAVE20",
        "Advertisement",
    ],
)
def test_ad_marker_recognises_short_label_forms(rss, text: str) -> None:
    assert rss._is_ad_marker({"kind": "paragraph", "text": text})


@pytest.mark.parametrize(
    "text",
    [
        # In prose, a mention of a promo code is not a label: the match is
        # anchored to the opening of the block.
        "We added affiliate links to the store page.",
        # A marker is a label, not prose: the short-text cap still applies.
        "A message from our sponsors, this time an unusually long one that runs "
        "well past the limit that keeps this list from catching ordinary prose.",
    ],
)
def test_ad_marker_does_not_fire_inside_prose(rss, text: str) -> None:
    assert not rss._is_ad_marker({"kind": "paragraph", "text": text})


def test_now_a_word_from_our_sponsor_is_pruned(rss) -> None:
    # Short body: the extractor is skipped, but the policy engine still runs.
    blocks = rss.article_blocks(
        "<p>Now a word from our sponsor.</p>"
        "<p>Acme has a deal for you today.</p>"
        "<h2>Notes</h2>"
        "<p>The wetland story resumes here.</p>"
    )
    text = " ".join(str(block.get("text", "")) for block in blocks)
    assert "Acme" not in text
    assert "resumes here" in text


def test_short_body_still_runs_the_policy_engine(rss) -> None:
    # Below the extraction threshold the page is an article, but a short post
    # can still open with a sponsor block.
    blocks = rss.article_blocks(
        "<p>A message from our sponsors.</p>"
        "<p>Acme gives you 20% off.</p>"
        "<h2>Notes</h2>"
        "<p>The first place I like is a wetlands.</p>"
    )
    text = " ".join(str(block.get("text", "")) for block in blocks)
    assert "Acme" not in text
    assert "wetlands" in text


# --- List membership ---------------------------------------------------------


def test_list_belongs_only_if_a_majority_of_items_match(rss) -> None:
    article = "the quick brown fox jumps over the lazy dog near the water"
    list_block = {
        "kind": "list",
        "ordered": False,
        "items": ["the quick brown fox jumps over the lazy dog", "zzz qqq vvv"],
    }
    assert rss._belongs(list_block, article) is False  # one of two: no majority
    three = dict(
        list_block,
        items=[
            "the quick brown fox jumps over the lazy dog",
            "zzz qqq vvv",
            "the quick brown fox jumps over the lazy dog",
        ],
    )
    assert rss._belongs(three, article) is True  # two of three: majority
    single = dict(list_block, items=["the quick brown fox jumps over the lazy dog"])
    assert rss._belongs(single, article) is True
    assert rss._belongs({"kind": "list", "ordered": False, "items": ["zzz qqq"]}, article) is False


def test_one_matching_item_does_not_smuggle_a_promo_list(rss) -> None:
    # A list the extractor found no majority of drops out with its page.
    page = (
        "<html><body><article>"
        "<p>" + "The story runs long enough to read as an article, " * 8 + "</p>"
        "</article>"
        "<ul><li>The story runs long enough to read as an article,</li>"
        "<li>Give a gift subscription to a friend.</li></ul>"
        "</body></html>"
    )
    blocks = rss.article_blocks(page)
    assert not any(block["kind"] == "list" for block in blocks)
    assert any(
        "long enough" in str(block.get("text", ""))
        for block in blocks
        if block["kind"] == "paragraph"
    )


# --- with_body_html: an item rebuilt from a fuller copy (ADR-0044) ---------------


def _preview_item(rss):
    items = rss.parse_feed(
        b"<rss version='2.0' xmlns:content='http://purl.org/rss/1.0/modules/content/'>"
        b"<channel><title>T</title><item><title>Post</title>"
        b"<link>https://a.example/p/post</link><guid>post</guid>"
        b"<content:encoded><![CDATA[<p>Only the preview.</p>]]></content:encoded>"
        b"</item></channel></rss>"
    )
    assert isinstance(items, list)
    return items[0]


def test_with_body_html_replaces_body_summary_and_picture(rss) -> None:
    item = _preview_item(rss)
    full = rss.with_body_html(
        item, '<p>The whole story.</p><img src="https://a.example/pic.jpg" alt="A pic"><p>More.</p>'
    )
    texts = [b.get("text") for b in full["payload"]["body"] if b["kind"] == "paragraph"]
    assert texts == ["The whole story.", "More."]
    assert full["payload"]["summary"].startswith("The whole story.")
    assert full["payload"]["image"] == {"url": "https://a.example/pic.jpg", "alt": "A pic"}
    # Identity is untouched: the same item, a fuller version.
    assert (full["external_id"], full["url"], full["title"]) == (
        item["external_id"],
        item["url"],
        item["title"],
    )
    assert item["payload"]["body"][0]["text"] == "Only the preview."  # input not mutated


def test_with_body_html_keeps_images_out_when_asked(rss) -> None:
    full = rss.with_body_html(
        _preview_item(rss),
        '<p>Words.</p><img src="https://a.example/pic.jpg">',
        include_images=False,
    )
    assert all(b["kind"] != "image" for b in full["payload"]["body"])
    assert "image" not in full["payload"]


def test_with_body_html_with_nothing_readable_keeps_the_item(rss) -> None:
    item = _preview_item(rss)
    assert rss.with_body_html(item, "   ") == item
    assert rss.with_body_html(item, "<script>x()</script>") == item
