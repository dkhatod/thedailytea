# The harness audit — one bar, four verdicts, taken at `514c5eba6`

**This page is a snapshot, not a count.** It was the audit of the tree at `514c5eba6` (9 commits,
later reverted and restored with the six rows it had missed). The number of targets, the number of
declared non-gates and the size of the deletion queue are **`make explain`'s last three lines and
no one else's** — this page carried a copy of those three numbers and was wrong on all three within
a week of being written, which is the duplication it now drops. What survives here is the part
`make explain` cannot print: the **verdict per target** and the reason for it.

Owner ruling: **mediocre bloat is not worth maintaining** (`MANAGER.md` §"The bar every harness part
must clear"). A target stays only if it **computes** a fact bash cannot, **refuses** something bash
would not, or **writes a record** that outlives the run — *and* names a **second reader** and an
**invoker**. Every cell below comes from the tree, not from opinion:

- `record` / `readers` / `invoker` are `scripts/explain_targets.py:PROVENANCE`, printed by
  `make explain` and re-derived by `scripts/tests/test_explain_provenance.py` (a `manual` claim the
  tree contradicts is a red there).
- `receipts` is the count of rows in the run ledger
  (`.cache/tdt-visibility/runs/receipts.jsonl`, 85 rows) whose `cmd` names the target — "never" is
  not "unused", it is *no run recorded*, and that is what the column says.
- `readers` counts code that consumes the record or answer; a target's own module and its own tests
  never count, because a tool that only reads itself is the case the bar exists to refuse.

Verdicts: **KEEP** (clears the bar) · **FIX** (intends to refuse or record and does not) · **DEMOTE**
(documentation keeps the one line; the target is deleted) · **DELETE** (nothing bash cannot do, no
reader, no invoker).

## The census, before and after this lane

Cut, because it was a second owner of a number that moves. It read `make targets | 59 | **58**` and
`deletion queue … **18, printed**`; `make explain` printed `65 targets` and `DELETION QUEUE (24)` on
the tree that restored this page. Run `make explain` and read its census line — the same three
facts, re-derived on every run instead of remembered here. The verdicts below are this lane's
judgement at `514c5eba6`, and a target added since is `NOT YET AUDITED` in that line, not an error
in this page.

## The table this lane audited (58 rows, at `514c5eba6`)

| target | computes/refuses/records | record | readers | invoker | receipts | verdict | why |
|---|---|---|---|---|---|---|---|
| `briefs-lint` | computes | none | 0 | manual | never | **KEEP** | refuses a brief with no marker (exit 2 when it measured nothing) |
| `capacity-report` | computes | none | 0 | manual | never | **FIX** | printed `—` in every cpu_s column and exited 0; now exit 2 NOT MEASURED (this lane) |
| `check-sizes` | refuses | none | 3 | gate:verify-static | never | **KEEP** | refuses an over-budget file; a stage of verify-static |
| `check-sizes-changed` | refuses | none | 2 | gate:verify-static | never | **KEEP** | asks whose files these are; stage of verify-static |
| `check-sizes-delta` | computes | none | 1 | manual | never | **KEEP** | refuses a base that would report another lane's work |
| `concepts` | computes+records | docs/concepts.md | 2 | manual | 1 | **KEEP** | records docs/concepts.md; the staleness test in scripts/tests is its reader — the brief's DELETE list is wrong here |
| `cost` | computes+refuses | none | 2 | ci:nightly.yml | never | **KEEP** | computes per-file cost and refuses an unpriced spec |
| `cover` | computes+records | evidence/page-coverage | 1 | manual | never | **KEEP** | records the page-coverage evidence |
| `defect-replay` | computes | none | 0 | manual | never | **FIX** | prints GREEN while a defect is unmeasured (exit 0) — same family as capacity-report; not fixed here: it needs a corpus, not a probe |
| `dev-api` | computes | none | 0 | manual | never | **KEEP** | the product's own entry point — a person is the invoker |
| `dev-web` | computes | none | 0 | manual | never | **KEEP** | the product's own entry point — a person is the invoker |
| `dev-worker` | computes | none | 0 | manual | never | **KEEP** | the product's own entry point — a person is the invoker |
| `docs` | computes+records | openapi.json + frontend client | 0 | alias:docs-openapi,docs-validate | never | **KEEP** | alias: regenerates openapi + client, then docs-validate |
| `docs-drift` | refuses | none | 1 | ci:verify.yml | 3 | **KEEP** | refuses an uncommitted regeneration; CI, 3 receipts |
| `docs-openapi` | refuses+records | openapi.json, frontend client | 2 | gate:docs | never | **KEEP** | records openapi.json + the TS client |
| `docs-validate` | refuses | none | 1 | gate:docs | never | **KEEP** | refuses a starter that does not validate |
| `drills` | refuses | none | 0 | ci:nightly.yml | never | **KEEP** | refuses a fallen-back path; CI nightly |
| `engine-ab` | computes+records | evidence/engine-ab | 1 | manual | never | **KEEP** | records the A/B evidence |
| `explain` | computes+refuses | none | 0 | manual | never | **KEEP** | records the gate catalogue; the answer to 'what is this red for' |
| `faces` | computes+records | frontend assets | 0 | manual | never | **KEEP** | records the exported font/face assets |
| `faces-check` | refuses | none | 1 | gate:verify-fast | never | **KEEP** | refuses a face that is not exported; stage of verify-fast |
| `find` | computes | none | 1 | manual | 2 | **KEEP** | computes the concept index lookup; 2 receipts |
| `flake-quarantine` | computes+records | harness/quarantine.toml | 1 | manual | never | **KEEP** | records harness/quarantine.toml and refuses an expired entry |
| `flake-test` | refuses | none | 1 | ci:nightly.yml | never | **KEEP** | refuses a hunt that measured nothing (bare = --selftest); CI |
| `friction` | computes+records | the shared inbox record | 0 | manual | never | **KEEP** | records the INSERT-only inbox; the one path a lane files feedback |
| `instruments` | refuses | none | 1 | ci:nightly.yml | never | **KEEP** | refuses: an instrument that answers a malformed input fails the check; new, supersedes mem-map |
| `judge` | computes+refuses+records | evidence/judge | 1 | ci:nightly.yml | never | **KEEP** | records evidence/judge; CI nightly |
| `lanes` | computes+refuses+records | the lane ledger (git-common-dir/tea-lanes) | 3 | ci:nightly.yml | 2 | **KEEP** | records the lane ledger; 2 receipts, CI |
| `mttc` | computes | none | 1 | manual | never | **KEEP** | refuses an unmeasured lake (exit 2) |
| `who` | computes | none | 0 | manual | never | **DEMOTE** | joined six indexes (origin, producer, contract, client, renderer, asserter, importers, gates); no invoker, no reader, no receipt ever — retired to `git grep -n '<fact>'` + `make find TERM=` in this lane |
| `mem-map` | computes+records | `.cache/tdt-visibility/memory.jsonl` | 1 | manual | never | **DEMOTE** | a cap-and-a-name wrapper over `scripts/mem_profile.py`, which `scripts/cost.py` imports directly; the module stays, the target went |
| `mutation-score` | computes+records | evidence/mutation | 0 | manual | never | **KEEP** | computes mutation share; feeds test-value |
| `page-end` | computes | none | 0 | manual | never | **KEEP** | computes the end-page facts for cover |
| `pr-stack` | computes+records | the three review branches | 0 | manual | never | **KEEP** | records the three review branches; refuses an unnamed path |
| `reel` | computes+records | evidence/reel | 0 | manual | never | **KEEP** | records the reel evidence |
| `reel-serve` | computes | none | 0 | manual | never | **KEEP** | prepares the reel |
| `reel-tests` | refuses | none | 0 | gate:verify-fast | never | **KEEP** | stage of verify-fast |
| `reel-warm` | computes | none | 0 | manual | never | **KEEP** | prepares the reel |
| `report` | computes+refuses+records | evidence/report.md + receipts | 2 | ci:nightly.yml | 3 | **KEEP** | records evidence/report.md and refuses drift (--check); 3 receipts |
| `sabotage` | refuses | none | 0 | ci:nightly.yml | never | **KEEP** | refuses a guard that survives its mutation; CI nightly runs it (nightly.yml:701) — the brief's DELETE list is wrong here |
| `setup` | computes+refuses | none | 0 | ci:verify.yml | never | **KEEP** | the clone's first command; CI |
| `setup-browsers` | computes | none | 0 | manual | never | **KEEP** | provisions Playwright browsers; the CI e2e step's prerequisite |
| `setup-check` | computes+refuses | none | 1 | gate:setup | never | **KEEP** | refuses a broken venv/node pair; prereq of setup |
| `test-env-stripped` | refuses | none | 1 | ci:verify.yml | never | **KEEP** | refuses a suite that only passes with the dev env; CI |
| `test-health` | computes | none | 0 | manual | never | **KEEP** | one answer per failing test; feeds report |
| `test-value` | computes+records | evidence/test-value | 1 | manual | never | **KEEP** | computes four signals per test and refuses an unmeasured one |
| `test-visible` | computes | none | 1 | manual | never | **KEEP** | computes which tests are invisible to CI |
| `tests` | computes+refuses+records | receipt + lake run row | 3 | ci:verify.yml | 53 | **KEEP** | records a lake run row + receipt and refuses a red; 48 receipts, CI |
| `verdict` | refuses | none | 2 | ci:verify.yml | 4 | **KEEP** | computes (SAFE/NOT SAFE/UNKNOWN over the lake) and refuses UNKNOWN; 4 receipts |
| `verify-commit` | computes+refuses | none | 1 | gate:verify-full | never | **KEEP** | refuses a commit that is not verify-full's tree |
| `verify-docs` | refuses+records | receipt | 1 | ci:verify.yml | never | **KEEP** | records a receipt + refuses doc drift; CI |
| `verify-fast` | refuses+records | receipt + lake run row | 4 | ci:verify.yml | never | **KEEP** | computes (stages + suite) and refuses; CI |
| `verify-full` | refuses+records | receipt + lake run row | 2 | ci:nightly.yml | never | **KEEP** | the integration revision gate; CI nightly |
| `verify-static` | refuses+records | receipt | 2 | gate:verify-fast | 3 | **KEEP** | computes (7 linters) and refuses; a stage of verify-fast, 3 receipts |
| `verify-static-changed` | computes | none | 2 | manual | never | **KEEP** | refuses a scope that is not this branch's; named by verify-static's fix line |
| `verify-static-delta` | computes | none | 2 | manual | never | **KEEP** | refuses a non-ancestor base (the 1084f1eaa rule) |
| `verify-tally` | computes | none | 1 | manual | never | **KEEP** | computes (owners of a test) and refuses an unowned change |
| `visibility-ingest` | computes+records | the visibility lake | 1 | manual | never | **KEEP** | records the lake |
| `visibility-report` | computes | none | 0 | manual | never | **KEEP** | prints the visibility answer; feeds report |
| `warm-compose` | refuses | none | 2 | gate:verify-fast | never | **KEEP** | prepares compose; stage of verify-fast and verify-tally |

## The four verdicts, counted

- **KEEP 56** — every gate and every oracle with a reader or an invoker; each row's last column says
  which fact it computes.
- **FIX 2** — `capacity-report` (fixed in this lane: exit 2 + `NOT MEASURED` when no row carries
  `cpu_s`) and `defect-replay` (prints GREEN while a defect is unmeasured; needs a corpus, not a
  probe, so it is recorded here for its owner rather than half-fixed).
- **DEMOTE 2 (executed)** — `who` (520-line module + 519-line test, zero invokers, zero readers, no
  receipt ever) and `mem-map` (a wrapper around a module `cost.py` already imports). The
  blast radius is `git diff --stat`: 23 files, +278/−749.
- **DELETE 0** — the brief's likely-DELETE list did not survive contact with the tree: `sabotage` is
  run by `nightly.yml:701`, `concepts` is read by the staleness test in `scripts/tests/`. Evidence
  overrode the list, which is what the list was for.

## What the two mechanisms changed about the census

1. `make explain` now prints, per target, `record` / `readers` / `invoker`, and a final
   `DELETION QUEUE (n)`. That `n` is the honest price of the bar — the targets nothing runs and
   nothing reads *at the moment you ask* — so it lives in `make explain` and not in this page: it was
   `18` when this audit ran and `24` on the tree that restored it, because five of the six rows this
   audit missed (`evidence`, `reds`, `scorecard`, `selftest`, `session-report`) are `manual` with 0
   readers, and `life` landed after them (`18 + 5 + 1 = 24`). Retiring them is the owner's call, and
   some (`concepts`, `dev-*`) may be kept for a reason the count cannot see — a person.
2. `make instruments` runs every declared instrument once on a malformed input and fails when one
   answers instead of refusing. Proven red before green: on the receipts-without-`cpu_s` fixture it
   printed `capacity-report ACCEPTED exit 0`; after the fix, 3 of 3 probes refuse, exit 0.

## Claims this table does not make

- **The two other confirmed FIX rows of the brief, `reds` and `scorecard`, are not targets in this
  tree.** Neither is in the Makefile at `27c2b20dc`; they live on `lane/green-base` (wt-green3,
  `75b570e3d`) and `lane/scorecard` (wt-review, `cbf33e60f`). Their FIX belongs to those lanes, and
  the *defect family* is what this lane mechanised instead: a page whose headline measure is absent
  must exit 2, and `make instruments` is the script that finds the next one in 90 seconds.
- `readers` is declared, not counted: a mechanical count would count prose, and prose is the lie
  this field exists to prevent. What *is* re-derived is every `manual` claim (a target a workflow or
  a recipe invokes may not say `manual`) and every `ci:<workflow>` name.
- The receipts column is 85 rows from one clone: absence here means "no recorded run", never "not
  run".
