"""A paragraph that is only a link keeps its text on the long-body path (TASK-DK0279).

`TASK-DK0273`'s trace found the loss: for a body over 200 characters, extraction ran through
`trafilatura.extract(...)`, which removes an anchor **and its text**. A paragraph whose whole text
is a link therefore never became a block — the newsletter link line the whole thread is about — and
one word beside the link was enough to keep it.

The fix hands the extractor a copy of the page whose anchors are flattened to their text
(`feedparse._links_as_text`). The extractor decides text; it does not decide the block set, and
that copy is never printed, stored or hashed, so the payload still reads the real HTML and the
target still arrives as evidence (ADR-0010 amendment 01).

Three comparisons, in the order the task states them:

1. the link-only paragraph becomes a block carrying its text;
2. on three fixture bodies, every block text that existed before still exists, in order, and the
   only additions are paragraphs whose text is **entirely** anchor text — an inline-link
   paragraph's text is byte-identical, and the boilerplate match still fires;
3. the frozen snapshot's loss is stated, not repaired: `harness-local/freeze/long-read` was
   extracted before this fix, and its material cannot acquire a block without re-extraction.
"""

from __future__ import annotations

import json
from typing import Any, cast

from thedailytea_sdk.feedparse import _links_as_text, article_blocks

FILLER = "<p>" + "The story runs long enough to read as an article, " * 8 + "</p>"
LINK_ONLY = '<p><a href="https://longreads.example/the-vanishing-river">The Vanishing River</a></p>'
TWO_LINKS = '<p><a href="https://a.example/1">One</a> and <a href="https://b.example/2">Two</a></p>'
INLINE = (
    '<p>The filing (<a href="https://court.example/docket-41">docket 41</a>) '
    "names three officials.</p>"
)
WORD_AND_LINK = '<p>Read <a href="https://longreads.example/x">The Vanishing River</a></p>'

#: The three fixture bodies the task names, and one control: a paragraph with a word beside
#: the link, which the extractor always kept.
BODIES: dict[str, str] = {
    "link-only": f"<html><body><article>{FILLER}{LINK_ONLY}{INLINE}</article></body></html>",
    "inline": f"<html><body><article>{FILLER}{INLINE}</article></body></html>",
    "mixed": (
        f"<html><body><article>{FILLER}{LINK_ONLY}{INLINE}{TWO_LINKS}{FILLER}</article></body></html>"
    ),
    "control-word-and-link": (
        f"<html><body><article>{FILLER}{WORD_AND_LINK}{INLINE}</article></body></html>"
    ),
}

#: Every block text each body printed **before** the fix (HEAD dd48432). A golden, not a
#: recomputation: the point is that these strings did not move.
BEFORE: dict[str, list[str]] = {
    "link-only": [
        ("The story runs long enough to read as an article, " * 8).strip(),
        "The filing (docket 41) names three officials.",
    ],
    "inline": [
        ("The story runs long enough to read as an article, " * 8).strip(),
        "The filing (docket 41) names three officials.",
    ],
    "mixed": [
        ("The story runs long enough to read as an article, " * 8).strip(),
        "The filing (docket 41) names three officials.",
        ("The story runs long enough to read as an article, " * 8).strip(),
    ],
    "control-word-and-link": [
        ("The story runs long enough to read as an article, " * 8).strip(),
        "Read The Vanishing River",
        "The filing (docket 41) names three officials.",
    ],
}


def _first_link(block: dict[str, Any]) -> dict[str, Any]:
    links = block["links"]
    assert isinstance(links, list) and links
    return cast("dict[str, Any]", links[0])


def _texts(body_html: str) -> list[str]:
    """Every block's text, in order; a list contributes its items joined."""
    out: list[str] = []
    for block in article_blocks(body_html):
        text = block.get("text")
        items = block.get("items")
        if isinstance(text, str):
            out.append(text)
        elif isinstance(items, list):
            out.append(" ".join(str(item) for item in items))
    return out


def _is_subsequence(small: list[str], large: list[str]) -> bool:
    """Whether `small` appears in `large` in order: nothing moved, nothing was rewritten."""
    remaining = iter(large)
    return all(any(item == candidate for candidate in remaining) for item in small)


def test_a_link_only_paragraph_becomes_a_block_with_its_text() -> None:
    """Falsifier 1, inverted: the sentence a reader would have seen is kept."""
    blocks = article_blocks(BODIES["link-only"])
    texts = [block.get("text") for block in blocks]
    assert "The Vanishing River" in texts
    kept = next(block for block in blocks if block.get("text") == "The Vanishing River")
    assert _first_link(kept)["href"] == "https://longreads.example/the-vanishing-river"


def test_the_before_and_after_texts_differ_only_by_all_link_paragraphs() -> None:
    """Falsifier 2: every earlier text survives in order; only all-link text is added.

    Line by line: the inline-link paragraph is byte-identical, no block was removed or
    reordered, and the additions are exactly the paragraphs whose whole text is anchor
    text (`LINK_ONLY`, and `TWO_LINKS` in the mixed body — the same shape, one word
    fewer). The control body, where every link has a word beside it, is unchanged.
    """
    added_by_body: dict[str, list[str]] = {}
    for name, html in BODIES.items():
        before, after = BEFORE[name], _texts(html)
        assert _is_subsequence(before, after), f"{name}: a block text moved or was lost"
        added_by_body[name] = [text for text in after if text not in before]

    assert added_by_body["link-only"] == ["The Vanishing River"]
    assert added_by_body["inline"] == []
    assert added_by_body["control-word-and-link"] == []
    assert added_by_body["mixed"] == ["The Vanishing River", "One and Two"]


def test_the_boilerplate_match_still_fires_on_the_same_page() -> None:
    """The risk the task named: a page trimmed before is trimmed the same way.

    The nav, the promo strip, the share appeal and the footer are dropped from the page
    `test_rss_body.py` calls `_PAGE`, with links flattened for the extractor or without.
    """
    page = """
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
    text = " ".join(_texts(page))
    assert "Sacred margins" in text and "Howard Beach" in text
    for noise in ("Subscribe", "gift subscription", "Share this post", "Copyright", "About"):
        assert noise not in text, f"{noise!r} should still not reach the reader"


def test_the_flattened_copy_is_only_the_extractors_input() -> None:
    """The payload reads the real HTML, so the evidence is untouched by the flattening."""
    assert _links_as_text(LINK_ONLY) == "<p>The Vanishing River</p>"
    blocks = article_blocks(BODIES["link-only"])
    kept = next(block for block in blocks if block.get("text") == "The Vanishing River")
    assert json.loads(json.dumps(kept))["links"][0]["standalone"] is True


def test_the_frozen_snapshot_was_extracted_before_this_fix() -> None:
    """Falsifier 3, as an assertion rather than a claim.

    `harness-local/freeze/long-read` holds no block the extractor had removed, because its
    material was extracted before this fix. Nothing here reads that file to "repair" it;
    the test names the known loss and guards against a later edit that pretends otherwise.
    """
    from pathlib import Path

    material = Path(__file__).resolve().parents[2] / "harness-local/freeze/long-read/material.json"
    if not material.exists():  # harness-local is not tracked; the checkout may not have it
        return
    frozen: dict[str, Any] = json.loads(material.read_text())
    blocks = [block for item in frozen["items"] for block in item["body"]]
    assert blocks, "the snapshot has material"
    assert not any("links" in block for block in blocks), (
        "the frozen material predates link evidence: it is a known loss, not a recovered one"
    )
