---
id: TASK-DK0062
title: "Obsidian local-vault connector and conflict-safe sync"
owner: "Dhruv Khatod"
branch: ""
base: "ceda972cb7bab4a3aba3b45a4a79523ebabf3578"
status: BLOCKED
subproject: "reader"
depends_on: ["TASK-DK0061"]
created: "2026-10-28"
updated: "2026-10-28"
---

## Goal

Let an authenticated user connect The Daily Tea to a chosen folder in their local Obsidian vault, including when The Daily Tea runs on a remote server. Design conflict-safe two-way synchronization before implementing it. The requester explicitly deferred this task; no connector code is approved by creating this record.

## Non-goals

- No arbitrary client-supplied server filesystem paths.
- No whole-vault sweep/prune, blind last-write-wins for note content, or silent overwrite of external edits.
- No automatic promotion of the prototype shared `/api/vault` writer into a multi-user product API.
- No desktop wrapper, background daemon, or browser-only fallback selected yet.

## Definition

- **Beyond the ask:** preserve external edits, stable note identity and Markdown/property/link round trips; isolate users, support revocable narrowly scoped connector authentication, establish delete/rename/conflict/offline semantics and a recovery path. A chosen folder is not permission to modify unrelated vault files.
- **Raw material:** ADR-0025; ADR-0026's vault boundary; actual `notes`, `note_marks`, `note_sources` schema/API; `frontend/src/routes/api/vault/+server.ts`; `frontend/src/lib/studies/notebook/vaultWrite.ts` and `vaultWriter.ts` plus tests; Docker bind mount in `compose.yaml`; official Obsidian Vault API; browser directory-picker compatibility and permission constraints.
- **Method and tools:** first confirm a written connector design and ADR, then create a dedicated implementation branch. Evaluate an Obsidian plugin against the user's previously stated sync direction. Use the Vault API rather than unrestricted Node filesystem access where possible. Authenticate over HTTPS; never place credentials in logs or exports. Test managed-file ownership, revision/hash reconciliation, renames, remote deletion, unknown files and reconnects against temporary vaults.
- **Independent proof:** automated API tenant-isolation/token-revocation/conflict tests, real Obsidian fixture-vault integration checks, a remote-server/local-client round trip, and a repeated two-device concurrent-edit recovery test. Demonstrate that unrelated and externally edited files remain byte-for-byte unchanged when not explicitly resolved. Verify backups/recovery, not just successful writes.
- **Rewritten ask:** design and later implement a safe local-vault connector so each user can select their own Obsidian subfolder and synchronize notes with this app without exposing host paths, crossing accounts, or losing either side's writing.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 80

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

Deferred by the requester. Before implementation, settle authentication/pairing, supported clients, sync format, revisions/deletions, selected-note scope and conflict UX in a written design. Obtain human approval, then define a bounded first release. This file records requirements, not an approved synchronization protocol.

## Progress
- 2026-10-28: User requested that local-vault work be captured as a blocked task for later. Account/device preferences and remaining notebook integration continue under TASK-DK0061.
- Investigation: server bind mounts reach only the Docker host, not a remote user's laptop. Browser `showDirectoryPicker` is not supported by Firefox/Safari in current MDN compatibility data. The prototype writer uses one shared configured directory; its route accepts request-provided note content without a user check in the handler. Product use requires hardening and a real trust boundary, not a directory-setting field.

## Recall

Recall auth, API, schema, deployment and frontend domains when unblocking; apply current rules, not this snapshot alone.

## Artifacts
- `docs/adr/0025-a-note-is-identified-by-its-id.md`
- `docs/adr/0026-notebook-account-preferences-and-device-layout.md`
- https://github.com/obsidianmd/obsidian-developer-docs/blob/main/en/Plugins/Vault.md
- https://developer.mozilla.org/en-US/docs/Web/API/Window/showDirectoryPicker

## Claims
- kind: criterion_met
  criterion: Local Obsidian connector requirements are preserved without starting implementation
  evidence: This task's explicit defer decision, blockers, raw sources and resume conditions. No connector, pairing flow, sync endpoint or real-vault write was created.

## Blockers
- Explicitly deferred by the requester until remaining notebook work is finished and they choose to resume this task.
- Requires an approved connector/authentication/conflict design before implementation. Stable IDs alone do not supply a synchronization protocol.

## Terminal Status
- **Current state:** BLOCKED by deliberate deferral, not a failed implementation.
- **Next action:** after TASK-DK0061 and explicit resumption, inspect current code and present the connector design for approval on its own branch.
- **PR:** not requested
- **Merge commit:** none

## Verification

No implementation or test-pass claim. On resumption, define connector-specific gates alongside the repository's `make verify-fast` and `make verify-full` gates.
