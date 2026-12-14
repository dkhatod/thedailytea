# 0189 — The harness is a package, discovered by data, with a measured shape

- **Status:** Proposed (staged; stage 0 is additive and lands with PR #126)
- **Date:** 2026-12-13
- **Supersedes:** nothing. Extends [0163 the harness reports on itself] and ADR 0088's
  "choices are data, procedures are code" from the composition engine to the harness.
- **Owner:** harness

## Context, measured on 13 Dec

The harness grew faster than its structure, and every number below is a symptom of one cause: there
is no single place that owns a *primitive*, and no way to *add* a thing without editing a shared
file.

| measurement | value | what it costs |
|---|---|---|
| tooling roots | `scripts/` (30 modules) + `harness/bin/tdt_test_visibility/` (40) | two vocabularies for the same jobs |
| `scripts/*.py` importing `scripts/*.py` | **0** | reuse is impossible by construction; `scripts/` is not a package |
| files calling `subprocess.run` | **20** | 20 opinions on timeouts, env, and exit codes |
| files hashing a file for restore | **11** | the "prove restore" rule, re-implemented |
| files parsing nodeids/failure ids | **21** | the identity model of a test, re-implemented |
| `harness-local/agent-workflow/evidence/` dirs | **401** | unbounded scratch, no prune, no owner |
| hand-edited package `__init__` merging report specs | 1 file, 3 lanes contended it in one night | a write conflict per new report |

Three lanes wrote three mutation runners this week, each with its own apply/restore/hash logic; one
of the pre-existing ones (`scripts/mutation_check.py`) was better and went unnoticed. That is not a
lane failure. It is what a structure with no index does to a fast team.

## Decision

**1. One tooling root, one import surface.** `harness/` becomes an installed package with
`[project.scripts]` entry points (`tdt-check-sizes`, `tdt-observe`, `tdt-mutate`, …).
`scripts/` keeps only *product-data producers* (faces, corpus, fonts, measurements) and everything
else moves under `harness/`. Both directories stay import-clean; `scripts/` gains `__init__.py`
under stage 1 so a tool may import another.

**2. Three layers, enforced, not documented.** `import-linter` contracts, one per edge:

```
harness/core/        primitives; imports nothing from the layers
  proc.py            run a command: timeout, env, cwd, input, text/bytes, exit contract, S603/S607 in one place
  ids.py             nodeid / failure id parsing and normalisation, both runners
  restore.py         hash-guarded file mutation and restore (used by mutation + sabotage + drills)
  dbclone.py         clone/drop a test database, `WITH (FORCE)`, leftover GC
  lake.py            the DuckDB client and schema
harness/checks/      the gates: sizes, citations, dead names, secrecy, knobs, shape
harness/visibility/  ingest, snapshots, reports, selector, agent routes
harness/mutation/    the manifest of recreated defects + the engine (mutation_check, sabotage)
harness/tools/       entry points that only compose the above
```

A primitive lives in exactly one file. `harness/core/` importing from a layer is a gate failure, so
the core cannot quietly become a service locator.

**3. Discovery over registration.** No hand-edited list may be the only way to add a report, check,
mutation, or drill. Adding one is **one new file** that declares its spec:

```python
# harness/visibility/reports_sql/quality.py
SPEC = ReportSpec(name="release-ledger", sql=..., columns=..., empty_note=...)
```

The package scans for `SPEC`/`CHECK`/`MUTANT_SOURCE` on import; the human-written `__init__` merge
disappears. This is the rule that pays for itself the same night it lands: three lanes edited one
registry file, and a wholesale rewrite by any of them would have silently dropped the other two.

**4. Structure is a measured property with a ratchet.** A `repo-shape` report and
`harness/tests/test_shape.py` compute, from the import graph and the lake, not from taste:

- fan-in / fan-out per module, and cycles (import-linter already knows how to find these);
- modules with **no importer** (dead) — `check_dead_names.py` already names dead symbols; this adds
  dead *modules*;
- duplicate blocks above a threshold (pylint `R0801`), ranked by distance: same file < same package
  < across packages;
- **primitive duplication**: for each declared primitive, the number of files implementing it.
  Target 1. This is the ratchet that keeps stage 1 from decaying;
- **hand-maintained registries**: target 0. A list that a lane must edit to add a thing is a
  conflict generator, and conflicts between parallel lanes are the workflow's real cost.

**5. Lanes get a namespace, because they are a first-class consumer.** Scratch and evidence live in
`harness-local/lanes/<lane>/` (gitignored), never in `/tmp` (unowned, invisible) and never in
`agent-workflow/evidence/` (401 dirs, no owner). `make lane-gc` prunes namespaces older than seven
days and prints what it kept and why. A lane's report path is its namespace, so the manager can find
the evidence a week later instead of trusting a transcript.

## The judge

Structure is not done when it looks tidy. It is done when these four are observed:

1. **The add-one-thing test.** A report, a check, or a mutation is added as one new file, with zero
   edits to any existing file; `--list` shows it; every gate stays green. Run it as a test, not as a
   demo: the stage-0 test `test_adding_a_report_touches_one_file` creates a temp module,
   reloads the registry, and asserts the file count of changed paths is one.
2. **Primitive duplication count = 1** for each of the five primitives, held by the ratchet.
3. **Zero conflict-capable registries**, counted mechanically (`grep` for a literal dict of specs in
   a package `__init__`), so the next three-lane night cannot collide.
4. **`repo-shape --since 30d`** shows the shape moving in the right direction on real churn: the
   ten most-churned modules, their fan-in, and whether any of them is above the size ceiling.

## Staging (each stage is revertable on its own)

- **Stage 0 — additive, the only stage in PR #126.** A shape test (primitives, registries, fan-in,
  cycles) + a `repo-shape` report + `make lane-gc`. No file moves, no renames, no behaviour change,
  and it may report a unification it thinks wise without blocking a merge on it. It
  freezes today's duplication as a number so stage 1 can be proved to reduce it.
- **Stage 1 — core extraction.** `harness/core/{proc,ids,restore,dbclone}.py`, and the 20+21+11
  call sites repointed. Mechanical, one PR, import-linter contract added at the same time.
- **Stage 2 — discovery.** `SPEC`-based report and check registries; delete the hand-edited merges.
- **Stage 3 — entry points and `scripts/` clean-up.** `[project.scripts]`, and move the
  non-data-producer scripts under `harness/`.
- **Stage 4 — lanes namespace** (can land any time after stage 0).

## What this is not

- Not a plugin framework. No dynamic loading of third-party code, no entry-point ecosystem, no
  versioned plugin SDK. Discovery is `pkgutil` over our own package — a `for` loop, not an
  architecture.
- Not a package rename or a publishable distribution. The name stays `thedailytea`; `[project.scripts]`
  is the only new surface.
- Not a rewrite of the visibility lake — and `lake.py` does not move to `harness/core/` unchanged.
  Measured on 13 Dec 2026, it has seven module-level sibling imports from `harness/bin/tdt_test_visibility/`
  (`common`, `coverage_collect`, `federation`, `lake_churn`, `lake_ingest`, `runner_common`, `route_map`),
  and `route_map` is the library's one edge into the product app (`app.config`, `app.main`). Stage 1 is
  therefore the core extraction of what the lake *stands on*; the lake itself moves once those primitives
  exist and that edge is declared in a gate rather than a paragraph.

## Provisional

Stage 1's split of `scripts/` into "product-data producers" versus "harness tools" is a judgement
about intent, not a fact. If a moved tool turns out to produce data the product ships (a face, a
token, a measurement), it moves back and the ADR gains the reason.
