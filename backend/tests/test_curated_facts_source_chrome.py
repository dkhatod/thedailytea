"""Preserve ambiguous source content and refuse pictures with supported chrome evidence.

A stored version goes through `build_facts`; assertions inspect the resulting `ItemFacts`.
Body edits do not identify a refused lead, so a missing picture reports `no_picture`.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.facts import BodyEdit, refusal_of
from app.curated.facts import StoredVersion, build_facts

AT = datetime(2026, 11, 13, 7, 0, tzinfo=UTC)
STORY = "The council approved the budget on Tuesday after a long debate."
VERGE = "The VergeThe Verge logo."
DOWNLOAD = "Where to Download"


def _version(plugin: str, payload: dict[str, object]) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id=plugin,
        type="video" if plugin == "youtube" else "article",
        payload=payload,
        published_at=AT,
        outlet="Test outlet",
    )


def _rss(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "title": "A news story",
        "url": "https://example.test/story",
        "summary": "The council approved the budget on Tuesday.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [{"kind": "paragraph", "text": STORY}],
    }
    payload.update(overrides)
    return payload


def _youtube(**overrides: object) -> dict[str, object]:
    payload = _rss(
        image={
            "url": "https://i1.ytimg.com/vi/abc123/hqdefault.jpg",
            "width": 480,
            "height": 360,
            "alt": "Thumbnail of A news story",
        },
        video={"id": "abc123", "channel_title": "Cutting Board", "duration_s": 1814},
    )
    payload.update(overrides)
    return payload


def _edits(facts: object, text: str) -> list[BodyEdit]:
    return [edit for edit in facts.body_edits if edit.text == text]  # type: ignore[attr-defined]


def test_a_beacon_address_stays_refused_in_every_copy() -> None:
    """A tiny copy and an unsized copy of one address are one refused picture."""
    url = "https://example.test/tiny-photo.png"
    body = [
        {"kind": "paragraph", "text": STORY},
        {"kind": "image", "url": url, "width": 56, "height": 56},
        {"kind": "image", "url": url},
    ]
    facts = build_facts(_version("rss", _rss(body=body)))
    assert [block.kind for block in facts.body] == ["paragraph"]
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [("beacon", url)] * 2


# --- A2: source chrome is not story art ------------------------------------------


def test_a_video_host_still_is_preserved_when_its_content_is_unknown() -> None:
    facts = build_facts(_version("youtube", _youtube()))
    address = "https://i.ytimg.com/vi/abc123/mqdefault.jpg"
    assert facts.picture is not None
    assert facts.picture.url == address
    assert BodyEdit(kind="source_chrome", text=address) not in facts.body_edits
    assert refusal_of(facts) is None


def test_a_video_host_still_in_the_body_is_not_assumed_to_be_chrome() -> None:
    address = "https://i.ytimg.com/vi/abc123/mqdefault.jpg"
    lead = "https://cdn.example.test/news/lead.jpg"
    facts = build_facts(
        _version(
            "rss",
            _rss(
                image={"url": lead, "width": 1200, "height": 800},
                body=[
                    {"kind": "paragraph", "text": STORY},
                    {"kind": "image", "url": address, "width": 480, "height": 360},
                ],
            ),
        )
    )
    assert facts.picture is not None and facts.picture.url == lead
    assert any(block.picture is not None and block.picture.url == address for block in facts.body)
    assert not _edits(facts, address)


def test_a_writers_square_named_portrait_is_refused_as_story_art() -> None:
    address = (
        "https://platform.theverge.com/wp-content/uploads/sites/2/2025/10/"
        "STEVIE_BONIFIELD_BLURPLE.jpg?w=2400"
    )
    facts = build_facts(
        _version(
            "rss",
            _rss(
                author="Stevie Bonifield",
                image={"url": address, "width": 1800, "height": 1800, "alt": "Stevie Bonifield"},
            ),
        )
    )
    assert facts.picture is None
    assert BodyEdit(kind="source_chrome", text=address) in facts.body_edits
    assert refusal_of(facts) == "no_picture"


def test_a_portrait_is_refused_when_the_source_uses_a_different_apostrophe() -> None:
    """One publisher writes the byline with a curly apostrophe, its alt with a straight one."""
    address = (
        "https://platform.theverge.com/wp-content/uploads/sites/2/2025/02/TERRENCE_BLURPLE.jpg"
    )
    facts = build_facts(
        _version(
            "rss",
            _rss(
                author="Terrence O\u2019Brien",
                image={
                    "url": address,
                    "width": 1692,
                    "height": 1692,
                    "alt": "Terrence O'Brien",
                },
            ),
        )
    )
    assert facts.picture is None
    assert BodyEdit(kind="source_chrome", text=address) in facts.body_edits


def test_an_organisation_avatar_is_refused_as_story_art() -> None:
    address = (
        "https://ransomnews.com/wp-content/uploads/2026/04/ransomnews-research-team-avatar.png"
    )
    facts = build_facts(
        _version(
            "rss",
            _rss(
                author="hspeiser",
                image={
                    "url": address,
                    "width": 1024,
                    "height": 1024,
                    "alt": "Ransomnews Research Team",
                },
            ),
        )
    )
    assert facts.picture is None
    assert BodyEdit(kind="source_chrome", text=address) in facts.body_edits


def test_an_editorial_photograph_with_no_alt_is_still_the_story_picture() -> None:
    address = "https://cdn.example.test/news/2026/bridge-collapse.jpg"
    facts = build_facts(
        _version("rss", _rss(image={"url": address, "width": 2400, "height": 1600, "alt": None}))
    )
    assert facts.picture is not None
    assert facts.picture.url == address
    assert not _edits(facts, address)
    assert refusal_of(facts) is None


def test_a_square_editorial_photograph_is_still_the_story_picture() -> None:
    address = "https://cdn.example.test/news/2026/nvidia-chip.jpg"
    facts = build_facts(
        _version(
            "rss",
            _rss(
                image={
                    "url": address,
                    "width": 1600,
                    "height": 1600,
                    "alt": "A close-up of a graphics processor",
                }
            ),
        )
    )
    assert facts.picture is not None
    assert facts.picture.url == address


# --- Ambiguous wire copy and editorial text ----------------------------------------


def test_the_verge_logo_line_is_preserved_when_its_origin_is_unknown() -> None:
    facts = build_facts(
        _version("rss", _rss(summary=VERGE, body=[{"kind": "paragraph", "text": VERGE}]))
    )
    assert facts.deck == VERGE
    assert not _edits(facts, VERGE)


def test_a_longer_line_carrying_the_welded_brand_signature_is_preserved() -> None:
    """The text alone does not prove that the source sent its own drawer."""
    line = "Notifications DrawerThe VergeThe Verge logo."
    facts = build_facts(
        _version("rss", _rss(summary=line, body=[{"kind": "paragraph", "text": line}]))
    )
    assert facts.deck == line
    assert not _edits(facts, line)


def test_where_to_download_summary_is_preserved_when_origin_is_unknown() -> None:
    facts = build_facts(_version("rss", _rss(summary=DOWNLOAD)))
    assert facts.deck == DOWNLOAD


def test_wire_copy_alone_does_not_claim_a_picture_was_refused() -> None:
    """A body edit about a wire line is not a reason to call a missing picture chrome."""
    facts = build_facts(_version("rss", _rss(summary=VERGE)))
    assert facts.picture is None
    assert refusal_of(facts) == "no_picture"


def test_a_download_heading_is_preserved_as_editorial_content() -> None:
    facts = build_facts(
        _version(
            "rss",
            _rss(
                body=[
                    {"kind": "heading", "text": DOWNLOAD},
                    {"kind": "paragraph", "text": STORY},
                ]
            ),
        )
    )
    assert any(block.text == DOWNLOAD for block in facts.body)
    assert not _edits(facts, DOWNLOAD)


def test_a_real_summary_is_still_the_deck() -> None:
    summary = "The harbour board met on Tuesday and voted to add a sixth sailing."
    facts = build_facts(_version("rss", _rss(summary=summary)))
    assert facts.deck == summary


def test_prose_that_mentions_a_download_label_is_not_removed() -> None:
    line = "Readers can find the patch under Where to Download on the project site."
    facts = build_facts(_version("rss", _rss(body=[{"kind": "paragraph", "text": line}])))
    assert any(line in block.text for block in facts.body)
    assert not _edits(facts, line)


def test_quoted_brand_signature_is_editorial_prose() -> None:
    line = "The witness said, “The VergeThe Verge logo.” was printed on the envelope."
    facts = build_facts(_version("rss", _rss(body=[{"kind": "paragraph", "text": line}])))
    assert any(block.text == line for block in facts.body)
    assert not _edits(facts, line)


def test_named_square_interview_photo_is_not_assumed_to_be_an_author_avatar() -> None:
    address = "https://cdn.example.test/interview.jpg"
    facts = build_facts(
        _version(
            "rss",
            _rss(
                title="An interview with Ana Ruiz",
                image={"url": address, "width": 1800, "height": 1800, "alt": "Ana Ruiz"},
            ),
        )
    )
    assert facts.picture is not None and facts.picture.url == address
    assert not _edits(facts, address)


def test_body_only_chrome_does_not_claim_a_lead_picture_was_refused() -> None:
    address = "https://cdn.example.test/team-avatar.png"
    facts = build_facts(
        _version(
            "rss",
            _rss(
                body=[
                    {"kind": "paragraph", "text": STORY},
                    {"kind": "image", "url": address, "width": 480, "height": 480},
                ]
            ),
        )
    )
    assert BodyEdit(kind="source_chrome", text=address) in facts.body_edits
    assert facts.picture is None
    assert refusal_of(facts) == "no_picture"
