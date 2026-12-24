"""Exact-passage block indices agree with the stored payload body on chrome-heavy feeds.

Vanishing-newsroom blocker #2: the facts cleaner drops the page's chrome, so the
composer's printed `body:N` group used the cleaned body index while a saved highlight's
`block_index` indexes the stored payload body. This probe builds the chrome-heavy
case where stored payload block 29 is facts block 21, composes it through the real
facts builder and flow, and proves the printed group, the saved range and the wrong
range/quote refusals all name the same stored block.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from app.core.highlights import HighlightRangeError
from app.curated.facts import StoredVersion, build_facts
from app.curated.flow import book, cuts_for
from app.curated.styles import load_style
from app.repositories.highlight_marks import verify_range
from app.services.reader_plan import reader_plan
from tests.curated_editor_fixtures import edit, edition

CHROME = (
    "Loading comments... Prev story Most Read",
    "© 2026 The Financial Times Ltd. All rights reserved. "
    "Not to be redistributed, copied, or modified in any way.",
    "Posts from this author will be added to your daily email digest and your homepage feed.",
    "Sign in to see your notifications or create an account to join the conversation.",
    "Learn more Pin to story Theme",
    "Forum Subscribe Story text Size Small Standard Large Width * Standard Wide "
    "Links Standard Orange * Subscribers only",
    'Jensen Huang allies build a "war room" to get him back at Nvidia - Ars Technica '
    "Skip to content Ars Technica home Sections Forum Subscribe Search",
)
MENU: dict[str, object] = {
    "kind": "list",
    "items": ["Blog", "About", "Search", "Techdirt"],
    "ordered": False,
}
FINAL = "The lighthouse keeper logged the tide at dawn before the ferry left the harbour."


def _payload() -> dict:
    body: list[dict[str, object]] = [
        {"kind": "paragraph", "text": f"The harbour board met on meeting {index} Tuesday."}
        for index in range(21)
    ]
    body.extend({"kind": "paragraph", "text": text} for text in CHROME)
    body.append(MENU)
    body.append({"kind": "paragraph", "text": FINAL})
    assert len(body) == 30
    return {
        "title": "A chrome-heavy feed story",
        "url": "https://feeds.example.test/chrome-heavy",
        "author": "Mara Okonkwo",
        "summary": "",
        "body": body,
    }


def _version(payload: dict) -> StoredVersion:
    return StoredVersion(
        item_id="story-1",
        version_id="story-1@1",
        source_id="feed-1",
        plugin_id="rss",
        type="article",
        payload=payload,
        title=payload["title"],
        url=payload["url"],
        published_at=datetime(2026, 12, 24, 7, 0, tzinfo=UTC),
        outlet="Example Feed",
    )


def _paper(payload: dict):
    facts = build_facts(_version(payload))
    style = load_style()
    plan = edit(edition(facts))
    paper = book.compose(
        style=style,
        plan=plan,
        facts={facts.item_id: facts},
        cuts=cuts_for(style),
        frame_id="a4",
    )
    return facts, plan, paper


def test_the_chrome_heavy_probe_prints_stored_block_29_as_body_29() -> None:
    payload = _payload()
    facts, plan, paper = _paper(payload)
    assert facts.body[21].text == FINAL
    assert facts.body[21].source_index == 29
    assert facts.body[21].source_group(21) == "body:29"
    assert payload["body"][21]["text"] != FINAL
    assert payload["body"][29]["text"] == FINAL
    assert [feature.mode for feature in plan.features if feature.item_id == facts.item_id] == [
        "full"
    ]

    printed = [
        primitive
        for page in paper.pages
        for primitive in page.primitives
        if primitive.item_id == facts.item_id
        and primitive.type == "text"
        and " ".join(line.text for line in primitive.lines) == FINAL
    ]
    assert printed, "the story's last paragraph must print"
    assert [primitive.group_id for primitive in printed] == ["body:29"]

    stored = json.loads(paper.model_dump_json())
    assert "source_index" not in json.dumps(stored)
    projected = reader_plan(stored)
    assert [
        primitive["group_id"]
        for page in projected["pages"]
        for primitive in page["primitives"]
        if primitive.get("item_id") == facts.item_id
        and primitive.get("type") == "text"
        and " ".join(line["text"] for line in primitive["lines"]) == FINAL
    ] == ["body:29"]


def test_the_kept_range_accepts_stored_block_29_and_refuses_wrong_range_and_quote() -> None:
    payload = _payload()
    body = payload["body"]
    end = len(FINAL)
    verify_range(payload, 29, 0, end, FINAL)
    with pytest.raises(HighlightRangeError):
        verify_range(payload, 29, 0, end, FINAL + " WRONG")
    with pytest.raises(HighlightRangeError):
        verify_range(payload, 29, 0, len(body[29]["text"]) + 50, FINAL)
    with pytest.raises(HighlightRangeError):
        verify_range(payload, 21, 0, end, FINAL)
