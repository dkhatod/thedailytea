"""The body ends where the article ends: the page's discussion is not the article.

The gate found it on live-2026-11-16: the Thinkpad lead's body holds 761 blocks — the article's
ten, then "321 Comments", then 745 blocks of comment headers and replies — and the paper printed
them on pages 6-7. These tests hold the cut on that real day (falsifier first), and hold the
other half: a story that *talks about* comments keeps its words.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.contracts.facts import BodyBlock
from app.curated.facts.body import cleaned
from app.curated.facts.discussion import discussion_start
from app.curated.probes.day_source import MEASURED
from app.curated.probes.review import CORPUS as _REAL_CORPUS

ROOT = Path(__file__).resolve().parents[2]

CORPUS = _REAL_CORPUS.parent


def _para(text: str) -> BodyBlock:
    return BodyBlock(kind="paragraph", text=text, words=len(text.split()))


def _heading(text: str) -> BodyBlock:
    return BodyBlock(kind="heading", level=3, text=text, words=len(text.split()))


ARTICLE = [
    _para("Two months ago, I got a new laptop, and it died on the second day."),
    _para("I called support, and the person who answered knew the incantation."),
    _heading("What the code does"),
    _para("It discharges static from the board before the machine powers up again."),
]

COMMENTS = [
    _heading("321 Comments"),
    _heading("David Churbuck on January 29th, 2008"),
    _para("worked for me and I work for Lenovo! Thanks"),
    _heading("Another Reader on February 2nd, 2008"),
    _para("This saved my laptop twice."),
]


def test_a_comment_count_heading_ends_the_article() -> None:
    assert discussion_start(ARTICLE + COMMENTS) == len(ARTICLE)


def test_a_discussion_label_with_headers_ends_the_article() -> None:
    blocks = [*ARTICLE, _heading("Comments"), *COMMENTS[1:]]
    assert discussion_start(blocks) == len(ARTICLE)


def test_a_story_that_talks_about_comments_keeps_them() -> None:
    """Negative control: the marker stands after article blocks, or it is not a marker."""
    story = [
        _heading("Comments"),
        _para("The comment section is where the argument happens, and it is not the article."),
        _para("Two researchers read forty thousand of them."),
        _para("What they found was that the first reply sets the tone."),
    ]
    assert discussion_start(story) is None


def test_a_body_that_states_no_discussion_states_no_finding() -> None:
    body = cleaned([{"kind": "paragraph", "text": block.text} for block in ARTICLE])
    assert body.ending is None
    assert [block.text for block in body.blocks] == [block.text for block in ARTICLE]


def test_the_real_thinkpad_body_keeps_its_article_and_loses_its_comments() -> None:
    """The gate's finding, on the day it was found (live 2026-11-16)."""
    path = MEASURED / "live-2026-11-16.json"
    if not path.is_file():
        pytest.skip("the owner's corpus is not in this checkout")
    document = json.loads(path.read_text())
    raw = None
    for item in document["items"]:
        body = (item.get("payload") or {}).get("body")
        if isinstance(body, list) and any(
            (entry.get("text") or "").strip() == "321 Comments" for entry in body
        ):
            raw = body
            break
    assert raw is not None, "the day no longer carries the Thinkpad body"
    body = cleaned(raw)
    printed = " ".join((block.text or "") for block in body.blocks)
    assert "321 Comments" not in printed
    assert "David Churbuck" not in printed
    assert "Forget up, up, down, down" in printed
    assert body.ending is not None
    assert body.ending.kind == "body"
    assert body.ending.code == "comments_cut"
    assert int(body.ending.params["blocks"]) >= 700
    assert len(body.blocks) <= 11
