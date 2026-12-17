# curated-prune-templates — work log

**Wall clock:** 2026-12-16T14:17:00-05:00 → (open)   **Commands:** 14   **Guarded seconds:** unknown
**Tip at start:** 8c4d8e04f   **Tip at end:** see `git log -1`   **Files touched:** 9

## LOG

```jsonl
{"t": "2026-12-16T14:17:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T14:25:00-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/curated-prune-templates /tmp/wt-cpt origin/land/final5; git commit -m 'wip(lane): curated-prune-templates recon + state'", "exit": 0, "why": "base"}
{"t": "2026-12-16T14:27:00-05:00", "stamp": "derived", "cmd": "DATABASE_URL=...dailytea_cpt_1216 perl -e 'alarm shift; exec @ARGV' 120 .venv/bin/python scripts/migrate.py", "exit": 0, "why": "scratch-db"}
{"t": "2026-12-16T14:29:00-05:00", "stamp": "observed", "cmd": "PRUNE_PID=467a9c76... PRUNE_OUT=/tmp/cpt-before .venv/bin/python /tmp/cpt-run/probe_prune.py 0..5", "exit": 0, "why": "probe-before"}
{"t": "2026-12-16T14:33:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_compose_settle.py::test_the_walk_spends_no_template_candidate_and_keeps_its_budget -q", "exit": 1, "why": "red-first"}
{"t": "2026-12-16T14:35:00-05:00", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_curated_compose_settle.py::test_the_walk_spends_no_template_candidate_and_keeps_its_budget -q", "exit": 0, "why": "green"}
{"t": "2026-12-16T14:41:00-05:00", "stamp": "observed", "cmd": "PRUNE_OUT=/tmp/cpt-after ... probe_prune.py 1..5 (changed code, DB _b)", "exit": 0, "why": "probe-after"}
{"t": "2026-12-16T14:43:00-05:00", "stamp": "observed", "cmd": "python /tmp/cpt-run/compare.py", "exit": 0, "why": "paper-proof"}
{"t": "2026-12-16T14:44:00-05:00", "stamp": "observed", "cmd": "probe_prune.py 7 base vs changed (DB _c/_d, paired)", "exit": 0, "why": "paired"}
{"t": "2026-12-16T14:46:00-05:00", "stamp": "observed", "cmd": ".venv/bin/python scripts/adr_index.py --write", "exit": 0, "why": "adr-index"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_walk_templates.py -q", "exit": 0, "why": "owning-test"}
{"t": "2026-12-16T14:47:00-05:00", "stamp": "derived", "cmd": ".venv/bin/python scripts/check_sizes.py --changed 8c4d8e04f", "exit": 0, "why": "sizes"}
{"t": "2026-12-16T14:47:00-05:00", "stamp": "derived", "cmd": ".venv/bin/python scripts/static_delta.py --base 8c4d8e04f", "exit": 0, "why": "static-delta"}
{"t": "2026-12-16T14:50:00-05:00", "stamp": "derived", "cmd": ".venv/bin/python scripts/rederive.py", "exit": 0, "why": "rederive"}
{"t": "2026-12-16T14:52:00-05:00", "stamp": "derived", "cmd": ".venv/bin/python scripts/tip_audit.py --require-tip", "exit": 0, "why": "tip-audit"}
{"t": "2026-12-16T15:01:00-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest backend/tests/test_curated_crown.py::test_a_crown_never_raises_the_cast_penalty_or_costs_a_passing_spread -q", "exit": 0, "why": "heavy-test-retry"}
{"t": "2026-12-16T15:02:47-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=8c4d8e04f (static green; make tests queued on capacity, stopped)", "exit": null, "why": "verify-changed"}
```

## 1. Where I started, and why there

Read the brief and the study, then `arrange.walked` / `search.templates` / `axes.trials` before
editing. The brief's premise held at my base `8c4d8e04f`: `curated/` and `curated_compose.py` are
identical to the study's `b88af8a04`. I re-ran the probe rather than trusting the study: fresh
scratch DB `dailytea_cpt_1216` migrated to `000000000042`, seeded from dev `dailytea` read-only,
pool 199 after issue 0.

## 2. The recon that paid, and the recon that did not

- Paid: reading `arrange.walked` end to end. `composed_calls` is incremented by `counted_compose`
  for every incumbent-walk compose, and `budget = int(composed_calls * 0.10)` feeds
  `axes.trials`; skipping templates naively therefore drops the bound 10 → 2 and starves the
  editorial axes by 8 trials.
- Paid: `docs/decisions.md` line 130, accepted 14 Dec 2026 — "a budget is an input, never a
  percentage of work performed ... making composition cheaper silently shrinks an unrelated
  search." That ruled the accounting fork: keep the denominator.
- Paid: `search.templates` loops `for desk, names in templates_for(plan).items()` and never
  repeats a name, so the old walk spent exactly `sum(len(names)) * len(steps)` composes on the
  family regardless of wins. Counting the offer is exact, not an approximation.
- Not paid: trying to start the lane with `make lane-start` — the make target runs `memguard.sh`
  (capacity queue) and queued past my cap while other lanes held the CPU; I wrote this log by hand.

## 3. Decisions, and what decided them

- **Skip the family, keep the accounting.** Measured: 0 wins / 400 composes, 400/400 incumbent
  paper, 17.8 s/iss = 45.1 % of compose; control without accounting (study) changed
  `layout.candidate_budget` 10 → 2. Decision: `arrange.walked` no longer calls
  `search.templates`, and adds `sum(len(names)) * len(steps)` to `composed_calls`; documented in
  ADR-0088 amendment 38 (proposed) and `docs/decisions.md` (Provisional). Reversal: one call and
  one line.
- **Keep `search.templates`** (test_curated_crown builds its incumbent directly with it);
  `templates_for` still serves the crown's cast desks; the composer's first-fit template and
  `page.template` reason are untouched.
- **Do not touch the scale-steps prune**, spans or other families (out of scope).

## 4. Dead ends, with their price

- The first `compare.py` run flagged 3 "other" diffs per edition (`binding`). Believed the paper
  had changed; the cause is `Candidate.identity()` hashing `EditorialPlan`, which carries the
  random `edition_id`, so `critic.score_binding` and `score.binding` differ. Classified as
  edition-id-derived and re-verified: normalized findings identical. ~2 commands, 2 min.

## 5. What I could not find

An equal-load before/after over all five issues: ambient load average was 11-13 and the after
run's per-compose cost was 20-30 % higher than the before run's (214 → 251 ms), so the raw p50
delta (-15.11 s) understates the family cost measured in the before run (17.8 s/iss). A paired
back-to-back issue 7 at the same load gave -26.82 s (51.77 → 24.95 s). A tool that could pin
per-compose CPU time (or run both trees interleaved) would have removed the need for the pair.

## 6. Where I waited

- Probe before: ~5 min (5 warm issues × ~40 s) run in the background.
- Probe after: ~2 min.
- Paired issue 7: ~90 s.
- `make lane-start` queued in `memguard.sh` and was killed at my 80 s cap.
- `make verify-changed BASE=8c4d8e04f`: static stage green in ~50 s (19 tests, ruff, format,
  pyrefly, lint-imports, sizes); its `make tests` stage (253 attributable test files for the
  curated flow import closure, `verify_changed.py --base 8c4d8e04f --plan`) queued on the
  capacity guard behind other lanes' `verify-fast`/`make tests` (`cpu 4/4 held`, position 6,
  151 s / 900 s observed) and was stopped before the suite could run.
- One heavy crown test (`test_a_crown_never_raises_the_cast_penalty_or_costs_a_passing_spread`)
  timed out at conftest's 300 s under load 12 in the four-file curated run, then passed alone
  in 60.7 s; the other 20 tests + 2 xfails in those four files passed in the same run.

## 7. What I would delete, and what I would keep

Delete: `search.templates` once `test_curated_crown` no longer calls it — the function is now kept
only by that test. Keep: `search.templates_for` (crowns) and the first-fit template in
`deskflow._composer` (departments still print templates).

## 8. What I would tell the next lane, in three lines

- Run the probe with `/tmp/wt-cpt/.venv/bin/python` and `PRUNE_OUT`; `probe_prune.py` hard-codes
  a backend path, so copy it per tree (`probe_prune_base.py` for the base).
- Clone the seeded DB after issue 0 (`createdb -T`) so before and after share the same pool and
  edition numbering; compare `edition_items`, normalized findings, and classify `binding` as
  edition-id-derived.
- Keep the template offer's composes in `composed_calls` or `layout.candidate_budget` changes.

## 9. Honest numbers

- Before-run template cost: 17.8 s/issue = 45.1 % of compose (evidenced: `/tmp/cpt-before`).
- 5-issue raw p50: 40.14 → 25.03 s, -15.11 s (evidenced: `compare.txt`).
- Paired issue 7: 51.77 → 24.95 s, -26.82 s (evidenced: `/tmp/cpt-pair-*`).
- Composes removed: 80/issue (156 → 76) on both (evidenced: issue JSONs).

## 10. Tools I did not use, and why

- `make find` — not_needed: I used `git grep` on the named flow modules.
- `make explain` — not_needed: the absent gate was named by the brief and `harness.toml`.
- `make cost` — not_needed: each probe issue was capped with `perl alarm` at 150 s.
- `make verdict` — not_run: merge gate belongs to the landing, not this lane.
- `make lanes` — not_used: no other lane was editing the curated flow files.
