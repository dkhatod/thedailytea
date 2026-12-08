---
id: TASK-DK0409
title: "The Look contract: the paper's palette as a choice (House + Daylight)"
owner: "Dhruv Khatod"
branch: ""
base: "205e23d2b29c84eab992ff7f9f7658a033371cab"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"
depends_on: []
created: "2026-11-18"
updated: "2026-11-18"
---

## Goal

The style contract gains `looks`: the six named Looks of the settings-v5 gallery, each a
palette (stock, ink, accent, second picture colour) and a lead family. The paper's choice
is a `StyleOption`. Every page renders the chosen Look, and the lead family shapes which
cover the day opens on. House and Daylight are proven end-to-end on rendered pages. The
phone cover's footer collision is fixed. Schema version raised; ADR-0088 amendment 04
drafted.

## Non-goals

Quiet, Vivid, Cover story and Split ship as data but are not proven this round. The
settings UI is not built. The mockup's lead-picture colour extraction is not built.

## Definition
- **Assumptions and readings:** The v5 Look gallery (`docs/mockups/curated-edition/
  settings-v5.html`, `STYLES`, line 597) is the owner's spec. The current dark stock is the
  House Look, so today's pages stay valid. The Look is a style-level reader choice, so
  `StyleOption` is the existing contract shape for it.
- **Questions asked:** Owner answered: House + Daylight proven end-to-end; the whole paper
  takes the Look's palette, not only the cover; the lead family shapes the cover.
- **Beyond the ask:** The phone cover footer collision rides this lane because it owns
  `cover.py`. The lead family constrains the cover through the existing shape chooser, not
  a new mechanism.
- **Raw material:** `STYLES` in settings-v5.html; §14.8 (Style) and §15 in
  `docs/curated-edition-design.md`; ADR-0088 and its amendment 03 (proposed);
  `contracts/style.py` (`StyleOption`, `Tokens`); the cover shapes in `furniture/cover.py`;
  the shots in `harness-local/review/shots/qwen-r6/covers2/`.
- **Method and tools:** Contract change first, schema version raised; the six Looks as data
  in the style JSON; the palette resolves once at compose; every renderer reads the
  resolved tokens; amendment 04 drafted beside the code. Tests first for the contract.
- **Independent proof:** The critic suite (rhythm, box, fill, grid) on both Looks; rendered
  shots of one corpus day under House and under Daylight; both judges read the pixels.
- **Rewritten ask:** Make the paper's palette a reader choice with six named Looks; prove
  House and Daylight end to end; stop the phone cover's list running into the folio.

## Budget

Manager sets it proportionate. This is the round's largest lane: a gated contract change
plus two rendered proofs. Review scope if the palette resolution touches more than the
style, the composer and the renderer.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader picks a Look and every page of the edition renders
  with that palette; the cover opens in the Look's lead family.
- **Plausible failure:** A renderer keeps a hard-coded colour (the dark stock), so the
  Daylight cover alone changes and the body stays House. The lead family constraint
  silently narrows a day that had a better shape.
- **Falsifier:** Render one corpus day under both Looks; assert the resolved tokens differ
  on every page plan. Assert each cover shape is still reachable for some day under House.

## Plan
1. Draft amendment 04; contract change (`Style.looks`, `StyleOption` wiring) with tests.
2. The six Looks as style data; palette resolution at compose; renderers read it.
3. The lead family constrains the cover chooser, with a stated reason when it does.
4. The phone cover footer fix (`cover.py`).
5. House + Daylight proof on the corpus days; the critic suite; shots for the judges.

## Progress
- 2026-11-18: Task opened after the owner answered the three design questions.

Gate evidence: make verify-fast exit 0 on the final revision, 2861 passed, 0 problems, 8:36 (-n 8), run after the review fixes (desk_page helper + dead cover.chosen removal) landed. Vitest 477 passed for the --full tier; the slow tier belongs to the owner's test-pruning task. Post-gate commits by the pruning agent (189c1ef3) are its own task's evidence.

## Recall
### 2026-11-18T03:42:45+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- docs/adr/0088-amendment-04-the-look-is-the-palette.md (ACCEPTED by the owner, 18 November 2026)
- harness-local/agent-workflow/handoffs/DK0409-handoff.md
- harness-local/review/shots/r7/ (both Looks, both frames; compressed copies)

## Claims
| claim | probe | result |
|---|---|---|
| The Look is data: six gallery rows in looks.json, no engine code per Look | test_curated_looks.py (12 tests: gallery parity, option wiring, palette resolution) | passed |
| House is the regression anchor: layout bytes identical, only palette + style_version differ | the regenerated House fixture diff | proved (accent/soft follow the v5 gallery; the two owner specs disagree on House's accent — #9c7538 token vs #d8b276 gallery — flagged to the owner, one data row either way) |
| The whole paper renders the chosen Look; no renderer keeps a hard-wired colour | Luna's r7 Daylight pass (cover, contents, body, end page: "no hard-wired dark page treatment") | passed |
| The lead family filters the cover chooser with a structured reason; House keeps the full order | covers.py family tests + GLM structural pass on the bundles | passed |
| The phone cover's list stops above the folio | Luna's r7 collision check on the four r6 fix-first covers | GONE on all four |
| not proved | the four unproven Looks (Quiet, Vivid, Cover story, Split) ship as data but were never rendered and judged; pixel proof covers House + Daylight on the cover days and the live day only | not proved |
