---
id: TASK-DK0193
title: "Explore distinctive editorial voices"
owner: "Dhruv Khatod"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Create contrasting visual mockups that interpret the owner's references and make editorial direction reviewable.

## Non-goals

No production reader, composition algorithm, or claims of automated generation.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** These are hand-directed studies for discussion, not algorithm output. Show distinct editorial voices while preserving reading hierarchy.
- **Questions asked:** Owner chose edition rhythm and outside references; clarified Monocle, Apartamento, The Verge and Popeyes, and requested variations.
- **Beyond the ask:** Use consistent content to make visual choices comparable, and show an interior alongside each front.
- **Raw material:** Owner's references; docs/paper-page-design.md, docs/editorial-direction.md, and editorial-rhythm studies.
- **Method and tools:** Build local static HTML and inspect in a browser; use the blank-page and frontend-design methods.
- **Independent proof:** Browser rendering at desktop and mobile, with explicit labels that studies are hand directed; owner judges visual fit.
- **Rewritten ask:** Show contrasting, warm, distinctive, newspaper-rooted edition voices so the owner can identify a direction before production changes.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Review existing visual assets and editorial direction.
2. Make multiple contrasting front and interior studies with the same content.
3. Inspect rendering, record limits, and share a local URL.

## Progress
- 2026-11-08: Created three hand-directed front/interior pairs in harness-local/experiments/editorial-voices/index.html. Browser checks found all six images loaded, no paper overflow at the tested desktop and 390px widths, and no horizontal page overflow at 390px.
- Owner preferred 03's intimacy, warm palette, and headline-over-image front, with more use of space, especially in the interior. Added two fuller interior variations with bottom-anchored folios and supporting content; checked for overflow at desktop and 390px.
- Owner preferred the layered interior's contrasting band as a way to separate groups. Added a three-page edition study: image-led front, layered feature, and text-heavy interior with a different typographic divider. Browser checks: all three images loaded and no page overflow at 1200px or 390px. Owner review and full verification remain open.

## Recall
### 2026-11-08T06:27:19+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Local study: harness-local/experiments/editorial-voices/index.html
- Local server: http://127.0.0.1:8765/

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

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
