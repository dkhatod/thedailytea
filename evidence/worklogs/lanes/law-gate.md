# law-gate — the gate that stops the class

**Absolute path of this log:** `/Users/dkat/Documents/cs/tea-pgstack/evidence/worklogs/lanes/law-gate.md`
**Worktree:** `/tmp/wt-lawgate` (`git coworktree add /tmp/wt-lawgate -b lane/law-gate` off `origin/land/reviews`
@ `6d503521b`, verified by `git rev-parse` before the first edit). Branch `lane/law-gate`, 4 commits.
**Lane claim:** 6 paths, two calls (5 + 1 widened), base `6d503521b` recorded by the claim.
**Search binary:** `command -v rg` → `/Users/dkat/.pi/agent/bin/rg` (ripgrep 15.2.0) — a shim, the §47 trap.

## What this lane built, and the one sentence that decided it

`rev-law-2`'s counts were the brief: **12 hold · 10 stale · 6 unverifiable · 1 of 28 enforced**. The class it named
is not "a rule was wrong" — a rule may be wrong and be corrected. It is that **§42's `make quick`, §49's resolver,
§60/§62's `reap` and §63's three scripts read exactly like §54, which landed**, and nothing in the file could tell a
reader which was which. So the gate does not judge truth (prose cannot be falsified); it judges the three things a
reader needs to judge truth themselves:

1. every rule's **first line** says where it is true — `LANDED @ <sha>`, `UNMERGED @ <branch>`, or `PROSE`;
2. every **path** and **`make` target** it names exists at `HEAD`, or on the branch the rule declares;
3. a `LANDED @ <sha>` is an **ancestor** of `HEAD`;
4. exit **2** on a dirty tree, because a path that exists only because you just wrote it is not a fact about the tree.

Two escapes, both **printed** so a reader sees them used rather than guessing: `UNMERGED @ <branch>` resolves the
absent names against that branch and says which; a **struck** name (`~~scripts/x.py~~`) is the author asserting
absence, which is how §46 can name the phantom row it deleted without re-asserting it.

## Architecture: one module, four checks, one seam

`scripts/law_check.py` (626 lines) parses the queue (`## <n> · <title>`, status = first non-empty body line) and the
live changelog (`NN. **…**` under a dated `## <block>`, which is the entry's status). `Repo` caches `ls-tree` and
`Makefile` targets per ref, resolves a declared branch as `land/protect` **or** `origin/land/protect` (so the law does
not depend on whose clone reads it), and answers branch questions from one process. `make law-check` is the target;
`scripts/explain_gate_audit.py` owns its catalogue entry (see "moved", below).

The changelog is audited **where it governs**: the live page is the delta a lane must read, so its paths are checked;
the two dated pages are the *record* of what was true then (they name artefacts that were never tracked —
`evidence/study/…`), so auditing them against today's tree would redate the past. The page prints that limit
(`record: 2 dated page(s) not audited`) rather than letting a reader assume coverage it does not have.

## The five owner decisions, executed without renumbering

Citations exist, so no number moved. **§42, §53, §65 → `WITHDRAWN (owner, 15 Dec) — see <where>`** (bodies kept:
content retired is a record). **§62 → `MERGED into §60`** and its body **removed** — it stated as accomplished what §60
must state as unlanded, and a merged stub that still reads as fact is the failure §63 exists to stop. **§45 → the
ruling and the wave formula moved into `docs/harness/CAPACITY.md`** as "The target is waves, not a ratio".

§63 now has the teeth the owner asked for, and §60 is honestly `UNMERGED @ land/protect` (the clamp and `reap` are
there, verified with `cat-file --batch-check` over 528 refs).

## Problems hit, and the fixes

- **`cat-file --batch-check` echoes `<input> missing`.** My first branch census tested `startswith("missing")` and
  reported **every path present on all 528 refs** — a green over everything. Correct predicate: `endswith(" missing")`.
  Caught because "search.py exists on 528 refs" contradicted the review that says it exists on none.
- **The law file is untracked.** `harness-local/` is gitignored (`.gitignore:12`) and carried by `.worktreeinclude`, so
  `git checkout` cannot restore it — and a clean clone has **no law page at all**. The gate therefore exits **2, NOT
  MEASURED** when the page is absent, never green over zero rules. A gate that prints green on nothing is the defect it
  exists to catch.
- **The first real run found three defects in the law that the brief did not list.** §44 named `events.jsonl` and
  `verified.jsonl` as the loop that would replace the miners (neither exists anywhere), and §46 counted `quick.py` among
  "the four gates that landed" (it is on `lane/quick-gate` and never landed). Struck, with the sentence saying so.
- **The catalogue entry made `explain_gates.py` red.** 914 lines against a recorded budget of 948: my 41-line entry
  took it to 955. The fix is not to raise the budget — `scripts/explain_gate_audit.py` exists for exactly this ("the
  gate a harness audit adds is not the same responsibility as the product gates"), so the entry moved there and
  `explain_gates.GATES` still concatenates it.
- **The cap idiom in the brief was a no-op.** `perl -e 'alarm 300; exec @ARGV' 300 <cmd>` execs a program named `300`,
  fails, and **exits 0 with no output**. Every command in this lane used `alarm shift`, and every log was `wc -c`'d
  before it was believed (§66, landed).

## Measured

| claim | command | result |
|---|---|---|
| before | `make law-check` (dirty, `--allow-dirty`) | **38 defects in 37 rules** |
| after | `make law-check` (clean tree) | **0 green**, 2 019 B of page |
| planted fake path | append §97 `harness/core/planted_absent.py` | red, fix `delete the rule` |
| planted bad sha | append §98 `LANDED @ deadbeef0` | red, `is not a commit … `, fix `delete the rule` |
| planted branch artefact | §97 `scripts/reap.py`, `make reap`, no header | 3 reds, fixes `add a status header` + `mark UNMERGED @ land/protect` |
| tests | `pytest scripts/tests/test_law_check.py` | **18 passed** in 2.0 s |
| static (mine) | `static_delta --base 6d503521b --only format --only ruff` | **PASS, 0 introduced** |
| static (brief's base) | `static_delta --base 1084f1eaa …` | 1 introduced: `backend/app/curated/contracts/picture_marks.py\|E501` — another lane's `a2b20f35d`, not mine |
| sizes | `check_sizes --changed 1084f1eaa` | 3 files of mine, **0 over budget, 0 over ceiling** |
| explain | `make explain` | 34 gates catalogued, **0 unclassified** |
| doc gates | `pytest scripts/tests/test_check_doc_{headings,citations,freshness}.py` | 44 passed |
| `verify-docs` | `make verify-docs` | exit 2 on the **scrub**, 9 findings, none in my files (other lanes' home paths in `evidence/`) — and my mandated absolute-path work log adds a 10th |

Runtime of the gate itself: **~1.9 s** (38 rules, 528 refs read once each, one `ls-tree` per declared branch).


## The merge that mattered: the queue is untracked, and another lane was editing it

`harness-local/` is gitignored, so this worktree holds a **copy** of the queue, not a branch of it. While I worked,
`land-protect2` / `rev-data-2` landed **§66** (the same cap-idiom correction, better sourced: it names the xdist clamp it
"proved" three times against 0-byte logs) and **§67** (every published figure re-derived, corrections one way: worse) in
the **canonical** copy at the main clone — 25 663 B, `0` status headers. Overwriting it would have deleted their work; merging
only my statuses in would have lost the five owner decisions.

So the second pass ran on **their** text with my transformations, and one file went to both paths (byte-identical, `cmp`
clean). Their §66 and §67 now carry `PROSE` headers, and §67's own claim — "~~`make value`~~ and ~~`evidence/value.jsonl`~~
do not exist" — is struck, which is the rule asserting absence and the gate printing it. Their §59 source is the broken
idiom; my §59 edit fixes it and points at their §66 rather than duplicating it. **My own §66 was dropped**: theirs is the
one with the evidence.

Final page: **39 rule(s) · 11 LANDED · 2 UNMERGED · 12 PROSE · 9 dated · 5 withdrawn/merged · 31 paths · 18 targets · 13
struck · 0 reds**, in 1.9 s. A consequence worth stating: the canonical clone now holds a law with status headers and **no
`make law-check`** until this branch merges — the gate arrives with the branch, the statuses are already where the next lane
reads them.

## Lessons

1. **A gate is only worth its lines if its own failure mode is red.** Two ways this one could have lied — a dirty tree
   and an absent law page — are exit 2, and both have tests.
2. **The escape must be printed.** `UNMERGED @ land/protect` and `~~struck~~` are only honest if the page says it used
   them; otherwise a reader cannot tell an excused rule from a checked one.
3. **A predicate over `cat-file` output is a claim about a format.** `startswith("missing")` produced a perfect green
   over 528 refs; the contradiction with the review was the only evidence it was wrong.
4. **Numbers live in the commit and the tracked page.** The queue is gitignored, so every ruling this lane made also
   went into the commit message and into `CAPACITY.md`, or it would have no history at all.

## Handoff for the next lane

Read the queue's banner first: it now states the status legend and the two escapes, and §66 states the cap correction
that §59 carried broken. If `make law-check` reds on your machine, the fix line is the answer — and a rule whose
artefact exists nowhere is a rule to delete, not to soften. Two things to know: `harness-local/` is unversioned, so a
fresh clone has no law page and the gate says NOT MEASURED (2), not green; and `land/protect` carries the capacity
clamp §60 describes, which is why that rule can pass while the tree at HEAD has no `reap`. What I would put on screen
at the start: *the law is 29 rules, 11 landed, 2 unmerged, 11 prose — and the gate reads the first line of each*.
