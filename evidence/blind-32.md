First move: git coworktree add -b lane/blind-32 /tmp/wt-b32 land/final5

I cut the worktree before anything else because the brief says the standard for
this tree is the `AGENTS.md` in the worktree just cut, not the checkout I was
started in — the shared checkout can be a day old and name rules this tree has
already replaced. So the first command had to produce the tree whose rules I
then read.

## Question

A brand-new reader's first paper: which sources does the first edition draw on,
when is it composed, how is its date chosen, and what does a new reader see on
the home page and the edition page before they have chosen anything?

## Answer (measured on this tree, land/final5 tip b8c3d3c42)

### 1. Which sources the first edition draws on — 14 of 14

`prepare_first_paper` (`backend/app/services/onboarding_prepare.py:57-66`) follows
the whole starter set on a fresh paper: `STARTER_SOURCES` (6 Substack
publications, `backend/app/onboarding/catalog.py:26-79`) plus `CONFIGURED_DEFAULTS`
(5 YouTube, 1 Google News, 1 RSS, 1 web recipe; `backend/app/onboarding/configured_defaults.py`)
— 14 sources, the same list `GET /v1/onboarding/catalog` returns
(`starter_catalog()` = `STARTER_SOURCES + CONFIGURED_DEFAULTS`,
`onboarding_setup.py:19-21`). Every one is pre-checked in `SourcePicker.svelte`;
the reader can untick any, and `POST /v1/onboarding` unlinks only displayed,
unchecked sources (`apply_initial_source_selection`, `onboarding_setup.py:76-90`).
The first edition is then composed from every source linked to the paper at
compose time (`load_sources`, `edition_reads`); `frozen_sources` in the edition
row records each one.

**Measured number (unit: sources out of the 14-entry starter catalog): 14 of 14.**
I ran the real path against a scratch Postgres database created and migrated by
this tree (`alembic upgrade head` -> `000000000042`), with `FakeWeb` and the
real plugins: `/v1/onboarding/catalog` returned 14 entries, `profile_sources`
held 14 rows, and the composed edition No. 1's `frozen_sources` had 14 keys.
The temporary measurement test was deleted before commit.

### 2. When it is composed — immediately on "Create my paper"

`POST /v1/onboarding` -> `create_first_paper` (`services/onboarding.py:60-77`)
enqueues a `compose` job with `slot="onboarding"`, `trigger="manual"`,
`run_at = now`, payload `{trigger: "manual", first_edition: true}`
(`jobs.py:85-97`). The worker claims it on its next tick: `trigger="manual"`
means it refreshes first (`refreshes_before_compose`, `worker.py:140-150`), a
first edition gets the longer refresh budget with no grace period
(`FIRST_EDITION_DEADLINE_S = 300.0`, `refresh.py:45`; `worker.py:342-345`), then
pays owed pictures and composes. The profile's `next_compose_at` (next weekday
07:00 local) is set but does not gate the first edition.

Measured in the same run: job `run_at` `2026-12-16T08:26:38.356370+00:00`,
edition `composed_at` `2026-12-16T08:26:38.359571+00:00` — 3 ms apart, same
worker tick. Opening `/onboarding` before pressing Create builds no edition
(docs/onboarding.md §2): the paper and its 14 links are made by the
`GET /v1/onboarding/paper` prepare call.

### 3. How its date is chosen — the owner's local calendar day at compose time

`edition_header` (`services/edition_header.py:23-34, 36-68`) sets `local_date` to
`now.astimezone(parse_timezone(profile.schedule["timezone"])).date()`, falling
back to the UTC date only if the timezone is missing or unparseable. It is the
day of *compose*, not the scheduled slot, and the timezone is the reader's own
(signup timezone, stored in `profiles.schedule`, `core/papers.py:default_schedule`).
The edition number is `next_edition_number(profile.id)` — No. 1 for a fresh
paper. Both composers read this one header, so curated and legacy papers date
the same way.

Measured: timezone `Pacific/Auckland`, composed 08:26 UTC on 2026-12-16 ->
`local_date = 2026-12-16`, `trigger = manual`, `composer_version = curated/13`.

### 4. What a new reader sees before choosing anything

- `/` redirects to `/home` if a session cookie is present, else `/login`
  (`routes/+page.server.ts`). Signup redirects to `/onboarding`
  (`register/+page.server.ts`); login redirects to `/onboarding` while
  `onboarded === false` (`login/+page.server.ts`).
- **Home page before any edition:** `/home` calls `GET /v1/profiles/default`,
  which *creates* the paper even for a reader who never opened onboarding
  (`paper_creation.py:24-44`: name `"My paper"`, `front_page` layout, default
  weekday 07:00 schedule, `next_compose_at` set), then reads
  `/v1/profiles/{id}/editions` -> empty. With `latest === null` the page renders
  the empty state (`routes/home/+page.svelte:135`): "Your newsstand is waiting."
  / "No editions yet" / "Your first edition starts with the sources you choose.
  Add a source and compose your paper." / "Prepare your first edition" ->
  `/sources`, plus a Settings link. No paper-status banner appears while
  `next_compose_at` is in the future and the worker is alive
  (`paper_status()` returns `None`, `core/paper_status.py:89-113`).
  Note the two entry paths differ: via `/onboarding` the paper already has 14
  linked sources; via `/home` alone it has 0.
- **Edition page before any edition:** `/papers/{paper_id}/editions/1` ->
  `loadEdition` -> `findEdition` finds no edition -> `error(404, 'Edition not found')`
  (`routes/papers/[slug]/editions/[number]/+page.server.ts:9-10`,
  `lib/server/editions.ts:94-131`). `/edition/{id}` -> 404 for a non-UUID, else
  the API's 404 -> `error(404, 'Edition not found')`
  (`routes/edition/[editionId]/+page.server.ts`). Edition `0` or lower -> 404.

## What changed

**No code or behavior change.** The first-edition flow is coherent and already
guarded: `test_onboarding_first_db.py` + `test_onboarding_db.py` (13 passed) pin
the 14-source starter set by name, the curated composer, the default schedule,
the `first_edition` job payload and retry idempotency;
`test_onboarding_catalog.py` + `test_default_paper.py` (11 passed) pass. Nothing
in the tree disagrees with the question's intent.

**One doc correction — `docs/onboarding.md` (the declared source of truth for
this flow). Its §1 listed steps that do not exist in this tree:**
- an *Interests* step ("a pick-list of catalog tags") and sources "matching the
  interests"; `users.interests` exists in the schema (migration 0001) but is
  written by nobody and read by nothing — grep of `backend/app` finds only the
  migration.
- a *Schedule* step; the welcome screen never asks, it saves weekdays 07:00 in
  the reader's timezone.
- "The skip path uses the six Substack publications ... without requiring
  preference selection" — the skip path follows all 14 (the six plus the 8
  configured defaults), as §5 of the same file already said.

I rewrote the intro, §1 and §4 to describe the one welcome screen
(`routes/onboarding/+page.svelte`: SourceManager + pre-checked SourcePicker +
"Create my paper" / "Skip to full settings"). Doc checks green:
`check_doc_citations.py`, `adr_index.py --check`, `harness_docs.py`, `vocab.py`,
`pytest scripts/tests/test_harness_docs.py -q` (11 passed).

## Gap I could not close

- **`docs/user-flows.md` §1 is stale on the same seam and I left it alone.** It
  says opening `/onboarding` calls `GET /v1/onboarding/catalog` and that
  `POST /v1/onboarding` is "one onboarding transaction [that] creates that user's
  paper and source links, marks the user onboarded, and queues a compose". In
  this tree the paper and its 14 source links are created by
  `GET /v1/onboarding/paper` when the welcome screen opens (a GET that writes),
  and `POST /v1/onboarding` only applies the checkbox selection, enqueues the
  compose job and sets `onboarded_at` in one commit. I flagged it rather than
  editing a second doc in a blind lane.
- **The shared local Postgres database could not be used.** The `dailytea`
  database on this machine is at Alembic revision `000000000048` (another
  lane's lineage) and has no `profiles.composer` column, so its rows are not
  this tree's schema. All measurements above ran on a scratch database
  (`b32_test`) created and migrated by this worktree's `alembic upgrade head`
  to `000000000042`; I dropped nothing and touched no existing database.
- **Home empty-state copy.** After `/onboarding` has prepared the paper, `/home`
  still tells the reader "Add a source and compose your paper", though 14
  sources are already followed. That is product copy, not a defect in flow, so
  I did not change it.

## Checks

- `uv run pytest backend/tests/test_onboarding_catalog.py backend/tests/test_default_paper.py -q` -> 11 passed
- `uv run pytest backend/tests/test_onboarding_first_db.py backend/tests/test_onboarding_db.py -q` (scratch DB, `TEST_DATABASE_URL`) -> 13 passed
- doc scripts above + `scripts/tests/test_harness_docs.py` -> all green
