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
| `harness-local/inbox/YYYY-MM-DD.jsonl` | Raw captures, one file per UTC day |
| `harness-local/improvements.md` | Agent-written harness improvement tickets (triage target) |
| `harness/tasks/active/TASK-NNNN-*.md` | Current tasks |
| `harness/tasks/done/` | Merged or abandoned tasks |
| `harness/digests/YYYY-WW.md` | Weekly digests |
| `harness/corpus/*.json` | Replayable failure scenarios |

## `harness-local/` — local scratch, gitignored

`harness-local/` is per-developer scratch space. Nothing in it is committed;
machine-specific and personal content belongs here, never in tracked files.

- `inbox/` — daily capture JSONL (written by `harness capture`).
- `improvements.md` — **harness improvement tickets.** When an agent hits
  friction in the CLI, gates, or docs contract, it appends a ticket here:
  problem, repro command, proposed fix, and the task where it occurred.
  A human triages the file: accepted items become tasks in `harness/tasks/`;
  rejected ones are struck through with a one-line reason.
- Free-form personal notes (e.g. `DEVNOTES.md`): local commands, gotchas,
  connection notes. Keep secrets in `.env`, not here.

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
