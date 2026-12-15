# merge-heads — two green heads, one of them ruff-red, and a red only the union could see

**Where this lane started.** `/tmp/wt-unified`, a `git coworktree` of `tea-pgstack` made with
`git coworktree add /tmp/wt-unified -b land/unified 7735a8e5b`, so the branch starts *at* `land/reviews` and the merge
is the branch's first act. `command -v rg` → `/Users/dkat/.pi/agent/bin/rg`; every command below ran under
`perl -e 'alarm shift; exec @ARGV' <cap> …` (§59 as corrected by §66 — the `… 300 <cmd>` spelling runs nothing) and every
receipt was `wc -c`-checked, because a cap that swallows its command prints a green with nothing behind it.

**The two heads.** `origin/land/reviews @ 7735a8e5b` (the review pass: 5 review branches, `selftest-truth2`'s 7 instruments,
`selftest.py` split to 624 + `selftest_page.py`, `tree-reds`, `trial`) and `origin/land/protect @ 972ed590a` (the machine
protection: xdist clamp by profile, `make reap`, the `ops` reorder, six reader defects).

## 1. Pre-flight (§54): what the merge would change, before merging

`git merge-tree --write-tree --name-only 7735a8e5b 972ed590a` → tree `48ee641bc`, **exit 0, zero conflict lines**. The
question §54 asks is not "does it apply" but "what does it change": two `--numstat`s against that tree, one per head.

| | files | verdict |
|---|---|---|
| on `land/reviews` ← protect | 27 | +1 355 / −253 across `Makefile`, `conftest.py`, 11 `harness/` modules, 5 `scripts/`, 3 test files |
| on `land/protect` ← reviews | 22 | +1 964 / −190 across `harness/core/registry.py`, `selftest.py`, `selftest_page.py`, `selftest.toml`, and the evidence lake |
| union | 48 | one file on both sides: `scripts/facts.py` (+36/−4 vs +11/−28) |

Both heads change code and tests, so neither is a §54 *content-empty* branch (a merge that would touch only `STATE.md` or
one `.md`); both are genuinely additive. `STATE.md` exists at `7735a8e5b`, `972ed590a` **and** the merged tree
(`git show <sha>:STATE.md` — §38: against the sha, not the worktree) and neither side changed a byte of it, so the
`--ours` instruction never had a decision to make. Nothing needed resolving by hand, and nothing needed deleting.

## 2. The merge, and the red that only existed *between* the two heads

`--no-ff` merge of `land/protect` into `land/unified` at `9cdbb9caa`: clean, 20 files created, no conflict.

Then `make selftest` came back **exit 1** with `UNREGISTERED (new): scripts/reap.py` — and neither branch could have caught
it, each for a reason the other branch supplies:

- `git show 972ed590a:scripts/reap.py` → present; `git show 7735a8e5b:scripts/reap.py` → **ABSENT** (§38, against the sha).
- `git show 7735a8e5b:harness/selftest.toml | rg -c 'scripts/reap.py'` → 0; same for `972ed590a` → 0.

`reap.py` arrives with protect; the widened scan that demands a row for every entry point under `scripts/` arrives with
reviews (§46's rule, from `selftest-truth2`). Each head alone is green. The union is red. **This is the merge's own defect
and it is the one thing this lane had to write**, fixed additively as the brief allows — a registry row, both sides kept:

> `[[registered]] entry = "scripts/reap.py"` — registered rather than judged, because its listing is a function of the
> ambient machine (§56: a `valid`/`invalid` pair there would be a coin) and its `--execute` arm kills processes
> (`§52`: a check must not write). Its output shape is already pinned by `test_reap.py`'s 25 cases and `test_receipt_width.py`.

`make selftest` then: **7 instruments · 7 answer · 7 refuse · 32 registered** (was 31), `UNREGISTERED` absent, exit 0.

## 3. The inherited static failure, and why it was fixed rather than reported

`static_delta --base 1084f1eaa --only format --only ruff` on the merged tree: **1 introduced — `picture_marks.py|E501`**, in a
file the merge never touched (absent from both numstat lists). It reproduces byte-identically at `land/reviews @ 7735a8e5b`
(same 342-byte log, same row), so it is **not this merge's** — but `ruff check .`, which is what CI runs, fails on that head
too: the head nobody could start from was ruff-red, and no lane's gate had seen it because each lane measures against its own
later base. Two docstring table rows at 116 and 107 columns.

Fixed at `545a8a8eb` by moving the two provenance clauses out of the table cells into the paragraph below them: **no fact
lost, no ignore widened** (`per-file-ignores` would have been hiding it, and the table cannot wrap). Whole-tree
`ruff check .` → *All checks passed*; `static_delta` → **PASS, 0 introduced, 0 pre-existing, 0 fixed**.

## 4. The five proofs, on the merged tree

Each under a cap, each log `wc -c`-checked, all at the final revision unless marked.

| # | proof | receipt | bytes |
|---|---|---|---|
| 1 | `make selftest ARGS=--allow-dirty` | `7 instruments · 7 answer · 7 refuse · 5 invoked · 2.6 s · 32 registered` · **exit 0 all green** · no `UNREGISTERED` line | 2 453 |
| 2 | `pytest -n auto harness/tests` — a real one, clamped | `xdist workers clamped 18 -> 2 by profile laptop-shared` · **868 passed in 74.33 s** · exit 0 | 1 169 |
| 3 | `make reap` keeping a live claim | claim on `/tmp/wt-unified` as `merge-heads` + a double-forked orphan (`.venv/bin/python -`, `ppid 1`, cwd inside the claim) → `reap: nothing to reap (3 process(es) under a live claim, kept)`, exit 0. Release the claim → the same pid prints as `1 candidate(s) … parent gone (ppid 1) /private/tmp/wt-unified`, exit 1, **and another lane's claim still keeps its own** (`kept pid 37550 live claim held by law-gate`). | 148 / 407 |
| 4 | `make ops ARGS=--dry-run` | `11 steps`: **1 reap**, 2 quick, 3 selftest, 4 land, **5 reds**, **6 scorecard**, 7 report, 8 life, 9 claims, 10 flakes, 11 page. `reds` refuses a dirty tree, so `reds`/`scorecard` must precede the writers `report`/`life`/`claims` (§58) — the order `ad122cb60` (e) fixed, intact here. | 2 678 |
| 5 | `facts --check` on a `null` ledger | A/B on one input, only `facts.py` differing, in a detached worktree at the merged sha with `null` committed: **before** (facts.py from `7735a8e5b`) `TypeError: 'NoneType' object is not subscriptable`, **exit 1**; **after** `facts: line 1 is a NoneType, not an object -- evidence/facts.jsonl must be one JSON object per line`, **exit 2**. | 443 / 102 |

`make` masks its child's exit code (a failed recipe is make's `2`), so the A/B runs `uv run python scripts/facts.py --check`
directly; the `make facts ARGS=--check` wrapper was verified to carry the same refusal.

## 5. Gates

| gate | result | bytes |
|---|---|---|
| `make explain` | `33 gates catalogued; 74 make targets · 24 with an entry · 1 alias · 49 declared non-gate · **0 unclassified**`, exit 0 | 11 517 |
| `check_sizes --changed 1084f1eaa` (claim made first, §55) | `**1 changed file(s) of yours · 0 over budget · 0 over ceiling**`, exit 0. The branch line reads *177 changed · 1 over budget · 12 over ceiling — named debt, not yours*; reproduced at `land/reviews @ 7735a8e5b` where it reads *169 changed · 1 over budget · 12 over ceiling*, so the debt predates the merge and the merge adds no file to it. | 1 036 |
| `static_delta --base 1084f1eaa --only format --only ruff` | `ruff: 0 introduced, 0 pre-existing, 0 fixed` · `format: 0 introduced` · **PASS** (§61: pyrefly deliberately not run as this lane's gate) | 274 |
| tests **by file** | 10 files, one capped command each | 98–100 B each |

| file | result |
|---|---|
| `harness/tests/test_selftest.py` | 41 passed |
| `harness/tests/test_ops.py` | 22 passed |
| `harness/tests/test_capacity.py` | 31 passed |
| `harness/tests/test_capacity_profile.py` | 11 passed |
| `harness/tests/test_life.py` | 17 passed |
| `scripts/tests/test_facts.py` | 14 passed |
| `scripts/tests/test_reap.py` | 25 passed |
| `scripts/tests/test_receipt_width.py` | 1 passed |
| `scripts/tests/test_upkeep.py` | 16 passed |
| `scripts/tests/test_size_near_budget.py` | 3 passed |
| `backend/tests/test_curated_promotional_mark.py` | 6 passed |
| `backend/tests/test_facts_promotional_marks.py` | 3 passed |

**The one command I got wrong**, recorded because it is exactly §41's class (a correct refusal hiding my own error): the first
per-file sweep carried `-p no:cacheprovider`, which collides with the repo's configured `cache_dir`, so all ten files returned
**exit 4 / 65 B** — a refusal that read like ten failures and was my flag. Re-run without it: the table above.

## 6. The six properties

- **performance** — the merge adds no runtime path. `make selftest` is 2.6 s (seven instruments, unchanged; the one added row
  is `registered`, not judged, so it costs no probe). The xdist clamp is the measured item and it held at **2 workers for
  868 tests in 74 s** on `laptop-shared`, where `-n auto` would have asked for 18. `make reap` is one `ps` table and one
  `lsof` per *candidate* (not per process) — 0.4 s here.
- **efficiency** — no file, cache or thread added by this lane: one `[[registered]]` row (11 lines of toml) and two docstring
  rows rebalanced. Every command ran under one cap; the suite ran once per file family rather than nine times (§59: a
  full-suite run is a supervisor's proof, not a lane's).
- **extensibility** — the union defect is now impossible to reintroduce silently: the scan that found `scripts/reap.py` runs
  on every entry point under `scripts/`, so the *next* head that adds a tool and forgets its row reds `make selftest` on the
  merge rather than on the branch that could not see it. The row itself is the documented shape for a tool that must not be
  judged (why, not a `valid`/`invalid` pair).
- **flexibility** — choice (data): which entry points are `[[registered]]` vs `[[instrument]]`, and the `why` each carries;
  the capacity rung and the claim TTL are profile/ledger values, untouched here. Procedure (code): `reap`'s two rules, `ops`'
  queue order. A new profile or a new TTL is a row, not a code edit.
- **maintainability** — 2 commits of mine on top of a 20-file merge: `9cdbb9caa` (one registry row) and `545a8a8eb` (two
  docstring rows). `0 over budget, 0 over ceiling` for my files; `0 introduced` by `static_delta`. Owner left behind: the
  `why` string in the `reap` row, which states that its listing is ambient and its `--execute` is not a gate's to run — the
  next lane that wants to *judge* reap has to answer §56 first, not just add a probe.
- **future-proofing** — nothing versioned, stored or migrated: no schema, no cache, no new dependency, no `backend/` contract
  touched. The merged head's guarantees are the two heads' guarantees, each still covered by its own test file (table above).
  What would force a rewrite: a second union-only red of the same shape (a tool added on one branch, a rule demanding it on
  another) would mean the registry should be generated from the tree rather than hand-listed — the rule would have to be an
  `[[instrument]]` default, not a row a lane remembers to add.

## Handoff, one paragraph

`land/unified` is `7735a8e5b` + `972ed590a` (`--no-ff`, no conflicts) + `9cdbb9caa` + `545a8a8eb`, pushed. Start from it. If you
merge anything else into it, run `make selftest` **before** trusting either parent's green: the two defects this lane found were
both invisible from inside a head — one because the rule lived on the other branch, one because the base each lane measured
against was later than the base that exposed it. Two facts to carry: `land/reviews` was ruff-red at `7735a8e5b` (fixed here),
and the branch's `1 over budget · 12 over ceiling` is inherited debt present at that same sha, not the merge's.
