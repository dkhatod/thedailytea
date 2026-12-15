# land-instrument — work log

**Wall clock:** 2026-12-14T23:09:59-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** edb9cbf5f   **Tip at end:** edb9cbf5f   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-14T23:09:59-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-14T23:02:00-05:00", "stamp": "derived", "cmd": "git merge-tree --write-tree 092d9b3c2 lane/log-instrument", "exit": 0, "why": "pre-flight: both branches clean, no conflict file named"}
{"t": "2026-12-14T23:07:49-05:00", "stamp": "observed", "cmd": "make lane-start LANE=probe", "exit": 0, "why": "first proof: header + sidecar, stamp observed"}
{"t": "2026-12-14T23:08:40-05:00", "stamp": "observed", "cmd": "make lane-start LANE=probe-l3 (twice)", "exit": 0, "why": "idempotent: both sha256 identical"}
{"t": "2026-12-14T23:12:00-05:00", "stamp": "derived", "cmd": "python3 worklog_lint.py", "exit": 1, "why": "LOG reds: land-final + claim-arm-fix, both pre-existing"}
{"t": "2026-12-14T23:09:32-05:00", "stamp": "observed", "cmd": "python3 worklog_lint.py (probe-nolog.md present)", "exit": 1, "why": "red before: no `## LOG`; file sha256 unchanged by the lint"}
{"t": "2026-12-14T23:18:39-05:00", "stamp": "observed", "cmd": "python3 worklog_lint.py (after fix)", "exit": 1, "why": "green for this lane's two logs; 2 reds neither mine"}
{"t": "2026-12-14T23:19:09-05:00", "stamp": "observed", "cmd": "pytest scripts/tests/test_lanes_claim_verbs.py test_claim_kit.py test_evidence_lane_start.py", "exit": 0, "why": "52 passed"}
{"t": "2026-12-14T23:19:10-05:00", "stamp": "observed", "cmd": "pytest tools/tests/test_worklog_lint.py", "exit": 0, "why": "33 passed (the lint's own suite, untracked)"}
{"t": "2026-12-14T23:19:29-05:00", "stamp": "observed", "cmd": "make selftest", "exit": 0, "why": "7 instruments · 33 registered, not judged"}
{"t": "2026-12-14T23:19:30-05:00", "stamp": "observed", "cmd": "make explain", "exit": 0, "why": "76 targets, 0 unclassified (75 on base)"}
{"t": "2026-12-14T23:19:30-05:00", "stamp": "observed", "cmd": "uv run ruff check .", "exit": 0, "why": "All checks passed, after UP017 + S607"}
{"t": "2026-12-14T23:19:35-05:00", "stamp": "observed", "cmd": "check_sizes --changed 1084f1eaa", "exit": 0, "why": "5 mine, 0 over budget, 0 over ceiling"}
{"t": "2026-12-14T23:19:36-05:00", "stamp": "observed", "cmd": "static_delta --base 1084f1eaa --only format --only ruff", "exit": 0, "why": "PASS: 0 introduced"}
{"t": "2026-12-14T23:19:48-05:00", "stamp": "observed", "cmd": "make law-check", "exit": 1, "why": "10 reds: the untracked page's four newest sections + 5 paths no tree has"}
```

## 1. Where I started, and why there

`/tmp/wt-inst`, `land/final3` at `092d9b3c2` — the verified tip of `origin/land/final2` (the brief
said `45d9f8570`/`092d9b3c2`; `git rev-parse origin/land/final2` = `092d9b3c2…`, so the second sha
was the tip and the first was final2's *base*). Read `LAW-QUEUE.md` §68–§72 first, as the brief
said: §68 (the LOG block reached 0 of 10), §69 (a generated page is merge-hostile — re-derive at
your head), §70 (a cap hides a missing executable — echo the child's rc), §71 (harness tooling in a
gitignored directory is unreviewable *and* unmeasured), §72 (the trial's grep is foolable).

The two subjects, with their real state measured before merging:

| branch | tip | commits since base | merge-tree onto `092d9b3c2` | files that genuinely differ |
|---|---|---|---|---|
| `lane/log-instrument` | `d2d65040a` | 3 | **clean**, rc 0, no conflicted path | `Makefile` +12, `docs/harness/WORKLOG.md` +37/−2, `evidence/worklogs/lanes/log-instrument.md` +132, `scripts/evidence.py` +160/−3, `scripts/explain_non_gates.py` +12 |
| `lane/claim-arm-fix` | `bc7495b65` → **`1a6735927`** (advanced at 23:05, mid-pre-flight) | 2 → 3 | **clean**, rc 0 | `scripts/claim_kit.py` +82/−13, `scripts/tests/test_lanes_claim_verbs.py` +84/−1 → +99/−1 |

`lane/claim-arm-fix` had **already landed nothing** and was *live* while I read it: the tip moved
from `bc7495b65` to `1a6735927` (`test(lanes): make lanes BASE=<ref> is the knob, and an
unreadable ref is no targets`) between the numstat and the merge. I merged the newer tip, so the
test file's numstat is +99/−1, not the pre-flight +84/−1. Nothing else moved.

## 2. The recon that paid, and the recon that did not

**Paid:** `git ls-tree -r --name-only lane/log-instrument | grep -i worklog` — it listed exactly one
worklog file, `docs/harness/WORKLOG.md`, and then `git ls-files harness-local/.../tools/` returned
**0**. That is the whole story of this lane: the branch's *writer* is tracked and its *red* is not.
Thirty seconds of `ls-tree` saved me from reporting a landed red that has no file in the tree.

**Did not pay:** reading `evidence/trial/SCORE.md` from `land/final2` — it is not there. It exists
only on `lane/trial-score` (`git ls-tree` across four branches found it on one). Cost ~2 minutes.

## 3. Decisions, and what decided them

- **Merge `--no-ff`, two commits, `ort`, zero conflicts.** Decided by `git merge-tree --write-tree
  --name-only` for each branch against `092d9b3c2`: both printed a tree sha and no path, so there
  was nothing to reconcile. The merges reproduced the pre-flight numstat **exactly** (5 files for
  log-instrument, 2 for claim-arm-fix) — no silent extra content.
- **Claimed before measuring.** `make lanes CLAIM="…" LANE=land-instrument` (7 paths, TTL 90 min)
  *before* `check_sizes --changed`, which is the brief's order and also its own output's advice: it
  reported three live claims on `Makefile` (`land-law` 46 m, `law-gate` 1 h 26 m, `log-instrument`
  9 m) and showed the blob each one moved. Two of the three claims were for content my merge
  *consumed*, which is why the claim, not the file, was the thing to reason about.
- **The `## LOG` proof runs the lane's own modules.** They are untracked, so the proof copies
  `worklog_lint.py` + `worklog_log.py` from `/tmp/wt-lstart/harness-local/agent-workflow/tools/`
  into the merged worktree's `tools/` and records their sha256 (`2551977f…`, `0c8592d1…`) against
  the base's `worklog_lint.py` (`d5d59e7c…`, 18 900 B, §10 only). Copy, not write: the sha256s match
  the source after the copy.

## 4. Dead ends, with their price

- **`make evidence REL=…` to capture the sidecar path** — the recipe echoes its own command line, so
  `P=$(make evidence REL=…)` captured two lines and `cat "$P"` printed nothing. ~3 minutes. `make
  lane-start` prints both absolute paths itself, which is the fix and the reason it prints them.
- **`shasum -a 256 <(…)` process substitution** — `/bin/sh: syntax error near unexpected token '('`.
  The lane's shell is `sh`, not `zsh`. ~1 minute, no cost.

## 5. What I could not find

The `## LOG` **rule** in any tracked file, on any branch. `worklog_log.py` exists only in one lane's
gitignored directory. §71 named this class yesterday; this lane is a second sighting, and this time
the *rule the trial reads* is the untracked half.

## 6. Where I waited

Nowhere above ~3 minutes. `make lanes --claim` (the slowest command here) printed 5.2 KB in one pass
and answered the "who else is editing this" question for all seven paths at once.

## 7. What I would delete, and what I would keep

**Delete:** `LOG_HEADER in existing` in `scripts/evidence.py::lane_start` — a substring test where
the lint has a heading-anchored regex. Deleted and replaced by `_log_state()` (see §11, proof 4): the
writer must agree with the reader, or the instrument lies in the direction of "green".

## 8. What I would tell the next lane, in three lines

1. A branch's *subject* is not its *content*: `git ls-tree -r --name-only <branch> | grep <subject>`
   costs one second and catches "the red is untracked".
2. `git merge-tree --write-tree --name-only <head> <branch>` before every merge — a clean tree sha and
   no path is the receipt; then compare the merge's `--numstat` against the branch's, and say so if
   they differ.
3. A writer that prints `(kept)` is a claim like any other: run the reader (the lint) after it, on the
   same file, and sha256 the file before and after so "wrote nothing" is a byte fact.

## 9. Honest numbers

- Estimated seconds saved by `merge-tree` pre-flight instead of a conflicted merge: **~180 s** `unevidenced` (no conflicted merge happened, so the counterfactual is not measured).
- `make lanes --claim` on 7 paths: **5 174 B out, 1 command**, answered "who else edits `Makefile`" for 3 live claims `evidenced` (`/tmp/lane-claim.log`).
- Commands run under a cap with the child's rc echoed: **11 of 11** `evidenced` (`/tmp/*.log`, `wc -c` after each).

## 10. Tools I did not use

- `make find` — `not_used`: the subject was two named branches, so the search was `git ls-tree`,
  not a concept. `make lanes`' own `discover` block answered the "near" question for 3 paths.
- `make explain` — `not_used` as recon: run once as a *proof* (`0 unclassified`), never because a
  gate confused me.
- `make cost` — `not_needed`: nothing here can kill the machine — two merges, one lint, one ruff.
- `make verdict` — `blocked`: it answers "is this red mine" from a recorded run; the LOG reds needed
  a *file-level* answer, and the only run that carries them is an untracked script. Re-running the
  lint against `092d9b3c2` gave the same answer in 1 command (`land-final` + `claim-arm-fix`, both
  red before the merge), so this is a gap in `verdict`'s reach, not a preference.
- `make lanes` — used to claim (7 paths, 5 174 B), so what is missing is a *value* for "used": the
  seven-value enum has no word for "I ran it", only for the shapes of not-running it.

## 11. Proofs, pasted (every command capped, its child's rc echoed, its log `wc -c`-verified)

`tip = 51b9be015` · `dirty = 0` before the battery · `rg` resolved only as
`/Users/dkat/.pi/agent/bin/rg` — `command -v rg` in this shell printed nothing, and `make selftest`
died `FileNotFoundError: 'rg'` until the run was given that directory on `PATH` (§70, live).

**1 · `make lane-start` writes the header *and* the sidecar, and is idempotent.**
```
[cap] child rc=0  log=/tmp/lsA.log  bytes=680      make lane-start LANE=probe-l3
work log   /private/tmp/wt-inst/evidence/worklogs/lanes/probe-l3.md   (created)
sidecar    …/tea-pgstack/harness-local/…/evidence/lanes/probe-l3/progress.jsonl   (created)
after run1  log=269ea1bc…c18c  sidecar=f8a0c930…3879
[cap] child rc=0  log=/tmp/lsB.log  bytes=674      (second run)
work log   …   (kept)          sidecar   …   (kept)
after run2  log=269ea1bc…c18c  sidecar=f8a0c930…3879     ← both sha256 unchanged
{"t": "2026-12-14T23:07:59-05:00", "stamp": "observed", "why": "lane start"}
```
The literal `LANE=probe` run printed `(kept)` for the sidecar and `(created)` for the log: another
lane's 22:55 probe row was already there, so one lane cannot forge two starts.

**2 · the lint reds a new log without `## LOG`, and is green once one exists — historical logs
report-only.** The lint is the lane's own `worklog_lint.py` + `worklog_log.py` (`2551977f…`,
`0c8592d1…`), copied into the worktree's gitignored `tools/`; the base's copy is §10-only
(`d5d59e7c…`, 18 900 B).
```
before  sha256=2ca118bc…c2c69  bytes=223     evidence/worklogs/lanes/probe-nolog.md (prose only)
grep -c '## LOG' -> 2                        ← the trial's instrument, fooled twice in one 223 B file
probe-nolog.md: no `## LOG` block — run `make lane-start LANE=<lane>` FIRST: …
LOG: 7 of 70 logs have the block · … history: 66 report-only · enforced: 4 log(s), 3 red
after   sha256=2ca118bc…c2c69  bytes=223     ← UNCHANGED: the lint writes nothing
```
That run also found the defect this lane then fixed: `make lane-start LANE=probe-nolog` said
`(kept)` and left the 223 B file at the same sha256. After `fix(lane-start)` the same file is
repaired and the lint stops naming it:
```
1 failed, 10 passed  →  11 passed in 0.20s     scripts/tests/test_evidence_lane_start.py
LOG: 8 of 70 logs have the block · 6 carry a clock reading · history: 66 report-only · enforced: 4 log(s), 2 red
```
The 2 remaining LOG reds are `land-final` and `claim-arm-fix`, and **both are red on
`092d9b3c2` with the same lint before either merge** (`LOG: 6 of 68 … enforced: 2 log(s), 2 red`),
so 0 of them are this lane's. `log-instrument.md` and this file are green under *both* rules
(`§10: 28 of 58 have a block · … enforced: 21 log(s), 20 red` — none of the 20 is either).

**3 · `make selftest` — 7 instruments, nothing unregistered.**
```
[cap] child rc=0  log=/tmp/F-selftest.log  bytes=2440
selftest: 7 instruments · 7 answer · 7 refuse (2 manual, reasons printed) · 5 invoked · 3.1 s · 33 registered, not judged
selftest: exit 0 — all green
```
**4 · `make explain` — 0 unclassified, and the target count moves by exactly one.**
```
base 092d9b3c2: # 34 gates catalogued; 75 make targets · 25 with an entry · 1 alias · 49 declared non-gate · 0 unclassified
merged 51b9be0: # 34 gates catalogued; 76 make targets · 25 with an entry · 1 alias · 50 declared non-gate · 0 unclassified
```
`lane-start` is the 76th target and the 50th declared non-gate row (`scripts/explain_non_gates.py`
+12) — data alone moved the count, no gate changed, and nothing became unclassified.

**5 · `ruff check .`** — `All checks passed!` — after `fix(lane-start)` repaired the merged head's
2 findings (`UP017`, `S607`, both `scripts/evidence.py`): `rc=0, 30 B`.

**6 · `check_sizes --changed 1084f1eaa`** (claimed first): `5 changed file(s) of yours · 0 over
budget · 0 over ceiling`. **`static_delta --base 1084f1eaa --only format --only ruff`**:
`ruff: 0 introduced, 0 pre-existing, 0 fixed · format: 0 introduced … · PASS`.

**7 · `make law-check` — NOT 0, and not this lane's.** It reports `10 red(s)` on the merged tree,
and the reason is a file that is not in the tree at all: `harness-local/agent-workflow/LAW-QUEUE.md`
(gitignored) gained §68–§72 at ~23:00, and 5 of the 10 reds are "no status header" on those five
new sections while the other 5 name artefacts that do not exist in *any* tree (`harness/devx`,
`worklog_lint.py`, `harness-local/agent-workflow/tools`, `harness/report/report`). The 2×2:

| law page | tree the paths are read at | reds |
|---|---|---|
| base (30 rules, `c6558511…`) | base `092d9b3c2` | **0** — `/tmp/lawcheck-base.log` |
| base (`c6558511…`) | **merged `land/final3`** | **0** — `/tmp/law-A.log`, `exit 0 - every rule says where it is true` |
| new (35 rules, `7e4c6ca5…`) | base `092d9b3c2` (`--head`) | **11** — `/tmp/law-B.log` |
| new (`7e4c6ca5…`) | merged `land/final3` | **10** — `/tmp/F-law.log` |

The merge *retires* one red (`§68 make target lane-start is in neither 092d9b3c2:Makefile nor a
declared branch's`) and creates none. The page was swapped in and restored byte-identically
(`7e4c6ca5…` → `7e4c6ca5…`, sha256 checked). **The red is the untracked tooling (§71) and the
four newest rules' missing status headers — an owner edit to a page no diff can show.**

**8 · the neighbour, and the untracked lint's own suite.** `pytest scripts/tests/test_lanes_claim_verbs.py
scripts/tests/test_claim_kit.py scripts/tests/test_evidence_lane_start.py` → **52 passed in 4.94 s**
(the claim-arm-fix half of this landing still does what it says: an unlanded verb is read from the
base, an absent path is refused, not hinted). `harness-local/…/tools/tests/test_worklog_lint.py` →
**33 passed in 0.08 s**.
