# STATE — `land/final` (the convergence pass)

**Branch:** `land/final`, cut from **`land/queue7` @ `d88ccbf5a`** (verified `git rev-parse HEAD` before
the first merge). Worktree `/tmp/wt-final` (`git coworktree add`, so `.env`, `node_modules/` and
`harness-local/` came with it). Shared evidence:
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/evidence/landing-final/`.

**Where this pass starts:** the night diverged. `land/queue6` and `land/queue7` both cut from
`f8951810b` and neither contained the other. This pass reconciles them, lands the harness lanes the
brief names in order, and leaves one head that the whole battery has been run on once.

| # | what | sha | commits | where it first landed |
|---|---|---|---|---|
| 1 | `lane/tables-verify` — the tables family, one decision | `f8951810b` | 29 | pass six |
| 2 | `lane/claims-gate` — a brief that cannot say what it predicts fails lint | `88a9ef985` / `8384ebb9d` | 4 | **both**, same second parent |
| — | `docs(concepts)` — regenerated after the claims merge | `1d3d8af9d` / `852607ff7` | 1 | **both**, identical tree |
| 3 | `lane/cap-derive` — **landed, failed two gates, reverted** | `696eee6dc` → `1b3fc8fbb` | 2 | pass six only |
| — | ruling 1 — `pieces.py` budget reverted 701 → 694 | `b56efd8c6` | 1 | pass seven only |
| 4 | reconcile — `land/queue6` merged into `land/final` | see `git log --merges -1` | 8 q6-only | this pass |

## The reconcile decision, and the evidence for it

`git merge-base land/queue6 land/queue7` → **`f8951810b`**: the divergence is *above* the tables
merge, so nothing structural sits under it. `git diff --stat land/queue7 land/queue6` →
**two files, `STATE.md` and `scripts/size_budgets.json`**. Neither queue held a change the other
lacked in any code path, because both had already merged the same `lane/claims-gate` branch:

```
88a9ef985  parents ba79f9372 5e71483f8   (pass six)
8384ebb9d  parents 039281a75 5e71483f8   (pass seven)
git diff --stat 88a9ef985 8384ebb9d  →  STATE.md only
```

The same second parent is the proof that the *feature* was never in dispute; only the two pages each
pass writes about itself. So this was an additive reconcile, not a structural one — resolved as:

- `scripts/size_budgets.json` — **auto-merged to `694`**, and that is the right answer by changelog 30:
  base `f8951810b` recorded **701** (the tables merge wrote the ceiling it had just moved), pass seven
  reverted it to `694` (`b56efd8c6`), pass six never touched it. Git took the only side that changed.
  Re-checked by hand: `grep 'pieces.py"' scripts/size_budgets.json` → `694`.
- `STATE.md` — **one whole-file conflict hunk, 84 + 48 lines**, both sides a per-pass page. Resolved
  by merging the pages: this file is the union, and every section pass six wrote that pass seven did
  not is kept below verbatim ("The family decision", "Why cap-derive was reverted"). **Nothing was
  dropped from either side**; `git diff land/queue6 -- STATE.md` shows only additions.

## Premise corrections, measured before the first merge (they change the plan)

1. **`evidence/worklogs/lanes/landing-6.md` does not exist anywhere on this machine.** The worklog the
   brief points at for the family decision and the four classified conflicts is absent; the
   classification *is* on disk, one commit deep, inside **`/tmp/wt-land6/STATE.md`** (commit
   `ba79f9372`) and now inside this file. Proved: `ls …/evidence/worklogs/lanes/` → no `landing-6.md`;
   `grep -rl landing-6 --include=*.md /Users/dkat/Documents/cs` → 0 hits. The classification is reused
   **from its only home**.
2. **`docs/harness/HEAD.md` IS on this tree — my own first premise was wrong, and the correction is the
   finding.** I ran `ls docs/harness` in the *shared checkout* (`feat/postgres-slices-a-f`) and wrote
   "absent" from it; in the worktree, `git ls-tree -r HEAD -- docs/harness` → **20 files, `HEAD.md`
   9340 B tracked**, and `harness-local/agent-workflow/briefs/` is **0 files in HEAD** (untracked on
   disk only). So the brief's path was right and mine was the false premise — the exact class
   (`path_absent` proved in the wrong tree) that `make facts` exists to answer. `diff` of the two copies:
   39 lines, the tracked one is better on every path (it says `docs/harness/…`, the untracked copy still
   says `briefs/…`) and the untracked one has one paragraph the tracked one lacks ("Bound the work…").
   `docs/harness/STANDARD-CHANGELOG.md` does **not** exist, so the 35-entry changelog still lives only
   in the untracked directory.
3. **`make reviews`, `make value` and `make beta` are not on this tree.** The battery the brief names
   uses three targets that only exist on unlanded branches (`make reviews` ← `lane/reviews`) or under
   another name (`make value` → **`make test-value`** exists; `make beta` → absent everywhere). The
   battery below says which spelling was run for each.
4. **`lane/cap-derive` is not "`STATE.md` only"**: `git diff --stat land/queue7...lane/cap-derive` →
   `conftest.py`, `pyproject.toml`, `backend/tests/test_curated_opener.py`,
   `backend/tests/test_curated_spine.py`. That is the 300 s SIGALRM finding it owns — and the two test
   files are the ones pass six reverted it for.
5. **`docs/harness/HEAD.md` cut at 8 KB is a trap the standard names about itself.** `read` on
   `HEAD.md` returns `Cut, 9205 B, stored whole` — a truncated read that looks like EOF. It needs
   `ctx_execute`/line ranges, not a single read.

## Environment facts (measured here)

- `rg` → `/Users/dkat/.pi/agent/bin/rg` (present in bash; changelog 28 says check where the search runs).
- `timeout`/`gtimeout` → **absent**; `/tmp/tmo N <cmd>` = `perl -e 'alarm shift; exec @ARGV'` (exit 142).
- `uv` `/opt/homebrew/bin/uv`, `python3` `/opt/homebrew/bin/python3`, `.venv` created by the first `uv run`.
- `rerere.enabled` is **true** in this repo, so every merge here runs `git -c rerere.enabled=false`
  (pass seven measured what a replayed resolution costs: it dropped a census row).

## The family decision (pass six, kept verbatim)

`lane/tables-split` (21) ⊂ `lane/tables-shape-b` (27) ⊂ `lane/tables-verify` (29).
`git diff --name-status lane/tables-shape-b lane/tables-verify` → **`M STATE.md`** alone.
`git cherry -v lane/tables-verify lane/tables-split` → **empty**. Landed the superset; the other two
are `DROP (subsumed)`.

## Why cap-derive was reverted (pass six, kept verbatim)

`make explain` was green; `check_sizes --changed 1084f1eaa` said **2 over budget** and
`static_delta --base 1084f1eaa` said **FAIL — 2 introduced**, both naming the same two files:

```
backend/tests/test_curated_opener.py   445 lines, budget 421   (+24, 421 at 1084f1eaa and at 6de507b4a)
backend/tests/test_curated_spine.py    424 lines, budget 411   (+13, 411 at 1084f1eaa and at 6de507b4a)
```

The branch touched no `size_budgets.json`, so the growth is unrecorded. Reverted `-m 1` rather than
fixed forward (a budget is a design ceiling, and a lander that writes one is guessing). **One-line
brief for the creator:** split the two test files (or add the two `chore(sizes): accept …` rows
`421 → 445` and `411 → 424` with the reason, in the same range as the code) and re-cut — the feature
itself was not the problem.

## Ruling 1 — the `pieces.py` budget entry (`scripts/size_budgets.json`)

`backend/app/curated/flow/pieces.py` 694 at base → **701** after merge 1, and `f8951810b` wrote **701**
into the budget in the same range, so `check_sizes` says "named debt, not growth" for growth.
**Reverted the entry to 694** in its own commit that says why, and let the gate report the truth.
Not splitting `pieces.py` here (own lane). The reconcile auto-merged the same `694`.

## Progress (pass seven's merge 2, kept verbatim)

**merge 2 `8384ebb9d`** — `lane/claims-gate`, 4 commits, 8 files, +445/−21. The four conflicts
resolved and each re-checked: `STATE.md` `--ours` · `claims.py` `--ours` (base's `isinstance(ident, str)`
guard) · `explain_targets.py` `--ours` **because the row already exists** — `NON_GATES` moved to
`scripts/explain_non_gates.py` in the census-split · `docs/concepts.md` `--ours`, then
`scripts/concepts.py --write`. **Rerere had replayed a resolution that dropped the census row**; a
replayed resolution is a claim, not evidence. Cross-check: `git diff 88a9ef985 -- <the four files>`
**empty** — this reproduces the tree pass six landed as `88a9ef985`, whose gates were never recorded.

## What is still unlanded (pass six, kept verbatim, corrected where this pass measured it)

`lane/impact-gate` (12, 8 weeks of drift — rebase first), `lane/facts-preempt` (9),
`lane/gate-refusal` (5) and `lane/deadends` (5, same base — they will contend), `lane/flake-guard` (5),
`lane/cap-derive` (2, blocked on the two budget rows above).
**`lane/no-reexport` must NOT be re-landed**: its content shipped as `c151ea314`, its tip is not an
ancestor, and a merge duplicates history.

Census at pass six, quoted so the next pass can tell whether a landing moved it:
`67 make targets · 24 with an entry · 1 alias · 42 declared non-gate · 0 unclassified`,
`DELETION QUEUE (26)`, `NOT YET AUDITED (0)`. Corrected here: `lane/reviews`, `lane/facts`,
`lane/template-leak`, `lane/life-split`, `lane/worktree-truth` and `lane/exhibit` were not on that
list and are the ones this pass works through.

## Progress, this pass

- **reconcile `91890c39c`** — `land/queue6` merged into `land/final`. Two-file divergence,
  one conflict (`STATE.md`), `size_budgets.json` auto-merged to `694`. Gates: `make explain`
  67/24/1/42 · **0 unclassified**, exit 0; `check_sizes --changed 1084f1eaa` **1 over budget**
  (`pieces.py` 701/694 — **inherited**: the merged tree differs from `d88ccbf5a` by `STATE.md`
  alone, so the verdict is the base's, and pass seven *created* it deliberately per changelog 30);
  `static_delta --base 1084f1eaa` **FAIL, 1 introduced**, the same sizes row (ruff 0 / format 0 /
  pyrefly 0 introduced, 14 fixed); `test_check_sizes*.py test_size_near_budget.py
  test_explain_targets.py` **45 passed**; tree-shape `test_check_doc_headings.py` **13 passed**
  on the rewritten page.
- **merge 2 `8a637129f`** — `lane/claim-kit-verbs` (4 commits), **the arm of the adoption trial**.
  +482/−12 across 6 files, no deletion of the claims/upkeep/tables work (checked by path).
  Five conflicts, all resolved keeping both sides' content: `test_capacity.py` `--ours`
  (`VISIBILITY_HOME` is `home.py:29`'s `HOME_ENV`; the branch's `TDT_` prefix is retired),
  `test_explain_provenance.py` add/add `--ours` (reformat only), `explain_targets.py` kept HEAD's
  `claims`/`upkeep` provenance rows and **dropped the branch's duplicate `"PROVENANCE",`**
  (`__all__` already exported it), `concepts.md` `--ours` then re-rendered (1147 from 2506,
  unchanged), `STATE.md` `--ours`. Gates: explain exit 0; `check_sizes` 140 changed, 1 over budget
  (still `pieces.py`), 0 new; `static_delta` FAIL = the same sizes row; own tests **83 passed,
  17.72 s**. The arm, measured: `--claim STATE.md` → one `next` line (`make find`),
  `--claim scripts/claim_kit.py` → `make explain ARGS=<gate>`.

## Where this pass ends: 4 landings, 2 refusals, and why each

| # | branch | sha | commits | gates |
|---|---|---|---|---|
| 1 | reconcile `land/queue6` | `91890c39c` | 8 q6-only | explain 0 unclassified · sizes 1 (inherited `pieces.py`) · static 1 (same) · own 45 passed |
| 2 | `lane/claim-kit-verbs` | `8a637129f` | 4 | same shape · own 83 passed |
| 3 | `lane/facts` | `f8ec4715a` | 11 | explain 69/0 · own 9 passed · `facts --check` **4 broken then 42 hold** |
| 4 | `lane/reviews` | `d1a748d42` | 6 | explain 71/0 · own 33 passed |
| 5 | `lane/template-leak` | `f552cc018` | 6 | explain 71/0 · own 34 passed |
| 6 | `lane/life-split` | `7a11d2be8` | 7 | explain 72/0 · own 28 passed |

**`lane/worktree-truth` — BLOCKED (rebase, not a merge).** Seven conflicts
(`Makefile` 2, `STATE.md`, `scripts/evidence.py` add/add, `scripts/lanes.py`, `scripts/memguard.sh`,
`scripts/verify_shard.py` 2, `scripts/who.py` modify/delete), and two of them are decisive:
its `harness/core/home.py` reads **`TDT_VISIBILITY_HOME`** (lines 34, 175, 176, 181) while this
tree's `harness/bin/tdt_test_visibility/home.py:29` says the name is **deliberately not
`TDT_`-prefixed** because `app.config.Settings` rejects unknown `TDT_*` names and killed
`make test-visible`'s collection — landing it as-is resurrects that defect; and both sides created
`scripts/evidence.py` as **two implementations of one command** (104 vs 81 lines, different exit
contracts), which is a design choice, not a resolution. `git merge --abort`. One-line brief for the
creator: re-cut on `land/final` reading `VISIBILITY_HOME` via `home.py`, keeping `make evidence`'s
existing contract, and move the 6-line `lanes.py` change (print the shared checkout to stderr) into
wherever `ledger_path` now lives.

**`lane/cap-derive` — 0 commits ahead, and not for a good reason.** `git rev-list --count
land/final..lane/cap-derive` → **0** because its landing `696eee6dc` **and** its revert `1b3fc8fbb`
are both in this history (they came in with the queue6 merge). Re-merging duplicates history (the
`no-reexport` trap); the effect is absent, not landed. Its cost is unchanged: the two test files it
grows are at **421 and 411 lines against 421/411 ceilings**, so landing it needs either a split or
two `chore(sizes): accept` rows — a creator's call, never a lander's (changelog 30).

**`lane/exhibit` — skipped by the brief's own rule**: 17 commits, 6 conflicted files
(`Makefile`, `STATE.md`, `harness/report/report.html`, `harness/report/report.md`,
`scripts/explain_targets.py`, `scripts/report.py`) — it does not merge clean, so its `--check` was
never reached.

**`lane/impact-gate` — skipped as instructed**: 12 commits, merge-base `27c2b20dc`, rebase first.
`lane/recovery-2` (11, base `56e751e71`), `lane/facts-preempt` (9, base `39f532723`) and
`lane/lifecycle-wire` (7, base `82d4e51dd`) are the same class and were not attempted after the
`worktree-truth` evidence: on this tree a pre-split base means a rebase, not a resolution.


## Next command

The battery on `land/final` (see the report): `make explain` · `check_sizes --changed 1084f1eaa` ·
`static_delta --base 1084f1eaa` · `make selftest` · `make reds` · `make life --no-append` ·
`make test-value` · `make reviews --due` · `make upkeep` · `make facts ARGS=--check`.
Then the two rebase candidates in order: `lane/worktree-truth` (after the `VISIBILITY_HOME` fix),
`lane/impact-gate` (after its rebase).

## Lane `battery-reds` — the battery on the final tree (`land/battery`, cut from `330aa53fd`)

**Next command:** `uv run pytest backend/tests/test_curated_opener.py -x -q` (name the file, never a `-k`)
to name the `F` that `/tmp/batt/branch_tests.txt` could not print — its run was killed at 52 % by the
60 s stuck-test watchdog on `test_no_desk_page_prints_ink_past_the_content_foot[phone]`.

**Open question:** does `make reds` still name 8 items (2 STILL RED + 6 UNTRACKED) on a *clean* tree at
`330aa53fd`? The 17:46 artefact was taken in `/tmp/wt-conv` and its sibling `reds.exit` recorded **2**
("could not vouch for itself") while `reds.txt` recorded **1** — two runs, one dirty.

**Last thing that worked:** `git coworktree add /tmp/wt-batt -b land/battery 330aa53fd` + `uv sync`
(758 MB `.venv`, 0 exit); claims on `STATE.md evidence/reds.jsonl` as `battery-reds` (expires 19:21).

**Handoff (`battery-reds`, after the commits):** the failing branch test was
`scripts/tests/test_lanes_claim_verbs.py::test_the_unlanded_list_only_holds_targets_this_tree_lacks`
— stale `UNLANDED = {"fact": …}`, introduced by `c489c200b` (facts lane), green on
`lane/claim-kit-verbs`' own tip `3a157c5ee`. Fixed in `7c78fd488`. `lane/worktree-truth` is **BLOCKED**
(8 conflicted paths; two independent `scripts/evidence.py` implementations — the owner must choose).
The reds ledger went 8 → 2: five fixed (one row deleted, `make report`, `make concepts`, one
`[[registered]]` row, three were `rg` absent from `/bin/sh`'s PATH), two accepted with owners and
future expiries. **Waiting on:** background job `j367` = final `make reds` + `make selftest` serial;
both paste into `/tmp/batt-final/`. Work log:
`harness-local/agent-workflow/evidence/worklogs/lanes/battery-reds.md` (shared checkout).
