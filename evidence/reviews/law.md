# rev-law-2 — is the law true of the tree at the head?

**Subject:** `LAW-QUEUE.md` §38–65 (28 rules) + `docs/harness/*` at `origin/land/reviews` =
**`6d503521b`** (`git log --oneline -1`). **Method:** each rule's own command, 300 s cap, no suite,
in a worktree of that sha; `rg` = `/Users/dkat/.pi/agent/bin/rg`. Review-only.

## Counts

| verdict | n | rules |
|---|---|---|
| **holds** — the tree does what the rule says | **12** | 38 39 41 46 47 48 52 54 57 59 61 65 |
| **stale** — the tree says otherwise | **10** | 42 43 45 49 53 58 60 62 63 64ᵖ |
| **UNVERIFIABLE** — needs an artefact not in this tree | **6** | 40 44 50 51 55 56 |

(§58 counts **stale**: premise holds (`reds` refuses dirt) but `ops` violates its instruction — the
§64.5 finding, unfixed. §64 is partial: 2 of 6 fixed, 1 open, 3 outside the cap. 12+10+6 = 28.)

**The brief's four named suspicions:** **2 confirmed** (§35's stale count, and branch-only code),
**2 refuted** (the properties list and the `merge-tree` citation are *correct at this head*).
**Enforcement:** 1 of 28 rules is mechanically enforced (`§48`-adjacent readers, by
`make reviews --check`); 2 more have a gate that names them; **25 are prose**.

## The four named suspicions, measured

| # | claim | verdict | the command |
|---|---|---|---|
| §35 | `explain_targets.py` has "2 lines left" | **STALE, third value** | `git show origin/land/reviews:scripts/explain_targets.py \| wc -l` → **326** (brief said 211) |
| — | HOWTO-report says "Five properties" and lists six | **REFUTED — fixed** | `git show origin/land/reviews:docs/harness/HOWTO-report.md \| grep -n propert` → line 7 **"Six properties"**, lines 10–19 list **six** |
| §54 | cites `merge-tree` in `scripts/ops.py` where it is not | **REFUTED — it is there** | `git show origin/land/reviews:scripts/ops.py \| grep -n merge-tree` → **299** `git("merge-tree","--write-tree","--name-only",tip,branch)`, 293–305 |
| §42/§49/§62 | code exists only on branches | **CONFIRMED, and worse than named** | `git ls-tree -r --name-only origin/land/reviews \| grep -E 'quick\.py\|capacity_profile\.py\|reap\.py\|harness/core/search\.py'` → **0 hits**; `git show origin/land/reviews:Makefile \| grep -E '^(quick\|search\|reap):'` → **0 hits** |

**Swept for the class** — every rule naming a file, target or number: `reap.py` ✗ ·
`capacity_profile.py` ✗ · `search.py` ✗ · `quick.py` ✗ · `make {quick,search,reap}` ✗ · `conftest`
xdist clamp ✗ (:27 is a per-test guard comment) · `TDT_PROFILE`/`laptop-shared-plus` ✗ ·
`check_sizes` headroom ✗ · `static_delta` ✓ · `scripts/{reviews,facts,life}.py` ✓.

## Rule → verdict → the command

| rule | verdict | evidence / command |
|---|---|---|
| 38 "not present" is a claim | **holds** | used here: `git show <sha>:…`, never a worktree read. |
| 39 `-d` = ancestry, not patch-id | **holds** | `git help branch`: `-d` is ancestry-only. No patch-id tool here. |
| 40 stale mass = four registries | **UNVERIFIABLE** | needs the 95-branch census; the files exist, the ratios do not. |
| 41 a refusal can hide a crash | **holds** | `ops.py:183` passes `--allow-dirty` deliberately. |
| 42 `make quick` ~10 s | **STALE** | no `quick.py`, no `quick:` target — a command no tree has. |
| 43 REVIEW.md "only on branches" | **STALE** | `docs/harness/REVIEW.md` **is at head**. Premise expired; content sound. |
| 44 cheap miners | **UNVERIFIABLE** | a method, not a mechanism. |
| 45 capacity target = waves | **STALE** | no `laptop-shared-plus`, no `TDT_PROFILE` in `capacity.py`. |
| 46 a gate validates its registry | **holds — fixed** | no `who` row in `selftest.toml`; `selftest.py:533` globs `*/*.py` **and** `*/*/*.py`. |
| 47 absent-tool defect | **holds** | `rg` is only a shim here — the named trap is live. |
| 48 shape crashes, syntax refuses | **holds, and bit me** | my 2-line reader of `reviews.jsonl` died on its `#` header — same class; `reviews.py` survives (32 rows). |
| 49 false zero was in the caller | **STALE** | `harness/core/search.py` **absent** — the resolver it cites does not exist. |
| 50 mutation > pruning | **UNVERIFIABLE** | needs the 10×3 miner run; the cap forbids. |
| 51 A/B compose proves no cache hit | **UNVERIFIABLE** | needs two composes (~150 s). |
| 52 a `--check` never writes | **holds — fixed** | `facts.py:317` → `if "--check" in args: return check()` **before** `write(rows)`. |
| 53 publish slack, not the budget | **STALE** | `check_sizes.py` prints budget and ceiling, never `headroom`/`slack`. |
| 54 ask what the merge would change | **holds — landed** | ops.py:299 `merge-tree --write-tree`; `test_ops.py:152` forbids composing `git merge`. **The only enforced rule here.** |
| 55 `--changed` measures your claim | **UNVERIFIABLE** | needs a claimed/unclaimed pair. |
| 56 ambient environment is a coin | **UNVERIFIABLE** | needs the 8-red census re-run (a suite). |
| 57 verdict line, not exit code | **holds — fixed** | ops.py:461–462 records the defect and the fix; exit 2 on dirt is no longer red. |
| 58 dirty-refusers first | **premise holds / instruction STALE** | `reds.py:406` refuses dirt ✓; ops' plan `selftest(183)→report(201)→scorecard(209)→life(217)→reds(227)` puts **three writers before the refuser** (§64.5, unfixed). |
| 59 no command over 300 s | **budget holds, cap does not** | Makefile:877, ops.py:35 state it; `alarm 300` is in no tracked gate. |
| 60 direct pytest bypasses the guard | **STALE** | no xdist clamp in `conftest.py`; no `make reap`. Diagnosis right, fix unlanded. |
| 61 pyrefly not reproducible | **holds** | `static_delta` exists (2 files); the rule is a *prohibition* — cheapest kind. |
| 62 the fleet's width is guarded | **STALE — the sharpest** | claims a `pytest_xdist_auto_num_workers` hook and `make reap`; **neither exists**. |
| 63 a rule carries its sha | **STALE — the queue breaks it** | `grep -c 'LANDED @\|UNMERGED @' LAW-QUEUE.md` → **0 in §38–65**. |
| 64 six defects, with owners | **partial — 2 of 6 closed** | 1 and 4 fixed (facts.py:317). **Open:** 5, 3 (`proc.py:110` catches only `TimeoutExpired`), 2 (`life_sources.py:100` no shape guard; `read_events:393` guards the same shape). **6 half:** `capacity.py:179` refuses by **traceback** — a crash per §48. |
| 65 instrument the harness *and* pi | **holds as applied** | `~/.zshenv`+`~/.zshrc` carry `NODE_OPTIONS=--max-old-space-size=8192` — a machine fact, not a tree fact. |

## The five rules to delete or merge

1. **§42 `make quick` — DELETE.** The artefact never landed (`0` hits for the file and the target).
   A rule whose command does not exist is a changelog paragraph that will be re-derived as fact.
2. **§62 — MERGE into §60.** §60 states the diagnosis *and* the fixes; §62 re-states them as
   accomplished and **neither mechanism exists** — an unlanded plan turned into a landed assertion,
   the failure §63 was written to stop.
3. **§45 — MERGE into `docs/harness/CAPACITY.md`.** A measured report with a ruling (`+2.8 ms`,
   `2.11×`), not a process rule; it names no command a reader can run. Keep the wave formula.
4. **§53 — DELETE.** It asks `check_sizes` to publish headroom; the instrument has no such column.
   Re-file as a *request* in the queue only when the artefact prints it, per §63.
5. **§65 — DELETE from the law, or keep as certificate only.** It is environment (NODE_OPTIONS,
   ≤4 lanes, session rotation): no command against HEAD can red on it, so under §63's own test it is
   not a rule about the tree. Its *lesson* ("a guard must instrument the thing that kills it") is
   one line in `TOOLBELT.md`; the rest is a machine setup page.

**The class:** the law is honest where a lane *paid* for it (§46 §48 §52 §54 §57 landed because
someone made them red) and fiction where a lane *planned* it (§42 §45 §49 §53 §60 §62) — and nothing
distinguishes the two, because **§63 has no enforcement and the queue carries no sha**. Worth
making: a `reviews --check`-class gate over `LAW-QUEUE.md` that reds on a rule naming a path or
target absent from `git ls-tree <head>`.
