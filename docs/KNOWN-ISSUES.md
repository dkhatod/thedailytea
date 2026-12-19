# Known issues

## RESOLVED: `sessions.absolute_expires_at` blocked every sign-in

**Status:** resolved 2026-10-09 by migration `d10d0e1f2a3b` (TASK-0006).
**Affected:** every database built by the migrations. No session could be
created, so nobody could sign in. Production was affected.
**Never affected:** `verify-fast` (the session tests are `slow`, so they run in
`verify-full`/CI, not at the task gate).

### Symptom

Every insert into `sessions` failed:

```text
psycopg.errors.NotNullViolation: null value in column "absolute_expires_at"
of relation "sessions" violates not-null constraint
```

In the suite it surfaced as 13 failed and 23 errored tests, all session or
sign-in related, with the root cause buried under cascading
`InFailedSqlTransaction` errors from the aborted transaction.

### Actual cause

The column is `NOT NULL`, but nothing ever writes it.

`app/core/auth/sessions.py` derives the absolute maximum from `created_at` +
`ABSOLUTE_TTL`, deliberately — "`created_at + ABSOLUTE_TTL` is derived, so it
cannot be extended by a bug" — and the purge query recomputes it in SQL. There
is no reader and no writer anywhere in the application.

The column exists only because the baseline migration (`c3d4e5f6a7b8`)
mirrored the hand-built cloud schema, which had it `NOT NULL`. `docs/schema.md`
never listed it in its `sessions` DDL, so the migration added a column the
design did not specify.

Proven pre-existing rather than introduced by TASK-0006's migrations: a
database migrated only to `c3d4e5f6a7b8` — before any `d`-migration — already
has the column `NOT NULL`.

### Fix

Drop the column (`d10`). The alternatives were rejected:

1. **Make it nullable.** Fixes the insert, keeps a dead column no code reads
   and no doc describes.
2. **Give it a default.** Creates a *second source of truth* for a value the
   application derives. The stored column could then disagree with the computed
   clamp — the same drift class `d8` removed by making `profiles.layout_schema`
   a generated column.

Regression tests: `backend/tests/test_auth_db_sessions.py` (3 tests, verified
to fail when the column is re-added). The whole slow suite went from 13 failed
/ 23 errors to 37 passed.

### Lesson

Copying a live schema into a migration also copies its mistakes, and nothing
checks that a `NOT NULL` column has a writer. A migration generated from a dump
is not the same as a migration that matches the design — the discrepancy here
was visible the whole time, because `docs/schema.md` never had the column.

## RESOLVED: an authored block size never reached the composer

### Symptom

The settings surface offers a block **Size** — "A quarter", "Half", "A whole page"
(ADR-0044). A paper that set one composed as if it had not: a rail asked for a
quarter page printed every brief its sources held, and the edition was identical
to the same layout without the setting.

### Actual cause

`selection.blocks_for_section` built every ordinary `Block` without its `height`:

```python
Block(key=..., items=..., media=..., style=..., look=..., width=...)  # no height
```

The contents branch passed it; every other look did not. The walk reads
`budget_of(walk, block)`, which reads `block.height`, so every block looked like
"as needed". The field was validated on save, stored in the layout, and dropped on
the one path the composer uses.

A second defect sat behind it: `walk_tiles.place_tile` computed the rows a budget
allows as `max(1, (budget - spent) // tile_rows)`, so a `quarter` share of 10 rows
printed two 7-row tile rows — 14 rows against a 10-row cap. The "first entry
always prints" rule (ADR-0044 §3) is a rule for an empty block, not a licence to
overrun once a row has printed.

### Why the suite did not catch it

Three probes "covered" block height, and each one patched around the defect:

- `test_dk0164_attempt_service_probe.py` was named
  `test_authored_block_height_is_not_passed_to_service_walk` — it asserted the bug.
- `test_dk0164_height_service_probe.py` and `test_dk0164_height_boundary_probe.py`
  monkeypatched `blocks_for_section` to inject the missing `height`, then
  recompiled `place_tile` from its own source text to compare two budget policies.

So the tests proved a compiled copy of the function against a field the product
never set. That is the failure mode ADR-0052 recorded: a probe that patches the
subject proves the patch.

### Fix

- `blocks_for_section` passes `height=spec.height`, with a comment naming ADR-0044.
- `place_tile` allows the first tile row past the budget only while `spent == 0`.
- The three probes are deleted. `backend/tests/test_block_height.py` states the
  contract through `ComposeService.compose`: the size reaches the walk, it is a
  cap, it never adds a page, and an entry look spends it on whole entries.

### Lesson

A key that is validated, stored, round-tripped in tests and read by nobody is a
dead setting (the same failure as `allow_archive`, TASK-DK0175). And a probe whose
name asserts the defect, or whose body patches in a missing field, is not
coverage — it is a record that nobody tested the shipped path.

## RESOLVED: `docs/schema.md` had drifted from the live schema

**Status:** resolved 2026-10-09 by `scripts/gen_schema_doc.py` (TASK-0006,
ADR-0004). Kept for the diagnosis and the numbers.
**Affected:** `docs/schema.md` section 3. Readers and agents writing migrations.

### Symptom

The file was hand-maintained and no longer matched the database. Two counts
made it concrete: the live `public` schema had **19** tables (20 with
`alembic_version`) and the file had **18**. Known differences:

| Area | `docs/schema.md` | Live schema |
| --- | --- | --- |
| `profile_item_seen` | `seen_at`, `item_id` `ON DELETE CASCADE` | `first_seen_at`, `item_id` `ON DELETE RESTRICT` |
| `editions` | `profile_id` `ON DELETE CASCADE` | `ON DELETE RESTRICT` |
| `jobs` | `BIGSERIAL`, `state` includes `done`, `jobs_dedupe_idx` | identity, `state` includes `dead`, `jobs_dedupe_active_uq` |
| `sessions` | no `absolute_expires_at` | had it until `d10` (now dropped) |
| `sources` | health/counters/fetch time on the row | moved to `source_state` in `d1` |
| `audit_log` | `target_user_id`, `target_resource`, `params` | `target_type`, `target_id`, `created_at` |
| `canonical_url` | absent | on `item_versions` and `profile_item_seen` (`d3`) |

### Cause

Finding **M** of the external schema review (TASK-0005): the cloud database was
built by hand, the document was written alongside it, and nothing compared the
two. TASK-0004 baselined the tables and closed the structural drift; the prose
DDL was not regenerated.

### Fix

`docs/schema.md` section 3 is now **generated** from the live database. The
prose — sections 1, 2, 4 and 5, plus the per-section introductions — is still
hand-written and safe to edit; only the block between the `GENERATED-DDL`
markers is machine-produced. `scripts/gen_schema_doc.py --check` exits 1 when
the file is stale. Nothing runs it automatically: `make schema-doc ARGS=--check`
is the target, and no CI step calls it (ADR-0004 step 1 says the same since
2026-12-14).

Regenerating also corrected a class of error the hand-maintenance had hidden:
the old file listed redundant `*_pkey` indexes that are already implied by the
inline constraints.

### Lesson

A document that must agree with a database, but is edited by hand, is a
scheduled drift. Generate it, or check it — ideally both, which is what the
markers plus `--check` now do.

## RESOLVED: false "Import X could not be resolved" warnings

**Status:** resolved 2026-10-07 by restarting pi. Kept for the diagnosis.
**Affected:** `lens_diagnostics` output and the editor's Problems panel.
**Never affected:** `make verify-fast`, CI, or the code.

### Symptom

Every third-party import in a Python file was reported as unresolved:

```text
L19: Import "pytest" could not be resolved
L20: Import "sqlalchemy" could not be resolved
L27: Import "app.config" could not be resolved
```

### Actual cause

The `pyright-langserver` child process that pi-lens spawns inherits
`VIRTUAL_ENV` from the pi process. There was no `.venv` in the repository when
that session's daemon started, so the variable was absent, and pyright resolved
the harness interpreter instead:

```console
# stale daemon (started before `uv sync` created .venv)
$ ps eww -p <pid> | tr ' ' '\n' | grep VIRTUAL_ENV
(absent)

# fresh daemon after restarting pi
$ ps eww -p <pid> | tr ' ' '\n' | grep VIRTUAL_ENV
VIRTUAL_ENV=/Users/USER/Documents/cs/thedailytea/.venv
```

That interpreter has none of the project's dependencies:

```console
$ /Users/USER/.pi-lens/pip-tools/bin/python3 -c "import sqlalchemy"
ModuleNotFoundError: No module named 'sqlalchemy'
```

### Correction to an earlier reading

I first blamed the daemon's working directory, which is
`/Users/USER/.pi-lens/tools/node_modules/pyright/dist` rather than the project
root. That is real, and it does mean the daemon reads `pyrightconfig.json` and
`pyproject.toml` only relative to that path. But after a restart the **new
daemon has the same cwd** and resolves everything correctly. So cwd was a
contributing factor, not the cause. The missing `VIRTUAL_ENV` was decisive.

Evidence that the code was always fine:

| Check | Result |
|---|---|
| Runtime, clean interpreter | all imports resolve |
| `uv run pyrefly check .` (the CI gate) | 0 errors |
| Fresh `pyright` CLI from the repo root | 0 errors, 0 missing imports |
| Fresh `pyright` CLI from the pyright dist dir | 4 missing imports |
| After restarting pi, `lens_diagnostics` on 7 files | 6 clean, 1 unrelated finding |

### Fix

Restart pi **after** `uv sync` has created `.venv`. The daemon then inherits the
correct `VIRTUAL_ENV`.

### Two workarounds considered and rejected

1. **Write `pyrightconfig.json` into the pyright install directory**
   (`~/.pi-lens/tools/node_modules/pyright/dist`). It works, but the directory
   is package-manager managed and would be wiped by a tool update. It would also
   apply to every repo on the machine.
2. **Add `# type: ignore` on the imports.** This would also hide a genuinely
   missing dependency, which is the one thing an import check exists to catch.

### Lesson

An editor's diagnostics are only as good as its interpreter. Before treating a
wall of unresolved imports as a code problem, check which interpreter the
language server is actually using.
