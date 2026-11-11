---
id: TASK-DK0265
title: "Clarify universal and personal agent instructions"
owner: "Dhruv Khatod"
branch: ""
base: "98c1de6a0ced699790646eb75d3b1b7047700f19"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---
## Goal

(restore me)

## Non-goals

(restore me)

## Definition

- **Assumptions and readings:** this task's body was overwritten by a manager scripting error on 2026-11-11 — a fill
  script matched this file instead of the new one by its id prefix. The title, status and dates are as they were; the Goal,
  Non-goals, Definition and Plan are gone, so every remaining field is a placeholder rather than an answer.
- **Questions asked:** owner asked whether the body can be restored; it cannot from git (the file was never tracked), so
  the answer is the owner's copy or a rewrite.
- **Beyond the ask:** a fill script that matches a file by id prefix is the defect; it must match the exact id and refuse
  when the file already has a body. Recorded in the workflow card.
- **Raw material:** this file's front matter, the manager's error, and the AGENTS.md edit the title names.
- **Method and tools:** restore from the owner's copy, or rewrite the Definition for the AGENTS.md change the title names.
- **Independent proof:** the Definition reads as answered again and `harness check` stops naming this file.
- **Rewritten ask:** "Restore this task's body, which the manager's scripting error destroyed; the title, status and dates
  are intact." 

## Progress
- 2026-11-11: body lost; flagged to the owner.
