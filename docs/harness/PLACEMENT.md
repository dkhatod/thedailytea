# Where a thing lives — repo, harness, or host

**The risk, stated by the owner:** we are building tools for *our* workflow. A competent developer who clones this repo, uses no
pi, and works alone must not inherit our scaffolding as debt. That is the line between a repo and a notebook.

## The three tests (apply in order; the first "yes" decides)

1. **Does a developer who has no agents need it to build the product correctly?** → **REPO** (tracked).
2. **Does it describe or measure how agents work?** → **HARNESS** (the pi layer: an extension/package, or the untracked
   `harness-local/`), never tracked repo paths.
3. **Is it about this machine** (worktrees, runs dir, locks, session logs)? → **HOST** (untracked, never shared).

**The tie-breaker for test 1:** *would its absence leave a green that cannot be trusted, or a red nobody can reproduce?* A missing
gate is a repo problem; a missing lane ritual is a harness problem.

## The tiers, concretely

| tier | belongs there | does **not** belong |
|---|---|---|
**REPO** (tracked) | the gates that assert the product works (`verify-*`, `verdict`, `check_sizes`, format/lint/type), the tests, `make land-gate` (re-runs that gate at a merge sha), `make impact` / `make impact-base` (what imports this, and in reverse) (any dev benefits), **`parse_guard`** and the refusal tests (they keep the gates honest), `reds.jsonl` (repo health), product docs, `AGENTS.md`, **one page** saying what a green means | briefs, lane rituals, worklogs, interviews, claims register, session mining, autonomy metrics, capacity queue, exemplars, manager docs |
**HARNESS** (pi side) | `HEAD.md`/`MANAGER.md`/`EXEMPLARS.md`/`LANE-RITUAL.md`/`WORKLOG.md`/`BRIEFS`, the claim ledger (`make lanes`), `claims`, `session`, `life`, `upkeep`, `flakes`, `deadends`, `exhibit`, `worklogs/`, `interviews.jsonl` | anything a product gate imports |
**HOST** (this machine) | `.cache/tdt-visibility`, runs dir, worktrees, capacity locks, pi session logs | anything another machine must reproduce |

**Hard rule:** a *product gate* may not import a **HARNESS** module. If a gate needs a number the harness computes, the harness
writes it to a file the gate reads — one direction only, or the repo dies when the harness does.

## The drift we already have

`lane/harness-docs` promoted 19 files into tracked `docs/harness/` — correct in intent (the law must be reviewable), wrong in
scope: `MANAGER.md`, `EXEMPLARS.md`, `WORKLOG.md`, `CLAIMS`/`SESSION`/`CAPACITY`/`AUTONOMY` are **HARNESS**. The repo-facing part is
small: *how to verify, what a green means, what our gates do not cover.* That is the page a stranger needs; the manager's notebook
is not.

## `make tier` — the audit (queued as a lane, not run by hand)

Classify every tracked `scripts/*.py`, every make target and every `docs/` page into the three tiers with the two tests above, and
print:

```
tier: repo 41 · harness 23 · host 6 · unclassified 0
  HARNESS in repo (move): scripts/life.py (events), scripts/upkeep.py (maintainability), scripts/flakes.py …
  REPO importing harness (forbidden): harness/selftest … → must read a file, not import
  docs/harness: 19 pages · repo-facing 4 (HEAD index, testing-visibility, gates, what-green-means) · harness 15
```

**A move is a proposal with a price** (files touched, imports fixed, one commit), and nothing moves without the owner's word —
because the last time we deleted first, we deleted the ruling that ordered the deletion.

## The protection rule (so the line holds without an audit)

A **new make target** must name, in its `explain` entry, the developer who benefits *without agents*; if the honest answer is
"only a lane", it is a **HARNESS** target and goes to the pi layer. And a **new tracked doc** must pass test 1 in one sentence, or
it lands untracked. *The audit finds drift; this rule prevents it.*

## Proposal mode is the default (owner ruling, 14 Dec)

`make tier` (planned) **proposes; it does not move** unless the owner names the class to execute. The last time we deleted before promoting,
we deleted the ruling that ordered the deletion — so the audit's output is a priced proposal table, and its exit code is 0 whether
or not it finds drift (a proposal that reds a gate is an execution in disguise).

What a proposal row must carry: `path · current tier · proposed tier · one-sentence test-1 verdict · files touched · import
repairs · one-commit price · reversible? (yes/no)`. The owner then says **"execute the untracked→harness class"** or
**"execute the docs split"** — one class at a time, never "clean everything".
