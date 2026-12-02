# ADR-0044: A paper says why it is late or missing

- **Status:** proposed
- **Date:** 2026-11-06
- **Deciders:** unchangingConstant (review: pending)
- **Related:** TASK-U0004, TASK-U0003 (schedules), docs/composition.md §5 §7,
  docs/user-flows.md §2, docs/auth-and-api.md §3 §4

## Context

A scheduled paper can fail to arrive, or arrive late, for about ten reasons in
the scheduler, the job queue and the worker. Until now the reader saw none of
them: a failed scheduled compose is recorded only in `jobs.last_error`, a dead
worker only in `worker_heartbeat`, and a paper the scheduler cannot read only
as `profiles.next_compose_at = NULL`, which the UI shows by hiding the "next
edition" line. Only a manual "Generate my paper" reported its failure.

Readers do not need ten causes. They need to know whether to wait, whether
they can act, and whether anything is wrong with their settings.

## Decision

1. **One endpoint, derived on read.** `GET /v1/profiles/{id}/status` returns
   `{status, notes}`. `status` is at most one structured reason
   (`{kind: "paper_status", code, params}`); `notes` are reasons on the latest
   edition (`kind: "edition_note"`). Nothing new is stored: the reasons come
   from the worker heartbeat, `next_compose_at`, the latest due scheduled
   compose job (found by its dedupe key, `compose:{paper}:{slot}`), and the
   latest edition. No migration.
2. **Four statuses, fixed precedence:** `press_stopped`, `unavailable`,
   `edition_failed`, `running_late`. The first that applies wins, so the
   reader never sees two contradictory messages.
3. **A catch-all, `unavailable`,** covers every failure the reader cannot fix:
   no next slot (a schedule the scheduler cannot read), a `dead` job, a failed
   job with an error other than `compose_failed`, and any job state the
   derivation does not know. It carries `params.ref`, a short code such as
   `dead:1234` that the reader can pass to whoever runs the site. Only codes
   matching `^[a-z][a-z0-9_]{0,39}$` pass through; anything else becomes
   `unknown`, so free text never reaches the reader.
4. **One note, `catchup`,** on an edition whose trigger is `catchup`.
5. **The derivation is pure** (`app.core.paper_status`) and table-tested; the
   sentences live in the frontend (`lib/paper/status.ts`), which maps an
   unknown code to the catch-all rather than to silence.
6. **A failed job is settled** once an edition was composed at or after it was
   due (for example a manual "Generate my paper"), and then raises nothing.

## Not decided here

The underlying failures are unchanged: no compose retry, no change to how the
scheduler handles a malformed schedule, no change to worker concurrency. Thin
editions (sources that failed) are out of scope; TASK-DK0028 owns the
colophon's cut-count sentence.

## Consequences

- The home page shows one message when the latest paper is late or missing.
- A new failure mode falls into `unavailable` by default, so it is reported
  before anyone classifies it.
- `press_stopped` is instance-wide: when the worker is down, every reader sees
  it, including readers whose next slot is days away. That is true (no paper
  will be made until the worker returns), and it is the case an operator most
  needs reported.
- The status costs three small indexed reads per home page load.
