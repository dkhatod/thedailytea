# docs-scrub-pre-existing-2 — work log

**Wall clock:** 2026-12-17T22:50:40-05:00 → 2026-12-17T23:12:00-05:00 (21 min)   **Commands:** 20   **Guarded seconds:** unknown
**Tip at start:** 9c079cb3b   **Tip at end:** ebf8f98fb (worklog commit follows)   **Files touched:** 15

## LOG

```jsonl
{"t": "2026-12-17T22:50:40-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py scrub", "exit": 1, "why": "floor 9c079cb3b had 3 findings, not the brief's 2: curated-prune-axes-trials-pass2.md:13,14 home paths plus the synthetic email in harness/report/test-taxonomy-queue.json:11954 (lane 1 allowlist pending, not on floor)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_scrub_url_path.py -q", "exit": 1, "why": "red first: unix:// and file:// near-miss tests failed because URL_PREFIX exempted any scheme://"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py scrub", "exit": 0, "why": "after redacting the two worklogs, narrowing URL_PREFIX to require a host, and carrying lane 1's reviewed synthetic-email allowlist hunk (b6d1e287b): scrub clean"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_scrub.py harness/tests/test_scrub_reserved.py harness/tests/test_scrub_url_path.py -q", "exit": 0, "why": "16 passed (owning scrub tests, including the new URL/worklog tests)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_defect_classes.py -q", "exit": 0, "why": "9 passed; personal-home-path-in-worklog row + guard nodeid green"}
{"t": null, "stamp": "none", "cmd": "printf probe + git add; uv run harness/bin/harness.py scrub; git rm probe", "exit": 1, "why": "mutation proof: a tracked worklog with a literal home path still exits 1 with 1 finding"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests -q", "exit": 0, "why": "39 passed (worklog lint tests)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_evidence_lane_start.py harness/devx/tests/test_worklog_lint.py -q", "exit": 0, "why": "56 passed (the worklog/evidence tests)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=origin/land/final5", "exit": 1, "why": "first run: ruff format wanted URL_PREFIX split onto 3 lines (would exceed 120 budget); shortened the regex in place, then PASS"}
{"t": null, "stamp": "none", "cmd": "git commit", "exit": 0, "why": "a9344ba0a fix(scrub): redact floor worklog home paths, require a URL host, record the worklog home-path class"}
{"t": null, "stamp": "none", "cmd": "git commit", "exit": 0, "why": "e2075f78d docs(lane): scrub sweep worklog — floor premise 3-vs-2, URL host narrow, defect class"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census tip-audit 151 -> 152 (records 101 -> 102), projection quotes re-quoted; size pin re-pinned because the new 55-line test file joins the >=50 name set; report/stamps skipped on dirty tree"}
{"t": null, "stamp": "none", "cmd": "git commit", "exit": 0, "why": "49394ed65 chore(census): re-quote tip-audit 151 -> 152 and re-pin written >=50 names after the lane worklog/test"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_primitive_duplication.py -q", "exit": 0, "why": "6 passed after replacing subprocess.run with proc_run in the new test; spawn counter stayed at pin 112 (was 114)"}
{"t": null, "stamp": "none", "cmd": "git commit", "exit": 0, "why": "6404eaa94 test(scrub): use the proc seam in the URL-path tests so the spawn counter stays at its pin"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean tree: report unchanged; walls-refresh re-read 2/4 stale: sabotage 60/60 guards bit (156.2 s), scenarios 49 cases (5.1 s); tip_stamps recorded at 6404eaa94"}
{"t": null, "stamp": "none", "cmd": "git commit", "exit": 0, "why": "06a316238 chore(walls): re-read sabotage 60/60 and scenarios 49 at 6404eaa94 after the scrub/allowlist inputs moved"}
{"t": null, "stamp": "none", "cmd": "git rm frontend/node_modules; edit .gitignore node_modules/ -> node_modules; uv run python scripts/rederive.py", "exit": 0, "why": "untracked the accidental symlink so census wall inputs no longer depend on a temp target; rederive unchanged, projection census test passes; commit ebf8f98fb"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at ebf8f98fb: every pin unchanged, 0 of 4 walls stale, report unchanged"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=\"--require-tip\"", "exit": 2, "why": "82/83 pass, 1 red: suite_green.json stale at this tree (land-suite prohibited in lane; receipt = lander's), 0 of 4 walls STALE"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "31 pre-existing red logs; this lane's new worklog is not among them (own green)"}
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
scrub itself caught the brief's 2-vs-3 premise error immediately. `make tip-audit` caught a
new `subprocess.run` spawn-counter red (114 vs 112) after the test was written; moving the
test to `proc_run` restored the pin.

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
- Untrack the accidental `frontend/node_modules` symlink and ignore `node_modules` (file or
  directory): the floor symlink pointed at a temp worktree, making census wall inputs depend
  on whether that target existed on the host. The re-read walls stayed 0/4 stale after.

## 4. Dead ends, with their price

- First regex edit pushed the line over ruff's 100-char limit; `verify-static-delta` failed
  on format (1 file), then `ruff format` would have added 2 lines over the 120 budget. Cost:
  two check runs (~10 s). Signal: static_delta named the file; shortened regex classes to
  `[\w+.-]*` / `[\w.-]+`, which formatter accepts.
- Tried skipping lane 1's allowlist mentally: scrub stayed at 1 finding, so the branch could
  not meet the brief's clean check; carrying the reviewed hunk was the reversible fix.
- First clean-tree rederive exceeded the 120 s tool wait in `walls-refresh`; I stopped the
  orphan, restored a mutated `scripts/impact_deletion.py` from HEAD, and ran it with a long
  bound (sabotage 156 s + scenarios 5 s). Signal: tip-audit named sabotage/scenarios STALE.
- Local rederive first added `frontend/node_modules/` (scenarios 128 -> 129) because the
  tracked symlink target existed; generated the stable census from the pre-symlink tree and
  then removed the symlink cause.

## 5. What I could not find

No existing worklog-path guard; had to add one. Also no way to check the floor without
`cd` into the worktree (unimportant). A brief-check premise checker would have caught the
2-vs-3 finding count from the review text before editing.

## 6. Where I waited

~160 s for the sabotage wall re-read inside `walls-refresh` (one command, clean tree); no
other wait over 30 s apart from the 120 s tool timeout recorded above.

## 7. What I would delete, and what I would keep

Delete the duplicate allowlist landing cost by having lane 1 land before opening this
follow-up; keep the worklog guard test, the `unix://`/`file://` near-miss tests, and the
untracked node_modules ignore fix.

## 8. What I would tell the next lane, in three lines

- Run `uv run harness/bin/harness.py scrub` on your base before trusting a review's finding count.
- A hostless `scheme://` path is a local path; the URL exemption needs a host.
- A new lane worklog naming `tip-audit` adds one census record; rederive after committing it.

## 9. Honest numbers

- Red-first proof: 2 failed before the regex narrow, 4 passed after (0.75 s vs 0.51 s) — evidenced.
- `harness.py scrub`: 3 findings at floor -> 0 (exit 0) after edits — evidenced.
- Sabotage wall re-read 156.2 s, scenarios 5.1 s, rederive total 202.5 s measured — evidenced by
  the rederive output; no seconds-saved claim is counted.

## 10. Tools I did not use, and why

- `make find` — not_used (brief named the files; read them directly)
- `make explain` — not_used (no gate red needed explaining)
- `make cost` — not_used (focused checks ran in seconds)
- `make verdict` — not_run (no claim/merge question)
- `make lanes` — not_used (single lane worktree)
- `make reds` — not_run (no unexplained red)
