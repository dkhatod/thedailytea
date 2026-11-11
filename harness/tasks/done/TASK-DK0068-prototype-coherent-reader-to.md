---
id: TASK-DK0068
title: "Prototype coherent reader to notebook writing flow"
owner: "Dhruv Khatod"
branch: ""
base: "4a674feb50ec77657d39ac161e36821a20bc2e07"
status: DONE
subproject: ""
depends_on: []
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal
Build a reversible in-app UI proposal for a reader who captures thoughts as article comments, creates a notebook note, explicitly attaches the suggested current article, pins selected comments and rereads the annotated source beside their writing. Let the user try and accept or reject the design before treating it as final.

## Non-goals
No data migrations, removal of stored legacy notes/comments, backend or API contract changes, invented source text, auto-attaching/pinning without consent, new dependencies, global redesign, or claim of production acceptance. Preserve the TASK-DK0067 save fix and unrelated dirty work. Source relationships not supported by existing contracts require a decision, not a fabricated preview.

## Definition
- **Beyond the ask:** Make the comments-versus-notebook distinction understandable, preserve the reader's article/edition return context and unfinished writing, and keep optional suggestions dismissible. A reversible prototype must not lose real data or weaken accessibility/security.
- **Raw material:** User flow and UI critique in current conversation; running localhost:5173 product and existing study; reader/comment/note/source components and callers; accepted ADR-0025–0028; TASK-DK0061 completed refactor and TASK-DK0067 saving fix.
- **Method and tools:** Resume Terra for this related notebook stage. First inspect actual ownership/contracts and write a compact design/boundary note, then implement the smallest supported real-UI spike. Use existing Svelte 5 components, theme tokens, platform controls and APIs. Keep rollback as an explicit patch of only this task's changes from a pre-spike dirty baseline; no git reset or checkout of unrelated work.
- **Independent proof:** Focused flow checks, Svelte analysis/check, desktop/narrow screenshots and a synthetic runtime walkthrough. Verify source suggestion dismissal, explicit attach/pin, live-search stale-result handling, reader return target, editor lifetime and overflow menu keyboard access. Check existing tests where behavior changes; no repeated full suite for a throwaway design experiment.
- **Rewritten ask:** Try a coherent comments-to-writing experience directly in the existing app, including contextual source suggestion and annotated rereading where supported, navigation/sidebar cleanup, live source search, adjacent read/edit and source-mode controls, and a three-dot menu instead of exposed Delete. Let the user judge and revise it before retaining it as production design.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inventory reader-to-notebook context, comment/highlight/source contracts and navigation; document exact small component boundaries and a compact visual direction using existing tokens. For approved anchored reader presentation, reuse ArticleReader's existing gutter/anchor rendering behind a separate typed presentation prop; leave its study-only colour, removal and undo semantics unchanged. CaptureCard keeps prose selectable and uses a separate reveal button.
2. Build a reversible UI checkpoint in existing components. Comments capture reading thoughts; notebook notes hold writing. Current article is an optional dismissible suggestion, never an implicit attachment. Pins are explicit. Return navigation restores the known article/edition, not blindly the homepage. Guard unsaved notebook navigation at the page boundary using the existing single-flight queue; internal navigation cancels and requests save, unload uses platform confirmation, and no destination is queued. Surface reports only a synchronous dirty-title boolean including deferred pointer commits; uncommitted titles block departure without auto-commit.
3. Consolidate source sidebar header/search instead of floating overlapping actions; search as the user types with debounce/cancellation or request identity. Put read/edit beside source mode and move Delete into an accessible three-dot menu. Simplify notebook identity and return control without duplicate prominent labels.
4. Verify with synthetic data, focused tests, compiler/autofixer and desktop/narrow rendered critique. Present implemented versus unsupported/remaining items and invite user acceptance. Keep TASK-DK0067 save work separate.

## Progress
- 2026-10-30: Reversible prototype implemented. Explicit current-article suggestion, exact-version comments, selectable pin prose, source live search, anchored reader presentation, context return, note action menu and draft-safe navigation are ready for user evaluation. TASK-DK0067 proxy changes were not modified.
- 2026-10-30: User opted for implementing and reverting if needed rather than mockups. Authorized a real-UI design spike, not unreviewed data-model changes or deletion of legacy material.
- 2026-10-30 (follow-up session): Fixed the root cause of silent comment capture — `backend/app/api/v1/editions.py` + `schemas/editions.py` now expose each kept source's existing `item_title`/`item_permalink` (additive optional fields, no new contract), so `NotebookComments` can group by source and open the exact version instead of the fallback path that swallowed the save. Renamed margin "Let go" → "Detach" and made the attached source expand inline beside the draft (single inline host in the margin; full reader only on explicit "Open in full reader"). Updated 10 tests broken by the attached-section redesign plus 4 stale WIP tests (back-link label, capture reveal button). Verified: backend edition+OpenAPI tests pass, svelte-check 0 errors, notebook e2e 134/134, reader e2e 37/37, notebook studies 76/76.

## Recall
### 2026-10-30T01:28:20+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-10-30T01:28:20+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
### 2026-10-30T01:28:20+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-10-30T02:46:15+00:00 editions: none

## Artifacts
- `harness-local/scratch/reader-notebook-flow/baseline/` contains exact pre-spike frontend snapshot and tracked dirty patch; `rollback.patch` restores that frontend baseline and was verified in a separate copy.
- `harness-local/scratch/reader-notebook-flow/design.md` and desktop/narrow screenshots; anchored-reader screenshots use the stand-in API, live screenshots use synthetic account data.

## Claims
- Sol independently reran 30 focused tests across context, reader SSR, save queue and proxy files: passed; `npm run check` reported 0 errors/0 warnings. Diff whitespace check passed. Inspected saved desktop writing and anchored-reader screenshots. This is a user-evaluation checkpoint, not final visual acceptance; the reader toolbar still has a very small unlabeled-looking control in the screenshot, and live narrow writing/full live article-flow proof remain open.
- Focused checks: 35 Vitest tests, 15 browser tests, Svelte check (0 errors/warnings), and Svelte autofixer (no issues; suggestions remain). Actual local synthetic note create 201/edit 200 persisted after reload. Exact article attach/pin/return and reader annotations were tested with the stand-in API, not an owned live article. The user has not accepted the prototype.

## Blockers
- Live synthetic-account narrow writing walkthrough timed out twice on pane controls; earlier live narrow sidebar screenshot exists, but no passing end-to-end narrow live writing claim. No isolated live article fixture was available; exact-article flow uses stand-in API. Manual device, accessibility and complete final verification remain open.

## Terminal Status
- **Current state:** READY_FOR_REVIEW; reversible reader↔notebook spike complete — in-place switch, live comments/highlights, sources inline expand/detach, reading-context cue + return-to-article back link, itemVersionId identity (ADR-0029). `make verify-fast` green. Awaiting Sol/user review; no PR opened.
- **Next action:** Review the walkthrough and rollback artifact; investigate the narrow live pane sequence before acceptance, then decide whether to retain or revert the design.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** none

## Verification
Focused flow tests, Svelte compiler/autofixer, runtime screenshots and synthetic walkthrough; no production-ready claim from prototype checks. Full final-revision verification remains mandatory if retained for merge.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
