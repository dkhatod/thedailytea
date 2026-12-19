# ADR-0034: E2E is a smoke gate on push and a full run at night

| | |
|---|---|
| **Status** | Accepted (owner, 23 November 2026, as the record of the code that ships; was: Proposed) |
| **Date** | 2026-10-31 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0082; `docs/testing-and-deployment.md` §1; `.github/workflows/verify.yml`, `.github/workflows/nightly.yml`; `frontend/playwright.config.ts`; `TEST-EFFICIENCY-REPORT.md` §2, §4 |

> **Superseded in part (16 Dec 2026 owner ruling):** the full verification runs in CI nightly; `make
> verify-full` is the local equivalent. The "`make verify-full` stays the proof that gates a review"
> line and Decision item 5 below are the 23 November record; `docs/testing-and-deployment.md` §1
> ("Where the full Playwright suite runs") owns the current rule.

## Context

The browser layer was the only test layer with no CI presence: `verify.yml`
ran backend, frontend, docker-boot and security jobs, and no step launched
Playwright. `docs/testing-and-deployment.md` §1 promised the opposite — a
`@smoke` subset on PRs and a nightly full run — and neither mechanism existed.
`frontend/playwright.config.ts` carried a `process.env.CI` branch that ignored
five files, which was unreachable and read as dead code.

The result was a suite of 358 tests that ran exactly once, on the machine of
the person making the change, inside `make verify-full`. A green local run that
would be red on Linux was found by a reviewer or not at all.

Two facts shaped the decision:

- The whole Chromium suite takes 137 s warm on the development machine. 66 of
  its tests (reader, gestures, page geometry) measure the printed font's line
  box and disagree between Linux and macOS; they are honest locally and red in
  CI for reasons that say nothing about the diff.
- The fixed cost of any Playwright job is `npm ci`, the Chromium download and
  the `vite build` that `playwright.config.ts` runs as its webServer. The test
  execution is the cheap part.

## Decision

**We will run a small `@smoke` subset of the browser suite on every push and
PR, and the whole CI-eligible suite on a nightly schedule. `make verify-full`
stays the proof that gates a review.**

1. **Selection unit is a surface, not a file.** `@smoke` marks one flow per
   surface: entry, login, onboarding, the front page, reading an edition, the
   archive, the notebook, sources, the schedule, the account. Ten tests in ten
   files. A per-file rule was rejected: the files are uneven (44 tests in
   `reader.e2e.ts`, 1 in `compact-brief.e2e.ts`), so "one per file" is 33 tests
   and, in the big files, an arbitrary one.
2. **The smoke job is its own job (`e2e` in `verify.yml`).** A step inside the
   `frontend` job would queue behind svelte-check and Vitest; the point of the
   gate is that the signal arrives early.
3. **`nightly.yml` runs everything CI-eligible**, at 08:17 UTC and on demand.
   It is a report, not a merge gate, so a red night does not block anyone.
4. **"CI-eligible" is the `testIgnore` list in `playwright.config.ts`.** The
   reader, gesture and geometry files stay local-only. The list is not dead
   code any more: it is the definition both workflows read, and the config says
   so.
5. **`make verify-full` keeps running all 358**, including the local-only
   class, on the machine making the change.

## Consequences

### Positive

- A broken login, edition, notebook or onboarding flow is named by a runner
  minutes after the push, in a second environment, instead of by a reviewer.
- The ~300 non-smoke tests are exercised on Linux daily. Platform drift is
  found by the schedule rather than by surprise.
- `docs/testing-and-deployment.md` §1 now describes the system that exists.
- One selection definition replaces the two overlapping ones (a `@smoke` grep
  and an unreachable ignore branch).

### Negative

- **The "90-second signal" was never available.** Tagging shrinks the tests
  (12 s warm locally) but not `npm ci`, the Chromium download or the build, so
  the job is ~2 minutes cold. The gate buys early relevance, not saved minutes;
  it must not be justified as a cost saving on a private repo.
- Two of the ten smoke flows (an edition is readable, the schedule is shown)
  live inside `without JavaScript` describes. For those two surfaces the smoke
  gate samples the SSR path; a client-hydration regression there is caught by
  the notebook, onboarding and front-page flows instead.
- `tests/compact-brief.e2e.ts` measures the same line box with a one-row
  tolerance and is left in the CI-eligible suite deliberately. It is the most
  likely nightly failure. If it disagrees on Linux, it joins the local-only
  class — the answer is to classify it, not to narrow the suite quietly.
- The nightly costs billed minutes on a private repo every day, and nobody
  watches it. A red night is only useful if someone reads it.

### Neutral

- No test changes beyond moving three tags; no product behaviour changes.
- Ten tests in ten files leaves room to add a surface without touching the
  selection rule.

## Alternatives considered

- **Run all 358 on every push:** rejected — the local-only class would be red
  on Linux for font reasons, and 137 s of tests on every push buys an answer
  `make verify-full` already gives.
- **Keep e2e local-only and rewrite §1 to say so:** rejected — the "runs once,
  on one machine" state is what lets a green-on-my-machine build go undetected.
- **One `@smoke` per feature file:** rejected — 33 tests, arbitrary in the large
  files, and it selects by artifact shape rather than by user journey.
- **Retag the 66 platform-sensitive tests `@local-only` and select with
  `--grep-invert`:** the more precise mechanism, and the one to move to if the
  file list starts costing (for example, if one stable test in `reader.e2e.ts`
  is worth running in CI). Rejected for now: retagging 66 tests in the same
  change as the gate is a mechanical risk with no present benefit, and the file
  boundary already follows the seam.
- **Add the smoke grep to the `frontend` job:** rejected — it would run after
  svelte-check and Vitest and lose the fail-fast property that motivates it.

## References

- `docs/testing-and-deployment.md` §1 (owner of the gate facts)
- `frontend/playwright.config.ts` (owner of "CI-eligible")
- `TEST-EFFICIENCY-REPORT.md` §2 (the documented-but-absent mechanism), §4
  recommendation 3
- TASK-DK0082
