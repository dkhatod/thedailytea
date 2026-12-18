# docs-scrub-pre-existing-2 — work log

**Wall clock:** 2026-12-17T22:50:40-05:00 → (closed)   **Commands:** 14   **Guarded seconds:** unknown
**Tip at start:** 9c079cb3b   **Tip at end:** a9344ba0a   **Files touched:** 10

## LOG

```jsonl
{"t": "2026-12-17T22:50:40-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py scrub", "exit": 1, "why": "floor 9c079cb3b had 3 findings, not the brief's 2: curated-prune-axes-trials-pass2.md:13,14 home paths plus the synthetic email in harness/report/test-taxonomy-queue.json:11954 (lane 1 allowlist pending, not on floor)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_scrub_url_path.py -q", "exit": 1, "why": "red first: unix:// and file:// near-miss tests failed because URL_PREFIX exempted any scheme://"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py scrub", "exit": 0, "why": "after redacting the two worklogs, narrowing URL_PREFIX to require a host, and carrying lane 1's reviewed synthetic-email allowlist hunk (b6d1e287b): scrub clean"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_scrub.py harness/tests/test_scrub_reserved.py harness/tests/test_scrub_url_path.py -q", "exit": 0, "why": "16 passed (owning scrub tests, including the new URL/worklog tests)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_defect_classes.py -q", "exit": 0, "why": "9 passed; personal-home-path-in-worklog row + guard nodeid green"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=origin/land/final5", "exit": 0, "why": "0 over budget, 0 over ceiling; scrub.py stays 120/120"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base origin/land/final5", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "printf probe + git add; uv run harness/bin/harness.py scrub; git rm probe", "exit": 1, "why": "mutation proof: a tracked worklog with a literal home path still exits 1 with 1 finding"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests -q", "exit": 0, "why": "39 passed (worklog lint tests)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=origin/land/final5", "exit": 1, "why": "first run: ruff format wanted URL_PREFIX split onto 3 lines (would exceed 120 budget); shortened the regex in place, then exit 0 PASS"}
{"t": null, "stamp": "none", "cmd": "git commit", "exit": 0, "why": "a9344ba0a fix(scrub): redact floor worklog home paths, require a URL host, record the worklog home-path class"}
```

## 1. Where I started, and why there

Read the brief, the lane 1 review followups and scrub.py/emails.py/tests. Floor 9c079cb3b
had **three** scrub findings, not two: the two curated-prune worklog home paths, and the
synthetic bad-email fixture address in `harness/report/test-taxonomy-queue.json:11954`.
The review said lane 1's allowlist clears that address, but lane 1 is still pending on its
own branch and not in the floor; so this lane carried its reviewed allowlist hunk.

## 2. The recon that paid, and the recon that did not

`git show b6d1e287b` showed the synthetic-email allowlist is three small reviewed files
(`emails.py`, one `scrub.py` branch, `test_scrub_reserved.py`) and that lane 1's base had no
drift in those files vs this floor, so applying it was clean and conflicts neither lane.
`git show f0da5bcfe` confirmed the accepted ~/ redaction form. Rechecking the floor with
scrub itself caught the brief's 2-vs-3 premise error immediately.

## 3. Decisions, and what decided them

- Redact the two worklog rows to ~/ (line 13) and ~/... (line 14), matching f0da5bcfe.
- Redact `ci-owner-tests-red.md:39` to `unix://$HOME/...` and narrow `URL_PREFIX` to require a
  host after `scheme://`; a hostless `unix://`/`file://` is a local path, not a URL.
- Keep `scrub.py` at 120 lines by shortening the regex, not by raising the budget or
  splitting a tiny module; ruff format passes on the one-line regex.
- Carry lane 1's narrow allowlist hunk (identical commit content) so this branch is
  self-contained and `harness.py scrub` is clean alone; flagged for the lander.
- Record `personal-home-path-in-worklog` in `scripts/defect_classes.json` (third recurrence;
  the registry exists and refuses a class without a row) with the worklog guard test.

## 4. Dead ends, with their price

- First regex edit pushed the line over ruff's 100-char limit; `verify-static-delta` failed
  on format (1 file), then `ruff format` would have added 2 lines over the 120 budget. Cost:
  two check runs (~10 s). Signal: static_delta named the file; shortened regex classes to
  `[w+.-]*` / `[w.-]+`, which formatter accepts.
- Tried skipping lane 1's allowlist mentally: scrub stayed at 1 finding, so the branch could
  not meet the brief's clean check; carrying the reviewed hunk was the reversible fix.

## 5. What I could not find

No existing worklog-path guard; had to add one. Also could not find a way to check the floor
without `cd` into the worktree (unimportant). A brief-check premise checker would have
caught the 2-vs-3 finding count from the review text before editing.

## 6. Where I waited

None over 30 s; tests, sizes, static and seam each ran in seconds.

## 7. What I would delete, and what I would keep

Delete the duplicate allowlist landing cost by having lane 1 land before opening this
follow-up; keep the worklog guard test and the `unix://`/`file://` near-miss tests.

## 8. What I would tell the next lane, in three lines

- Run `uv run harness/bin/harness.py scrub` on your base before trusting a review's finding count.
- A hostless `scheme://` path is a local path; the URL exemption needs a host.
- A new lane worklog naming `tip-audit` adds one census record; rederive after committing it.

## 9. Honest numbers

- Red-first proof: 2 failed before the regex narrow, 4 passed after (0.75 s vs 0.51 s) — evidenced.
- `harness.py scrub`: 3 findings at floor -> 0 (exit 0) after edits — evidenced.
- No seconds-saved claim; checks ran in seconds — unevidenced estimate not counted.

## 10. Tools I did not use, and why

- `make find` — not_used (brief named the files; read them directly)
- `make explain` — not_used (no gate red needed explaining)
- `make cost` — not_used (focused checks ran in seconds)
- `make verdict` — not_run (no claim/merge question)
- `make lanes` — not_used (single lane worktree)
- `make reds` — not_run (no unexplained red)
