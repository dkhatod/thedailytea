---
governs: scripts/e2e_observation_class.py
verified: 2026-12-16
---

# Bombadil trial design — one surface, one invariant, one falsifier

**For the owner to approve or refuse.** Nothing is installed, run or edited by this lane: no
dependency, no spec, no Playwright test, no CI job. Approval covers a dev-only dependency, one
spec file, one `make` target and one nightly job — later, in a lane of its own.

**Approval date (`Approved:`):** ___ (the owner writes the date here or in a Provisional row in
`docs/decisions.md`; the clock below starts that day, and nothing runs before it).

## The counts, re-derived before designing on them

At `land/final5` = `52c5eb8ff`, from `uv run python scripts/e2e_observation_class.py --json`:
**441** browser tests in **62** files — **move 18** (plan-level), **DOM contract 232**,
**pixels 90**, **sequence 101**; `delete-candidate` 41 is a review flag, not a fifth class.
CI coverage: **11 `@smoke`**, **361 nightly**, **69 never in CI** in 5 files (`reader` 46,
`magazine-motion` 9, `page-geometry` 6, `pinch-motion` 5, `page-calibration` 3), **6
conditionally skipped**.

The 41 delete-candidates triaged by hand (`evidence/e2e-triage.md`, commit `e46aa9a83` on
`lane/e2e-triage`, base `land/final5` @ `3660b1e70`): **1 true duplicate** (33 different state,
7 keep). The one duplicate is `routes/papers/edition.api.e2e.ts:70`, covered by
`routes/home/covers.e2e.ts:171`; it dies either way and Bombadil is not its reason.
*(Brief said "pixels (85)"; the classifier says **90**. Everything else matched.)*

## Surface: the paper-settings flow, not the reader

`/papers/[slug]/settings` — the arrival form (days + time), the section **Room / Hide / Move**
controls (ADR-0138), Memory counts with the delayed clear and Undo. Why this surface:

- It has **sequence** tests to measure against: `papers/settings.v5.e2e.ts:81` ("saves the days
  and the time from the plain form") and `:119` ("shows Memory counts, and Undo cancels the
  delayed clear"), plus `reader.e2e.ts:843` ("settings change paper, and a mode change reports a
  real save"), a sequence test in the 69-test never-in-CI file.
- It is **bounded state**: form fields, one Save, one fake API with a per-run reset
  (`POST /__layout-reset?profile=…`), a pre-seeded session cookie. No pointer gestures, no
  zoom, no magazine, no cross-tab races.
- The reader is where exploration goes to drown: 16 sequence tests and 46 never-in-CI, mostly
  camera/pinch/magazine/history — kept out of the trial on purpose (guard 3).

## One invariant the tree already believes

> "`editions` and `item_versions` are append-only. Never update either." — `AGENTS.md`,
> §Non-negotiable contracts.

> "Editions stay immutable: a saved choice changes the *next* edition, never a stored one."
> — `docs/adr/0138-a-reader-states-a-sections-room-hiding-and-order.md` §4 (accepted, 2026-12-06).

The invariant has **two arms, and only one is observable on this surface**. The fixture
(`frontend/tests/fake-api.mjs`) gives the v5 profile only `editions: [{number: 14}]`, has no
`DETAILS` entry for it, no ETag anywhere (the real API's ETag is `backend/app/api/v1/editions.py:122`),
and `POST /v1/profiles/{id}/editions` is 404 for v5. So the browser can show the **persistence
arm only**: after any settled save, reloading `/papers/[slug]/settings` shows the saved choice
(`room: more` / `hidden` / `position`, or the days/time) and the stored value matches.

**The append-only / next-edition arm is not observable on this fixture and moves to a backend
check**: `backend/tests/test_reader_desk_choices.py` already pins that the saved choices become
the composed edition's rooms/hides/order; the approving lane adds one assertion that a settings
save leaves every `editions` row unchanged. Bombadil's custom property claims only persistence.
A foreign paper's settings staying 404 (ADR-0138 §4; AGENTS contract) is an expected outcome, not
a violation.

**Default properties kept on** (Bombadil stock, names checked at install): no uncaught page or
console error, no unhandled rejection, no 5xx/failed internal API request, no enabled control
that does nothing observable. Turned off for this trial: 404-is-error checks (foreign paper is
legitimately 404), reduced-motion/media variations, anything outside the settings routes.
The **one custom property** is the persistence arm above.

## Measurement that decides

- **Falsifier:** **10 nights** from `Approved:`; the threshold is nights, not runs — a night counts
  if at least one run completed, and the decision fires after 10 nights (or earlier if the owner
  stops it, or 5 nights executed with zero human-real violations and ≥80% noise). If Bombadil
  produces **no violation a human calls real** (a defect in the product, replayable and
  reproducible), **delete it** — remove the spec, the dependency and the nightly job. No "keep
  for later". Up to 3 runs/night is a cost ceiling, not the sample size.
- **Cost ceiling:** `--time-limit=60s` per run, **nightly only** (never `@smoke`/`verify.yml`,
  never on a laptop by default), at most 3 runs/night (fixed seed + 2), **hard cap 30
  CI-minutes/night and 300 minutes over the trial**. The job stops on first violation and uploads
  the action trace + seed as an artifact.
- **Where violations go:** one row each in `evidence/reds.jsonl`. A Bombadil run is not in the
  reader's `SUITES`, so the row is `source: "review"`, owner **`paper settings (v5) owner`**,
  expiry 14 days from `opened` if accepted (or open-until-fixed, still expiring), and `found_by`
  cites `` `make bombadil-settings` `` — the only accepted form that will exist. **The approving
  lane adds that Makefile target in the same commit as the spec**, before any row can be opened,
  so the citation resolves; a trace path is not a citation `scripts/reds.py` (`reds.shape()`)
  recognises and is never used as one (the trace is evidence inside the row's `cause`, not the
  citation):

  ```json
  {"id":"bombadil-settings-<slug>","state":"accepted","source":"review",
   "cause":"<invariant arm violated>: <seed/action trace>","introduced_at":"<sha>",
   "owner":"paper settings (v5) owner","opened":"<date>",
   "found_by":"<date> bombadil trial run at <sha> (`make bombadil-settings`)",
   "accepted":{"expiry":"<opened+14d>","reason":"<fix planned / by design>"}}
  ```

  An expired acceptance is an open red (`make reds` enforces it). A violation that cannot be
  replayed gets no row: it is counted as trial noise and read against the falsifier.

## What Playwright keeps — the split, from the classification

| class | n | owner after the trial |
|---|---|---|
| pixels (screenshots, computed style, geometry, contrast) | 90 | **stays in Playwright** — state exploration cannot judge pixels |
| DOM contract (roles, attributes, URLs, SSR) | 232 | **stays in Playwright** — contract, not order of interactions |
| plan-level | 18 | **moves to python/vitest**, not Bombadil |
| sequence | 101 | **stays in Playwright through the trial**; only a real violation Playwright misses can argue to cut any of them |
| delete-candidate triage | 41 | 1 duplicate dies; 33 different state and 7 keep stay |

Nothing is replaced on day 1. If the trial passes, the first cuttable candidates are the
sequence tests on this one surface (3 named above), one at a time, with the classification's
proof obligation still required. The other 98 sequence tests, the 69 never-in-CI tests and the
reader surface are out of the trial's scope.

## Three things that would sink it — and the guard each gets

1. **Property quality** (cries wolf or never fires). Guard: one invariant quoted from AGENTS and
   ADR-0138, the persistence arm on the browser (the append-only arm is a backend test); the spec
   must be shown **red on a seeded defect** before the
   trial starts (a temporary mutation that makes a reload lose a saved choice) and green on the
   untouched app; the property is reviewed at day 7.
2. **Replayability of a violation** (chaotic exploration prints a trace nobody can reproduce).
   Guard: bounded surface, `--time-limit=60s`, a fixed seed per run, action trace + seed uploaded
   and recorded in the row's `cause` (the citation stays `` `make bombadil-settings` ``); only
   violations replayable from that trace or by a hand-written Playwright repro count as real.
3. **A surface too stateful to explore** (unreachable states drown the signal). Guard: settings
   form only — fake API reset per run, seeded cookie, no gestures/zoom/cross-tab; the reader's
   gesture/magazine states are excluded; noise ratio is tracked, and ≥80% noise over the two
   weeks is a stop, not a tuning exercise.

**Owner's decision:** approve the dependency/spec/nightly-job lane for two weeks with the
falsifier and ceilings above, or refuse and keep all 101 sequence tests in Playwright. Either is
a complete answer; silence is not approval (`AGENTS.md`).
