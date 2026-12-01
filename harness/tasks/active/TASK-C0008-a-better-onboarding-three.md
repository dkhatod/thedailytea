---
id: TASK-C0008
title: "A better onboarding: three short steps over the real paper (issue 109)"
owner: "CBSimmons5"
branch: "onboarding"
base: "26a6d1999a3921202e81d04404a923d3ac25953f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-C0007"]        # e.g. ["TASK-041"]
created: "2026-12-01"
updated: "2026-12-01"
---

## Goal

A new user's setup (`/onboarding`) becomes three short steps over their real
paper: **sources** (the six starters shown as cards that say what each is, with
Remove / Add back, plus adding your own and Connect Spotify inside the step),
**delivery** (days and time), and **review** (a summary, then "Make my paper"
into the unchanged pour and first edition). Every step is skippable, works
without JavaScript, and never sends the user to `/sources`.

## Non-goals

- Editions, the reader and the first edition: unchanged (owner's rule). No
  intro panel, no end-of-edition prompt (ADR-0023 point 8 withdrawn).
- Sign-up and the password rule (issue 81, someone else's).
- The Sources page and its source manager, the paper settings surface.
- An interests step (the `users.interests` column stays unused).

## Definition
- **Assumptions and readings:** "Better onboarding" (issue 109 has no body) was
  read from the owner's answers: the old screen was technical, the starters
  looked random, there was too much UI and no sense of the result; they want to
  understand that sources are theirs to choose and be walked through adding
  them "without babying or pigeonholing". Read as: few steps, one line of help
  each, no tour, defaults kept but made recognisable. "Connect accounts" was read
  as Connect Spotify inside the sources step (in context), not a step of its own.
- **Questions asked:** the owner chose: the main problems (technical screen,
  random-looking starters, too much UI, no sense of the result); scope "based on
  the research"; steps = sources, delivery, connect accounts; keep the six
  starters (not an interest picker); and, after first choosing an
  end-of-edition prompt, ruled that only onboarding changes, never editions.
- **Beyond the ask:** research first (NN/g, Baymard, GOV.UK, WCAG, Google OAuth
  guidance, comparable reading and music apps), recorded in the ADR amendment.
  Found and fixed a real bug: opening setup reset the paper's schedule every
  time until onboarding finished, which would have erased the delivery step.
  Every action returns to its own step, through one guard that only accepts
  on-site paths. Every step works without JavaScript (tested in a browser).
- **Raw material:** issue 109 and the closed issue 9; `docs/onboarding.md`;
  ADR-0023 and its amendment; `backend/app/services/onboarding.py`; the setup
  route and the source and connection actions; the research report (NN/g
  tutorials study, Produktly/Chameleon tour data, Baymard, GOV.UK service
  manual, WCAG 3.3.7, Google OAuth best practices).
- **Method and tools:** one route with `?step=`; small Svelte step components
  reusing `ConnectedAccountCard`, `SourceSetupCard`, `lib/paper/schedule.ts` and
  the existing actions; a pure `steps.ts`; a `returnTo` guard (`returnTo.ts`);
  a per-session setup paper in the fake API for Playwright; real Postgres for
  the backend fix.
- **Independent proof:** a backend test that fails on the old code (schedule
  survives reopening setup); unit and server tests for the steps, the return
  guard and the actions; 8 Playwright cases (including Spotify returning to the
  step, a pasted plugin link opening its card in the step, and the whole flow
  with JavaScript off); screenshots of each step at desktop and phone width.
- **Rewritten ask:** redesign setup as three short, skippable, research-backed
  steps (sources, delivery, review) over the real paper, keeping the starters
  but making them recognisable, with Connect Spotify in place, changing nothing
  outside onboarding.

## Budget
- max_attempts: 3
- max_duration: 6h
- max_tool_calls: 120

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Backend: stop setup resetting a paper that already has sources; test it.
2. Frontend: steps module, return guard, the three step components, the page.
3. Tests (unit, server, Playwright), docs (onboarding.md, ADR-0023, user-flows),
   gates.

## Progress
- 2026-12-01: the owner asked for every platform as a small tile behind an
  "Other sources" button, matching the Sources page as closely as possible. The
  Sources page's add panel moved into one shared `AddSourcePanel` used by both
  (SourceManager 1275 -> 703 lines); its tests pass unchanged.
- 2026-12-01: researched, designed with the owner, built and tested. Found while
  testing: a form action of `?/name` drops `step=` from the address, so a
  rejected save re-rendered on the wrong step; every action now keeps its step.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/onboarding/`, `frontend/src/lib/onboarding/{steps.ts,SourcesStep,DeliveryStep,ReviewStep}`
- `frontend/src/lib/paper/AddSourcePanel.svelte` (shared with the Sources page)
- `frontend/src/lib/paper/returnTo.ts`; `return_to` in `sourceActions.ts`, `connectionActions.ts`
- `backend/app/services/onboarding.py`
- Docs: `docs/onboarding.md`, ADR-0023 (amendment 2026-12-01), `docs/user-flows.md`
- PR: not opened yet.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| A schedule chosen during setup survives opening setup again | `pytest backend/tests/test_onboarding_db.py -k survives` | passes; fails on the old code | other paper settings changed before onboarding finishes |
| The three steps render and post as designed | `npx vitest run src/routes/onboarding src/lib` | all pass | real browsers other than Chromium |
| The whole setup works in a browser, with and without JavaScript, and never lands on /sources | `npx playwright test src/routes/onboarding/setup-steps.e2e.ts tests/onboarding.e2e.ts` | 8 + 4 pass | against the real API (manual run only) |

## Blockers
- none

## Terminal Status
- **Current state:** built and tested; not yet reviewed.
- **Next action:** manual run with a fresh account, then review.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
