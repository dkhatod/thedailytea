---
id: TASK-DK0353
title: "Take the 1004.5px hole on image-heavy A4 p11"
owner: "Dhruv Khatod"
branch: "feat/composition-overhaul"
base: "b7d4aba1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"
depends_on: ["TASK-DK0352"]
created: "2026-11-12"
updated: "2026-11-12"
---
## Goal
`image-heavy` A4 page 11 ends **1004.5px** short (capacity 1501.3, used 496.8) and the next page opens
`item-00`: a story's worth of room, with a story waiting for it. The producer must either take that
story's opening on p11 or state, with numbers, the rule that stops it.
## Why it is open, and what answers it
Measured by TASK-DK0352 after the em factor became the target's measured 0.473: the opening producer
now fires twice on `long-read` A4 (p6 with 323.6px of room, p13 with 187.2px) and twice on
`image-heavy`, so it is not asleep. p11 is the largest genuine hole on any frozen day, four times the
room it took on p6, and it did not move. `test_composition_shared_page.py` has no case this size.
## Non-goals
No change to `backend/app/composition/intent/furniture.py`'s measure or head model, and none to the
stance files: the measure is settled. Not the index sheet and not the close.
## Definition
- **Assumptions and readings:** "a placement opportunity" is the empty-space ledger's second class
  (`docs/studies/empty-space-ledger.md`): eligible material existed, the room existed, the composer
  did not take it.
- **Questions asked:** none yet; the first is whether the next story's own price (head + first run)
  is what refuses it, or the share rule (`room - needed < own_last`).
- **Beyond the ask:** p11 is also the case that would prove the head charge is not merely correct but
  *useful* — a page with 1004px of room can pay a 180px display head twice over.
- **Raw material:** the plan of `harness-local/freeze/image-heavy/material.json` at shape a4;
  `page.opening-declined` on p11, if it exists, carries `needed_px`, `free_px` and `own_last_px`.
- **Method and tools:** print p11's decline record, then the next story's `opening_price` and the
  share rule's own numbers; a falsifier that asserts p11 carries two placements or states why not.
- **Independent proof:** the drawn page, not the plan — the ledger's `page-ledger.mjs` route.
- **Rewritten ask:** make `image-heavy` A4 p11 either carry the next story's opening or say, with the
  four numbers, which rule refuses it.
## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50
