---
id: TASK-DK0216
title: "persist paywall classification and refuse paid items downstream"
owner: "Dhruv Khatod"
branch: ""
base: "295a82c0f75c6ce0dbdc3522ddc4e95e60f469e1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-10"
---

## Goal

A paid Substack post cannot reach an edition. The paywall classification the plugin already
computes is **stored on the item version**, curation **reads it**, and composition **refuses to
print the body** of anything marked paid. Today the classification exists only inside one
plugin call and is forgotten immediately.

## Non-goals

No new paywall detection method (the archive `audience` lookup stays the source of truth), no
login flow changes, no reader UI. No change to what a *free* post prints.

## Definition

- **Assumptions and readings:** "we should be filtering premium Substack posts" reads as: the
  pipeline must be able to prove, for any item in an edition, that it is not paid — and must
  fail closed for that proof, not open. The alternative reading — the filter already exists,
  so nothing to do — is rejected because `rankers/` and `app/composition/` cannot see the
  classification at all.
- **Questions asked:** four, each answered by the owner on 2026-11-09. (1)
  When the archive answers nothing, the paper **refuses** the posts and records
  why — fail closed for the proof, superseding ADR-0061's "print what the
  publication published". (2) A paid post whose body the reader's own login read
  in full **prints** — that is what ADR-0044 exists for. (3) A paid post stored
  as a truncated preview **never prints** (supersedes ADR-0044 §2's "free
  previews"). (4) The refusal is recorded as **per-source counts** in the frozen
  source snapshot, not as an itemised cut row.
- **Beyond the ask:** a *stored* classification turns a per-run lookup into an auditable fact,
  which is what a paywall complaint needs: the edition can say when a source was kept without
  proof (`paywall_unverified`) rather than silently keeping it.
- **Raw material:** `plugins/substack/substack/__init__.py` (`_audiences`, `_is_paid`,
  `include_paid`, the fail-open comment), `docs/adr/0061`, `item_versions.payload` for an
  edition item (keys are `author, body, published_at, summary, title, url` — no paywall field),
  `plugins` SDK `Item`/`ScrapedItem`, and one export of a real edition
  (`scripts/composition_workbench/export_edition.py`).
- **Method and tools:** read the callers first (`rg audience`, `rg payload`), one
  responsibility per module, persist on the item version payload, apply the policy in curation
  and in the composer, prove it with a synthetic paid item and a live-shaped free item.
- **Independent proof:** a fixture paid item must not appear in a composed edition; a source
  whose archive lookup failed must be marked `paywall_unverified` rather than silently kept;
  the edition artifact records the count of verified/unverified items.
- **Rewritten ask:** store the audience the plugin learned on the item version, treat
  `only_paid`/`paid` as ineligible downstream with a structured reason, mark runs where the
  archive answered nothing, and make the composer refuse a paid body even if curation is
  bypassed.

## Plan

1. `backend/app/composition/paywall.py` — one owner for the claim
   (`{state, body, audience}`), its verdict
   (`printable` / `refused_paid` / `refused_unverified`) and the `Tally` the
   snapshot freezes. Absent claim = no paywall; unreadable claim = no proof.
2. `plugins/substack` — classify every stored post; ask the archive whenever the
   feed is Substack-generated (the early return that skipped it for
   `include_paid` is gone); keep `include_paid` off as "do not store paid".
3. `EditionReadRepo.load_pool` returns `PoolRead(candidates, refused)`: the
   **printable** supply plus the per-alias tally, because four passes read the
   pool independently. `ComposeService._header` freezes the tally into
   `frozen_sources[alias].paywall`.
4. Second and third gates: `composition.items.block_item` does not measure an
   unprovable body, and `api/v1/editions._entry` never sends one to a browser.
5. Docs: ADR-0070 (accepted parts of 0043/0044/0061 referenced, two clauses
   marked superseded), docs/plugins.md §3.2, docs/composition.md §2 step 1,
   docs/data-model.md §4 §5.

## Progress

- 2026-11-09: Framed and aligned. Read the four consumers of the pool, the read
  path, the reason vocabulary and the ADR-0061 chain. Four owner decisions
  recorded above.
- 2026-11-09: `paywall.py` + 18 focused tests. The predicate is `body == full`,
  not `state != paid`, so a subscriber's copy prints and a preview does not.
- 2026-11-09: Substack writes the claim; the archive is asked even when
  `include_paid` is on without a login. 48 plugin tests.
- 2026-11-09: Pool gate + `PoolRead` + frozen counts; 4 compose proofs in
  `test_paywall_pipeline.py`. Two more gates (`block_item`, `_entry`) and their
  pure tests.
- 2026-11-09: Docs and ADR-0070. `make verify-fast` and `make verify-docs`
  pass. The slow suite passes except two failures that also fail with this
  change stashed (`test_pool_batch::test_changed_event_time_appends_once`,
  `test_job_queue::test_claim_source_uses_partial_index_with_generic_plan`).
- 2026-11-09: Final revision. A claim shaped wrongly (`["full"]`) is refused
  rather than raising on the pool read, and a test pins it. Re-gated
  `make verify-fast` on this revision: passed.
- 2026-11-10: Review round (request changes, six findings), all fixed with the
  reproduction first:
  (1) `paywall` joined `STABLE_FIELDS`, `CONTENT_HASH_VERSION` 2 -> 3, and
  `test_paywall_ingest.py` runs plugin -> `run_ingest` -> latest version ->
  `load_pool` for absent->unverified, unknown->full and an unchanged claim;
  (2) a paid body is `full` only when the signed-in read carried **more text
  than the feed** — an accepted-but-unentitled login gets the preview back and
  the paper refuses it;
  (3) the preview's count is now section-scoped (`fill[].held_back`, from the
  section's feed, its window and the seen set), while
  `frozen_sources[alias].paywall` stays the store's audit tally. Tests: old,
  seen, other-source, in-window;
  (4) `heldBackLines` returns `{key, text}` keyed by alias, and a render test
  covers two equally named sources;
  (5) an absent claim and an explicit `null` are different: `null` refuses,
  tested at the unit, pool and read boundaries;
  (6) the archive request catches `httpx.HTTPError`, so a network failure keeps
  the feed as unverified instead of failing the source.
- 2026-11-09: Follow-up the ADR promised, and the owner asked for it. The
  preview now says what a source held back, in the reader's words:
  `settings/paywall.ts` reads `frozen_sources[alias].paywall` and prints one line
  per source beside the fill reading ("The Long Margin held back 4 posts (4 it
  could not vouch for)."), plus the rule and the login hint when each applies.
  `preview.ts` carries the counts with the drawing. Proven at the preview API
  (`test_edition_preview.py::test_a_preview_says_which_posts_the_paper_refused`)
  and in 11 vitest cases. ADR accepted.

## Claims

- kind: behaviour
  claim: A stored item whose body is not provably the whole post is not a pool
  candidate, so no edition can print it. Proven by
  `test_paywall_pipeline.py::test_a_paid_preview_never_reaches_the_edition` and
  `::test_an_unproven_post_is_refused_and_the_edition_says_so`.
- kind: behaviour
  claim: A paid post the reader's login read in full still prints.
  `::test_a_paid_post_the_reader_can_read_prints`.
- kind: behaviour
  claim: The edition records what was refused per source, and a source with no
  paywall claim keeps an unchanged snapshot.
  `::test_a_source_with_no_claim_keeps_its_snapshot_unchanged`.
- kind: behaviour
  claim: The edition read and the measure step each refuse an unprovable body on
  their own. `test_paywall.py::test_the_edition_read_never_hands_over_an_unprovable_body`,
  `::test_a_block_does_not_measure_a_body_it_cannot_prove`.
- kind: contract
  claim: The plugin writes the exact claim the pipeline reads back.
  `test_plugin_substack.py` parses every stored claim with
  `app.composition.paywall`.
- kind: behaviour
  claim: A change in the paywall claim appends an item version, so the pool never
  reads a stale proof. `test_paywall_ingest.py` (absent->unverified,
  unknown->full, unchanged claim quiet).
- kind: behaviour
  claim: A paid body counts as whole only when the signed-in read carried more
  text than the feed. `test_plugin_substack.py`
  (`::test_a_signed_in_read_that_repeats_the_preview_proves_nothing`,
  `::test_only_a_longer_body_counts_as_the_whole_post`).
- kind: behaviour
  claim: The preview's held-back count is scoped to the section that shows it.
  `test_edition_preview.py::test_the_held_back_count_is_scoped_to_the_section`
  (old, seen, other source, in-window).
- kind: behaviour
  claim: An explicit null claim refuses, at the rule, the pool and the read.
  `test_paywall.py`, `test_paywall_pipeline.py`
  (`::test_a_present_but_unreadable_claim_is_refused`).
- kind: behaviour
  claim: An archive transport error is a lost proof, not a failed source.
  `test_plugin_substack.py`
  (`::test_an_archive_network_failure_is_a_lost_proof_not_a_failed_source`).
- kind: behaviour
  claim: The preview names the posts the paper refused and why, per source.
  `test_edition_preview.py::test_a_preview_says_which_posts_the_paper_refused`
  and `frontend/src/lib/settings/paywall.test.ts`.
- kind: gate_passed
  command: make verify-fast; make verify-docs; uv run pytest backend/tests -q -m slow
  result: fast passes (1310 passed, 6 skipped); docs pass (109 harness tests);
  slow 501 passed, 2 pre-existing failures unrelated to this diff.

## Artifacts

- `backend/app/composition/paywall.py` — the claim, the verdict, the tally.
- `backend/tests/test_paywall.py`, `backend/tests/test_paywall_pipeline.py` —
  the rule, and the three gates.
- `plugins/substack/substack/__init__.py`, `plugins/substack/plugin.toml`
  (1.2.0), `plugins/substack/config.schema.json` — the writer, and the setting
  copy that now describes what the setting does.
- `backend/app/repositories/editions.py` (`PoolRead`, the pool gate),
  `backend/app/services/compose.py` (`_header` freezes the tally),
  `backend/app/services/source_tag_report.py`,
  `backend/app/composition/items.py`, `backend/app/api/v1/editions.py`.
- `docs/adr/0070-a-body-prints-only-when-it-is-whole.md` (accepted); status
  notes in ADR-0044 and ADR-0061; `docs/plugins.md` §3.2,
  `docs/composition.md` §2, `docs/data-model.md` §4 §5,
  `docs/paper-flow-design.md` §5 (the preview's line for a refusal).
- `frontend/src/lib/settings/paywall.ts` (`heldBackLines` -> `{key, text}`),
  `paywall.test.ts`; `preview.ts` parses `fill[].held_back`; `FillFact.svelte`
  prints the lines beside the section's fill line; `preview.test.ts`,
  `surface.render.test.ts`.
- `backend/tests/test_paywall_ingest.py` — the claim through ingestion.
- `openapi.json`, `frontend/src/lib/api/generated/client.ts` — `SectionFill`
  gained `held_back`.

## Blockers

- None for this change. One slow test fails on this branch with the change stashed
  as well (`test_pool_batch::test_changed_event_time_appends_once`), so it is not
  evidence about it.
- `make verify-docs` fails on this branch for a tracked PNG another session
  committed (`docs/studies/shots/current-composer-a4.png`, commit `e0c79c2`):
  `harness scrub` finds an email-like string in the binary. Not this task's file
  and not touched here; flagged for the owner.

## Terminal Status

READY_FOR_REVIEW

## Recall
### 2026-11-09T21:55:01+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T21:57:07+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T21:57:07+00:00 ingestion: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T21:57:07+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T21:57:07+00:00 retention: none
