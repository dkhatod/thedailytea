> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The task plan: evidence first, foundation gated

> **For the implementing agent:** read this page, then `AGENTS.md`, then the docs listed
> under your task. Do not start a task whose gate has not passed. Each task below contains
> a copy-paste **handoff prompt**; the standing rules at the top apply to all of them.

Each task exists as a **self-contained handoff** in [`handoffs/`](handoffs/). Hand one file to
one agent. The process — who decides what, how review works, how disagreement settles — is in
[`handoffs/manager.md`](handoffs/manager.md); the visual review packet and the owner's five
questions are in [`handoffs/visual-review.md`](handoffs/visual-review.md).

## Standing rules for every implementer

**Read, in this order, before writing a line:**

1. `AGENTS.md` — the repo's rules, invariants, doc triggers and verification gates.
2. `.agents/skills/be-ambitious/SKILL.md` — Altitude (the outcome beyond the task), Depth
   (the standard of the best person in the field), Range (what other fields would do), an
   **outside judge** for every claim, and abstract thinking.
3. `.agents/skills/blank-page/SKILL.md` — for any visual or generative work: references and
   numbered beats with a turn, not adjectives.
4. The north star (`docs/paper-north-star.md`) for feel, and
   `docs/baseline-provenance.md` for what a comparison may claim.

**How to work:**

- **Be proactive and ambitious.** Do the task at the size it deserves. If the honest scope
  is larger, say so in the Plan and name what you would do with more room.
- **Ask before you build** when the goal lacks an approach or more than one design is
  plausible. Up to three questions, each with a recommended option, then wait. Do not ask
  about things the docs already answer.
- **Think abstractly.** State the abstraction you are working at (a page is a decision, a
  stance is data, air must be earned), then show how the code expresses it.
- **Production holy grail.** One responsibility per module; read the callers before
  extending (`rg` the symbol); no duplicated rule; narrow typed interfaces; no speculative
  abstraction; no new dependency without a reason; a module approaching 700 lines is a
  design smell — split it in the Plan before it grows.
- **Prove, don't assert.** Every claim needs an outside judge: a test, a measurement, a
  browser capture, a judge/critic run. A screenshot proves a look, never a composer.
- **Never invent content.** No invented caption, deck, statistic, quote or reason. Every
  decision carries `{kind, code, params}`.
- **Gate once per revision.** `make verify-fast` (and `--full` when the change touches
  frontend, e2e, OpenAPI or Docker). If the code did not change, reuse the recorded result.
- **Capture what you learn:** `harness capture --type failure|lesson|success`.

## Sequence and gates

```
T0 baseline ─► T1 freeze ─► T2 probe ─► T3 targeted change ─► T4 decision ADR
                                                                    │
                                      ┌─────────────────────────────┴───────────────┐
                                      │ A: evolve  │  B/C: foundation F1–F6         │
                                      └────────────┴────────────────────────────────┘
```

- **T0–T3 produce evidence only.** They must not restructure the composer.
- **T4 is the gate.** No foundation task starts before it.
- **F1–F6** get their own harness tasks and handoffs when T4 chooses B or C.

---

## T0 · Capture the production baseline (artifact A)

**Why:** every claim about "what the current system cannot express" is worthless until we
have seen what it actually renders. The last two attempts compared prototypes and called
them baselines.

**Altitude:** a trustworthy, replayable record of the paper as a reader sees it today —
the reference every later comparison is measured against.

**Inputs:** one published edition (a real profile, real sources), the app running, the
reader routes.

**Deliverables:**
- `harness-local/baseline/A/<edition-id>/` — full-page captures at A4 (1440 wide) and phone
  (390 wide), plus a `record.yaml` with the provenance block from
  `docs/baseline-provenance.md`.
- `docs/studies/baseline-a.md` — the report: which edition, what rendered, what did not,
  and any refusal with its code.

**Acceptance:**
- the record names artifact A, the edition, the code revision, the reader route, both
  viewports, and `selection_ran: no`;
- every page is captured, or the missing page names why;
- if the reader refuses the edition, the refusal is recorded and reported as the result.

**Out of scope:** fixing anything, re-composing, touching the workbench.

**Handoff prompt:**

```text
You are implementing T0 in the The Daily Tea repo (read AGENTS.md first, then
docs/baseline-provenance.md and docs/paper-north-star.md).

Task: capture artifact A — a genuine production baseline. Render one existing published
edition through the real reader at 1440 and 390 wide, save full-page captures, and write
the provenance record defined in docs/baseline-provenance.md (artifact A, edition id, code
revision, reader route, viewports, selection_ran: no, layout_ran: the production composer).

Rules:
- If the reader cannot render the edition, record the refusal with its code as the result.
  Do not substitute a workbench render, and do not call a workbench plan a baseline.
- Do not change production code for this task.
- Prove it: the captures exist, the record validates against the template, and every page
  is accounted for (rendered or named as missing with a reason).
- Be proactive: if a reader route is broken, capture the broken state too and write one
  sentence on what it means for the comparison. Ask up to three questions with a
  recommendation if a route or credential is genuinely ambiguous.

Report: the record, the capture paths, what rendered, what did not, and the single most
surprising thing you saw.
```

---

## T1 · Freeze four input snapshots

**Why:** comparisons drift when the database moves underneath them. The workbench already
had this failure once (`real-latest.json` overwritten).

**Altitude:** four days of real material that can be replayed months from now and that
state honestly what they can and cannot reproduce.

**Inputs:** `scripts/composition_workbench/freeze.py`, existing frozen material under
`harness-local/corpus/`, the exporter `export_edition.py` (and its documented limit).

**Deliverables:**
- four snapshots: **long read**, **directory**, **image-heavy day**, **sparse day**;
- each with a manifest: source versions, section settings, stance, format, clock, seen
  state, paywall verdicts, code revision, dirty state, and a `partial:` note naming
  anything missing (e.g. "no candidate pool: exported from `edition_items`");
- `docs/studies/frozen-inputs.md` — the inventory and each snapshot's limit.

**Acceptance:** a fresh process can load a snapshot and reproduce the item set and block
counts byte-for-byte; the manifest refuses to claim a full replay when the pool is absent.

**Out of scope:** composing, changing selection.

**Handoff prompt:**

```text
You are implementing T1 (freeze four input snapshots) in the The Daily Tea repo. Read
AGENTS.md, docs/baseline-provenance.md (artifact B and what export_edition.py cannot
replay), and scripts/composition_workbench/README.md first.

Deliver four frozen snapshots — a long read, the meetup directory, an image-heavy day, a
sparse day — with manifests recording sources, section settings, stance, format, clock,
seen state, paywall verdicts, code revision and dirty state, and a `partial:` note for
anything the snapshot cannot reproduce.

Rules:
- Reuse freeze.py and existing frozen material where they answer the question; do not write
  a second freeze mechanism without saying why the first fails.
- A snapshot exported from edition_items has already-selected material: label it partial and
  say it cannot support a full-replay claim.
- Prove it: a clean process reloads each snapshot and gets identical item ids, versions and
  block counts.

Report: the four manifests, their hashes, and for each one sentence on what it can and
cannot prove.
```

---

## T2 · Probe what the current system can express

**Why:** the design arguments so far have been made from studies and opinion. This is the
evidence that decides whether the composer needs replacing.

**Altitude:** a page-referenced inventory of what the paper already does well and exactly
where it stops — the document the architecture decision will rest on.

**Inputs:** T0's baseline, T1's snapshots, the production compose path, one A′ workbench
render per snapshot for composition-quality comparison.

**Deliverables:** `docs/e2-probe.md` containing, per snapshot:
- E2.1 what the current system already expresses (name working pages);
- E2.2 what it cannot express, with page references and the reason;
- E2.3 each limitation classified **contract** (page model) or **composition** (strategy);
- a short list of the three limitations that matter most, ranked by reader impact.

**Acceptance:** every limitation cites a page and a reason; every A′ render is labelled as
workbench output; no claim about a composer is made from a screenshot alone.

**Out of scope:** fixing.

**Handoff prompt:**

```text
You are implementing T2 (probe what the current system can express) in the The Daily Tea
repo. Read AGENTS.md, docs/paper-north-star.md, docs/baseline-provenance.md and
docs/archive/workbench-reuse.md first.

For each of the four frozen snapshots, produce the best edition the current system can
make, capture it, and write docs/e2-probe.md: what it already expresses (with page
references), what it cannot (with page references and the reason), and whether each
limitation is a contract limitation or a composition limitation. Then rank the three that
matter most to a reader.

Rules:
- Label every workbench render as A′ (workbench prototype), never as the product.
- Do not fix anything in this task.
- Prove it: each claim cites a page and a reason; the report names which stages ran
  (selection, ranking, layout) for each artifact.
- Be ambitious: if a limitation is really about the reader's rendering rather than the
  composer, say so and separate it.

Report: the report, the ranked limitations, and the one you believe is worth attacking
first, with the reason.
```

---

## T3 · Try the smallest targeted change

**Why:** if the architecture problem can be solved by a small change to the existing
composer, we avoid carrying two engines. This task exists to give option A a fair chance.

**Altitude:** the cheapest experiment that either removes the top limitation or proves it
cannot be removed without a new model.

**Inputs:** T2's ranked limitations; the current composer; one snapshot to test on.

**Deliverables:** a branch-sized change, the before/after captures, and a one-page verdict:
`removed`, `partially removed`, or `cannot be removed — because …`.

**Acceptance:** the change is minimal and local; `make verify-fast` passes; the verdict
names what the change cost (complexity, contract pressure, reader change).

**Out of scope:** new modules, new artifacts, new strategies.

**Handoff prompt:**

```text
You are implementing T3 (smallest targeted change) in the The Daily Tea repo. Read
AGENTS.md and docs/e2-probe.md first.

Take the highest-ranked limitation from the probe and change the least code that could
remove it, inside the current composer. Capture before and after on the same frozen
snapshot. Then write a one-page verdict: removed, partially removed, or cannot be removed
within the current page model — with the reason and the cost.

Rules:
- No new modules, no new storage, no second strategy.
- Prove it with captures and the existing gates; state what still fails.
- If the change would breach a hard invariant (clipping, invented content, paywall), stop
  and report that instead.

Report: the diff, the captures, the verdict, and the cost.
```

---

## T4 · Decision ADR: A, B, C or D

**Why:** the architecture decision must cite evidence, not momentum.

**Inputs:** T0–T3.

**Deliverable:** `docs/adr/0072-composition-architecture-decision.md` choosing:
- **A** evolve the current composer,
- **B** replace only the composition core,
- **C** a new composition path beside it,
- **D** hybrid by material;
with the evidence page by page, the cost of the chosen option, what would reverse it, and
which tasks it unlocks or cancels.

**Acceptance:** every claim cites an artifact from T0–T3; the ADR says what would make us
revisit; ADR-0071 is updated to reflect the outcome (accepted, amended, or withdrawn).

**Handoff prompt:**

```text
You are implementing T4 (the architecture decision) in the The Daily Tea repo. Read
AGENTS.md, docs/archive/composer-replacement-plan.md, docs/e2-probe.md, the T3 verdict and
docs/baseline-provenance.md first.

Write docs/adr/0072-composition-architecture-decision.md choosing A, B, C or D for how the
paper is composed. Cite T0-T3 artifacts page by page. State the cost, what would reverse
the decision, and which tasks it unlocks or cancels. Update ADR-0071 to reflect the
outcome.

Rules:
- Evidence, not momentum. If A is enough, say so and cancel the foundation tasks.
- Do not schedule deletion of working code; that is a later, separate decision.
- Prove it: each claim points at a document, a capture or a test.

Report: the ADR, the decision in one sentence, and what would change your mind.
```

---

## Foundation tasks (gated by T4 = B or C)

Each becomes its own harness task with its own handoff when T4 lands. The order and the
acceptance tests are in `docs/paper-stance-build.md` §"What to build":

| # | module | first acceptance test |
|---|---|---|
| F1 | typography + stance data | a stance round-trips; every size is in the scale |
| F2 | page archetypes + blocks | a page that cannot fill its role is refused with a reason; a block conflict names both |
| F3 | banker + fit | no page trades type size for fit; every page ends within budget or records why |
| F4 | sequence + critic terms | deterministic; respects the gesture budget and section page limits |
| F5 | renderer surfaces | drawn pages match the plan; no clip at either viewport |
| F6 | shadow gate | hard invariants equal; editorial differences reported |

**T4 has landed: ADR-0072 chose the overhaul.** That decision settles the *direction*, not the
vocabulary. The ladder now starts with one narrow, rendered vertical slice and uses it to
discover what the engine actually needs:

| # | step | exit criterion |
|---|---|---|
| **S0** | correctness pass: F1 numeric validation, the lead-extent bug, the backwards pointer, the index-row clip | tests reproduce each defect and fail before the fix; gate green |
| **S1** | one end-to-end slice: a source-faithful lead + continuation, a small intent contract, a plan, a rendered result in the real reader | reads as a page at 15px; nothing invented, nothing lost, nothing clipped; reviewed against the reference and stressed on a sparse and an image-heavy day |
| **S2** | decided: 139 elements, 102 kept, 15 amended, 5 dropped, 17 proposals; six adopted invariants | [ADR-0072 amendment 01](../adr/0072-amendment-01-vocabulary.md) **accepted** 2026-11-10 |
| *review scope* | what this milestone claims, and what a reviewer should not grade yet | [`docs/archive/review-scope.md`](review-scope.md) |
| **S3** | first pass: remove the five live drops with the right check each, and the vocabulary register test | a grep/surface test per drop, register test green |
| **S4** | seed order 4 → 1 → 3 → 2: account twice, then move-and-say-so, then break by capacity, then number-as-data | each item's falsifier on a complete small edition |
| **F2–F5** | build only what S2 kept | each proved on the four frozen snapshots |

**Do not start the seven-archetype framework first.** A fixed vocabulary built before one
trustworthy edition exists is the failure mode this ladder now avoids.

## Carried from the old task list

These remain worth remembering, and are already documented where noted:

- **A production omission needs a structured reason** — `docs/paper-pages.md` (settings as
  constraints, `unmet`/`block-conflict`).
- **Two voices converged on the same decisions** — `docs/archive/paper-engine.md`; it is now a
  warning, not a proud result (`docs/archive/workbench-reuse.md`).
- **The workbench "production-solver" is a diagnostic partial plan** — named in
  `docs/baseline-provenance.md`; keep the label in any report.
- **Prove a last-resort reason justifies the last resort** — the critic's `flat`/`hollow`
  terms and the banker's rejection list.
