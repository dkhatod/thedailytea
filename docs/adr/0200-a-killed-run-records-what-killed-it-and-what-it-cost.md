# ADR-0200: a killed run records what killed it and how many seconds it cost

- **Status:** proposed — owner acceptance pending at landing (a lane cannot accept its own ADR)
- **Date:** 2026-12-20
- **Deciders:** owner, manager
- **Related:** DX bottleneck #2 (`/private/tmp/tdt-plans/dx-bottlenecks-2026-12-20.md`), `docs/testing-visibility.md` §1b-ii, §2, §11; renumbered from 0199 to avoid collision with ADR-0199 (`verify-changed` lake cache)

## Context

The lake recorded a killed observed run only as `verdict = killed` and a guarded command's
killed receipt only as `stage = receipt` with `exit_code 124/137`. The killer itself already
existed on disk (`summary.json`'s `killer`, and the guard's JSON receipt row), and `show`
/`resume` printed it, but ingest dropped it. `run-health` flagged only unknown/untrustworthy
verdicts, a missing `finished_at`, and exit/failure disagreements, so killed runs were invisible
in the report and the seconds lost to kills could not be summed. A hard-killed observer that
ingested within one heartbeat window also read as `unknown` because the heartbeat was fresh even
though its process was dead.

## Decision

1. **Persist the kill on the `runs` row.** The lake gains `killer`, `killer_reason`,
   `killer_cap_s`, `killer_cap_mb`, `killer_peak_mb`, `killed_s` and `killed_count` (additive
   columns plus migrations). `killer` is `killer.py`'s vocabulary (`exit | cap | memory |
   signal:<n> | unreported`); a clean exit stores `killer = exit`, `killed_s` NULL and
   `killed_count = 0`, so a stale guard receipt can never turn a green run into a kill.
2. **One mapper for every ingestor.** `killer.py` owns both mappings: an observed run reads
   `summary.json`'s `killer` and `counts.killed` (with `elapsed_s` from the receipt or event span
   when the observer was hard-killed), and a guard receipt row reads exit 124 as `cap` with
   `timeout_s`, exit 137 as `memory` with `cap_mb`, anything else as `exit`. Kill records go
   into the lake through the production ingest paths (`lake_ingest`, `lake_vitest_ingest`,
   `lake_receipts`), never by a second writer.
3. **A hard-killed observer is dead, not merely quiet.** A fresh heartbeat counts as live only
   while the observer pid in the run events is alive, so a killed run is classified `killed`
   immediately and its kill reason is carried even when no `run.exit` event was written.
4. **`run-health` surfaces killed rows and seconds.** It flags a run when its verdict is
   `killed`, its killer is anything other than `exit`, or it is a receipt with exit 124/137;
   the row carries `killer`, the cap/peak, `killed_s` (coalesced from `finished_at - started_at`
   when an older row has no stored value), `killed_count`, and an `issues` entry naming the
   killer/cap (e.g. `killed: cap 900s`, `killed: memory 4000 MB cap`, `killed: signal:15
   (SIGTERM)`, `killed: unreported`).

## Consequences

### Positive

- Killed runs and seconds lost to kills are countable from the lake without reading run dirs;
  a killed run is never confused with a clean exit or dropped behind its receipt row.
- Cap and memory kills are distinguishable, with the measured cap, peak and elapsed time.

### Negative

- A guarded observed run can appear as both an observed kill row and its guard receipt kill row;
  the report shows both per-row costs and does not silently dedupe them.

### Neutral

- The `runs` columns are additive and an older lake gains them on its next writable connect.

## Alternatives considered

- **One JSON blob column:** rejected; the report and SQL readers need typed cap/seconds columns.
- **Infer the killer from the observed exit code alone:** rejected; a guard receipt is the only
  evidence that separates a timeout kill from a memory kill, so only the receipt refines a kill.
- **Leave kills out of `run-health`:** rejected; that is the invisible state this ADR removes.

## References

- `harness/bin/tdt_test_visibility/killer.py`
- `harness/tests/test_visibility_run_kill.py`
- `docs/testing-visibility.md` §1b-ii, §2, §11
