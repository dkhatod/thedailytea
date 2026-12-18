# eval-loop-followups-1 — work log

**Wall clock:** 2026-12-17T21:21:00-05:00 → 2026-12-17T21:35:00-05:00 (~14 min)
**Tip at start:** dc03238a2 (origin/land/final5)   **Files touched:** 9 + this log

## LOG

```jsonl
{"t": "2026-12-17T21:21:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T21:21:00-05:00", "stamp": "observed", "why": "read brief, review open-edition-eval-1.json, PERF.md, eval*.py, journeys.toml, census_classes.py"}
{"t": "2026-12-17T21:26:00-05:00", "stamp": "observed", "cmd": "uv run pytest -q scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent scripts/tests/test_eval_open_edition.py::test_open_edition_fixture_note_is_data_and_printed_on_row_and_ladder scripts/tests/test_eval_open_edition.py::test_committed_snapshot_carries_the_open_edition_pin_and_targets", "exit": 1, "why": "red-first: 3 failed before the render/fixture/re-record changes"}
{"t": "2026-12-17T21:29:00-05:00", "stamp": "observed", "cmd": "make eval ARGS=\"--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean --record\"", "exit": 0, "why": "re-record eval.json against the pin from a clean telemetry dir"}
{"t": "2026-12-17T21:30:00-05:00", "stamp": "observed", "cmd": "make check-perf", "exit": 0, "why": "gate green: 5 journeys, 1 byte pin, 8 family shares"}
{"t": "2026-12-17T21:31:00-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=dc03238a2", "exit": 0, "why": "5 changed python files, 20 static tests, 0 over budget"}
{"t": "2026-12-17T21:32:00-05:00", "stamp": "observed", "cmd": "make check-sizes", "exit": 0, "why": "2217 files, 0 over budget, 31 over ceiling (named debt)"}
{"t": "2026-12-17T21:32:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base dc03238a2", "exit": 0, "why": "static_delta PASS: 0 introduced in ruff/format/pyrefly/sizes"}
{"t": "2026-12-17T21:33:00-05:00", "stamp": "observed", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base dc03238a2", "exit": 0, "why": "no seam touches detected"}
{"t": "2026-12-17T21:33:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches; concepts consumer count moved 17 -> 18; report/stamps skipped on dirty tree"}
```

## 1. Where I started, and why there

The brief quoted the six measured followups from `reviews/open-edition-eval-1.json`. I read that
review whole, then `docs/harness/PERF.md`, `scripts/probes/eval.py`, `eval_sources.py`,
`eval_render.py`, `eval_readers.py`, `harness/perf/journeys.toml`, the committed
`harness/perf/eval.json`, and `evidence/projection/census_classes.py`. The worktree is
`/tmp/wt-elf1` on `lane/eval-loop-followups-1` from `origin/land/final5` @ `dc03238a2`.

## 2. The recon that paid, and the recon that did not

- **Paid:** checking the shared records data dir and `/tmp/oee1-eval-perf` before trusting the
  review's "two runs pooled" claim. The probe's own `samples.json` names `/tmp/oee1-telemetry`
  and `generated_at 21:09:41Z`; the 17b2b duckdb + web_spans have four request bursts
  (21:07:29 one open, 21:08:15 eleven, 21:08:44 eleven, 21:09:10 twenty-one). The last burst is
  the recorded probe run: one warm-up open (with plan), 10 measured warm opens (no plan), 10
  measured cold opens (with plan). Filtering to its 20 measured opens gives detail/web n=20 and
  plan_api n=10 — the same run as the 10 warm + 10 cold browser samples.
- **Did not pay:** trying to infer the pin mismatch from `check_perf.py` — the gate reads the
  top-level `journeys`/`bytes` maps, which were already correct; only the recorded rows'
  derived baseline columns and the ladder were stale. Reading `share_and_status` proved that in
  one pass.

## 3. Decisions, and what decided them

- **Followup 3:** rank the leaderboard per `unit` (ms section then bytes section, each starting
  at 1) and print ` % of parent` only when `parent` is non-empty. The snapshot's
  `share_pct = 100.0` for parentless journeys stays (tested by the share arithmetic test); the
  renderer just stops calling it "of parent".
- **Followup 4:** put the fixture in data (`journeys.toml` optional `fixture`), carry it into
  the snapshot row, and render it on the scorecard row and the ladder line. Open-edition (target
  1,000 ms) and ttfb (200 ms) name `7-page / 8-item edition`; plan bytes (45,000 B) names
  `7-page / 8-item edition (target is the 60-item frame)`. A 60-item run only edits data.
- **Followup 5:** re-recorded against a clean telemetry dir (`/tmp/oee1-eval-perf-clean`),
  holding the warm-build/grab/cold-first segments unchanged plus the 17b2b product_spans and
  web_spans filtered to the 20 measured opens (warm-up and earlier runs removed). Documented in
  PERF.md that `make eval` reads every segment in `--perf-dir`, so a pooled dir pools rows.
- **Followup 6:** final5 had already moved the table into
  `census_classes_views.py` / `census_classes_different.py` / `census_classes_perf.py`; I
  rewrote the `census_classes.py` docstring to describe that current split chain accurately.

## 4. Dead ends, with their price

- None material; the first `make verify-static-changed` surfaced one E501 in the scorecard line
  and one ruff-format diff in the new test (fixed, ~1 min). The generated worklog's "Tip at start"
  printed `bb59be57b` from the shared checkout rather than the worktree HEAD; noted, not used.

## 5. What I could not find

- No clean copy of the original browser stack; the raw probe samples and telemetry are the
  evidence. The span-row numbers necessarily move with the clean run (detail 13.1 ms n=20, web
  29.0 ms n=20, plan_api 22.5 ms n=10) while the pinned browser rows stay 120 ms / 13,301 B.

## 6. Where I waited

- No long waits: `make eval` reused `harness/perf/bench.json` (no 4-5 min bench); the largest
  command was `verify-static-changed` (~10 s).

## 7. What I would delete, and what I would keep

- **Keep:** the optional `fixture` field as data; the per-unit leaderboard grouping; the
  clean-run provenance sentence in PERF.md.
- **Delete if it existed:** any second copy of the fixture sentence in the renderer — the string
  lives only in `journeys.toml`.

## 8. What I would tell the next lane, in three lines

1. `eval.json`'s top-level maps can be right while its rows are one pin-generation behind:
   re-record with `make eval ARGS="--bench-json harness/perf/bench.json --perf-dir <clean> --record"`.
2. The probe writes telemetry into one dir across attempts; isolate the measured burst by the
   warm-up-to-warm gap before quoting span-row n.
3. Fixture caveats belong in `journeys.toml` `fixture` (data), not in the renderer.

## Estimates

- Time spent: ~14 min (evidenced by wall clock above).
- Followup 5 clean dir isolation: ~6 min (evidenced by the burst analysis + filtered counts).
- Followup 4 data+render: ~3 min (evidenced by red-first test run + green at 0.11 s).
- Remaining tip-audit/rederive: ~5 min (unevidenced at writing; see STATE).

## 10. Tools I did not use, and why

- `make find` — `wrong_shape`: the brief named the exact review, followups and files; no discovery query was needed
- `make explain` — `not_needed`: no red gate was unclear; the followup review stated each failure and reversal
- `make cost` — `not_needed`: every command was seconds or a reused bench snapshot, never a long suite
- `make verdict` — `not_needed`: red-first tests and `static_delta`/seam attributed the diff without the green-base question
- `make lanes` — `not_needed`: one lane, no shared-file claim contested in this checkout
