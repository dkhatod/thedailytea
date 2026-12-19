---
governs: scripts/e2e_observation_class.py
verified: 2026-12-16
---
# Bombadil trial design — one surface, one invariant, one falsifier

**TL;DR:** one surface, one invariant, one falsifier for a ten-night trial; the method is unchanged and the surface moved to the source-settings card on `/papers/[slug]/sources` (approved 16 Dec 2026).
**Surface revision (2026-12-16).** The owner ruled the first design's surface — the paper-settings
v5 page — old and unused ("we dont use paper settings v5 btw, it's old… but yes we can run trials
for other pages"). The **method** below is unchanged; the **surface** moved to a page the tree
mounts today, the source-settings card on `/papers/[slug]/sources`. The old v5 surface, its
`make bombadil-settings` and its owner are withdrawn; every count was re-derived at
`land/final5` = `0947fc175`.
**Approval (`Approved:`):** 2026-12-16 — the owner's ruling above; the 10 nights count from this
date, and nothing runs on a pull request.
**Delete after:** `2026-12-26` (10 nights from `Approved:`). The date is read by
`scripts/tests/test_bombadil_trial.py`, which fails from 2026-12-27 until the trial is deleted:
remove the spec, the dependency, the make target, the nightly job and the dispatcher
(`.github/workflows/bombadil-night-dispatch.yml`, from `main` too) — no renewal by silence.
**Installed:** dev-only dependency `@antithesishq/bombadil@0.8.1` (`frontend/package.json`), one
spec `frontend/bombadil/source-settings.ts`, one `make` target `bombadil-sources` (`Makefile`,
added in the same commit as the spec), one nightly job `bombadil-sources`
(`.github/workflows/nightly.yml`, `schedule` + `workflow_dispatch` only).
**How nights 2–10 run.** GitHub starts a `schedule:` workflow only from the default branch
(`main`), and `main`'s `nightly.yml` carries no `bombadil-sources` job; `land/final5` is not the
default branch, so its own `schedule:` never fires. Night 1 (2026-12-16) was a manual
`gh workflow run nightly.yml --ref land/final5`: run `49819398551`, `bombadil-sources` job
green, artifact `bombadil-sources-49819398551-1`. Nights 2–10 use that same dispatch once a
night from `.github/workflows/bombadil-night-dispatch.yml` on `main`: cron 08:37 UTC,
`actions: write` confined to its one job, and a date window of 2026-12-17..2026-12-25 UTC
(nights 2–10) so a forgotten removal cannot buy an eleventh night. The owner copies that one
file to `main` before 2026-12-17 08:37 UTC; until then, or if the dispatcher is unavailable,
run the command by hand each night. The expiry is a fixed date from `Approved:` and a missed
dispatch never extends it. A night counts if at least one `nightly.yml` run on `land/final5`
that UTC date has a `bombadil-sources` job (the run's overall conclusion also reflects its
other jobs — night 1 was red in seven unrelated jobs while `bombadil-sources` was green — so
count the job, not the conclusion); the count is GitHub's run history, nothing tracked writes
it: `gh run list -w nightly.yml -b land/final5 -e workflow_dispatch -L 30 --json databaseId,createdAt`
then `gh run view <id> --json jobs --jq '.jobs[] | select(.name=="bombadil-sources") | .startedAt'`
per run — count distinct UTC dates.

## The counts, re-derived before designing on them
At `land/final5` = `0947fc175`, from `uv run --no-project python scripts/e2e_observation_class.py --json`
(the tree moved 25+ commits from `52c5eb8ff`; the classification did not move):
**441** browser tests in **62** files — **move 18** (plan-level), **DOM contract 232**,
**pixels 90**, **sequence 101**; `delete-candidate` 41 is a review flag, not a fifth class;
1 `test.fixme` (440 active).
CI coverage: **11 `@smoke`**, **361 nightly**, **69 never in CI** in 5 files (`reader` 46,
`magazine-motion` 9, `page-geometry` 6, `pinch-motion` 5, `page-calibration` 3), **6
conditionally skipped**.
The 41 delete-candidates triaged by hand (`evidence/e2e-triage.md`, base `3660b1e70`): **1 true
duplicate** (`routes/papers/edition.api.e2e.ts:70`, covered by `routes/home/covers.e2e.ts:171`),
33 different state, 7 keep. Bombadil is not that duplicate's reason.

## Surface: the source-settings card on `/papers/[slug]/sources`
Route `/papers/[slug]/sources` (ADR-0140: sources belong to a paper); the card opens by
`?settings=<source id>` and saves through the same route's `save` action. `/sources?settings=<id>`
forwards there with the query (`frontend/src/routes/sources/+page.server.ts:204`). Fixture:
`frontend/tests/fake-api.mjs` with the seeded cookie `tdt_session=e2e`, default paper
`00000000-0000-4000-8000-000000000001` and source `30000000-0000-4000-8000-000000000001`; the
trial's origin is
`http://localhost:4273/papers/00000000-0000-4000-8000-000000000001/sources?settings=30000000-0000-4000-8000-000000000001`.
Why this surface:
- **It has sequence tests to measure against.** The `/sources` route's 7 files carry **54**
  tests — **15 sequence**, 31 DOM contract, 7 pixels, 1 plan-level, **1 `@smoke`**. The card's own
  file, `frontend/src/routes/sources/settings.e2e.ts` (19 tests, 4 sequence), names the ones a
  trial result would argue about: `:41` ("opens a native modal with identity, compact controls,
  defaults and keyboard dismissal", `@smoke`), `:65` ("closes from the × and from Cancel on a
  direct-URL card"), `:174` ("navigating between sources does not reuse a saved draft"), `:286`
  ("popup errors preserve the draft; textarea, secret and viewport resizing settle without
  effects"); plus `look-menu.e2e.ts:31` and `tags.e2e.ts:85` on the same URL.
- **It is bounded state.** One schema-driven form plus one JSON editor inside one `<dialog>`,
  one Save (`POST /sources?settings=<id>&/save`), a fake API in memory restarted per run (each
  `make bombadil-sources` boots a fresh `node tests/fake-api.mjs`), a seeded session cookie. No
  pointer gestures, no zoom, no magazine, no cross-tab races. The spec exports no default
  navigation/scroll/pointer generators: clicks are filtered to points inside
  `.source-settings-card`, Escape and the close/cancel links (`href="/sources"`) are dropped, and
  the only actions beyond clicks and typed text are two custom ones (`typeSecret`, `saveCard`).
- **It is one route, not the reader.** Not `/papers/[slug]/settings` (v5, withdrawn) and not the
  reader: `reader.e2e.ts` alone is 46 of the 69 never-in-CI tests and 16 of the 101 sequence
  tests, and its camera/pinch/magazine/history states are where exploration drowns.

## One invariant the tree already believes
> "Browser → SvelteKit → internal FastAPI. Never log secrets or item content." — `AGENTS.md:66`,
> §Non-negotiable contracts.
> "Secret fields are write-only; the app never shows a stored secret." —
> `docs/adr/0014-source-settings-and-secrets.md:16` (accepted, `:3`).
> "Secrets appear only as password inputs". — `docs/adr/0014-source-settings-and-secrets.md:79`.
> "A stored secret cannot reach a response, a log line, or a validation error." —
> `docs/adr/0014-source-settings-and-secrets.md:95`.
The invariant has **two arms, and only one is observable on this fixture**.
**The browser-visible arm is observable and claimed: DOM, browser storage, and console
warnings/errors.** A secret the reader types appears only in that password input — never in the
JSON editor ("Configuration · secrets excluded"), the card's text, an alert, or another control,
never in `localStorage`/`sessionStorage`, and never in a `console.warn`/`console.error` entry —
and once the card marks it stored (`••••••`, "Stored secret") its value is gone from the page.
The spec types a sentinel (`bombadil-secret-7Qx2`) through the card's custom action and exports
three properties over it: `a_secret_appears_only_in_a_password_input`,
`a_saved_secret_is_never_shown`, and `a_secret_is_never_in_storage_or_the_console`
(`frontend/bombadil/source-settings.ts`). Bombadil 0.8.1's `ConsoleEntry` captures only
`warning` and `error` levels: a secret logged with `console.log` (or `info`/`debug`) is invisible
to `state.console`, so that sub-case is outside this property's reach.
**The stored/logged/response arm is not observable here and moves to backend tests.** The fake
API keeps presence only (`secrets: {api_key: {set: true}}`), never stores or returns the value,
and has no log surface; encryption at rest and response-body hygiene are pinned already:
`backend/tests/test_source_settings_db.py:193`
(`test_a_secret_is_stored_encrypted_and_never_returned`), `:237`
(`test_a_secret_cannot_be_smuggled_through_config`), `test_source_settings_rules.py:58`
(`test_secret_status_says_set_or_not_never_the_value`), `:117`
(`test_errors_never_carry_the_offending_value`), `test_source_secrets.py:18`
(`test_ciphertext_does_not_contain_the_plaintext`), `test_source_settings_roundtrip.py:89`
(`test_the_bundle_keeps_secrets_out_of_the_source`). No new backend assertion is needed.
**Default properties kept on:** `noUncaughtExceptions`, `noUnhandledPromiseRejections`,
`noConsoleErrors`. **Turned off:** `noHttpErrorCodes` — a typed invalid config legitimately
answers `422 validation_error` (ADR-0014 §4, `:52`; the boundary is pinned by
`settings.e2e.ts:84` and the rules tests), so a 4xx is not a violation here; 5xx is not
separately observable from browser state. The other defaults are not exported.

## Measurement that decides
- **Falsifier:** **10 nights** from `Approved:`; the threshold is nights, not runs — a night counts
  if at least one run completed (count them from the workflow runs as under "How nights 2–10
  run"), and the decision fires after 10 nights (or earlier if the owner
  stops it, or 5 nights executed with zero human-real violations and ≥80% noise). If Bombadil
  produces **no violation a human calls real** (a defect in the product, replayable and
  reproducible), **delete it** — remove the spec, the dependency, the make target, the nightly
  job and the dispatcher. No "keep for later". Up to 3 runs/night is a cost ceiling, not the sample size. The
  deadline is encoded as `**Delete after:** 2026-12-26` above and enforced by
  `scripts/tests/test_bombadil_trial.py`, not left to prose.
- **Cost ceiling:** `--time-limit=60s` per run, **nightly only** (never `@smoke`/`verify.yml`,
  never on a pull request, never on a laptop by default), at most 3 runs/night
  (`BOMBADIL_RUNS ?= 3`), **hard cap 30 CI-minutes/night and 300 minutes over the trial** (the job
  has `timeout-minutes: 15`). Bombadil 0.8.1 has no `--seed` flag: the trace file is the
  reproduction record, so the ceiling is 1–3 runs, each writing its own `.trace`. The loop stops
  on the first violation (`--exit-on-violation`, non-zero exits break the loop) and the nightly
  job uploads the traces plus the printed `--reproduce` command.
- **Where violations go:** one row each in `evidence/reds.jsonl`. A Bombadil run is not in the
  reader's `SUITES`, so the row is `source: "review"`, owner **`source settings owner`**, expiry
  14 days from `opened` if accepted (or open-until-fixed, still expiring), and `found_by` cites
  `` `make bombadil-sources` `` — the Makefile target added in the same commit as the spec, so
  the citation resolves (a trace path is not a citation `scripts/reds.py` recognises; it goes in
  `cause`):
  ```json
  {"id":"bombadil-sources-<slug>","state":"accepted","source":"review",
   "cause":"<invariant arm violated>: <reproduce command + trace>","introduced_at":"<sha>",
   "owner":"source settings owner","opened":"<date>",
   "found_by":"<date> bombadil trial run at <sha> (`make bombadil-sources`)",
   "accepted":{"expiry":"<opened+14d>","reason":"<fix planned / by design>"}}
  ```
  An expired acceptance is an open red (`make reds` enforces it). A violation that cannot be
  replayed gets no row: it is counted as trial noise and read against the falsifier.
- **Seeded-defect proof (red then green, before the trial counted).** Temporary mutation in
  `frontend/src/lib/settings/SourceSettingsCard.svelte`: `jsonDocument` leaked `secrets:
  secretInputs` into the JSON view; rebuilt, fresh fake API, preview on 4273/4280:
  `bombadil browser test --headless --time-limit=20s --cookie tdt_session=e2e
  --exit-on-violation --output-path /tmp/bomb-red.bin <origin> bombadil/source-settings.ts`
  → **exit 2**, `a_secret_appears_only_in_a_password_input was violated` at `00:00.088`
  (after `typeSecret` at `00:00.037`); `--reproduce /tmp/bomb-red.bin` → **exit 2**,
  "Reproduction finished, finding 1 violation!"; `make bombadil-sources BOMBADIL_RUNS=1
  BOMBADIL_SECONDS=20` on the same mutation → **exit 2**, same violation. Mutation reverted,
  rebuilt: the same command with `--time-limit=60s` → **exit 0**, "Test finished after time
  limit!", 0 violations (1,640 states); `make bombadil-sources BOMBADIL_RUNS=1
  BOMBADIL_SECONDS=10` → **exit 0**, servers cleaned up.
  The **second seeded defect** covers the storage/console arm: a temporary `$effect` in the same
  card wrote each typed secret to `localStorage` and `console.warn`; rebuilt,
  `make bombadil-sources BOMBADIL_RUNS=1 BOMBADIL_SECONDS=10` → **exit 2**,
  `a_secret_is_never_in_storage_or_the_console was violated` at `00:00.057`; the same mutation
  with only `console.warn` and with only `localStorage.setItem` each went **exit 2** with that
  violation. Reverted (tree clean), rebuilt: the same command → **exit 0**, 0 violations. The
  whole cycle is reproducible from `evidence/bombadil/seeded-defect.sh`; the committed trace and
  log are `evidence/bombadil/seeded-defect.trace` and `evidence/bombadil/seeded-defect.red.txt`.

## What Playwright keeps — the split, from the classification
| class | n | owner after the trial |
|---|---|---|
| pixels (screenshots, computed style, geometry, contrast) | 90 | **stays in Playwright** — state exploration cannot judge pixels |
| DOM contract (roles, attributes, URLs, SSR) | 232 | **stays in Playwright** — contract, not order of interactions |
| plan-level | 18 | **moves to python/vitest**, not Bombadil |
| sequence | 101 | **stays in Playwright through the trial**; only a real violation Playwright misses can argue to cut any of them |
| delete-candidate triage | 41 | 1 duplicate dies; 33 different state and 7 keep stay |
Nothing is replaced on day 1. If the trial passes, the first cuttable candidates are the sequence
tests on this one surface (the 4 named in `settings.e2e.ts` and the 11 others on the route), one
at a time, with the classification's proof obligation still required. The other 101 − 15 = 86
sequence tests, the 69 never-in-CI tests and the reader surface are out of the trial's scope.

## Three things that would sink it — and the guard each gets
1. **Property quality** (cries wolf or never fires). Guard: one invariant quoted from AGENTS.md:66
   and ADR-0014 (`:16`, `:79`, `:95`), only the browser-visible arm claimed — DOM, storage and
   console warnings/errors (the stored/logged/response and `console.log` arms stay with the
   backend tests and Playwright); the spec was shown **red on seeded defects** (a JSON view that
   leaks the typed secret; a card that writes it to `localStorage`/`console.warn`) and green on
   the untouched app before the trial starts; the property is reviewed at day 7.
2. **Replayability of a violation** (chaotic exploration prints a trace nobody can reproduce).
   Guard: bounded surface (filtered clicks, two custom actions), `--time-limit=60s`, a trace per
   run uploaded as an artifact and its `--reproduce` command recorded in the row's `cause` (the
   citation stays `` `make bombadil-sources` ``); only violations replayable from that trace or
   by a hand-written Playwright repro count as real.
3. **A surface too stateful to explore** (unreachable states drown the signal). Guard: the
   settings card only — fake API restarted per run, seeded cookie, no gestures/zoom/cross-tab,
   no close/cancel/Escape (the one modal stays open; `reload` keeps the `?settings=` URL);
   noise ratio is tracked, and ≥80% noise over the two weeks is a stop, not a tuning exercise.
**Owner's decision:** the ruling above approved the trial on a page the tree mounts; the trial
runs nightly for 10 nights under the falsifier and ceilings above, and is deleted if it finds
no violation a human calls real. Silence is not approval (`AGENTS.md`).
