"""Conformance probe: a chrome-heavy feed with a drop-cap opens at its stored block.

The outside judge's kept passage started at offset 0 of a feature opening paragraph,
so exact return needs both halves of the contract at once: the printed body group names
the block's raw stored payload index even after page chrome is removed, and the printed
primitive keeps the drop cap's letter in `initial_text` while the carved `lines` hold
only the rest. This probe composes a real chrome-heavy feed body through facts and flow,
checks the printed group ids and proves every printed block (the drop-cap opener included)
reconstructs to its stored payload block text. The read-time resolver's exact return is
exercised by `frontend/src/lib/reader/printedPassage.test.ts` and the browser passage
return suite on the same shape.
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
    "© 2026 The Financial Times Ltd. All rights reserved. Not to be redistributed.",
    "Sign in to see your notifications or create an account to join the conversation.",
)
OPENING = "The lighthouse keeper logged the tide at dawn before the ferry left the harbour."


def _paragraph(lead: str, words: int = 150) -> str:
    return lead + " " + " ".join(["word"] * (words - len(lead.split()) - 1)) + "."


def _payload() -> dict:
    body: list[dict[str, object]] = [
        {"kind": "paragraph", "text": CHROME[0]},
        {"kind": "paragraph", "text": CHROME[1]},
        {"kind": "paragraph", "text": _paragraph(OPENING)},
        {"kind": "paragraph", "text": CHROME[2]},
    ]
    for index in range(1, 16):
        body.append({"kind": "paragraph", "text": _paragraph(f"Chapter {index} reports the tide.")})
    assert len(body) == 19
    return {
        "title": "A chrome-heavy drop-cap feed story",
        "url": "https://feeds.example.test/chrome-dropcap",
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


def _printed(paper):
    groups: dict[str, list] = {}
    for page in paper.pages:
        for primitive in page.primitives:
            if primitive.item_id != "story-1" or primitive.type != "text":
                continue
            group = primitive.group_id or ""
            if group.startswith("body:"):
                groups.setdefault(group, []).append(primitive)
    return groups


def _reconstruct(primitives: list) -> str:
    """The resolver's reading of a printed block: initial letter, then the carved lines."""
    out = ""
    for primitive in primitives:
        tight = False
        if primitive.initial_text:
            out += primitive.initial_text
            tight = True
        for line in primitive.lines:
            if not tight and out and not out.endswith("-"):
                out += " "
            tight = False
            out += line.text
    return out


def test_chrome_heavy_dropcap_prints_raw_stored_groups_and_reconstructs_exact() -> None:
    payload = _payload()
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

    # why: chrome shifts stored body indices · outside-judge-vanishing-newsroom-1
    assert facts.body[0].source_index == 2
    assert facts.body[1].source_index == 4
    feature = next(one for one in plan.features if one.item_id == facts.item_id)
    assert feature.mode == "full"
    assert feature.cut is not None and feature.cut.end_block is not None

    groups = _printed(paper)
    assert "body:2" in groups
    assert "body:4" in groups
    assert "body:0" not in groups and "body:1" not in groups and "body:3" not in groups

    opener = groups["body:2"][0]
    assert opener.initial_text == "T"
    assert opener.initial_lines is not None and opener.initial_lines > 0
    assert opener.lines[0].text.startswith("he lighthouse")
    assert not opener.lines[0].text.startswith("The lighthouse")
    assert _reconstruct(groups["body:2"]) == payload["body"][2]["text"]

    for group, primitives in groups.items():
        stored_index = int(group.split(":", 1)[1])
        assert _reconstruct(primitives) == payload["body"][stored_index]["text"], group

    stored = json.loads(paper.model_dump_json())
    assert "source_index" not in json.dumps(stored)
    projected = reader_plan(stored)
    projected_groups = {
        primitive["group_id"]
        for page in projected["pages"]
        for primitive in page["primitives"]
        if primitive.get("item_id") == facts.item_id
        and primitive.get("type") == "text"
        and str(primitive.get("group_id", "")).startswith("body:")
    }
    assert projected_groups == set(groups)
    opener_wire = next(
        primitive
        for page in projected["pages"]
        for primitive in page["primitives"]
        if primitive.get("item_id") == facts.item_id and primitive.get("group_id") == "body:2"
    )
    assert opener_wire["initial_text"] == "T"
    assert opener_wire["lines"][0]["text"].startswith("he lighthouse")


def test_the_dropcap_passage_is_kept_by_its_stored_index_not_facts_index() -> None:
    payload = _payload()
    quote = payload["body"][2]["text"][: len(OPENING)]
    verify_range(payload, 2, 0, len(quote), quote)
    with pytest.raises(HighlightRangeError):
        verify_range(payload, 0, 0, len(quote), quote)
    with pytest.raises(HighlightRangeError):
        verify_range(payload, 2, 0, len(quote), quote + " WRONG")
