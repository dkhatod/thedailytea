---
id: TASK-DK0413
title: "The sections cover leads with ranked picks; gold furniture reads"
owner: "Dhruv Khatod"
branch: ""
base: "e196e6d3"
status: IN_PROGRESS
subproject: "composition"
depends_on: []
created: "2026-11-18"
updated: "2026-11-18"
---

## Goal

The sections cover composes as an entry point, not an inventory: one selected story at
display weight, ranked picks behind it, one quiet desk line. Gold furniture reads on both
stocks. The owner ruled the shape (ranked picks lead) and the gold (tune per Look).

## Non-goals

The other cover shapes. The four unproven Looks' lead treatments. The editor extent gap.

## Definition
- **Assumptions and readings:** The owner's review found the live cover "an inventory, not
  an entry point"; Luna's art direction: lead with one selected story, a few ranked picks,
  desk counts demoted to quiet furniture. The gold ruling: House brightens toward #e0b26a,
  Daylight keeps #9c7538, furniture size/weight one honest step up (paper.json, not
  blocks.json — noted to the channel).
- **Questions asked:** Owner ruled ranked-picks lead and gold tuned per Look.
- **Beyond the ask:** The narrow frame demotes the display lead to the style's compact
  block with a stated fit.cover_lead_cut — hierarchy survives the phone.
- **Raw material:** The r7 shots and reviews.md; covers.py/cover.py; looks.json;
  paper.json type specs; the plan's lead and desk data.
- **Method and tools:** The sections cover as data (cover-sections block); red-first
  against the six-same-weight-lines state; the phone measured at lead 30 / picks 18 /
  desk 11 px.
- **Independent proof:** The fresh DeepSeek reviewer's pass; the fresh Luna's taste pass;
  the red-first test.
- **Rewritten ask:** Give the cover an entry point a reader trusts, and make the gold
  readable at real sizes on both stocks.

## Budget

One lane's width: cover.py/covers.py + style data. Proportionate.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader opens any desk day's cover and knows in two seconds
  what the edition is today.
- **Plausible failure:** The hierarchy holds on the live day but not on a heavier one, or
  the gold fix breaks House's regression anchor.
- **Falsifier:** The red-first cover test on the live day both frames; the looks parity
  test updated for the new House accent.

## Plan
1. The cover-sections block: summary, display lead, ranked picks, one desk line.
2. Gold: looks.json accents + paper.json type specs.
3. The phone's compact demotion with a stated reason.
4. Red-first tests; both frames; no verify-fast (owner ruling).

## Progress
- 2026-11-18: Lane complete (no commit). Live day both frames: 1 display lead + 4 ranked
  picks + 1 desk line, deepest 760 < folio 794; phone holds the hierarchy scaled.
  cover-sections-compact demotion with fit.cover_lead_cut. House accent #d8b276 ->
  #e0b26a; label 12/19 400->600; cover-date 13/17. 157 targeted tests green.
  rows._contents_rows deleted. Reviewer smell 11 recorded as a follow-up: the desk line
  still lists every desk with counts (the inventory the contents lane removed).

- 2026-11-19 (r9): The tail overlap fixed — cover_air.stack_tail stacks the three
  furniture lines with a stated 12 px gap (red-first: the phone plan's y-overlap), order
  desk line, pointer, extent. The quiet cover per the owner's ruling (capture 84a12aa7):
  the lone lead at display weight framed by two equal named fields (spare//2 each), no
  picks, no quiet sentence; the picks' absence stated as fit.cover_picks_absent. 133
  targeted tests green, cover.py 681 lines (under budget).

## Recall

## Artifacts
- The cover-sections block in covers.json; harness-local/review/shots/r8/ (both Looks).

## Claims
- | claim | probe | result |
  |---|---|---|
  | The cover leads with one display story then ranked picks | the red-first test (fails at HEAD's six same-weight rows) | passed |
  | The hierarchy holds on the phone | the phone cover shots (lead 30 / picks 18 / desk 11 px) | passed |
  | Gold furniture reads on both stocks | Luna's taste pass on r8 (pending) | not proved |
