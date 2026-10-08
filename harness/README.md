# Harness — command contract

The harness is a local-first CLI. It captures lessons, promotes them to rules,
manages tasks, and scans for seam touches. It does not depend on a model or an
editor.

Run `uv run harness/bin/harness <command> --help` to see the flags.

## Layout

| Path | Purpose |
|---|---|
| `harness/harness.toml` | Configuration: domains, seam paths, verify gate, doc triggers |
| `harness/bin/harness` | The CLI (executable, no extension) |
| `harness/memory/rules/RULE-NNN-*.json` | Promoted rules |
| `harness/memory/promoted.json` | Set of `(task, ts)` inbox entries already promoted |
| `harness-local/inbox/YYYY-MM-DD.jsonl` | Raw captures, one file per UTC day (primary) |
| `harness-local/scratch/`, `harness-local/cache/` | Optional local scratch and memoization, deletable |
| `harness/tasks/active/TASK-NNNN-*.md` | Current tasks |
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
| `tags` | Free tags for recall filtering |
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
stderr if the diff touches a `seam_warn.warn_paths` prefix. Exits 0.

### `recall`

Prints the relevant rules. Sources: the promoted rules in `memory/rules/`, plus
the unpromoted `lesson` and `failure` entries from the last 14 days. Filter with
`--domain` and `--tags`. Ranks by domain match, then tag overlap, then recency.
`--format json` returns the full rule objects. Exits 0.

### `digest`

Prints a summary of the inbox for `digest.window_days`. Groups by domain. Lists
the unpromoted lessons and failures. `--week` writes to
`harness/digests/YYYY-WW.md`. `--out PATH` writes to a specific path. Exits 0.

### `promote list`

Lists the unpromoted `lesson` candidates as `TASK-XXX@<iso-ts>` keys.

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
command. Always exits 0. The command is advisory, not a gate. Use it as a
pre-commit hook.

### `task new`

Creates `harness/tasks/active/TASK-NNNN-<slug>.md` from `TEMPLATE.md`. Task IDs
are `TASK-NNNN`, zero-padded, auto-incrementing from the highest existing ID.

### `task update <id> --status <state>`

Updates the status field. If the new status is in `verify.gate_statuses`
(default: `READY_FOR_REVIEW`), runs `verify.fast` first. On failure, the status
does **not** change and the exit code is 1. `--skip-verify` overrides the gate.
Use it only in an emergency. Note the use in the task file.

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
