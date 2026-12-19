# Tier audit — priced proposal; nothing moves without a class named

**TL;DR.** 569 tracked candidates, read at entry point *and* readers: **493 repo · 76 harness · 0 host**, 95 proposals in
9 priced classes. Two edges already run the forbidden direction (`verdict → lanes_ledger`, `explain → static_delta`).

```
tier: repo 493 · harness 76 · host 0 · unclassified 0
```

Re-derive, exit 1 on disagreement: `make tier-census` (`ARGS=--table` for the breakdown), which
`make selftest` runs as a row; `table.tsv` holds one
row per candidate. Universe: tracked `scripts/**/*.py` (200) · `Makefile` targets (65) · `docs/**/*.md` (321). **host 0 is a
result, not an omission** — host is untracked by construction (`.cache`, runs, locks), so its drift sits outside these
universes (row 12).

## The 12 most consequential rows

Columns: path · tier (r=repo, h=harness, h*=host) · test-1 verdict · import repairs · price · reversible? Paths are `scripts/…`.

| # | path | tier | test-1 verdict | import repairs | price | rev |
|---|---|---|---|---|---|---|
| 1 | `lanes*.py`, `unclaimed`, `claim_kit`, 7 tests, `make lanes`, `docs/lanes.md` | r→h | No reader alone; absence breaks no green. | **1**: `verdict_base` stops importing `lanes_ledger` (row 2) | 17f 17mv, 1 gate, 1 test, 1 ptr | **no** — the base rule's meaning changes |
| 2 | `verdict_base.py` (stays repo; edge cut) | r→r | A gate's base must be reproducible by a stranger, not a ledger. | drop `import lanes_ledger`; read the harness's file, else `merge-base` | 1 file; lands with row 1 | yes |
| 3 | `docs/harness/` 15 pages + `docs/agent-context/TEMPLATE.md` | r→h | A stranger needs *how to verify*, not lane ritual. | 0; `make harness-docs` pointer table + `docs/README.md` | 16f 16mv, 1 ptr table, 1 index, 1 test | **yes** — cheapest; first |
| 4 | `static_delta.py` + its edge into `explain.py` | r→h | "Is this red mine?" is lane attribution. | 1: `explain.py` drops `from static_delta import ANSI`; constant → `explain_shapes` | 2 files, no gate | yes |
| 5 | `edition_reel/{reel,loop,scenarios,verdict_draft,verdict_server}.py`, `make reel*`, 2 tests | r→h | A stranger composes a page; ten nights is a ritual. | 0: `verdict_server ← verdict_draft`, `loop ← reel` co-move; `loop ← compose_days` legal | 11f 11mv, 4 recipes, 2 tests | yes |
| 6 | ~~`morning_review/*.py` (7), `nightly_export.py`, 4 tests~~ — **deleted** by `lane/retire-morning` on 2026-12-15 (the owner retired the morning review: good code, but no make target, no CI step and no page reached it), so their rows are gone from `table.tsv` | — | Was: a 05:30 export answers the owner's night, not a build. | — | gone: 12 rows | n/a |
| 7 | `engine_ab*.py` (5), `make engine-ab`, 1 test | r→h | An A/B producing a ruling is not a gate. | 0: `engine_ab_compose ← compose_days` | 7f 7mv, 1 recipe, 1 test | yes |
| 8 | `report.py`, `report_facts.py`, `make report`, `make scorecard`, 1 test | r→h | The harness proving itself. | 0: `report ← report_facts` whole | 5f 5mv, 2 recipes, 1 test | yes |
| 9 | `flake_hunt.py`, `flake_report.py`, `make flake-test`, `make flake-quarantine`, 1 test | r→h | Fleet-scale flake hunting; a solo flake is a named bug. | 0 — `quarantine.py` (the ledger `conftest.py` reads) **stays repo** | 5f 5mv, 2 recipes, 1 test | yes |
| 10 | `evidence.py`, `make evidence` (`evidence_plate.py` deleted by `lane/inventory`) | r→h | A lane's evidence rule (owner ruling, 14 Dec). | 0: no repo module imports it | 3f 3mv, 1 recipe | yes |
| 11 | 19 loose instruments+targets: `corpus_measure`, `harness_docs`, `pr_stack`, `make friction`, `make session-report` … (`cutout_sheet`, `fit_policies`, `fit_showcase`, `gen_utilization`, `overlays`, `picture_sheet`, `shape_sheet` and `evidence_plate` were **deleted** by `lane/inventory` on 2026-12-15, so their rows are gone from `table.tsv`) | r→h | Answers how the lane/fleet behaved, not whether the product works. | 0 outside the class | 19 one-file commits, or one named class | yes each |
| 12 | `harness/core/capacity{,_guard,_report}.py` (**outside the 3 universes**) | r→h* | The rungs are this machine's MB and cores. | 1: `memguard.sh` execs the guard by path — pin it in the same commit | 3f 3mv, 1 shell line, 1 recipe | yes, with the shell edit |

**Counted, not moved:** `edition_reel/compose_days.py` reads as reel harness, but three of its six readers (`cover`,
`page_png`, `showcase_png`) are repo instruments — moving it makes them import the harness. **repo.**

## Forbidden direction — 2 live edges (`none` would have been wrong)

A product gate may not import a harness module: the harness writes a file the gate reads, one way only.

1. **`verdict_base.py` → `import lanes_ledger`** (5 call sites). `make verdict` is the merge gate and its **base is decided
   by the claim ledger**: delete or stale the ledger and the gate answers a different question, or none. Fix: claims to one
   file; a missing file means `merge-base`.
2. **`explain.py` → `from static_delta import ANSI`** — the repo's page for a red gate imports a lane tool for a colour.

Clean: `verify_commit`, `verify_tally`, `verify_shard`, `reds`, `check_sizes`, `check_sizes_delta`, `verdict` import
`harness.core.proc` — **tracked repo infrastructure** (proc, ids, visibility lake), so repo→repo. `make selftest` reads
`harness/selftest.toml`, a data file: correct direction. 

## Keep list (load-bearing repo, one sentence each)

- **`mutation_catalogue`/`check`/`probe`/`select`/`residue` + `make mutation-score`** (the `parse_guard` family, 16 mutants):
  without it a green says the suite ran, not that it would notice — absence is a green nobody can trust.
- **`sabotage.py`, `sabotage_catalogue.py`, `make sabotage`**: the second proof — a guard never shown to fail is decoration.
- **`verdict*.py` (6) + `make verdict`**: the one block answering "should I merge this" and stating its basis.
- **`verify_{tally,shard,stages,commit}.py` + `verify-fast|full|docs|static`**: the gates; their absence is a red nobody can
  reproduce.
- **`check_sizes.py`/`check_sizes_delta.py`/`make check-sizes*`**: ceilings are mechanical or aspirational.
- **`reds.py` + `make reds` + `reds.jsonl`**: repo health that cannot be hidden — the half of "green" no harness owns.
- **`check_{doc_citations,doc_freshness,doc_headings,examples,dead_names,page_contract}.py` + `make docs-drift`**: docs and
  code kept from lying to each other.
- **`explain*.py` (4) + `make explain`**: how a stranger fixes a red gate without asking anyone.
- **`AGENTS.md`** (product contracts) + **`docs/README.md`** (topic map): the two pages a clone reads first.
- **`harness/core/proc.py` + `harness/bin/observe`**: repo infrastructure the gates import; `make test-visible` drives it.

## The four repo-facing pages — of the 19, three carry a stranger's answer

1. **`docs/harness/HOWTO-tooling.md`** → *how to verify*: which command proves what, that `check_sizes --changed HEAD` is a
   **vacuous green**, and that a red you meet is yours until proven otherwise.
2. **`docs/harness/TOOLBELT.md`** → *what a green means*: three states and one refusal (green/red/unknown/refused), "a zero is
   a question, never a verdict". Doubt: the body is a lane contract; the repo part is that vocabulary.
3. **`docs/harness/FRAMEWORK.md` §4** → *what the gates do not cover*: clause 4, "discloses its blindness — one sentence a
   stranger can act on". Doubt: extract §4, do not move the page.
4. **`docs/adr/README.md`** → *where the ADRs live*: 231 decisions routed by the question you ask. **Already repo,
   already outside the 19** — finding: `PLACEMENT.md`'s illustrative `repo-facing 4` counts `docs/testing-visibility.md`, which
   is outside `docs/harness/` either way. Honest split: **repo 3 · harness 16 in the 19**, not 4 · 15.

## Doubt, stated (a forced verdict is worse)

`evidence_plate.py` — deleted by `lane/inventory` (2026-12-15); this doubt is closed by the delete, not by a verdict.
`docs/archive/` (11) — repo, untested, absence breaks no green: cheapest untrack candidate, but that is an owner's word.
`peak.py` + `make mem-map` — repo (price a run) or host (the cap)? Filed repo; row 12 has the machine policy.

**Not done, plainly:** nothing moved, renamed, deleted or untracked; no gate edited; `make tier` is not a target. Basis: static read of `origin/land/queue3 @ 2939cb42c`. A shipped `make tier` needs the `explain` entry its own rule demands, and must exit 0 on drift.
