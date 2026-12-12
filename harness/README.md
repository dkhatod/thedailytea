# Harness — command contract

The harness is a local-first CLI. It captures lessons, promotes them to rules,
manages tasks, and scans for seam touches. It does not depend on a model or an
editor.

Run `uv run harness/bin/harness.py <command> --help` to see the flags.

## Checking a product decision

Use the existing task fields. A routine change does not need a separate design document.

- **Assumptions and readings:** identify the reader’s action and its scope. Follow the [task map](../docs/README.md#start-by-task) to the governing decision. A recalled note, mockup or historical task helps locate evidence; it does not override the decision.
- **Raw material:** name the route, query, migration or reader that establishes today’s behavior. If it differs from the intended behavior, state both. Leave an unresolved choice open.
- **Independent proof:** change one fact and check its nearest neighbor. For a paper preference, check another paper. For a correction, reopen an older issue. For a new setting, show the result without configuring it.

For a documentation handoff, ask a fresh reader to start at the tracked README **and** at a search result. Give them a scenario, not the expected answer. Ask which decision applies, what the system actually does and what they still cannot infer. Check their citations before acting on the report. Record a counterexample under Claims, including the limits of the check.

When retiring a document, search its basename with `git grep -nF`. Check tests that parse headings or tables and code that builds paths. Remove duplicate instructions. Update live links, or keep a short expired pointer if callers still need the path. Do not change an ADR’s status to make the implementation appear compliant.

## For users (humans, not agents)

The harness is a **memory system for engineering lessons**. Agents write
captures while they work; you decide which ones become committed rules. Most
of what you will run is read-only.

**What you can see**

| Question | Command | What it shows |
|---|---|---|
| What keeps breaking? | `uv run harness/bin/harness.py digest` | Recent unpromoted lessons, failures, and successes, grouped by issue/domain with stable IDs and evidence. Counts are lifetime occurrences, not necessarily repeated failures. |
| What should become a rule? | `... harness.py promote list` | The same candidate pool, ranked by actual uses, distinct tasks, occurrences, then newest. |
| What rules exist? | `... harness.py rules` | The committed rules; `--show RULE-NNN` for the full record with evidence. |
| What is being worked on? | `... harness.py task list` | Active tasks; `task show <id>` for claims, artifacts, blockers. |
| What do I know about this area? | `... harness.py recall --domain plugins` | Promoted rules plus recent unpromoted lessons for the domain, most relevant first. Run it before starting work in an unfamiliar area. |

**Counting known issues.** Counts key on a capture's `issue:<slug>` tag when it has one, otherwise on its exact summary text. When a known issue happens again, capture it with the same `issue:` tag — the ×N goes up even if the wording differs. One-off problems need no tag; give a problem a tag when you suspect it will recur.

**The weekly loop (10 minutes, one designated person)**

```bash
uv run harness/bin/harness.py digest --week
uv run harness/bin/harness.py promote list
```

Copy a capture UUID from the output. Prepare a concise rule and preview it
with the exact arguments you intend to accept (replace `CAPTURE_ID`):

```bash
uv run harness/bin/harness.py promote accept CAPTURE_ID \
  --rule 'For helper-backed features, test behavior at the consuming surface.' \
  --rationale 'Helper unit tests cannot detect missing integration.' \
  --domain testing --tags issue:feature-wiring,render-test \
  --refs docs/testing-and-deployment.md --dry-run
```

The preview prints the complete rule, original evidence, scope, and lifetime
statistics without writes. Human approval covers that exact draft. Repeat the
command without `--dry-run` only after approval. Record accepted rule IDs and
hold/resolve decisions alongside the dated digest; keep the review snapshot
rather than silently replacing it after each acceptance. Commit only when asked.

`make harness-digest` writes the weekly snapshot; `make harness-promote` lists
candidates. Both accept filters via `ARGS`, for example
`make harness-promote ARGS=--all`. Normal views use the same seven-day default;
use `--days 30` or `--all` on either command to review older history.

Use `promote amend RULE-NNN --dry-run ...` for later editorial corrections;
amendment preserves original evidence and promotion statistics. Do not edit
`harness/memory/rules/` directly. Human judgment decides what becomes policy;
the CLI validates and persists it, without a model dependency.

**What stays local**

`harness-local/` (the inbox, scratch, cache) is gitignored and personal.
Raw inbox files stay local. Promotion commits copies of the supporting captures
inside a rule; digest snapshots also include summaries and resolutions. Never
capture secrets, item content, or personal identifiers. Inspect a dated inbox
file directly if you need the unfiltered history.

## Layout

| Path | Purpose |
|---|---|
| `harness/harness.toml` | Configuration: domains, seam paths, verify gate, doc triggers |
| `harness/bin/harness.py` | The CLI (executable, and lintable) |
| `harness/memory/rules/RULE-NNN-*.json` | Promoted rules |
| `harness/memory/promoted.json` | Capture-ID-to-rule markers; historical task/timestamp markers remain readable |
| `harness-local/inbox/YYYY-MM-DD.jsonl` | Raw captures, one file per UTC day (primary) |
| `harness-local/scratch/`, `harness-local/cache/` | Optional local scratch and memoization, deletable |
| `harness/tasks/active/TASK-<initials><NNNN>-*.md` | Current tasks |
| `harness/tasks/done/` | Merged or abandoned tasks |
| `harness/digests/YYYY-WW.md` | Weekly digests |
| `harness/corpus/*.json` | Replayable failure scenarios |

## `harness-local/` — local, gitignored, ephemeral

`harness-local/` is gitignored, personal, and ephemeral. The main file type is
the **daily inbox** — one JSONL file per day, one line per capture, written by
`harness capture`. Nothing here is committed.

### Primary example: `harness-local/inbox/2026-10-12.jsonl`

Each line contains one learning, not a whole session:

```jsonl
{"id":"b9893e28-8e5f-4970-8563-7e4c8f740af0","ts":"2026-10-12T09:14:00+00:00","task":"TASK-DK0001","type":"lesson","domain":"testing","subproject":"reader","tags":["issue:feature-wiring","render-test"],"summary":"When adding behavior through a helper, test it at the consuming surface; helper tests cannot detect missing integration.","resolution":"adFilter.ts passed unit tests but ArticleReader did not import it. Added consuming-surface coverage in article.render.test.ts and wired adBlockIndexes."}
```

### Field legend

| Field | Meaning |
|---|---|
| `id` | UUID assigned by capture; use it for promotion, usage, and resolution |
| `ts` | UTC timestamp; metadata, not identity |
| `task` | The task file ID this belongs to |
| `type` | `failure` / `success` / `lesson` / `note` |
| `domain` | One of the `[domains]` values in `harness.toml` |
| `subproject` | One of the §14 sub-projects |
| `tags` | Free tags for recall filtering. Known issues get a stable `issue:<slug>` tag so recurrences count as one (×N) regardless of wording |
| `summary` | One condition/action lesson, or an unresolved observed failure; nonblank |
| `resolution` | Incident, demonstrated cause, fix, and verification evidence; empty when unknown |

### How it feeds the loop

Lessons, failures, and successes can enter review; notes are not candidates.
Promotion copies the complete same-issue candidate history into `evidence` and
records each contributing capture ID in `promoted.json`. It never rewrites inbox
lines. Lifetime counts exclude notes and include resolved history as evidence.
An already-promoted sibling blocks a second rule for the same issue; amend the
existing rule instead of duplicating policy.

### Capture quality

For a proven lesson, write: **When [condition], [action], because [mechanism].**
The summary should stand alone in recall. Keep the incident chronology, exact
fix, relevant file/test paths, and actual verification results in `resolution`.
One learning per capture; do not bundle unrelated failures. Record only measured
results, and do not invent a cause or a successful test.

An unresolved failure can simply describe the observed behavior with an empty
resolution. It is not rule-ready until there is an actionable, supported lesson.
Successes should explain the reusable method, not just say that work shipped.

A promoted rule normally needs one or two sentences: its trigger, required
action, and a useful verification or scope boundary. Keep historical detail in
evidence. Avoid vague directions, unsupported absolutes, and needless file-name
specificity. Choose the domain where the next agent needs the advice (for
example, `tooling` for general agent workflow, not the component where it arose).
Use `issue:<slug>` only for the same known problem; thematic similarity is not
proof of independent recurrence.

### Capture identity

New entries store random UUIDs. Old entries receive deterministic UUIDs at read
time from their relative file path, line number, and original record; no migration
rewrites the inbox. Keep historical inbox lines and locations unchanged so these
IDs stay stable. Distinct records in the same second remain independently usable.

Legacy `TASK-XXX@ISO-TIMESTAMP` aliases work only if they identify exactly one
capture across the whole inbox, including promoted/resolved records. Ambiguous
aliases fail without mutation; use the UUID shown by list/digest/recall instead.
Historical promotion markers are matched to their referenced rule's exact raw
evidence where necessary. Ambiguous legacy usage and resolution events are
warned about and not assigned by guesswork; their original records remain intact.
The command reads one snapshot and warns once per ambiguous alias. Corrupt
promotion state blocks the command rather than silently resetting history.

### The other `harness-local/` folders

These are looser and optional. Same rule: never committed.

```text
harness-local/
├── inbox/
│   └── 2026-10-12.jsonl      # structured captures (above)
├── scratch/
│   └── TASK-021-compose-dryrun.txt   # throwaway agent working files
└── cache/
    └── recall-plugins.json           # local memoized recall results
```

`scratch/` holds anything an agent writes while reasoning (dry-run output, a
draft migration, a diff it is studying, harness improvement tickets). `cache/`
is for local speed-ups only. Both can be deleted at any time with no loss,
because anything worth keeping should have been captured into `inbox/`.

Key properties: one file per day, append-only, gitignored, machine-written.
Humans and agents write to it; only `harness promote` moves value out of it
into the committed `harness/memory/rules/`.

## Commands

### `capture`

Appends a JSONL entry to today's inbox file. Fields: `--task`, `--type`
(`failure|success|lesson|note`), `--domain`, `--subproject`, `--tags`,
`--summary`, `--resolution`. Prints the new UUID and destination path. Blank
summaries exit 2 without writing. Legacy blank summaries are warned about and
excluded from candidate views, not allowed to hide healthy captures. Writes a warning to
stderr if the diff touches a `seam_warn.warn_paths` prefix. `--domain` must be
in `harness.toml [domains].values`; unknown domains exit 2 with the valid list,
so a vocabulary change cannot silently strand captures. A `--task` that looks
neither like `TASK-DK0001` nor legacy `TASK-0002` prints a warning to stderr
but is recorded. Exits 0.

### `recall`

Prints the relevant rules. Sources: the promoted rules in `memory/rules/`, plus
the unpromoted, unresolved `lesson`, `failure`, and `success` entries from the last
`recall_window_days` days (default 30). Filter with
`--domain` (validated against `[domains].values`) and `--tags`. Ranks by domain
match, then tag overlap, then recency. `--format json` returns the full rule
objects. `--for <task>` records the
recall in the task file's `## Recall` section (idempotent per domain); the
gate in `check` reads that record. Exits 0.

Every returned inbox candidate is imprinted by capture ID to
`harness-local/stats/usage.jsonl` (exposure). Text output includes its UUID,
resolution, lifetime occurrence/task counts, usage, and a `use` command. A recall
impression is not evidence of actual application; record `use` only when helpful.

### `use <capture-id>`

Records that a recalled capture was actually applied. Unknown IDs or ambiguous
legacy aliases exit 1. Counts feed promotion ranking and grouped
`promotion_evidence`; unrelated captures never share usage attribution. Exits 0.

### `resolve <capture-id>`

Marks an inbox entry as handled — fixed, superseded, no longer applicable.
The ID is validated against the inbox; unknown IDs and ambiguous legacy aliases exit 1. Resolved entries
stay in the inbox for the record (and the occurrence count) but leave the
recall and promotion pools immediately, instead of waiting out
`recall_window_days`. Use it when a harness update makes a lesson stale; do
not delete inbox lines. Exits 0.

### `digest`

Reviews the same lessons/failures/successes as `promote list`, using
`digest.window_days` (default 7). Override with `--days N` or `--all`; those
options are mutually exclusive. Notes, promoted records, and resolved records
are excluded. Each issue is represented once, with a stable capture ID,
resolution, lifetime counts, distinct tasks, and actual-use/recall signals.
Grouping uses an explicit issue tag or an exact summary, not semantic similarity.

Sections: volume by domain, recurring issues, expiring-soon advisory, and the
remaining issues by domain. Counts explicitly cover lifetime history, even when
the candidate window is short. Expiry is separately computed from the recall
window; it does not extend the main candidate pool. `--week` writes
`harness/digests/YYYY-WW.md`; `--out PATH` chooses a destination. Snapshot before
acceptance; append review decisions rather than refreshing away the evidence.
Exits 0.

### `promote list`

Lists the same window and candidate types as `digest`. Supports `--days N` or
`--all`. Stable IDs, resolution, lifetime occurrence counts, distinct tasks, and
usage are printed. Sort order: actual uses, distinct tasks, occurrences, then
newest. Neither raw volume nor recall exposure alone justifies a rule.

### `promote accept <capture-id>`

Requires nonempty `--refs REF[,REF...]`. Local references must exist inside the
repository; `#anchors` and HTTP(S) URLs are supported (anchor contents and remote
availability are not checked). Choose references that support the actual rule,
not merely a convenient existing document.

Editorial overrides: `--rule`, `--rationale`, `--domain`, `--subproject`, `--tags`,
and `--by`. Use `--subproject ''` to clear incident-specific scope.
Domain must be configured; rule text must be nonblank. Author defaults to Git
`user.name`. With no overrides, summary/resolution remain the default rule and
rationale; use explicit wording for incidents that are not already concise policy.

`--dry-run` prints the complete proposed JSON without creating directories,
writing state, or marking captures. Preview and accept the same approved draft.
Raw same-issue lessons/failures/successes, including resolved history, are kept in
`evidence`; counts and usage cover that exact history. Notes do not contribute.
Every contributing capture is marked by its own ID. Reaccepting a promoted ID
is a successful no-op. A different sibling of an already-promoted issue is
rejected; amend the existing rule rather than minting duplicate policy.

Writes `memory/rules/RULE-NNN-<slug>.json` and atomically replaces the marker
store. If marker persistence fails, the new rule is removed. This is a local,
single-promoter workflow, not a concurrent multi-writer transaction service.
Exits 0 on success, 1 on validation/persistence failure.

### `promote amend <rule-id>`

Uses the same editorial flags and reference/domain validation as acceptance.
Preview with `--dry-run`, get approval, then repeat without it. Preserves
`evidence` and `promotion_evidence`, and records amendment date/author. Explicit
`--by` corrects `added_by` too. Amendment does not rename the existing file or
infer new evidence, and does not rewrite capture history.

### `rules [--show RULE-NNN]`

Lists rules with id, status, domain, and text. `--show` prints the full JSON.

### `check`

Scans the diff (staged + unstaged + untracked + committed-not-merged) for
`seam_warn.warn_paths`. Prints each hit with its domain and a matching `recall`
command. Without `--fail-on-seam` it is advisory: always exits 0. Use it as a
pre-commit hook.

With `--task <id> --fail-on-seam` it becomes a gate: exit 1 when a touched seam
domain has no recall record. A seam is covered by a record line in the task
file's `## Recall` section, or by a domain rule whose `sensor` command exits
with its expected code. With no `--task`, the recall record may be in any
active task file. Both modes run in `make verify-fast` (loose mode) so the gate
is enforced by CI, not by habit.

### `scrub`

Scans every tracked file for personal identifiers that must not reach a public
branch: home paths (`/Users/<name>/`, `/home/<name>/`), machine hostnames
(`@*.local`), GitHub tokens, AWS access keys, and email addresses. Placeholder
values (example domains, `/Users/USER/`, `user:pass@host` database URLs)
are whitelisted. Exit 1 with a `file:line [kind]` listing when it finds
anything. Runs in `make verify-fast` after `check`; in CI it is complemented
by gitleaks, which covers token formats that `scrub`'s patterns do not
(scrub finds PII that gitleaks does not).

### `task new`

Creates `harness/tasks/active/TASK-<initials><NNNN>-<slug>.md` from
`TEMPLATE.md`, and fills in `owner:` from `git config user.name`.

Task IDs are namespaced per author: `TASK-DK0001` for Dhruv Khatod. The
counter is per-author, so two people branching from the same commit cannot
mint the same ID. That was a real bug: a global max-scan over local files gave
everyone `TASK-0007` until merge, and by then `capture --task TASK-0007`,
`recall --for TASK-0007` and every PR title pointed at two different tasks.

- **Initials** come from `git config user.name`: first and last token, so
  `Ana Maria Silva` is `AS`. One-word names give one letter (`dhruv` -> `D`).
- **No `user.name` is an error**, not a fallback. A shared namespace is the
  failure the prefix exists to prevent, so `task new` refuses and tells you to
  set the config (or pass `--id`).
- **`TASK-NNNN` remains valid.** The six original task files keep working and
  need no migration; a change to those IDs would invalidate every memory
  capture that references them. New IDs use the prefix.
- **`--id` overrides** the derived ID, for a task carved out of someone else's
  work or a deliberate number choice.
- **Collisions are still refused.** `task new` errors if the ID exists in
  `active/` or `done/`, so a stale branch cannot silently duplicate a number.

### `task update <id> --status <state>`

Updates the status field. If the new status is in `verify.gate_statuses`
(default: `READY_FOR_REVIEW`), runs `verify.fast` first. On failure, the status
does **not** change and the exit code is 1. `--skip-verify` overrides the gate.
Use it only in an emergency. Note the use in the task file.

For a genuinely docs-only task, `--docs-only` explicitly selects `verify.docs`
(`make verify-docs`): harness seam check, scrub and harness tests. Record the gate
level and command in task evidence. Executable, configuration and test behavior
changes are not docs-only. This declaration covers the task's scope only; it does
not establish readiness of unrelated dirty application work or the whole branch.
Missing docs-gate configuration fails closed.

Code review uses the default fast gate plus relevant regression checks. `--full`
selects `verify.full` instead and cannot be combined with `--docs-only`. Complete
verification is still required on the final revision before merge, preferably in
CI, including OpenAPI drift and Docker boot. CI excludes some browser tests;
run those locally on the final revision as well. Provision local Playwright
browsers once with `make setup-browsers`; routine tests do not install them.

### `task done <id> [--pr URL]`

Closes the task at PR creation, so the reviewer never has to touch the branch
(the reviewer touching it would leave them as a contributor on the PR). The
author runs it after `task update --status READY_FOR_REVIEW` has passed the
verification gate:

- **Requires READY_FOR_REVIEW.** Any other status is an error; the task is not
  done, and the gate has not attested to it. The refusal tells you what to run.
- **Moves the file** from `harness/tasks/active/` to `harness/tasks/done/`
  and sets `status: DONE` (a fifth, terminal status outside the update
  gate's choices — only `task done` can set it, and only from
  READY_FOR_REVIEW).
- **`--pr URL`** fills the `**PR:**` line in the Terminal Status section.
- **Idempotent.** Re-running it on a file already in `done/` is a no-op
  (useful when the PR link is added a second time).
- **Rework inverts it.** `task update <id> --status IN_PROGRESS` on a file in
  `done/` moves it back to `active/`; the cycle then repeats (fix, gate,
  done). `task list` and `task show` find the file in either directory.

### `task list` / `task show <id>`

Lists or prints task files.

### `corpus list` / `corpus show <id>` / `corpus run`

Scenarios are JSON files in `harness/corpus/`. Shape:

```json
{"id": "C-001", "title": "Import-linter catches service import",
 "command": "make verify-fast", "expect_returncode": 0}
```

`corpus run` executes each scenario's `command` and compares the return code.
Exits 0 if all scenarios pass.

## Rule schema

```json
{
  "id": "RULE-NNN",
  "domain": "...",
  "subproject": "...",
  "tags": ["...", "..."],
  "rule": "1-2 sentence statement.",
  "rationale": "...",
  "source_refs": ["docs/ARCHITECTURE.md#5"],
  "status": "active | superseded | deprecated",
  "supersedes": "RULE-NNN | null",
  "promotion_evidence": {
    "occurrences": 3,
    "sessions": ["TASK-042", "TASK-057"],
    "first_seen": "2026-08-15T...",
    "last_seen": "2026-10-01T...",
    "independent_sources": true,
    "recalls": 4,
    "uses": 2
  },
  "evidence": [{"id": "capture-uuid", "ts": "...", "task": "...", "summary": "...", "resolution": "..."}],
  "added": "YYYY-MM-DD",
  "added_by": "..."
}
```

Required fields: `id`, `domain`, `rule`, `added`, `added_by`. `status` defaults
to `active`. `promote accept` populates `promotion_evidence`.

## Exit codes

- `0` success
- `1` operation failed (validation, missing task, verification gate failure)
- `2` usage error

## Promotion lifecycle

1. The agent runs `capture` on a failure or an insight. The entry lands in
   `inbox/`.
2. `recall` surfaces the unpromoted entries for the relevant domain.
3. Each week, a designated person snapshots `digest --week`, reviews
   `promote list`, and previews a concise draft with `promote accept <capture-id>
   --dry-run`, including scope, rationale, and source references.
4. Human approval covers the draft; the CLI aggregates original evidence and
   writes the rule only when the approved command is run without `--dry-run`.
5. Record decisions alongside the snapshot. Commit rule, marker, and digest
   together when asked. Use `promote amend` for later editorial corrections.

Promotion markers use stable capture IDs. Historical task/timestamp markers are
read through evidence-based compatibility matching, never first-match selection.
No promotion rewrites the local inbox. See Capture identity for ambiguity limits.
