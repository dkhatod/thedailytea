---
id: TASK-DK0411
title: "The long-reads pages lose their chrome and gain an end mark"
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

No site chrome prints as copy: the "Blog / About / Search" fragments (and their like) are
refused in the facts builder, with a stated reason. The "Long reads" section line prints
once, not again mid-page. Meta lines on the long-reads pages are tightened. The end page
closes with the end mark, `- 30 -`, on the `EndPanel`.

## Non-goals

The long-reads pages' block scale (§15 rule 5 concerns are for the compositor round). New
facts kinds. Any change to the editor.

## Definition
- **Assumptions and readings:** The chrome is in the stored items' text on the live day, so
  the facts builder is the one place to refuse it (the same lesson as `has_still`: one
  refusal every consumer asks). The end mark is furniture, not content: it belongs to the
  style's `EndPanel`, so every edition closes the same way.
- **Questions asked:** Owner answered: add the end mark (recommended option taken).
- **Beyond the ask:** The refusal is a named predicate with a structured reason, so a new
  chrome shape says why it was cut instead of silently vanishing.
- **Raw material:** The live day's stored items (the Blog/About/Search text in
  `live-2026-11-16-refetched.json` and its measured corpus copy); the p. 15–16 shots
  (`body-a4-7.png`, `body-phone-7.png`) and both judges' findings; §15 rule 1 (a section
  opens on a line) and rule 13; `EndPanel` in `contracts/style.py`.
- **Method and tools:** A facts-builder predicate with tests first; the section-line
  dedup in the flow where the running head prints; the end mark in the end panel render.
- **Independent proof:** A facts test that walks every corpus item and asserts no printed
  line carries site chrome; a rendered end page with the mark; the box check.
- **Rewritten ask:** Clean the long-reads pages to print only the day's material, and make
  the paper's close deliberate with the end mark.

## Budget

A medium lane with three small defects. Proportionate; the facts predicate is the only
contract-adjacent piece.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader never sees site furniture printed as editorial
  copy; the edition ends on the mark.
- **Plausible failure:** The predicate refuses real copy (a false positive takes a good
  sentence out of the paper), or the end mark collides with the last row on a full page.
- **Falsifier:** The corpus walk (no refused line in any printed plan), and a rendered end
  page where the mark sits clear of the last row, on both frames.

## Plan
1. The chrome predicate in the facts builder, tests first on the live day's items.
2. The repeated section line: print once, with the running-head group.
3. Meta tightening on the long-reads blocks.
4. The end mark on the `EndPanel`; the box check on both frames.

## Progress
- 2026-11-18: Task opened; both judges named the p. 15–16 defects; the owner chose the end
  mark.
- 2026-11-18: Lane complete and verified (DeepSeek, no commit — tree state). Chrome
  refused by site_menu in facts/body.py (the one module every consumer asks), widened
  UI_WORDS, corpus property walk, three real sentences pinned to survive; the section
  name prints once (running head keeps the name, the opener prints count+minutes);
  pour.py re-prints a head that rolled to the next page; the end mark centred on all
  three panel forms, >=36 px clear, both frames (70 furniture tests pass). Ruff clean;
  pyrefly's 17 errors proved pre-existing in a clean worktree at HEAD. Live day badness
  50867.5 -> 28116.2. Rulings recorded: p.15 watching-page 404 px air accepted (pre-existing
  composer behaviour, judged at proof); rule 11's source_name-is-a-stored-label is a named
  gap for the next facts round; the mark borrows the foot block pending DK0409's style
  files.

Gate evidence: make verify-fast exit 0 on the final revision, 2861 passed, 0 problems.

## Recall
### 2026-11-18T03:42:49+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- harness-local/inbox/oaknova.md (the lane's fork notes)
- harness-local/review/shots/r7/house/r7-house-body-a4-7.png (p15-16 as the judges read it)

## Claims
| claim | probe | result |
|---|---|---|
| Site chrome never prints as copy, corpus-wide | test_facts_chrome_blocks.py (red-first, the live Blog/About/Search/Techdirt case) + test_curated_facts_corpus.py property walk | passed (29 + 23) |
| The refusal does not take real copy | three pinned SURVIVE sentences | passed |
| The section name prints once | test_curated_desk_flow.py rule-1 assertion + Luna's r7 pixel check ("the extra mid-page section header is also gone") | passed |
| The edition closes on the end mark, all forms, both frames | test_curated_furniture.py (three panel forms x two frames: one mark, >=36 px clear, centred within 1 px) | 70 passed |
| The long-reads pages improved | live-day badness | 50867.5 -> 28116.2 |
| not proved | rule 11's source_name is still the stored label (named gap for the next facts round); p15's 404 px watching-page air accepted as pre-existing composer behaviour, judged at the next composition round | not proved |
