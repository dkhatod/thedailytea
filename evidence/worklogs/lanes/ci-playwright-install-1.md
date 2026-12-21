# ci-playwright-install-1 — work log

**Wall clock:** 2026-12-20T18:29:48-05:00 → (open)   **Commands:** 7   **Guarded seconds:** unknown
**Tip at start:** 2b8bd7be0   **Tip at end:** (this commit)   **Files touched:** 4

## LOG

```jsonl
{"t": "2026-12-20T18:29:48-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git -C /private/tmp/wt-land79 coworktree add -b lane/ci-playwright-install-1 /private/tmp/wt-ciplaywright 2b8bd7be0", "exit": 0, "why": "worktree at land tip"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_verify_jobs_browser.py -q --timeout=60", "exit": 1, "why": "RED: land-suite has no Chromium step (1 failed, 1 passed)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_verify_jobs_browser.py harness/tests/test_verify_jobs.py harness/tests/test_verify_jobs_floor.py harness/tests/test_land_suite_timeout.py harness/tests/test_workflow_contexts_are_valid.py harness/tests/test_verification_workflow.py -q --timeout=120", "exit": 0, "why": "GREEN: 47 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 2b8bd7be0", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 2b8bd7be0", "exit": 0, "why": "no seam touches; gated doc change flagged for source-of-truth review"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 2b8bd7be0", "exit": 0, "why": "1 changed file, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=2b8bd7be0", "exit": 2, "why": "RED before lane-finish: only context-map stale after the new worklog; lint, tests, comments, citations, headings green"}
```

## 1. Where I started, and why there

`verify.yml` land-suite job runs `make land-suite` over `scripts/tests backend/tests harness/tests`; the sibling lane `receipt-scope-fix-1` widens `SUITE_PATHS` to include `scripts/edition_reel/tests`, whose page shots launch Playwright Chromium from `frontend/node_modules`. The backend job already installs the same browser before `make tests-fe`; land-suite installed only the frontend tree.

## 2. The recon that paid, and the recon that did not

- Paid: `harness/tests/test_verify_jobs_browser.py` already compares every job that launches Playwright against the e2e job's install command, so extending it was the natural guard.
- Paid: `scripts/edition_reel/page.mjs`, `shoot.mjs` and `crops.mjs` import `frontend/node_modules/playwright` and call `playwright.chromium.launch()`, confirming the same working directory and browser as the backend install.
- Did not pay: checking `harness-local/review/docs-world-class/SKILL-docs-writing.md` (absent in this worktree's carried `harness-local/review`). The doc edit stayed in the existing CI paragraph without changing its structure.

## 3. Decisions, and what decided them

- Step name `Install Chromium (edition_reel shots)` is distinct from the backend fallback name, so the existing guard's exact job list stays honest and the new test names land-suite's own reason.
- Step sits directly after `Install frontend tree (harness/tests vitest cases)` in `frontend/`, as in the backend job, and before `make land-suite`; the test asserts that order.
- No new action, runner, or cache policy: the step reuses the existing `npx playwright install --with-deps chromium` command on ubuntu-latest.
- Corrected the verify.yml header line that said land-suite has "no browser/Playwright" and updated the CI paragraph in `docs/testing-and-deployment.md` to keep the authoritative description true.

## 4. Dead ends, with their price

None; the change is one workflow step, one guard, and two factual text corrections.

## 5. What I could not find

No local `zizmor` evidence for the edited workflow; `test_verification_workflow.py` and `test_workflow_contexts_are_valid.py` passed, but the security job's workflow lint was not run here.

## 6. Where I waited

None; all focused runs completed in under two seconds after the one-time `uv run` environment sync.

## 7. What I would delete, and what I would keep

Keep the browser guard in `test_verify_jobs_browser.py`: it is the falsifier for both jobs. No dead code.

## 8. What I would tell the next lane, in three lines

The sibling receipt-scope lane adds edition_reel tests to the suite scope; this lane installs the browser that scope needs.
If a third job launches Playwright from `frontend/node_modules`, add its step and extend the same guard rather than a new test file.
The step must stay after `npm ci` in `frontend/` and before the suite step.

## 9. Honest numbers

- **Reframe:** the change is a CI provisioning gap for a job whose suite is about to own browser-launched edition_reel tests, not a product feature.
- **Ambition:** guard the whole class of jobs that launch Playwright from frontend/node_modules (backend fallback and land-suite edition_reel shots) against the e2e install command, and keep the authoritative docs true.
- **TDD:** RED `uv run pytest harness/tests/test_verify_jobs_browser.py -q --timeout=60` exit 1 (1 failed, 1 passed, missing step named); GREEN same 6-file focused selection exit 0 (47 passed); comments gate exit 0; seam check exit 0; sizes exit 0.
- **Perf:** no product change; CI adds one Ubuntu apt/Chromium download step before the existing suite (~unchanged test time, download already part of the backend/e2e jobs).
- **Cleanup:** none needed (no dead code, no temporary files committed).
- **One friction:** AGENT-SKILLS names harness-local/review/docs-world-class/SKILL-docs-writing.md for doc edits, but that file is absent from the carried worktree → doc edit followed the existing CI paragraph without the skill checklist → include the skill in .worktreeinclude or point to a tracked path.
- **Limits:** no full suite, no CI run, no push; zizmor workflow lint not run locally; `verify-static-changed` must be rerun after `make lane-finish` rederives context-map.

## 10. Tools I did not use, and why

- `make verify-fast` — not_run: brief forbids the full suite and names focused gates; the workflow tests plus `verify-static-changed` cover this change.
- `make verdict` — not_used: no lake run measured this edited workflow tree.
- `make lanes` — not_used: single lane in its own worktree off the land tip.
