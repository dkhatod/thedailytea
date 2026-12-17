# MAP — the organization constitution: layers, roles, the make/script/harness rule

One owner for the vocabulary later moves answer to: standard `HEAD.md`, commands
`HOWTO-tooling.md`, change `HOWTO-change.md`, belt `TOOLBELT.md` — none restated here.

**Today at `9ee33fc8d`:** `scripts/` is flat and role-blind — 169 top-level `scripts/*.py` (170
with `__init__.py`), 92 named nowhere in `Makefile` (the rule: a script's basename, `cover.py`,
does not occur as a substring anywhere in `Makefile` — `grep -F`, comments included), subdirs
only `tests/` and `edition_reel/`; `Makefile` defines 108 targets (189 target-and-`.PHONY` lines),
10 carrying `$(KIT_GUARD)`.

## Layers

| layer | what it is | example |
|---|---|---|
| `harness/` | library + registry: `core/` primitives, `bin/` engine, facts as data (`harness.toml`, `selftest.toml`); imported, never typed; no argv, no product facts | `harness/core/proc.py` |
| `scripts/` | programs: argparse; three-state exit — **0** measured and passed · **1** red/refused · **2** NOT MEASURED; docstring first line says what it does, last says what it *cannot see*; thin `main()` over an importable function | `scripts/law_check.py` |
| `Makefile` | kit verb surface: one line per recipe, what a human/agent/CI *says*. Not logic, not a mirror of `scripts/`; kit verbs carry `$(KIT_GUARD)` = `MEMGUARD_KIT=$@` (`scripts/memguard.sh`) so the receipt names the target | `make quick` |
| CI/nightly | wall/audit layer plus the lake (`.github/workflows/` verify, nightly, audit); no second gate | `.github/workflows/nightly.yml` |
| `evidence/` | generated data and receipts, never a script — exceptions today: `evidence/tier/counts.py`, `evidence/projection/census.py`, `evidence/bombadil/seeded-defect.sh` | `evidence/reds.jsonl` |

## Roles

| role | contract | real example |
|---|---|---|
| **gate** | refuses; exit ≠ 0 on a red; a refusal test; a row in `harness/selftest.toml` | `scripts/law_check.py`, `scripts/tests/test_law_check.py` |
| **view** | prints stored data, decides nothing; views as data in `VIEWS`; an unreadable request is exit 2, never an empty green table | `scripts/view.py` (`make view ARGS=census`) |
| **probe** | research, not a gate — it never refuses; if it carries a `selftest.toml` row that row is `[[registered]]` (named, with why it is not judged), never `[[instrument]]`; a human-driven experiment gets a non-gate verb | `scripts/probes/engine_ab.py` (`make engine-ab`, `harness/selftest.toml:527` `[[registered]]`) |
| **library** | imported, never typed; no argv | `harness/core/proc.py` |
| **registry** | facts as data files | `harness/harness.toml`, `scripts/size_budgets.json` |
| **generated** | written by a tool, committed as evidence | `harness/report/report.md` |

## The decision rule, in order

1. Someone types a stable name for it (agent, owner, CI) → a **make verb**, with the recordable spelling (the receipt names the target).
2. Two or more consumers or tests import it → a **module in `harness/core/`** (or the owning package).
3. A sub-step of a gate (parity trio, rederive, `reviews --check`) → a **function call**, no target.
4. A human-driven experiment with flags (`make engine-ab`) → a **script + make verb**, declared non-gate.
5. It only prints stored data → a **row in `scripts/view.py`'s `VIEWS`** (or the lake report registry), not a script.

**Anti-patterns:** a target per script; a script nobody calls; a view per page.

## The four agent verbs

| verb | today's spelling |
|---|---|
| recon | `make find TERM=<thing>`, `make search TERM=<pattern>` |
| claim | `make lanes CLAIM="<file>" LANE=<lane>` |
| in-loop check | `make verify-changed BASE=<sha>` (and `make quick BASE=<sha>`, four stages ≤ 60 s) |
| final gate | `make land-gate` today |

The owner's names for the last two are `make check BASE=<sha>` and `make land-check BASE=<sha>`
(`FULL=1` for the whole suite) — planned and not built at `9ee33fc8d`; the `landing-floor` lane
holds the landing floor. Manager verbs are separate and off the lane card.

## Naming

`scripts/<role>_<object>.py`, or the role's subdir (`gates/`, `views/`, `probes/` — none exists
yet). The first docstring line says the role; the name says *what it is for*, not a metaphor (the
`knob` → `parameter` rename). Its test is `test_<name>.py` in `scripts/tests/`.

## Where do I put a new thing?

**"I want a new read of the reds ledger."** It only prints stored data (rule 5) → add a row to
`VIEWS` in `scripts/view.py` (name, stores, the renderer that owns the page) — not a script, not a
target; `make view ARGS=<name>` is the one read verb.

**"I want a composition experiment."** Research (rule 4) → a script beside `scripts/probes/engine_ab.py`,
a declared non-gate verb (its row in `scripts/explain_non_gates.py`, census entry checked by
`make explain ARGS=--map`); if it has a `harness/selftest.toml` row it is `[[registered]]` like
`engine_ab.py`'s, never `[[instrument]]` — it never refuses.

**"I want to see or prune stale worktrees."** `make worktrees` (`scripts/worktree_prune.py`, a
declared non-gate): the table by default, `ARGS=--dry-run` the plan, `ARGS=--apply` removes only
merged, clean, unprotected worktrees and their branches. The lander removes its own worktree and
branch after merging (`HOWTO-change.md`).
