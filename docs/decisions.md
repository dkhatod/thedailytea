# Decision log

**TL;DR:** the why behind each choice, one entry per decision; entries naming retired directions are history, not instructions — current contracts live in docs/README.md.

> Source of truth for: why each choice was made. One entry per decision,
> cross-referencing the long-form records in `docs/adr/`.

Record only choices that future contributors need to understand. Link to the
current contract or ADR instead of duplicating it. A **Provisional** choice
is a reversible working assumption, not approval: state the evidence and
what would change it. When resolved, update the contract and mark the choice
confirmed or superseded. Do not record conversations, assignments or progress.

| # | Decision | Reason |
|---|---|---|
| 1 | Multi-user from day one (`user → profile → edition`) | Cheap now, painful to retrofit; keeps "any user can use it" honest |
| 2 | Editions are immutable snapshots, composed on a user schedule | History must show exactly what the user saw |
| 3 | Plugins are trusted, instance-level folders; first-party adapters use the same contract; sources are user-level config | Safe in a multi-user world without sandboxing |
| 5 | MVP curation is explicit rules; rankers must return reasons; decision models later | Transparency as a contract |
| 6 | Worker process with Postgres as queue and scheduler; no `pg_cron`; catch up once | Isolation, no extra infrastructure, same behavior on any Postgres |
| 7 | Own auth with Argon2id and Postgres sessions; Supabase is hosting only | No vendor lock-in, easy to self-host |
| 8 | The backend owns all database access. The web app never touches the database. | One access-control boundary |
| 9 | Plain FastAPI plus generated TypeScript client; no FluidKit | Fewer third-party dependencies |
| 10 | Browser talks only to SvelteKit | No CORS, FastAPI stays internal, simple print SSR |
| 11 | Per-edition frozen layout and source snapshot; item versions are append-only; `RESTRICT` and `SET NULL` FKs | Reproducible history without pinning the pool |
| 12 | Per-user sources plus a shared fetch cache; `config_hash` reserved | Privacy first, politeness through cache |
| 13 | Decision models behind `DecisionProvider`; self-hosted models from `MODELS_DIR` | Swappable, no vendor lock-in |
| 14 | `user` and `admin` roles; admins can read any user's content, and every admin-route content read is logged | Required for self-hosting and support |
| 15 | Onboarding is guided mode over the real settings screens | No duplicated UI |
| 16 | Develop natively; release as Docker images; CI builds and boots them on every PR | Fast dev loop, Dockerfiles cannot rot |
| 17 | PyO3/Rust out of v1 | Add behind the fetch layer only if measured |
| 19 | Plugin code installation is operator-only; the admin UI only enables or disables a loaded plugin | Avoids a web code-upload surface in v1 |
| 24 | **Provisional.** The Atlas draws a source from the day it first printed in the paper, never from a follow date | Unfollowing deletes the link, so a follow date cannot be proved ([data model](data-model.md#what-a-paper-can-prove)). First printed is a stored, dated fact. Changes if paper-level follow history is stored. |
| 25 | **Provisional.** Shared names on the Atlas are a labelled text rule over printed titles, source-stated topics and credits; a reader can also ask about a word | No entity table exists and [ADR-0149](adr/0149-recognize-a-source-without-sharing-editorial-choices.md) is only proposed. A name found in two sources is a shared phrase, never the same person or influence. Replace the rule when creator identity is accepted. |
| 26 | **Provisional.** The Atlas route reads the latest 60 editions through the existing endpoints and says so when earlier printing is not drawn | A compact Atlas read needs a new endpoint, which needs review ([extension seams](extension-seams.md)). Revisit with the PostgreSQL redesign. |
| 27 | **Provisional.** The reader's last look at an Atlas lives on the device only, as one date per paper | It carries no item opens ([product direction](product-direction.md#give-each-paper-an-atlas)). An account-wide date needs its own review. |

**Accepted — PostgreSQL redesign (landed in slices).** [ADR-0187](adr/0187-a-private-garden-with-reusable-public-work.md) and [ADR-0188](adr/0188-preserve-evidence-at-the-decision-boundary.md) are accepted as governing direction. Landed and proved through their consumers: per-paper membership with shared-health preservation (ADR-0150), version revisions with locked store + stale-attempt fence, follow episodes, publication request identity with single-INSERT editions, stage-1 qualification evidence with as-of reads, paper-scoped curated history, frozen-id Atlas identity with honest clipping attribution and explicit gaps, the reads clearing-generation fence, verified highlight capture with origin snapshots, exact kept-source versions, reader-scoped job dedupe, and version-gated picture facts. Still **proposed, not built**: coverage revisions/evaluated windows with plugin-attested completeness, qualification decisions for pool items neither printed nor cut, version-body custody splits and any retention pruner, library boards/creator discoveries, projections with watermarks, and any cross-account reuse (ADR-0187's gate stands).

**Accepted — fetch budgets defer and never drop, and a manual press prints the pool as it stands (17 December 2026).** [ADR-0091 amendment 03](adr/0091-amendment-03-a-fetch-layer-host-budget-defers-and-remembers.md) moves per-host politeness into the shared fetch layer: a token bucket and concurrency cap per host, `Retry-After`/`Cache-Control: max-age` as a deferral window, and a deferred request answered `429` (`X-Tea-Host-Budget: deferred`) — a return flag, never an exception, and never a drop. Story fetches run concurrently; a story not fetched now is queued in `ctx.state["pending"]` with a next check bounded by the feed's own retention window, the run deadline is a deferral (`source_state.next_fetch_at`, 300 s), and `make grab-probe` plus the edition's `frozen_sources` state offered/stored/pending/owed per source. [ADR-0009 amendment 01](adr/0009-amendment-01-a-press-composes-the-pool-as-it-stands.md) makes a manual press compose the pool as it stands and queue a background `ingest` job, refreshing before composing only when the pool is empty or the job is a first edition (an empty edition still never prints). No new dependency: validators via `ctx.state` and the hand-rolled budget stay (the scout's library gates were not met).

**Accepted — evidence before effort in the test harness.** The suite answers questions before it runs: every observed run lands in a DuckDB lake, twenty reports and five agent routes read it, and `/docs/testing-visibility.md` is the task-first entry. Four rules follow and bind new work: (1) **attribution is a primitive, not a habit** — any gate must answer "is this failure mine?" in one command (`make verify-static-delta BASE=…` diffs failure signatures against a base ref and fails only on introduced failures; `verify-static-changed` scopes every static check to the branch's own files including untracked and renamed); (2) **shadow before gate** — a new gate ships measuring, never enforcing, until it has recorded enough forward data to state its own false-alarm rate (the affected-test selector and the error budgets are both in that state today; nothing is skipped because of them); (3) **gates cannot be faked into silence** — windows count only complete runs, failure rate divides by decided results, scrubbing happens at capture *and* ingest, and artifact uploads carry no raw failure text; (4) **debt is named, never hidden** — `check_sizes` separates "over the recorded budget" (the ratchet) from "over the hard ceiling", and the known-red baseline is written down rather than absorbed. Evidence: six agent lanes independently lost 15–40 minutes each to unattributable reds before (1) landed; a truncated run manufactured a false drift BREACH before (3).

**Provisional — generic facts recognize `type@version` and safe body restore waits for owner policy (21 December 2026; lane `engine-body-kinds-1`).** `StoredVersion`, `PoolCandidate` and `services/curated_facts.py::facts_key` carry `schema_version`; one contract relation (`contracts/rundown_groups.py`) owns kind→rundown-group for editor and flow; the generic adapter refuses a recognized kind missing its required fact (episode: `series`/`series_id`/`episode`; album: `tracks`) with the facet recorded in `left_out`, while unknown plugin types keep the article envelope. Generic body evidence stays off until the owner ratifies historical read policy, the body block allowlist, extent semantics and the hash policy; stored page hashes are unchanged. What would change this: owner ratification, which activates body evidence as a separate slice.

**Provisional — one engine, and coverage is deleted with it.** New papers compose on the curated engine (`ProfileRepository.create` inserts `composer='curated'`; migration 0042 flips the default and existing rows, and its downgrade restores the default only — the data flip is lossy and documented). Legacy coverage is disposable: the legacy compose suite went 35 → 9 cases with every deletion classified as legacy-only or duplicate-with-covering-test, rather than pinning an engine being deleted. What would change this: a product need for the legacy renderer beyond the preview surface (step 6 of ADR-0088 amendment 09), at which point the engine stays and its coverage is rebuilt from the curated contract, not resurrected.

**Proposed — the structure of the code, not only its behaviour.** [ADR-0189](adr/0189-the-harness-is-a-package-discovered-by-data.md) makes the harness one package whose primitives live once and whose reports and checks are found rather than registered; [ADR-0190](adr/0190-concepts-have-homes.md) makes the whole app concept-first: three homes (`ui/`, `concepts/`, `<feature>/`), import only downward, promote a concept at two copies or two consumers and delete it at zero, and one generated index (`docs/concepts.md` + `tdt-find`) so a lane finds the existing thing instead of rebuilding it. **Both are standards now and work orders later:** no file moves, renames or duplicate deletions happen in the current change; each stage is its own PR with its own proof. The measured reason is in the tables — five `*Card` components, two `Sheet.svelte` under different directories, `subprocess.run` in 20 files, zero `scripts/` modules importing another, and 76 backend service modules where "service" names a place rather than an operation.

**Provisional — PostgreSQL redesign.** [ADR-0187](adr/0187-a-private-garden-with-reusable-public-work.md) keeps reader ownership and starts with private computation. Consider cross-account public results only after isolation review and measured benefit. [ADR-0188](adr/0188-preserve-evidence-at-the-decision-boundary.md) proposes keeping evidence where decisions are made, not reconstructing history from current state. [Compare dated qualification with replay](postgres-design.md#paper-decisions-and-time): current links cannot recover unfollowed history. Prefer replay only if it preserves the same evidence through expiry at lower cost.

**Confirmed — time-to-cause is the harness's headline measure (14 December 2026).** Every other
instrument answers *is this safe* or *what does it cost*; none answered *did this make anyone faster*,
which is the claim the harness actually makes. `make mttc` reads the lake it already has: per test file,
the first red and its attribution, reported as **wall clock and runs needed**, with reds nobody resolved
counted separately rather than folded into a median. It is a **report, never a gate**: with eight runs it
prints `UNKNOWN — insufficient history`, because a thin number that reads as instant causation is the
lie the rest of the harness exists to prevent.

**Confirmed — a published number is reproduced by someone who did not produce it (14 December 2026).**
Sabotage proves the guards bite and `defect-replay` proves the set finds bugs; neither proves the
*numbers* reproduce. Five headlines were each measured by the lane that built the instrument, so the
same branch now carries an independent audit whose failure mode is a correction to the PR body, not a
repair of the instrument. A number that cannot be reproduced is worse than a missing one: it has already
been read.

**Confirmed — a gate names the decision it changes, or it is not a gate (14 December 2026).** The
repository has 46 `make` targets and one merge decision, so `make explain` now carries a `decision:`
field per gate. A target that cannot name the decision it changes is a tool somebody likes, and the
answer to it is deletion rather than documentation. The field is censused, not reviewed: `make explain`
ends with the count (`27 of 27 name the decision they change`) and exits **3** when an entry is blank or
only restates the tool ("check whether X is valid"), so the field cannot rot. The two entries whose call
belongs to another gate (`docs-openapi`, `warm-compose`) are declared in `RETIRE` with what keeping them
costs — the owner's delete list, printed on every run, never deleted by a tool. The same census line
reports `28 make targets uncatalogued`: a target with no entry cannot name a decision because nobody can
ask it, which is the bigger hole and its own lane.

**Provisional — a target whose exit code *is* the answer can still be a declared non-gate, while the
gate catalogue has no room (15 December 2026).** `scripts/explain_gates.py` is 948 lines against a
recorded budget of 948 (named debt, 700-line ceiling), so a Gate entry there reddens `check_sizes`
by construction: `land-gate` enters the census as a `NON_GATES` row that states the exit codes it
really has — 0 every gate green, 1 a gate red, 2 the sha cannot be gated — and the fact that keeps
it out anyway. It gates a tree that is **already merged**, in a scratch checkout it then removes, so
a red names a past landing's health and never a call on the tree you are holding; the answer a
caller acts on is the lake row it records, which is how `make life`'s `covered_by_gate` rises.
`selftest` took the same ruling at `1f0ad1a32` for the same reason. The cost is named rather than
absorbed: `scripts/explain_targets.py` is now 530 of 537 lines, so **the census is the next
instrument to run out of room**. What would change this: splitting `explain_gates.py` frees the Gate
bucket, and each of these rows then moves across as a two-line edit — which is why the row is the
reversible half of the decision and the catalogue was left alone.

**Confirmed — a flaky test is quarantined with an expiry, never tolerated quietly (14 December 2026).**
Detection without quarantine is a rumour: `flake-test` names the flake and files a brief, and the flake
keeps failing meanwhile. The ledger has the shape `make lanes` proved — a reason, an owner and a
deadline, expiring on its own — and `verdict` prints the count. An exemption that never expires is
territory; one that does is a reminder.

**Confirmed — `reach` is deleted, and the ordering it was meant to buy is not worth code (14 December 2026).**
Two things were measured before deleting it. First, **nothing consumed it**: `git grep` finds its own
`make reach` alias, its page and this file — no gate, no CI job, no script imports it. Second, **it never
produced an order**: its ten flags are `--base --head --root --lake --json --explain --all --escapes
--global --limit`, and its 14 `sorted()` calls all order a printed list, never a run, so the claim it was
kept for (a red surfaces in batch 1, not batch 4) was never implemented, let alone measured. What it did
print today on this tree: 658 python test files = 8 selected + 0 excluded + 650 unknown, because the lake
holds no run of most files — the honest answer, and one `$OBS sql` already gives.

The ordering question outlives it, so it is answered here instead. On the one recorded run with a
complete universe and a red (`20261206T074325`, 461 pytest files, 36 red, 857 s) the first red sits at
file **35** alphabetically and file **2** by `file_churn` — worth **one `-n auto` wave** of 18 files, about
**33 s of 857 s (4 %)**, and **nothing at all on a green run**, which is every run that is not red. The
other seven recorded red runs are not evidence: six were killed before their universe completed, the
seventh was a one-file probe, and three of the six put churn *behind* alphabetical. `pytest --ff` already
gives last-failed order for no code. So: no partition engine, and no two-line churn key either, until a
gate consumes the order — `make verify-fast` runs `-x` over the whole tier today. Facts kept from the
deleted page: a config-only change selects **57 of 5 517** nodeids, the always-core seam set, and on four
changes it missed **7 of 7** real dependants. What would change this: a red run where the order moves the
first red by more than one wave, at a consumer that uses it.

**Confirmed — memoise compositions; do not pin the settle step (14 December 2026).** Measured over five
days: pruning steps that cannot win saves **8 of 572 compositions (1.4 %)** because a day's cheapest
composition is 10⁴–10⁵ px against a 1 700 px floor; a descend-the-ladder policy saves **17 %** and yet
cannot express what it learned, because the ladder is edition-wide and the descent's answer is per
candidate — it saved nothing on the day with the largest bill. **Pinning the step to the previous day's
choice is 5× but changes the paper: 43 pages (+1) and 30 of 42 differ** on `live-2026-11-16`. Memoising is
the exact composition key is the only free win, and it is exact: **107 of 107 hits, plan identical**, with
a first run at 0 hits. A key that leaves out an input does not error — it prints a different paper.

**Accepted — a budget is an input, never a percentage of work performed (14 December 2026).** The
editor's axis trials are funded at **10 % of the compositions performed** (`arrange.walked`), so making
composition cheaper silently shrinks an unrelated search. [ADR 0121](adr/0121-the-page-negotiates-with-its-material.md)
says choices are data and procedures are code; a budget derived from work done is the same mistake in
the other direction. Budgets are configured, measured and reported — never inferred from what happened.

**Corrected — the curated walk composes templates only where they can change the paper
(16 December 2026, corrected 19 December 2026).** Study `curated-prune-2026-12-16` (re-run at base
`8c4d8e04f`) measured 16 template candidates / 80 composes per issue over five warm issues, **0 wins in
5/5** (400/400 composes print the incumbent arrangement paper byte-for-byte), 17.8 s/issue = 45.1 % of
compose, and `arrange.walked` skipped `search.templates` while keeping the template offer's composes in
the allowance denominator (compose p50 40.14 → 25.03 s, `edition_items` identical). That entry was
*Provisional* on its own falsifier — cross-day template wins were unmeasured — and the private corpus
triggered it: the 19 December audit (`curation-quality-regression-audit-1` at `746ebe584`) measured real
wins the skip lost. **`quiet-2026-11-10` phone:** pre-`d8aec9326` the walk chose `news@briefing_lead`
(page.template 0.159, judge `entry` **1.0**, 21 primitives, reading order 105); the skip fell back to
`still_hero` (0.384, `entry` **0.0**, 19 primitives, order 103). **`watching-2026-11-15` a4:** pre the
walk chose `news@display_page` (0.179, `entry` **0.5**, 7 pages); the skip fell back to `still_hero`
(0.474, `entry` **0.0**, 8 pages). The family is now gated, not skipped: `flow/template_offers.py::template_offers`
probes each desk with the composer's own fit rule and `arrange.walked` composes only the fitting
alternatives to the first-fit template (`quiet-2026-11-10` phone 1 offered name vs 4 format names;
`watching-2026-11-15` a4 3 vs 4; `nopictures-2026-11-13` a4 0 vs 4). The blind `templates_for(seed)`
format names × scale steps still count in the allowance denominator once, so
`layout.candidate_budget` keeps its bound (watching a4 bound 2 at pre-`d8aec9326`, `746ebe584` and
with the gate). Measured (this lane): cheap-day hash check 3 runs × 6
plans: pre-`d8aec9326` 3.4–3.7 s, skip 0.9–1.1 s, gated 1.1–1.4 s; gate probe 0.08 s over all 28
corpus day/frame calls; post-fix cheap-day plans identical to pre-`d8aec9326` apart from `params.tried`
(`4da91b33b`). The 16 December study stays true for its five warm issues — their 400 composes printed
the incumbent page because no desk there opened on a second template, which the gate offers nothing to
compose ([ADR-0088 amendment
38](adr/0088-amendment-38-the-walk-does-not-compose-templates.md)).

**Provisional — the walk reuses the crown's composed step and declines tie arrangements (16 December
2026).** Re-measured on the templates-pruned tree (five warm 16-source issues, compose p50 9.72 s):
`search.crowns` recomposed the winning candidate's whole scale walk (20/20 exact `(frame, candidate,
step)` duplicates, 439 ms/issue), and `news:brief_columns` never won (0/10 warm candidates, 0/12
with the cold issue 0, 10/10 rank ties with `default`, 50/50 identical papers - `Built.arrangements`
has no reader). `crowns` now reads `composed.scale_step`; `search.candidates` walks the default map
only and `arrangement_offer.arrangement_offers` keeps the declared options, whose composes still
count in the allowance denominator, so `layout.candidate_budget` keeps its bound and the trials stay
at 10/issue. Paired
before/after (same DB state, back-to-back): compose **p50 12.61 → 10.49 s** (−2.12 s, −16.8 %),
composes 72 → 57/issue, `edition_items` identical, pages identical apart from `edition_id`-derived
hashes, the only non-derived diff is `layout.arrangement.chosen`'s `params.tried` (one declined name)
([ADR-0088 amendment 39](adr/0088-amendment-39-the-walk-reuses-the-crown-and-declines-tie-arrangements.md)).
*Provisional:* non-default arrangement options are unmeasured beyond the news desk; a third option
that changes a paper re-opens the decline. The `+0.5`/`+1.0` scale-step prune (1 010 ms/issue) waits
on the budget-as-input design, because pruning the ladder drops the allowance denominator.
**Confirmed — the merge bar is evidence about this change, not a green suite (owner's ruling,
14 December 2026).** `make verdict` is the merge gate: for every module a change touches, an owner
test executed at this sha must appear in the lake, and no failing nodeid may be absent from the
base's recorded results. `scripts/escalation_paths.json` declares the five families (migrations,
auth, concurrency, the composition core, the lake) whose change means the gate cannot answer and
`make verify-fast` must. `verify-fast` is demoted from merge prerequisite to advisory. What does
**not** change: `verify.yml` still runs the observed backend cut on a pull request and on a push to
`main`, and the full verification runs nightly (`nightly.yml`: the slow Python lane, the
CI-eligible browser suite, Vitest — the 16 Dec ruling, with `make verify-full` as the local
equivalent) — *advisory is about blocking a merge,
not about running*. Nothing is deleted; the debloat of superseded docs is its own pass.
[docs/testing-visibility.md](testing-visibility.md) §2b owns the clauses and the exit codes.

**Confirmed — the pin is the step the ladder chose.** The owner judged the engine A/B visually on
14 Dec (set 11): the pane that *prevented a large gap and used space more effectively* wins. The
criterion is therefore material fit, and it governs the settle-pin decision — a pin whose saving is
real only on pages that also leave air does not win. The same criterion is the acceptance test for the
foot-slack work. Measured: 64 composes / 26.6 s vs 196 / 62.5 s = **3.1×**, with **0 of 30 pages differing** (plan
and PNG bytes), while a wrong pin (`+1`) costs the same 65 and moves pages. A comparison row must carry
interior air and the largest mid-column hole beside foot slack — the rejected pane had smaller foot
slack and a 36 px hole (19 px on the pane he kept), so the foot-only metric argued against the page
the owner preferred.

**Confirmed — a hole is a page whose run has ended, end mark or no mark (owner's ruling, 14 December
2026).** `fill_last_page` found a hole by looking for a story's end mark, and only a read the paper
*cut* carries one, so the paper said nothing about the pages that closed without it: on
`day-2026-12-01` a4 p21 (an uncut read's last words, **479 px** of foot slack) and p28 (a briefing's
last row and its picture, **539 px**) were never offered balance, coda, their own picture, the band or
stated air. The constraint is page-level, not story-level, and `flow/pages/page_end_hole.py` owns the
predicate because `page_end.py` is 670 lines against the 700 ceiling ([composition engine](composition-engine.md#10-the-pages-end)).
Measured with one compose per frame: badness a4 **123 547.9 → 94 498.2 (−23.5 %)**, phone
**131 803.1 → 89 546.3 (−32.1 %)**; p28's foot slack **539 → 18 px** with the news desk's five
unprinted stories in a `rows` band, p21 states `designed_air {mark: none, air_share: 0.47}` and is
refused `stories_taken` because p28 took that desk's one pool (GAP-78). No page's band got worse (p9
keeps 18 px of slack before and after — the D224 property). A quote is not a continuation: p28's story
is quoted on p30's breather page and its run still ended on p28.

*(Historic example: the p28/p30 pair records the attribution/continuation distinction, not a requirement to reproduce a fixed page number or keep a quote-only breather; see ADR-0102 amendment 01 and ADR-0101 amendment 01.)*

**Proposed — a type front sets the display step (14 December 2026).** A cover that drops a lead
picture takes its type front, and that front sets the lead in the same display role the pictured
cover uses: the role's own fit ladder (`TypeSpec.sizes` with its line cap) keeps the largest step
the measure allows, instead of a map of alternate blocks each carrying one hard-coded size. The front
breathes once and prints the lead's own words under the headline. Measured on `2026-12-01`: 40 px →
64 px, eleven air bands → one, and a bare headline → 6 lines of the lead's own words. [ADR-0115 amendment
01](adr/0115-amendment-01-a-type-front-sets-the-display-step.md) records the debate; the pictured
cover is part-for-part unchanged. Awaiting the manager's acceptance.

**Confirmed — the branch is reviewed as three stacked PRs, split by the reviewer's question.** 283
commits and 680 changed files are not a review. `make pr-stack` generates `stack/1-harness` (instruments,
gates, the docs that bind them), `stack/2-lake` (the evidence store) and `stack/3-art` (the paper), proves
the last stack's tree equals the branch tip and that no stack touches a later stack's files, keeps each
source commit's message with `Slice of <sha>.`, and **fails loudly (exit 3) on a path no rule names** —
a split that drops a file is worse than an unsplit diff. The rules are data
(`scripts/stack_rules.json`), so a disagreement with one of the ~30 judged paths is a one-line edit.

**Confirmed — retention never prunes receipt rows (16 December 2026).** `prune_lake` keeps the newest
200 runs and drops anything older than 90 days, and on 16 Dec an `observe ingest` pruned **794 of
994** receipt rows in one pass; the adoption report's denominator fell from **89 sessions to 34**
while `receipts.jsonl` still held all 89, and the page printed it with exit 0. Retention exists to
bound a lake that copies what a run *wrote* — hundreds of rows and megabytes of log per suite run.
A receipt row is ~600 bytes, one per guarded command, and the only row in the lake whose question
(`adoption`) is all-time by construction. So `prune_lake` excludes `stage = 'receipt'` by count and
by age, `receipt_sources.runs_indexed` records how many runs an ingest left, and `receipt-adoption`
refuses when `rows_stored` drops below it — the policy can be changed back only loudly. **Provisional**
until a second reader of the lake wants an old receipt gone: nothing today does, and the JSONL it
indexes is never pruned either.

**Confirmed — the post-merge fork point is `merge-base(tip, the merge's first parent)` (16 December
2026).** The projection doc's header sha is the sha the numbers were measured at, which is the
lane's fork point off `land/final5`, not land's tip at merge time: when land advances between the
lane's fork point and its merge, the merge's first parent is already ahead of it. The pinning test
first finds the land merge whose parents include the lane tip (P2, or P1 when parents are swapped),
and only when none does, the newest merge whose subject names the lane at a word boundary; it takes
`merge-base(tip, the other parent)`. If land's history has merges but none is this lane's the test
reds; only a history with no merge commits at all (squashed) falls back to an ancestor of `HEAD`.

**Confirmed — local telemetry is ON by default, one master switch and a kinds selector (16 December
2026).** Owner ruling: "telemetry should be default on. We want data, we want visibility into our
product." `Settings.telemetry` (`TDT_TELEMETRY`, default true) is the master switch;
`Settings.telemetry_dir` (`TDT_TELEMETRY_DIR`; the legacy `TDT_PERFORMANCE_DIR`/`PERFORMANCE_DIR`
aliases first shipped here were dropped the same day, see the ruling below) defaults to `<repo>/harness-local/performance`, the path `lake._performance_dir`
already reads and both the API and worker write; `Settings.telemetry_kinds`
(`TDT_TELEMETRY_KINDS`, default empty = all) selects `jobs`/`http`/`resources` through the single
kind→table map in `backend/app/telemetry_kinds.py`. `TDT_TELEMETRY=false` or an empty directory
leaves no directory, thread, middleware or SQL listener. Scheduled ingest now passes
`on_source`/`on_stage`, and the lake `spans` primary key carries `source_id` (SCHEMA_VERSION 4,
rebuilt in place with NULL → '') so concurrent sources in one millisecond stop colliding under
`ON CONFLICT DO NOTHING`; `compose-stages` gains an `EMPTY_NOTES` sentence. Cost and limits are
measured in [testing visibility](testing-visibility.md) §3b. **Provisional** on
HTTP sampling: every request is recorded today; add sampling if real traffic fills the 64 MiB
budget and `dropped` climbs.

**Confirmed — one env name for the telemetry directory, no backward compat (16 December 2026).**
Owner ruling: "no need for backward compat, legacy is deleted, we high velocity and lean." `TDT_TELEMETRY_DIR` is the only env name for `Settings.telemetry_dir`: `TDT_PERFORMANCE_DIR` and `PERFORMANCE_DIR` left `AliasChoices` in `backend/app/config_telemetry.py` and the lake's env fallback (`harness/bin/tdt_test_visibility/lake.py`), so `TDT_PERFORMANCE_DIR` is now refused like any unknown `TDT_*` name and the bare `PERFORMANCE_DIR` is ignored (it never carried the `TDT_` prefix). `make config --key telemetry_dir` lists only `TDT_TELEMETRY_DIR` and `TELEMETRY_DIR`.

**Accepted — a context file states only what a gate pins or points at the owner (17 December 2026).**
[ADR-0196](adr/0196-a-context-file-states-what-a-gate-pins-or-points-at-the-owner.md): a `CONTEXT.md`
names the contract, constant, table or test that owns a boundary, tunable, hash or test claim, and
never restates it. Two blind reviews found prose the tree contradicted; the mechanical gate pins
paths, headings, targets and `ROOT_OWNED` phrases over every `CONTEXT.md` and the index, and the
rule covers what the gate cannot read.

**Provisional — the curated fan-out reads `Settings.compose_workers` through one named `app.config`
edge (17 December 2026).** The `TDT_COMPOSE_WORKERS` width setting is declared in `app.config` and
read lazily by `app.curated.runtime.fanout` (`resolve_width`), so the merged curated contracts name
`app.curated.runtime.fanout -> app.config` as their one `app.config` ignore; every other curated module
still reaches no app layer. The telemetry contract stays alongside them. *Provisional:* moving the
width read into `app/services/curated_compose.py` re-opens the exception; change it there and drop
the ignore.
**Provisional — `context_budget --check` accepts five recorded violations as a never-raise floor (18 December 2026).** On the owner's delegation the manager accepted the remaining `scripts/context_budget.py --check` violations as a recorded floor in `evidence/context-budget-baseline.json` rather than a gate red by design: the L3 pages over 8,192 B without a TL;DR (already pinned individually by `evidence/read-cut-baseline.json`), the always-read stack (the four pages a lane reads before its first command, deliberately kept), and the T1/T2/T3 minimal task read-sets against the 32,768 B first ratchet. `--check` is green while today's violations are a subset of these rows and no recorded number grows, red on a new violation or a grown number (including the L3 count); `--write-baseline` lowers only and refuses to add a row or raise a number, and `violations()` is unchanged. The numbers recorded at the base tip (`dc03238a2`) were L3 24 of 93 L3 pages, always-read 13,441 B, T1 74,547 B, T2 45,026 B, T3 47,397 B; the earlier 23 of 92 and 65,724 B / 45,025 B / 46,896 B came from the stale evidence snapshot. **Provisional** until the trims resume: each row lowers or drops when its page or route shrinks, and `--write-baseline` re-records the lower numbers; what would change this is a new decision to re-budget the task read-sets or trim the always-read stack below 8 KB.

**Confirmed — the legacy composer, its columns and its stored editions are deleted (16 December
2026).** Owner decisions recorded in ADR-0088 amendment 38: migration 0043 drops
`profiles.composer` (+ CHECK), `profiles.layout` (+ its generated `layout_schema`),
`editions.composer_reasons` and `editions.layout_schema`, and deletes every edition whose
`composer_version` is not the current `curated/` + `SCHEMA_VERSION` (`curated/13`) with its
`edition_page_plans`, `edition_items` and `edition_cuts`; `item_versions` stay. **Destructive and
irreversible:** the deleted rows cannot be restored by a downgrade or the old code; only a
pre-migration backup holds them. The other three legacy columns
(`frozen_layout`, `composer_plan`, `composer_version`) are curated-owned and were kept. A stored
edition the reader cannot render is not served ([contracts](../AGENTS.md)); no
`unsupported_edition` contract. **Provisional**
that the next edition a reader could want for a deleted day is a fresh compose rather than
history: if a product need for old editions returns, it needs a restored backup and a reader
contract, not a column back.

**Confirmed — a census consumer *record* is shipped evidence, never a lane worklog (18 December 2026).**
`evidence/projection/census.py::consumers` counts a tracked file as a record only under `evidence/`
outside `evidence/projection/`; process documentation — lane worklogs in `evidence/worklogs/` and the
mutable `STATE.md` — is excluded, so writing one moves no consumer count, no `census.json` byte, no
projection quote and no wall input digest. At 08386e4eb → 2221cf15d: tip-audit records 121 → 1
(the one left, `evidence/context-map.json`, lists a worklog filename), total 174 → 56; explain
36 → 4 (118 → 86); selftest 25 → 8 (91 → 75); scorecard 13 → 9 (47 → 44).

**Confirmed — `make land-suite`'s receipt names and runs the whole Python suite (18 December 2026).**
Rot #12: `evidence/suite_green.json` was named `suite_green` and printed `green — 2431 passed`,
while `land_suite_config.suite_argv` defaulted to `tests="scripts/tests"`; a fresh clone at floor
`8b4a44baa` then had 18 red `backend/tests`/`harness/tests` fast tests and 18 red slow tests the
landing floor never saw. `SUITE_PATHS = ("scripts/tests", "backend/tests", "harness/tests")` is
now the one argv default and the receipt records `scope = SUITE_PATHS`; `land_check.suite_green`
refuses a receipt whose scope is not the whole suite, so an old scripts-only receipt cannot green.
The receipt therefore requires `TEST_DATABASE_URL` + a migrated disposable test database (the
existing skip-guard rule refuses exit 2 NOT MEASURED on env-named skips) and
`frontend/node_modules` for harness/tests' vitest cases; the CI `land-suite` job provisions
Postgres 17, migrations and npm ci inside its 35-minute budget (owner-approved 25 → 35 on 18 Dec
2026, rot #15; projected 19–23 min). Measured at floor `8b4a44baa`, fresh
clone, 4 xdist workers: `scripts/tests` 718 s (CI 702 s), `backend/tests harness/tests -m "not slow"`
239 s with the test DB (256 s without; 245 skips), `-m slow` 117 s with the test DB — about 18 min
of pytest. Rejected: a second backend/harness receipt beside a qualified scripts receipt (same
time and prerequisites, two contracts and two fail states). `known_reds` keeps
`tests="scripts/tests"` because its frozen list is a scripts/tests ratchet. On a floor still
carrying those 18 fast + 18 slow reds (owner: the `fresh-clone-reds` lane), `make land-suite` is
red and writes no receipt.

Long-form records for gated and spec changes live in `docs/adr/`. Each ADR
number does not need to match a decision number above; the log records the
decision, the ADR records the debate.
**Provisional — a probe's explain row lives in the lane table, not the product table (18 December
2026).** The review of `lane/visuals-10x-1` found `pictures-probe` classified in
`scripts/explain_non_gates_lane.py` while its sibling probe `engine-ab` sits in
`scripts/explain_non_gates.py`, and the lane table's own docstring drew the line at look-ups and
reports; the row was put there because the product table sat at its 700-line budget. Ruling:
`pictures-probe` stays in the lane table and the docstring now names evidence runs on a seeded pool;
moving it beside `engine-ab` waits for the product table's split. **Provisional** until that split
lands, when the two probes should sit together.

**Confirmed — `land_check`'s owner-tests step cap is 1200 s, owner-approved (18 December 2026).**
`scripts/land_check.py` runs the `owner-tests` stage (`scripts/verify_changed.py`) under
`OWNER_TESTS_CAP = 1200`; the other eight stages keep `_step`'s 900 s default. Reason: on a
4-vCPU PR-base runner the whole-suite fallback measured ~995 s (suite floor ≈841–873 s + ~86 s
other stages; `pr-base-fallback-fit-1`, rot #15), over the old 900 s cap, while memory fits
(guard single-process peak 3,051 MB < 6,144 MB); 1200 s leaves ~205 s headroom. The 8-vCPU runner
was considered and rejected (cpu_s +4 %). Unchanged on the owner's instruction: `Makefile`
`TIMEOUT 600` as the manual default, `verify-fast` `KIT_CAP`/`KIT_TIMEOUT`, `memguard` caps and
the backend job's `timeout-minutes: 40`; whether the measured ~995 s plus the other CI steps leaves
40 min tight is a follow-up, not edited here. The owner-tests path carries its cap into the child:
`land_check` sets `TDTOBS_OWNER_TESTS_CAP=1200` on that step and `verify_changed` passes
`TIMEOUT=<cap - measured static - 30 s>` to the selected `make tests`, so the 600 s Makefile default
never kills a 1200 s-budgeted child (manual `make tests`/`verify-changed` keep 600 s).

**Confirmed — one-time rebaseline of the comment pins to measured counts, owner-approved
(18 December 2026).** `scripts/comment_pins.json` was drawn when the comment gate landed and only
ever lowered; over the ~700 commits since, unmarked comments accumulated in three areas while the
form that actually ran was the per-lane `--changed <base>`, so whole-tree
`scripts/check_comments.py` at `746ebe584` was red by +428. Owner ruling: **one** reconciliation
to the counts measured at that sha, not a sweep — the "a floor may only lower" rule stays
afterward. Measured before → after per area (`uv run python scripts/check_comments.py --report
--json` at `746ebe584`): backend 10 200 → 9 124 (−476) and frontend 6 234 → 5 668 (−566) are
**lower** rows, which the rule already allows and which tighten the ratchet; scripts 3 988 → 4 347
(+359), harness 2 388 → 2 426 (+38), evidence 14 → 38 (+24) and other 470 → 477 (+7) are the
one-time raises; tree total 23 294 → 22 080. Implemented as a direct data edit, not a `--write`:
`--write`'s refusal to raise is untouched (`test_write_refuses_a_raise_with_a_named_reason`,
`test_whole_tree_write_refuses_a_raise_on_any_row`), and `--changed` semantics are unchanged —
from this baseline a new unmarked comment reds again. The wiring commit below then deleted three
unmarked comments of its own and lowered the `scripts` row 4 347 → 4 344 through the ordinary
`--write --area scripts` path, which is the ratchet working as designed. Reversibility: the commit
reverts to the old rows; the cost of leaving it reverted is the +428 red.

**Confirmed — the whole-tree comment pin gate is an eighth landing-floor stage (18 December
2026).** `scripts/land_check.py` gains a `comments` stage (`uv run python scripts/check_comments.py`,
2.0 s whole tree, after the static delta and before the re-derived pins), so the floor fails a pull
request whose tree is over any comment-pin row. Reason: the whole-tree form lived only in
`make verify-static`, which no CI job and no landing-floor verb called — `verify.yml` runs
`make land-check` and `verify-static-changed` runs only the `--changed <base>` form — so the +428
reconciled above grew unseen over ~700 commits. Rejected: a CI-only `verify.yml` step (a lane's own
`make land-check` would stay green while CI reds), and a row in `scripts/static_delta.py` (that
script answers "is this red mine?" as a delta against a base; a pin ratchet is an absolute count).
Cost 2.0 s per floor run; the other eight stages keep `_step`'s 900 s default (the floor has nine
stages after the corpus-quality stage). Reversibility: delete the one
step tuple; the red then returns to being invisible in CI.

**Confirmed — a desk's front is reads and its list is briefs; reads keep selector-mode pricing (owner D149; quoted from the code comments that carry it, recorded 19 December 2026).** The ruling has no tracked text in `docs/`; its tracked carriers are the engine comments: `backend/app/curated/flow/reading_front.py` "A desk's front is reads and its list is briefs (owner, D149)" and `backend/app/curated/flow/deskflow.py` "(owner, D149: turning Long reads off never demotes the day's best articles to rows)". `backend/tests/test_curated_desk_room.py::test_the_desks_together_never_spend_more_than_the_sitting` re-pins `plan.extent.read == 9.25` with the marker `why: D149 reads keep selector mode pricing · ADR-0088` because `editor/desk_plan.py` prices a desk's features by selector mode (its earlier notice demotion is gone); the 1.0 -> 9.25 pin is that fix's number, not a new ruling. **Provisional** only as a citation: if the owner's original D149 wording is archived, quote it here and drop the code-comment citation.

**Provisional — the colophon's foot air is 12 px, not 26 (19 December 2026).**
`COLOPHON_FOOT_AIR_PX` in `backend/app/curated/flow/furniture/colophon.py` is 12 px: at 26 px
the colophon's next owners row did not fit column 1 and poured onto a nearly empty following page
(the baseline owning run measured the a4 back page p41 at 113 px of empty sheet and
`quiet-2026-11-10` a4 printed four pages); at 12 px the row fits and the record stays above the
folio. `backend/tests/test_curated_back_page_geometry.py` is green on the change. Composing the
cheap days with `COLOPHON_FOOT_AIR_PX` 12 vs 26 moves 3 of 6 plans — `quiet-2026-11-10` a4
`pages[2]` colophon (4 -> 3 pages, `reading_order`), `watching-2026-11-15` a4 `pages[6]`
colophon, and `watching-2026-11-15` phone `pages[8]` and `pages[9]` colophon
(`reading_order`) — and no non-colophon page; every differing primitive sits on a colophon page.
The pins were re-written with `scripts/page_hashes.py --write` in `backend/tests/page_hashes.json`
(lane `curated-phone-layout-truth-1-pass2`); the oracles repin's findings-only `tried` digests
are unchanged. **Provisional** until a rendered 100 % review of the moved colophon pages; what
would change it is a measured back-page red that needs more foot air, which moves the owners row
with the layout rather than raising the constant back.

**Provisional — land-79 re-pins watching-2026-11-15 a4/phone after the base-reds merge (19 December 2026).**
`scripts/page_hashes.py --write` on the merged land-79 line moved only `watching-2026-11-15` a4 (findings, ledger, pages[0] cover, reading_order, score) and phone (findings, ledger, pages[1] contents, 10 -> 9 pages, reading_order, score); `quiet-2026-11-10` a4 agrees with `curated-phone-layout-truth-1-pass2` 05704d4f6. The move is not the colophon constant alone: `base-reds-curated-2-pass2` changed the printed paper (D149/More/printed-id seams) and phone-pass2 moved `COLOPHON_FOOT_AIR_PX` 26 -> 12; their merge re-pins both watching plans as the tracked baseline record. Checked: `page_hashes.py --check` 6/6, `test_page_hashes.py`, `test_curated_real_pictures.py`. **Provisional** until a rendered 100 % review of the moved cover/contents/reading-order pages; what would change it is a measured page red naming a non-intended path, which would revert the product change rather than edit the pin.

**Confirmed — a page-end band draws on More's real rows and strips the row it takes (owner Fork A, 19 December 2026).** The count band fills the gap from the paper's real unprinted / More-row material (`flow/band_rows.py::more_rows`, `unprinted_pool` including `rundown_more` and `desk.*.left`), and when a band takes a story, `strip_more_rows` removes its More row from primitives, `rids` and `refs` and repoints any remaining reference to the band page, so `PrintedIds.of_pages` once truth holds without the fixture-withholding `band_paper` hack. Measured in the production station compose (warm picture cache) on `fullstory-2026-11-16` phone p9: base `54ecb585c` had `slack_px` 344 and no band; after the fix p9 prints `From More · 1` with `slack_px` 18 and `once` 0, and a4 p11 prints a 2-story band with `slack_px` 18; the 9 rewritten integration tests compose the real plan with spares in More's `rundown_more`/`desk.news.left` rows, and mutations blocking More-row offers fail 5 integration nodes plus the phone p9 pin while a no-op `strip_more_rows` fails `once.twice band,rundown` on p9 and the synthetic strip test. Band strip restatement (pass2): `band_rows.restate_more` brings More's head figure, desk/source counts, front/contents `N in More` counts, row numbering (01..N), `fit.more_last_page` rows and foot `slack_px` in line with the remaining rows after `strip_more_rows`. Arrangement guard reconciled with the owner's floor ruling (19 November, capture c6006dd9, quoted in `backend/tests/test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`) and ADR-0088 amendment 05 (`candidate_walk.crown_one_page` keeps a crown only when it clears the judged cast page, the cast charge does not rise, and the pass share does not fall; cost and clarity below the floor may pay), so the p9 band no longer flips `news@briefing_lead` to `news@crowned_cast` or adds a 43-page/605-px page 38 on fullstory phone: station phone 41 pages, total slack 2657 <= base 2718, max page slack 596 <= 600; station a4 is 22 pages, total slack 1304, max page slack 816 at p12 (pre-existing > 600) with p11 2-story band slack 18. Baseline re-pin (pass2): the measured move is 4 pages per night x 2 nights = 8 total (`day-2026-12-01-refetched` contents#1, news#1, body#16, body#17; `day-2026-11-30-refetched` contents#1, news#1, body#17, body#18) through the one tracked writer `backend/tests/page_compositions_baseline.py` (2 nights match); `page_hashes.json` moved 4 of 6 frames (nopictures a4/phone, watching a4/phone; quiet unchanged; `page_hashes.py --check` 6/6). Reversibility: delete `band_rows` and restore `PrintedIds.of_pages` in `page_end`; the duplicate returns, so the next fix is the earlier product seam, not the fixture.

**Confirmed — the crown floor never buys a passing spread (pass3 reconciliation, 19 December 2026).** The tracked owner ruling (19 November, capture c6006dd9) is quoted in `backend/tests/test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`: "the crowd limit is a floor, so the incumbent is not a candidate at all. A trial that clears the named page is kept when it ranks best among the trials that clear it, whatever it costs the keys below the floor." The synthetic judge in `backend/tests/test_curated_walk_reuse.py` reports the same cast charge when the cast pages clear. Pass3 therefore reconciles the guard to: the trial clears the judged cast page, the cast charge does not rise (`trial_rank[4] >= floor_rank[4]`; the judged cast pages already strictly shrank), and the pass share does not fall (`trial_rank[0] >= floor_rank[0]`). The strict lexicographic `trial_rank > floor_rank` line in ADR-0088 amendment 05 was drafted from dk0418 and never matched the implemented acceptance or the owner ruling; the p11 trade (cost 100 -> 178 px, clarity 0.7143 -> 0.5714, cast cleared) is kept, while the fullstory station `news@crowned_cast` trial (pass share 0.2778 -> 0.2632) is refused. Tested by the two pre-existing crown/walk-reuse tests (red at ed879cdad, green here) plus the station pin (41 pages, total slack 2657 <= base 2718, max 596 <= 600, p9 band slack 18, p23 band slack 18, once 0, 39 items, 0 lost, arrangement `news@briefing_lead`). **Confirmed** per the tracked ruling; what would revise it is a new owner ruling or a measured crown that clears the floor without paying cost/clarity and still fails the station truth.

**Confirmed — the owner confirms the ADR-0088 amendment 05 crown-floor wording (19 December 2026).** Asked on reviewer followup 1 of `curated-band-gap-fill-1-pass3`, the owner answered "Yes, I confirm it": the amended ADR-0088 amendment 05 wording and the pass3 entry above are confirmed. The crown floor guard refuses a crown only when the pass share falls (a passing spread) or the cast charge rises, while judged cast pages strictly shrink and cost/clarity below the floor may pay. The prior tracked ruling is 19 November 2026, capture c6006dd9, quoted in `backend/tests/test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`; the reconciliation and its measurements are the `curated-band-gap-fill-1-pass3` entry above. What would revise it is a new owner ruling or a measured crown that clears the floor without paying cost/clarity and still fails the station truth.

**Confirmed — Watching owns numbered episodes; Anime keeps the show cards (owner brief `curated-desk-paper-truth-1`, 19 December 2026).** `styles/magazine/desks.json` Watching claims `facts.episode present` ahead of `facts.kind == episode`, so an aired episode lands on Watching while Anime's `facts.series_id in "anilist:"` still wins the cards; `anime.grid` still names the Anime desk (ADR-0148) and its route is unchanged. This supersedes the ADR-0148 context measurement that the episode item sat on Anime: the 1 December day now prints its six aired episodes on Watching as two show bands.

**Confirmed — a section's native title prints through style-data page parts, not a desk branch (owner decision A, 19 December 2026; lane `watching-native-title-1`).** Owner ruling A keeps Watching owning episodes and restores the refetched native title by design. Any section row may state `page_parts` (`contracts/page_parts.py::PagePart`): boxes of style primitives (`{entry.native}`, `{entry.series}`, `{route.desk}`, …) that a section, subsection or future custom section declares in `desks.json`. `flow/desk_parts.py::apply` draws each part after the section's own page procedure on every page the section owns, binding it to the page's own items whose typed facts resolve every slot, by distinct slot answers in print order (so three episodes of one show share one spine and a second part takes the next show), and states `page.part`; no engine line names Watching or Anime. Placement: Watching's row declares two vertical `section.spine` parts in the outer page margins — right for the first show, left for the second — at A4 x 735/15 width 44, phone x 368/0 width 22, y 107/60 heights 909/320; `section.spine` is a `tokens.json` type row (Fraunces 600 44/54 A4, 36/44 phone) and vertical fitting now steps down to honour the box width inside the narrow phone margin. Anime's `page.atelier` plate keeps its own `{entry.native}` spine for items still on Anime. Mechanics and data-only custom-section use are in `docs/style-authoring.md` §7 and `docs/composition-engine.md` §6; proofs are `backend/tests/test_curated_page_parts.py` (data-only move/disable, second desk/source, dynamic custom section/subsection ids, duplicate/unowned mutations) and `test_curated_page_compositions.py::test_native_titles_print_on_the_owning_section_page` on both refetched nights. The two refetched-night page baselines were re-pinned 19 December 2026 for the Watching spines plus the land-79 drift, with reasons in the test docstring; `scripts/page_hashes.py` stayed 6/6. Pass 2 (19 December 2026) passes the frame's own type cell into the page-part context (`type_scale=frame.type_scale`) and makes the vertical width fit keep the stated leading ratio, never `line_px < size_px`, so the phone spine prints its 36/44 token shrunk into the 22 px margin as 22.0/27.0 and 21.5/26.0 without overlap. Rendered at 100 % through `scripts/page_png.py` on both refetched nights (A4 pages 39/40; phone pages 63/64 and 66/67): every glyph's ink stays inside its own `line_px` cell (0 ink rows outside, minimum 7 blank rows between phone cells, 15 on A4). **Provisional** only until the art reviewer judges those rendered pages beside the previous design; what would change it is a judged collision or page red at those boxes, which changes the style boxes rather than the engine.

**Confirmed — a watch_grid whose material is episode cover art prints a card grid, not the type marquee and slate (owner visual finding v2, 20 December 2026; lane `curated-watching-anime-pictures-1`).** On `live-2026-11-16` a4 p30/p31 and phone p56/p57 Watching printed two aired episodes with 0 picture primitives and 727/849 px (a4) of slack: `format: watch_grid` states `body_shape: program`, so `flow/deskflow.py::_watch_program` printed the Screening Room type marquee (its portrait still cannot hold `MARQUEE_ASPECT = 1.3`) and slate rows (which carry no picture). The style's `watch-grid-cell` block already states a 260-306 px picture with the series, title and creator, and `rows_across: 3`; the page template table now carries `card_grid` (`Band((CELL, CELL))`, the phone linearises to one cell), `TEMPLATE_ORDER["watch_grid"] = ("card_grid",)`, and `format_spec(...).card_when` (style data: `facts.kind eq episode`) selects the card grid only where the material matches and offers a usable portrait still (`flow/screening_room.py::card_still`). A video still, a refused or a pictureless day keeps the Screening Room unchanged (`test_curated_watch_program.py` 7 passed). `PageFiller._close` no longer demotes a still the card grid holds to a closing text row (`Template.keeps_stills`), so the phone prints both cards on two pages instead of one picture plus a brief. Measured `live-2026-11-16` a4: Watching p30 = 2 items, 2 pictures (305 px), slack 318 px; phone p54/p55 = 1 card each, 1 picture each, slack 162/193 px; a4 plan 36 pages (was 37), phone 65 (was 67). `live-2026-11-16-refetched` agrees (a4 p28 2 pictures; phone p53/p54 1 each; 34 / 64 pages). Day-12-01/-11-30 refetched watching pages are untouched because their stills are missing/refused (0 usable) and the format therefore prints the Screening Room (page-parts/phone-spine tests green). Proofs: `backend/tests/test_curated_watch_anime_pictures.py::test_watching_prints_a_watch_grid_card_picture_for_every_item`, mutation `card_still -> False` red 0 pictures for 2 items. **Provisional** until the art reviewer judges the rendered cards beside the Screening Room; what would change it is a judged card/material rule, which changes `card_when` or the style block, never a desk branch.

**Confirmed — the Anime desk falls back to a wall of covers when the night names no form direction (owner visual finding v2, 20 December 2026; lane `curated-watching-anime-pictures-1`).** `live-2026-11-16` a4 p29 / phone p53-55 printed Anime's 15 AniList items as a text digest with 0 picture primitives because the chosen `page.atelier` plate states `plate.unavailable` when `plan.art.forms` has no route for the desk. The new measured path `plan.form_direction` (`contracts/measured_paths.py::MEASURED_PATHS`, resolved by `flow/desk_direction.py::direction_of`) lets the style say what the desk needs: `page.atelier` needs `facts.picture present` and `plan.form_direction eq true`; the new lower `page.covers` composition (`form: wall`, preference 5) needs `facts.picture present` and `plan.form_direction eq false`. The one chooser therefore refuses the atelier with `composition.needs_unmet` (`path: plan.form_direction`) on the undirected live night and chooses `page.covers`; on the directed refetched nights it chooses `page.atelier` and refuses `page.covers` (atelier spine/native title preserved; `day-2026-12-01-refetched` a4 p31 cover 5 pictures, p32-34 digest unchanged). The wall spec (`weight: facts.length`, `floor_px` 120/120, `caption: title_only`, `timecode: false`, `caption_px: 36`, `strip_px: 32`, `channel_word: {name}`) draws one picture for every one of the 15 items with a picture URL: live-2026-11-16 a4 p29 = 15 pictures / 15 items, slack 234 px; phone p53 = 15 pictures / 15 items, slack 68 px, plan 36 a4 / 65 phone pages. Refetched live nights agree (a4 p27 15 pictures; phone p52 15). Proofs: `test_the_anime_fallback_prints_a_cover_for_every_item_with_a_picture` and `test_the_refetched_night_keeps_the_atelier_page` in `backend/tests/test_curated_watch_anime_pictures.py`; mutation restoring the old sparse path (remove `page.covers` and the direction need) red with 12 of 15 covers missing. **Provisional** until the art reviewer judges the wall fallback beside the atelier; what would change it is a judged caption/crop rule, which changes the `page.covers` wall row, not the chooser.

**Confirmed — a desk page keeps its own content when a chosen composition draws nothing (owner visual finding, 19 December 2026; lane `watching-native-title-1-pass2`).** On `live-2026-11-16-refetched` a4 p27 / phone p52 the Anime digest page printed only three furniture primitives (paper name, folio, desk label) and zero items: the chosen `page.atelier` plate stated `plate.unavailable` (the night gave the desk no form direction) and `flow/desk_forms.py::_draw` replaced the desk page with the empty plate plus its furniture, dropping the desk's 15 items on a4. `_draw` now keeps the desk's own page and appends the procedure's reasons when a procedure draws nothing, and drops an inserted blank page that has no content; an empty desk (`desk.item_ids` empty) emits no composition page. Proof: `backend/tests/test_curated_desk_page_content.py` (`live-2026-11-16` and `live-2026-11-16-refetched`, a4+phone: no body page is letterhead-only; Anime prints its items or has no page), red first 8 failed 45.06 s, green 8 passed 48.07 s after the fix. Page counts are unchanged (`live-2026-11-16` a4 37 / phone 67; refetched a4 35 / phone 66), `scripts/page_hashes.py --check` is 6/6 and `page_compositions_baseline.py --write` is byte-identical (anime is a composed desk, excluded from that baseline). **Provisional** until the art reviewer judges the restored page; what would change it is a case where the desk's own page is unwanted (the composition chooser then needs another rule, never wiping the page).

**Confirmed — a composed desk page's folio names the desk that owns it (Astra-2 reader finding on preview live, 20 December 2026; lane `curated-watching-anime-pictures-1`).** On preview `live-2026-11-16` a4 p30 (our tree p31, after the picture pages shift) the YouTube `watch_grid` page printed folio label `ANIME`, and phone p56/p57 printed no label: `flow/desk_forms.py::_draw` kept the old page's `folio` furniture and dropped the running head when a composition replaced the page, and `pages/page_names.py::align_folios` could only copy a printed head or re-read the stale folio when none printed. `_draw` now redraws each composition page's folio from `desk.name` (`furniture/head.folio(..., section=desk.name)`), so the Anime, Watching and YouTube pages print ANIME, WATCHING and YOUTUBE on a4 and phone (live and refetched). Proof: `backend/tests/test_curated_watch_anime_pictures.py::test_each_composed_desk_page_names_its_owner_in_the_folio` red first (4 failed: a4 p31 says ANIME; phone p56 folio lacks a label) then 4 passed; the expected owner is the plan desk, not the shared `watch_grid` format. **Provisional** until the art reviewer checks the rendered feet; what would change it is a judged label for a composed page, which changes the style/desk word rather than restoring stale furniture.

**Noted for review — preview phone p53-55 repeated five AniList titles across ten distinct IDs; do not dedup by title (Astra-2 reader finding, 20 December 2026; lane `curated-watching-anime-pictures-1`).** On the frozen preview (`b3e8f25b0`, which includes the band-gap-fill From More band), phone p53-55 Anime digest printed 15 items and a `From More · 5` band on p55; the five band items are unclaimed AniList copies (distinct `item_id`/`version_id`, same `source_id`, URL and `series_id`, e.g. `anilist:209219`), so five AniList series copies each repeat an exact title and summary already printed on p53-54 (one series appears twice on p55). They are not duplicates by item id and must never be deduped by title. This lane's `page.covers` wall replaces the three sparse digest pages with one 15-cover page (p53, slack 13 px), carrying only the desk's 15 claimed items and no From More band, so the repeat does not reproduce on this branch; the frozen preview repeats trace to the band-gap-fill lane's More offer set. Coverage keeps the reader contract: distinct items that share an exact title or `series_id`, including across neighboring pages, print a visible factual distinction from supported facts (episode, season, date, edition or version), never a silent skip by `series_id` or a title dedup; every Watching episode shows its episode marker (titles carry `Episode 7`), and `test_repeated_titles_and_episodes_are_visibly_distinguished` pins the per-page title/episode case. What would change it: a merged preview that still offers an unclaimed same-`series_id` copy beside a printed one keeps the copy (never skip by `series_id` or dedup by title) and prints a visible version/episode distinction from supported facts; a missing fact is a data gap, not an invented discriminator.

**Provisional — `slow`-marked tests get a 900 s `pytest-timeout` body deadline, not 300 s (19 December
2026).** The default 300 s body deadline killed honest `slow` corpus tests:
`test_curated_rhythm_corpus_order.py`'s order test measured 334.1 s (audit), 433.72 s (lane),
504.81 s (pre-patch) and 566.19 s (reviewer under load), and `test_curated_video_credit` 220.7 s.
Root `conftest.py` now applies a 900 s `pytest-timeout` marker to `slow`-marked items (1.59× the
worst measured, inside `land_check`'s 1200 s owner-tests cap) through the same `slow` predicate that
exempts them from the 300 s SIGALRM alarm; unmarked items keep `pyproject.toml`'s 300 s. Outer bounds
are unchanged: `make tests`/`verify-changed`'s 600 s memguard selection cap, `land_check`'s 1200 s
owner-tests cap, `land-suite`'s 3600 s pytest child and the CI jobs' 35/40 min. Reproduced with a
2 s slow probe under `-o timeout=1` (passes; an unmarked 2 s probe fails). **Provisional** until a
slow test approaches 900 s or an owner revisits the 600 s memguard cap.

**Provisional — a reading page prints the accepted "From More" band; More names a cut story's
continuation once (19 December 2026).** The band contract is owned by
[composition-engine.md §10](composition-engine.md#10-the-pages-end) (lines 252-253); its edition
ration is `band_max_per_edition` in `contracts/edition_shape.py` (code citation: owner, D183),
and the page-end offers are `flow/pages/page_offers.py` / `flow/pages/page_end.py` `fill_last_page`
(code citation: D221: balance, own material, then the band). `composition-engine-gaps.md` GAP-01
calls it "the accepted 'From More' band on a cut story's last page", and archived GAP-09
(2 December) marks the two `test_curated_pairing_reading_page.py` assertions as expected reds
because "the ruling that accepts it is not in `docs/`"; no tracked owner log carries that
2 December ruling, so its acceptance is Provisional until an owner record is tracked. What the
product prints: a reading page's foreign primitives sit only in the band (`flow/page_end_band.py`
`_rendered_uncached`/`_spotlight`; `flow/makeup_row.py` `preview_grid`) with group id
`band:<owner>`, `preview:band:<owner>` or `preview:band-rows:<owner>`, or the continuation
`tape:<item>` picture strip (`flow/feature_page.py`). The owner is a story the page prints
(`flow/pages/page_end.py` `fill_last_page` sets `owner` to the cut story: `band:<story>`,
`preview:band:<story>`, `preview:band-rows:<story>`) or a page's own desk
(`flow/pages/page_end_hole.py` `page_hole_entries` sets `desk:{page.desk}`: `band:desk:<desk>`,
`preview:band:desk:<desk>`, `preview:band-rows:desk:<desk>`), and More repeats an item only as a
cut story's one continuation row (`article.cut`, `flow/more_cuts.py`, rulings D128/D130;
`more:desk:<desk>` in `flow/furniture/more_fit.py`) or an accepted band teaser; an uncut
feature, pairing or rundown row never repeats. One-print ownership across pages stays GAP-01
open: if the owner rules that the band and More print an item once, the change is GAP-01's
one-placer, not a weaker assertion in the pairing tests.
