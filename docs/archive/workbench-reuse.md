> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# What to reuse from the workbench, and what not to

> **Status:** inventory, January 2027. Written because the handoff twice assumed that
> code in `scripts/composition_workbench/` either did not exist or could be copied whole.
> Both are wrong. This file says, capability by capability: what exists, what it is worth,
> what it does **not** prove, and the exact hazard if it is copied into production.

Read this before writing any comparison or any new module. If a capability is listed as
*reuse now*, use the existing tests rather than a new harness.

## Reusable now

| capability | where | what it gives | limit you must state |
|---|---|---|---|
| **Page job vs drawing** | `experimental/roles.py` | six roles (`arrival`, `immersion`, `contrast`, `quiet`, `second-moment`, `close`, plus `whole` for a one-page edition), each earned with a `{kind, code, params}` reason; and the finding that several quiet continuation pages over one long read are *correct*, not monotony | the classifier and its scores do not model reader attention; treat roles as a vocabulary for comparing editions, not as a truth about a reader |
| **The look invariant** | `docs/archive/paper-engine.md` | three different hands produced the same page *decisions*: they changed the drawing, not the composition | this is a warning, not a result to be proud of. A future comparison must show two directions making *different* decisions on the same material when the material warrants it |
| **Proof / reading / steering walls** | `experimental/packet.py`, `experimental/reading.py`, `experimental/steering.py` | packet: revision, plan hash, page facts, check states, and `unknown` reported honestly; reading: page-by-page with neighbours; steering: were there alternatives and which was chosen | the experimental drawing is not the production reader; a wall shows a prototype |
| **Freeze and replay** | `freeze.py`, `harness-local/corpus/*.json` — and see [`docs/baseline-provenance.md`](../baseline-provenance.md) for what `export_edition.py` cannot replay (it exports `edition_items`, i.e. already-selected material, not the candidate pool) | scenarios frozen with source hashes, converter versions, git revision and dirty-tree evidence | `real-latest.json` was once overwritten and an image claim became unreplayable — always freeze by hash, and never compare two unfrozen reads |
| **Image accounting by identity** | `images.py` | traces a picture from source block to placement to what the reader painted: plate, inline, deliberate suppression, omission, unexplained failure | totals lie: two editions can show six pictures while one repeats an image and loses another. Suppression must be earned by a plate that really printed |
| **Directory as a reference item** | `plan_compose.py` + `test_plan.py` | a structural test for a directory, an index page, and accounting for the remaining content | prototype only. False positives, access to the full directory, navigation and the reader experience are unproven — do not make it a universal rule |
| **Page conformance rules** | `backend/app/composition/page_check.py` | one rule per bound, `check()` over a snapshot | it checks a *grid placement* snapshot. Reuse the rules, not the snapshot: the new page model needs its own shape |
| **Critic** | `experimental/critique.py` | faults with pages and sentences, plus earned strengths; the loop that made design measurable | it knows the patterns we have coded; it cannot prove a paper is inviting |

## Do not copy

| code | hazard |
|---|---|
| `cleaning.py` — deduplicates by repeated image identity, **on by default** | repetition is not proof of decoration. Two stories may legitimately share a diagram; erasing it silently removes editorial content |
| `plan_fit.py` — densifies an oversized block to 80% | it can make a geometric check pass while making the reading worse, and can violate the minimum type size. Fit must never trade legibility |
| `experimental/select.py`, `search.py`, `rules.py` as *production* code | they are a composer, not a foundation. Their cost functions encode one taste; the tests are worth keeping, the weights are not law |
| the workbench's drawing as "what the reader shows" | it is a diagnostic surface. Production appearance is the reader's, and only reader capture can claim it |
| any workbench result as "production parity" | the README says the production-solver path runs the real layout solve but **not** production selection or ranking. A parity claim must say which of the two it ran |

## Decisions and proposals to consult (accepted and proposed, kept distinct)

**Accepted — binding:**

- **No filler** (ADR-0060): a short page is preferable to invented content. A page that
  ends early because the material is spent is legal and must say so; the defect is
  unexplained air **while material remains**.
- **Page limits keep stories whole** (ADR-0062): a full story prints whole or is omitted
  with a reason, and an omitted item is not marked seen.
- **Body indices are preserved** when a plate is removed (ADR-0063): removing a picture
  must not renumber the source body.
**Proposed — evidence, not law:**

- **A page may end short** (ADR-0064, proposed): fill percentage is not artistic quality.
  The voice-selection algorithm in that ADR is still a proposal.
- **Summary placements are pointers** (ADR-0065, proposed): a brief can point at a
  complete story without counting as a duplicate.
- **A type or geometry change requires remeasurement and usually recomposition**
  (ADR-0066, proposed).
- **Suspected source chrome is not promoted** to headline or quote (ADR-0068, proposed).

A proposed item may be challenged with evidence; an accepted one must be contradicted by
a new ADR, not by a doc edit.

## The discipline the workbench already invented, and we keep

1. **Freeze inputs by hash**, never by "latest".
2. **Report `unknown`** rather than a green result you did not measure.
3. **Separate safety from taste**: a page can pass every check and still be refused.
4. **Compare complete editions, not pages in isolation.**
5. **Keep the tests, question the weights.**

These five are cheap to keep and expensive to rediscover.
