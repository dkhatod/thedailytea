# Harness — command contract

The harness is a local-first CLI. It captures lessons, promotes them to rules,
manages tasks, and scans for seam touches. It does not depend on a model or an
editor.

Run `uv run harness/bin/harness.py <command> --help` to see the flags.

## For users (humans, not agents)

The harness is a **memory system for engineering lessons**. Agents write
captures while they work; you decide which ones become committed rules. Most
of what you will run is read-only.

**What you can see**

| Question | Command | What it shows |
|---|---|---|
| What keeps breaking? | `uv run harness/bin/harness.py digest` | Unpromoted lessons and failures from the recent inbox: recurring items (×N = captured N times) at the top, the rest grouped by domain. High-`×` items are the candidates worth turning into rules. |
| What should become a rule? | `... harness.py promote list` | Same candidates ranked by occurrence count, with `TASK-XXX@<ts>` keys ready to accept. |
| What rules exist? | `... harness.py rules` | The committed rules; `--show RULE-NNN` for the full record with evidence. |
| What is being worked on? | `... harness.py task list` | Active tasks; `task show <id>` for claims, artifacts, blockers. |
| What do I know about this area? | `... harness.py recall --domain plugins` | Promoted rules plus recent unpromoted lessons for the domain, most relevant first. Run it before starting work in an unfamiliar area. |

**Counting known issues.** Counts key on a capture's `issue:<slug>` tag when it has one, otherwise on its exact summary text. When a known issue happens again, capture it with the same `issue:` tag — the ×N goes up even if the wording differs. One-off problems need no tag; give a problem a tag when you suspect it will recur.

**The weekly loop (10 minutes, one designated person)**

```bash
uv run harness/bin/harness.py digest --week      # writes harness/digests/YYYY-WW.md
uv run harness/bin/harness.py promote list       # rank the candidates
uv run harness/bin/harness.py promote accept TASK-XXX@<ts>   # accept the good ones
```

Review each accepted rule (fill in `source_refs`), then commit the rule and
the digest together. Rejecting candidates costs nothing; they stay in the
inbox and reappear next week if they recur. Do not edit
`harness/memory/rules/` directly — `promote accept` is the only writer.

**What stays local**

`harness-local/` (the inbox, scratch, cache) is gitignored and personal.
Your captures never reach the repository; only the promoted rules do. You
can inspect the raw inbox with `cat harness-local/inbox/$(date +%F).jsonl` if
you want the unfiltered view.

## Layout

| Path | Purpose |
|---|---|
| `harness/harness.toml` | Configuration: domains, seam paths, verify gate, doc triggers |
| `harness/bin/harness.py` | The CLI (executable, and lintable) |
| `harness/memory/rules/RULE-NNN-*.json` | Promoted rules |
| `harness/memory/promoted.json` | Set of `(task, ts)` inbox entries already promoted |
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

Each line is one capture. These are grounded in real Daily Tea work
(sub-projects from §14, invariants from §7–§8).

```jsonl
{"ts":"2026-10-12T09:14:00Z","task":"TASK-012","type":"failure","domain":"plugins","subproject":"ingestion","tags":["import-linter","sdk","boundary"],"summary":"rss plugin imported app.services.source_service directly","resolution":"Moved logic behind ctx; plugin now imports only plugin_sdk","promoted":false}
{"ts":"2026-10-12T10:02:00Z","task":"TASK-015","type":"failure","domain":"sources","subproject":"foundation","tags":["scoping","user_id","repositories"],"summary":"sources_repo.list_sources() omitted the user_id filter in one branch","resolution":"Added user_id predicate; added invariant test","promoted":false}
{"ts":"2026-10-12T11:30:00Z","task":"TASK-021","type":"lesson","domain":"rankers","subproject":"composition","tags":["reasons","contract-test"],"summary":"newest_first returned an item with an empty reasons list; composer rejected it","resolution":"Every Ranked must carry >=1 reason; enforced in ranker contract test","promoted":false}
{"ts":"2026-10-12T13:45:00Z","task":"TASK-021","type":"note","domain":"editions","subproject":"composition","tags":["immutability"],"summary":"Considered updating edition.status after compose; rejected. Editions are never updated.","resolution":"","promoted":false}
{"ts":"2026-10-12T15:20:00Z","task":"TASK-018","type":"success","domain":"composition","subproject":"composition","tags":["golden-files"],"summary":"Composer golden test caught a silent reason-order change before merge","resolution":"","promoted":true}
```

### Field legend

| Field | Meaning |
|---|---|
| `ts` | UTC timestamp of the capture |
| `task` | The task file ID this belongs to |
| `type` | `failure` / `success` / `lesson` / `note` |
| `domain` | One of the `[domains]` values in `harness.toml` |
| `subproject` | One of the §14 sub-projects |
| `tags` | Free tags for recall filtering. Known issues get a stable `issue:<slug>` tag so recurrences count as one (×N) regardless of wording |
| `summary` | What happened, one line |
| `resolution` | The fix (empty for pure observations) |
| `promoted` | `false` until the weekly promoter turns it into a rule |

### How it feeds the loop

- The third line (`type: "lesson"`, `promoted: false`) is exactly what
  `make harness-digest` surfaces and what `make harness-promote` offers to
  turn into a committed `RULE-*.json`.
- After promotion, the CLI inlines that capture into the rule's `evidence`
  (committed) and flips `promoted: true` here so it is not suggested again.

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
`--summary`, `--resolution`. Prints the destination path. Writes a warning to
stderr if the diff touches a `seam_warn.warn_paths` prefix. `--domain` must be
in `harness.toml [domains].values`; unknown domains exit 2 with the valid list,
so a vocabulary change cannot silently strand captures. A `--task` that looks
neither like `TASK-DK0001` nor legacy `TASK-0002` prints a warning to stderr
but is recorded. Exits 0.

### `recall`

Prints the relevant rules. Sources: the promoted rules in `memory/rules/`, plus
the unpromoted, unresolved `lesson` and `failure` entries from the last
`recall_window_days` days (default 30). Filter with
`--domain` (validated against `[domains].values`) and `--tags`. Ranks by domain
match, then tag overlap, then recency. `--format json` returns the full rule
objects. `--for <task>` records the
recall in the task file's `## Recall` section (idempotent per domain); the
gate in `check` reads that record. Exits 0.

Every returned inbox candidate is imprinted to `harness-local/stats/usage.jsonl`
(exposure), and the text output prints the `use` command under each one.

### `use <TASK-XXX@ISO-TIMESTAMP>`

Records that a recalled capture was actually applied. The key is validated
against the inbox; unknown keys exit 1. Counts feed `promote list` (uses sort
first) and are stored in `promotion_evidence` at `promote accept`. Exits 0.

### `resolve <TASK-XXX@ISO-TIMESTAMP>`

Marks an inbox entry as handled — fixed, superseded, no longer applicable.
The key is validated against the inbox; unknown keys exit 1. Resolved entries
stay in the inbox for the record (and the occurrence count) but leave the
recall and promotion pools immediately, instead of waiting out
`recall_window_days`. Use it when a harness update makes a lesson stale; do
not delete inbox lines. Exits 0.

### `digest`

Prints a summary of the inbox for `digest.window_days`. Sections: a volume
by domain table, a **Recurring** section (summaries with ×N > 1, the
strongest rule candidates, highest count first), an **Expiring soon** section
(candidates aging out of the `recall_window_days` recall window within 7 days
— promote or resolve before the cliff; reads the recall window, not the digest
window), and the remaining lesson/failure candidates grouped by domain. One
line per unique summary:
a recurring summary is listed once, represented by its most recent capture,
with metadata _(type · task · date)_. `--week` writes to
`harness/digests/YYYY-WW.md`. `--out PATH` writes to a specific path. Exits 0.

### `promote list`

Lists the unpromoted `lesson`, `failure`, and `success` candidates as
`TASK-XXX@<iso-ts>` keys, each with its occurrence count (×N). Candidates with
the most occurrences sort first, so high-impact rules lead the list.

### `promote accept <key>`

Promotes one candidate. Builds `promotion_evidence` by aggregating all inbox
entries with the same `summary`. Validates the rule against the schema. Writes
`memory/rules/RULE-NNN-<slug>.json` and appends to `promoted.json`. Exits 0 on
success, 1 on validation failure.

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

`--full` runs `verify.full` (`make verify-full`) in the gate instead of
`verify.fast`. Run it when the work should be confirmed against the full suite
(frontend tests, e2e, everything `fast` skips) before the status changes.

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
    "independent_sources": true
  },
  "evidence": [{"ts": "...", "task": "...", "summary": "...", "resolution": "..."}],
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
3. Each week, a designated person runs `digest --week`, reviews `promote list`,
   and accepts the promising candidates with `promote accept <key>`.
4. `promote accept` aggregates the evidence and writes a new rule.
5. A human fills in `source_refs`, then commits the rule and the digest.

The harness records promotions in `promoted.json`. Re-promotion is idempotent,
because the promoted set is keyed by `(task, ts)`.
