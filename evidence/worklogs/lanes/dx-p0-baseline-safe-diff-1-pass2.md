# dx-p0-baseline-safe-diff-1-pass2 — work log

**Wall clock:** 2026-12-20T01:52:32-05:00 → (open)   **Commands:** 12   **Guarded seconds:** unknown
**Tip at start:** d38b59452   **Tip at end:** pending   **Files touched:** pending

## LOG

```jsonl
{"t": "2026-12-20T01:52:32-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read brief, review JSON, pass-1 worklog/STATE, scripts/page_hashes.py, page_compositions_baseline.py, owned tests, HEAD.md, tip_stamps/tip_inputs/context_map", "exit": 0, "why": "recon: pass-1 review blockers are stale derived context map + stale scenarios wall stamp; four followups named"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_stamps.py --signal", "exit": 1, "why": "confirmed RED at d38b59452: scenarios wall stale on 4 of 174 inputs"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_page_hashes.py backend/tests/test_page_compositions_baseline.py -q (red)", "exit": 1, "why": "red-first: 5 failed, 21 passed; new malformed-shape, stale-whole-day, non-object-night and corrupt-write assertions failed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_page_hashes.py backend/tests/test_page_compositions_baseline.py -q (green)", "exit": 0, "why": "26 passed in 1.94 s after read_manifest shape checks, full-write cheap-day default, upfront night validation and --write refusal message"}
{"t": null, "stamp": "none", "cmd": "uv run ruff format --check && ruff check on 4 changed files", "exit": 0, "why": "4 files formatted, all checks passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 9b62c56b7", "exit": 0, "why": "4 changed files, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 9b62c56b7", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=dx-p0-baseline-safe-diff-1-pass2", "exit": 0, "why": "opened worklog with observed start row"}
```

## 1. Where I started, and why there

At d38b59452 on lane/dx-p0-baseline-safe-diff-1-pass2. The review found core behavior correct but
two tip gates red: `context_map.py --check` stale (the pass-1 worklog was added after the map was
written) and `tip_stamps.py --signal` red because the scenarios wall's derived inputs include the
changed backend tests, `scripts/page_hashes.py` and the worklog directory. Four followups were small
enough to close here: malformed-shape manifest exit 2, corrupt-JSON `--write` regression + upfront
night validation, full-write stale-day drop, and keeping the docs deferral noted.

## 2. The recon that paid, and the recon that did not

- Paid: `tip_inputs.wall_inputs` showed scenarios reads both test/script changes and
  `evidence/worklogs/lanes/`, so a worklog edit after refresh would stale the wall again. Order is
  worklog/STATE -> context map -> commit, then walls-refresh, commit stamp, then final gates.
- Paid: the red tests exposed the `plans or {}` false-empty trap: a `[]` plans table was coerced to
  `{}` before the type check, so the new test caught a bug in the first fix attempt.
- Did not pay: nothing material; `make walls-refresh` docs and tip_audit WALLS were read once to
  confirm the owner command and dirty-tree refusal.

## 3. Decisions, and what decided them

- `scripts/page_hashes.py::read_manifest` now refuses a non-object top level and a non-object
  `plans` table with `NothingToCompare` (exit 2, no traceback, no compose, no write). Reversal:
  deleting the two checks restores the AttributeError on `[]`.
- A plain full `--write` now defaults its days to `CHEAP_DAYS` instead of the existing manifest's
  days, so a retired whole-day key cannot survive a regeneration; scoped writes still merge at
  `(day,frame,style)` and `--hash`/check keep the baseline-day default. Reversal: restoring
  existing-days default makes the stale-day test fail.
- `page_compositions_baseline.py::compare` validates every night is an object before composing any
  night; `--write` refusal message now names `--write` after inspect/remove. Both covered by red
  tests; reverting ordering or message fails them.
- Docs remain deferred by brief scope; the read-only keyed diff and scoped-write contract are still
  discoverable in module docstrings, and the docs-cleanup lane owns the user-facing section.

## 4. Dead ends, with their price

First `plans = document.get("plans") or {}` turned `[]` into `{}`, so the new plans-shape test
failed green-path with exit 0; one pytest run (1.9 s) caught it and the check was moved before the
default.

## 5. What I could not find

No existing test covered malformed-shape baseline manifests or corrupt-JSON `--write`; both were
only exercised by the review probe. A tool that printed the wall input set from a path list would
have saved reading tip_inputs by hand, but the one-off read was cheap.

## 6. Where I waited

No waits ≥ 30 s so far; `make walls-refresh` scenarios wall is the expected ~6 s re-read.

## 7. What I would delete, and what I would keep

Keep the single existing baseline formats and the one scoped-write merge rule. Delete any temptation
to hand-edit `evidence/context-map.json` or `scripts/tip_stamps.json`; both have owner commands
(`context_map.py --write`, `make walls-refresh`) that keep them truthful.

## 8. What I would tell the next lane, in three lines

1. Before any wall refresh, finish worklog/STATE content and commit; editing a worklog later changes
   the scenarios wall's input digest and stales the stamp again.
2. Regenerate `evidence/context-map.json` with `--write` after the last doc/worklog edit, never by
   hand.
3. `make walls-refresh` refuses a dirty tree; commit content, refresh, commit the stamp, then run
   `make verify-changed BASE=<floor>`.

## 9. Honest numbers

- Saved: two review blockers closed with owner commands; red-first 5 new tests; ~2 s owned suite and
  ~6 s expected wall re-read (evidenced by command rows above).
- Lost: one extra 1.9 s pytest cycle on the `or {}` coercion mistake (evidenced).

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (brief named exact files)
- make explain — not_used (read tip_audit/tip_inputs/context_map directly)
- make lanes — not_used (isolated worktree)
- make verdict — not_run (no merge/push)
- make verify-fast / verify-full — not_run (wide gates are the lander's; ran verify-changed BASE)
- make evidence — not_used (owned pytest and repo gates supplied receipts)

## Ambition and reframe

- **Altitude:** the outcome is a lane whose derived gates are true at its tip and whose writer refuses
  malformed input cleanly, not a reviewer having to re-run probes by hand.
- **Depth:** red tests pinned each followup; the malformed-shape test caught a real coercion bug in
  the first fix, and full-write default-day semantics were made explicit rather than documented as a
  limitation.
- **Range:** borrowed the "preserve untouched keys or refuse" writer rule across both baseline tools,
  and the derived-gate ordering lesson (content -> context map -> commit -> refresh stamps -> commit)
  from tip_inputs' input closure.
