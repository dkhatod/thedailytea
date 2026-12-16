# HOWTO-tooling — the commands, the reds, the reads

Moved verbatim from `HEAD.md` on 2026-12-14 (the 8.8 KB split). `HEAD.md` is still the
law; this is the detail it points at.

**A throwaway worktree is `git coworktree add --detach`.** `AGENTS.md` mandates the wrapper for every
worktree; a brief that says plain `git worktree add` costs 200 MB of copy and contradicts the house rule.
The wrapper takes the same options.

**`check_sizes --changed HEAD` is vacuously green — never quote it as proof.** It compares the tree to
itself, prints `green (vacuous: nothing changed)`, and certifies nothing. The meaningful form is
`--changed <integration-ref>` (e.g. `origin/main`). The same trap in other tools: any check whose base
defaults to `HEAD`.

**Price a run before you start it.** **will this run kill the machine?** `make cost CMD='pytest …' ARGS='--cap <MB>'` answers fits / “would be killed at N MB” / unknown, before you pay it. `make explain` prints this line first for
the same reason: a killed run is a lost run, and the peak memory of every file is already in the lake.

**A baseline capture is not a failure.** A command you *expect* to red must be run as
`cmd || echo "BASELINE_RED exit=$?"` so its exit code lands in the log as a datum. A background job that
reports "failed (exit 2)" for the red you are quoting costs a triage pass and looks like a lane failure.

**A red you meet is yours until you prove it is not.** Attribute it with a base worktree (one command),
and if it is pre-existing *and* cheap, fix it — a branch that leaves the base red is a branch the next
person pays for. Say which it was: introduced, pre-existing, or fixed.

**Every search excludes `.venv`, `node_modules`, `.git` and `.cache`.** One lane was killed by a
watchdog after a repo-wide command ran 45 minutes: a search that takes minutes is a harness defect,
not diligence. `git grep` first — tracked files only, and the fastest of them.

## Searching without hanging the machine — the invariant, not the tool

**The invariant, whatever your harness is:** never walk the machine's bulk to answer a code question, never depend on a
search that silently skips ignored paths, and never wait more than a few seconds on a query without telling someone. The
*how* is yours — a fuzzy search, an agentic search, `rg`, `git grep`, an LSP, or a language model over the tree are all
legitimate answers to the same problem. Be considerate of the next reader, not loyal to a command.

**Why the rule exists** (measured 14 Dec, so you can recognise the accident): a `grep -ril` across six lane worktrees hung
a lane for minutes — each worktree carries `harness-local/` (32 GB of evidence), `.venv` (806 MB) and `node_modules`
(478 MB). Meanwhile `harness-local/` is gitignored, so a *root-level* `rg` returned **nothing in 0.2 s** for a phrase that
lives in `docs/harness/HEAD.md`: a silent miss, which is worse than a slow hit. The repo now ships a `.ignore` that re-includes
`briefs/`, `recon/` and the workflow's own `*.md` while excluding `evidence/`, `scratch/`, `runs/`, `*.jsonl`,
`node_modules`, `.venv`, `.svelte-kit` and binaries; measured after: **0.42 s, law found, evidence untouched.**

**What to do in practice, in order of preference:** (1) a named path — anything you name is searched, ignore rules or not;
(2) fuzzy/semantic search if your harness has one, because for "where is this idea handled" it beats exact matching and
costs one call; (3) `rg` with the repo's `.ignore`, adding `--max-filesize 2M -j 8` for exploratory queries; (4) `git grep`
when you only want tracked content. **If a search runs long, kill it and record it** in your work log §5 — a slow query is
a fact about the tree, and "the tool I wanted did not exist" is exactly the input the next brief needs.

## Where the material is — five lines, because three blind lanes each paid to rediscover them

Machine-readable **printed issues** are *not* in `corpus/`. They are the compose cache:
`harness-local/cache/compose/<hash>/<day>-a4.json` and `-phone.json` (~12 GB, ~600 issues; each holds the solved page
the renderer drew, and it is the only machine-readable edition on this machine). `harness-local/review/edition-*` holds
**PNGs only** — a screenshot, not data.

| directory | what it holds |
|---|---|
`harness-local/corpus/nightly/` | **candidate pools**, five consecutive mornings for one reader — items offered, *not* printed |
`harness-local/corpus/measured/`, `real/` | the same days after fetch/repair — still pools, with typed shapes filled |
`harness-local/corpus/grab/` | raw plugin output, per-plugin shaped |
`harness-local/cache/compose/` | **printed issues** (the only machine-readable editions) |

`harness-local/corpus/INVENTORY.md` counts items per file, so it answers *"how big is this pool"* and **not** *"which
directory is a pool"* — it is hand-maintained and untracked (gitignored with all of `harness-local/`), so it is a map of
*this* machine. Measured 16 Dec: three blind lanes spent 10–20 minutes each finding the table above.
