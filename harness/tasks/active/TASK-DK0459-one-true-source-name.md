---
id: TASK-DK0459
title: "one true source name and one alias"
owner: "Dhruv Khatod"
branch: ""
base: "016d4002fb1f9d0c6466a237243dd3e1c6392cfd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0450"]        # Clean lands the name rule in facts before this task moves it
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

A source prints one name in the paper, the Library, the reader and stored-reading search: the
reader's alias, else the name the source states, else the item's literal domain, else nothing;
and the reader can set or reset that alias in the settings source panel, account-wide.

## Non-goals

No per-paper alias (`profile_sources.alias` stays a routing slug and never prints). No
prettified domain. No new `FetchContext` member. No resolution at read time for an edition
that is already composed. No change to the kinds, the look or the page kit. No phone-specific
design beyond the existing sheet.

## Definition

- **Assumptions and readings:** "One name" is the order the owner fixed on 22 November 2026
  (ADR-0088 amendment 10 §8), not a new order. "Account-wide" means one `sources` row per
  user, so the alias rides `sources` and not `profile_sources`. "Reported through the fetch
  result" is read as the existing payload channel (`payload.source_name`), not a new
  `FetchResult` variant, because a run that returns no items has nothing else to report and
  every installed plugin would otherwise change signature. The column is `display_alias`
  because `profile_sources.alias` already exists and means a slug. The full reading, with
  every file:line, is `docs/adr/0095-a-source-has-one-name.md`.
- **Questions asked:** three, put to the owner through `harness-local/inbox/oaknova.md` on
  2026-11-23 (see that file for the recommendation on each): whether `sources.name` stays as
  an internal locator; whether a rename may leave already-composed editions untouched; and
  how far the name may be edited (one place, or from the paper and the reader too). The Plan
  below does not depend on the answers: it keeps `sources.name`, freezes old editions, and
  edits in one place, each the most reversible option.
- **Beyond the ask:** Prove the resolver from a table of cases (alias·stated, alias·none,
  stated·none, domain only, empty address, `www.` host, a stated name that is only
  whitespace) instead of from the three surfaces that happen to call it; and prove that no
  owner label can print, by asserting that no surfaced name equals `sources.name`.
- **Raw material:** ADR-0095 itself; ADR-0088 amendment 10 §8; the owner's panel mockup
  `docs/mockups/curated-edition/settings-v5.html:892-910,913-927` and its shot
  `harness-local/review/shots/settings-v5/desktop-source-panel.png`; Clean's corpus evidence
  `harness-local/agent-workflow/evidence/r11-clean/{mining.md:45,diff.md:26}` (773 versions:
  522 domain, 251 stated, 0 owner labels, all 773 without `payload.source_name`).
- **Method and tools:** test-driven: the resolver's case table and one failing test per
  surface before its change. `uv run pytest` on the touched files under
  `harness-local/agent-workflow/memguard.sh 2000 600`. `uv run ruff`, `uv run pyrefly`,
  `make check-sizes`, and the harness gate at READY_FOR_REVIEW.
- **Independent proof:** an independent reviewer reads 20 composed items from a real corpus
  day and 20 stored editions and checks three things: no printed name equals a source label,
  every printed domain is literal, and a renamed source prints the new name in the next
  edition only. A DB query proves no row outside the user's own set changed.
- **Rewritten ask:** Give each source one name, resolved in one pure function from alias →
  stated name → literal domain → none; keep the stated name on the source, reported by the
  plugin through `payload.source_name` and lifted by ingest; let the reader set and reset the
  alias from the settings source panel with a provenance line; and make the paper, the
  Library, the reader and search all print that one name.

Spec: `docs/adr/0095-a-source-has-one-name.md`. Owner's order:
`docs/adr/0088-amendment-10-the-edited-paper.md` §8.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** four consumers — the curated flow's `printed_source_name`, the
  edition-entry API that the reader renders, `SourceOut` for the Library and the settings
  panel, and `ItemSearchResult` for stored-reading search. Every one must print the
  resolver's `text`, and the panel must show its `kind`.
- **Plausible failure:** a surface keeps its own fallback (the frozen label, the `SourceOut`
  name) and prints `theverge` again while the tests' happy path passes; or the resolver's
  `domain` branch keeps a case the payload already lowercased away, so two spellings of one
  host print.
- **Falsifier:** a test per surface asserting the printed value for a source with an alias, a
  source with only a stated name and a source with only a domain, plus a test that no printed
  name equals any `sources.name` in the fixture; a valid case that must still pass: a source
  with a stated name and no alias prints the stated name unchanged, and an item with no host
  prints no source line.

## Plan

Phases follow the doc-trigger tiers of ADR-0095: **phase 1 and 2 are blocked until the owner
accepts `docs/adr/0095-a-source-has-one-name.md`** (gated: plugin boundary and schema).

1. **Doc gate (blocks everything below).** The owner accepts ADR-0095. Nothing in phases 2–5
   starts before that, because each one touches a `gated` path.
2. **The plugin and fetch seam first** (`gated`: `backend/app/plugins/`, `backend/app/fetch/`).
   `feedparse.parse_feed` keeps setting `payload.source_name`; the `youtube` plugin also sets
   it from the channel title. Document the key in `docs/plugins.md` §3 as SDK 1.6.0 and bump
   `SDK_VERSION`. Tests: an RSS feed with a channel title, an Atom feed with a `<title>`, a
   YouTube entry with an author name, and a feed with no title (no key written).
3. **Storage and the lift** (`gated`: `backend/migrations/`, `backend/app/repositories/`). One
   migration adds `stated_name` and `display_alias` with their checks and backfills
   `stated_name` from the newest stored version per source; `SourceRepository` gains
   `set_stated_name`, `get_name_parts` and `set_display_alias`, all `user_id`-scoped;
   `services/ingest.py` lifts the run's title into `stated_name`. Declare the migration in the
   retention registry check if it asks. Tests: the lift writes, a run with no title writes
   nothing, another user's source is `NotFoundError`, the backfill leaves a label-only source
   NULL.
4. **The resolver, and the four consumers.** New `backend/app/core/sources/names.py` with the
   case table; `curated/facts/build.py` loses `_source_name` and copies
   `StoredVersion.{source_name,source_name_kind}`; `services/curated_compose.py`,
   `services/edition_header.py` (frozen `{name, kind}`), `services/sources.py` and
   `services/item_search.py` call it; `contracts/facts.py` adds `alias` to the kind, raises
   `SCHEMA_VERSION`, and ADR-0088 amendment 10 §8 records the new value. Clean's
   `test_curated_clean_names.py` expectations move to the resolver's test with Clean notified
   on the swarm. One test guards the alias trap: an item whose body contains the reader's
   alias keeps that sentence (the chrome rule reads the stated-or-domain name only,
   ADR-0095 §1).
5. **The API** (`gated`: `backend/app/api/`, `auto`: `openapi.json`). `SourceOut` gains
   `display_name`, `name_kind`, `stated_name`; `PUT /v1/sources/{source_id}/name` takes
   `{name: string | null}` and returns the updated `SourceOut`; 404 for another user's source,
   422 for an empty or over-long name; regenerate the client and commit the drift.
6. **The panel** (`frontend/src/`, no trigger). The settings source card's title becomes the
   editable name with the provenance line and Reset, as §5 of the ADR states; the paper and
   the reader stay read-only. `make check-sizes` on the touched Svelte files.
7. **Rollout check.** Re-run the name probe over a corpus day and record the new
   `kind` counts beside the old ones (522 domain / 251 stated), plus one screenshot per
   surface for the owner.

## Progress
- 2026-11-22 (OakNova, manager rulings on ADR-0095's three questions; the owner may overturn):
  1. `sources.name` stays as an internal locator, never printed (a). Overwriting it would
     silently change title trimming and search, which this task does not own.
  2. Editions freeze the resolved name at compose (a). `editions` are immutable, and a
     rename must not rewrite a paper already read.
  3. One place edits the name: the settings source panel (a). This is the owner's 22 Nov
     words. Tap-to-rename in the reader is a later, separate change.
  Also: keep `payload.source_name` as the reporting channel (no new FetchResult variant).
  - 2026-11-22: the owner ACCEPTED ADR-0095. The gated phases may proceed.
  Sequencing: start after Ledger7 releases `openapi.json`, the client and
  `flow/desks.py`. The ADR needs the owner's acceptance before the plugin and migration
  phases (gated).

- 2026-11-23: ADR-0095 drafted (status proposed) and this task created. No code touched. The
  three owner questions are in `harness-local/inbox/oaknova.md`; the Plan holds the most
  reversible answer to each. Handoff: `harness-local/agent-workflow/evidence/names/handoff.md`.

- 2026-11-23 (Names1, phases 2 and 3; gated paths, ADR-0095 accepted):
  1. **Phase 2, the plugin seam.** `feedparse` already wrote `payload.source_name` for RSS
     and Atom (the ADR says so); the four fixtures that prove it are new, and the YouTube
     plugin now writes the channel title under the same key. `SDK_VERSION` is 1.6.0 and
     `docs/plugins.md` §2 carries the version history and §3 the key. Nothing else changed on
     the plugin boundary: no new `FetchContext` member, no new SDK type.
  2. **Phase 3, storage and the lift.** Revision `0023` adds `sources.stated_name` and
     `sources.display_alias` with their two CHECKs and backfills the stated name from each
     source's newest stored version. **`SourceRepository` is exactly at its 517-line budget**,
     so the three name methods live in a new one-responsibility module,
     `app/repositories/source_names.py` (`SourceNameRepository`: `get_name_parts`,
     `set_stated_name`, `set_display_alias`), all `user_id`-scoped. No ceiling was raised and
     no budget was rewritten. `services/ingest.py` lifts the first non-empty
     `payload.source_name` of an accepted item on a run that is not a failure; a run that
     states nothing leaves the last stated name alone.
  3. Questions sent to the owner (no answer inside 10 minutes, most reversible option taken):
     the new repository module above, and one further reading — `get_name_parts` returns
     `{stated_name, display_alias}` only; the item's address stays the caller's, as §1 of the
     ADR states. A manager who prefers the methods on `SourceRepository` must free ~30 lines
     there first (extract another responsibility), or accept the new module.
  4. `docs/schema.md` was regenerated from a database at head (`scripts/gen_schema_doc.py`),
     which also picked up the already-merged 0021/0022 drift (`profile_sources.desk`,
     `.treatment`, `sources_user_name_idx`, `items_source_created_idx`) that HEAD carried.

## Recall
### 2026-11-23T04:13:38+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-23T04:13:38+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-23T04:15:15+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->
- Not run yet: the implementation session runs `harness recall --domain plugins --for
  TASK-DK0459`, `--domain sources`, `--domain schema`, `--domain composition`, `--domain api`
  before it starts phase 2.

## Artifacts
- `docs/adr/0095-a-source-has-one-name.md` (accepted)
- `harness-local/agent-workflow/evidence/names/handoff.md`
- `harness-local/agent-workflow/evidence/names/phase23-handoff.md` (phases 2 and 3)
- `backend/migrations/versions/20261123_0900_0023_source_names.py`
- `backend/app/repositories/source_names.py`
- `backend/tests/test_plugin_source_name.py`, `backend/tests/test_source_names_db.py`,
  `backend/tests/test_migration_source_names.py`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The design names every seam and its tier | `grep -n "tier" docs/adr/0095-a-source-has-one-name.md` against `harness/harness.toml` `[[doc_triggers.rule]]` | every touched path maps to a tier; no `spec`-tier path is touched | Whether the owner accepts the `gated` reading of `app.core.sources` as untriggered |
| The mapping is true to the code | `grep -n` at each file:line the ADR cites, in the four surfaces | every cited line exists and says what the ADR says | The corpus counts are Clean's probe, not re-run here |
| The alias cannot eat prose | planned test: a body containing the alias, built from a hand-made `StoredVersion` | not run (no code) | The whole chrome rule set at the time of implementation |
| Nothing was implemented | `git status --porcelain docs harness` | one new ADR and one new task file | — |
| A stated name reaches the source from a plugin | `pytest backend/tests/test_plugin_source_name.py backend/tests/test_source_names_db.py -q` (the youtube case was red first) | 6 plugin cases and 8 lift/repository cases pass; the run lifts the first stated name | the other plugins state none, so nothing to lift |
| The stated name survives a run that states nothing, and a failure | `test_source_names_db.py::test_a_run_that_states_no_name_leaves_the_last_one_alone` and `::test_a_failed_run_lifts_nothing` | last stated name kept; a typed failure writes nothing | a run whose items are all invalid (validation refuses them before the lift) |
| Every name method is user-scoped | `test_source_names_db.py::test_another_users_source_is_not_found` | `NotFoundError` on all three, and the other user's row is unchanged | — |
| The migration backfills the newest stated name and invents nothing | `pytest backend/tests/test_migration_source_names.py -q` on a scratch DB (upgrade 0022, seed, upgrade head) | `{stated: "The Verge", label_only: (None, None)}`; a whitespace-only payload states nothing | a source whose newest version is a same-instant tie (no column records append order) |
| The CHECKs hold, and the downgrade undoes the columns | same file, real Postgres | empty/whitespace `stated_name` and a 61-char alias raise `IntegrityError`; 60 chars pass; downgrade to 0022 removes both columns | — |
| The gate is clean for this diff | `ruff check`/`format`, `pyrefly check`, `lint-imports`, `scripts/check_sizes.py`, `gen_schema_doc.py --check`, `harness check --task TASK-DK0459 --fail-on-seam` | ruff clean, pyrefly 0 errors, 13 contracts kept, no size problem in my files, schema doc up to date, seam gate passes | `make verify-fast`/`verify-full` were not run (other lanes in the tree) |
| The test database is at head | `alembic current` on `oak_test` before and after | `000000000023 (head)` both times; the snapshot and downgrade ran on scratch databases | — |

## Not proved

- That an alias-carrying plan looks right on a page: no mockup or shot exists for the paper
  with an alias in place.
- That ingest's lift is safe on every plugin: only RSS, Substack and YouTube state a title.

## Blockers

- None for the design. Phases 2–7 are blocked on the owner's acceptance of ADR-0095.

## Terminal Status

- Docs and design only. The implementation is not started, by the brief.
