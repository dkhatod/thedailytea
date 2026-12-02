---
id: TASK-DK0526
title: "Serve a cut-out only where the server proves its original"
owner: "Dhruv Khatod"
branch: ""
base: "03f81b35"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "foundation"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

A reader's page prints the matte cut-out its plan states, and nobody else can read that plate:
one internal, item-scoped route serves `/cutouts/<digest>.webp` only when the server can prove the
plate was cut from that item's own stored picture by the model the plate names. LP: the atelier's
figure breaks its frame on a real night through the delivered asset, with the shooter's diagnostic
router disabled.

## Non-goals

- No `item_versions` write (append-only) and no matting at ingest.
- No GET-time model inference; no global abstraction, no migration.
- Not the registered break-out (B): the crop contract stays as it is.
- Not the shooter's `/cutouts/` router (diagnostic only, no acceptance evidence).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A cut-out plate's bytes are public-derived but the *asset* is not:
  a digest is a hash of a public picture, so delivery needs authority as well as bytes. I read the
  manager's ruling as "the measurement records its origin, the route re-derives the key and proves
  the source is an address the authorised item stores" — not as "add a table".
- **Questions asked:** the manager ruled A′ with six required fixes (2026-12-02): server-owned
  provenance at measurement; cache-hit backfill without inference; a list of verified sources; an
  exact structured picture association; no pair-atomic claim; a disposable-DB real-path proof.
- **Beyond the ask:** the delivery record is the same fact family B needs ("did these two parts
  read the same bytes?"), so the plate's provenance is written as data, not as a serving-only field.
- **Raw material:** `core/matte.digest` and a real plate (`.cache/derived-pictures/cutouts/
  c858….webp` + sidecar), `services/picture_passes._state_cutout/_matte_payload`,
  `services/cutout_store.py`, `repositories/pictures.PictureScopeRepo`,
  `api/v1/pictures.py`, `frontend/src/lib/server/pictureProxy.ts`,
  `frontend/src/lib/curated/picture-src.ts`, ADR-0090 §2/§4, ADR-0094 am07, `docs/data-model.md`.
- **Method and tools:** red-first pytest at the endpoint and the service; monkeypatched model to
  prove a hit runs no inference; the real FastAPI app + a disposable test database for the matrix;
  `picture-src` units for the reader's resolution; a real browser shot with the shooter bypass off.
- **Independent proof:** the endpoint's failure matrix (owner 200; other user 404; wrong picture
  404; traversal/non-hex/absolute 404; unprovenanced sidecar 404; missing plate 404) plus the
  digest formula's old/new golden equivalence, plus one printed page whose mask loads through
  `/api/cutouts/…`.
- **Rewritten ask:** record each plate's origin where the matte runs; serve it only through the
  item the reader owns and only when the record recomputes to the plate's own name and names that
  item's stored picture; prove it with the failure matrix on a disposable database and one real
  page.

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
1. ADR-0125 (committed alone, 4c442a4c).
2. The formula split + the provenance record and its fail-closed verifier (`core/matte.py`,
   `services/cutout_store.py`), proved by `test_cutout_provenance.py` (golden equivalence, the
   record's arithmetic, malformed refusal, two addresses kept).
3. The cache-hit verify/backfill in `_state_cutout`, proved by `test_cutout_hit_provenance.py`
   (legacy backfill, alias widening, inconsistent refusal, cold store; the model is stubbed to fail
   so a green run proves no inference).
4. `services/cutouts.py` + the scoped exact picture-url read + the internal route, proved by a
   disposable-DB endpoint matrix.
5. The SvelteKit proxy and `cutoutSrc()` (reader proxy mode only; absolute urls not proxied), with
   units; then a real browser shot with the shooter bypass disabled.
6. `docs/auth-and-api.md` gains the route; draft ADR is merged by the owner.

## Progress
- 2026-12-02: Task created LATE (the manager's audit). Disclosed: FD1b worked the atelier and the
  two engine fixes under the lane's existing evidence files with no harness task of its own; this
  task covers the cut-out delivery (A′) only. ADR-0125 committed alone at 4c442a4c; the formula
  split, the provenance record and the cache-hit backfill are written and their two falsifier files
  are green (11 + 4 tests).

## Recall
### 2026-12-02T14:33:03+00:00 api: none
### 2026-12-02T14:33:03+00:00 composition: RULE-006
### 2026-12-02T14:33:19+00:00 plugins: none
### 2026-12-02T14:33:19+00:00 schema: none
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
