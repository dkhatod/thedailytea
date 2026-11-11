---
id: TASK-DK0005
title: "full-text articles: body blocks in RSS plugin + editions API (#30)"
owner: "Dhruv Khatod"
branch: "feat/full-text-articles"
base: "c2c008e56ac8cc336b16b9bd7d6fe2c9ae7e477f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-14"
updated: "2026-10-14"
---

## Goal

A composed edition carries each article's full text: the RSS plugin converts
`content:encoded` (RSS) / `content` (Atom) into structured body blocks stored
in `item_versions.payload.body`, and `GET /v1/editions/{id}` returns per item
`type`, `published_at`, `source`, `summary`, `body`, `author`, `image` in
addition to the existing fields. Done = reader-branch-ready: the API answers
the Reader (#18) with full text; `make verify-fast` green; OpenAPI client
regenerated.

## Non-goals

- The reader frontend (follow-up after issue #18 merges; re-check its rework).
- The feed full-content checker (issue #33).
- Inline links (URLs dropped; text kept), image downloading, Markdown export,
  per-item lazy endpoints, schema migrations (none needed: `payload` is JSONB,
  `body` is already in `STABLE_FIELDS`).
- Plugin host changes (the host loads `__init__.py` standalone, so the
  converter lives in the plugin module, not a sibling file).

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Design

Source of truth: **`docs/adr/0010-full-text-articles-body-blocks.md`**
(approved 2026-10-14). Key decisions:

- Block set (closed, in document order): `paragraph`, `heading` (1-6),
  `image`, `list` (nested flatten), `quote`, `code`.
- Full content only: an entry with no parseable body is not emitted.
- `html.parser` (lenient), not ElementTree — a live Substack body fails
  ElementTree on a bare `&`.
- `summary` unchanged (500-char description); `payload.image` = first image
  block.
- Source name resolved server-side from the `matched_feed` reason's alias via
  `frozen_sources[alias].name`, falling back to the alias.

## Plan

### Task 1: `html_to_blocks` converter in the RSS plugin

**Files:**
- Modify: `plugins/rss/rss/__init__.py` (append the converter)
- Test: `backend/tests/test_rss_body.py` (new)

**Interfaces:**
- Produces: `html_to_blocks(html: str) -> list[dict[str, object]]` on the
  plugin module; Task 2 calls it.

- [ ] **Step 1: Write the failing tests** — create `backend/tests/test_rss_body.py`:

```python
"""The RSS plugin's HTML-to-blocks converter (ADR-0010). No network."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.plugins.host import PluginHost

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rss():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "rss").module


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
    assert rss.html_to_blocks(
        "<ol><li>one<ul><li>sub</li></ul></li><li>two</li></ol>"
    ) == [{"kind": "list", "ordered": True, "items": ["one", "sub", "two"]}]


def test_quote_and_code(rss) -> None:
    assert rss.html_to_blocks(
        "<blockquote><p>quoted</p></blockquote><pre>def x():\n    return 1</pre>"
    ) == [
        {"kind": "quote", "text": "quoted"},
        {"kind": "code", "text": "def x():\n    return 1"},
    ]


def test_link_text_kept_url_dropped(rss) -> None:
    assert rss.html_to_blocks(
        '<p>see <a href="https://t.co/x">this tweet</a></p>'
    ) == [{"kind": "paragraph", "text": "see this tweet"}]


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
    assert rss.html_to_blocks('<div><section><p>text</p></section></div>') == [
        {"kind": "paragraph", "text": "text"}
    ]
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest backend/tests/test_rss_body.py -q`
Expected: FAIL — `module has no attribute html_to_blocks` (AttributeError).

- [ ] **Step 3: Implement the converter** — append to `plugins/rss/rss/__init__.py`
  (after `_summary`; also add `from html.parser import HTMLParser` to the
  imports block):

```python
# --- Body conversion (ADR-0010) ---------------------------------------------
#
# `html.parser` is lenient: real feed bodies are not well-formed XML (a live
# Substack post fails ElementTree on a bare `&`). The block set is closed:
# paragraph, heading, image, list, quote, code. Inline formatting flattens to
# text; link URLs are dropped (MVP). Images keep their position in the body.

_HEADING_TAGS = {f"h{i}": i for i in range(1, 7)}


class _BlockBuilder(HTMLParser):
    """Walks feed-body HTML and emits structured blocks in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict[str, object]] = []
        self._text: list[str] = []
        self._heading: int | None = None
        self._quote = False
        self._code = False
        self._list: dict[str, object] | None = None
        self._item: list[str] | None = None
        self._skip = 0

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._text.append(data)

    def _flush(self) -> None:
        raw = "".join(self._text)
        self._text = []
        heading = self._heading
        self._heading = None
        if self._code:
            self._code = False
            if raw.strip():
                self.blocks.append({"kind": "code", "text": raw.strip()})
            return
        text = " ".join(raw.split())
        if not text:
            return
        if self._list is not None and self._item is not None:
            self._item.append(text)
            return
        if self._quote:
            self.blocks.append({"kind": "quote", "text": text})
            return
        if heading is not None:
            self.blocks.append(
                {"kind": "heading", "level": heading, "text": text}
            )
            return
        self.blocks.append({"kind": "paragraph", "text": text})

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "img":
            self._flush()
            values = dict(attrs)
            url = values.get("src")
            if url:
                block: dict[str, object] = {"kind": "image", "url": url}
                if values.get("alt"):
                    block["alt"] = values["alt"]
                self.blocks.append(block)
            return
        if tag in ("ul", "ol"):
            self._flush()
            if self._list is None:  # nested lists flatten into the outer one
                self._list = {"kind": "list", "ordered": tag == "ol", "items": []}
            return
        if tag == "li":
            self._flush()
            if self._list is not None:
                self._item = []
            return
        if tag in _HEADING_TAGS:
            self._flush()
            self._heading = _HEADING_TAGS[tag]
            return
        if tag == "blockquote":
            self._flush()
            self._quote = True
            return
        if tag in ("pre", "code"):
            self._flush()
            self._code = True
            return
        if tag in ("p", "br"):
            self._flush()
        # div, section, article, a, span, figure, ... are transparent.

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag in ("ul", "ol"):
            self._flush()
            if self._list is not None and self._list["items"]:
                self.blocks.append(self._list)
            self._list = None
            self._item = None
        elif tag == "blockquote":
            self._flush()
            self._quote = False
        elif tag in _HEADING_TAGS or tag in ("pre", "code"):
            self._flush()
        elif tag == "p":
            self._flush()


def html_to_blocks(html: str) -> list[dict[str, object]]:
    """Feed-body HTML to ordered structured blocks (ADR-0010); [] when empty."""
    builder = _BlockBuilder()
    builder.feed(html)
    builder.close()
    builder._flush()
    return builder.blocks
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest backend/tests/test_rss_body.py -q`
Expected: PASS (10 tests).

- [ ] **Step 5: Commit**

```bash
git add plugins/rss/rss/__init__.py backend/tests/test_rss_body.py
git commit -m "rss: html_to_blocks converter for structured body blocks"
```

### Task 2: Wire the body into plugin items (full content only)

**Files:**
- Modify: `plugins/rss/rss/__init__.py` (`_item`, `_rss_item`, `_atom_entry`)
- Test: `backend/tests/test_plugin_rss.py`

**Interfaces:**
- Consumes: `html_to_blocks` (Task 1).
- Produces: items whose `payload` has `body: list[dict]` and, when the body
  has an image, `image: {url, alt?}`; entries without a body are dropped.

- [ ] **Step 1: Update the fixtures and write the failing assertions** in
  `backend/tests/test_plugin_rss.py`:

  In `SUBSTACK_RSS`: give the "Second post" item a rich body and the "First
  post" item a simple one (both need a body to survive), and add an
  excerpt-only item that must be dropped:

```xml
    <item>
      <title><![CDATA[Second post]]></title>
      <description><![CDATA[<p>A <b>short</b> summary.</p>]]></description>
      <link>https://example.substack.com/p/second-post</link>
      <guid isPermaLink="false">https://example.substack.com/p/second-post</guid>
      <dc:creator><![CDATA[Ada Writer]]></dc:creator>
      <pubDate>Sat, 10 Oct 2026 12:00:00 GMT</pubDate>
      <content:encoded><![CDATA[<p>The full post body.</p><h2>More</h2><p><img src="https://img.test/1.png" alt="a pic"> and more &amp; more.</p>]]></content:encoded>
    </item>
    <item>
      <title><![CDATA[First post]]></title>
      <link>https://example.substack.com/p/first-post</link>
      <guid isPermaLink="false">post-1</guid>
      <pubDate>not a date</pubDate>
      <content:encoded><![CDATA[<p>Simple body.</p>]]></content:encoded>
    </item>
    <item>
      <title><![CDATA[Excerpt only]]></title>
      <description><![CDATA[<p>Just a teaser.</p>]]></description>
      <link>https://example.substack.com/p/excerpt</link>
      <guid isPermaLink="false">https://example.substack.com/p/excerpt</guid>
    </item>
    <item>
      <title><![CDATA[No identity at all]]></title>
    </item>
```

  In `ATOM`: add `<content><![CDATA[<p>Full atom body.</p>]]></content>` to
  the existing entry, and a second entry with only `<summary>` that must be
  dropped.

  Update `test_substack_rss_maps_to_article_items`:

```python
    assert [i["external_id"] for i in items] == [
        "https://example.substack.com/p/second-post",
        "post-1",
    ]
    first = items[0]
    assert first["payload"]["summary"] == "A short summary."
    assert first["payload"]["body"] == [
        {"kind": "paragraph", "text": "The full post body."},
        {"kind": "heading", "level": 2, "text": "More"},
        {
            "kind": "image",
            "url": "https://img.test/1.png",
            "alt": "a pic",
        },
        {"kind": "paragraph", "text": "and more & more."},
    ]
    assert first["payload"]["image"] == {
        "url": "https://img.test/1.png",
        "alt": "a pic",
    }
    assert items[1]["payload"]["body"] == [
        {"kind": "paragraph", "text": "Simple body."}
    ]
    assert "image" not in items[1]["payload"]
```

  Update `test_atom_maps_to_article_items`: assert exactly one entry survives
  and `entry["payload"]["body"] == [{"kind": "paragraph", "text": "Full atom body."}]`.

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest backend/tests/test_plugin_rss.py -q`
Expected: FAIL — `body` missing from payload / excerpt item present.

- [ ] **Step 3: Implement** in `plugins/rss/rss/__init__.py`:

```python
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
```

  `_item` gains `body: list[dict[str, object]]` (keyword, after `author`):

```python
def _item(
    *,
    external_id: str,
    title: str,
    url: str,
    published_at: datetime | None,
    summary: str,
    author: str,
    body: list[dict[str, object]],
) -> Item | None:
    if not external_id:
        return None
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "summary": summary,
        "body": body,
    }
    for block in body:
        if block.get("kind") == "image":
            image: dict[str, object] = {"url": block["url"]}
            if block.get("alt"):
                image["alt"] = block["alt"]
            payload["image"] = image
            break
    if author:
        payload["author"] = author
    if published_at is not None:
        payload["published_at"] = published_at.isoformat()
    return Item(
        type="article",
        schema_version=1,
        external_id=external_id[:1024],
        title=title,
        url=url,
        published_at=published_at,
        payload=payload,
    )
```

  `_rss_item` (full content only: no `content:encoded` → not an item):

```python
def _rss_item(node: ET.Element) -> Item | None:
    body = html_to_blocks(_text(node.find(f"{CONTENT}encoded")))
    if not body:
        return None
    link = _text(node.find("link"))
    guid = _text(node.find("guid"))
    published = _rfc822(_text(node.find("pubDate"))) or _iso8601(
        _text(node.find(f"{DC}date"))
    )
    return _item(
        external_id=guid or link,
        title=_text(node.find("title")),
        url=link,
        published_at=published,
        summary=_summary(_text(node.find("description"))),
        author=_text(node.find(f"{DC}creator")) or _text(node.find("author")),
        body=body,
    )
```

  `_atom_entry` (no `content` → not an item; xhtml content flattens to text):

```python
def _atom_content(node: ET.Element) -> str:
    content = node.find(f"{ATOM}content")
    if content is None:
        return ""
    if content.get("type", "html") == "xhtml":
        return "".join(content.itertext())
    return _text(content)
```

  In `_atom_entry`, after computing `url`/`published`:

```python
    body = html_to_blocks(_atom_content(node))
    if not body:
        return None
```

  and pass `body=body` to `_item`.

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest backend/tests/test_plugin_rss.py backend/tests/test_rss_body.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/rss/rss/__init__.py backend/tests/test_plugin_rss.py
git commit -m "rss: full-text body blocks; excerpt-only entries are not items"
```

### Task 3: Editions detail endpoint returns the reading fields

**Files:**
- Modify: `backend/app/schemas/editions.py` (`EditionItemEntry`)
- Modify: `backend/app/api/v1/editions.py` (`get_edition`)
- Modify: `backend/tests/compose_fixtures.py` (`seed_item` gains `payload`)
- Test: `backend/tests/test_edition_api.py`

**Interfaces:**
- Produces: `EditionItemEntry` with `type`, `published_at`, `source`,
  `summary`, `body`, `author`, `image` (all optional except the existing
  fields); consumed by the regenerated OpenAPI client (Task 4) and, later,
  the reader's `adapt.ts`.

- [ ] **Step 1: Write the failing test** — in `backend/tests/test_edition_api.py`,
  extend `_paper_with_item` with an optional payload passthrough (add
  `payload: dict[str, object] | None = None` to its signature and forward it
  to `seed_item`), then add:

```python
async def test_get_edition_returns_reading_fields(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(
        session,
        user,
        payload={
            "summary": "Preview.",
            "author": "Ada",
            "body": [{"kind": "paragraph", "text": "Full text."}],
            "image": {"url": "https://img.test/1.png"},
        },
    )
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/editions/{edition}")
    assert response.status_code == 200, response.text
    (item,) = response.json()["items"]
    assert item["type"] == "article"
    assert item["summary"] == "Preview."
    assert item["author"] == "Ada"
    assert item["body"] == [{"kind": "paragraph", "text": "Full text."}]
    assert item["image"] == {"url": "https://img.test/1.png"}
    assert item["source"] == "alpha"  # seed_source names the source by alias
    assert item["published_at"] == (NOW - timedelta(hours=1)).isoformat()
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest backend/tests/test_edition_api.py::test_get_edition_returns_reading_fields -q`
Expected: FAIL — `item["type"]` KeyError (field absent).

- [ ] **Step 3: Implement**

  `backend/tests/compose_fixtures.py` — `seed_item` gains
  `payload: dict[str, object] | None = None`; the INSERT's `'{}'::jsonb`
  becomes `CAST(:payload AS jsonb)` with `"payload": json.dumps(payload or {})`
  in the params (add `import json` at the top).

  `backend/app/schemas/editions.py`:

```python
class EditionItemEntry(BaseModel):
    section_key: str
    position: int
    type: str | None = None
    title: str | None = None
    url: str | None = None
    published_at: datetime | None = None
    source: str | None = None
    summary: str | None = None
    body: list[dict[str, object]] | None = None
    author: str | None = None
    image: dict[str, object] | None = None
    reasons: list[dict[str, object]]
```

  `backend/app/api/v1/editions.py` — in `get_edition`, extend the item query's
  select list with `v.type, v.published_at, v.payload`, add a module-level
  helper, and build entries through it:

```python
def _source_name(
    reasons: list[dict[str, object]], frozen_sources: dict[str, object]
) -> str | None:
    """The source's display name via the matched_feed reason (ADR-0010)."""
    for reason in reasons:
        if reason.get("code") != "matched_feed":
            continue
        params = reason.get("params")
        alias = params.get("alias") if isinstance(params, dict) else None
        if not isinstance(alias, str):
            return None
        source = frozen_sources.get(alias)
        if isinstance(source, dict) and isinstance(source.get("name"), str):
            return source["name"]
        return alias
    return None
```

  Entry construction inside `get_edition` (replacing the current
  `EditionItemEntry(...)` list comprehension):

```python
        items = []
        for r in rows.mappings():
            payload = r["payload"] if isinstance(r["payload"], dict) else {}
            items.append(
                EditionItemEntry(
                    section_key=r["section_key"],
                    position=r["position"],
                    type=r["type"],
                    title=r["title"],
                    url=r["url"],
                    published_at=r["published_at"],
                    source=_source_name(r["reasons"], edition["frozen_sources"]),
                    summary=payload.get("summary"),
                    body=payload.get("body"),
                    author=payload.get("author"),
                    image=payload.get("image"),
                    reasons=r["reasons"],
                )
            )
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest backend/tests/test_edition_api.py -q`
Expected: PASS (new test + all existing edition API tests).

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas/editions.py backend/app/api/v1/editions.py \
    backend/tests/compose_fixtures.py backend/tests/test_edition_api.py
git commit -m "editions: detail endpoint returns type, date, source, summary, body, author, image"
```

### Task 4: Regenerate the OpenAPI client, verify, close out

**Files:**
- Regenerated: `openapi.json`, `frontend/src/lib/api/generated/client.ts`

- [ ] **Step 1: Regenerate**

Run: `make docs-openapi`
Expected: `openapi.json` and the generated client change; `git diff` shows the
new `EditionItemEntry` fields.

- [ ] **Step 2: Full verification**

Run: `make verify-fast`
Expected: ruff, pyrefly, lint-imports, pytest, svelte-check all pass.

- [ ] **Step 3: Commit**

```bash
git add openapi.json frontend/src/lib/api/generated/client.ts
git commit -m "openapi: regenerate client with the reading fields"
```

- [ ] **Step 4: Close out**

Fill `## Progress`, `## Artifacts`, `## Claims`, `## Terminal Status` in this
file, then:

Run: `uv run harness/bin/harness.py task update TASK-DK0005 --status READY_FOR_REVIEW`
Expected: the gate runs `make verify-fast` and accepts the transition.

## Progress
- 2026-10-14: Design approved (ADR-0010). Branch `feat/full-text-articles`
  cut from main `c2c008e`. Live Substack feed verified to carry full content
  in `content:encoded`; ElementTree rejects a real body → `html.parser` chosen.
  Feed full-content checker spun out to issue #33.
- 2026-10-14: Task 1 — `html_to_blocks` converter (10 tests). Plan's
  list-flattening code had two bugs (inner `</ul>` closed the outer list;
  `_item` text never reached `_list["items"]`); fixed with a nesting-depth
  counter and direct append to `items`.
- 2026-10-14: Task 2 — body wired into `_item`/`_rss_item`/`_atom_entry`;
  excerpt-only and summary-only entries are dropped; `payload.image` from the
  first image block. 23 tests pass.
- 2026-10-14: Task 3 — `EditionItemEntry` gains type, published_at, source,
  summary, body, author, image; `_source_name` resolves the display name via
  the `matched_feed` reason; `seed_item` fixture takes a payload. 12 edition
  API tests pass.
- 2026-10-14: Task 4 — `get_edition` declared `response_model=EditionDetailResponse`
  (the route returned a bare JSONResponse, so the Edition models were absent
  from the spec entirely); `make docs-openapi` regenerated `openapi.json` and
  the TS client with all 12 fields. `make verify-fast` green (388 passed).

## Recall
### api
- [INBOX] (api, candidate:import-linter,layering) Importing a repository directly in the API layer failed the import-linter contract: entry points may not touch repositories

## Artifacts
- `docs/adr/0010-full-text-articles-body-blocks.md`
- `plugins/rss/rss/__init__.py` (`html_to_blocks`, body wiring)
- `backend/app/api/v1/editions.py`, `backend/app/schemas/editions.py`
- `backend/tests/test_rss_body.py`, `backend/tests/test_plugin_rss.py`,
  `backend/tests/test_edition_api.py`, `backend/tests/compose_fixtures.py`
- `openapi.json`, `frontend/src/lib/api/generated/client.ts` (regenerated)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run pytest backend/tests/test_rss_body.py backend/tests/test_plugin_rss.py backend/tests/test_edition_api.py -q
  result: 45 passed
- kind: gate_passed
  command: make verify-fast
  result: pass (ruff, pyrefly, import-linter, pytest 388 passed, svelte-check 0 errors)
- kind: criterion_met
  command: python3 -c "import json; spec=json.load(open('openapi.json')); print(sorted(spec['components']['schemas']['EditionItemEntry']['properties']))"
  result: all 12 fields present (type, published_at, source, summary, body, author, image + existing)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW — all 4 tasks done, 5 commits on
  `feat/full-text-articles`, `make verify-fast` green, OpenAPI client
  regenerated with the reading fields.
- **Next action:** human review; on merge, move this file to
  `harness/tasks/done/`. Reader frontend mapping is a follow-up after
  issue #18 merges (communicate the block schema to the reader author).
- **PR:** pending (branch `feat/full-text-articles`)
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
