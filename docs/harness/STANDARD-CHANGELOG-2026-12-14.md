# Standard changelog — 14 Dec, later (entries 18–31)

**TL;DR:** the archive for 14 Dec's last block: the claims gate and what it made red, then twelve rules from the landing passes.
Read it only if your brief predates 15 Dec; the newest entries are in `STANDARD-CHANGELOG.md`.

Part of the standard changelog — the live page is `STANDARD-CHANGELOG.md`; the earlier block of this day is
`STANDARD-CHANGELOG-2026-12-14-early.md`. Numbering is oldest-first and every number is stable: two rules written
after 18 and 19 were already taken are `18a` and `19a`.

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

18a. **A classification that depends on an unlanded target lands inside that target's rebase.** Prove it in a **scratch tree**
    (your split + the other lane's files), paste the row and the `make explain` output, leave a one-line note in `STATE.md`, and
    hand the text to the landing pass. Never fabricate a target to make a census row green, and never stack on a branch 47 commits
    off the landing base — that makes your own branch unmergeable.

19a. **A coverage test on an integration branch must tolerate additions by name.** `selftest`'s registration scan and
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
    because `harness/core/selftest.py:378` still exports `TDT_VISIBILITY_HOME` while `harness/bin/tdt_test_visibility/home.py:29` reads `VISIBILITY_HOME` — measured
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
    chosen by the class of the paths you claimed (`docs/*.md` → `make fact`/`make find` (retired 18 Dec); `scripts/`→`make explain`/`make fact`;
    `backend/`→`make verdict`/`make cost`). **Silence is legal** (a `README` claim prints none), and a verb on the declared
    `UNLANDED` list is dropped until it lands — editing `claim_kit.VERBS` is one row, and inventing a target reds by name.

30. **A merge that moves a file over its budget must not write the new number into `size_budgets.json`.** `landing-6` caught it:
    `pieces.py` was 694 at base, 701 after the tables family, and the branch wrote **701** into the budget *in the same range*, so the
    gate reported "named debt, not growth" for growth. `plugins/blocks.py` (389 → 361, budget untouched) is the model.
    **Rule:** `--write` is for a file whose recorded budget is *wrong*, never for a file your change made bigger; a red with a reason
    beats a green with a fabricated ceiling.
31. **A background job reading your worktree blocks the next merge.** Do not merge under it — branch a second worktree
    (`/tmp/wt-<lane>b` off the same head) and continue there; when the job reports, its green is still a green for the tree it read.
