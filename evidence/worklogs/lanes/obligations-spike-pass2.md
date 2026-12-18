# obligations-spike-pass2 — close the 3 blockers: real-file freeze, applies_to audit, the missing study

**Base:** `lane/obligations-spike` @ `0c5dacf0d` (not in `origin/land/final5`; fetched first).
**Branch:** `lane/obligations-spike-pass2`, worktree `/tmp/wt-obl2`; proof worktree `/tmp/wt-obl2-proof`
(detached at `52db17eb8`). **Reckoning:** ~55 min; fix `52db17eb8`, census `a8e03bf75` + stamps
`390efcbad`, doc-census `3382883ce`, worklog/STATE; no merge, no push.

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start", "note": "base 0c5dacf0d; review 3 BLOCKERS + 6 followups read; backfilled by ci-green-after-land76-1: the lane stamped no clock for its start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/obligations-spike-pass2 /tmp/wt-obl2 lane/obligations-spike", "exit": 0, "why": "lane worktree at the brief's base"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_obligations_check.py -q (red first, after new tests)", "exit": 1, "why": "22 passed, 9 failed — real-file freeze, sha whitespace, shipped applies_to inputs"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_obligations_check.py -q (after fix)", "exit": 0, "why": "31 passed in 1.01 s"}
{"t": null, "stamp": "none", "cmd": "make obligations ARGS=\"--freeze --version 2\"", "exit": 0, "why": "shipped file v1 -> v2, sha256 d6f90456…a884bc"}
{"t": null, "stamp": "none", "cmd": "make obligations ARGS=--verify-witnesses", "exit": 0, "why": "8/8 witnesses ok, 0.62 s wall in scratch"}
{"t": null, "stamp": "none", "cmd": "make obligations (clean scratch 52db17eb8)", "exit": 0, "why": "accept 8/8, 30.41 s"}
{"t": null, "stamp": "none", "cmd": "make obligations ARGS=\"--base HEAD\" (2-line backend/tests/test_zz_scope_probe.py planted)", "exit": 2, "why": "5 measured, 4 pass, 1 VIOLATED: parameter-guards-hold (exit 1); runner exit 1, make exit 2, 24.30 s"}
{"t": null, "stamp": "none", "cmd": "make obligations (probe removed)", "exit": 0, "why": "accept 8/8 again, 42.92 s (loaded machine)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_obligations_check.py -q -k mutation", "exit": 0, "why": "3 passed, 28 deselected, 0.28 s"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=0c5dacf0d (final 3382883ce)", "exit": 0, "why": "static 7.9 s + tests 80.3 s; 75 passed, 1 skipped; 31 tests in obligations file"}
{"t": null, "stamp": "none", "cmd": "static_delta --base 0c5dacf0d + seam check + rederive (final)", "exit": 0, "why": "0 introduced/pre-existing; 0 seam; every pin matches; walls 0 of 4 stale"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "69/70, 1 red = suite receipt stale (lander's land-suite); walls green"}
```

## 1. Where I started, and why there

At `lane/obligations-spike` @ `0c5dacf0d`, reading the brief, `reviews/obligations-spike.json`,
`harness/obligations.toml`, `scripts/obligations_check.py` and the test file whole. The review named
three blockers: `_rewrite_version` matches the `#   [frozen]` header comment instead of the table;
`parameter-guards-hold.applies_to` misses `backend/tests` (its checker's own subject); the study is
absent. All three reproduced without extra recon: the real-file freeze exited 2, and the untracked
probe was accepted by `--base HEAD` in the review's command.

## 2. The recon that paid, and the recon that did not

- Grepping each checker's scan roots and import closure (`toolbelt_card` → `explain_targets` →
  `explain_provenance`/`explain_queue`/`makefile_census`, `check_doc_citations.SOURCES`/`_documents`,
  `vocab._PAGE_GLOBS`, `test_blind_inventory` data-edge targets) paid: it produced the audit table
  and the `SHIPPED_CHECKER_INPUTS` test. The `card` closure and `scripts/doc_path_ledger.json` were
  not in the brief's followup list.
- Reading `harness/harness.toml` data edges paid: `evidence/projection/census.json` is the one
  non-`.py` file named by a data edge, so `**/*.py` did not cover `blind-inventory-pinned`.
- Did not pay: grepping the old worklog/STATE for "591" and "probe diff 8" — those numbers were in
  the review brief, not committed; the worklog's split claim was `699/700` pre-split. Recorded the
  measured corrections here instead: split **590 + 139**, proof probe **2-line diff**.

## 3. Decisions, and what decided them

- **Line-anchor the table header** (`(?m)^\[frozen\][ \t]*$`) and end the section at the next line
  starting `[`, rather than stripping the header comment. Reversal: low; the header comment stays.
- **Preserve trailing whitespace on the sha/version lines** and keep it in canonical text so appending
  spaces moves the digest; a rewrite no longer normalises it. Reversal: low.
- **Widen every rule's `applies_to` where its checker reads** (audit in the study/report), re-freeze
  at version 2. Kept the broad-but-safe `harness/**`/`scripts/**` globs on `parameter-guards-hold`.
- **Make wrapper wording, not a gate change:** Makefile comment + `docs/harness/OBLIGATIONS.md` now
  say GNU make returns 2 for any failed recipe and the stderr `obligations: runner exit <N>` line
  carries the runner's code; the legend says "runner exit".
- **Study in the shared untracked records dir** (`/Users/dkat/Documents/cs/tea-pgstack/harness-local/
  agent-workflow/records/studies/obligations-spike-2026-12-17.md`) as the brief said.

## 4. Dead ends, with their price

- First real-file freeze test hardcoded `--version 2`; after the shipped file became v2 it refused
  as "not a bump". Fixed the test to read the current version and freeze to `current + 1` (dynamic
  refusals: no/equal/lower). Price ~2 min.
- A digest probe in a temp root without `scripts/sabotage_catalogue*.py` refused on witnesses, not
  the digest; used `--verify-witnesses` on the clean worktree as the control instead. Price ~1 min.
- `make obligations` twice on the scratch tree took 30.41 s and 42.92 s (blind-inventory 24–28 s
  dominates, load moves the rest). Not a dead end, but plan the proof around it.

## 5. What I could not find

- Any mechanical owner for checker inputs; the audit is hand-derived and pinned by
  `SHIPPED_CHECKER_INPUTS` in `scripts/tests/test_obligations_check.py`. A future rule can still miss
  an input the test does not name; adding a row there is the hand check.
- No existing `checker_digest` published by any checker; the sabotage row remains the owner link.

## 6. Where I waited

- `uv run` built the `.venv` in each fresh coworktree (~0.2 s install, 1–2 s first call).
- Proof runs: 30.41 s accept, 24.30 s scoped reject, 42.92 s restore; 0.62 s `--verify-witnesses`.

## 7. What I would delete, and what I would keep

- **Delete:** nothing beyond the already-removed `text.find("[frozen]")`; no committed file removed.
- **Keep:** `--verify-witnesses` on every run (8/8 ok, 0.62 s) and the real-file freeze test.

## 8. Three lines for the next lane

1. After any edit to `harness/obligations.toml`, run `make obligations ARGS="--freeze --version N"`
   with a strictly greater N, then `--verify-witnesses`; on the shipped file this now works.
2. `applies_to` is a hand audit of each checker's scan roots/config/import closure; if you add or
   change a checker, add its inputs to `SHIPPED_CHECKER_INPUTS` and refreeze.
3. Run `make obligations` on a clean scratch worktree (30–43 s) and `--base HEAD` on the planted
   `backend/tests/test_zz_scope_probe.py` (24 s) before claiming the rule set is sound.

## 9. Estimates

- Evidenced: 9 red tests → 31 green in 1.01 s; shipped freeze v1→v2 in 0.3 s; `--verify-witnesses`
  8/8 in 0.62 s; clean accept 30.41 s; scoped reject 24.30 s (runner exit 1, make exit 2);
  restore accept 42.92 s; mutants 0.28 s; final verify-changed 89.9 s; study 8.4 KB.
- Unevidenced: whether `lane/harness-router-no-card` lands before this lane (two rules become
  witness-less; drop/rebind + refreeze); cost of wiring obligations into verify-static.

## 10. Tools I did not use

- `make find` — `not_used`: names came from the brief and review.
- `make explain` — `not_used`: no gate contract change; the brief and review named the gates.
- `make cost` — `not_used`: timed once on the clean accept run.
- `make lanes` — `not_used`: single-lane worktree.
- `make verdict` — not_used: no lake run measures this sha; the review and owning tests answered for the tree.
- `make verify-fast` / `verify-full` / `land-suite` — `not_used`: a lane runs `verify-changed`; the
  suite receipt red is the lander's.
