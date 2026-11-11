"""Link evidence is preserved and version-significant (TASK-DK0273, ADR-0010 amendment 01).

The owner's five acceptance conditions, in their order. The parser's own shape tests live in
`test_rss_body.py` (the converter's file); this file holds the two things that need a wider
consumer: **the plan prints the same characters** with and without the evidence, and **ingest
writes one version, once, without touching the previous one**.

Why the version tests run through `run_ingest` and not only `content_hash()`: the hash was
already correct before this change. The question the owner answered was whether a re-fetch of a
text-identical article mints a version — that is a fact about the rows, so it is asserted on the
rows.
"""

from __future__ import annotations

import json
import types
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.intent import build_intent, surface_plan
from app.composition.versions import content_hash, should_insert_version
from app.plugins.feedparse import article_blocks, html_to_blocks, is_ad_marker, parse_feed
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import PluginManifest
from app.services.ingest import CONTENT_HASH_VERSION, _version_row, run_ingest
from tests.compose_fixtures import link_source, seed_profile, seed_source
from tests.support import make_user

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
FIXTURE = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures" / "synthetic.json"

# The evidence a source gave, twice: the same sentence, the second time with a link whose
# query string rotated. Nothing the reader sees differs between them.
BODY_PLAIN = "<p>The harbour clock lost 128 minutes in the storm.</p>"
BODY_LINKED = (
    '<p>The harbour clock lost 128 minutes in the <a href="https://example.test/storm'
    '?utm_source=rss">storm</a>.</p>'
)
BODY_ROTATED = (
    '<p>The harbour clock lost 128 minutes in the <a href="https://example.test/storm'
    '?utm_source=email">storm</a>.</p>'
)


def _item(body_html: str) -> dict[str, object]:
    return {
        "type": "article",
        "schema_version": 1,
        "external_id": "one",
        "title": "The clock that is wrong on purpose",
        "url": "https://example.test/clock",
        "published_at": datetime(2026, 1, 1, tzinfo=UTC),
        "payload": {"summary": "Deck.", "body": html_to_blocks(body_html)},
    }


def _plugin(item: dict[str, object]) -> LoadedPlugin:
    module = types.ModuleType("linkdemo")

    async def fetch(ctx, config) -> object:
        return [item]

    module.fetch = fetch  # type: ignore[attr-defined]
    return LoadedPlugin(
        manifest=PluginManifest(
            id="linkdemo",
            name="Link Demo",
            version="1",
            sdk=">=1.5",
            produces=("article@1",),
        ),
        module=module,
        source="builtin",
        path=Path("linkdemo"),
    )


# --- Falsifier 5: nothing is classified, and no printed character moves -------


def _material(with_links: bool) -> dict[str, Any]:
    """The synthetic fixture, with its second item's body rebuilt from an anchored source.

    `with_links=False` removes the evidence and is otherwise byte-identical, so the two
    materials differ only by the field under test — the same item, the same words.
    """
    material = json.loads(FIXTURE.read_text())
    body = html_to_blocks(
        "<p>The town keeps two clocks and only one of them is right. "
        'The <a href="https://example.test/harbour-clock">harbour clock</a> lost 128 minutes '
        "in the storm.</p>"
        '<h2><a href="https://example.test/notes">Notes</a></h2>'
        "<p>Nobody has agreed on the number since.</p>"
    )
    if not with_links:
        body = [{key: value for key, value in block.items() if key != "links"} for block in body]
    material["items"][0]["body"] = body
    return material


def _texts(node: Any) -> list[str]:
    """Every string the plan prints as text, in order."""
    found: list[str] = []
    if isinstance(node, dict):
        if isinstance(node.get("text"), str):
            found.append(node["text"])
        for value in node.values():
            found.extend(_texts(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(_texts(value))
    return found


def test_the_plan_prints_the_same_text_with_and_without_link_evidence() -> None:
    with_links = surface_plan(build_intent(_material(True)), shape="a4")
    without = surface_plan(build_intent(_material(False)), shape="a4")

    assert _texts(with_links) == _texts(without)
    assert _texts(with_links), "the fixture prints text, so the comparison is not vacuous"

    # The only key that may differ is the digest of the input, which is a fact about
    # the material and not something the page draws.
    def stripped(plan: dict[str, Any]) -> dict[str, Any]:
        kept = {key: value for key, value in plan.items() if key != "material_sha256"}
        return json.loads(json.dumps(kept))

    assert stripped(with_links) == stripped(without)


def test_the_plan_hides_the_evidence_itself() -> None:
    plan = json.dumps(surface_plan(build_intent(_material(True)), shape="a4"))
    assert "harbour-clock" not in plan, "a target is evidence, not a printed word"


# --- Falsifier 4: the hash decision, on ingestion ----------------------------


def test_the_hash_schema_did_not_change_so_the_version_does_not_move() -> None:
    """`body` was always hashed; the payload now says more. A bump is not earned.

    `CONTENT_HASH_VERSION` marks a change in *what is hashed*, so a stored payload can be
    reinterpreted. Nothing is reinterpreted here: an old payload still hashes to itself.
    """
    assert CONTENT_HASH_VERSION == 3
    plain = content_hash({"body": html_to_blocks(BODY_PLAIN)})
    again = content_hash({"body": html_to_blocks(BODY_PLAIN)})
    assert plain == again


# --- The converter's shape (the cases `test_rss_body.py` cannot hold at its budget) ---
# Moved out of `backend/tests/test_rss_body.py`, which sits exactly at its recorded size
# budget: the same assertions, in the file that owns this task's acceptance.

_ALL_LINK = (
    '<p><a href="https://longreads.example/the-vanishing-river">The Vanishing River</a></p>'
)
_INLINE_CITATION = (
    '<p>The filing (<a href="https://court.example/docket-41">docket 41</a>) '
    "names three officials.</p>"
)
_ANOTHER_ARTICLE = (
    '<p><a href="https://daily.example/2026/10/why-the-river-vanished">'
    "Why the river vanished</a></p>"
)
_LINKED_HEADING = '<h2><a href="https://x.test/notes">Notes</a></h2>'


def test_an_all_link_paragraph_keeps_its_target() -> None:
    assert html_to_blocks(_ALL_LINK) == [
        {
            "kind": "paragraph",
            "text": "The Vanishing River",
            "links": [
                {
                    "text": "The Vanishing River",
                    "href": "https://longreads.example/the-vanishing-river",
                    "standalone": True,
                    "at": 0,
                }
            ],
        }
    ]


def test_an_inline_link_keeps_its_target_beside_the_sentence() -> None:
    block = html_to_blocks(_INLINE_CITATION)[0]
    assert block["text"] == "The filing (docket 41) names three officials."
    assert block["links"] == [
        {
            "text": "docket 41",
            "href": "https://court.example/docket-41",
            "standalone": False,
            "at": 12,
        }
    ]


def test_a_link_text_is_kept_and_its_target_sits_beside_it() -> None:
    """The case `test_rss_body.py` asserted before this change, in its new shape."""
    assert html_to_blocks('<p>see <a href="https://t.co/x">this tweet</a></p>') == [
        {
            "kind": "paragraph",
            "text": "see this tweet",
            "links": [
                {"text": "this tweet", "href": "https://t.co/x", "standalone": False, "at": 4}
            ],
        }
    ]


def test_the_target_is_stored_as_captured() -> None:
    # No query string is stripped and no target is rewritten: a tracking parameter is
    # part of the evidence, and hiding it would make two distinct targets look equal.
    href = "https://shop.example/x?utm_source=rss&id=2"
    block = html_to_blocks(f'<p><a href="{href}">Shop</a></p>')[0]
    assert _link(block)["href"] == href


def _feed(body_html: str) -> bytes:
    return (
        '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">'
        "<channel><title>T</title><item><title>Post</title>"
        "<link>https://a.example/p/post</link><guid>post</guid>"
        f"<content:encoded><![CDATA[{body_html}]]></content:encoded>"
        "</item></channel></rss>"
    ).encode()


def _payload(body_html: str) -> list[dict[str, Any]]:
    """The blocks the item's payload carries: what a stored version would hold."""
    items = parse_feed(_feed(body_html))
    assert isinstance(items, list), items
    body = items[0]["payload"]["body"]
    assert isinstance(body, list)
    return cast("list[dict[str, Any]]", body)


def _link(block: dict[str, Any]) -> dict[str, Any]:
    links = block["links"]
    assert isinstance(links, list) and links
    return cast("dict[str, Any]", links[0])


def test_link_evidence_reaches_the_payload() -> None:
    body = _payload(_ALL_LINK + _INLINE_CITATION)
    assert [block["text"] for block in body] == [
        "The Vanishing River",
        "The filing (docket 41) names three officials.",
    ]
    assert _link(body[0])["standalone"] is True
    assert _link(body[1])["href"] == "https://court.example/docket-41"


@pytest.mark.parametrize(
    ("html", "standalone"),
    [
        (_INLINE_CITATION, False),  # a citation inside a sentence
        (_ANOTHER_ARTICLE, True),  # a link to another article
        (_LINKED_HEADING, True),  # a section title that is a link
    ],
)
def test_a_link_is_never_marked_promotional(html: str, standalone: bool) -> None:
    """The three counterexamples, carried and left unclassified.

    An investigation links to its evidence, a newsletter links to another article, and a
    section title is sometimes a link. Each keeps its target, each reaches the payload, and
    nothing excludes it or gives it a name.
    """
    block = html_to_blocks(html)[0]
    assert _link(block)["standalone"] is standalone
    assert not is_ad_marker(block)  # the one exclusion this module owns stays silent
    assert set(block) <= {"kind", "level", "text", "links"}  # no verdict, no reason key
    assert _payload(html) == [block]
    # Above this layer nothing excludes it either: a reason is structured, and a link is
    # not one (docs/composition.md).
    from app.composition.intent import segments

    body = [block, {"kind": "paragraph", "text": "The council met on Tuesday."}]
    assert segments.segment(body, item_title="A story").exclusions == ()


#: The corpus every shape of anchor takes in a feed body.
_LINK_CORPUS = (
    _ALL_LINK
    + _INLINE_CITATION
    + _LINKED_HEADING
    + '<p>Two links: <a href="https://x.test/b">b</a> and <a href="https://x.test/c">c</a>.</p>'
    + '<ul><li><a href="https://x.test/d">one</a></li><li>two <a href="https://x.test/e">e</a></li></ul>'
    + '<blockquote><p>quoted <a href="https://x.test/f">f</a></p></blockquote>'
    + '<p>see <a href="https://t.co/x">this tweet</a></p>'
)

#: What that corpus printed before the target was kept beside it (HEAD aee1b1e).
_LINK_CORPUS_PRINTED = [
    {"kind": "paragraph", "text": "The Vanishing River"},
    {"kind": "paragraph", "text": "The filing (docket 41) names three officials."},
    {"kind": "heading", "level": 2, "text": "Notes"},
    {"kind": "paragraph", "text": "Two links: b and c."},
    {"kind": "list", "ordered": False, "items": ["one", "two e"]},
    {"kind": "quote", "text": "quoted f"},
    {"kind": "paragraph", "text": "see this tweet"},
]


def test_link_evidence_changes_no_printed_character() -> None:
    """The evidence is additive: no printed character, kind, level or item moves."""
    blocks = html_to_blocks(_LINK_CORPUS)
    printed = [{key: value for key, value in b.items() if key != "links"} for b in blocks]
    assert printed == _LINK_CORPUS_PRINTED
    assert all("links" in block for block in blocks)  # the corpus really carried anchors


def test_a_link_only_paragraph_reaches_the_blocks_with_its_text() -> None:
    """Frontier 1b, closed by TASK-DK0279: on a body over 200 characters a paragraph that is
    only a link now reaches the blocks with its text.

    It was lost at `_belongs` because the extractor removes an anchor *and its text*. The
    extractor now reads a copy whose anchors are flattened (`feedparse._links_as_text`), so
    the words it would have dropped are ordinary words. The block keeps its evidence too,
    because the payload reads the real HTML.
    """
    page = (
        "<html><body><article><p>"
        + "The story runs long enough to read as an article, " * 8
        + "</p>"
        + _ALL_LINK
        + _INLINE_CITATION
        + "</article></body></html>"
    )
    blocks = article_blocks(page)
    texts = [block.get("text") for block in blocks]
    assert "The Vanishing River" in texts
    kept = next(block for block in blocks if block.get("text") == "The Vanishing River")
    assert _link(kept)["href"] == "https://longreads.example/the-vanishing-river"
    assert any("docket 41" in str(text) for text in texts)


# --- The cheap hash witness (no database; the rows are checked further down) ---


def _link_item(*hrefs: str) -> dict[str, Any]:
    """One article whose body is a link line, with the emitted evidence."""
    block: dict[str, Any] = {"kind": "paragraph", "text": "The Vanishing River"}
    if hrefs:
        block["links"] = [
            {"text": "The Vanishing River", "href": href, "standalone": True, "at": 0}
            for href in hrefs
        ]
    return {
        "external_id": "one",
        "type": "article",
        "schema_version": 1,
        "title": "A title",
        "url": "https://example.com/one",
        "payload": {"title": "A title", "url": "https://example.com/one", "body": [block]},
    }


def test_a_link_record_appends_a_version_on_the_next_fetch() -> None:
    """The first fetch that carries the evidence is a content change."""
    plain = _version_row(_link_item())
    linked = _version_row(_link_item("https://longreads.example/the-vanishing-river"))
    assert linked["content_hash"] != plain["content_hash"]
    assert should_insert_version(new_hash=linked["content_hash"], latest_hash=plain["content_hash"])


def test_a_rotated_tracking_target_appends_a_version_by_itself() -> None:
    """The same article, the same link, a different query string: a new version."""
    first = _version_row(_link_item("https://shop.example/x?utm_source=rss"))
    second = _version_row(_link_item("https://shop.example/x?utm_source=email"))
    assert second["content_hash"] != first["content_hash"]
    assert should_insert_version(
        new_hash=second["content_hash"], latest_hash=first["content_hash"]
    )


def test_an_unchanged_link_record_does_not_append_a_version() -> None:
    """The control: a re-fetch of an unchanged article still writes nothing."""
    first = _version_row(_link_item("https://shop.example/x"))
    again = _version_row(_link_item("https://shop.example/x"))
    assert again["content_hash"] == first["content_hash"]
    assert not should_insert_version(
        new_hash=again["content_hash"], latest_hash=first["content_hash"]
    )


# --- Falsifiers 1-3: the rows -----------------------------------------------



async def _source(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    await session.execute(
        text("UPDATE sources SET plugin_id = 'linkdemo' WHERE id = :id"), {"id": source_id}
    )
    return source_id


async def _fetch(
    session: AsyncSession, user_id: uuid.UUID, source_id: uuid.UUID, body_html: str
) -> None:
    async with httpx.AsyncClient() as http:
        await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins={"linkdemo": _plugin(_item(body_html))},
            http=http,
        )
    await session.commit()


async def _versions(session: AsyncSession, user_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = await session.execute(
        text(
            "SELECT id, content_hash, content_hash_version, payload FROM item_versions"
            " WHERE user_id = :u ORDER BY fetched_at, id"
        ),
        {"u": user_id},
    )
    return [dict(row) for row in rows.mappings()]


@pytest.mark.slow
async def test_the_first_fetch_with_evidence_appends_one_version_and_keeps_the_old_row(
    session: AsyncSession,
) -> None:
    """Falsifiers 1 and 2: one new version, the old one untouched, and no third."""
    user_id = await make_user(session)
    source_id = await _source(session, user_id)

    await _fetch(session, user_id, source_id, BODY_PLAIN)
    first = await _versions(session, user_id)
    assert len(first) == 1
    old_id, old_hash = first[0]["id"], bytes(first[0]["content_hash"])

    await _fetch(session, user_id, source_id, BODY_LINKED)
    rows = await _versions(session, user_id)
    assert len(rows) == 2, "the evidence is content: a text-identical re-fetch mints a version"
    # The previous version is not updated: same id, same hash, still text-only.
    unchanged = [row for row in rows if row["id"] == old_id]
    assert len(unchanged) == 1
    assert bytes(unchanged[0]["content_hash"]) == old_hash
    assert "links" not in json.dumps(unchanged[0]["payload"])
    # And the new row is the one that carries the evidence.
    latest = rows[-1]
    assert latest["id"] != old_id
    assert latest["payload"]["body"][0]["links"][0]["standalone"] is False
    assert latest["content_hash_version"] == CONTENT_HASH_VERSION

    # Falsifier 2: the same evidence again writes nothing more.
    await _fetch(session, user_id, source_id, BODY_LINKED)
    assert len(await _versions(session, user_id)) == 2, "an unchanged link evidence is quiet"


@pytest.mark.slow
async def test_a_rotated_target_stays_distinguishable(session: AsyncSession) -> None:
    """Falsifier 3: a query-only change mints a version and the two rows differ."""
    user_id = await make_user(session)
    source_id = await _source(session, user_id)

    await _fetch(session, user_id, source_id, BODY_LINKED)
    await _fetch(session, user_id, source_id, BODY_ROTATED)
    rows = await _versions(session, user_id)
    assert len(rows) == 2, "no normalisation hides the change"
    assert bytes(rows[0]["content_hash"]) != bytes(rows[1]["content_hash"])
    rss = rows[0]["payload"]["body"][0]["links"][0]["href"]
    email = rows[1]["payload"]["body"][0]["links"][0]["href"]
    assert rss == "https://example.test/storm?utm_source=rss"
    assert email == "https://example.test/storm?utm_source=email"
    assert rss != email, "the target is stored as captured, so the difference survives"
