# --- The kit, as one receipt line (scripts/memguard.sh) ---
# MEASURED BEFORE THIS: `receipts.jsonl` held 92 rows and **0** named `make quick`, `make selftest`,
# `make lane-start`, `make law-check`, `make log-lint`, `make harness-docs` or `make lanes CLAIM=`.
# The recorder ran and never saw a kit verb, so "are lanes using the toolbelt, and when" was an
# attestation read by hand. One variable in front of each kit recipe fixes that, and
# `MEMGUARD_KIT=$@` means the row carries the target make actually ran -- not a second string that
# survives a rename or a copy-paste that makes two verbs report one name. It is NOT
# `TDT_`-prefixed: `backend/app/config.py` refuses any unknown `TDT_` name, and the guard's child
# builds `Settings` (16 Dec: the old TDT_-prefixed spelling made the gate's suite stage
# uncollectable for every lane).
# The caps are the kit's own budgets, not a suite's: `quick` is <= 60 s, `selftest` 90 s, and the
# rest answer in seconds. The timeout is a backstop for a hung tool, not a measurement.
# The eighth guarded verb is the **gate**, and it is the one whose own cost passes these caps: a
# measured suite peaks at 2 053 MB and runs for minutes, so `verify-fast` raises both for its recipe
# alone. Target-specific, because a shared bump would put the suite's 6 GB in front of `make quick`
# -- and a guard that kills a green gate at 137 is worse than the row it was added to write.
# `test_kit_receipts.py` reds if a recipe loses the guard; `test_memguard.py` proves the row.
KIT_CAP ?= 2048
KIT_TIMEOUT ?= 300
KIT_GUARD = MEMGUARD_KIT=$@ sh scripts/memguard.sh $(KIT_CAP) $(KIT_TIMEOUT)
verify-fast: KIT_CAP := 6144
verify-fast: KIT_TIMEOUT := 2400

# --- Setup (README.md, Setup) ---
# setup.sh bootstraps uv if missing, then runs scripts/setup.py.
# Non-interactive: make setup ARGS="--db cloud --test-db skip"
.PHONY: setup setup-check
setup:
	bash scripts/setup.sh $(ARGS)

setup-check:
	bash scripts/setup.sh --check

# --- Local dev servers (README.md, Setup) ---
# Ports come from .env (API_PORT, WEB_PORT); defaults 8000/5173.
API_PORT := $(or $(shell sed -n 's/^API_PORT=//p' .env 2>/dev/null),8000)
WEB_PORT := $(or $(shell sed -n 's/^WEB_PORT=//p' .env 2>/dev/null),5173)

.PHONY: dev-api dev-web dev-worker
dev-api:
	uv run uvicorn app.main:create_app --factory --reload --port $(API_PORT)

dev-web:
	cd frontend && npm run dev

dev-worker:
	RUN_WORKER=1 uv run python -m app.worker

# --- The faces (§8: every face is a style row) ---
# A build step, not a hand run: the cuts and their width tables, then the reader's sheet.
# `faces-check` proves the committed files are the ones the style's rows state, offline;
# `FACES_WRITE=1 make faces-check` rebuilds them first, then checks them.
.PHONY: faces-check
faces-check:
	$(if $(FACES_WRITE),uv run python scripts/instance_curated_fonts.py && )uv run python scripts/instance_curated_fonts.py --check
	$(if $(FACES_WRITE),uv run python scripts/export_faces.py && )uv run python scripts/export_faces.py --check

# --- The DDL in docs/schema.md, from the live database (scripts/gen_schema_doc.py; ADR-0004) ---
# Bare, it rewrites the block between the `GENERATED-DDL` markers; `ARGS=--check` compares and
# exits 1 on drift. It needs a migrated database and prints a skip, exit 0, without one.
.PHONY: schema-doc
schema-doc:
	uv run python scripts/gen_schema_doc.py $(ARGS)

# --- Verification (§13 CI gates) ---
.PHONY: verify-fast verify-full verify-docs setup-browsers
setup-browsers:
	cd frontend && npm run test:e2e:install

# The ceilings are a gate, not a style note: no file may grow past its recorded budget, and a new
# file starts at its ceiling. A file already over a ceiling at its recorded budget is named debt, not
# a failure (docs/decisions.md rule 4). Generated code and dev-only experiments are exempt by name in
# scripts/check_sizes.py.
check-sizes:
	uv run python scripts/check_sizes.py

# The perf gate: the measured eval snapshot (harness/perf/eval.json) against the committed
# baseline pin (scripts/perf_baseline.json), JSON vs JSON, ~0.05 s, CI-safe (no database). Red
# names the family share or the journey numbers; exit 2 is NOT MEASURED / NOT COMPARABLE (a
# re-frozen pool is a new baseline, never a green comparison). `--write` records lower values
# only; a raise needs {reason, owner, expiry} in scripts/perf_raise_reasons.json. The loop and
# its limits are docs/harness/PERF.md; `make explain ARGS=check-perf` says the same to a stranger.
.PHONY: check-perf
check-perf:
	uv run python scripts/check_perf.py $(ARGS)

# An unmarked prose comment is dead weight unless it is a tool pragma or proves a constraint we
# cannot change: `# why: <reason> · <owner or ADR>` (frontend `// why: ...`). One pin row per area
# in `scripts/comment_pins.json` (backend/scripts/harness/evidence/frontend/other) that may only
# fall; `--write` refuses a raise, and the changed form reds the line a lane added. The pragma
# allow-list and the marker regex are in `scripts/check_comments.py`'s docstring. ARGS=--report
# prints the counts and the ten worst files; ARGS='--write --area backend' records a sweep's
# lower row.
check-comments:
	uv run python scripts/check_comments.py $(ARGS)

# A lane's own size answer: did the files *I* touched grow past budget? Two labelled lines: the
# files this change grew (its verdict), then the branch's counts as debt that never enters the exit
# code. "Yours" is `--base` if you pass one, else the sha your claim recorded, else the upstream
# merge-base (`scripts/base_refusal.py::start_sha()`, the owner of "my base"). BASE=<sha> names
# it on the command line; a bare run passes no guessed ref. Never add it to `verify-static`: the
# PR gate must still see the whole tree. With no base and nothing uncommitted the tool refuses and
# exits 2 rather than print a green it did not earn: it measured nothing, so a lane has no verdict.
check-sizes-changed:
	uv run python scripts/check_sizes.py --changed $(if $(filter command line,$(origin BASE)),'$(BASE)',) $(if $(filter command line,$(origin BASE)),--base '$(BASE)',)

# A lane's number as a table, without the gate: for the changed files only, `now N  budget B
# ceiling 700  (grown by D since BASE)`. A reader over `check_sizes.py`'s rules, not a second
# opinion, and never in `verify-static`. Exit 0 at or under budget - including a file already
# over budget at BASE and not grown, which prints `debt, unchanged` and is the reason it exists -
# 1 grown past budget or outside every scope, 2 nothing to compare. `make explain
# ARGS=check-sizes-delta` says the same to a stranger.
check-sizes-delta:
	uv run python scripts/check_sizes_delta.py $(CALLER_BASE_ARG)

# The maintainability ranking: headroom, churn, fan-in, owners, test contact, and a forecast that
# prints `no trend` rather than a slope a second commit cannot prove - plus the orphan proposals.
# A reader, not a gate (its answer is the table, not its exit code: `make explain ARGS=upkeep`).
# `ARGS=--json` is the same page as data, for a lane's maintainability line. About 2 s.
.PHONY: upkeep
upkeep:
	uv run python scripts/upkeep.py $(ARGS)

# --- What runs what: the states of reachability, one per module (scripts/reachable.py) ---
# `live` is reachable from a root a gate, CI or nightly job runs; `manual` is a make target or a
# registry row and nothing else, kept with a reason and an expiry in `scripts/reachable_pins.json`;
# `one-shot` is a document telling a human to run it and nothing else reaching it, kept with a
# reason and an expiry like `manual`; `orphan` is nothing at all - the deletion queue. An edge is an
# AST import or a command line a launcher runs (identified by its origin, not its name), so a name
# in a docstring cannot bless a dead module. A reader here; its `--check` is the gate and it rides
# `verify-static` (measured 16 Dec: 1.6 s including `uv run`, whole-tree, no test run).
.PHONY: reachable
reachable:
	uv run python scripts/reachable.py $(ARGS)

# The lane's own base is the sha your lane started from, never a guessed ref. No target carries a
# default origin/main: a recipe passes BASE=<ref> only when a caller names it on the command line
# (`CALLER_BASE_ARG`), and with no BASE the scripts resolve through `scripts/base_refusal.py::
# start_sha()` (merge-base HEAD @{upstream}) or refuse exit 2 with `pass BASE=<sha>`.
CALLER_BASE_ARG = $(if $(filter command line,$(origin BASE)),--base '$(BASE)')
verify-docs:
	uv run harness/bin/harness.py check --fail-on-seam $(CALLER_BASE_ARG)
	uv run harness/bin/harness.py scrub
	uv run python scripts/check_doc_citations.py
	uv run python scripts/adr_index.py --check
	uv run python scripts/harness_docs.py
	uv run python scripts/vocab.py
	uv run pytest harness/tests -q --durations=10

# The edition reel owns its falsifiers; they run with the other fast tests so a
# future lane cannot change the diff or verdict boundary unnoticed.
# `$(MK)` is `$(MAKE)` under another name, deliberately: GNU make executes any recipe line
# containing the literal `$(MAKE)` even under `-n`, so `make -n verify-fast` used to RUN the gate
# (measured 15 Dec: a 2m33s "dry run" that started verify_stages.py and built real compose bundles).
MK := $(MAKE)
export REEL_TESTS := scripts/edition_reel/tests
# The scripts' own tests: the gates' instruments, the tier tally, the refetch policy. They were in
# no gate until gate NX1 (`make verify-fast` never named this directory), so a change to a
# script's boundary could land unmeasured. 52 tests in 6 s on 1 Dec 2026.
export SCRIPTS_TESTS := scripts/tests

# The station's real-day bundles cost 334 s cold and 104 s warm (measured 18 Dec 2026 at load
# 12; the plan cache loads warm in 6.6 s for 30 days): warm the shared compose cache once, so no
# corpus test pays the 300 s per-test guard on a miss.
warm-compose:
	uv run python -c "from app.curated.probes.review import build_real_bundles; build_real_bundles()"

# The static lane of verify-fast, on its own: lint, format, types and file
# sizes in seconds, with no test suite, corpus warm-up or frontend install.
# Run `make verify-static` before committing type or style changes so type
# errors die locally instead of in CI. verify-fast depends on this target, so
# the commands live in exactly one place; keep new static checks here.
#
# Two forms, one command list. Empty FILES is the repo-wide PR gate (verify-fast
# runs it). FILES="a.py b.py" — usually via `make verify-static-changed` — is the
# lane form: a lane tests smart over the files it touched instead of paying a
# whole-tree scan, and the PR gate still sees the whole tree before merge.
# The lane form skips the two checks that read whole-tree facts — vulture's whitelist
# and the repo-wide size budgets; the size answer for a lane's own files is
# `make check-sizes-changed`, a filter rather than a smaller ceiling.
FILES ?=
# project-excludes must come from the CLI: pyrefly 1.3 ignores it in pyproject.toml
# (facebook/pyrefly#1389). harness-local/ is gitignored scratch holding probes that
# run under a separate interpreter; frontend/scripts/ is hand-run tooling (font
# subsetting) that imports build-time-only deps not in the project env.
PYREFLY_EXCLUDES = --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'
# The lane form's commands, one owner for both targets below. Deliberately one
# physical line: it is expanded into a recipe, and a newline there would end the
# recipe line, so the next command would run in a fresh shell with the file list
# empty and check the whole repo instead. Chained with && so the first red step
# stops the lane.
# Last: three doc sweeps, and none takes a file list, because a doc's loss is a fact about a base
# and a tree, a page's freshness is a fact about a commit date and a citation's target is a fact
# about the whole tree, not about a path (2026-12-14: a
# stale whole-file copy took two sections out of `harness/README.md`, 46 lines, and nothing was red;
# a section documenting a live `make verdict` target was deleted and no doc mentioned it for hours).
# The heading sweep reads its recorded corrections from `scripts/doc_heading_allows.toml`, which is
# tracked: a doc that legitimately lost a heading (ADR-0095's resolver moved) is a row with its
# `why`, honoured by every bare run - this line, CI, `make quick` - instead of a `--allow` flag that
# dies with the invocation that typed it (16 Dec: one lane green, the tip red for everyone).
# And `vocab.py` for the same reason: whether a target exists is a fact about the Makefile and the
# pages, not about the files you listed. 0.2 s, so the scoped form can afford it.
# And `scripts/check_doc_citations.py` for the same reason, with the number that makes a
# changed-paths form the wrong shape: its floor (`FLOOR_CITATIONS`) is a whole-tree count per
# population, so a subset run is NOT_MEASURED rather than faster. Measured 17 Dec, warm, 3 runs:
# 2.72 / 2.36 / 2.78 s whole-tree. It joined both arms after a review measured
# `verify-static-changed BASE=0ddc4e9c1` green over 51 files while `check_doc_citations.py` exited
# 1 on a root page's citation (`STATE.md:31`, `explain_provenance.py:569` - range past the file).
# And `harness/tests/test_primitive_duplication.py`, the one place the other two differ: the spawn
# pin's subject is the *tree*, and its whole point is a raw runner added to a file nothing imports --
# exactly what an import-closure selection cannot see. Two lanes did that on 15 Dec (117 sites against
# a pin of 115, plus one under `scripts/`) and only the whole suite said so. 2.3 s, both arms, because
# the 0-changed arm returns early and a fixture is a file no change selects.
SCOPED_STATIC = uv run ruff check $(1) && uv run ruff format --check $(1) && uv run pyrefly check $(1) $(PYREFLY_EXCLUDES) && uv run python scripts/check_doc_headings.py && uv run python scripts/check_doc_freshness.py && uv run python scripts/vocab.py && uv run python scripts/check_doc_citations.py && uv run python scripts/context_map.py --check

# The context router's stored snapshot is a tracked fact about this tree, and no gate compared it
# with the tree: measured 18 Dec at 08386e4eb, evidence/context-map.json was stale on 25 of 35
# `visibility.data_edges` rows and `context_map.py --check` exited 1 on the real tree while no
# Makefile arm, workflow or harness.toml trigger ran it (review worklog-census-decouple-1). 0.21 s
# warm, whole-tree, no test, and ahead of the linters for the card's reason: a stale map is a page
# fact a pyrefly red would otherwise hide. `MAP_CHECK` is its own shell line wherever it stands
# alone, never inside an `&&` chain: a wrapper's `||` after a failing linter would blame the map.
MAP_CHECK = uv run python scripts/context_map.py --check || { echo "verify-static: RED at context-map - evidence/context-map.json no longer matches this tree; the fix is uv run python scripts/context_map.py --write"; exit 1; }
.PHONY: verify-static verify-static-changed verify-static-delta
verify-static:
ifeq ($(strip $(FILES)),)
# The inventory and census tests read this Makefile and the explain tables, so a Makefile-only
# change cannot turn `verify-changed` red (`impact.select()` takes *.py) and without this line a
# new target with no verdict - or the same target classified twice - is invisible to every gate.
# 0.02 s of test, measured 15 Dec; `test_explain_targets.py` joined it on 16 Dec (+0.14 s median in
# the process this line already pays for, n=7; its own `uv run pytest` would have cost 0.8 s of
# startup for 0.12 s of test).
# **Ahead of the linters, and that ordering is part of the guard**: on 16 Dec this tree's pyrefly
# was red at base (49 `missing-import` errors), so a duplicate `find`/`measure` row on the tip
# reached a merge with `test_explain_targets` never named - the census sat behind a type count
# that had nothing to do with it. A test pins this order:
# `scripts/tests/test_static_argv_parity.py`.
	uv run pytest scripts/tests/test_tool_inventory.py scripts/tests/test_explain_targets.py -q
# The vocabulary gate ran only inside `verify-docs`, and no stage, workflow or `make quick` invokes
# that: measured adoption was 0 of 92 runs (`harness/scorecard/scorecard.md`). A gate nobody runs is
# decoration. This one reads the whole tree in 0.2 s, so it belongs in the stage verify-fast runs.
	uv run python scripts/vocab.py
# Reachability: every module under scripts/ and harness/ is live, manual-with-an-expiry, or a
# named orphan, and `scripts/reachable_pins.json` pins the exact set. It belongs here because a
# module is the one thing this stage never looked at: the census counts targets, vulture reads
# `backend/app`, and a script nothing runs was invisible to both (`scripts/test_value.py` passed
# every guard we owned while no gate read its answer). Whole-tree only, like the two doc sweeps: a
# file list cannot select it. 1.6 s (557 files parsed), no suite.
	uv run python scripts/reachable.py --check
	$(MAP_CHECK)
	uv run ruff check .
	uv run ruff format --check .
# Vulture at 100% only: 100% means statically provable dead code (unused
# parameters/variables — the class the spike census actually found).
# Unused functions rate 60% (they could be called dynamically) and @60
# measured ~30% precision on backend/app (530 findings, spike verdict), too
# noisy to fail on the known-dead set. False positives are suppressed by name
# in backend/vulture_whitelist.py, one entry per mechanism.
#
# Then the @60 ratchet (scripts/vulture_ratchet.py — one owner shared with the
# nightly vulture-triage job and verify-static-changed): fails ONLY on findings
# NEW vs backend/vulture_baseline.txt (497 lines, 482 findings; data, shrinkable
# by deleting code). 1.4 s warm, measured 16 Dec: a new unused def reds at
# commit time, not the next night.
	uv run vulture backend/app backend/vulture_whitelist.py --min-confidence 100
	uv run python scripts/vulture_ratchet.py
# On failure, name the checker. On 15 Dec a laptop printed 60 errors from this line and CI printed
# 57 from the same tree, and neither log said which pyrefly produced the count, so "the tree got
# worse" and "the checker changed" looked the same. The specifier is exact in pyproject.toml now;
# this makes the version visible in the one place a reader of a red gate actually looks.
	uv run pyrefly check . $(PYREFLY_EXCLUDES) || { echo "$$(uv run pyrefly --version 2>/dev/null) reported the errors above — read the count against that version"; exit 1; }
	uv run python scripts/check_sizes.py
	uv run python scripts/check_perf.py
	uv run python scripts/check_comments.py
else
	@echo "verify-static (scoped): $(words $(FILES)) file(s); sizes for the files you changed: make check-sizes-changed"
	$(call SCOPED_STATIC,$(FILES))
# The @60 ratchet is a whole-tree check (1.4 s warm, measured 16 Dec), so the scoped form runs it
# only when a changed file is under backend/app; a docs/scripts-only lane is told it was skipped,
# never handed a bare green. Kept out of SCOPED_STATIC so sabotage discovery reads the linters
# there unchanged.
	@if [ -n "$(filter backend/app/%,$(FILES))" ]; then \
		echo "verify-static (scoped): vulture @60 ratchet (FILES touches backend/app)"; \
		uv run python scripts/vulture_ratchet.py; \
	else \
		echo "verify-static (scoped): vulture @60 ratchet skipped — no file in FILES is under backend/app"; \
	fi
	@$(CONTRACT_CHECK) $(CALLER_BASE_ARG)
endif

# The lane's own gate: the scoped form above over the python files this branch
# added (tracked or untracked), copied, modified or renamed against HEAD.
# Attribution: "is this red mine?" answered by set-difference instead of
# archaeology. Runs the same four checks at BASE and here, and fails only on
# failures this tree introduces (pre-existing reds are reported, not fatal).
# Cheap enough to run habitually: one throwaway checkout plus eight checker
# runs, ~2.5 s warm on this tree. Use it whenever the PR gate is red and you
# need to know whose failure it is.
# It is also the answer to a *green* scoped run, which is the shape that cost us
# four hours (16 Dec): `Cannot find module 'parameter_inputs'` lived at
# `scripts/parameter_inputs_pages.py:45` through a land, because every lane that ran a
# linter ran it on its own change set and a green beside `3 files` printed the
# same as a green beside none. A scoped linter cannot see a latent error, so this
# target prints the whole tree's two numbers: `new:` (fatal) and `pre-existing:`
# (stated, not fatal) — the second is the one a lane cannot get from its own scope.
verify-static-delta:
	@echo "verify-static-delta: $(if $(filter command line,$(origin BASE)),comparing $(BASE) with the working tree,current state only — pass BASE=<sha> to attribute)"
	uv run python scripts/static_delta.py $(CALLER_BASE_ARG)

# verify-static-changed selects the branch, not the working tree: the scoped form above, over the
# python files this lane changed - committed on the branch and not yet, tracked or untracked. The
# base is a recorded fact, not a git query:
# `scripts/verdict_base.py` answers it the way `make verdict` and `check_sizes.py --changed` already
# do - the caller's `BASE=<ref>` (only when it was typed on the command line), else the sha this
# checkout's live claim recorded, else `base_refusal.start_sha()` (the upstream merge-base) - and
# says which of the three it used, beside the file count. `BASE=HEAD` is the
# uncommitted-edits-only form, and it is what this target used to do always: measured 15 Dec on a
# clean tree with two .py files committed on the branch, it printed `no python changed - the
# linters are skipped, not passed` and then `green`, exit 0. A guessed `origin/main` was 732
# python files of other lanes' work, so it is deliberately not this target's default:
# `CALLER_BASE_ARG` is empty unless a caller named a base, and no upstream refuses exit 2.
# The empty branch still runs the doc sweeps - the incidents they exist for were docs-only commits -
# and it names the linters it did not run instead of closing with a bare `green`. A base that cannot
# be resolved is a refusal (exit 2), never an empty pass.
# SCOPED_STATIC carries the same commands for the python-changed path (and for the sabotage
# discovery, which reads that line), so the two lines are deliberately identical: edit both or
# neither.
# The census test runs *before* `$(call SCOPED_STATIC)`, unlike the spawn pin it shares a process
# with: pyrefly can be red here for a reason that has nothing to do with the explain tables (49
# `missing-import` errors at base on 16 Dec), and a tree fact behind it is a tree fact no lane
# reads. The pair is one process either way, so the move costs no seconds — only the order of a
# red. `scripts/tests/test_static_argv_parity.py` pins it.
# The import-contract row of the scoped static stage, in one place for the arms that run it:
# `verify-static FILES=` (what `make quick`'s static stage calls when python changed),
# `verify-static-changed`'s two branches, and `verify-contracts` (what quick's static stage calls
# when no python file changed, so a pyproject.toml-only diff still reaches the row).
# `scripts/import_contracts.py` owns the selection (`pyproject.toml`'s contract block or a changed
# file in a package holding a contracted module), the command (`uv run lint-imports`, as CI spells
# it) and the attribution (only a break the base does not already have is fatal). It is not inside
# `SCOPED_STATIC` because it takes a base, and that list is read as the lane's file-scoped linters
# by `scripts/sabotage_discovery.py`.
CONTRACT_CHECK = uv run python scripts/import_contracts.py
.PHONY: verify-contracts
verify-contracts:
	@$(CONTRACT_CHECK) $(CALLER_BASE_ARG)
# The scoped gate's @60 ratchet rule, in one place for both arms of verify-static-changed: the
# ratchet is a whole-tree check (scripts/vulture_ratchet.py, 1.4 s warm, measured 16 Dec), so it
# runs only when the diff touches backend/app — `$$*` catches added/modified/untracked files the
# file list selected, and `git diff` catches a deletion, which the file list (existing files
# only) cannot. Outside SCOPED_STATIC so sabotage discovery reads the linters there unchanged.
# Braced as one `{ ...; }` group, and that is a guard, not style: the snippet carries `;`, which
# ENDS a shell `&&` list — measured 18 Dec, a stale context map (`context_map.py --check` exit 1)
# was swallowed in the python-changed arm and the gate fell through to `check_sizes` (the only
# exit code), so every red ahead of this snippet stopped reddening the gate. Inside braces the
# whole snippet is one command in the chain: a red ahead of it stops it.
VULTURE_RATCHET_SCOPED = { touched="$$(git diff --name-only "$$base" -- backend/app)"; case " $$* " in *" backend/app/"*) touched=1;; esac; if [ -n "$$touched" ]; then echo "verify-static-changed: vulture @60 ratchet (diff touches backend/app)"; uv run python scripts/vulture_ratchet.py || exit $$?; else echo "verify-static-changed: vulture @60 ratchet skipped — the diff touches nothing under backend/app"; fi; }
verify-static-changed:
	@base=`uv run python scripts/static_changed.py --print-base $(CALLER_BASE_ARG)` || exit $$?; \
	files=`uv run python scripts/static_changed.py $(CALLER_BASE_ARG)` || exit $$?; \
	set -- $$files; \
	if [ $$# -eq 0 ]; then \
		echo "verify-static-changed: the linters were NOT run, nothing to lint"; \
		uv run pytest scripts/tests/test_tool_inventory.py scripts/tests/test_explain_targets.py -q || exit $$?; \
		uv run pytest harness/tests/test_primitive_duplication.py -q || exit $$?; \
		uv run python scripts/check_comments.py --changed "$$base" || exit $$?; \
		uv run python scripts/check_doc_headings.py || exit $$?; \
		uv run python scripts/check_doc_freshness.py || exit $$?; \
		$(VULTURE_RATCHET_SCOPED); \
		uv run python scripts/check_doc_citations.py || exit $$?; \
		$(MAP_CHECK); \
		$(CONTRACT_CHECK) --base "$$base" || exit $$?; \
		echo "verify-static-changed: doc sweeps green · 0 python file(s) selected, so no linter ran"; \
		exit 0; \
	fi; \
	echo "verify-static-changed: checking $$# changed python file(s) against $$base: $$*"; \
	uv run pytest harness/tests/test_primitive_duplication.py scripts/tests/test_explain_targets.py -q && \
	$(call SCOPED_STATIC,$$files) && \
	$(VULTURE_RATCHET_SCOPED) && \
	uv run python scripts/check_sizes.py --changed "$$base" --base "$$base" && \
	$(CONTRACT_CHECK) --base "$$base" && \
	uv run python scripts/check_comments.py --changed "$$base" && \
	echo "verify-static-changed: green for $$# file(s) against $$base - a scoped green says nothing about the other files; the whole tree's new/pre-existing counts, and the fix, are make verify-static-delta BASE=$$base"

# --- The composed scoped gate (scripts/verify_changed.py) -----------------------------------
# The static half of the gate is scoped (`verify-static-changed` takes the changed python files) and
# the suite half is not (`verify-fast` runs the whole fast suite for a one-line edit). This is the
# composition, one selection: the scoped linters, then the tests an import closure reaches from the
# changed files, then one receipt line. `make impact-base BASE=` prints that same selection.
# When the graph cannot attribute a change -- a declared plugin load site, a file nothing imports,
# a tree that declares no `[visibility]` layout -- it says so and runs the whole suite, because a
# scoped gate that silently ran fewer tests than the risk is worse than the slow one. A
# `conftest.py`, a changed test file, a test-directory helper and a deletion are all attributed
# (the ladder and its rung are printed on the receipt). Exactly one of these two is
# the gate for a branch; neither is a merge gate (`make verdict` is). Exits with the child's code.
# The base is the resolver's, not this recipe's: `CALLER_BASE_ARG` passes `--base` only when a
# caller named one, so a bare run takes the claim, else the merge base, and refuses a guessed base
# too far behind HEAD in the same words as its static stage. Spelling `--base "$(BASE)"` here is
# what shipped the trap one layer up: 1 082 commits behind HEAD and 735 files of other lanes' work.
# The stale-stamp signal, first in this target and *not* inside `verify-static-changed`: the
# sabotage wall's own gates run `make verify-static-changed BASE=HEAD` (two catalogue rows), so a
# HEAD-stale signal there reds their baseline before the mutation and `walls-refresh` could never
# re-read the wall that breaks (measured: 2 BASELINE RED rows). `scripts/tip_stamps.py --signal`
# reads the certificate at HEAD in ~0.6 s, runs no wall and never writes; it reds naming the wall,
# the moved input and `scripts/tip_stamps.json` to commit, so a refresh left uncommitted stops
# being a `land-check`/`test_tip_audit` red after the push. No data-only arm is needed: this runs
# before `verify_changed.py` resolves a base or runs any child.
.PHONY: verify-changed
verify-changed:
	@uv run python scripts/tip_stamps.py --signal || exit $$?; \
	uv run python scripts/verify_changed.py $(CALLER_BASE_ARG)

# Stage-attributing, and that is a merge-gate property, not a comfort: `make verdict` reads the
# suite's recorded run from the lake, so a gate that stops before the suite cannot be fed, and every
# verdict at that sha says `UNKNOWN: no run in the lake`. On 14 Dec a pre-existing `ruff format` red
# in a file no lane had touched sat behind these prerequisites and blinded the whole clause.
# So no stage is a prerequisite here: each one runs, prints its own exit, and the target exits with
# the worst of them (scripts/verify_stages.py owns that rule). A red is never swallowed. warm-compose
# and faces-check warm a cache and prove committed assets rather than measure the tree, so they are
# advisory: reported, and never the reason this target is red. When the compose warm-up is cold this
# target is a whole-suite run, not a lint check - `make verify-static` is still the seconds answer.
verify-fast:
	uv run python scripts/verify_stages.py \
	  --advisory "warm-compose=$(MK) --no-print-directory warm-compose" \
	  --advisory "faces-check=$(MK) --no-print-directory faces-check" \
	  --stage "static=$(MK) --no-print-directory verify-static" \
	  --stage "imports=uv run lint-imports" \
	  --stage "suite=$(KIT_GUARD) uv run python harness/bin/observe run verify-fast -- uv run pytest backend/tests harness/tests $(REEL_TESTS) $(SCRIPTS_TESTS) -x -q -m 'not slow' -n auto --dist loadfile -p no:randomly" \
	  --stage "frontend=cd frontend && npm run check"

# The engine A/B instrument (docs/composition-engine-operating.md). One day composed two ways,
# every page of both shot through the reader, and an index that stands them side by side with the
# difference named. It is the command a composition lane reuses for a visual review:
#
#   make engine-ab                                     # the pin at the step the ladder chose
#   make engine-ab ARGS="--also-desk-free --pin 1"     # both day classes and the wrong step
#   make engine-ab ARGS="--expect identical"           # an identity claim, red if a page moves
#   make engine-ab ARGS="--restyle fit.scale_steps=[-0.5]"   # any style parameter as the B
#   make engine-ab ARGS="--render-only"                # re-print and re-render the last run's row
#
# The command prints the index path it wrote, from a worktree too (its default is the main
# checkout, where the owner reads it); `AB_OUT=<dir>` moves it. The echo that used to restate that
# path here was a second owner of it and named the wrong file the moment --out was passed.
AB_DAY ?= live-2026-11-16
AB_OUT ?=
.PHONY: engine-ab
engine-ab:
	uv run python scripts/probes/engine_ab.py --day $(AB_DAY) $(if $(AB_OUT),--out $(AB_OUT),) $(ARGS)

# The source-grab probe: one "Generate now" grab of a paper's sources, through the worker path,
# measured per source and per stage (HTTP fetch, parse, picture header reads, store_batch's parts,
# DB, wait) with the network floor vs local vs tail decomposition. It reads and writes a scratch
# DB seeded from the dev pool (never the dev DB) and prints one table per issue; it decides
# nothing; the study `records/studies/source-grab-10x-2026-12-17.md` reads it.
#
#   make grab-probe GRAB_PROFILE=<uuid> ARGS="--issue 0 --cold"   # the first grab on an empty pool
#   make grab-probe GRAB_PROFILE=<uuid> GRAB_OUT=/tmp/rf1 ARGS="--issue 1"   # one warm grab
#
# The scratch DB is the lane's (records/studies/data/source-grab-10x-2026-12-17/reset_db.sh):
# DATABASE_URL and DATABASE_DIRECT_URL point at it, TDT_PERFORMANCE_DIR at a private (0700) dir.
GRAB_PROFILE ?=
GRAB_OUT ?= /tmp/grab-probe
.PHONY: grab-probe
grab-probe:
	uv run python scripts/probes/grab_probe.py --profile $(GRAB_PROFILE) --out $(GRAB_OUT) $(ARGS)
# The compose bench (docs/composition-engine-operating.md; perf-loop design §1b). One warm-up
# plus N issues on a throwaway DB seeded from the frozen pool, median compose span, family rows
# the tree records, page-side identity. The pool is gitignored scratch:
#
#   make bench ARGS=--freeze-pool                    # once: copy the 16-source dev paper's pool
#   make bench                                       # 1 warm-up + 5 issues, JSON to
#                                                    # harness-local/performance/bench/run.json
#   make bench ARGS="--record --label baseline"      # also write harness/perf/bench.json
#   make bench ARGS="--dry-run"                      # validate the pool, create no database
#
# Not a gate: the answer is the JSON and the table, and exit 2 says NOT MEASURED (no pool, no
# snapshot, n < 5 with --record). `make explain ARGS=bench` says so.
.PHONY: bench
bench:
	uv run python scripts/probes/compose_bench.py $(ARGS)

# The visible evaluation loop (docs/harness/PERF.md; perf-loop-design + ecosystem-scout §(b)):
# scorecard (journeys x stages), bottleneck leaderboard and the 10x ladder. One command answers
# "where does the reader's wait go, and how far are we from 10x?".
#
#   make eval                    # compose bench (1 warm-up + 5 issues, ~4-5 min) + span reads
#   make eval ARGS=--fast        # 1 warm-up + 1 issue (~1.5-2 min) for the inner loop; no --record
#   make eval ARGS=--record      # also write harness/perf/eval.json (the measured snapshot)
#   make eval ARGS=--json        # raw samples first, table derived (tools re-grade from it)
#   make eval ARGS="--bench-json PATH --perf-dir DIR"   # reuse a bench run / read a capture dir
#
# The table is the product, raw samples the evidence; `share %` is of the measured parent wall
# (never a sum of p50s). A row with no measurement prints NOT MEASURED and why.
.PHONY: eval
eval:
	uv run python scripts/probes/eval.py $(ARGS)

# The picture-pipeline probe (scripts/probes/pictures_probe.py). One issue through the worker path,
# instrumented: where the picture stage's milliseconds go (decode / subject mask / text detect /
# matte / upscale), how many pictures were decoded against how many the composed page placed, and
# the worst-first leaderboard. A scratch DB seeded from the dev pool is the protocol
# (records/studies/data/visuals-10x-2026-12-17/seed.py); it refuses the dev `dailytea` database.
#
#   make pictures-probe                                 # a first edition on a cold scratch pool
#   make pictures-probe ARGS="--mode first-pool"        # the frozen pool, no refresh
#   make pictures-probe ARGS="--mode ingest"            # the scheduled ingest's background pass
#   make pictures-probe ARGS="--json --compare BASE.json"   # raw result + base -> tip table
PICTURES_PROBE_OUT ?= harness-local/cache/pictures-probe
.PHONY: pictures-probe
pictures-probe:
	uv run python scripts/probes/pictures_probe.py --out $(PICTURES_PROBE_OUT) $(ARGS)

# --- Reading a plan that is already on disk (scripts/judge.py, scripts/cover.py, page_end.py) ---
# A compose is 90-180 s and every art question paid another one, though the composer had already
# written the answer to disk. These three read it and answer in about a second.
#
#   make judge PLAN=harness-local/cache/compose/<key>/day-2026-12-01-a4.json
#   make judge ARGS="--plan shots/plan-a4.json --pages 22,28 --rule cover"
#   make cover DAY=2026-12-01 FRAME=a4
#   make cover DAY=2026-12-01 FRAME=phone ARGS="--pages 1,2"
#   make page-end PLAN=harness-local/cache/compose/<key>/day-2026-12-01.json ARGS="--frame a4"
#
# `judge` is the critic offline: the fit search's badness, every decision row the composer
# recorded, and each page's foot, air and largest mid-column hole. `cover` is the front in one
# screen: its band count and depth, the display step and the rung of the style's own ladder that
# step took, the `layout.cover.type_led` row the colophon prints, then the same three numbers per
# page. Both take a station bundle or a bare per-frame plan; --frame picks inside a bundle.
# `page-end` is the funnel below that: why each page ended where it did (scripts/page_end.py).
#
# The three numbers are `engine_ab_space.spaces`, the stated owner of them — never a second
# derivation. A field a plan does not carry prints NOT MEASURED with the reason and never a zero.
# With no PLAN, `cover` reads this tree's own compose entry for the day and frame (the key
# `compose_days.input_key` computes, second pass included) and says STALE with the key it did read
# when that entry does not exist. Neither target decides anything: git, the lake and the paper
# are all unread, exit 2 only says a fact was not measured, and `make explain ARGS=judge` says so.
PLAN ?=
DAY ?=
FRAME ?= a4
.PHONY: judge cover page-end
judge:
	uv run python scripts/judge.py $(if $(PLAN),--plan $(PLAN),) $(ARGS)

cover:
	uv run python scripts/cover.py $(if $(DAY),--day $(DAY),) --frame $(FRAME) $(ARGS)

# `page-end` is why a page ended where it did, one line per page and frame: its desk, whether its
# run ended (and the page that carries it on), its end mark, interior air, the material its desk
# left unprinted, the share the ladder measured, the outcome it chose and the foot it left. It
# reads the composer's own rows (`page_end.band_form`, `.band_rationed`, `.designed_air`), so it
# needs no compose; `desks` and so `desk_unprinted` are exact only from a station bundle. A ladder
# row names a page by number and one desk can own several holes, so a row is matched to the page
# holding its ink and the distance prints as `offset` — never a constant (`make explain
# ARGS=page-end`).
page-end:
	uv run python scripts/page_end.py $(if $(PLAN),--plan $(PLAN),) $(ARGS)

.PHONY: reel reel-tests reel-loop showcase-png
# One entry, a mode: bare `reel` runs offline (`run`); `REEL_MODE=warm` fills the network cache and
# `REEL_MODE=serve` opens the latest reel. The script's subcommands are the mode knob.
REEL_MODE ?= run
reel:
	uv run python scripts/edition_reel/reel.py $(REEL_MODE) $(ARGS)

reel-tests:
	uv run pytest -q scripts/edition_reel/tests

# --- The art director's loop: edit a style file, see checked real spreads (scripts/edition_reel/loop.py; docs/style-authoring.md) ---
# `loop.py` is not `reel.py`: it watches `styles/magazine/*.json` and rebuilds one served page on each
# save. It needs `ARGS="--days <corpus stems>"`; `ARGS="--days … --once --no-shoot"` composes and
# checks without a browser. `make reel-loop ARGS="--help"` is the parser's own list.
reel-loop:
	uv run python scripts/edition_reel/loop.py $(ARGS)

# --- One showcase page, poured from a definition and shot by the real reader (scripts/showcase_png.py; docs/drawing-vocabulary.md) ---
# `ARGS="--showcase atelier"` names a definition under
# harness-local/agent-workflow/evidence/foundation/showcases/. Frames, port and output directory are
# its own flags (`--frames a4,phone`, `--port 0`, `--out`).
showcase-png:
	uv run python scripts/showcase_png.py $(ARGS)

# The same pytest as verify-fast, without -x, one process per test file: a red tree still
# reports every failure, and a slow file costs only its own line. A nonzero exit when
# anything failed.
JOBS ?= 6
# One file may run this many seconds; past it the line says KILLED and its process group dies,
# so a cold compose can never park the total (measured 1 Dec 2026).
TIMEOUT ?= 600
.PHONY: verify-tally
verify-tally: warm-compose
	uv run python scripts/verify_tally.py --jobs $(JOBS) --timeout $(TIMEOUT)

verify-full: verify-fast
	uv run pytest backend/tests harness/tests $(REEL_TESTS) $(SCRIPTS_TESTS) -q -m slow
	cd frontend && npm run test
	@echo "Docker boot runs in CI; see .github/workflows (OpenAPI drift runs in the backend job)"

# One job, one table: every proof for one commit, in a detached tree at that commit, printed as one
# line per proof with its exit code and its cost. The alternative that cost five background jobs
# (measured 14 Dec 2026) is what this replaces. A reader, not a gate (`make explain
# ARGS=verify-commit`): the verdict is in the text; the exit code only says the table was produced.
#
# `VC_BASE`, not `BASE`: verify-commit attributes one merge sha against the integration ref (a
# separate question from a lane's own base), so it carries its own default.
VC_BASE ?= origin/main
.PHONY: verify-commit
verify-commit:
	uv run python scripts/verify_commit.py --sha "$(SHA)" --base "$(VC_BASE)" $(ARGS)

# Opt-in, non-gating visibility run of the verify-fast pytest command. The observer appends
# reporter flags to the native command and records pytest/JUnit evidence under the ignored
# .cache/tdt-visibility/runs. It preserves a nonzero child status; a child that exits 0 with
# an untrustworthy observation becomes observer rc 2. No `VISIBILITY_HOME=` here: the
# observer resolves the CLONE's runs dir itself (`common.clone_root`), because pinning
# `$(CURDIR)` wrote a worktree's runs into a lake nobody reads.
.PHONY: test-visible
test-visible:
	uv run python harness/bin/observe run test-visible -- \
		uv run pytest backend/tests harness/tests -x -q -m "not slow" -n auto \
		--dist loadfile -p no:randomly

# --- One pytest selection, one line, and a lake row (scripts/tests_cmd.py) -------------------
# The command lanes actually type, with its five defects closed: it exits with the child's own
# code (the old shape ended in `| tail -5`, so a red suite read green); the counts come from
# pytest's own buckets, so a collection **error** is a number instead of nothing; a `--deselect`
# with no WHY= is refused by name; the MEM cap is priced from the memory lake or said to be
# guessed; and the run lands in the lake as a `receipt` row even though it never went through
# `observe run`, so `make verdict` can name it in WHAT RAN instead of answering UNKNOWN because
# nobody measured. In a worktree, point VISIBILITY_HOME at the clone's runs to reach its lake.
# A receipt is evidence that something ran, never evidence of what passed: it carries peak,
# seconds, command, exit and sha, and no per-test rows. The gate over the tree is still
# `verify-fast`; this one answers for the selection *you* chose. See docs/testing-visibility.md.
FILES ?=
WHY ?=
MEM ?= 4000
TIMEOUT ?= 600
DESELECT ?=
EXTRA ?=
.PHONY: tests
tests:
	@TDTOBS_TESTS_FILES='$(FILES)' TDTOBS_TESTS_WHY='$(WHY)' TDTOBS_TESTS_MEM='$(MEM)' \
	TDTOBS_TESTS_TIMEOUT='$(TIMEOUT)' TDTOBS_TESTS_DESELECT='$(DESELECT)' TDTOBS_TESTS_ARGS='$(EXTRA)' \
		uv run python scripts/tests_cmd.py

# --- One frontend selection: colocated e2e + vitest, or the frontend floor -------------------
# `make tests-fe FILES="frontend/src/routes/home/covers.e2e.ts frontend/src/lib/paper/types.test.ts"`
# runs the vitest files with `vitest --run` and the e2e files with playwright, in frontend/.
# With no FILES (the fallback when `scripts/impact_frontend.py` cannot attribute a frontend
# change) it is the floor, measured ~23 s: the whole vitest suite (~7 s), then the 11 `@smoke`
# Playwright tests (~16 s).
# `set -f` keeps `[slug]` route paths from being globbed; the first non-zero code comes back.
.PHONY: tests-fe
tests-fe:
	@set -f; cd frontend && FE="$(strip $(FILES))"; \
	rc=0; \
	if [ -z "$$FE" ]; then \
		npx vitest --run || rc=$$?; \
		npx playwright test --grep @smoke || rc=$$?; \
	else \
		unit=$$(printf '%s\n' "$$FE" | tr ' ' '\n' | grep -E '\.(test|spec)\.(ts|js)$$' | sed 's|^frontend/||' | tr '\n' ' '); \
		e2e=$$(printf '%s\n' "$$FE" | tr ' ' '\n' | grep -E '\.e2e\.ts$$' | sed 's|^frontend/||' | tr '\n' ' '); \
		if [ -n "$$unit" ]; then npx vitest --run $$unit || rc=$$?; fi; \
		if [ -n "$$e2e" ]; then npx playwright test $$e2e || rc=$$?; fi; \
	fi; \
	exit $$rc


# --- Flake hunting (scripts/flake_hunt.py; docs/development-setup.md, command table) ---
# "Is this suite flaky?" as a command the repo owns, not a /tmp script that dies with the
# session. Each file runs RUNS times, one process each, node order shuffled and PYTHONHASHSEED
# fresh; with DBT each run clones that database and drops it in a `finally`. Exit 1 means a node
# changed its outcome, 2 means the sweep measured nothing (read that before believing a green),
# 3 means the selftest failed. Bare `make flake-test` runs --selftest: seconds, and it must be
# green before any sweep you intend to quote. A 20-file sweep belongs under memguard — see the
# script's docstring for the command.
FILE ?=
RUNS ?= 10
DBT ?=
# The server scratch databases live on: TEST_DATABASE_URL's server by default, which is unset in
# an env-stripped lane or a checkout whose test database has drifted. Named here so a lane never
# has to export a variable to run the target.
SERVER ?=
# One physical line: a newline inside this would end the recipe, and the rest of the flags would
# be handed to a fresh shell with nothing to hunt.
FLAKE_ARGS = $(if $(strip $(DBT)),--db-template $(DBT)) $(if $(strip $(SERVER)),--server-url $(SERVER)) $(if $(strip $(FILES)),--files $(FILES),$(if $(strip $(FILE)),--files $(FILE),--selftest))
.PHONY: flake-test
flake-test:
	uv run python scripts/flake_hunt.py --runs $(RUNS) $(FLAKE_ARGS)

# --- Quarantine: a flaky test gets a deadline, not an exemption -------------------------------
# `flake-test` names the flake and files a fix brief; nothing stopped it failing runs meanwhile,
# and an inbox of fix briefs is where things go to die. So the flake is written down in
# harness/quarantine.toml -- nodeid, one sentence of why, the date it expires, the run that first
# showed it -- and the suite skips it until then. The day after that date the entry is not an
# exemption: the test runs and a failure is a real failure, with no daemon to enforce it.
# `make verdict` prints the count. The writer refuses no reason, no nodeid, a nodeid no test
# matches, and DAYS past its maximum (scripts/quarantine.py states it): an entry that says nothing
# or never lapses is territory, not a reminder.
NODEID ?=
WHY ?=
DAYS ?=
# The run that first showed it (a `make flake-test` work dir, a CI run id). Optional: the entry
# records today and HEAD when it is absent, so a lane never has to invent one.
RUN ?=
# One physical line, for the reason FLAKE_ARGS is one: a newline inside a recipe variable ends it.
QUARANTINE_ARGS = $(if $(strip $(NODEID)),--nodeid "$(strip $(NODEID))",) $(if $(strip $(WHY)),--why "$(strip $(WHY))",) $(if $(strip $(DAYS)),--days "$(strip $(DAYS))",) $(if $(strip $(RUN)),--run "$(strip $(RUN))",) $(ARGS)
.PHONY: flake-quarantine
flake-quarantine:
	uv run python scripts/quarantine.py $(QUARANTINE_ARGS)

# --- Env-stripped lane ---
# The matte class: code that reads the developer's environment (MATTE_MODEL_DIR,
# MATTE_TOOLS, DATABASE_URL via .env, TDT_* probes) passes on one machine and
# skips or errors differently on another. This lane proves the env-sensitive
# subset behaves with NO inherited environment: only PATH and HOME survive
# `env -i` (uv resolves its cache and `~` expansion needs HOME; nothing else
# is kept -- no DATABASE_URL, no SECRETS_KEY, no ambient TDT_*). Model-gated
# tests must skip cleanly here (exit 0, skips shown by -rs), never error.
# The corpus-absent segment below adds only the three corpus parameters
# (TDT_CORPUS_DIR / TDT_REFETCHED_CORPUS / TDT_MEASURED_CORPUS, exempted from
# conftest's env scrubbing), pointed at NONEXISTENT paths under a tmp dir the
# recipe creates and removes: an existing empty dir would make is_dir() true
# and the corpus tests would run. The parameters share one nonexistent `absent/`
# parent because test_facts_discussion derives its measured path from
# CORPUS.parent. Swept files import CORPUS from app.curated.probes.review /
# day_source MEASURED. Measured at landing (corpus absent, per file): all
# under 3s except test_facts_chrome_blocks (~29s, almost all synthetic tests;
# its corpus tests skip) -- one combined invocation, under the 60s budget.
# DB-free by construction: matte/picture plus corpus-gated files only.
.PHONY: test-env-stripped
test-env-stripped:
	env -i PATH="$$PATH" HOME="$$HOME" uv run pytest -q -rs \
		backend/tests/test_matte.py \
		backend/tests/test_picture_sizes.py \
		backend/tests/test_picture_quality.py \
		backend/tests/test_picture_kind.py \
		backend/tests/test_picture_facts_10.py
	tmp="$$(mktemp -d)" || exit 1; \
	trap 'rm -rf "$$tmp"' EXIT; \
	env -i PATH="$$PATH" HOME="$$HOME" \
		TDT_CORPUS_DIR="$$tmp/absent/real" \
		TDT_REFETCHED_CORPUS="$$tmp/absent/refetched" \
		TDT_MEASURED_CORPUS="$$tmp/absent/measured" \
		uv run pytest -q -rs \
		backend/tests/test_curated_hash_order.py \
		backend/tests/test_curated_colophon_determinism.py \
		backend/tests/test_curated_editor_corpus.py \
		backend/tests/test_curated_form.py \
		backend/tests/test_curated_form_facts.py \
		backend/tests/test_curated_page_compositions.py \
		backend/tests/test_curated_stories_phase2.py \
		backend/tests/test_facts_brief.py \
		backend/tests/test_facts_chrome_blocks.py \
		backend/tests/test_facts_discussion.py

# --- Bombadil trial: the source-settings card (docs/bombadil-trial-design.md) ---
# Nightly only, never on a pull request: one surface, one invariant (a source's
# secret is write-only), 60 s per run, at most BOMBADIL_RUNS runs, stop on the
# first violation. This is the whole cost ceiling the trial was approved with:
# 60 s × ≤ 3 runs, hard cap 30 CI-minutes/night and 300 minutes over the trial.
# A clean exit writes no red; a violation (exit 2) stops the loop and leaves the
# trace and the printed --reproduce command in BOMBADIL_OUT (ignored by git,
# uploaded by the nightly job) for the evidence/reds.jsonl row.
BOMBADIL_OUT ?= $(CURDIR)/harness-local/scratch/bombadil-sources
BOMBADIL_RUNS ?= 3
BOMBADIL_SECONDS ?= 60
BOMBADIL_PREVIEW_PORT ?= 4273
BOMBADIL_FAKE_API_PORT ?= 4280
BOMBADIL_ORIGIN ?= http://localhost:$(BOMBADIL_PREVIEW_PORT)/papers/00000000-0000-4000-8000-000000000001/sources?settings=30000000-0000-4000-8000-000000000001
.PHONY: bombadil-sources
bombadil-sources:
	@mkdir -p "$(BOMBADIL_OUT)"
	@cd frontend && bash -euo pipefail -c ' \
		fake=; preview=; \
		cleanup() { [ -n "$$preview" ] && pkill -P "$$preview" 2>/dev/null || true; [ -n "$$preview" ] && kill "$$preview" 2>/dev/null || true; [ -n "$$fake" ] && kill "$$fake" 2>/dev/null || true; }; \
		trap cleanup EXIT; \
		npm run build > "$(BOMBADIL_OUT)/build.log" 2>&1; \
		FAKE_API_PORT=$(BOMBADIL_FAKE_API_PORT) node tests/fake-api.mjs > "$(BOMBADIL_OUT)/fake-api.log" 2>&1 & fake=$$!; \
		INTERNAL_API_URL=http://localhost:$(BOMBADIL_FAKE_API_PORT) npm run preview -- --port $(BOMBADIL_PREVIEW_PORT) --strictPort > "$(BOMBADIL_OUT)/preview.log" 2>&1 & preview=$$!; \
		for i in $$(seq 1 120); do curl -fsS http://localhost:$(BOMBADIL_PREVIEW_PORT)/login >/dev/null 2>&1 && break; sleep 0.5; done; \
		curl -fsS http://localhost:$(BOMBADIL_FAKE_API_PORT)/healthz >/dev/null; \
		for run in $$(seq 1 $(BOMBADIL_RUNS)); do \
			rc=0; \
			node_modules/.bin/bombadil browser test --headless --time-limit=$(BOMBADIL_SECONDS)s --exit-on-violation \
				--cookie tdt_session=e2e --output-path-overwrite --output-path "$(BOMBADIL_OUT)/run-$$run.trace" \
				"$(BOMBADIL_ORIGIN)" bombadil/source-settings.ts > "$(BOMBADIL_OUT)/run-$$run.log" 2>&1 || rc=$$?; \
			cat "$(BOMBADIL_OUT)/run-$$run.log"; \
			[ $$rc -eq 0 ] || exit $$rc; \
		done; \
		echo "bombadil-sources: $(BOMBADIL_RUNS) run(s) of $(BOMBADIL_SECONDS)s green; traces in $(BOMBADIL_OUT)"'

# --- The inverse impact question (scripts/impact.py) ---
# For ONE named file: fan-in (modules importing it), fan-out (modules it imports) and
# the tests that reach it through the same reverse import closure the selector uses.
# `fan-in 0` is the sentence a lane needs before a deletion: nothing imports this, so a
# change here cannot reach a consumer. Static AST imports only; a string-bound module or
# a fixture-mediated dependency is invisible, and a consumer that is not an import is
# only knowable if it is declared in selector_closure.LOAD_SITES (the plugin loader is).
# A module a test loads from its own directory (`sys.path.insert(0, str(HERE))`) is an
# import like any other and is counted. Not a verdict, and nothing is run.
FILE ?=
.PHONY: impact
impact:
	@test "$(origin FILE)" = "command line" || { echo 'usage: make impact FILE=<repo-relative path>'; exit 2; }
	@uv run python scripts/impact.py "$(FILE)"

# The same question asked of a branch: every python file this tree changes against BASE, the union
# of their reverse closures, and the tests that reach them -- printed as the command to run. It is
# the answer to "if I adjust this one thing here, what else is affected", and the selection half of
# `make verify-changed`: that target runs the same selection, this one shows it.
# `BASE` is the caller's own ref and there is no default: pass `BASE=<sha>` (the sha your lane
# started from), because a guessed ref is another lane's work.
.PHONY: impact-base
impact-base:
	@test "$(origin BASE)" = "command line" || { echo 'usage: make impact-base BASE=<sha>'; exit 2; }
	@uv run python scripts/impact.py --base "$(BASE)"

# Visibility lake shortcuts: ingest folds observed runs into DuckDB (observed
# runs auto-ingest already; this backfills older run dirs and syncs spans).
# REPORT selects a canned report (observe report --list); default slowest.
REPORT ?= slow
.PHONY: visibility-ingest visibility-report
visibility-ingest:
	uv run python harness/bin/observe ingest

visibility-report:
	uv run python harness/bin/observe report $(REPORT)

# MTTC: the harness's own number — a test file's first red to the run that attributed it
# (docs/testing-visibility.md §1). The tool has four states and four codes; make returns 2 for
# ANY failing recipe, so the tool's own code is printed on the last line this target prints.
MTTC_LEGEND ?= 0 = measured report; 3 = UNKNOWN, insufficient history; 2 = measured nothing; 1 = broken lake
.PHONY: mttc
mttc:
	@uv run python harness/bin/observe mttc; rc=$$?; echo "mttc: exit $$rc — $(MTTC_LEGEND)" >&2; exit $$rc

# Fault-injection drills: prove stated fallbacks under injected faults
# (absent corpus, absent models, shrunk ceiling parameter, drifted DB) — env-level
# only, fully restored. Nightly-worthy (~15s); D4 needs a reachable Postgres.
.PHONY: drills
drills:
	uv run python scripts/run_drills.py

# --- Harness shortcuts ---
.PHONY: docs docs-openapi docs-validate docs-drift

docs-openapi:
	uv run python backend/app/export_openapi.py
	cd frontend && npx -y openapi-typescript@7.13.0 ../openapi.json -o src/lib/api/generated/client.ts

docs-validate:
	# The validators these lines used to call (scripts/validate_catalog.py,
	# scripts/validate_layouts.py) never landed. The checks live as tests: the §11
	# catalog and the §12 paper presets are validated there against the schema.
	uv run pytest backend/tests/test_onboarding_catalog.py backend/tests/test_default_paper.py -q

docs: docs-openapi docs-validate

# `docs-drift` is what CI gates on: regenerate, then fail if the committed
# artefacts differ. It does not depend on `docs-validate`, so a missing validator
# cannot block the drift check.
docs-drift: docs-openapi
	git diff --exit-code openapi.json frontend/src/lib/api/generated

# Sabotage: prove every guard *can* fail. Each entry mutates one file, asserts
# the gate goes red for that guard's own reason string, restores the file byte
# for byte (hash before/after, asserted) and asserts green again; the run then
# asserts `git status --porcelain` is unchanged. Discovery fails the run when a
# new guard has no mutation, so a guard cannot arrive unproven.
# `--strict-coverage` is part of the target, not a flag a lane has to remember
# (15 Dec): it was written, documented and had no caller, so a guard could join
# the catalogue unproved and the run still said 0. Now an `UNCOVERED` guard -- or
# an `UNPROVABLE` stub, which names the engine's limit as the guard's -- fails
# the run. The four numbers it prints (guards · with a mutation · that bit ·
# instruments with a parameter proof) are the point: a green says how much it covered.
# Run it in your own worktree: a mutation is a real edit for the length of one
# gate command. ~48 s warm on this tree (26 entries, measured 15 Dec; it was
# 32 s/16 before the gates of that night were added -- nightly already pays it,
# and `verify-fast` cannot). Exit 0 = every guard bit, 1 = a guard is silent or
# the catalogue has an unproved row, 2 = nothing was proved
# (see `uv run python scripts/sabotage.py -h`).
# Nightly: run this as its own job step, in a detached worktree of the night's
# revision (`git coworktree add`), so a red names the guard that stopped biting
# instead of hiding inside an hour-long suite. `--selftest` proves the tool's own
# verdicts and belongs in the same job.
.PHONY: sabotage
sabotage:
	uv run python scripts/sabotage.py --strict-coverage $(ARGS)

# --- Tip audit: are the four walls' certificates true at *this* sha? ---------------------------
# The night's four validation walls each went green at their own commit and two of them read
# reject at the tip: a guard whose mutation anchor a refactor had moved, a parameter proof that could
# not see a registry row landed after it, `0/15` printed beside a sibling wall's twelve, and a
# coverage denominator that was the catalogue's own row count. None of it needed a human; it
# needed a comparison. This runs no proof (0.2 s against `make sabotage`'s tens of seconds to
# two minutes -- its measured owner is `scripts/tip_stamps.json`, never this comment) because every
# one of those defects is visible in the files the walls read.
#   make tip-audit                               # the five checks and one line per wall
#   make tip-audit ARGS=--require-tip            # the same page: the merge step's argv, kept
#                                                #   because CI and four docs name it
#   make tip-audit ARGS=--record                 # hand-sign the walls whose inputs moved: no
#                                                #   verdict, so the page reads them UNSIGNED
#                                                #   (red) until a wall's own command signs one
# Exit 0 the four walls describe one tree and no certificate is older than it · 1 either way
# (see `uv run python scripts/tip_audit.py -h`, and the module docstring for the five checks).
# **The staleness check is not a flag.** It ran only under `--require-tip` until 16 Dec, so the
# default page computed every wall's `STALE` for its table and then printed `0 red` over it: one
# tree, one second, the plain command said all-clear and the flag said red. The default now refuses
# too -- it already paid for the digests, so this cost nothing -- and starts its page with the
# counts, the stale count, and whether staleness was checked at all. `--require-tip` still names
# what the merge runs (`.github/workflows/verify.yml`, backend job, first step after Install) and
# selects nothing: it reads `scripts/tip_stamps.json` and fails naming the wall, the sha its
# certificate was read at and `HEAD` when that wall's input set has moved since -- which is now what
# no argument does too.
# Measured 2.2 s warm over five runs (2.21-2.35 s) here -- the page claimed 0.2 s until this lane
# measured it -- and even at 2.2 s it is 0.2 % of the backend job's 20 min budget, against the
# minute-long `make sabotage` whose green nobody may now quote second-hand. A lane that moves a wall's
# inputs runs `make walls-refresh`: it re-reads exactly those walls and signs what each printed -- a
# diff a reviewer sees, which a run nobody re-read was not. **`--record` alone is not that.** It
# hand-signs and exits 2, because a signature is not a verdict and a page may not read one as
# clear: those walls grade `UNSIGNED` -- current, unmeasured, red -- until a run signs them.
.PHONY: tip-audit
tip-audit:
	uv run python scripts/tip_audit.py $(ARGS)

# --- Walls refresh: clear a stale certificate with the one command the refusal names -----------
# A `STALE` red meant remembering four recipes -- `make sabotage`, `make parameter-proofs`,
# `make scenarios`, `make verify-fast` -- and then `--record`, and the refusal printed one of the
# four. Under pressure the `--record` arrives alone, which is worse than no check at all: it signs a
# wall nobody re-read at this tree. This target is that remedy as one verb, and it is
# the whole-file digest's price: 44 % of commits move a wall's inputs, and re-reading the wall is
# the honest way to pay, so the digest can stay coarse instead of a hand-written selector nobody
# maintains (see `scripts/tip_stamps.py`'s module docstring: the certificate, the two modes that
# write one, and why the audit that grades it is `tip_audit.py` and the ceremony is its own file).
# It computes each wall's digest, says which are stale, states what each cost the last time it was
# read plus the total, runs *only those* walls' own commands, and records afterwards -- never
# inside the loop, so a partial refresh cannot sign for a wall it did not re-read. A wall whose
# command exits non-zero keeps its old certificate and is named on stderr with its own last line;
# the walls that did run are recorded, so a second attempt pays only for the failures. Its cost is
# therefore zero when nothing is stale and the stale walls' own price otherwise, said before it
# spends it -- the measured seconds come from `scripts/tip_stamps.json`, written by the refresh
# itself, and a wall nobody has measured prints the 900 s cap. A dirty tree is a refusal before
# anything runs: a stamp names a commit, so commit the change that moved the input, refresh, then
# commit the stamp.
#   make walls-refresh                            # re-read the stale walls, sign those that reported
#   make walls-refresh ARGS=--detach              # same in a new session: prints the log path in
#                                                 #   this worktree's git dir and returns; one refresh
#                                                 #   at a time via `.git/walls-refresh.lock`
# Exit 0 every stale wall was read and signed, with the verdict it printed in `state` · 2 a wall
# printed no verdict (a crash, a timeout, a usage error), another refresh is already running, or
# the tree is dirty / moved while the walls ran -- nothing is signed for a wall that did not report.
# A red wall that *printed its verdict* is signed `state: red`, not refused: `make sabotage` exits 1
# on its coverage pin and `make parameter-proofs` exits 2 on a registry row no proof names, and both ran
# and reported. Refusing them called "the gate ran and said red" "nobody read it", which is `rg`
# exit 1 (absent) beside `rg` exit 127 (never ran).
# Absent between the revert and this land, because a target whose script rejects its argument is
# the phantom class: `--refresh` had no verb until `scripts/tip_stamps.py` was split out of
# `tip_audit.py` -- the split exists now, so the target does.
.PHONY: walls-refresh
walls-refresh:
	uv run python scripts/tip_stamps.py --refresh $(ARGS)

# --- The landing floor: one command a lander runs (`scripts/land_check.py`) ---------------
# `make land-check BASE=<sha>` sequences the existing verbs -- the owner tests by the diff, the
# parity trio, `check_sizes --changed`, the static delta, the pins re-derived and `tip-audit
# --require-tip` -- printing one line per step with its exit code; exit 0 only if all green,
# exit 2 NOT MEASURED when BASE is missing or is not a sha. `LANE=<lane>` (or
# `ARGS='--lane <lane>'`) adds the review-verdict refusal in front of the stages: a diff
# touching code needs a landable `harness-local/agent-workflow/reviews/<lane>.json`
# (docs/config only owes none). LANE is the channel that does not collide with ARGS:
# GNU Make 3.81 exports a command-line override into the recipe environment as well as
# MAKEFLAGS, so an outer `ARGS=...` reaches every child and is scrubbed only where read. CI's
# `verify.yml` calls it on every pull request and push. `make land-suite` is the full
# `scripts/tests` run on a clean tree in parallel (`-n auto --dist loadfile -p no:randomly`;
# `LAND_SUITE_WORKERS=2` caps the width, default `auto`, invalid refuses exit 2), writing
# `evidence/suite_green.json` `{digest, sha, passed, failed, skipped, seconds, workers, junit,
# when}` (digest over `git ls-files -s` minus the receipt, so committing only the receipt keeps
# the digest); the receipt is read by tip-audit's `suite green at this tree` check and never
# re-read by `walls-refresh`, and CI calls it on the merge candidate (push to `land/**`). One
# script hosts both modes and owns the argv nightly's `scripts/known_reds.py` reuses; the verbs
# and gates are unchanged.
.PHONY: land-check land-suite
land-check:
	uv run python scripts/land_check.py $(CALLER_BASE_ARG) $(if $(strip $(LANE)),--lane "$(strip $(LANE))",) $(ARGS)
land-suite:
	uv run python scripts/land_check.py --suite

# --- The land train: k reviewed-clean branches, ONE `land-suite` at the train tip ----------
# `make land-train LANES="lane/a lane/b"` (or `BRANCHES=`) merges the ordered list into a
# fresh `origin/land/final5` (fetched first) in its own worktree, refuses the whole train on any
# lane's missing or blocked review verdict, resolves derived-only conflicts mechanically and
# re-derives, stops on any other conflict naming the lane and files, then runs the suite once
# at the tip, commits the receipt alone, runs `land-check` + `tip-audit --require-tip` and
# pushes fast-forward into `land/final5`. `ARGS=--dry-run` prints the plan and changes nothing.
# Intermediate merge commits carry no green receipt (the suite runs once at the tip; tip-audit
# reads HEAD only). `BASE=<sha>` is the floor; without it the recipe hands no base and the
# script resolves `origin/land/final5` after fetching it — the same `$(origin BASE)` guard
# `verify-changed` and `land-check` use.
.PHONY: land-train
land-train:
	uv run python scripts/land_train.py $(LANES) $(BRANCHES) $(CALLER_BASE_ARG) $(ARGS)

# --- Mutation score: would the tests notice if this code broke? ---
# Measures detection, not execution: one break at a time, run only the test files the lake recorded
# for that line, restore the exact bytes. MODULE is the file to probe; ARGS passes --max/--timeout.
# Deliberately not PATH: make exports the variable to the recipe, so `PATH=<module>` would stop
# `uv`, `git` and `python3` resolving -- a lane lost two runs to exactly that.
.PHONY: mutation-score
mutation-score:
	$(or $(wildcard .venv/bin/python),python3) scripts/mutation_probe.py $(MODULE) $(ARGS)

# --- Test value: what each test is worth, joined from four signals (docs/test-value.md) ---
# Seconds, not minutes: kill maps are JSON under .cache/tdt-visibility/test-value/kill-map and
# the nodeid collection is cached; --refresh-collect re-measures the denominator.
#   make test-value                              # the table, by class
#   make test-value ARGS=--prune-candidates      # ranked by cost per unit of value
#   make test-value ARGS=--deletion-queue        # only redundant/unproven, rule + evidence + replacement
#   make test-value ARGS='--kill-map backend/app/core/matte.py --max 12'   # one module's map
.PHONY: test-value
test-value:
	uv run python scripts/test_value.py $(or $(ARGS),--report)

# --- Test taxonomy: five classes, one value rule, a count that may only shrink ---
# `make test-value` says whether a test EARNS its place; this says what KIND of thing it is, and
# which behaviour tests are mirrors of the code (fail with it, pass with it, no reader sees the
# difference). Reads no signal of its own: worth and validity come from test_value/test_health.
# Nothing is deleted. A report, plus a committed queue the ratchet in scripts/tests/ reads.
#   make test-taxonomy                     # the taxonomy, the signal state, the queue
#   make test-taxonomy ARGS=--queue        # rewrite harness/report/test-taxonomy-queue.json
#   make test-taxonomy ARGS=--check        # the ratchet alone; exit 0 when the count holds, 1 on red
.PHONY: test-taxonomy
test-taxonomy:
	uv run python scripts/test_taxonomy.py $(or $(ARGS),--report)

# --- Test health: validity and freshness beside worth (docs/test-value.md) ---
# Joins test-value's classes with what a value model cannot see: a golden mean pinned as one
# number, an import or route that no longer resolves, a test no mutant kills and the lake never
# names, a corpus day pinned past its stated lifetime. Seconds: static reads plus cost from the
# lake; kill maps are the same JSON test-value uses. Report only - nothing is deleted.
#   make test-health                                  # must-update vs delete candidates
#   make test-health ARGS='--today 2026-12-14'        # the day a pin's age is measured from
.PHONY: test-health
test-health:
	uv run python scripts/test_health.py --report $(ARGS)
# --- One page a stranger can read (scripts/report.py) ---
# Every row is a fact read from an artefact: the defect corpus, a kill map, the static delta, the
# size ledger, the example sweep, `make explain`'s census and the studies' own status. Fast facts
# are measured on every run (about 3 s); the slow ones (the example sweep is 50 s, a mutation probe
# is minutes) are captured into harness/report/sources with the command and sha they were taken at.
# A fact it cannot measure prints NOT MEASURED with the reason and the page exits 2 — never a zero.
# A reader, not a gate: `make explain ARGS=report` says why, and no target runs it.
#   make report                    # write harness/report/report.{html,md}, print the markdown
#   make report ARGS=--capture     # re-take the slow artefacts first (about a minute)
#   make report ARGS=--check       # regenerate and fail when the committed page has drifted
#   make report ARGS=--md          # print the markdown only, write nothing
REPORT_LEGEND ?= 0 every fact measured; 1 --check found drift; 2 a fact this page could not measure
.PHONY: report
report:
	uv run python scripts/report.py $(ARGS); rc=$$?; echo "report: exit $$rc — $(REPORT_LEGEND)" >&2; exit $$rc

# --- What the harness itself costs, and whether anyone uses it (harness/scorecard/) ---
# `make report` answers "what does the product do?". This page answers the other question, from the
# owners that already exist: the guarded runs' receipts (count, seconds, CPU, peaks, kills, tool
# mix, adoption), git (worktrees ahead, dirty trees, landing latency), the study table and the
# lanes' own logs. Same renderer as `make report`, so there is one page vocabulary.
# A row it cannot measure prints NOT MEASURED with the reason and the page exits 2 — never a zero.
# Receipt rows are volatile: `--check` compares only what a commit owns (the captured study row),
# and 2 there means this tree has uncommitted changes. A reader, not a gate: no target runs it.
#   make scorecard                 # write harness/scorecard/scorecard.{html,md}, print the markdown
#   make scorecard ARGS=--md       # print the markdown only, write nothing
#   make scorecard ARGS=--json     # the same page as data, for another tool
#   make scorecard ARGS=--capture  # re-take the study table from harness-local/.../STUDIES.md
#   make scorecard ARGS=--check    # 0 matches · 1 drift on a clean tree · 2 dirty tree
SCORECARD_LEGEND ?= 0 every fact measured; 2 a fact this page could not measure; under --check: 1 drift, 2 uncommitted tree
.PHONY: scorecard
scorecard:
	uv run python -m harness.scorecard $(ARGS); rc=$$?; echo "scorecard: exit $$rc — $(SCORECARD_LEGEND)" >&2; exit $$rc
# --- The reds ledger: fixed, or accepted with a reason and an expiry (scripts/reds.py) ---
# `12 · REDS` on the page is the count; this is the table a reader checks it against. A red the
# base carries is green-base debt: `fixed`, or `accepted` with a reason, an owner and an expiry in
# `evidence/reds.jsonl`. "Pre-existing" is not a status -- three lanes in one night each spent a
# turn proving a red was not theirs, and each was right and each still stood on a broken floor.
# The run is the two suites that report reds (about 140 s), then the ledger; `--from <junit.xml>`
# reuses a report instead of running, which is what a lane with no CPU to spare should use.
#   make reds                       # run the suites, then read the ledger
#   make reds ARGS=--json           # counts per ISO week, for a trend line
#   make reds ARGS="--from /tmp/junit.xml"
REDS_LEGEND ?= 0 nothing open and every acceptance valid; 1 an untracked, open, expired or regressed red; 2 it could not vouch for itself (dirty tree, no report)
.PHONY: reds
reds:
	uv run python scripts/reds.py $(ARGS); rc=$$?; echo "reds: exit $$rc — $(REDS_LEGEND)" >&2; exit $$rc
# --- The review ledger: a review is of a sha, it expires, a finding is a reds row (scripts/reviews.py) ---
# The seventh artefact of the kit and the only one that can overrule an author: it DISAGREES. One
# review on 14 Dec found seven checks running in no workflow, an `AGENTS.md` claim false in three
# copies and a report printing `—` with exit 0, each time against a confident and wrong summary.
# So a review is a row in `evidence/reviews.jsonl`, not a page: `subject_sha` is the bytes that
# were read, `expires` is when the verdict stops being a claim about today, and a finding names a
# `ref` that must be a row in `evidence/reds.jsonl` -- an unaddressed finding is a reds row, not a
# paragraph. The three reviews that predate the ledger (docs, workflow, instruments) are
# `backfilled: true` and quarantined from every coverage total, exactly like the claims register.
#   make reviews                    # every row: verdict, expiry, findings, the sha it is of
#   make reviews ARGS=--due         # stale or expiring rows; exit 1 when one is past its expiry
#   make reviews ARGS=--check       # 1 on a missing sha, a broken row or an untracked finding
#   make reviews ARGS=--json        # the same facts as data
REVIEWS_LEGEND ?= 0 every row honoured and no review expired; 1 a row this reader cannot honour, or a review past its expiry; 2 it could not vouch for itself (unreadable ledger, no repository)
.PHONY: reviews
reviews:
	uv run python scripts/reviews.py $(ARGS); rc=$$?; echo "reviews: exit $$rc — $(REVIEWS_LEGEND)" >&2; exit $$rc
# --- The second number: escapes per landed gate per week (scripts/escapes.py) ---
# For every gate that lands, how many defects of the class it was landed to kill still reach the
# tree: derived from `evidence/reds.jsonl` + `evidence/reviews.jsonl` + git, never a hand-kept
# list. A guard counts only when it is a gate the catalogue declares (a catalogue target, a script
# a gate runs) or a test its file defines at the sha the defect entered, and `introduced_at` must
# be a hex sha. `--since`/`--until` are YYYY-MM-DD; the reading is a LOWER BOUND over the rows the
# ledgers and git can decide, and the undecidable ones are printed with why.
#   make escapes                    # the reading over the window the reds ledger covers
#   make escapes ARGS="--since 2026-12-14 --until 2026-12-15"
.PHONY: escapes
escapes:
	uv run python scripts/escapes.py $(ARGS)
# --- The escape rate at the landing: did the shadow selection miss a test the truth run failed? ---
# The other escape question -- not "did the guard exist when the defect landed" (`make escapes`),
# but "did the selector that would have run this test pick it"? `make land-suite BASE=<tip>`
# records the landing's nodeid-level shadow selection at the tree's head sha (`observe affected
# --record`) and runs the full suite through `observe run land-suite`; both land in one lake at
# one sha, so this reader joins selection to truth run with no federation: NOT MEASURED / judged
# 0 not-selected failure pairs / K of N not-selected failure pairs, plus the over-selection
# (selected nodeids that passed over selected nodeids the run contained). One scorer, one
# denominator (`impact_numbers.escape_report` over `escape_scoring.compute_escapes`). A reader:
# exit 0 on every answer, NOT MEASURED included; exit 2 only for an argument it cannot honour.
#   make escape-rate                    # the last 20 recorded selections
#   make escape-rate ARGS="--last 5"    # a shorter window over the newest selections
#   make escape-rate ARGS=--json        # the same facts as data
#   make escape-rate ARGS="--from <visibility.duckdb>"  # read another lake file
.PHONY: escape-rate
escape-rate:
	uv run python scripts/escape_rate.py $(ARGS)
# --- The art critique: the review that can overrule a pixel count (scripts/reviews.py crit) ---
# Twenty minutes on one real page at 100 %, beside a world-class reference, no code. It prints the
# five questions -- what did you SEE FIRST · what did you SKIP · what could you not TELL · what
# would you CUT · what would you KEEP -- and records one row with `grid: "crit"` so the critique
# exists in `make reviews` from the first second, as `not yet worth reading` until a human answers
# it. It takes no screenshot and asks no model: the reviewer looks and writes. It refuses anything
# that is not a rendered artefact on disk (`NOT MEASURED (no page at <path>)`, exit 2) and it will
# not critique text, a directory or an empty file -- a critique of those is an essay about nothing.
PAGE ?=
.PHONY: crit
crit:
	@test "$(origin PAGE)" = "command line" || { echo 'usage: make crit PAGE=<a rendered .html/.png/.pdf on disk>'; exit 2; }
	uv run python scripts/reviews.py crit "$(PAGE)" $(ARGS); rc=$$?; echo "crit: exit $$rc — 0 one critique row recorded · 2 NOT MEASURED (no page at $(PAGE)) or the row already exists and nothing was written" >&2; exit $$rc

# --- The lane's life: how long work takes, and whether what landed stayed green (scripts/life.py)
# Derives four event types from records that already exist -- `lane.claimed` from the claim
# ledger, `lane.green` from the first scoped-gate run on that lane's branch, `landing.merged`
# from `git log --merges` with the `land(lane/x)` convention, `test.regressed` from the lake's
# green->red flip -- appends them to one events.jsonl, and prints one page: lead time p50/p95 with
# its exclusion count, change-failure over 30 days with the top regressions, wip age, and how
# many lifecycles are partial and which event is missing. It prints its cut (sha256 + bytes) so a
# number can be reproduced, and a missing end is `NOT MEASURED (… excluded: k)` -- never 0.
# Rows the deriver had to *infer* (a lane read off a branch name instead of the land convention)
# are `backfilled: true` and quarantined from every total, with the count on the page.
# Exits 2 only when there is no log to measure at all. ARGS=--json is the same facts as data;
# ARGS=--no-append renders the file without writing.
.PHONY: life
life:
	@uv run python scripts/life.py $(ARGS)

# ARGS=--sha <merge> [--base <ref>] [--keep] [--json]. Re-runs the integration gate *at* a
# landing's merge sha, in a scratch checkout it removes afterwards, and records the run in the
# lake with stage `land-gate` -- which is how `make life`'s `covered_by_gate` counter goes up on a
# sha that survives a prune. A sha no ref reaches is refused (exit 2) rather than gated: that
# refusal is the whole point, because a run on a dangling object covers every landing under it
# until `git gc` deletes the object and the coverage together.
# Exit 0 every gate green · 1 a gate red (named) · 2 the sha cannot be gated, so nothing was
# measured and nothing was recorded. Not in `make explain`'s gate catalogue: it judges a tree that
# is already merged, so a red names the past landing's health and never a call on yours.
.PHONY: land-gate
land-gate:
	@uv run python scripts/land_gate.py $(ARGS)

# --- Explaining a red gate (scripts/explain.py; facts in scripts/explain_gates.py) ---
# The question a newcomer asks in the first hour: this gate is red, what is it for? No id: one
# line per gate with what it proves, roughly its cost and when it runs. ARGS carries a gate or
# log-rule id, `--list`, or `--from-log <path|->` (a saved pytest/gate log; ANSI and OSC-8 colour
# is stripped first - that colour once produced a false PASS, commit 9e4ea688).
ARGS ?=
.PHONY: explain
explain:
	uv run python scripts/explain.py $(ARGS)

# --- The agent-facing gate, set up thin: frozen plain-English obligations with a checker and a ---
# witness each (`scripts/obligations_check.py`, `harness/obligations.toml`). Not wired into
# verify-static: the gate decision follows review of the spike (docs/harness/OBLIGATIONS.md).
# With no ARGS every rule runs and prints its state + cost; `ARGS="--base <sha>"` runs only rules
# whose applies_to matches the diff; `ARGS=--verify-witnesses` checks every witness exists;
# `ARGS="--freeze --version <N>"` is the owner action that bumps the version and the digest.
# Runner exit 0 accept · 1 reject (naming the broken rule ids) · 2 NOT MEASURED or refused.
# GNU make itself returns 2 for any failed recipe, so the stderr legend line carries the runner's code.
.PHONY: obligations
obligations:
	@uv run python scripts/obligations_check.py $(ARGS); rc=$$?; echo "obligations: runner exit $$rc — 0 accept · 1 reject · 2 NOT MEASURED or refused" >&2; exit $$rc

# --- The one read verb: named views as data, brief by default, --full / --json (scripts/view.py) ---
# `docs/projection-layer-design.md` §5: `make view ARGS="census"` prints the brief, `ARGS="census
# --full"` today's long page byte for byte, `ARGS="census --json"` the rows as JSONL. Views today:
# `census`, `walls`, `failures`, `claims` (the prediction register's page and rows). Unknown
# view or an empty store exits 2 rather than answering empty.
.PHONY: view
view:
	uv run python scripts/view.py $(ARGS)

# --- Worktree hygiene: one table and a safe pruner (scripts/worktree_prune.py) ---
# `make worktrees` prints every worktree (branch, HEAD, merged into origin/land/final5, ahead/behind,
# last commit, dirty) and its prune decision: `ARGS=--dry-run` prints the plan, `ARGS=--apply`
# removes only merged, clean, unprotected worktrees and deletes their branches, `ARGS=--json`
# prints the rows as JSONL. It refuses and names a dirty tree, unmerged branch, locked tree,
# recent worktree (touched in 2 h) and a reviewed-clean-but-unlanded lane ("queued"); it never
# touches the main/current worktree, /tmp/pi-bg, /tmp/wt-lf, main or land/final5. Declared
# non-gate in scripts/explain_non_gates_lane.py: the answer is the plan it prints.
.PHONY: worktrees
worktrees:
	uv run python scripts/worktree_prune.py $(ARGS)

# --- Settings explain: every Settings key from the model, without starting the app ---
# The repo rule: a setting changes a perceptible outcome, has a good default and takes one
# sentence to explain. The table is read from backend/app/config.py's pydantic model, so a field
# with no description shows in the MISSING line, never in a second hand-written list. Importing
# the class constructs no Settings, so no credentials, database or `.env` are needed.
#   make config                          # key · default · type · what it changes · source
#   make config KEY=edition_pages_max    # one key, plus the env vars that set it
# Exit 0 the model was read and the table printed (MISSING is a report, not a red) · 1 KEY=
# names no field · 2 NOT MEASURED the model could not be imported or read.
.PHONY: config
config:
	uv run python scripts/config_explain.py $(if $(KEY),--key $(KEY),)

# --- The door: `make help` is six static lines pointing at the four agent verbs and the routers ---
# A cold export was walked like a developer: `make` runs `scripts/setup.sh` and stops, `make help`
# was `No rule to make target 'help'`, and `make explain` -- the full inventory -- was announced by
# nothing, so the door was only found by choosing to read a page. The generated card that used to
# render here was a third router and was deleted by the owner's ruling (16 Dec); this door is a
# static echo of the four agent verbs in `docs/harness/MAP.md`, the full inventory (`make explain
# ARGS=--map`) and the question router (`docs/harness/README.md`), and nothing else.
# `scripts/tests/test_tool_inventory.py::test_first_minute` holds it: exit 0, three or more commands
# in the output that `make -n` resolves, and no more lines than this static ceiling.
.PHONY: help
help:
	@echo "recon   \`make find TERM=<thing>\` -- does it already exist?"
	@echo "claim   \`make lanes CLAIM=\"<file>\" LANE=<lane>\` -- who is editing this file?"
	@echo "check   \`make verify-changed BASE=<sha>\` -- tests and linters my change touches"
	@echo "gate    \`make land-gate\` -- the final gate before integration"
	@echo "Every target, and the decision it changes: \`make explain ARGS=--map\`"
	@echo "The harness standard, routed by a question: docs/harness/README.md"

# --- Instrument health: every declared instrument must refuse a malformed input (scripts/instruments.py) ---
# The bar in `harness-local/agent-workflow/MANAGER.md` says an instrument is maintained when it is
# invoked, consumed, and *proven able to refuse*. The first two are a grep; the third is a run, and
# on 14 Dec it was a person: a blind reviewer spent 75 minutes finding a `capacity-report` that
# printed `—` in every cpu_s column of a real receipts file and exited 0. This runs one malformed
# input at each declared probe and requires a non-zero exit *and* the phrase the refusal promised —
# an exit code alone cannot tell "refused this input" from "could not find its venv".
# It runs the module, never `make`: make answers 2 for any failed recipe, which would erase exactly
# the distinction this target exists to draw (`check_examples.py` calls it `make-masked`).
# The declared set is one tuple in the module: an instrument with no refusing input is not declared,
# and the honest place to record that is its census row, not a green tick from an easier probe.
# Exit 0 all refused, 1 an instrument answered what it cannot measure, 2 the filter selected nothing.
.PHONY: instruments
instruments:
	uv run python scripts/instruments.py $(ARGS)

# --- The corpus: a labelled, adversarial tree per instrument (harness/scenarios/) ---
# `make instruments` proves an instrument can refuse; this proves it is *right*. One generator
# builds each case as a mutation of a known-good temp tree (a git repo for `impact`, a page tree
# for the doc sweeps, a file for the spawn counter) and writes a labels file per instrument; one
# runner prints `instrument · cases · recall · precision · fallback-correct` and exits 1 below the
# floor declared, with its reason, in `harness/scenarios/run.py`. The cases are the ones that bit
# on 15 Dec: a conftest, a deletion, a dynamic import, a load site, an unimported module, a
# consumer past the depth cap, a planted phantom, a citation past the end of a file, a home path in
# prose, a page over the read cut, and the `Popen`/`CompletedProcess` pair. 2.4 s warm for 47
# cases (measured 15 Dec) -- fast enough for a gate, and it is one in `make selftest` (nightly).
# It is *not* a line in `verify-static` yet: a PR gate needs an entry in `scripts/explain_gates.py`,
# which was at its 948-line budget, and the row is the reversal once that file splits -- the same
# provisional note the `selftest` row carries. Until then the number is printed, not pretended.
#   make scenarios                                   # the table, and the red cases behind a miss
#   make scenarios ARGS="--instrument impact"        # one instrument
#   make scenarios ARGS="--keep /tmp/corpus"         # leave the trees and labels for a reader
.PHONY: scenarios
scenarios:
	uv run python -m harness.scenarios.run $(ARGS)

# --- Private feedback: the one command every brief carries (harness/README.md) ---
# A lane files 'obstacle → cost → smallest fix' the moment a real obstacle costs it time, so the
# observation is searchable and owned instead of a chat message that dies with the session. This is
# a thin alias, never a second path: `harness.py friction` validates the shape, redacts a secret
# and a home path, and writes the one private record. `@` because make would otherwise echo the
# observation itself onto the terminal.
OBS ?=
.PHONY: friction
friction:
	@OBS='$(OBS)' uv run harness/bin/harness.py friction "$$OBS"
	@d="$$(git rev-parse --git-common-dir)/tea-friction"; echo "inbox: $$d ($$(ls -1 "$$d" 2>/dev/null | wc -l | tr -d " ") record(s))"

# --- The concept index (ADR-0190 stage 0) ---
# The first question a lane asks: does a thing for this already exist? `make find` reads the whole
# index (shared and single-consumer) from .cache in well under a second; `make concepts ARGS=--write`
# regenerates docs/concepts.md from the tree (bare `make concepts` is the check), and the staleness
# test in scripts/tests fails until it is regenerated. Neither target moves, renames or unifies
# anything: the detector reports.
# `make concepts ARGS=--families` prints the UNHOMED signal (components sharing a last word).
TERM ?=
.PHONY: concepts find
concepts:
	uv run python scripts/concepts.py $(ARGS)

find:
	@test "$(origin TERM)" = "command line" || { echo 'usage: make find TERM=<term>'; exit 2; }
	uv run python scripts/concepts.py --find "$(TERM)"

# --- Context for one path (`scripts/context_map.py`): owner docs, CONTEXT.md, seams, tests ---
# `make where REL=<path>` prints the map record for one repository path. `PATH=` cannot work: make
# exports it into the recipe, so uv and git no longer resolve; `REL=` is the spelling, as in
# `make evidence REL=…`. The map itself is checked by `scripts/context_map.py --check`.
.PHONY: where
where:
	@if [ "$(origin PATH)" = "command line" ]; then \
		echo 'where: PATH= cannot work — make exports it, so uv/git no longer resolve. Use REL=…' >&2; \
		exit 2; \
	fi
	@test -n "$(strip $(REL))" || { echo 'usage: make where REL=<path>'; exit 2; }
	uv run python scripts/context_map.py "$(REL)"

# --- Which module owns this word, and what is it called there (`scripts/owns.py`) ---
# `make find` answers "does a concept already exist" and `make measure` "which command prints a
# number about it". This answers the third question, the one four blind lanes each lost 6-25
# minutes to: "which file owns this concept, and what is it called there?" The lane's own words:
# "the vocabulary is split across four files with no map - the refusal is in `flow/picture_width.py`,
# the vocabulary in `contracts/picture_scale.py`, the rate in `styles/magazine/pictures.json`, the
# re-check in `critic/rules/picture.py`, and none of them greps for 'enlarge'." Every row is
# derived on the run from five sources (contracts, the critic rule registry, decision functions,
# constants and style rows, and the tests that assert them) with `file:line`, the identifier it is
# called by there, and the kind of ownership -- no hand-written map. A word with no contract owner
# also gets the tree's own word for it: the words written on the same prose line anywhere in
# `backend/app` (a shared line is the tree's claim that two words name one thing, and the row
# prints that line, so a reader can disagree), which is how a reader's `enlarge` reaches
# `contracts/picture_scale.py`, whose words are `upscaled` and `max_factor`. A word nothing owns
# exits 2 and names the nearest words the index does hold, never a green empty table.
#   make owns TERM=enlarge            # the owners, the bridge, and no prose
#   make owns TERM=caption ARGS=--all # every row, not the first ten
#   make owns TERM=air ARGS=--json    # the rows as data, for a caller
owns:
	@test "$(origin TERM)" = "command line" || { echo 'usage: make owns TERM=<word> (e.g. enlarge)'; exit 2; }
	uv run python scripts/owns.py "$(TERM)" $(ARGS)
# --- The one text search (`scripts/repo_search.py`) ---
# `make find` answers "does this concept exist"; this answers "where does this string appear", and
# it exists because bare `rg` returned 127 in three lanes in one night while `command -v rg`
# succeeded -- empty stdout that reads exactly like "no matches". It resolves a binary **by running
# it** (`rg` on PATH, the absolute `~/.pi/agent/bin/rg`, `git grep`, `grep -rn`), prints
# which one it used and what that one hides, and refuses with exit 2 when none runs. It also refuses
# to report a miss until the same binary in the same tree finds the known-present control phrase
# (`make search-selftest`'s, one owner), because a blind search is the only thing that imitates an
# absence. `ARGS` passes the tool's own flags: `ARGS=--no-ignore` walks what `.ignore` hides,
# `ARGS=-i` ignores case.
# Exit 0 the search ran and answered (hits, or a proved miss) · 2 the search did not run.
#   make search TERM=rank                          # the search a lane should type first
#   make search TERM=rank ARGS=--no-ignore         # including the gitignored trees
.PHONY: search
search:
	@test "$(origin TERM)" = "command line" || { echo 'usage: make search TERM=<pattern>'; exit 2; }
	uv run python scripts/repo_search.py "$(TERM)" $(ARGS)

# --- Which command prints a number about this noun (`scripts/measure.py`) ---
# `make find` answers "does a concept already exist"; this answers the other half of the two blind
# lanes' failure: the prose is findable in a minute and the *measurement* cost 25 and 38 minutes,
# because nothing mapped a domain noun to the reporter that prints a number about it. Every row is
# derived on the run -- a `__main__` module printing a number, a critic rule id, a command in the
# index, or the test that pins the number -- so there is no hand-written map to rot. An unknown
# noun exits 2 and names the topics the index does hold, never a green empty table.
measure:
	@test "$(origin TERM)" = "command line" || { echo 'usage: make measure TERM=<noun> (e.g. spreads)'; exit 2; }
	uv run python scripts/measure.py "$(TERM)" $(ARGS)
# --- Search truth: is a search's silence an answer, or a blind spot? ---------------------------
# On 15 Dec a blind lane searched for a phrase, got nothing, and spent five minutes re-running with
# different flags: an empty result and a broken search print the same nothing. Two facts made that
# undecidable — `.gitignore:12` hides `harness-local/` (so a root search cannot see the standard or
# the briefs, and said so nowhere), and an `rg` exit code of 1 (searched, absent) and 2 (never ran)
# arrive with the same empty stdout. This page proves both halves on a phrase known to be in a known
# file and a phrase known not to exist, then prints the paths a search does *not* look at. It also
# fails when the `.ignore` whitelist widens back onto corpus/cache/review (the whitelist used to
# re-include all of `harness-local/`: 5709 files, 3.4 GB per root search) and when the `.ignore` is
# missing from a worktree (prose invisible: 442 files, 373 of them briefs). Exit 0 every half held ·
# 1 a half is blind, named on the page · 2 nothing could be measured — never green.
.PHONY: search-selftest
search-selftest:
	$(KIT_GUARD) uv run python scripts/check_search_truth.py $(ARGS); rc=$$?; echo "search-selftest: exit $$rc — 0 every half held · 1 a half is blind · 2 not measured" >&2; exit $$rc

# --- The premise index (`evidence/facts.jsonl`) ---
# 28 of 30 lanes recorded a false brief premise and 44 of 55 were mechanical (22 a path that was
# not there, 13 a number that moved, 7 a `make` target that does not exist). Each is answerable by
# ONE command before the lane starts, so the index is generated from the tree and checked against
# it, never written by hand: a premise that stops being true is a red row naming itself rather
# than a paragraph nobody rechecks. A brief pastes one line (`make fact ID=...`) instead of the
# paragraph it used to write -- 54 267 B read vs 273 B routed for the run-dir question, 199x.
ID ?=
.PHONY: facts fact
facts:
	uv run python scripts/facts.py $(ARGS)
fact:
	@test "$(origin ID)" = "command line" || { echo 'usage: make fact ID=<fact-id>   (every id: make facts ARGS=--list)'; exit 2; }
	@uv run python scripts/facts.py --id "$(ID)"

# --- A brief's own premise rows (`scripts/brief_check.py`) ---
# Six of nine briefs in one night carried a false premise and four of those hid work: a fix
# re-derived after it had landed, "25/26 guards bit" over two unmeasurable gates, a dedupe key
# that collapses six runs. The premise index above answers the tree; this answers ONE brief's own
# `| premise | command |` rows, before the lane reads four files, and refuses rather than warns.
# The lane's second command: `make brief-check BRIEF=harness-local/agent-workflow/briefs/x.md`.
# Exit 0 every verifiable row OK · 1 a row ABSENT/DRIFTED (named, with its exit code) · 2 nothing
# was verifiable (no table, or a table of prose). BRIEF= empty sweeps the active set and counts.
BRIEF ?=
.PHONY: brief-check
brief-check:
	@uv run python scripts/brief_check.py $(BRIEF)

# --- The law gate: a rule names where it is true, and only artefacts that exist (scripts/law_check.py) ---
# `rev-law-2` measured the queue a reader treats as law: 12 hold, 10 stale, 6 unverifiable, and
# 1 of 28 mechanically enforced -- the other 25 prose. The class it named is not "a rule was wrong"
# (a rule may be wrong and be corrected) but "a rule asserts an artefact the tree does not have, and
# nothing can tell that rule from one that landed": §42 named `make quick`, §49 a resolver, §60 and
# §62 a clamp and a `reap` target, §63 three scripts. None exist at the head, and all of them read
# exactly like §54, which does. A prose rule cannot be falsified, so this gate does not judge truth:
# it judges that every rule's first line says LANDED @ <sha> / UNMERGED @ <branch> / PROSE, that the
# paths and targets it names are in the tree at HEAD, and that a LANDED sha is an ancestor of HEAD.
# An honest unlanded plan still passes: `UNMERGED @ <branch>` resolves its paths against that branch
# and the page says which branch carries them. A path asserted *absent* is struck (`~~scripts/x.py~~`):
# the strike is resolved against the tree like the path it names (basename in any directory, case
# folded) and printed only when the tree has no such name, so §46 can name the phantom row it deleted
# without re-asserting it.
# Exit 2 on a dirty tree, because a path that exists only because you just created it is not a fact
# about the tree -- the audit would pass on an uncommitted file and fail on the commit.
# The legend is printed by the script itself (`law_check.LEGEND`), so this recipe keeps no copy of it:
# two homes for one fact is how the "printed as struck" line above went stale against the code.
.PHONY: law-check
law-check:
	@$(KIT_GUARD) uv run python scripts/law_check.py $(ARGS); rc=$$?; echo "law-check: exit $$rc — $(LAW_LEGEND)" >&2; exit $$rc

# --- Who owns this fact (scripts/who.py) ---
# The question a lane asks next, once `make find` has said a thing exists: where the value comes

# --- Who owns this fact: DEMOTED to one line (audit 14 Dec, `evidence/audit/TARGETS.md`) -----
# `make who` mapped one fact across six indexes (origin, producer, contract, client, renderer,
# asserter, importers, gates). Nothing invoked it, nothing consumed it, and it never appeared in a
# single receipt: `scripts/who.py` and its 519-line test were maintained for a habit, not a reader.
# The one line it stood for, for the question a lane actually asks next -- where does this value
# come from and what breaks if it changes:
#   git grep -n '<fact>'            # every spelling you can think of, plus `make find TERM=<fact>`
# `make find` (scripts/concepts.py) is the index that stays: it answers *does a thing for this
# already exist*, which is the question two reinstated lanes actually needed.
# --- Memory map: DEMOTED to one line (audit 14 Dec, `evidence/audit/TARGETS.md`) ------------
# `make mem-map` was a target with no invoker and no reader: `scripts/mem_profile.py` writes the
# per-file rows, `scripts/cost.py` imports it as a library, and the wrapper existed only to add a
# cap and a name. The one line it stood for, unchanged -- 3072 MB per file, 330 s outer cap, the
# guard's own shard hint on a selection that does not fit:
#   sh scripts/memguard.sh 3072 330 uv run python scripts/mem_profile.py --globs 'backend/tests'
# `--report` instead of `--globs` prints what the lake already knows, which is free.
# --- The merge verdict: one block that answers "should I merge this change?" --------------
# `make explain` answers "what is this red for?"; this answers the question a lane actually
# asks, in one block whose first line is the answer and whose body is the basis for it.
# Three states, because two would lie: SAFE TO MERGE / NOT SAFE: <one reason> / UNKNOWN:
# <what is missing>. A gate that did not run, a suite run that covered part of the tree, a
# changed file outside every scope and a red with no base run to attribute it all say UNKNOWN
# -- so an absence can never read as a pass. Absence is UNKNOWN and never NOT SAFE, and a
# gate that ran vacuous ("nothing changed") is reported without manufacturing a verdict
# (ADR-0194). It runs none of the work again: static delta and the size gate run (~5 s), the
# suite comes from the runs the lake already recorded at this sha, coverage measured
# against verify_tally's own file list. Exit 0 SAFE, 1 NOT SAFE, 2 UNKNOWN (the observer's
# "no evidence" code), 3 usage. ARGS carries --base <ref>, --json, or --slow, which adds the
# mutation (sabotage) guard set. The base is the sha this lane's claim recorded when it
# claimed these paths, so a lane inside a stack diffs its own work and not its siblings';
# BASE=<ref> or LANE=<name> overrides, the way `make lanes LANE=` names a lane.
# `$(origin BASE)` is the guard, not `$(BASE)`: a command-line BASE sets it for every target, so
# reading it unconditionally would pass a base on a bare `make verdict` and silently undo the
# lane's own base -- the substitution this change removes.
# See docs/testing-visibility.md.
#
# `make` returns 2 for ANY failed recipe, so `$?` cannot tell NOT SAFE (1) from UNKNOWN (2):
# the tool's own code is printed on the last line this target prints (the mttc rule), to
# stderr so that ARGS=--json keeps its output parseable.
VERDICT_LEGEND ?= 0 = SAFE; 1 = NOT SAFE; 2 = UNKNOWN, unmeasurable; 3 = usage
.PHONY: verdict
verdict:
	@uv run python scripts/verdict.py $(ARGS) $(if $(filter command line,$(origin BASE)),--base "$(strip $(BASE))",) $(if $(strip $(LANE)),--lane "$(strip $(LANE))",); rc=$$?; echo "verdict: exit $$rc — $(VERDICT_LEGEND)" >&2; exit $$rc

# --- The lane's fast gate: four stages, ≤ 60 s (scripts/quick.py) ---------------------------
# `verify-fast` is ~700 s and the suite ~284 s, so a lane asking "did *I* break something" ran
# neither and shipped. Changelog 34 is the receipt: every scoped gate green, and two cheap
# tree-shape gates red on the commit (`test_no_file_under_scripts_gained_a_raw_runner`, and
# `test_the_scan_reads_this_tree` after a `STATE.md` lost its headings). Both live in the suite
# and neither needs it. So this is the 20 s path over the steps that are cheap *and whole-tree*:
# tree-shape (each candidate discovered, measured, and included only under 5 s), the scoped
# linters on your files, `check_sizes --changed`, and the tests the lake says your change can
# reach. Every stage prints its seconds and every skip, because a silent skip is a lie with good
# manners. A changed file with no coverage edge prints `affected: unknown (<file> — no run
# executed it)`; with no edge anywhere it falls back to the fast gate's manifest and says so.
# The base is `base_refusal.start_sha()` (the upstream merge-base), never `origin/main`; a run
# that cannot name one refuses exit 2 with `pass BASE=<sha>`. `$(origin BASE)` is the same guard.
# It cannot see a logic bug, a cross-cutting change, the frontend type gate, anything under
# `scripts/` or `harness/` (coverage_collect skips both), or a red already on your base.
# 0 green, 1 red, 2 could not be measured (and no stage is red) -- see the named stage; a dirty
# tree is reported, never fatal. make reports 2 for any failed recipe, so the tool's own code is
# the last line it prints. See docs/harness/HOWTO-tooling.md and `make explain ARGS=quick`.
# ADR 0195 puts the two recordable populations here, where a lane asks what the affected stage can
# see: `scripts/denominator.py`'s `recordable_line`, the facts the deleted `quick` registry row held.
.PHONY: quick
quick:
	@uv run --no-project python -c "from scripts.denominator import recordable_line; print(recordable_line())"
	@$(KIT_GUARD) uv run python scripts/quick.py $(ARGS) $(if $(filter command line,$(origin BASE)),--base "$(strip $(BASE))",); rc=$$?; echo "quick: exit $$rc — 0 = green; 1 = red; 2 = could not be measured (and no stage is red) — see the named stage" >&2; exit $$rc

# --- The tier census: the proposal's own number, re-derived from the table beside it ----------
# `evidence/tier/counts.py` sums `table.tsv` and refuses to exit 0 unless `PROPOSAL.md` carries the
# line it just computed. It had exactly that shape and **no invoker** for a day: a lane deleted nine
# stale rows from the table, every gate on the tree stayed green, and the census alone went red —
# 0 before, 1 after — because no target, workflow or harness row ran it. So it is a row in
# `harness/selftest.toml` (`make selftest`, nightly) and it has this target to be run by. A census
# that agrees with itself cannot report drift; it has to be checked by something that is not it.
#
# `python3`, not `uv run python`: stdlib only, and the selftest row runs this inside a 20 s cap.
.PHONY: tier-census
tier-census:
	@python3 evidence/tier/counts.py $(ARGS)

# --- Vocabulary: a page may not name a verb the tree does not have -------------------------------
# 21 make targets were named in tooling pages and defined nowhere (`make board`, `make impact`,
# `make interview`, `make routine`, `make worktrees`): the page said "use this", the tool said
# "there is no this", and the agent either invented a substitute or spent a turn guessing.
# Enforced on what a lane reads NOW (`docs/harness/`, `AGENTS.md`, `briefs/HEAD.md`); a prompt for
# a finished lane is history and only printed. Backticks are the heuristic -- `make the page valid`
# is English, `` `make selftest` `` is an instruction -- so prose cannot red this gate.
.PHONY: vocabulary
vocabulary:
	@$(or $(wildcard .venv/bin/python),uv run python) scripts/vocab.py

# --- The integration gate: does every instrument still answer, refuse, and get invoked? ------
# `make selftest` runs `harness/selftest.toml` — one row per instrument, each with a valid input
# (it must answer with a line carrying a value), an invalid one (it must refuse: `NOT MEASURED`,
# exit 2, or a line naming the absence), a timeout and an invoker — then scans `harness/` for an
# entry point in no row (`UNREGISTERED (new)` is a red). The three defects this exists for stayed
# live for hours because nothing ran the instruments: `capacity-report` printed `—` with exit 0,
# bare `make reds` did not run (`no report to read at None`), and `scorecard` crashed where
# `studies: []` was refused. A 90 s script would have caught all three; a 75 min blind review did.
# 90 s for the whole page, and it runs **instruments only** — no tests, no composes, no renders,
# because a suite inside the gate would recreate the slowness it avoids. Exit 0 all green, 1 any
# answer/refusal/invoker/registration failure, 2 dirty tree (it cannot vouch for itself) — the same
# three codes as `report --check` and `reds` — and `make` reports 2 for any failed recipe, so the
# real code is the page's last line (`selftest: exit 1 — 1 red(s)`), never make's. Registering a
# new instrument is part of building it:
# a row in harness/selftest.toml with its `entry` and its `invoker`, or a `[[registered]]` line
# saying why it is a helper rather than a gate. ARGS=--only <name> prints one row alone, which is
# the fastest way to answer "is my instrument registered, and does it still refuse?".
.PHONY: selftest
selftest:
	$(KIT_GUARD) uv run python -m harness.core.selftest $(ARGS)

# --- Parameter proofs: which numbers a lane acts on, and the input that moves each one -------------
# The standard (VALIDATION §I3): every instrument that prints a number a lane acts on carries a
# parameter proof — change one input whose effect is predicted, assert the number moved *in that
# direction*, hand the input back and assert `git status --porcelain` is what it was. This target
# is the page: one row per registered number with the proof it has, and a 12th instrument cannot
# print a number quietly, because `harness/parameter_proofs.toml` is not its own denominator — every
# `expect = row` instrument in `harness/selftest.toml` with no row here is printed by name.
# Exit 0 every registered number moved and came back · 1 a proof is red (the number did not move,
# or a fixture left the tree dirty) · 2 at least one number has no proof — NOT MEASURED, never
# green. `ARGS=--only <name>` runs one proof. A proof is not a pytest test on purpose: it edits
# files other lanes' tests read, so it runs one at a time here, never inside `-n auto`.
.PHONY: parameter-proofs
parameter-proofs:
	$(KIT_GUARD) uv run python scripts/parameter_proofs.py $(ARGS); rc=$$?; echo "parameter-proofs: exit $$rc — 0 every number moved · 1 a proof is red · 2 a number has no proof" >&2; exit $$rc

# --- Defect replay: how many shipped defects would this suite have caught? -------------------
# Git history is the labelled dataset: a `fix:` commit that also added a python test is a defect
# the suite missed, and the test it added proves the fix was real. This replays each one backwards
# — the parent tree plus only the test side — and reports CAUGHT / MISSED / an error class. One
# replay is ~10 s (0.3 s worktree, 0.9 s `uv sync`, ~4 s pytest under memguard, 1.3 s teardown) on
# this tree; the counts, which do not move with load, sit beside every clock. `--sample 0` prints
# the dataset alone. Refresh the checked-in corpus with:
#   make defect-replay ARGS='--sample 20 --control --corpus scripts/defect_corpus.json'
# `scripts/tests/test_defect_corpus.py` fails if an entry's sha stops resolving or a `caught`
# entry loses its recorded red run.
.PHONY: defect-replay
defect-replay:
	uv run python scripts/defect_replay.py $(ARGS)

# --- Cost: what a selection costs, before you pay it (scripts/cost.py) ---
# CMD is the command a lane is about to type. make expands it into the recipe and sh word-splits
# it, so quote the whole value: `make cost CMD='pytest backend/tests -m "not slow"'`. ARGS passes
# the tool's own flags: ARGS='--cap 2000' answers the question that kills lanes -- fits / would be
# killed at 2000 MB / unknown while a file has no recorded peak -- and ARGS=--record measures each
# file under scripts/memguard.sh first, then answers both halves. It prices a pytest selection,
# not a gate (`make explain ARGS=<gate>` owns that), names every file it cannot price instead of
# printing 0, and exits 2 when it measured nothing. make turns any failing recipe into its own
# exit 2, so the tool's own code (1 = some files unknown) is the last line it prints; `uv run
# python scripts/cost.py -- <cmd>` returns it as a code.
CMD ?=
.PHONY: cost
cost:
	@test -n "$(strip $(CMD))" || { echo 'usage: make cost CMD="pytest backend/tests/test_x.py" [ARGS="--cap 2000|--record"]'; exit 2; }
	uv run python scripts/cost.py $(ARGS) -- $(CMD)

# --- Capacity: what each command class costs, then the rung the queue books (docs/testing-visibility.md) ---
# The design of record is `docs/harness/CAPACITY.md`, and the correction that
# governs it is the owner's: the scarce resource is **CPU, not RAM**. Tests were saturating the
# machine and slowing the owner's own work while the 2.3 GB peaks never hurt, so this reads `cpu_s`
# (utime+stime, written by `scripts/memguard.sh` since the capacity lane) beside wall `seconds`.
# Per command class -- from a mapping printed with the table, so a number can be argued with -- it
# prints n · peak p50/p95 · cpu_s p50/p95 · seconds p50/p95 · kills, then the weight table the CPU
# queue books: `cpu_s p95 / seconds p50` cores at n >= 5, the named RAM tiers for rows that predate
# `cpu_s` (and says `tier from ram (no cpu_s in these rows)`), `tier unknown (0 receipts)` for a
# class with none (an unmeasured class must not read as free). p95 only at n >= 5 (`n<5, not
# reported`, never extrapolated from two rows); a row with a null peak is excluded *and counted*; a
# kill is exit 124/137 or `seconds` within 2 s of the cap, and the page names which rule fired; a
# class whose runs all died of their cap says `p95 is a lower bound` rather than presenting the cap
# as the work's duration. ARGS=--json is the same table for the queue. Exits 2 when it measured
# nothing -- an empty table would read as "everything is cheap", the same rule `make cost` follows
# -- and 2 again when *no* row carries `cpu_s`: a page whose own heading is unmeasured (every cell
# `—`) is not a cheap page, and the RAM fallback printed under it is then a guess wearing a CPU
# label. The peaks and wall times are real, so the page still prints; the exit code is the verdict.
.PHONY: capacity-report
CAPACITY_LEGEND ?= 0 priced, at least one class reports cpu_s; 2 NOT MEASURED: no receipt row, or no row carries cpu_s
capacity-report:
	uv run python -m harness.core.capacity report $(ARGS); rc=$$?; echo "capacity-report: exit $$rc — $(CAPACITY_LEGEND)" >&2; exit $$rc

# --- Adoption: did this session reach for the newer form, per lane and not per invocation (scripts/adoption.py) ---
# On the night of 15 Dec the harness built a better form of three commands and the lake shows lanes
# typing the old one: bare `uv run pytest` instead of `make tests` (it exits with `| tail`'s code and
# leaves no receipt naming the selection), whole-tree `make verify-static` instead of
# `make verify-static-changed`, `make verify-fast` instead of `make verify-changed`. Nothing told
# them. This is the page that does, and its unit is the **session**, never the invocation: one lane
# running bare pytest forty times is ONE bypassing session, because the manager's question is "did
# my brief route anyone to the better command" and forty cannot answer it. Columns: commands (lake
# rows) · scoped (the newer form) · receipts (a `kit` the guard corroborated, the only thing
# `harness/session/receipts_rows.py` lets anything call adoption) · bypasses (which old forms) ·
# first command -- the form, never its arguments, since a `cmd` can carry a path or a token. The
# denominator is printed: sessions in the lake · with any command · with a receipt, because
# `0 of 0 measured` (nobody worked) and `0 of N` (nobody bypassed) are the same green number on a
# page that omits it. Exits 2 when the lake is absent or unreadable, and 2 when it holds no session
# -- absence is not a pass, the rule `make cost` and `make capacity-report` already follow. The lake
# is resolved through its owner (`lake_receipts.receipts_path`, i.e. `home.run_root`), so a linked
# worktree reads the shared lake and never a path typed into this recipe. `ADOPTION_ARGS=--path FILE`
# reads another lake, and the flag's name is not `ARGS` on purpose: GNU make puts a command-line
# variable into the recipe's MAKEFLAGS, so `make selftest ARGS=--only adoption` re-imports
# `ARGS=--only adoption` into the `make adoption` that row runs -- measured on this lane, the row's
# valid probe refused with `no such argument ['--only', 'adoption']` and exit 2 while the same
# command passed outside make. A per-target name is the only spelling a nested make cannot rewrite.
# Windows, because a rate is a fraction of a *period* and the lake grows while it is read:
# `ADOPTION_ARGS="--since 2026-12-15T00:00:00Z --until 2026-12-16T00:00:00Z"` cuts one, and two
# checkouts that state the same window over the same lake print the same fraction -- which is what
# makes the number auditable rather than remembered. `unparsed:` is printed even at 0: a skipped
# line leaves every denominator, so its count is part of the answer and never a footnote.
# The same fraction is also a canned report over `visibility.duckdb` (`make visibility-report
# REPORT=receipt-adoption`), computed from the verdict the ingest stored: two stores, one
# classifier, so agreement is a fact about the lake and a disagreement names a defect in it.
# Registered as an `[[instrument]]` in harness/selftest.toml.
.PHONY: adoption lake
ADOPTION_LEGEND ?= 0 the rate is printed; 2 NOT MEASURED: no readable lake, or no session in it
adoption:
	@uv run python scripts/adoption.py $(ADOPTION_ARGS); rc=$$?; echo "adoption: exit $$rc — $(ADOPTION_LEGEND)" >&2; exit $$rc

# `make lake` is `make adoption` under the name the audit uses, plus the one thing `adoption`
# leaves implicit: the window this fraction is over, stated by the caller or by the data, never
# assumed. One printer, two names, so a reviewer who asks "what does the lake say" and a manager
# who asks "did my brief route anyone" cannot be shown two different numbers.
lake:
	@uv run python scripts/adoption.py $(ADOPTION_ARGS); rc=$$?; echo "lake: exit $$rc — $(ADOPTION_LEGEND)" >&2; exit $$rc
# --- Session telemetry: what this repo can say about turns without owning a harness ---
# The contract is harness/session/README.md: one content-free row per turn, produced by a telemetry
# plugin and read here. With no plugin installed the page prints NOT MEASURED and still shows the two
# sources that are ours -- the guarded runs the guard already wrote (the only trace a human who runs
# commands without an agent leaves) and the lane work logs the utilization study comes from. Exit 0
# either way: an absent source is a state of the world, not a failure. ARGS=--json prints the
# aggregate, --check reprocesses the committed cuts and reports drift in evidence/session/aggregate.json.
.PHONY: session-report
session-report:
	uv run python -m harness.session.report $(ARGS)

# --- The blind adoption trial: does an agent find the toolbelt unasked? ---
# `ADOPTION-TRIAL.md` pre-registered C2 (>= 3 of 12 blind sessions discover and invoke the scoped
# tool) and C3 (B1 waiting on a long command leads the wall-time classes), and nothing scored them.
# This reads the receipts lake through `run_root()` -- the path `lake_receipts.py` owns -- folds rows
# into sessions per lane (split on a silence longer than `GAP`, default 1800 s), and prints one row
# per session plus the arm aggregate and both claims with their denominators. `LANES=trial,adopt`
# selects lanes by id and `SINCE=<iso>` by start; neither prints the whole lake -- the arm is what
# the manager asks for. **Per session, never per invocation.** Exit 0 measured, 2 cannot measure
# (no lake, an unreadable one, or an empty selection), and an empty blind arm prints
# `0 of 0 measured` -- never `0 of 12`, which would be an invented denominator. A claim the data
# cannot answer is named as unscorable with the field that would fix it, not filled in. Not a gate:
# its subject is the trial's bookkeeping, not the code under review.
LANES ?=
SINCE ?=
.PHONY: trial-report
trial-report:
	$(or $(wildcard .venv/bin/python),uv run python) scripts/trial_report.py $(if $(strip $(LANES)),--lanes "$(strip $(LANES))",) $(if $(strip $(SINCE)),--since "$(strip $(SINCE))",) $(ARGS)
# --- The lane registry: who is editing what, right now (docs/lanes.md) ---
# Nine lanes shared one checkout and nothing said which paths were claimed, so a finished lane's
# file was copied over an unfinished lane's work. CLAIM="a.py b.py" LANE=<name> writes an advisory,
# expiring claim on 1-5 files; ARGS='--check <path>' names the holder and since when (exit 0 free,
# 1 someone else holds it, 2 usage); ARGS='--release' drops this lane's claim and ARGS='--prune'
# the stale ones (90 min by default, or when the claiming lane is gone). The ledger is one per
# clone, in <git-common-dir>/tea-lanes: every worktree of a clone shares it and nothing about it is
# committed. Advisory by design — a check never blocks a write. A claim also records the content of
# each path it holds, so `--check` and this listing print `content changed 11:06 (blob 3f2a ≠ 91bc)`
# beside a claim whose file moved under it: names cannot notice a revert and a rewrite, and one did.
# The interpreter is the checkout's
# own when it exists: `uv run` costs ~30 ms a call on a command that is a file read, and this one is
# run before every write to a shared file. (`PATH=` must never be the variable name: make exports a
# command-line variable into the recipe, so `PATH=<path>` would stop `uv` and `git` resolving.)
LANE ?=
CLAIM ?=
.PHONY: lanes
lanes:
	$(KIT_GUARD) $(or $(wildcard .venv/bin/python),uv run python) scripts/lanes.py $(if $(strip $(CLAIM)),--claim "$(strip $(CLAIM))",) $(if $(strip $(LANE)),--lane "$(strip $(LANE))",) $(ARGS)

# --- A lane's FIRST command: open the work log and its sidecar before the first probe (LAW-QUEUE 68) ---
# The trial's strict rung read `## LOG` in 0 of 10 work logs and every surviving timestamp was
# `null`, because the sidecar was opened *after* the first probe — a clock reading taken late has
# to be remembered, and a remembered stamp is not evidence. `make lane-start LANE=<x>` writes the
# `## LOG` header and its opening row with `"t": <ISO now>, "stamp": "observed"`, opens the
# sidecar through the same resolver as `make evidence` (one writer, one root), and prints the three
# rungs the trial scores. Idempotent: a second run in the same lane appends nothing.
.PHONY: lane-start
lane-start:
	@test -n "$(strip $(LANE))" || { echo 'usage: make lane-start LANE=<lane>   (run it FIRST, before the first probe)'; exit 2; }
	$(KIT_GUARD) $(or $(wildcard .venv/bin/python),uv run python) scripts/evidence.py --lane-start "$(strip $(LANE))"

# --- The work-log rules, as one command every caller shares (LAW-QUEUE 71) ---
# §10 (one row per kit verb) and the `## LOG` block the trial's strict rung reads (LAW-QUEUE 68),
# in `harness/devx/` — tracked since §71, because two rules over lane logs that lived in a
# gitignored `tools/` directory were neither reviewable nor measured by `check_sizes`. **One
# runner** so a lane, CI and the trial call the same command instead of three copies of it.
# **Enforced means tracked**: `evidence/worklogs/lanes/*.md` is the set a red can be fixed in, and
# the gitignored corpus under `harness-local/` is counted report-only — which is also why the same
# commit answers the same in a worktree that never received a `harness-local/`. Exit 0 every
# enforced log passes, 1 a tracked log is red (named, with its fix), 2 measured nothing.
# `ARGS=--verbose` prints every log; `ARGS=--summary` is the per-verb roll-up. Its own tests:
# `uv run pytest harness/devx/tests -q`. Declared non-gate in the census (`make explain log-lint`):
# it reports on lane logs, not on the product, and no `verify-*` chain calls it.
.PHONY: log-lint
log-lint:
	$(KIT_GUARD) $(or $(wildcard .venv/bin/python),uv run python) harness/devx/worklog_lint.py $(ARGS)

# --- Where evidence goes: the clone's copy, never the worktree's (scripts/evidence.py) ---
# `git coworktree add` carries `harness-local/` (it is in `.worktreeinclude`), so a worktree has
# a COPY of the evidence dir. A lane that writes there has written where no one reads: on 14 Dec
# one lane's RESULT.md and its work log sat in a worktree copy and nearly went with the worktree.
# `make evidence REL=<path>` resolves under the SOURCE checkout's evidence dir, creates the
# parents, and prints the absolute path and nothing else, so `P=$(make evidence REL=x.md)` works.
# `ARGS=--touch` creates the file too.
#
# **Not `PATH=`**, though that is the obvious name: make exports a command-line variable into the
# recipe, so `make evidence PATH=lane/RESULT.md` loses `uv`, `git` and `mkdir` (`/bin/sh: uv:
# command not found`, measured). The first recipe line refuses that spelling by name instead of
# letting it fail 40 lines later; `make lanes` prints the same root so the two cannot disagree.
REL ?=
.PHONY: evidence
evidence:
	@if [ "$(origin PATH)" = "command line" ]; then \
		echo 'evidence: PATH= cannot work — make exports it, so uv/git no longer resolve. Use REL=…' >&2; \
		exit 2; \
	fi
	@test -n "$(strip $(REL))" || { echo 'usage: make evidence REL=<path under evidence/> [ARGS=--touch]'; exit 2; }
	$(or $(wildcard .venv/bin/python),uv run python) scripts/evidence.py "$(REL)" $(ARGS)

# --- The orphans a dead lane leaves behind (scripts/reap.py; LAW-QUEUE 60, mechanism 2) ---
# A killed agent reparents its `pytest` tree to `launchd` and the tree keeps running: two background
# jobs were measured still running after the lane that started them had ended, and repeated freezes
# x relaunches ACCUMULATE them. So the machine dies while CPU and RAM look fine at a glance.
#
# `make reap` lists them with RSS and age -- a parent that is gone (`ppid` 1), or a worktree with no
# live claim and no commit in 30 minutes -- and kills NOTHING without `--execute`, which ends its
# receipt line `reaped N process(es), M MB`. A process whose lane holds a live claim is never
# touched, and a rule-2 row (a quiet worktree, the weaker witness) also needs --quiet-worktrees.
# ARGS=--json is the same facts as data. Exit 0 nothing to reap · 1 candidates listed, none killed
# · 2 usage. `make ops` runs it first: the supervisor is the one command that already knows what
# the night should leave behind, and it reports the receipt line on its page.
.PHONY: reap
reap:
	@$(or $(wildcard .venv/bin/python),uv run python) scripts/reap.py $(ARGS); rc=$$?; echo "reap: exit $$rc — 0 nothing to reap · 1 candidates listed, nothing killed · 2 usage" >&2; exit $$rc

# --- The unattended night (scripts/ops.py): one command, in order, stopping on a hard failure ---
# The first command of a loop with no owner awake. It runs, in this order: `selftest` (a red there
# stops the run, because every number after it is decoration), the ordered landing queue (**measured,
# never merged** -- a merge is a person's decision), `report`/`scorecard`/`life` and their `--check`,
# then `reds`/`claims`/`flakes`, and writes `evidence/ops/<date>.md`: what ran, what is green, three
# numbers, the queue, and what needs the owner with a reversible default and a date. Each step prints
# `ok | red | NOT MEASURED (reason)` and its seconds; the budget is 300 s and over it the page names
# the slow step. It never merges, reverts or deletes anything.
#   make ops                  # run the loop, write the page, print it
#   make ops ARGS=--dry-run   # the plan in order; runs nothing, writes nothing
#   make ops ARGS=--json      # the same facts as data
#   make ops ARGS=--check     # exit 1 only when the page cannot be produced
OPS_LEGEND ?= 0 measured and green · 1 a hard failure (selftest red, or no page) · 2 the page was written but a row is red or NOT MEASURED
.PHONY: ops
ops:
	@$(or $(wildcard .venv/bin/python),uv run python) scripts/ops.py $(ARGS); rc=$$?; echo "ops: exit $$rc — $(OPS_LEGEND)" >&2; exit $$rc

# --- The claim register (claims.jsonl + harness/bin/claims.py) ---
# A prediction written after the fact is a story, and a story cannot be wrong. `make claims` lists the
# open predictions; ARGS goes straight through, so `make claims ARGS=--score` is the calibration and
# `make claims ARGS='--judge ID=held --evidence path:line'` appends an outcome as a new row. The real
# exit code is repeated on the last stderr line, because a failed recipe reports 2 whatever the tool
# returned.
.PHONY: claims
claims:
	@$(or $(wildcard .venv/bin/python),uv run python) harness/bin/claims.py $(ARGS); rc=$$?; echo "claims: exit $$rc" >&2; exit $$rc

# --- The denominator registry (scripts/denominator.py) ---
# Six instruments in this tree print a rate; this one page prints each one's `measured/eligible`
# and the verdict `harness/core/denominator.py` gives it, from the real store (never a constant).
# A seventh (`quick`) left the registry: `? / ?` with no fraction is a status paragraph, and its
# facts are `make quick`'s line above.
# Four verdicts: DENOMINATED (above a floor the row declared over a population that can change),
# PARTIAL (no floor: the fraction is the measurement), UNKNOWN (with its reason) and UNREGISTERED.
# Every row that reads a store also prints the store's age, and the footer prints which shared lake
# this tree read. Exit 0 when every row is a denominator or an UNKNOWN with a reason AND no bare
# rate outside the baseline set; 1 on an UNREGISTERED row, a CONTRADICTION, a row whose producer
# raised (`NOT MEASURED`), or a bare rate at a place the baseline does not hold. Two ratchets: the
# row count may not rise without a row, and the bare-rate set may not grow without a reason.
# `make` reports 2 for any failed recipe, so the gate's own code is repeated on the last stderr
# line — `denominator: exit 1 — …` — and read from there, never from make's `$?`.
.PHONY: denominator
denominator:
	@uv run --no-project --with duckdb python scripts/denominator.py $(ARGS); rc=$$?; echo "denominator: exit $$rc — 0 every rate carries its denominator or an UNKNOWN with a reason, and no new bare rate; 1 a row with no way to compute its numbers, a contradiction, a row whose producer crashed, or a bare rate added" >&2; exit $$rc

# --- The private briefs gate (harness-local/agent-workflow/briefs/lint.py) ---
# `harness-local/` is not versioned, so no CI can run this and a clone without the private tree has
# no briefs to check: the script exits 2 there rather than green, the same rule `make verdict` uses
# when its lake is absent. Active briefs only — `archive/` is history and passing it through today's
# markers would demand that the past be rewritten. Exits 1 on a brief missing a marker or a
# read-first doc at or above 4 096 B, 2 when it measured nothing.
# The standard moved into tracked `docs/harness/` (owner ruling, 14 Dec 2026). This is the guard
# that keeps it one copy: a pointer past five lines, a page citing its own old path, a live link to
# a redirect, or a page over the 8 KB read cut with no five-line TL;DR. `verify-docs` runs it,
# because the drift arrives with a doc edit. Declared non-gate in
# scripts/explain_non_gates.py: the
# redirect half lives in gitignored harness-local/, so a fresh clone measures the pages only.
.PHONY: harness-docs
harness-docs:
	$(KIT_GUARD) uv run python scripts/harness_docs.py

.PHONY: briefs-lint
briefs-lint:
	$(or $(wildcard .venv/bin/python),uv run python) harness-local/agent-workflow/briefs/lint.py

# --- Review stacks: one PR, three questions (scripts/pr_stack.py) ---
# Hundreds of commits in one diff is a submission, not a review. scripts/stack_rules.json says which
# reviewer question each path answers — harness, lake, art — and this replays the branch's own
# commits as slices on top of origin/main: messages kept, `Slice of <sha>.` appended. No argument
# classifies and prints the plan and writes nothing; ARGS=--apply (re)builds the three branches
# with plumbing only, safe from a lane's checkout; ARGS=--paths lists every file's stack. Exit 3
# means a path no rule names — the split would drop it — and the run prints it.
.PHONY: pr-stack
pr-stack:
	uv run python scripts/pr_stack.py $(ARGS)
