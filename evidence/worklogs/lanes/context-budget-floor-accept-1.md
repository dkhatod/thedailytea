# context-budget-floor-accept-1 — work log

**Wall clock:** 2026-12-17T20:48:12-05:00 → (open)   **Commands:** 7   **Guarded seconds:** unknown
**Tip at start:** fa9b2c178   **Tip at end:** fa9b2c178   **Files touched:** 9

## LOG

```jsonl
{"t": "2026-12-17T20:48:12-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --check", "exit": 1, "why": "measure the base tip before touching the gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --json", "exit": 0, "why": "compare measured numbers with the brief and the stale evidence"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_context_budget.py -q --tb=short", "exit": 1, "why": "new baseline tests red before implementation"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --write-baseline", "exit": 0, "why": "record the accepted floor at this tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_context_budget.py scripts/tests/test_check_read_cut.py scripts/tests/test_agent_context_layers.py scripts/tests/test_context_map.py -q", "exit": 0, "why": "owning tests green after the gate change"}
```

## 1. Where I started, and why there

The brief asked for a recorded never-raise baseline for the 5 remaining `context_budget --check`
violations, on the read-cut baseline pattern. The brief's numbers (L3 23 of 92, T1 65,724 B,
T2 45,025 B, T3 46,896 B) were measured on the stale `evidence/context-budget.json`; on the base
tip `dc03238a2` the measured tree is L3 24 of 93, always-read 13,441 B, T1 74,547 B, T2 45,026 B,
T3 47,397 B. The identities are the same five; the numbers are higher because docs landed since
the snapshot. The baseline records the measured floor, not the stale snapshot, and `--write`
refreshes the evidence in the same lane.

## 2. The recon that paid, and the recon that did not

- `--check` printed 5 violations with today's numbers; `--json` plus a small projection showed
  the stale evidence files and the 580 tracked markdown files. That decided the baseline shape:
  a separate `evidence/context-budget-baseline.json` (one owner for accepted debt) so
  `--write`/scoreboard refresh never rewrites the accepted floor.
- Reading `scripts/context_budget.py` showed a structured fact list can be shared with the
  unchanged `violations()` prose, so the baseline compares identities and numbers without
  parsing prose.
- Recon that bought nothing: re-reading the whole `docs/harness/HEAD.md` (the relevant caps were
  already known); ~20 s.

## 3. Decisions, and what decided them

- Separate baseline file over embedding in `evidence/context-budget.json`: the floor is accepted
  policy, the scoreboard is a derived snapshot (`--check-evidence` compares it). Cost to reverse:
  one file move and one constant.
- `--check` treats an absent baseline as an empty floor (any violation is new, a clean tree is
  green) so existing fixture tests keep their meaning; a malformed baseline is exit 2. Cost to
  reverse: one branch in `load_baseline`.
- Settled rows are green (subset), and `--write-baseline` drops them and lowers numbers; unlike
  read-cut there is no stale-row red, per the brief. Cost to reverse: one finding branch.
- Each baseline row carries identity, measure, number, reason, owner, reversal; lowering preserves
  the metadata already in the data file. Cost to reverse: none (data).

## 4. Dead ends, with their price

- Believing the brief's exact numbers as the floor would have made `--check` red on day one
  (T1 is 8,823 B over the quoted number). Cost: one `--json` measurement (~1 s) before coding.
- Trying to avoid reading given `context-mode` truncated large outputs cost a few extra reads;
  the practical answer was to read files in ~3.5 KB slices.
- The first cut put the baseline logic in `scripts/context_budget.py` (819 lines, over the
  700-line budget); `verify-static-changed` caught it, so the ratchet now lives in
  `scripts/context_budget_floor.py` while the measuring module keeps the budgets and
  `violations()`. Cost: one scoped-static run (~10 s) and one split.

## 5. What I could not find

No setup that made `docs_dupes --check` green inside this lane: the 77th restatement is
`STATE.md:13` (`new restatement of verify_fast`), which belongs to the lander/next docs lane per
PREEXISTING-ISSUES row 12. A tool would need to print the owner-to-baseline delta in one line.

## 6. Where I waited

`uv` created the worktree venv and built the package once (~2 s); pytest (6–14 s) and the full
measure (~1 s) had no ≥30 s waits.

## 7. What I would delete, and what I would keep

- Delete: the stale-evidence confusion in the brief's quoted numbers — quote the measured tip, or
  say the snapshot is stale. It cost one measurement to correct.
- Keep: `violations()` as the single prose owner over the structured fact list; the baseline must
  never restate its own definition of over-budget.

## 8. What I would tell the next lane, in three lines

- Measure the tip before trusting the brief's numbers: `uv run python scripts/context_budget.py --json`.
- The floor in `evidence/context-budget-baseline.json` only lowers; `--write-baseline` refuses a
  new row or a raised number, and a trimmed/violation-fewer tree is green before you rewrite.
- Refresh the derived pair with `--write` for both `context_budget.py` and `context_map.py`
  after any tracked markdown edit; `--check-evidence` and `--check` then agree.

## 9. Honest numbers

- Saved: ~2 min of trial-and-error by measuring the tip before writing the baseline (evidence:
  `context_budget.py --json` output; unevidenced saving estimate).
- Lost: ~1 min reading truncated outputs before slicing them (unevidenced).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (searched with `grep` and direct reads).
- `make explain` — not_used (gate catalogue not needed for this script change).
- `make cost` — not_used (no cost table consulted).
- `make verdict` — not_used (report is the lane deliverable).
- `make lanes` — not_used (single lane, no claim filed).
- `make quick` — not_needed (owning pytest files chosen instead).
- `make verify-fast` — not_run (forbidden in a lane; own tests + scoped static).
- `make lane-start` — not_known at first (ran after the implementation commit to create this log).
