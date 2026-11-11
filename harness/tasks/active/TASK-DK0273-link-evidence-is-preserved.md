---
id: TASK-DK0273
title: "Link evidence is preserved, and a link is not an advertisement"
owner: "Dhruv Khatod"
branch: ""
base: "c933fa7f096ae817539d717cfb139160296041d3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A source anchor's structure survives extraction far enough to be **inspected**, and the record can say what it saw and
where it stopped. A link is **not known to be** an advertisement: this task classifies nothing, and writes no rule.

## Non-goals

- **No classification.** Blocks are not marked promotional, not marked not-promotional, and no suitability rule is
  authored here. "Unknown" is the answer this task produces. Capturing a link does not authorise excluding the block or
  changing what prints.
- **No URL normalisation.** No query string is stripped, no target is rewritten. The href is stored as captured.
- **No hash carve-out.** Link evidence stays inside `content_hash`; `STABLE_FIELDS` is not widened to exempt it.
- No re-freezing `harness-local/freeze/`, no item-version backfill, no `-m slow` run.
- No text-phrase stopgap list.

## Definition

**Reading.** The manager claimed the frozen payload keeps no `href`, so a link-line rule could not fire. Both halves were
wrong in an instructive way: `_BlockBuilder` treats `<a>` as transparent and drops the target, **and** the existing
`LINK_LINE` rule is a text regex for several names separated by `|` or `·`, so preserving anchors would not have made it
fire either. Meanwhile **accepted ADR-0010** (`docs/adr/0010-full-text-articles-body-blocks.md`, "inline links are
flattened… link URLs are dropped in the MVP") makes this a change to a decision, not the repair of an accident, and
`backend/app/plugins/` is a **gated** doc trigger.

**Assumptions.** (1) Evidence first: keep what the source said, decide later. (2) Existing frozen material cannot acquire
anchors without re-extraction, so it is a *report*, not a recovery. (3) A new field inside `body` is version-significant
until proven otherwise: `content_hash` hashes `STABLE_FIELDS` including `body`, and `CONTENT_HASH_VERSION` exists to make
that a deliberate choice. (4) The dev database has never held a public archive, so the blast radius today is small — the
decision still has to be made before a re-fetch silently mints versions.

**Ambition.** Goal beyond the goal: the engine can *show* the evidence behind a suitability call instead of inferring it
from prose shape. What a top practitioner would do: separate observation from judgment, price the versioning consequence
before writing a byte, and demand counterexamples before any rule exists.

**Decision (owner, 2026-11-11 — option b).** Preserve the link evidence in `body`, keep it inside the hash, store the
original href unmodified, and **accept the one-time dev-DB version churn**. No stripping, no exclusion from the hash, no
general normalisation policy until a real feed shows excessive churn. Drafted as
`docs/adr/0010-amendment-01-link-evidence-is-version-significant.md` (gated: a human merges it with the code).

**Rewritten ask.** Preserve the anchors as evidence beside the unchanged text, prove with the **real ingest path** that
this inserts one version and never mutates the old one, prove a second identical fetch inserts nothing more, prove a
query-only target change stays distinguishable, record the hash-schema reasoning, and keep every block unclassified.

**Falsifiers (the owner's acceptance conditions, in their order).**

1. **One version, on first sight.** Adding link evidence to an existing, text-identical item creates **a new version**,
   driven through the real ingest path (`services/ingest.py`), and the previous version is **not updated** — assert the
   old row's `content_hash` and content are unchanged.
2. **Once only.** A second fetch with identical evidence creates **no further version**.
3. **A target change stays visible.** A payload that differs only in a link's query string produces a different hash and
   is distinguishable — no normalisation hides it.
4. **The hash decision is recorded.** State whether `CONTENT_HASH_VERSION` should be bumped and why; test ingestion, not
   only `content_hash()`.
5. **Nothing is classified.** The three counterexamples (inline citation, article link, linked heading) carry their
   evidence and no promotional meaning; the plan's text for the corpus is byte-identical.

Plus the trace: each frontier named, `intact` or `lost at <function>`. Existing frozen material cannot acquire anchors
without re-extraction, so it is reported as `lost`, never as recovered.

**Shape, if it is ever built** (state in the report, do not implement): multiple links in one paragraph, a relative URL,
nested inline markup inside a link, a linked heading, two links plus punctuation, a link plus a full stop. None of those
may acquire a promotional meaning from a `standalone` flag.

## Evidence plan

- **Consumer and outcome:** the block payload the contract reads; a later suitability decision, made on evidence.
- **Plausible failure:** a field added "to preserve evidence" that silently changes version identity, or a `standalone`
  flag that turns "a paragraph containing one link" into "an advertisement".
- **Falsifier:** the real `content_hash`/`should_insert_version` path, and the four trace frontiers.
- **Valid case that must pass:** the parser's own reproductions (all-link paragraph, inline link) show the drop today.

## Plan

1. Reproduce the drop with both parser cases; publish the four-frontier trace.
2. Preserve the anchors beside the text, text unchanged.
3. Write the five acceptance tests, including the ingest-path version test.
4. Record the `CONTENT_HASH_VERSION` reasoning in the report; rebuild nothing (`harness-local/slice/out/` belongs to
   another round).

## Progress

- 2026-11-11: opened as "preserve the anchors"; narrowed twice on review — first to evidence-only (no rule), then to
  **trace-only**, when the reviewer showed `content_hash` covers `body` and ADR-0010 already decided the drop. Then the
  owner chose **option b** (preserve, hash it, accept the churn), which released the payload change under five acceptance
  conditions. The ADR amendment is drafted.

## Recall

- ADR-0010: inline link URLs are dropped in the MVP — an accepted decision, so preserved links need an amendment.
- `harness/harness.toml`: `backend/app/plugins/` and `backend/app/fetch/` are **gated** (draft an ADR; a human merges).

## Artifacts

### 1. The two parser reproductions (HEAD aee1b1e; `feedparse.py` byte-identical to HEAD)

```
ALL-LINK paragraph:
  html   : <p><a href="https://longreads.example/the-vanishing-river">The Vanishing River</a></p>
  blocks : [{"kind": "paragraph", "text": "The Vanishing River"}]

ONE INLINE link:
  html   : <p>The filing (<a href="https://court.example/docket-41">docket 41</a>) names three officials.</p>
  blocks : [{"kind": "paragraph", "text": "The filing (docket 41) names three officials."}]
```

`_BlockBuilder.handle_starttag` treats `a` like `span` (its own comment lists it as transparent). The
text survives; the target does not. This is ADR-0010's decision: "Inline formatting (bold,
italic, links) is flattened to plain text: link URLs are dropped in the MVP."

### 2. The trace, frontier by frontier

| # | frontier | status of the anchor's target |
|---|---|---|
| 0 | source HTML (in the fetch) | **intact** - the `<a href>` is in the feed's `content:encoded` |
| 1 | HTML -> block | **lost at `_BlockBuilder.handle_starttag`** - `href` is never read |
| 1b | HTML -> block, body over 200 chars | **lost even earlier, at `_belongs`** - `trafilatura.extract(include_links=False)` removes the anchor *and its text*, so the match fails and the whole block is filtered out |
| 2 | block -> `payload.body` | **lost (inherited)** - `_item` copies the block verbatim; nothing is lost here and nothing is gained |
| 3 | payload -> frozen snapshot | **lost (inherited)** - the snapshot is a copy of `payload.body`; 144 blocks, keys `kind`/`text`/`level`/`url`/`alt`/`items`, no `href` |
| 4 | freeze -> contract | **lost (inherited)** - `contract._body` returns `envelope["body"]`, `_paragraphs` selects `kind == "paragraph"` and reads `text` |

**The anchor's target is lost at frontier 1, before any block exists.** Every later frontier is a
faithful copy of that text-only block, so none of them can recover a target. For a body long
enough to be extracted there is a second loss (1b) that comes first for a link-only paragraph.
What is *not* lost: the item's own address (`payload.url`), and an image's `url`. Only an anchor's
target is gone.

**Evidence per leg.**

Leg 1 (`html_to_blocks`) - the two blocks above.

Leg 1b (`article_blocks`, one long paragraph plus the same two): the all-link paragraph is
**absent**, the inline-link sentence is present:

```
{"kind": "paragraph", "text": "The story runs long enough to read as an article, ..."}
{"kind": "paragraph", "text": "The filing (docket 41) names three officials."}
```

caused by the extractor, verified directly:

```
EXTRACTED: '<html>...<p>The story runs long enough to read as an article, ...</p>
                <p>The filing (docket 41) names three officials.</p>...'
BELONGS all-link: False
```

The loss is shape-dependent: a paragraph that is *only* a link never reaches a long body's blocks,
while an inline link survives because the sentence keeps its other words.

Leg 2 (`_item`) - `parse_feed` on the two-paragraph feed returns exactly:

```json
[{"kind": "paragraph", "text": "The Vanishing River"},
 {"kind": "paragraph", "text": "The filing (docket 41) names three officials."}]
```

No key other than `kind`/`text` exists to carry a target.

Leg 3 (the real artifact) - `harness-local/freeze/long-read/material.json` (edition
`7c510ca9-3606-4414-ba42-7839ffe06704`, 4 items, 144 blocks):

```
blocks: 144 | every key used: ['alt', 'items', 'kind', 'text', 'url']
items: 4 | href anywhere: False
```

The four `url` keys are `image` blocks. Real case: `item-00` (Blackbird Spyplane) blocks 1-3 are
the publication's three house-promo lines, one link each in the source; in the snapshot they are
plain paragraphs. The printed witness agrees: `harness-local/slice/out/long-read/ledger.json`
(sha256 `f2fed32520912c207fa460a5…`, 24 150 bytes) holds no `href`; its `reading` rows are
`{item, block, kind, text, items, url, occurrence}` and `url` is null on every text row.

Leg 4 - live on `item-00`:

```
contract._body(envelope)[:2]   -> [{"kind": "paragraph", "text": "Our interviews with Adam Sandler, ..."}, ...]
contract._paragraphs(body)[:4] -> [0, 1, 2, 3]
```

**Not recoverable, by any downstream step.** The raw HTML of the frozen edition is not in the repo
(`freeze/long-read/manifest.yaml` records sources; `export_edition.py` reads neither
`frozen_sources` nor `frozen_layout`), and a stored version cannot acquire anchors without
re-extraction. The trace is a report on where evidence was lost, not a recovery.

### 3. Is a link record version-significant? - yes (`backend/tests/test_ingest_content_fields.py`)

Test: `test_a_link_record_appends_a_version_on_the_next_fetch`,
`test_a_rotated_tracking_target_appends_a_version_by_itself`,
`test_an_unchanged_link_record_does_not_append_a_version`. They run the real insertion path:
`parse_feed` -> `_version_row` -> `content_hash` / `should_insert_version`. One feed, the record
added by hand (the shape ADR-0010 would have to be amended to allow), then its query string
rotated:

| payload | `content_hash` (sha256) | `content_hash_version` | insert vs. previous? |
|---|---|---|---|
| plain - what the plugin emits today | `8c2bafbaf5a25de812f47aba41cbb614ee20533642a6a1757d9e99a0d30aa1fc` | 3 | - |
| + `links[0]` on block 0 | `b4306d76a84cb11dbc037ccba151499e169acb1d21320b64b3bc796e5d687fb9` | 3 | **yes** |
| same link, `?utm_source=rss` | `352fee904540eb36c59fff2e0d48f2d239cc9a4bd673d16b8f967a362b675153` | 3 | **yes** |
| unchanged link again | `b4306d76…` | 3 | no (control) |

So the first fetch after such a field lands appends **one extra version per item that carries a
link**, and a rotating tracking parameter appends one per rotation with no visible change. `body`
is in `STABLE_FIELDS` and `content_hash` hashes the whole subtree, so this holds for any nested
key, not only links. `CONTENT_HASH_VERSION` is 3 today; it marks a *reinterpretation* of stored
payloads, and an old payload still hashes to itself here, so nothing forces it to move - but
whether a link record counts as content is the owner's decision (see Blockers).

### 4. The three counterexamples, unclassified

Reported, not asserted: no code claims a promotional meaning for any of them.

| counterexample | block the parser emits today | what a `standalone`-style flag would say |
|---|---|---|
| inline citation - `The filing (<a href="…/docket-41">docket 41</a>) names three officials.` | one paragraph, sentence intact, target lost | `standalone: false` |
| link to another article - `<a href="…/why-the-river-vanished">Why the river vanished</a>` alone in a paragraph | one paragraph "Why the river vanished", target lost | `standalone: true` |
| linked heading - `<h2><a href="…/notes">Notes</a></h2>` | `heading level 2`, target lost | `standalone: true` |

`segments.segment(body, item_title="A story").exclusions == ()` for all three in the current tree:
nothing excludes them, and nothing in this task added a rule. The observation and the judgment
stay apart: nothing distinguishes "an investigation citing docket 41" from "a shop link" at the
parser, and `standalone` does not distinguish them either.

### 5. Not done, and reverted

- A working prototype of the payload field was written and **reverted**; `backend/app/plugins/feedparse.py`
  and the two test files it touched are byte-identical to HEAD (`git diff --exit-code` clean). The
  reverted patch is at `/tmp/dk0273-reverted-hunks.diff`, outside the tree. What it would have
  emitted, per block: `links: [{text, href, standalone}]`.
- No `docs/plugins.md` change, no ADR: `backend/app/plugins/` is a gated trigger and ADR-0010 is
  accepted, so both are owner actions.
- `harness-local/freeze/` and item versions untouched.


## Claims

<!-- Each claim: a sentence, then the evidence. No claim without a command. -->

1. The parser drops an anchor's target before any block exists. **Evidence:**
   `uv run --project backend python -c 'from app.plugins import feedparse as f; print(f.html_to_blocks("<p><a href=\"https://x.test/a\">T</a></p>"))'`
   -> `[{'kind': 'paragraph', 'text': 'T'}]`. **Not proved:** that a reader of the block would
   call the line an advertisement either way.
2. A paragraph that is only a link is dropped whole from a body over 200 characters. **Evidence:**
   `article_blocks(<long page>)` returns the filler and the inline-link sentence, not the link-only
   paragraph, and `f._belongs({'kind': 'paragraph', 'text': 'The Vanishing River'},
   f._normalise_text(<trafilatura output>))` is `False`. **Not proved:** which share of real
   sources write such a line (the dev corpus is one edition).
3. The frozen `long-read` material holds no anchor target. **Evidence:** reading
   `harness-local/freeze/long-read/material.json` -> 144 blocks across 4 items, key set
   `['alt', 'items', 'kind', 'text', 'url']`, `'href' in json.dumps(material)` is `False`; the
   ledger `harness-local/slice/out/long-read/ledger.json` is likewise `href`-free. **Not proved:**
   that the source HTML of those four items looked like the two reproductions (it is not stored).
4. Nothing below the parser is a second chance: the payload copies the block and the contract reads
   `text`. **Evidence:** `_item` assigns `payload["body"] = body`; `contract._body(envelope)[:2]`
   and `contract._paragraphs(body)` on `item-00` print text-only blocks. **Not proved:** that a
   future consumer will not invent a target from prose.
5. A link record inside a block is version-significant. **Evidence:**
   `uv run --project backend pytest backend/tests/test_ingest_content_fields.py -q` -> 22 passed;
   the three new tests show plain `8c2bafba…` vs linked `b4306d76…` vs rotated `352fee90…`, each
   step inserting, and an unchanged link not inserting. **Not proved:** how many stored items would
   mint a version on their next fetch (no archive exists to count).
6. No plugin code changed. **Evidence:** `git diff --exit-code -- backend/app/plugins` -> exit 0,
   no output. **Not proved:** nothing beyond the working tree at HEAD `aee1b1e`.

## Blockers

- None. The owner chose **option b** on 2026-11-11: preserve, hash it, accept the churn. The ADR amendment is drafted and
  waits for the owner's approval line, which is the gated trigger's human step — the code may land with the draft.

## Terminal Status

- IN_PROGRESS

## Verification

- `uv run pytest backend/tests -k "plugin or feed or ingest" -q`
- the hash/insertion test from falsifier 2, with its two payloads and both hashes printed
