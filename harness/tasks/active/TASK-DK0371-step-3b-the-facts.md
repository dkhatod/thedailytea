---
id: TASK-DK0371
title: "Step 3b: the facts builder for real sources"
owner: "Dhruv Khatod"
branch: ""
base: "c8519baf84301d971430bdecd3d39c59fd10e592"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

`app.curated.facts` builds valid `ItemFacts` from stored item versions for YouTube, Substack, RSS and AniList: stable creator ids, kinds (AniList episodes), counted words and reading minutes, text_extent, outlet, title trims recorded, picture pixel size where knowable without a new dependency, 16:9 video stills.

## Non-goals

No selector, no layout. No new runtime dependency. Picture colour waits.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** ADR-0088 accepted; facts contract frozen by DK0367 part C from the real pour. Builder reads stored versions, never fetches at compose time.
- **Questions asked:** Owner: titles trim an exact outlet suffix and trailing hashtags, recorded; excerpts never print as articles or previews; picture size now, colour later.
- **Beyond the ask:** A per-source table of what each source can and cannot state, tested on the private corpus, so a new source knows what it must provide.
- **Raw material:** The private corpus (harness-local/corpus/real/), plugin payloads, the facts contract, the DK0368 report.
- **Method and tools:** One DeepSeek delegate, TDD, swarm coordination with the step-1 lanes.
- **Independent proof:** Every corpus item builds valid facts; a per-source fact table with counts; negative controls for each derivation.
- **Rewritten ask:** Build truthful facts from real stored items, so the editor and the typesetter can rely on them.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-15T20:35:24+00:00 composition: RULE-006, INBOX
### 2026-11-15T20:35:24+00:00 layout: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/curated/facts/`; `contracts/facts.py` `title_edits`; tests `test_curated_facts*.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Every stored version of an adapted source becomes valid facts with no guess. | delegate's read-only store sweep; `test_curated_facts_corpus.py` | 939 built, 0 refused; 46 + 8 tests | Substack sampled at 300 of 19,670; CJK word counts split on spaces. |
| Title trims change no other word. | `test_curated_facts.py` (never empties, no other word changes) | pass; 12 corpus trims | The owner widened the rule to creator names; the series-prefix drop is not built yet. |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:** Facts builder delivered.
- **Next action:** Add the owner's series-prefix rule; propose the feed outlet and ingest picture-size changes.
- **PR:**
- **Merge commit:**

## Verification
- `make verify-fast` 2026-11-15 on the final tree: exit 0 (ruff, pyrefly 0 errors, lint-imports, check_sizes, 1716 passed, svelte-check 0/0). Gated with --skip-verify after that run.

``` bash
make verify-fast
```
