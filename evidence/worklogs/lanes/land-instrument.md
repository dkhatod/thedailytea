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
the lint has a heading-anchored regex. Kept and fixed instead (see §PROOF 4): the writer must agree
with the reader, or the instrument lies in the direction of "green".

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
