# Notebook source discovery for synthesis

**Status:** approved for bounded implementation by the user in the 2026-10-28 in-session design review. Personas remain design hypotheses, not research findings.
**Task:** TASK-DK0061. **Owner of catalog decisions:** this document and its reviewed API ADR. Existing identity, annotation, appearance and retention rules remain owned by their canonical documents.

## Intent

Help a person turn reading into an idea of their own. A note is not a container for one article. It can develop over time from several articles and other notes, without losing the distinction between evidence and the writer's words.

The user chose discovery across all saved reading, not an edition-bound picker or a list restricted to articles already attached to notes. “All saved reading” means content currently stored for this account; it must not imply that every fetched article is retained forever. Static inspection found no active pruning service: current automatic retention loss was not reproduced. The documented never-prune-latest policy is not yet an implemented/tested retention engine.

This design is part of the existing notebook. It is not a new research dashboard, collection/moodboard subsystem or external search engine.

## HCI personas: design hypotheses

These personas are invented planning tools. They are not findings from interviews, usage analytics or usability testing. Evaluate complete tasks and failure recovery, not demographic decoration.

| Persona | Context and goal | Frustration | Success criterion |
| --- | --- | --- | --- |
| Maya, the daily reader | Reads between other commitments; wants to preserve one useful idea and continue. | Setup chores, choosing a classification before thinking, losing her place. | Captures or attaches useful reading without a mandatory metadata step; returns to the same article and writing. |
| Arjun, the synthesizer | Develops an evergreen argument over multiple sessions from different publications, dates and earlier notes. | Searching one edition at a time; reopening a picker for each source; confusing quoted evidence with his own claim. | Finds and inspects several relevant sources, adds them deliberately, keeps exact passages, and writes without replacing his main note. |
| Elena, the knowledge gardener | Returns to a growing notebook after weeks or months to connect and revise ideas. | Similar titles, missing provenance, rigid classifications, accidental removal of useful work. | Recognises the right source, follows evidence and note links, and changes relationships without deleting prose or shared annotations. |

### Walkthrough: an evergreen note

1. Arjun opens a note about an idea, not a particular publication. He writes a provisional claim.
2. He opens **Add source** and searches the account's stored reading. No paper or edition is required first.
3. Results distinguish similar titles with publication/source and date. One result per stable article avoids treating every fetched revision as a different source.
4. He inspects a candidate beside his writing before attaching it. Inspection alone changes no relationship and creates no note.
5. He attaches the article explicitly. The search context remains available so he can add another publication or an older article without starting again.
6. He reads the sources, keeps specific passages, and writes his own synthesis. Article attachments and exact-version kept passages remain visibly different.
7. He uses existing note references to connect an earlier idea. A note remains an independently editable document, not a copied article or an automatically created wrapper.
8. He returns later. The note's words, attached reading, kept passages and useful provenance still make sense. A changed or unavailable source is labelled honestly; no title-based substitution occurs.

Maya must be able to take the short path: attach the current article through the existing reader action, or choose a recent result. Elena must be able to take the return path: inspect provenance and detach a relationship without losing independently kept material.

## Proposed interaction

### Entry points

- **Sources → Add source** is always available when a real editable note can receive an attachment, including when it has no sources yet.
- The writing-side Sources field uses the same discovery interaction, not a second picker with different results or semantics. It stays collapsible; metadata is not a prerequisite to writing.
- The existing reader-side Keep article remains the fast path. No duplicate control or new note-creation threshold is introduced.

### Discovery lives in the reference margin

Keep the centre note as the editing target. Reuse the notebook's existing margin and responsive overlay, rather than stacking a modal over a source reader over a note.

```text
Desktop
[ Library ] [ Evergreen note                    ] [ Sources              ]
            [ My own argument continues here   ] [ Find saved reading…  ]
            [                                  ] [ Result + provenance  ]
            [                                  ] [ Preview     Attach   ]
            [                                  ] [ Attached ✓           ]
            [                                  ] [ More results         ]
```

This is a structural sketch, not a new visual theme. On a phone, the same task uses the existing full-pane reference overlay with a clear return to writing.

- Opening the picker focuses its search field; closing returns to the invoking control or a sensible surviving fallback.
- Empty query shows a finite recent set, not an endless activity feed. No relevance claim is made for recency order.
- Typed search is account-wide. Any later filter is explicit, removable and optional; edition is never a hidden prerequisite.
- The first such filter is **Seen only** (ADR-0035), on by default: it keeps
  items the system has printed for this account (`profile_item_seen`). Turning
  it off searches the whole stored pool, as ADR-0028 defined it.
- Results are bounded and paged by the server. The interface reports only counts it actually knows, with explicit further-page controls rather than infinite scroll.
- Keep query, page and useful result position while previewing, attaching or returning from a source. A note/account change cannot carry an attachment target into another note.
- A result shows title, a distinguishable publication/source label and date when known. Missing metadata is labelled or omitted, never invented. Stable IDs, not title equality, determine duplicate/attached state.

### Preview and attach are separate actions

- **Preview** opens the existing source reader; **Back to results** restores discovery context. Preview must not attach, modify the central body or create a source note.
- **Attach** writes one explicit article relationship using the existing note/item API. It does not paste article text into the body or pin every annotation.
- The picker remains available for adding several sources. Each row owns its pending/success/error state; one failed attachment does not discard successful additions or the query.
- Already attached results show an understandable state and cannot queue duplicate writes. No new bulk-attachment transaction is required merely to support several sources.
- A completion for a previously selected note/account cannot update the current note's relationship display. A successful old-note write remains an old-note write; it is not misreported as the new target's attachment.
- Removing an attachment keeps the existing semantics: do not delete the article, other notes' relationships, shared annotations, independently kept passages or prose.

### Sources and notes are different objects

The synthesizer can already reference other notes and read them in the margin, but the current selection helper writes title-based links. Those are not a durable-reference guarantee after rename. The fresh builder review flagged this gap.

Planner decision: newly created references chosen from a known note must use its persisted stable ID and a readable label, using the existing supported link syntax. Resolve that ID to the local editing key within the current session as well as after reload. Do not serialize a temporary draft key as a permanent ID; a target awaiting server identity is not yet a durable-link target. Prove select→rename→follow→reload for a note created in the same session. Preserve legacy title links with their current explicit unique/ambiguous/unresolved behavior; do not rewrite all bodies or guess a target. This small frontend identity correction belongs in the synthesis foundation, not a relation-schema migration.

Do not label a note as an article or quietly insert its contents into the current document.

A unified typed Sources relation for articles and notes was a recommendation in the earlier study rationale, not a shipped backend contract. This catalog checkpoint must not pretend such relations already exist. Whether to add explicit note-to-note source relations is a separate review call; ordinary durable note references remain useful without that migration.

## Design quality and personalization

**Apple-like polish:** precise alignment, restrained hierarchy, consistent action labels and states, no shifting targets during clicks, predictable Back/Escape and focus, clear success/failure feedback. No unsolicited motion or decorative cards. Inspect desktop and narrow captures; verify geometry and interaction rather than claiming polish from intent.

**Notion-like personalization:** inherit the user's current theme, accent, type, width and density. Keep optional classifications/properties flexible and existing appearance persistence intact. Do not add more settings, mandatory templates or a block-model rewrite to satisfy a slogan.

Reuse current notebook semantic tokens and fonts. The established neutral palette includes `#f8f8f6` (workspace), `#f4f4f1` (note), `#282b2e` (ink), `#60666b` (secondary text), `#d4d6d5` (boundaries), and theme accent `#36566f`; Sepia and Slate keep their existing corresponding tokens. Results use the current quiet system-font chrome; article/note reading retains existing writing typography. No hard-coded alternate palette in the picker.

## Data and API constraints

The catalog is an additive account-scoped read over the existing pool, not client-side traversal of every paper and edition. The browser still talks only to SvelteKit. A reviewed ADR must define search fields, matching/order, page/cursor validation, returned provenance and resource limits before implementation.

- One result identifies an owned stable item and its deterministic latest stored version. Select the latest version **before** applying content filters; otherwise a query can surface an obsolete matching revision and mislabel it as current.
- Search scope must be visible and accurate. Do not present title-only lookup as full-content search or SQL row limits as proof of indexed/scalable retrieval.
- No body payload is required in search-result rows. Use the existing owned source reader for content inspection and preserve block order and exact annotation anchors.
- Item types are open. Do not assume all stored objects have an article body; disclose supported preview/attachment types instead of crashing or silently inventing text.
- Every repository query and joined target must respect authenticated account ownership. Query/cursor errors are not empty results; another user's resource remains 404.
- Existing item/version immutability is unchanged. No external URL fetch, manual-import plugin, hosted search service or local-vault protocol is part of this checkpoint.
- Retain existing provenance semantics: article attachments follow latest saved content, while kept passages pin exact versions. An item-level attachment is not a snapshot of the article as first attached. No silent upgrade of existing attachments to historical-version pins.
- Retention review found a documented never-prune-latest policy and a skipped survival test because the pruning service is not implemented (`backend/tests/test_composition_pending.py`). There is no evidence of a current automatic-pruning defect. Building that unrelated engine is not a prerequisite to catalog discovery, but any future implementation must enforce the documented floor and test attached/latest and exact-kept recovery before it can run. Do not promise archival permanence, backup or recovery from account/item deletion.

## Scenario-based acceptance

- **Daily capture:** current-article and recent-result paths work without classification; closing/returning preserves writing and source position.
- **Synthesis:** find material outside every edition and outside existing note attachments; preview and attach several same/different-titled articles across publications/time without resetting query or changing the editing target.
- **Return:** reopen the evergreen note, follow exact kept evidence and latest-saved article relationships, and distinguish similar titles by provenance. Exercise retention, not just immediate reload.
- **Failure:** failed search is distinguishable from no results; retry retains query. One failed attachment is retryable and does not undo other attachments. Delayed search or attachment responses cannot borrow another note/account's identity.
- **Accessibility:** complete search, preview, attachment and return with keyboard; no hover-only actions. Verify Escape ownership and IME behavior, visible focus, narrow overlays and suitable touch targets. Synthetic keyboard tests are not physical-device or screen-reader qualification.
- **Scale:** exercise a realistic seeded corpus, bounded result rendering and pagination. Record actual query plans/latency with hardware and dataset basis; no unmeasured 10,000-item performance claim.
- **Compatibility:** preserve annotation, draft, body autosave, title commit/cancel, appearance and retained-pin regressions. Run fast/full gates, generated-contract drift and independent Chromium/WebKit journeys.

## Feasibility findings and proposed technical direction

Static review is recorded in `harness-local/scratch/notebook-catalog/terra-feasibility.md`; no runtime/scale claim follows from that review.

- A new account-scoped read over owned `items` and deterministic latest `item_versions` can discover uncomposed, unattached reading. Include archived/disabled sources: an ingestion setting must not hide stored evidence. Source names are current names, not frozen edition aliases. Do not deduplicate different source identities by URL/title.
- Select latest version before filtering/querying. Bound all joined tables by owner, not only the outer item. Reuse existing typed API/error/session-proxy conventions; never expose source configuration or secrets.
- Proposed result metadata: stable item ID, latest version ID, source ID/name, type, optional title/URL/publication date and saved-version date. Body payload stays out of catalog rows. The existing read doors provide preview content.
- Propose a finite recent-results page for empty search, and literal case-insensitive keyword matching over title, source name, summary and textual body blocks for typed search. Every keyword must match; do not match JSON keys/image URLs by serializing the entire payload. List-item text counts as content. The reviewed ADR must fix exact bounds, normalization, order and cursor validation. No fuzzy/semantic/Obsidian-compatible search claim.
- Prefer deterministic keyset pagination with bounded metadata rows over loading the whole corpus into the browser. Item creation time plus ID is a stable paging order; changing latest-content timestamps must not move an item across cursor boundaries. Search is live, not an immutable multi-request snapshot; changing content can change membership, and explicit refresh restarts discovery.
- No new search dependency or relation schema is inherently required. SQL scans are not proof of scale: use a representative seeded corpus and inspect query plans/latency before accepting the retrieval strategy. Native PostgreSQL indexing is an escalation if measurement requires it, not an automatic hosted-search project.
- Note-to-note source relations and arbitrary URL import are not already available. Preserve existing note linking and keep a new manual-ingestion/plugin feature outside this catalog contract.

## Review before implementation

The fresh builder review's important product question was resolved against the existing stable-note-identity rule: new selector-created note references must be stable-ID links. The user then approved the interaction and bounded read contract (ADR-0028) through the in-session decision gate. Implementation proceeds in reviewed slices: stable selected-note references, scoped stored-reading retrieval, then integrated discovery/attachment. Unmeasured performance and manual-device qualifications are not implied by design approval. Terra implements the approved slices and raises genuine design ambiguities to the planner; routine code choices do not require user interruptions. The catalog work does not silently approve note-relation migrations, URL import or the deferred local-vault connector.
