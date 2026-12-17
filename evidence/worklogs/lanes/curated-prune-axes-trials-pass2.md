# curated-prune-axes-trials-pass2 — work log

**Wall clock:** 2026-12-17T01:58:22-05:00 → 02:02   **Commands:** ~30   **Guarded seconds:** unknown
**Tip at start:** 5fac4f9a7   **Tip at end:** 2d3ed3339 (census rederive) + the prose/worklog commits after it (`git log 5fac4f9a7..HEAD`)   **Files touched:** 6 tracked
(STATE, docs/composition-engine.md, docs/decisions.md, the parent worklog, this worklog, evidence/projection/census.json
— 0 python) + 3 untracked records copied into the shared data dir

## LOG

```jsonl
{"t": "2026-12-17T01:58:22-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T01:58:30-05:00", "stamp": "observed", "cmd": "cat harness-local/agent-workflow/reviews/curated-prune-axes-trials.json; git fetch origin -q; git log --oneline -3 lane/curated-prune-axes-trials", "exit": 0, "why": "read the 1 blocker + 2 followups; lane tip 5fac4f9a7, not in origin/land/final5 — base on the lane branch as the brief says"}
{"t": "2026-12-17T01:58:40-05:00", "stamp": "observed", "cmd": "ls /tmp/wt-cpa/harness-local/agent-workflow/records/studies/data/curated-prune-2026-12-16/; ls /tmp/cpa; ls /Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/data/curated-prune-2026-12-16/", "exit": 0, "why": "axes_trials.json + axes_trials.md are in the lane worktree data dir; probe_axes.py is in /tmp/cpa (not in the data dir); the shared data dir has neither. Brief premise corrected: probe source path"}
{"t": "2026-12-17T01:58:45-05:00", "stamp": "observed", "cmd": "cp -p /tmp/wt-cpa/.../axes_trials.{json,md} /Users/dkat/.../data/curated-prune-2026-12-16/ && cp -p /tmp/cpa/probe_axes.py ...", "exit": 0, "why": "the blocker: evidence now in the SHARED records dir; sha256 identical to the lane copies (json cf3fa80e…, md 46cb5166… before the limitation line)"}
{"t": "2026-12-17T01:58:50-05:00", "stamp": "observed", "cmd": "diff probe_axes.py .../probe_prune.py", "exit": 1, "why": "8 diff lines = the 2 documented lines (sys.path /tmp/wt-cpa/backend; PRUNE_OUT env); the patched probe is exactly the review's description"}
{"t": "2026-12-17T01:59:00-05:00", "stamp": "observed", "cmd": "python3 (edit axes_trials.md): add the Page-identity limitation bullet", "exit": 0, "why": "honest record: prose-only proof, rows 51 / 27 derived leaves measured at the time, compare stdout not kept, DBs dropped — not a re-count"}
{"t": "2026-12-17T01:59:10-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/curated-prune-axes-trials-pass2 /tmp/wt-cpa2 lane/curated-prune-axes-trials", "exit": 0, "why": "worktree inherits the shared harness-local incl. the 3 records just copied (hashes re-checked equal in /tmp/wt-cpa2)"}
{"t": "2026-12-17T01:59:20-05:00", "stamp": "observed", "cmd": "python3 -c (axes_trials.json by-axis + per-frame counts)", "exit": 0, "why": "verified the brief's numbers from the raw record: cover 10, score 36, lead 4; per frame issues 2..5 cover 1 + score 4, issue 1 lead 2 + cover 1 + score 2 (10 trials/issue, 50 total)"}
{"t": "2026-12-17T01:59:30-05:00", "stamp": "observed", "cmd": "grep -rn '4\\.8 s|findings identical|cover 1' docs/ STATE.md evidence/worklogs/lanes/curated-prune-axes-trials.md", "exit": 0, "why": "the 3 prose sites + 2 line-wrap partners; tip_stamps.json scenarios seconds 4.9 at bf1886219"}
{"t": "2026-12-17T02:00:00-05:00", "stamp": "observed", "cmd": "git commit docs(lane): pass2 prose precision …", "exit": 0, "why": "commit 0652a7e6c: composition-engine.md, decisions.md, STATE.md, prior worklog 4.8->4.9 s"}
{"t": "2026-12-17T02:00:10-05:00", "stamp": "observed", "cmd": "check_doc_citations; adr_index --check; harness_docs; vocab", "exit": 0, "why": "all green: citations ok (274 adr paths), 234/234 ADRs, 26 old paths deleted / 14 under cut, vocab 0 red"}
{"t": "2026-12-17T02:00:20-05:00", "stamp": "observed", "cmd": "check_sizes.py --changed 5fac4f9a7; static_delta.py --base 5fac4f9a7", "exit": 0, "why": "sizes green (vacuous: 0 python/svelte files changed); static_delta PASS, 0 introduced / 0 pre-existing"}
{"t": "2026-12-17T02:00:40-05:00", "stamp": "observed", "cmd": "uv run --offline python scripts/rederive.py", "exit": 0, "why": "census 95 unchanged, EXPECTED 169 unchanged, reachable unchanged; report+stamps skipped on the dirty tree (untracked worklog) — re-run after the final commit"}
{"t": "2026-12-17T01:58:22-05:00", "stamp": "observed", "cmd": "make lane-start LANE=curated-prune-axes-trials-pass2", "exit": 0, "why": "wrote this file + the sidecar under the shared harness-local scratch dir (stamp read at 01:59:30)"}
{"t": "2026-12-17T01:59:40-05:00", "stamp": "observed", "cmd": "uv run --offline pytest backend/tests/test_curated_walk_axis_repro.py backend/tests/test_curated_walk_reuse.py backend/tests/test_curated_walk_templates.py -q", "exit": 0, "why": "owning tests: 6 passed in 0.41 s (the worktree .venv imports /tmp/wt-cpa2/backend)"}
{"t": "2026-12-17T01:59:50-05:00", "stamp": "observed", "cmd": "scripts/verify_changed.py --plan --base 5fac4f9a7; make verify-changed BASE=5fac4f9a7", "exit": 0, "why": "plan: no python changed against the base, so no test is attributable; static stage green in 8.6 s (doc sweeps green, 0 python files selected)"}
{"t": "2026-12-17T02:00:00-05:00", "stamp": "observed", "cmd": "uv run --offline harness/bin/harness.py check --fail-on-seam --base 5fac4f9a7", "exit": 0, "why": "gated: doc change; no seam touches detected"}
{"t": "2026-12-17T02:00:41-05:00", "stamp": "observed", "cmd": "git commit docs(lane): worklog + state for pass2", "exit": 0, "why": "final tracked commit before the closing rederive"}
{"t": "2026-12-17T02:00:48-05:00", "stamp": "observed", "cmd": "uv run --offline python scripts/rederive.py (after the worklog commit)", "exit": 0, "why": "census UPDATED: tip-audit total 65->66, records 26->27 (this worklog is a tracked record); report+stamps skipped on the dirty tree (census.json modified) -> committed census 2d3ed3339"}
{"t": "2026-12-17T02:01:05-05:00", "stamp": "observed", "cmd": "uv run --offline python scripts/rederive.py (clean tree at 2d3ed3339)", "exit": 0, "why": "census 95 unchanged, EXPECTED 169 unchanged, reachable unchanged; report page unchanged (--check green); walls-refresh 0 of 4 to re-read; every pin matches this tree"}
{"t": "2026-12-17T02:01:20-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "the one red is the lander's stale suite receipt (evidence/suite_green.json), as the brief says; never land-suite"}
```

## 1. Where I started, and why there

The brief is a 1-blocker + 2-followup close-out on `lane/curated-prune-axes-trials` @ `5fac4f9a7`
(`origin/land/final5` does not contain it, so the lane branch was the base). First three commands:
read `docs/harness/HEAD.md`, read the review JSON, list the three data dirs (lane worktree, `/tmp/cpa`,
shared). The review's blocker reproduced exactly: the shared dir had neither `axes_trials.*` file.

**Brief premise corrected (one):** the brief says `probe_axes.py` is in the lane's data dir "or
wherever the lane wrote them". It is not in the data dir — it is `/tmp/cpa/probe_axes.py` (the review
says so too). Copied from there; its diff against the study's `probe_prune.py` is 8 lines (2 hunks):
`sys.path.insert(0, "/tmp/wt-cpa/backend")` and `OUT = Path(os.environ.get("PRUNE_OUT", "/tmp/cpa"))`,
exactly the two lines the review described.

## 2. The recon that paid, and the recon that did not

- **Paid:** reading the review JSON whole (not the brief's summary) — it named the 2-line probe
  diff and the three prose sites, so each fact was a one-command check rather than a search.
- **Paid:** `python3 -c` over `axes_trials.json` for the per-axis/per-frame trial counts before
  editing `docs/decisions.md`. The brief's parenthetical ("cover 1, score 4 per frame") is true for
  issues 2..5 only; issue 1 spends 2 on `lead` + 2 on `score` per frame, so the doc now says "cover
  1 and score up to 4 per frame; issue 1 also spends 2 on lead" with the per-axis totals.
- **Paid:** checking `scripts/tip_stamps.json` (`scenarios.seconds: 4.9`, `sha: bf1886219`) rather
  than trusting the prose — 4.9 s is the owner of the seconds.
- **Not paid:** none; no recon command was wasted. Total lane wall ~3 min of commands.

## 3. Decisions, and what decided them

- **The limitation goes into `axes_trials.md`, not a fabricated `page_identity` block.** The review
  offers both ("save the compare.py stdout … and/or add a page_identity block"). The stdout is not
  kept and the DBs are dropped, so a `page_identity` block would be prose re-encoded as JSON
  numbers — a re-count we cannot do. The honest artifact is one bullet naming the numbers as
  measured-at-the-time, the missing stdout, the dropped DBs and "not a re-count". Cost to reverse:
  zero (untracked text).
- **`probe_axes.py` copied verbatim, not made portable.** It names `/tmp/wt-cpa/backend`; the record
  is evidence of what ran, and editing the path would falsify the instrument. The md already says
  the probe is the study instrument plus those two lines.
- **`4.8 s` in commit `cfb3a133b`'s message is left alone.** The tracked prose (prior worklog LOG
  row + `STATE.md`) is fixed to 4.9 s and the row notes "tip_stamps.json is the owner of the
  seconds; commit cfb3a133b's message still says 4.8 s" — rewriting history on a branch another
  lane holds would be a lander's conflict for a typo in an old message.
- **No code, no red test.** The diff is prose only; there is no behaviour to make red first. The
  checks that bite are `rederive` (the census counts doc mentions), the doc gates, the seam gate
  and `tip-audit`.

## 4. Dead ends, with their price

- `check_sizes.py --changed 5fac4f9a7` printed "green (vacuous: nothing changed, so nothing was
  checked)" — correct: the diff has no python/svelte file. Not a failure, not a gap (0 files of
  budget matter here). One command, ~1 s.
- `rederive.py` on the tree before the worklog was committed: "report — skipped on a dirty tree",
  "stamps — skipped on a dirty tree". Signal: the untracked `curated-prune-axes-trials-pass2.md`.
  Re-run after the final commit (one wasted run, ~10 s).

## 5. What I could not find

- Where `compare.py`'s stdout went for the lane's paired issues 11..15: the shared
  `after/compare.txt` is the earlier study's run (editions 1..6, 77 rows), and `/tmp/cpa/after` +
  `/tmp/cpa/before` hold only the issue JSONs and the `dailytea_cpa_before`/`_after` copies are
  gone (`dailytea_cpa_1217` too). To stop looking, a tool would have to state that the DB name a
  probe names was dropped and the compare output was never persisted — i.e. `axes_trials.json`
  itself carrying the compare block at the time of the run.
- The `probe_axes.py` in the lane's data dir (see §1): it was never written there.

## 6. Where I waited

- Nothing over 30 s: doc gates ~1 s each, `rederive` ~10 s, `check_sizes`/`static_delta` ~1 s. The
  only wait is the `verify-changed` tests stage, reported in the report, not run here (see §10).

## 7. What I would delete, and what I would keep

- **Delete:** commit-message numbers duplicated into a worklog row and a `STATE.md` line (the
  `4.8 s`/`4.9 s` drift). One owner for a fact: `scripts/tip_stamps.json` — prose should cite the
  sha, not restate the seconds.
- **Keep:** the review's "one-off / reversal / owner" shape — it made a blocker a 3-command close.

## 8. What I would tell the next lane, in three lines

- A lane's `harness-local/.../records/...` evidence is private to its worktree (coworktree copies
  `harness-local/agent-workflow/` from the main checkout): if you cite a study data file in an ADR,
  **write it into the main checkout's path first**, then the worktree copy inherits it.
- Before copying probe scripts into a data dir, `ls /tmp/cpa` — the patched probe lives there, not
  in the data dir the review points at.
- `rederive.py` silently skips `report`/`stamps` on a dirty tree: commit the worklog (even
  untracked new files count) and re-run it at the final commit.

## 9. Honest numbers

- Census moved once: tip-audit records 26 -> 27, total 65 -> 66 (`evidence/projection/census.json`, commit
  `2d3ed3339`) because the pass2 worklog is a new tracked record — **evidenced** (rederive output above).
- Blocker closed: 3 files (143 686 B) now in the shared records data dir — **evidenced** (ls +
  sha256 in the LOG).
- Tracked prose drift fixed: 3 findings + 2 wrap sites in 1 doc + 2 sites in the prior lane's
  worklog/STATE — **evidenced** (commit `0652a7e6c` diff, 7 insertions / 6 deletions).
- Time spent: ~3 min wall — **evidenced** (lane-start timestamp vs this commit).

## 10. Tools I did not use, and why

- `make find` — not_used (the review JSON named every file).
- `make explain` — not_used (no red gate to explain).
- `make cost` — not_run (no expensive command started here).
- `make lanes CLAIM=` — not_run (one lane, prose only; no shared code file).
- `make verdict` / `make reds` — not_run (no lake run at this unlanded sha; `rederive` + `tip-audit`
  are the tip checks for a record-only lane).
- `make verify-changed BASE=5fac4f9a7` — ran, **8.6 s, exit 0**: `verify_changed.py --plan` said
  "no test is attributable to these files — no python changed against the base — the static stage
  is the whole answer", so the flow closure was never selected (the parent lane's 255-file gate did
  not apply to a prose-only diff). The owning tests were run directly (6 passed, 0.41 s).
- `make land-suite` — not_run (lander's gate; the brief forbids it).
