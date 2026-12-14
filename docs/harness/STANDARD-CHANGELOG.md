# Standard changelog — read the entry dated after you launched

**TL;DR:** oldest-first numbering, newest first. If your brief predates the newest entry here, this is the
delta and it overrides the brief. Newest rules: write one paragraph of approach before code, a second home
is a red, test smart not wide, and a budget you moved is never rewritten.


**Why this file exists:** the standard changed eight times in one night while lanes were running. A lane that follows its
original brief is following a stale hypothesis; this is the delta, newest first. Read it before your first command if your brief
predates the date.

## 14 Dec, late — testing, bases, and durability

1. **Test smart, not wide.** Use `check_sizes --changed`, `static_delta --base 1084f1eaa`, `make verdict`, and **only the test
   files your change owns**. **Never start `verify-fast` or `verify-full`** in a lane — it proves things about 300 other commits
   and costs minutes. Measured across 15 logs: `check_sizes` 22 mentions, `verdict` 20, `static_delta` 15, `verify-fast` 7 (almost
   all *skipped*). The lanes already vote with their commands.
2. **Base is `1084f1eaa`, never `origin/main`.** `origin/main` is 318 commits divergent, so it reports other people's work as
   "introduced" (16 findings in one lane, 829 in another, on trees identical to their own HEAD).
3. **`timeout` is not on every machine.** `command -v timeout` first; otherwise `perl -e 'alarm N; exec @ARGV' N <cmd>` (exit 142 =
   alarm). A "bounded" loop written with a missing `timeout` runs unbounded — that is how a lane died at 45 minutes.
4. **Durability:** commit inside the first 10 minutes (a `wip(lane):` commit is fine), `STATE.md` at every commit, and with ~15
   minutes of budget left stop building and write the work log + report.
5. **Never write to the shared checkout.** Edits go in your worktree; the lander owns the integration branch. One lane watched its
   `memguard.sh` edit revert mid-flight because another lane ran a `git checkout --`.
6. **Evidence goes where the manager can see it**: `harness-local/agent-workflow/evidence/<lane>/` in the **shared** checkout (the
   `make evidence REL=` target may be unlanded — use the absolute path and say so).
7. **A missing target is a finding, not a stop.** `make evidence`, `make scorecard`, `make reds` may not exist on your base: say
   `NOT PRESENT (unlanded, see <branch>)` and use the documented substitute.
8. **Length:** no byte cap on a report; the only mechanical cap is the **read cut ~8 KB** (a longer page gets a 5-line TL;DR and
   sections). Judge writing by `docs/harness/WRITING.md`'s substance tests, not word counts.
9. **Work log §10 is an enum**: `not_known | not_needed | blocked (error: …) | wrong_shape (ran, then I used …)`. `not_known` is a
   briefing defect with a location, and it is the most useful line you can write for the next lane.
10. **Claims take files, not directories or globs** (until the fix lands): `CLAIM="a.py b.py"`, max five.
11. **A killed or stopped background job is not a result.** If you must wait on one, write its id into `STATE.md` *before* ending the
    turn, and `bg_result` it after — a lane that ends while waiting loses the answer to the agent that started it.

## 14 Dec, late — two exit-code traps and a dead lane's lock

12. **`make` returns 2 for *any* failed recipe.** A gate's real code is on its **last stderr line** (`verdict: exit 1 — NOT SAFE …`).
    Two lanes spent hours "sitting at UNKNOWN (exit 2)" when the truth was **`NOT SAFE`, on a size budget, which no lake run can
    clear.** Read the tool's line, not make's.
13. **A dead lane leaves `index.lock`.** A 2 h 37 m old `index.lock` (326 727 B) made `git add` and `git commit` exit **128**; the
    fix is `mv` it aside with a name that says why (`index.lock.stale-from-dead-lane-<time>`), then commit. Check it before you
    conclude a tree is broken.
14. **One path for the lake, everywhere.** `TDT_VISIBILITY_HOME` must be set for the run *and* every reader, or each worktree
    consults its own empty lake and reports `no run` for a run that exists.

15. **A pytest hook is only as live as its loader.** `pytest-receipts` found the plugin was **never loaded** for a bare run —
    `binding.py`'s `-p` is used only by `observe run`. Before writing a hook, check `conftest.py` / `addopts` / `binding.py`.
16. **Never export `TDT_LANE` on the same command line as the suite**: `test_write_snapshot_probes` asserts the exact `TDT_*` set a
    snapshot records, so your own env var changes a pinned test. Use `monkeypatch.delenv("TDT_LANE", …)` in tests.
17. **The claim ledger caps a lane at 5 code paths.** When a change needs a sixth (e.g. `scripts/size_budgets.json`), make the
    smaller design — the cap is a ratchet, not an obstacle; say which path you left unclaimed.

## 14 Dec, later — the claims gate, and red until every brief says what it predicts

18. **A brief carries a `## CLAIMS` block of 1–3 rows — `claim · confidence 0-1 · falsifier · expiry` — or the
    single line `Predicts nothing (reason: …)`.** `harness-local/agent-workflow/briefs/lint.py` exits 1 without one
    and names the file; both together is also red, because a brief cannot predict nothing and something; a fenced
    example of the shape is ignored, so the first brief that documents the gate does not fail it. No grace period:
    every brief written before the rule existed (72 active today) is red until it says one of the two things.
19. **Lane close quotes the register, not the lane.** `make claims ARGS='--score --lane <name>'` (or `--check`)
    narrows to that lane and prints `lane/<name>: N rows, H held, O open` as its first line, from the judged rows
    themselves. Matching is exact (`claims` is not `claims-gate`), an unknown lane is exit 2 naming the real ones,
    and `--lane` with neither `--check` nor `--score` is exit 2 — a filter that prints nothing is a green for the
    wrong reason. Outcomes still arrive only through `--judge`.

18. **A classification that depends on an unlanded target lands inside that target's rebase.** Prove it in a **scratch tree**
    (your split + the other lane's files), paste the row and the `make explain` output, leave a one-line note in `STATE.md`, and
    hand the text to the landing pass. Never fabricate a target to make a census row green, and never stack on a branch 47 commits
    off the landing base — that makes your own branch unmergeable.

19. **A coverage test on an integration branch must tolerate additions by name.** `selftest`'s registration scan and
    `harness-audit`'s `PROVENANCE` table both failed *by construction* once other lanes landed targets after they were cut — and a
    failing total-coverage test makes the lander revert a good branch. **The fix is a declared row** (`[[registered]]` with `entry`
    + `why`, or a "not yet audited" provenance row), never a hard failure: the truth is "nobody has audited this yet", not "the
    tree is wrong".
20. **Re-run `merge-tree` per merge, never per pass.** A pass's first merge moves the base, so a pre-flight that predicted 2
    contended files met 6. And `STATE.md` is in every list, always add/add, always lane-private — resolve `--ours` and do not
    re-decide it (the durable fix, `.gitignore` + `git rm --cached`, is an owner's convention).

21. **Never print a proof command that uses `-k`** — name the files. Third sighting: a lane's `pytest harness/tests -k life`
    selected **21 of 23 tests and skipped exactly the two that were red**. A selector that hides the failure it was written to catch
    is worse than no proof.
22. **A green exit 0 can hide a wrong environment variable.** `make selftest` printed "all green" while writing to the *shared* lake,
    because `harness/core/selftest.py:378` still exports `TDT_VISIBILITY_HOME` while `home.py:29` reads `VISIBILITY_HOME` — measured
    by the six empty `/tmp/selftest-*/lake` dirs it should have created. A rename is not done until a `rg` over **the whole tree**
    shows only the new name; the sweep that renamed it missed its own consumer.

23. **A gate must be tested against the tree it reports on.** `make selftest` printed `reds` and `harness-docs` as **NOT ON THIS
    TREE** on every run — both targets are in the Makefile at 560 and 791, and both were already declared non-gates. A falsehood in
    the gate's own last section, fixed by four lines of `rg`. **Any "not present/unlanded" list needs a test that greps the source
    of truth**, or it becomes a lie that is printed confidently.
24. **A new gate's test can pass on its own explanatory comment.** A lane's first enforcement test matched the docstring comment
    that described the rule, so it was green with the rule deleted. **Run the falsifier before trusting a new gate** — delete the
    thing it guards and watch it red.
25. **`harness/harness.toml` is not a gate registry.** Its tables are `[seam_checks] [adr] [capacity] [doc_triggers]`; a key added
    there is config nothing reads. The census derives gates from the **Makefile** and `.github/workflows/*.yml` — put an invoker
    there (a job), not in a config file nobody parses.

26. **A brief that cites a `harness-local/…` path is itself a `path_absent` instance.** The `facts` lane paid the exact class it
    fixes: five paths in its brief (`docs/harness/HEAD.md`, `STANDARD-CHANGELOG.md`, `recon/lake.md`, `evidence/study/STUDY.md`,
    `evidence/context/ETUDE.md`) live under `harness-local/agent-workflow/` or moved to tracked `docs/harness/`. **Cite tracked
    paths, or a `facts.jsonl` id** (`make fact ID=…`) — and if a path in your brief is missing, that is a finding to report, not a
    reason to guess where it went.
27. **`make facts` is now the cheapest way to check a premise**: 42 rows, `--check` reds by name when a row stops holding, and
    `make fact ID=<id>` is the routed answer the étude priced at 199×. A `count` row that changes when you add a test is the index
    working, not a bug.

28. **`rg` can return a false zero inside a tool sandbox while bash finds four hits.** Check `command -v rg` **where the search
    runs**, not where you typed it — a lane lost time to exactly this tonight, and `grep -c "unclassified"` counting the line that
    *says* `0 unclassified` is the same class of false positive.
29. **A claim's verbs are now printed, and only if the target exists.** `make lanes CLAIM=…` ends with at most three `next` lines
    chosen by the class of the paths you claimed (`docs/*.md` → `make fact`/`make find`; `scripts/`→`make explain`/`make fact`;
    `backend/`→`make verdict`/`make cost`). **Silence is legal** (a `README` claim prints none), and a verb on the declared
    `UNLANDED` list is dropped until it lands — editing `claim_kit.VERBS` is one row, and inventing a target reds by name.

30. **A merge that moves a file over its budget must not write the new number into `size_budgets.json`.** `landing-6` caught it:
    `pieces.py` was 694 at base, 701 after the tables family, and the branch wrote **701** into the budget *in the same range*, so the
    gate reported "named debt, not growth" for growth. `plugins/blocks.py` (389 → 361, budget untouched) is the model.
    **Rule:** `--write` is for a file whose recorded budget is *wrong*, never for a file your change made bigger; a red with a reason
    beats a green with a fabricated ceiling.
31. **A background job reading your worktree blocks the next merge.** Do not merge under it — branch a second worktree
    (`/tmp/wt-<lane>b` off the same head) and continue there; when the job reports, its green is still a green for the tree it read.
