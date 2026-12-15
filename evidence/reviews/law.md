# rev2-law — is the law true of `final4`?

**Subject:** `harness-local/agent-workflow/LAW-QUEUE.md` §38–74 (**37 rules**) + live
`docs/harness/STANDARD-CHANGELOG.md` (10 dated entries law-check also parses), at
`origin/land/final4` = **`e9517d8a1`**. Every command under a `perl alarm` cap, rc echoed, log
`wc -c`-ed. **Read-only.** Pass 1 (`law.md`, 8155 B) is only on `origin/lane/rev-law-2`, not
`final4`.

## The two counts

| count | value | how |
|---|---|---|
**backed by a test or a gate** | **6 of 37 = 16 %** — §42 §54 §57 §60 §63 §68 | a committed test reds on violation: `test_quick.py` · `test_ops.py` · `test_capacity_profile.py`(8) · `test_law_check.py`(18) · `test_evidence_lane_start.py` |
**names code not on `final4`** | **3** — §49 §71 §72 | `git ls-tree -r --name-only HEAD \| grep -E 'search\.py\|devx/\|worklog_lint'` → **0**; on `lane/rg-fallback` / `lane/devx-home` |
**inverse: code ON `final4` a rule calls unmerged** | **1** — §60 | `conftest.py:152`, `capacity_profile.py`, `reap.py`, `Makefile:936` |

Pass 1: **1 of 28** backed (3.6 %). **Verdicts:** 14 true · 7 stale · 3 unmerged-as-stated ·
9 PROSE-no-artefact · 4 terminal (§45 §53 §62 §65).

## The landings the brief named

| § | pass 1 | now | command |
|---|---|---|---|
42 | STALE, no target | **TRUE** — `Makefile:783`, `scripts/quick.py`; **24 s, rc 2, 17 910 B**, inside its own 21.9–23.9 s band and the 60 s promise. Title "~10 s" is the stale part. | `make quick` |
68 | — | **TRUE, this lane's first move**; wrote log + sidecar, `stamp: observed`, printed the three rungs | `make lane-start LANE=rev2-law` |
60 | UNMERGED @ land/protect | **STALE — it landed.** Profile clamp at `conftest.py:152`, `capacity_profile.py`, `scripts/reap.py`, `make reap`, 8 tests | `git grep pytest_xdist_auto_num_workers` |
71 | — | **still unmerged.** 4 files on `origin/lane/devx-home`, **0** at final4 | `git ls-tree -r --name-only origin/lane/devx-home \| grep devx/` |

## rule → verdict → the command

| § | verdict | evidence |
|---|---|---|
38 | true | every absence: `git show HEAD:…`, not a worktree read |
39 | true | `git help branch`: `-d` is ancestry-only |40 | PROSE · UNVERIFIABLE | needs the 95-branch census; the ratio has no artefact |
41 | true | `ops.py:168-171` runs `quick` before `selftest` for the dirty-tree refusal |
42 | **true** | above |
43 | PROSE | `REVIEW.md` carries the grid; no check reds a review missing a condition |
44 | PROSE | struck `events`/`verified` absent by design |
46 | true | `selftest.py:18-19,278` carries `[[registered]]`/`[[unlanded]]`; `test_selftest.py` |
47 | **STALE** | `selftest.py:469` still runs `["rg",…]`, no `shutil.which` |
48 | **STALE** | `reviews.read(null)` → `AttributeError` (measured) while §48 says `LANDED` |
49 | unmerged, honestly | `search.py` absent at HEAD, on `lane/rg-fallback` |
50 | PROSE | `test_seam_impact.py` still unguarded; nothing reds a survivor |
51 | PROSE | `engine-ab --expect identical` is an idiom; nothing aborts on `cache_hit True` |
52 | **STALE (2nd half)** | `facts.main` returns `check()` **before** `write()` ✔; `make reds` still **runs** both suites, `--from` opt-in ✘ |
54 | true · **backed** | `ops.py:299` composes `git merge-tree --write-tree`; `test_ops.py:152` bans `git merge` |
55 | PROSE | `check_sizes --changed` answers claim-first (help 35-41); no check |
56 | **STALE (b)** | same line as §47: `rg` resolved per call, not once |
57 | true · **backed** | `ops.py:491-503` returns `(Measure(status), verdict)`; `test_ops.py` |
58 | **TRUE now (was stale)** | `ops.py:168-176`: `reds`+`scorecard` now run **before** the writers |
59 | PROSE | the 300 s cap is habitual; no gate reds it |
60 | **STALE (under-claim)** | above |
61 | true | prose advice; `--only format --only ruff` |
63 | true · **backed** | `make law-check` + `test_law_check.py`(18) |
64 | PROSE | #6 fixed (`conftest.py:126-130`); #1 unchanged; no owners |
66 | true | the `alarm shift` idiom is what every receipt here used |
67 | **STALE** | `reviews.py` has **no** `if not rows` guard → empty ledger prints `0 problem(s)` |
68 | true · **backed** | ran it; `test_evidence_lane_start.py` |
69 | true (method) | landers run the generators; the law-check RED on it is false |
70 | true | every receipt here `command -v`s, echoes rc, `wc -c`s |
71 | **unmerged, in flight** | 4 files on `lane/devx-home`; `…/tools/` does not exist here |
72 | **unmerged** | `worklog_lint.py` absent at HEAD |
73 | **STALE** | `.worktreeinclude` still copies `agent-workflow` **whole**, `evidence/` included |
74 | PROSE | the lint it describes is §72's absent one |

## `law-check` on itself — a stale **number** is invisible
`law_check.py` checks four things, none numeric: a header exists (`read_status`), a `LANDED @ sha` is
an ancestor (`check_rule:441`), each path exists, each `make` target exists. `rule.number` reaches
one place — the **message text**. No `§NN` citation is resolved, so a rule whose number moved, or
that cites a merged one, is silent. §35 is the proof:

```
git show HEAD:docs/harness/STANDARD-CHANGELOG.md | sed -n '49p'
  35. **scripts/explain_targets.py is at 535/537 — 2 lines.**
git show HEAD:scripts/explain_targets.py | wc -l   → 336
```
**535 → 326 (pass 1) → 336**: a third value, 200 lines out, in the **live** changelog — and
law-check reports `9 dated` and audits **none**: a date excuses an entry.

Two blind spots. **The `UNMERGED` escape is one-directional** — it forgives an absent path, never
reds an under-claim, so §60 is green while false. **One RED is wrong**: `path_claims` does
`rstrip("/.")`, so `harness/report/report.{md,html}` becomes `harness/report/report` and §69 reds a
path the tree holds.

At `e9517d8a1` `make law-check` is **RED, rc 1: `46 rule(s) · 12 red(s)`** — 7 no-header (§68–§74),
5 absent-path (4 real, 1 false). The gate that enforces §63 fails on the base §63 certifies — and
§63 says `LANDED`.

**The one check that would raise coverage most:** make **`PROSE` uncertifiable** — require
`check: <make target | test id>` on every rule and red when that id is absent. Today a lane writes
the word and the gate is satisfied: 9 of 37 rules and 8 changelog entries pass by self-declaration,
which is why coverage is 6/37 rather than a number the gate prints.

## Five to delete or merge

1. **DELETE §52's second half** — "`reds` defaults to the newest junit" is unimplemented; keep "a
   `--check` never writes", the half that is true.
2. **MERGE §47 into §56** — both name `selftest.py:469`, both false. One rule, one fix.
3. **DELETE §66** — a correction to §59's text, already inlined there. A footnote, not a law.
4. **MERGE §69 §70 §73 into §63** — one class ("name the artefact, prove it at your head"), all
   three headerless and red. One rule with three falsifiers would bind.
5. **DELETE §64** — six defects, no owners, no reds rows; a review page, not a rule.

## GRID — bound · refusal · second reader · invoker · revert test · comment test

| group | bound | refusal | 2nd reader | invoker | revert test | comment test |
|---|---|---|---|---|---|---|
gate §46 §63 | ✔ | ✔ exit 2 dirty | ✔ 18 tests | ✔ `make law-check` | ✘ | ✘ |
cap §59 §66 §70 | ✔ 300 s | ✔ rc echoed | ✘ | ✘ | ✘ | ✔ once |
capacity §60 §62 | ✔ rungs | ✔ bad `max_njobs` refuses | ✔ 8 tests | ✔ hook, at creation | ✔ | ✔ |
lane-start §68 §72 | ✔ `## LOG` | ✔ idempotent | ✔ | ✔ `make lane-start` | ✘ | ✘ |
tracked home §71 §73 §74 | ✘ — `LAW-QUEUE.md` is itself gitignored | ✘ | ✘ | ✘ | ✘ | ✘ |
measurement §35 §67 | ✔ re-derive | ✘ empty → `0 problem(s)` | ✔ this lane | ✘ | ✘ | ✘ |
review §43 §44 §49 §50 §51 §54 §55 | ✔ | ✔ §48's null lesson | ✔ pass 1 vs 2 on §42/§60 | ✘ | ✘ | ✘ |

**Verdict:** `trustworthy with the stated gap`. The landings are measured (§42 §60 §68). The gap:
the law's gate is **red on the base** and the page it reads is **untracked** — no review of the law
can be committed: §71's rule one level up, refuting itself.
