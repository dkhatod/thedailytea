---
id: TASK-DK0273
title: "Link evidence is preserved, and a link is not an advertisement"
owner: "Dhruv Khatod"
branch: ""
base: "c933fa7f096ae817539d717cfb139160296041d3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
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
- 2026-11-11: implemented. `{text, href, standalone, at}` on every text-bearing block; `blocks.py` split out; the plan
  prints the same text with and without the evidence; ingest appends one version on first sight and none on a repeat.
  `CONTENT_HASH_VERSION` stays 3 (nothing is reinterpreted). Frontier 1b (a link-only paragraph on a long body) is
  still lost and is reported, not fixed.

## Recall

- ADR-0010: inline link URLs are dropped in the MVP — an accepted decision, so preserved links need an amendment.
- `harness/harness.toml`: `backend/app/plugins/` and `backend/app/fetch/` are **gated** (draft an ADR; a human merges).

## Artifacts

### 1. The two parser reproductions (taken at HEAD `aee1b1e`, before the change)

```
ALL-LINK paragraph:
  html   : <p><a href="https://longreads.example/the-vanishing-river">The Vanishing River</a></p>
  blocks : [{"kind": "paragraph", "text": "The Vanishing River"}]

ONE INLINE link:
  html   : <p>The filing (<a href="https://court.example/docket-41">docket 41</a>) names three officials.</p>
  blocks : [{"kind": "paragraph", "text": "The filing (docket 41) names three officials."}]
```

`_BlockBuilder.handle_starttag` treated `a` like `span` (its own comment listed it as transparent). The
text survived; the target did not. This was ADR-0010's decision: "Inline formatting (bold, italic,
links) is flattened to plain text: link URLs are dropped in the MVP" — reversed by amendment 01, so
both cases now carry `links: [{text, href, standalone, at}]` and the text is byte-identical.

### 2. The trace, frontier by frontier

| # | frontier | before this change | after this change (new fetches) |
|---|---|---|---|
| 0 | source HTML (in the fetch) | **intact** | **intact** - the `<a href>` is in `content:encoded` |
| 1 | HTML -> block | **lost at `_BlockBuilder.handle_starttag`** | **intact at `_BlockBuilder._anchor`** - `{text, href, standalone, at}` |
| 1b | HTML -> block, body over 200 chars | **lost at `_belongs`** | **still lost at `_belongs`** - see below |
| 2 | block -> `payload.body` | lost (inherited) | **intact** - `_item` copies the block, evidence included |
| 3 | payload -> frozen snapshot | **lost** (144 blocks, no `href`) | **lost for existing material, intact for the next fetch** - the snapshot cannot acquire anchors without re-extraction |
| 4 | freeze -> contract | lost (inherited) | **carried but not read** - `contract._body` passes the block through; nothing reads `links` yet |

**Frontier 1b is still lost.** `trafilatura.extract(..., include_links=False)` drops the anchor *and
its text*, so on a body over 200 characters a paragraph that is **only** a link never becomes a
block, and its evidence with it. An inline link survives because the sentence keeps its other words.
Verified after the change: the long page returns the filler paragraph and the inline-link sentence,
not "The Vanishing River". Fixing it changes what prints, so it is a decision on `_belongs`, not a
parser patch; `test_a_link_only_paragraph_is_still_lost_to_the_extractor` records it.

**Before the change the target was lost at frontier 1, before any block existed**, and every later
frontier was a faithful copy of that text-only block. That is why existing frozen material is
reported **lost** and never as recovered: it is a copy, and a copy cannot grow an anchor.
What was never lost: the item's own address (`payload.url`) and an image's `url`.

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

### 3. Is a link record version-significant? - yes, and it is kept inside the hash

The owner decided option **b** (`docs/adr/0010-amendment-01-link-evidence-is-version-significant.md`):
preserve, hash it, store the href unmodified, accept the churn. Measured with the emitted block
through the real insertion path (`html_to_blocks` -> `_version_row` -> `content_hash` /
`should_insert_version`):

| payload | `content_hash` (sha256) | `content_hash_version` | insert vs. previous? |
|---|---|---|---|
| no link in the source | `474a7a1e8ce391ac00ac80e11b98a74f16a5a458ae777dfa43f9c95817b37102` | 3 | - |
| `?utm_source=rss` link | `2ec6fbed1bd6be0b0ba33e8b8f9f35319ba5173ba8521f8c821f4804298486e7` | 3 | **yes** |
| same text, `?utm_source=email` | `d397bb71541d8b8aeaf3864153ec3f47a4d8afa3ba5bb55cf926a44e1caebc08` | 3 | **yes** |
| the same link again | `2ec6fbed…` | 3 | no (control) |

So the first fetch after this lands appends **one extra version per item that carries a link**, and
a rotating tracking parameter appends one per rotation with no visible change. `body` is in
`STABLE_FIELDS` and `content_hash` hashes the whole subtree, so this holds for any nested key, not
only links.

**`CONTENT_HASH_VERSION` is not bumped, and stays 3.** The marker exists for a change in *what is
hashed* — a stored payload reinterpreted under a new rule. Nothing is reinterpreted here: `body`
was always hashed, and an item stored before this still hashes to itself. The payload simply says
more now. Pinned by `test_the_hash_schema_did_not_change_so_the_version_does_not_move`, so a bump
would have to be a deliberate edit, and the row-level facts by
`backend/tests/test_dk0273_link_evidence.py` (below).

### 4. The three counterexamples, unclassified

Carried, and left unclassified: no code claims a promotional meaning for any of them.

| counterexample | block the parser emits now | `standalone` |
|---|---|---|
| inline citation - `The filing (<a href="…/docket-41">docket 41</a>) names three officials.` | one paragraph, sentence intact, `links[0].at = 12` | `false` |
| link to another article - `<a href="…/why-the-river-vanished">Why the river vanished</a>` alone in a paragraph | one paragraph, `links[0].at = 0` | `true` |
| linked heading - `<h2><a href="…/notes">Notes</a></h2>` | `heading level 2`, `links[0].at = 0` | `true` |

`segments.segment(body, item_title="A story").exclusions == ()` for all three in the current tree:
nothing excludes them, and nothing in this task added a rule. The observation and the judgment
stay apart: nothing distinguishes "an investigation citing docket 41" from "a shop link" at the
parser, and `standalone` does not distinguish them either.

### 5. What changed, and the owner's five conditions

Shipped shape, per block, only when the block's HTML carried an anchor:

```json
{"kind": "paragraph", "text": "The harbour clock lost 128 minutes in the storm.",
 "links": [{"text": "storm", "href": "https://example.test/storm?utm_source=rss",
            "standalone": false, "at": 42}]}
```

`href` is the target as captured (no query string stripped, no rewriting), `at` is the anchor's
character offset in the block's text (`null` when a picture or line break split the anchor), and
`standalone` means the text it sits in — the block's, or one list item's — is nothing but that link.

| # | owner's condition | test | red -> green |
|---|---|---|---|
| 1 | one version on first sight, previous row untouched | `test_dk0273_link_evidence.py::test_the_first_fetch_with_evidence_appends_one_version_and_keeps_the_old_row` (through `run_ingest`) | 12 failed -> 59 passed (the attach step disabled, then restored) |
| 2 | a second identical fetch adds nothing | same test, last assertion | same run |
| 3 | a target change stays visible | `test_a_rotated_target_stays_distinguishable` | same run |
| 4 | the hash decision is recorded | `test_the_hash_schema_did_not_change_so_the_version_does_not_move` + `content_hash_version = 3` read off the rows | same run |
| 5 | nothing classified; printed text identical | `test_a_link_is_never_marked_promotional` (3 cases), `test_link_evidence_changes_no_printed_character`, `test_the_plan_prints_the_same_text_with_and_without_link_evidence` | same run |

Files changed:

- `backend/app/plugins/blocks.py` (**new**): the block set and the HTML walk, split out of
  `feedparse.py`. `check_sizes.py` is a gate and `feedparse.py` was already at its recorded 737
  lines; the additions crossed it, so the unrelated responsibility moved instead of raising a
  ceiling (AGENTS.md, "split before you grow"). `feedparse` imports `html_to_blocks` back, so
  `app.plugins.feedparse.html_to_blocks` and the SDK surface are unchanged; 579 + 264 lines.
- `backend/app/plugins/feedparse.py`: now imports the converter; extraction, the ad policy, the
  image policy and item assembly stay here.
- `docs/plugins.md` §3.1: the block shape, the "a link is not a verdict" rule, the version
  consequence, and the extraction loss below.
- `backend/tests/test_dk0273_link_evidence.py` (**new**): all five conditions, the plan-text A/B,
  and the cheap hash witness.
- `backend/tests/test_rss_body.py`: `test_link_text_kept_url_dropped` **moved** out (the file sits
  exactly at its 450-line budget, and the case now asserts a shape that test forbade); the same
  case is `test_a_link_text_is_kept_and_its_target_sits_beside_it` in the new file. 444 lines.
- `backend/tests/test_dk0164_relationship_probe.py`: it asserted the old drop; same line count.

No ADR was written: the amendment is the manager's draft. `harness-local/freeze/` and stored item
versions are untouched.


## Claims

<!-- Each claim: a sentence, then the evidence. No claim without a command. -->

1. A block now carries its anchor as evidence, and the text is untouched. **Evidence:**
   `uv run --project backend pytest backend/tests/test_rss_body.py -q` -> 50 passed;
   `html_to_blocks('<p><a href="https://x.test/a">T</a></p>')` ->
   `[{'kind': 'paragraph', 'text': 'T', 'links': [{'text': 'T', 'href': 'https://x.test/a',
   'standalone': True, 'at': 0}]}]`. **Not proved:** that a reader of the block would call the
   line an advertisement either way — nothing here classifies.
2. A paragraph that is only a link is still dropped whole from a body over 200 characters.
   **Evidence:** `article_blocks(<long page>)` returns the filler and the inline-link sentence, not
   the link-only paragraph; `test_a_link_only_paragraph_is_still_lost_to_the_extractor` passes.
   **Not proved:** how much of the corpus is written that way (one dev edition).
3. The frozen `long-read` material holds no anchor target and cannot acquire one. **Evidence:**
   `harness-local/freeze/long-read/material.json` -> 144 blocks across 4 items, key set
   `['alt', 'items', 'kind', 'text', 'url']`, `'href' in json.dumps(material)` is `False`; the
   ledger is likewise `href`-free. **Not proved:** that those four items' source HTML looked like
   the reproductions (it is not stored).
4. The payload copies the block, and no consumer reads the evidence yet. **Evidence:**
   `_item` assigns `payload["body"] = body`; `contract._body` passes the block through and
   `_paragraphs` selects on `kind`, and `"harbour-clock" not in <plan json>`
   (`test_the_plan_hides_the_evidence_itself`). **Not proved:** that a future consumer reads the
   evidence honestly.
5. A link record inside a block is version-significant, and ingest is where that shows. **Evidence:**
   `uv run --project backend pytest backend/tests/test_dk0273_link_evidence.py -q` -> 5 passed,
   including two through `run_ingest`; plain `474a7a1e…` vs linked `2ec6fbed…` vs rotated
   `d397bb71…`, each step inserting, an unchanged link not inserting, and the old row's `id`,
   `content_hash` and payload unchanged. **Not proved:** how many stored items mint a version on
   their next fetch (no archive exists to count) — dev-DB churn only.
6. `CONTENT_HASH_VERSION` stays 3 because nothing is reinterpreted. **Evidence:**
   `test_the_hash_schema_did_not_change_so_the_version_does_not_move` asserts the constant and that
   the same payload hashes to itself; the row tests read `content_hash_version = 3`. **Not proved:**
   that no future shape change inside `body` deserves a bump; that is a per-change judgement.

## Blockers

- None. The owner chose **option b** on 2026-11-11: preserve, hash it, accept the churn. The ADR amendment is
  **accepted** (`54c9ecd`) and merges with this code, which is what the gated trigger asks for.
- **Reported, not fixed: frontier 1b.** A paragraph that is *only* a link is still dropped from a body over 200
  characters by the extractor + `_belongs`, so its evidence never reaches the payload. Fixing it changes what prints, so
  it needs its own decision (`test_a_link_only_paragraph_is_still_lost_to_the_extractor` records the current fact).

## Terminal Status

- IN_PROGRESS

## Verification

| command | result |
|---|---|
| `uv run ruff check backend` | 2 errors, both in another agent's files (`pagination.py:880` B905, `test_composition_split_devices.py:51` E501); `ruff check` on this task's five files: **All checks passed** |
| `uv run pyrefly check backend` | 14 errors, all in `test_composition_split_devices.py` (another agent's untracked file); this task's files: none |
| `uv run python scripts/check_sizes.py` | `534 files, 14 over ceiling, 463 budgets, 0 problem(s)` |
| `uv run pytest backend/tests -k "plugin or feed or ingest" -q` | `333 passed, 2190 deselected` |
| `uv run pytest backend/tests -q -m "not slow"` | `1989 passed, 7 skipped` |
| `uv run pytest backend/tests/test_dk0273_link_evidence.py -q` | `18 passed` (file-scoped: it holds the two `slow` row tests; `-m slow` itself was not run) |
| `uv run lint-imports` | `5 kept, 0 broken` (the plugins boundary survives the split) |

Ruff and pyrefly are red on two files this task did not touch; they are the composition round's
in-flight work, not this change.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
