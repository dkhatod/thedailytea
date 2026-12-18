# p7-night-dispatch — work log

**Wall clock:** 2026-12-16 ~17:30-18:10 UTC   **Commands:** ~35   **Guarded seconds:** unknown
**Tip at start:** 7d95332c6   **Tip at end:** lane/p7-night-dispatch   **Files touched:** 7
**Claim:** `.github/workflows/bombadil-night-dispatch.yml`, `docs/bombadil-trial-design.md`, `scripts/tests/test_bombadil_trial.py`, explain census rows

## LOG

Representative rows; stamps observed where a clock was read, null otherwise.

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/p7-night-dispatch /tmp/wt-p7 origin/land/final5", "exit": 0, "why": "lane worktree at 7d95332c6"}
{"t": null, "stamp": "none", "cmd": "cat scripts/tests/test_bombadil_trial.py docs/bombadil-trial-design.md", "exit": 0, "why": "verify night-count mechanism"}
{"t": null, "stamp": "none", "cmd": "gh run list --workflow nightly.yml --limit 15 --json databaseId,event,headBranch,createdAt,conclusion", "exit": 0, "why": "night 1 run 49819398551, workflow_dispatch on land/final5"}
{"t": null, "stamp": "none", "cmd": "gh run view 49819398551 --json jobs --jq '[.jobs[]|select(.name==\"bombadil-sources\")|{name,conclusion}]'", "exit": 0, "why": "bombadil-sources success 14:25:48-14:29:13Z, 7 other jobs failed"}
{"t": null, "stamp": "none", "cmd": "gh api repos/dkhatod/thedailytea/actions/runs/49819398551/artifacts --jq '.artifacts[]|.name'", "exit": 0, "why": "bombadil-sources-49819398551-1 artifact recorded 2026-12-16T14:29:11Z"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_bombadil_trial.py -q", "exit": 1, "why": "red: dispatcher file/doc absent; 3 failed, 5 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_bombadil_trial.py scripts/tests/test_explain.py scripts/tests/test_explain_setup_steps.py scripts/tests/test_explain_targets.py scripts/tests/test_script_cli_imports.py harness/tests/test_workflow_contexts_are_valid.py harness/tests/test_nightly_jobs.py -q", "exit": 0, "why": "green 59 passed after workflow + explain census rows"}
{"t": null, "stamp": "none", "cmd": "uvx zizmor@1.30.1 .github/workflows", "exit": 0, "why": "No findings; new workflow lint-clean"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census explain map bytes 18291 -> 18285; EXPECTED 168, reachable unchanged"}
```

## 1. Verified mechanism (brief premise corrected)

- `scripts/tests/test_bombadil_trial.py` reads `docs/bombadil-trial-design.md` only:
  `**Approval (`Approved:`):**` and `**Delete after:**`; asserts their difference is 10 days and
  fails when `date.today() > delete_after` (2026-12-27 onward). **No run record and no night
  ledger is read** — the guard is a fixed-date expiry, not a run counter. The trial doc's
  "a night counts if at least one run completed" was unenforced prose.
- Night 1's record is GitHub's run history: run `49819398551` (`nightly`, `workflow_dispatch`,
  `land/final5`, 2026-12-16T14:25:43Z), job `bombadil-sources` success 14:25:48–14:29:13Z,
  artifact `bombadil-sources-49819398551-1` (128 462 307 B, uploaded 14:29:11Z). The run's
  overall conclusion is `failure` because seven unrelated jobs are red on land/final5.
- `.github/workflows/nightly.yml` on land/final5 has `schedule` + `workflow_dispatch` and the
  `bombadil-sources` job; `main`'s `nightly.yml` has only `e2e`. GitHub starts `schedule:` only
  from the default branch (`main`), docs cited in report; hence land/final5's schedule never fires.

## 2. Design and what was rejected

Chosen: one tiny scheduled workflow for `main` (staged on this branch as
`.github/workflows/bombadil-night-dispatch.yml`), cron `37 8 * * *` + `workflow_dispatch`,
`permissions: {}` top-level and `actions: write` on its one job, one step running
`gh workflow run nightly.yml --repo "$REPO" --ref land/final5`, date-bounded to 2026-12-17..25
UTC (nights 2–10) and guarded in the test against the doc's Approval/Delete-after dates.
Rejected: `workflow_run` (needs a second main-only workflow plus a triggering workflow on
main); adding the job to main's nightly (runs main's old tree, no spec); `bombadil_only`
dispatch input gating nine jobs (touches nine `if:` lines and the deletion list for ~9× cheaper
nights — noted for the owner, not smallest); owner/manager cron (fallback; manual command
documented in the trial doc).

## 3. Where the time went, what was not proved

- The budget ratchet: `scripts/explain_shape_steps.py` (79/79) and `explain_gates.py` (935/935)
  cannot grow, and every `.github/workflows/*.yml` `run:` step must classify. Broadened the
  existing `gh` CLI SETUP rule's regex/reason in place (same line count) and recorded the
  blocking step in `scripts/explain_setup_prerequisites.py` (now 51 lines, no budget).
- Not proved: the scheduled dispatch itself has never run on main (owner must copy the file);
  `gh workflow run` with GITHUB_TOKEN actions:write is documented GitHub behaviour (events and
  token docs) but this lane did not push to main to observe it.

## 4. Checks at the final tree (052175464 + this log)

- `make verify-changed BASE=7d95332c6`: green, 471 passed, 0 failed (static 6.9 s + tests 158.9 s; 27 files selected).
- `make tip-audit ARGS=--require-tip`: 65/65 checks, 0 red, 0 of 4 walls STALE.
- `uv run pytest` owning set (bombadil trial, explain x4, workflow contexts, nightly jobs): 59 passed.
- `make walls-refresh`: parity re-read green 76 passed in 9.14 s (scripts/explain_gates.py moved its input).
- `make verify-docs BASE=7d95332c6`: clean until pre-existing `harness scrub` findings (4 home paths in four base files, identical on 7d95332c6); its remaining stages run separately and are green: check_doc_citations, adr_index --check, harness_docs, vocab.
- `make quick BASE=7d95332c6`: static/sizes green; shape reds `page-currency` (docs/art-direction.md stale at base) and `ledger` (1) reproduce on a base worktree at 7d95332c6.
- `make check BASE=`: target absent on this tree (MAP.md records it as planned); `make verify-changed BASE=<sha>` is the verb.

## 5. Three lines for the next lane

- The delete-date guard is date-based; do not add a night ledger that can extend the deadline.
- Any new workflow step on land/final5 needs (a) a STEP_RULES classification and (b) an
  `ALLOWED_BLOCKING` row if it is SETUP and blocking; both census tests read all workflow files.
- `make check BASE=` does not exist on this tree; the verb is `make verify-changed BASE=<sha>`.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
