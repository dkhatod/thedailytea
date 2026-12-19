# lane/scrub-home-paths — the 6 pre-existing home-path findings in `harness.py scrub`

**Wall clock:** 2026-12-17T00:21:50-05:00 → 2026-12-17T00:40:00-05:00 (~18 min)   **Commands:** 26   **Guarded seconds:** 349 (`verify-changed`, ~300 s of it capacity wait) + 354 (`verify-docs`)
**Tip at start:** `90565a148` (`origin/land/final5`)   **Tip at end:** the commit that adds this file   **Files touched:** 7 (`f0da5bcfe`)
**Worktree:** `/tmp/wt-shp` (fresh `git coworktree add -b lane/scrub-home-paths /tmp/wt-shp origin/land/final5`).

## 1. Where I started, and why there

The brief named base `90565a148` and the six findings verbatim; both matched on the first probe.
`uv run harness/bin/harness.py scrub` at the tip printed exactly the six lines the brief listed
(5 worklogs, 1 test literal), exit 1 — and nothing else in `make verify-docs BASE=origin/main`
was red except `test_product_facts` (96 → 99, the `product-facts-red` lane's; `git diff --stat
90565a148 -- harness/` is empty, so the red is byte-identical at base). The brief's premise held,
with one amendment: `lane/docs-followups-sweep-pass2` exists locally but is unlanded, so its
worklog is not in this tree and scrub shows nothing for it to fix.

## 2. The recon that paid, and the recon that did not

- Read `harness/bin/scrub.py` whole (the owner) before editing: the pattern is
  `/(Users|home)/[A-Za-z0-9_.-]+/`; exemptions are the literal `/USER/` in the line, the
  `/home/post/` web route, and a match inside a URL path. So `~/...` and `$HOME/...` never match
  and nothing had to be weakened. **That read decided all six edits.**
- `arm_trace.first_move_detail` / `mentions` on the old and the new literal printed the same
  tuple `('field', False, 'read ~/.../blind-22.md')` and `[]` — proof the test literal is a
  placeholder, not an input the assertion reads.
- `git diff --stat 90565a148 -- harness/` → 0 lines: the `test_product_facts` red is pre-existing,
  not caused by this diff. (Cost: one command; saved a wrong claim.)

## 3. Decisions, and what decided them

- **Reword each finding to `~/…` (or `$HOME/…`), never an ignore.** The scrub owner already
  accepts it; every sentence keeps its meaning. Reversibility: trivial.
- **`scripts/tests/test_arm_trace.py:75`:** the old literal named a personal home directory;
  it is now `~/.../blind-22.md`. The value is only tested for "is a record, is not a
  discovery"; the shape (`read` a `.md` path with an ellipsis) is kept. Reversibility: one string.
- **Root `STATE.md` left alone.** It is the lander's on this tree (`git log -- STATE.md` is all
  `land-qN` commits; the land-q62 merge message says so), and the doc scan reads it. My lane state
  is this header.
- **`verify-changed` base `90565a148`** (my start sha, per HEAD.md), not `origin/main`;
  `static_delta --base 1084f1eaa` (HEAD.md's rule) because `origin/main` reds on the gitignored
  `harness-local/**`.

## 4. Dead ends, with their price

- `timeout 300 …` — `timeout: command not found` on this machine (HEAD.md warns). Cost: one
  command; the tool's own timeout replaced it.
- `make check_sizes ARGS=--changed` → "No rule to make target": the target is
  `check-sizes-changed BASE=<sha>`. Cost: one command.
- `uv run python scripts/rederive.py --check` → "unexpected argument(s)": the script has no
  `--check`; the bare run is the check (it prints `unchanged` and writes nothing). Cost: one
  command, exit 0, no harm.

## 5. What I could not find

No finding. The lane had one question — "will rewording a worklog move the census or the concept
ledger?" — and `scripts/rederive.py` answered on the spot: census unchanged (95), EXPECTED 171,
reachable `{'live': 303, …}`, report page unchanged, 0 of 4 walls to re-read. A tool that printed
that answer *before* the edit would have saved one run (≈2 s), not a real cost.

## 6. Where I waited

- `make verify-changed BASE=90565a148`: 348.6 s wall of which **~300 s was capacity wait** —
  `capacity: waiting (cpu 4/4 held by uv run python harness/bin/observe run ve=2, …)` from another
  lane; the actual work (static 14.0 s + 27 tests 4 s) was 18 s.
- `make verify-docs BASE=origin/main`: 353.8 s, of which 9.4 s was the slowest test.

## 7. What I would delete, and what I would keep

- **Delete:** the habit of writing a personal absolute path into a worklog row when `~/…` reads
  the same — six findings, six lanes, and the scrub gate has now paid for itself twice.
- **Keep:** the `/USER/` and URL-path exemptions in `scrub.py` — they are why `~/` is the honest
  answer instead of an allowlist entry.

## 8. What I would tell the next lane, in three lines

1. Read `harness/bin/scrub.py` first: `~/…` and `$HOME/…` pass, `/home/USER/…` passes only because
   the line carries `/USER/`; never edit the pattern.
2. This repo has no `timeout` binary and `make check-sizes-changed BASE=<sha>` is the sizes verb —
   `check_sizes ARGS=--changed` is not a target.
3. `verify-changed` can sit 300 s behind another lane's `observe run`; the wait is printed as
   `capacity: waiting`, not a failure.

## 9. Honest numbers

- Scrub findings closed: **6 → 0** — *evidenced* (`uv run harness/bin/harness.py scrub`, exit 0,
  `scrub clean` at `f0da5bcfe` and at the final commit).
- Test file owned by the change: **27 passed in 0.13 s** — *evidenced*
  (`pytest scripts/tests/test_arm_trace.py -q`); `verify-changed`: 1 of 823 files selected, 27
  passed, 0 failed, 348.6 s — *evidenced* (run `20261217T053451-e994bf804d`).
- Doc tests: **27 passed in 8.53 s** (`test_projection_census.py` + `test_check_doc_headings.py`)
  — *evidenced*.
- `verify-docs BASE=origin/main`: **exit 2**, only `test_product_facts.py` 96 vs 99 (out of
  scope, pre-existing: `git diff --stat 90565a148 -- harness/` empty); seam gate, scrub, doc
  citations 269 ADR / 0 harness paths, ADR index 231, harness-docs, vocab 63/0 all green —
  *evidenced*.
- Estimated 3 s saved by `rederive.py` answering the census question — *unevidenced*, not counted.

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named every line; `harness.py scrub` printed them again.
- `make explain` — not_used: the scrub gate's `scrub.py` docstring and code were the whole rule.
- `make cost` — not_used: `verify-changed` printed the cap and peak (199 MB) for its own run.
- `make verdict` — not_used: the only red left is `test_product_facts`, which the brief assigns to
  another lane and which `git diff --stat 90565a148 -- harness/` proves is at base.
- `make lanes` — not_used: the worklogs I reworded are landed history, not files another lane is
  editing; the one exception the brief named (`docs-followups-sweep-pass2`) is unlanded.

## LOG

```jsonl
{"t": "2026-12-17T00:21:50-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T00:23:00-05:00", "stamp": "derived", "why": "read HEAD.md + brief; read harness/bin/scrub.py whole (pattern /(Users|home)/X/, exemptions /USER/, /home/post/, URL path)"}
{"t": "2026-12-17T00:25:00-05:00", "stamp": "derived", "cmd": "uv run harness/bin/harness.py scrub", "exit": 1, "why": "red-first: the 6 findings the brief listed, all in files untouched by the landing"}
{"t": "2026-12-17T00:28:00-05:00", "stamp": "derived", "why": "reworded 5 worklog lines to ~/ or $HOME/ and the test literal to ~/.../blind-22.md; first_move_detail/mentions identical old vs new"}
{"t": "2026-12-17T00:29:00-05:00", "stamp": "derived", "cmd": "uv run harness/bin/harness.py scrub", "exit": 0, "why": "scrub clean after the reword"}
{"t": "2026-12-17T00:29:30-05:00", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_arm_trace.py -q", "exit": 0, "why": "27 passed in 0.13 s"}
{"t": "2026-12-17T00:30:00-05:00", "stamp": "derived", "cmd": "git commit", "exit": 0, "why": "fix(scrub) f0da5bcfe: the 6 rewords"}
{"t": "2026-12-17T00:31:00-05:00", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census unchanged (95), EXPECTED 171, reachable live 303, report unchanged, 0 of 4 walls to re-read"}
{"t": "2026-12-17T00:32:00-05:00", "stamp": "derived", "cmd": "make verify-changed BASE=90565a148", "exit": 0, "why": "1 of 823 files selected, 27 passed 0 failed, static 14.0 s + tests 331.7 s (about 300 s capacity wait)"}
{"t": "2026-12-17T00:34:00-05:00", "stamp": "derived", "cmd": "make check-sizes-changed BASE=90565a148", "exit": 0, "why": "1 changed file checked, 0 over budget, 0 over ceiling; test_arm_trace.py 265/700 unchanged"}
{"t": "2026-12-17T00:34:30-05:00", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 1084f1eaa", "exit": 0, "why": "PASS 0 introduced (ruff, format, pyrefly, sizes)"}
{"t": "2026-12-17T00:35:00-05:00", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_check_doc_headings.py -q", "exit": 0, "why": "27 passed in 8.53 s"}
{"t": "2026-12-17T00:36:00-05:00", "stamp": "derived", "cmd": "make verify-docs BASE=origin/main", "exit": 2, "why": "seam gate 6 checks green, scrub clean, citations 269 ADR / 0 harness paths, ADR index 231, harness-docs, vocab 63/0; harness/tests 1091 passed 1 skipped 1 failed: test_product_facts 96 vs 99 (other lane, pre-existing)"}
```
