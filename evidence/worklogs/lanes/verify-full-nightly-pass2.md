# verify-full-nightly-pass2 — work log

**Wall clock:** 21:36 → 22:22 (~46 min)   **Commands:** ~45   **Guarded seconds:** unknown
**Tip at start:** `lane/verify-full-nightly` = `932756f54`   **Tip at end:** the worklog commit on `lane/verify-full-nightly-pass2`
**Files touched:** 1 test file (`harness/tests/test_nightly_jobs.py`), 1 doc page (§6 consumer row),
the derived `evidence/projection/census.json`, the worklog + STATE

## LOG

```jsonl
{"t": "2026-12-16T22:02:34-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~21:37", "stamp": "derived", "cmd": "git rev-parse lane/verify-full-nightly origin/land/final5 + git merge-base --is-ancestor 932756f54 origin/land/final5", "exit": 0, "why": "re-derived the brief's base rule: 932756f54 is NOT in origin/land/final5 8abaa7ce6, so the base stays lane/verify-full-nightly (no rebase onto final5)"}
{"t": "~21:38", "stamp": "derived", "cmd": "cat harness-local/agent-workflow/reviews/verify-full-nightly.json", "exit": 0, "why": "the blocker verbatim plus the six mutations the reviewer ran, so my proof re-runs the same ones"}
{"t": "~21:40", "stamp": "derived", "cmd": "git coworktree add -b lane/verify-full-nightly-pass2 /tmp/wt-vfn2 lane/verify-full-nightly", "exit": 0, "why": "worktree, share-on-write"}
{"t": "~21:42", "stamp": "derived", "cmd": "pytest harness/tests/test_nightly_jobs.py harness/tests/test_verification_workflow.py -q", "exit": 0, "why": "baseline green: 38 passed"}
{"t": "~21:45", "stamp": "derived", "cmd": "grep -n 'jobs:' .github/workflows/verify.yml .github/workflows/nightly.yml", "exit": 0, "why": "the cut: verify.yml has '# Seven jobs:' at line 3 and 'jobs:' at 72; nightly.yml has only line 51"}
{"t": "~21:52", "stamp": "derived", "cmd": "pytest harness/tests/test_nightly_jobs.py -q (positive control only, old extraction)", "exit": 1, "why": "RED: verify_head = '# The Daily Tea — CI gates (§13 testing-and-deployment.md).\\n#\\n# Seven ' — 70 chars, 3 lines"}
{"t": "~21:58", "stamp": "observed", "cmd": "git commit test(nightly): RED — the verify.yml header cut is a 3-line stub", "exit": 0, "why": "red in history before the fix (466114d9d)"}
{"t": "~22:00", "stamp": "observed", "cmd": "git commit fix(nightly-tests): cut the workflow header at the top-level `jobs:` key", "exit": 0, "why": "_workflow_header() + default header from the top-level key; 5 passed in the file, 39 in the pair"}
{"t": "~22:02", "stamp": "observed", "cmd": "python /tmp/mut_p2.py (7 mutations: M0–M5 incl. M3a/M3b)", "exit": 0, "why": "every expected RED/GREEN matched; M1 (old e2e sentence) RED, M3a ('jobs:' in a header comment) GREEN, M3b (both) RED"}
{"t": "~22:03", "stamp": "observed", "cmd": "python /tmp/mut_base.py", "exit": 0, "why": "the vacuity itself: BASE test file + old verify.yml sentence = GREEN 4 passed; fixed test + same tree = RED"}
{"t": "~22:04", "stamp": "observed", "cmd": "make verify-changed BASE=932756f54", "exit": 0, "why": "green: 1 of 821 test file(s) selected, 5 passed, static 7.8 s + tests 1.6 s = 11.0 s"}
{"t": "~22:05", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py --changed 932756f54", "exit": 0, "why": "1 changed file, 0 over budget, 0 over ceiling"}
{"t": "~22:05", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 932756f54", "exit": 0, "why": "PASS, 0/0/0 across ruff, format, pyrefly, sizes"}
{"t": "~22:06", "stamp": "observed", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "65/66: the one red is the suite receipt (the lander's, re-read at the final commit)"}
{"t": "~22:07", "stamp": "observed", "cmd": "uv run python scripts/verdict.py --base 932756f54", "exit": 2, "why": "UNKNOWN only on 'verify-fast: no run in the lake' — a lane may not start verify-fast; static+sizes+receipt green"}
{"t": "~22:11", "stamp": "observed", "cmd": "git commit docs(lane): worklog + STATE (15023e53a)", "exit": 0, "why": "worklog written, log-lint leaves it out of the 27 pre-existing red logs"}
{"t": "~22:13", "stamp": "observed", "cmd": "pytest scripts/tests/test_projection_census.py scripts/tests/test_check_sizes_write_tree.py -q", "exit": 1, "why": "neighbour check found a red I caused: census stale (tip-audit records 26 -> 27, total 68 -> 69)"}
{"t": "~22:14", "stamp": "observed", "cmd": "python /tmp/census_diff.py", "exit": 0, "why": "the diff is one file: this worklog names scripts/tip_audit.py and consumers() counts tracked evidence/ files — a new records consumer"}
{"t": "~22:15", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census written (95 in universe); report + stamps skipped on a dirty tree"}
{"t": "~22:17", "stamp": "observed", "cmd": "git commit chore(pins): re-derive the census (53ab3fcb6)", "exit": 0, "why": "census.json + docs/projection-layer-design.md §6 rows 68|26|4|12|26 -> 69|26|4|12|27 and the 277 -> 278 sum"}
{"t": "~22:18", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tree)", "exit": 0, "why": "every pin matches 53ab3fcb6: report page --check green, 0 of 4 walls to re-read"}
{"t": "~22:19", "stamp": "observed", "cmd": "pytest test_nightly_jobs + test_verification_workflow + test_projection_census + test_check_sizes_write_tree -q", "exit": 0, "why": "50 passed at 53ab3fcb6"}
{"t": "~22:20", "stamp": "observed", "cmd": "verify_changed --base 932756f54 / check_sizes --changed / static_delta --base 932756f54", "exit": 0, "why": "green · 1 of 821 test file(s), 5 passed, static 7.7 + tests 1.1 = 10.7 s · 1 file 0 over budget · PASS 0/0/0"}
{"t": "~22:21", "stamp": "observed", "cmd": "tip_audit --require-tip at 53ab3fcb6", "exit": 1, "why": "65/66, 0 of 4 walls stale: the only red is the suite receipt (the lander's)"}
{"t": "~22:22", "stamp": "observed", "cmd": "harness.py scrub + check_doc_citations + adr_index --check + harness_docs + vocab + seam gate --base 932756f54", "exit": 0, "why": "4 pre-existing home-path scrub findings (none mine); citations, 231 ADRs, 26 deleted paths, 730 claims 0 red, seam gate 'no seam touches detected'"}
```

## 1. Where I started, and why there

The brief, then the review JSON (which carries the blocker's exact mutation and the reviewer's own measured
70-char stub), then the test file, then the two workflow headers. The base rule was checked before the worktree:
`932756f54` is **not** an ancestor of `origin/land/final5` (`8abaa7ce6`), so pass-2 bases on
`lane/verify-full-nightly` as the brief's first branch says, not on final5. `223c44f80`
(`lane/ci-calls-floor-pass2` merged) *is* an ancestor of my base, so there was nothing left to merge.

**The brief's premise is exact — no correction needed.** `verify.yml` line 3 is `# Seven jobs:`; line 72 is the
top-level `jobs:`. `split("jobs:", 1)[0]` therefore returns 70 chars over 3 lines, and `nightly.yml` happens to
have no other `jobs:` substring (only line 51), which is why the nightly half of the same assertion *did* bite
and the verify half did not. My red run printed that stub back at me, character for character.

## 2. The recon that paid, and the recon that did not

Paid:
- `grep -n 'jobs:' .github/workflows/{verify,nightly}.yml` — one command shows the whole defect: 3 occurrences,
  one of them the comment that truncates.
- Reading the *assertion* rather than the file: the fix is not "strip the comments" but "cut at the key the YAML
  actually has", and that same helper fixes **three** call sites in the file (line 71's `contents: read`, and both
  header reads in the doc test), not just the one the blocker names. One of the three was a fourth latent vacuity.
- `grep -rn 'split("jobs:' --include=*.py .` — the class has exactly three instances, all in this file, so a
  single helper is the whole fix and no shared module is warranted.
- The mutation harness run in `/tmp` (copy 5 files, mutate, run pytest `--noconftest`): ~0.02 s per mutation, so
  the red-first proof is seven measured rows instead of one hand-typed claim, and it never dirties the worktree.

Bought nothing:
- `git worktree list` in full — 643 worktrees, 50 KB, returned as a stub. The `find / -name` for the review JSON
  was the cheap path; the brief's `reviews/verify-full-nightly.json` is really
  `harness-local/agent-workflow/reviews/verify-full-nightly.json` (untracked). **Worth a brief fix.**
- `make verdict` with no `--base`: it derives the merge base with `origin/main` (`db5085eb`, 1242 files) and
  escalates 458 modules that are not mine. `--base 932756f54` costs one flag and answers the real question.

## 3. Decisions, and what decided them

- **Cut on `^jobs:[ \t]*(?:#.*)?$`, not on `line == "jobs:"`.** A top-level `jobs:` with a trailing YAML comment
  is legal, and a line-scan would silently return the whole file (no key found). The regex plus `assert match`
  turns the "no key" case into a loud red — a stub that makes assertions vacuous is exactly the defect being
  fixed, so its return must be impossible, not unlikely. Reversal: one regex.
- **Fail loudly when the key is absent** rather than return the whole text. Returning the whole file would make
  every `not in` pass for the wrong reason; that is how the bug got in.
- **A positive control in the doc test** (`"name: verify" in verify_head`). The `not in` assertions cannot red
  against a stub, so the vacuity is invisible unless something asserts the cut went *past* the comment block.
  This is the assertion that reds at base and stays as the guard against the next cut regression.
- **All three call sites through one helper**, not just the blocked one: line 71's `contents: read` had the same
  shape (it would be satisfied by any `contents: read` in a 3-line stub, i.e. vacuously true today, false only
  if someone put it in the verification steps). One owner for the fact.
- **`VERIFY` path constant beside `NIGHTLY`.** The verify path was spelled inline twice; deleted the duplicate.
- **Left the parent lane's worklog and ADR-0034 alone.** The parent worklog's "absent from both workflow headers"
  line becomes true only after this commit; the review JSON records that it was not true before. Rewriting a
  finished lane's log would hide the finding, and followup 2 (ADR annotation) is explicitly out of scope.

## 4. Dead ends, with their price

- **`timeout` does not exist on this macOS** (`command -v timeout` → not found). The brief's own HEAD note said
  so; I hit it anyway on the first mutation run and dropped it (the run is 6 × 0.02 s). Cost: one command, ~5 s.
- **`harness/bin/static_delta.py`** — the brief says "static delta"; the file is `scripts/static_delta.py`
  (`make verify-static-delta BASE=…`). One failed command, ~2 s, then the Makefile told me.
- **`reviews/verify-full-nightly.json`** at the repo root — does not exist; `harness-local/agent-workflow/reviews/`
  is the path and it is gitignored. `find` found it in one shot.
- **`make lane-start LANE=lane/verify-full-nightly-pass2`** → exit 2: "a lane name is a filename under
  evidence/worklogs/lanes/ — lowercase letters, digits, dot, dash, underscore". The brief, HEAD.md and the
  worklog shape all say `lane/<name>`; the tool wants `<name>`. Two commands, ~3 s. **Worth a brief fix** — and
  I ran it *after* the work, so the recorded start time is the end of my recon, not the start (the doc says run
  it first, and I read that doc after the fix was committed; the LOG rows above carry the derived times instead
  of pretending the opening row is the whole story).

**The finding that cost the most to see, and was mine:** I ran the two *derived-pin* neighbours
(`test_projection_census.py`, `test_check_sizes_write_tree.py`) only because `verify-changed` selects by
test import graph and cannot see a census drift — the census is a whole-tree count, not an import edge.
It red on `test_the_committed_census_is_what_the_script_prints_now`: my own worklog names
`scripts/tip_audit.py`, `consumers()` counts tracked `evidence/` files as `records`, so tip-audit went
68 -> 69 (records 26 -> 27) and `docs/projection-layer-design.md` §6 quotes those five numbers.
`scripts/rederive.py` derived the census, I updated the two doc lines it pins (the row and the
84 + 82 + 68 + 43 = 277 sum), and the re-derive on the clean tree then said every pin matches
(`report` page `--check` green, 0 of 4 walls to re-read). **A lane's own worklog is a census input** —
that is the line worth putting in the next brief.

## 5. What I could not find

Nothing was missing. The one thing I could not make green without breaking a rule: `make verdict`'s
"verify-fast: no run in the lake measured content equal to eca113f2 for any changed file". Every lane in the
stack will hit this until someone runs the wide gate outside a lane — the same shape the parent lane recorded
(`make verdict` reads a suite the lane may not start). What would stop me looking: a verdict mode that accepts a
`verify-changed` receipt as evidence for a one-file, test-only diff, or a line that names it as expected.

## 6. Where I waited

- `uv sync --locked` in the fresh worktree: ~30 s wall for 758 MB (cached wheels), `evidenced` by the log
  timestamp. Everything after it was seconds; the longest command was `make verify-changed` at 11.0 s.

## 7. What I would delete, and what I would keep

**Delete:** any other `str.split("<a top-level YAML key>:", 1)[0]` header extraction written in a test without a
positive control. A `not in` assertion over a text slice you never proved is long enough is a test that can only
fail to fail. I would want the lint rule: every `not in <x>` over a workflow/doc slice is paired with an `in`
assertion that the slice reaches a line past the closing comment.

**Keep:** the mutation-harness-in-`/tmp` habit. Seven mutations, one exit code, no worktree dirt, 0.02 s each —
that is what turned "the test should red" into a table someone else can re-run.

## 8. What I would tell the next lane, in three lines

1. A `not in` assertion over a text slice is only as good as the proof the slice reaches the thing you think it
   does — assert the far end (here: `name: verify`), or the slice is a 3-line stub that passes forever.
2. `grep -c 'jobs:' <workflow>` before believing any header extraction: a comment that says `jobs:` is the trap,
   and the top-level key is the line that *starts* `jobs:` at column 0.
3. Do the mutation proof in `/tmp` with `--noconftest`: the whole 7-case matrix ran in under a second, and the
   reviewer's own mutation (M1) is the first row of it.

## 9. Honest numbers

- Red-first evidence, 9 rows (M0–M5 incl. M3a/M3b + 2 base rows): **one script, < 1 s total**, `evidenced`
  (the script output is in this log's §LOG).
- `make verify-changed BASE=932756f54`: **11.0 s** at `eca113f28`, **10.7 s** at `53ab3fcb6` (static 7.7 s
  + tests 1.1 s), 1 of 821 test files — vs
  `make verify-fast`, which a lane may not run: `evidenced` (the tool's own line).
- Saved: the whole `test_verification_workflow.py` + full-suite run, ~733 s at this tree (`evidenced` by the
  parent lane's receipt), because a 1-file test-only diff selects 1 test file and 5 tests.
- Lost: ~2 min to the `lane-start` name shape and the `reviews/` path (`evidenced`: 4 wasted commands).
- Not measured: whether a real GitHub runner ever sees a header drift — this is a docs assertion, and the
  nightly job running it is `verify.yml`'s backend cut; the local suite is the judge (`unevidenced` beyond that).
- Cost of the census red: **~4 min** (the neighbour run, the diff script, the rederive, the doc edit, the
  second rederive), `evidenced` by the LOG rows; the fix costs 2 lines of doc and 1 derived JSON.

## 10. Tools I did not use, and why

- `make find` — not_used (the brief named the files and the review JSON; nothing to discover).
- `make explain` — not_used (no red gate needed explaining this pass; the one red is the lander's receipt).
- `make cost` — not_used (the widest command was verify-changed at 11.0 s; `memguard` printed cap 4000 MB for the
  single test file's own line, which `verify-changed` printed itself).
- `make verdict` — wrong_shape (ran with no base: 1242 files, 458 unrelated modules escalated; with
  `--base 932756f54` it is the right shape and UNKNOWN on the lake row a lane may not fill).
- `make reds` — not_run (the only red is `tip-audit`'s suite receipt, named by the brief as the lander's).
- `make lanes` — not_used (a fresh worktree, one file, no shared-checkout writer: `git status` is the answer).
- `make verify-full` / `verify-fast` — not_run (forbidden in a lane; `verify-changed` is the lane verb).
- `make verify-docs` — wrong_shape as a make target (its `scrub` step is red on 4 pre-existing home-path
  findings in other lanes' files); ran its six pieces directly instead, all green except that scrub.
- `make land-suite` — not_run (the brief names the suite-receipt red as the lander's; 733 s for a receipt this
  diff cannot earn back).
- `make tests FILES=harness/tests/test_nightly_jobs.py` — not_used (`verify-changed` printed the same five
  tests' run in its own stage; `pytest` on the four files was the wider read).
