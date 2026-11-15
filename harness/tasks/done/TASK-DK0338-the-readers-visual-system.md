---
id: TASK-DK0338
title: "the reader's visual system is the legacy one, and it shows"
owner: "Dhruv Khatod"
branch: ""
base: "82591761fb72e42a8fef589b364e9a6d8ff6fded"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The **product reader** draws a plan through the legacy renderer and looks legacy: the masthead is oversized, the head sizes are
the old book's, and a photograph lands small in a grid cell. The paper's *decisions* are new; its *visual system* is not.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The owner, opening `/workbench/plan`:

> *"doesn't the reader change the way it renders and makes it feel more legacy? also why is the header of the file so large? the
> photo on page a4 has been shrunk so much it's hard to see it. compare this to our vision of broadsheet — does this really feel
> curated and stylized?"*

**The architectural truth, stated plainly.** There are **two renderers**:

| | what it is | what draws it |
|---|---|---|
| the **slice surface** | the craft layer: `slice.css`'s ten-step scale, accent heads, justified rag, the stance's tokens | `scripts/slice/surface/slice.js` + `slice.css` |
| the **product reader** | the legacy page renderer: `PlacedSheet.svelte`'s **row/panel grid**, the old type scale, the masthead rows, image treatment by cell | `Reader.svelte` → `PlacedSheet.svelte` |

`fromPlan.ts` adapts a plan **into the legacy model** — that is how a plan drew at all (`cb363780`). So the grid is right (per-page
columns and margins now bind), and the **type, masthead and picture treatment are the old paper's.** A stance's visual system
(`--dt-*`) reaches the slice surface and never reaches `PlacedSheet`.

**Assumptions.** (1) The stand-in was correct: draw a plan in *something* before building a new renderer. (2) The next step is not
"tweak the CSS" — it is deciding **which** renderer is the product: teach `PlacedSheet` the stance's system, or make the reader
draw the plan the way the slice does. (3) Whatever is chosen, the plan keeps owning the decisions: columns, measure, head level,
picture box, device — the renderer may not invent any of them. (4) The owner's three specifics are the acceptance: **masthead not
oversized, head sizes from the stance's scale, a photograph drawn at a size a reader can see.**

**Rewritten ask.** The product reader draws with the **stance's** type and spacing system — the same numbers the slice surface
uses — with the masthead sized as furniture rather than as display type, and a picture drawn from its plan-declared box at a
size a reader can perceive.

**Ambition.** Goal beyond the goal: one visual system, two surfaces — so a page looks like the same paper whether it is drawn by
the dev surface or the product.

**Falsifiers.**

1. **Same page, same type**: for one plan, the drawn body font, leading, head sizes and measure are **equal** in the slice
   surface and the product reader (measured by computed style, per element kind).
2. **The masthead is furniture**: its drawn height is a small multiple of the body's leading, not display size; the owner's
   "why is the header so large" is answered with a number.
3. **A picture is perceivable**: no drawn photograph is smaller than the picture floor (`DK0339`), and the drawn box equals the
   plan's declared box ±2px.
4. **The plan still owns the decisions**: the reader adds no column, size or crop the plan does not state — a fixture with a
   one-column page stays one column, and a fixture with a wide plate stays wide.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read `PlacedSheet.svelte`'s contract (rows/panels), `slice.css`'s `--dt-*` scale, and `fromPlan.ts`'s adaptation.
2. Decide the route (teach the legacy sheet the stance system, or draw the plan directly) and say why — this is an ADR-shaped
   decision, record it.
3. The masthead first (the owner's first complaint), then head sizes, then the picture box.
4. The four falsifiers, measured by computed style on one page, both surfaces.

## Progress
- <date>: <what happened, what was decided>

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
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
