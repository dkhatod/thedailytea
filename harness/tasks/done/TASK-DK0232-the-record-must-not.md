---
id: TASK-DK0232
title: "The record must not claim more than it measured"
owner: "Dhruv Khatod"
branch: ""
base: "3b0ebefd48ab0a58cde440e570afa6e1e72c299e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Three places where the composed record says more than it measured, all named by the reviewer of S2:

1. **phone findings are omitted from the manifest** — the record of a phone composition does not carry the findings the
   page had;
2. **accounting is not compared with the source ledger** — the page's own sums are not held to the source's counts, so a
   lost or duplicated block cannot be noticed;
3. **`continuation.capacity-break` claims a cause** — it is derived from `len(pages) > 1`, so it says "capacity" on
   pages that broke for `segment-start`, `picture-deferred`, `stranded-heading` or `widow`.

Done means each of the three is either true or says less: the manifest carries every finding it has, the accounting is
compared with the source and fails loudly when it disagrees, and a cause code compares itself with the reasons it
summarises before it names one.

## Non-goals

No redesign of the manifest's shape beyond what these three need, no new finding codes, no change to what a page
prints. No reader-facing change. Not the ledger-scope falsifiers, which are a separate pass (Q84 §2, order 1).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** I read the three as one defect with three faces — *the record claims more than it
  measured* — which is the same class as the payload rounds and the picture policy. They are grouped here because the
  same test style catches all three: a comparison that fails when the claim and the measurement disagree.
- **Questions asked:** the reviewer named all three and the shape of the fix; the owner asked for them after the ledger
  falsifiers, not before. No further question needed.
- **Beyond the ask:** a professional would make the accounting **fail closed and printable**: a manifest that cannot
  compare its own sums with the source ledger should refuse to be written, rather than write a number it did not check.
  That is cheap here (the comparison is already computable) and it turns the third defect from "fix this code" into
  "no cause may be named without its evidence".
- **Raw material:** `scripts/slice/manifest.py` and the manifest record it writes, `backend/app/composition/intent/report.py`
  (`continuation.capacity-break` and `RECORDED_CODES`), `backend/app/composition/intent/ledger.py`, the source-side
  counts (`contract.py`, `profile.py`), the four bound artifacts in `harness-local/slice/out/`, and
  `docs/studies/s2-vocabulary.md` findings 3 and 6.
- **Method and tools:** reproduce each defect from an existing artifact before touching code; then one comparison per
  defect, each with a mutation that fails it. The phone omission is proved by the same manifest refusing to write when a
  shape's findings are missing; the accounting by an injected lost block; the cause by a page whose reasons say
  `picture-deferred`, which must not be described as capacity.
- **Independent proof:** three falsifiers, each red-before: (1) a phone manifest whose page carries a finding that the
  manifest omits fails; (2) a page whose printed block count disagrees with the source ledger fails the build rather than
  writing a manifest; (3) `continuation.capacity-break` on a page broken by `picture-deferred` fails, and the reason it
  names instead is the page's own.
- **Rewritten ask:** "Make the record stop claiming more than it measured: every finding reaches the manifest, the
  accounting is compared with the source ledger before a manifest is written, and no cause code names a cause it has not
  compared itself with."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce all three from the tracked artifacts, and record which artifact proves each.
2. Phone findings: find where the manifest collects them and why a phone record loses them; carry them, and let the
   manifest refuse to write when a shape's findings are absent.
3. Accounting: compute the source-side counts and compare with the page-side sums inside the build; a disagreement fails
   with the block or the count named, before the manifest is written.
4. `continuation.capacity-break`: compare the code against the page's own reasons; when they do not say capacity, name the
   reason they do say, or stop calling it a cause.
5. Three mutations, one per fix, each failing only its own test.


## Progress
- 2026-11-11: opened from the S2 review (Q82 §4). Three faces of one defect: the record
  claims more than it measured.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
