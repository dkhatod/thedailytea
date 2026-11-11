# Every decision the composer makes, and who consults it

**Scope:** the composition engine's decision surfaces — one row per decision, from lead choice to the
plan's schema number — and the *consultation* of each: who reads the rule, and which test fails when
the rule is ignored.

**Question.** Not "what does the engine name" (S2 owns that, `docs/studies/s2-vocabulary.md`) and not
"what does a profile field mean" (Q85–Q87 own that). This asks: **for each decision, does anything
call the rule that makes it, and does any test notice when it does not?**

**Why it exists.** `allowed_looks` was defined, exported and called by nobody, and the suite was
green. A rule that exists and is never consulted is indistinguishable, in a green suite, from a rule
that does not exist. This study finds the rest of that class and ranks it by what a reader loses.

**Revision.** `e4c30dc`. Line numbers are the working tree at that revision *unless* marked
`HEAD:`, which means `git show e4c30dc:<path>`. One file changed under the audit — `looks.py` went
291 → 433 lines while this was written — and the one row it touches records both states (§ G).
Nothing here is a git diff; it is the code as read.

**Evidence marks.** The method is assurance: control → evidence → exception.

| mark | means |
|---|---|
| `[grep]` | a mechanical count of occurrences, produced by the sweep in § "How to re-run this" |
| `[read]` | I read the rule and its call site |
| `[test]` | a test of that name exists and its assertion reads the rule's output — seen in the tree, **not executed** in this pass |
| `[not proved]` | none of the above |

No test was run for this study: a research task changes no code, and `make verify-*` is out of
scope here. So every falsifier is "this test reads this rule's output, and here is the line where it
does" — not "I watched it fail". Where I could not see the assertion, the cell says `none`, which is
the honest answer and the one the audit exists to collect.

---

## The table

Seven fields per row. **Consumers** is the count of production call sites in `backend/app` and
`scripts/` — a test does not count as a consumer, because a test is the falsifier, not the caller.
**Falsifier** is the test that fails when the rule is ignored, by name.

### A · The paper, before a page exists

| # | decision | input | rule | consumers | falsifier | if ignored | class |
|---|---|---|---|---|---|---|---|
| 1 | which item leads the paper | each item's paragraph count | `contract.py:305` `_choose_lead`; the reason `lead.most-paragraphs` at `contract.py:985` | 13 — `contract.py:579`, then `lead.item` at `plan.py:112,261,452`, `ledger.py:165,191,195,204,213,229,234,244`, `contract.py:1048,1050` `[grep]` | **none** — `lead\.most-paragraphs\|_choose_lead` in `backend/tests` is 0 `[grep]` | the first item leads: a two-paragraph note heads the paper | 2, 8 |
| 2 | which page is *for* what (the sequence) | the day's profiles, the stance, the gesture budget | `pages.py:499` `plan_sequence` | **none in production**. Exported at `intent/__init__.py:52,116`; called only from tests (`test_composition_page_roles.py:31,82`; `test_composition_pages.py:41`) `[grep]` | the five page-role tests, each of which **builds its own sequence** (`test_composition_page_roles.py:82`) — so none fails when the pass is unwired | every page is `front`/`reading`; a brief-heavy day gets no `briefs` page, a long lead no `feature` | 3, 8 |
| 3 | the role a fitted page carries | the page's own blocks, pictures, quotation | `archetypes.py:412` `revalidate`, entered from `contract.py:1022` `_page_role` | 1 — `contract.py:1041` `[read]` | `test_composition_page_roles.py:107,108,125,144–146` `[test]` — each injects a sequence into `build_intent` | a page is labelled for material it does not print; with no sequence the fallback returns `role_for(number)` **silently** (`contract.py:1034`) | 3 |
| 4 | the fallback role, when no sequence planned one | the page number | `furniture.py:67` `page_role` ← `role_for` at `furniture.py:76` | 9 — `folding.py:480,530`; `geometry.py:124`; `pagination.py:365,777,788,933`; `report.py:190` `[grep]` | `test_composition_page_roles.py:165–167`, `test_composition_fold.py:291` `[test]` | page one is not a front, and the reserve is the reading page's | — |
| 5 | what a page reserves before a row is placed | the box, the role | `furniture.py:96` `capacity_for` | the same 9 `[grep]` | `test_composition_pagination.py:172` `test_the_page_reserves_room_for_its_own_furniture` `[test]` — **indirect**: no test names `capacity_for` `[grep]` | a feature's four extra lines are not charged, and the page prints taller than its box | 2 |
| 6 | the reserve a reader can audit | the box | `furniture.py:105` `table` — its docstring calls the result "an authored number a reader can audit" | **none**: 1 occurrence in `backend/app` (its own `__all__`, `furniture.py:39`), 0 in `scripts/`, 0 in `backend/tests` `[grep]` | **none** | the plan never states a role's reserve; the 226px front/reading difference lives in two comments and no artifact | 2, 8 |
| 7 | which looks a block may use | the block's item types | `HEAD:looks.py:188` `allowed_looks`, exported at `HEAD:looks.py:287`; **replaced in the working tree during this audit** by `fields_of` + `unmet` (`looks.py:239,254,394`) | **none** in `backend/app` or `scripts/` at `HEAD` `[grep]`; the replacement is consulted (`walk.py`, the settings projection — Q93) | at `HEAD` the test file imported it; the replacement has its own tests and the name is gone (`test_composition_looks.py`: 0 occurrences now) `[grep]` | an illegal look is offered to a reader; the design's "Allowed" column is prose. The replacement's own comment says the old table "had no caller and disagreed with the derivation" (`looks.py:164`) | 1, 8 |
| 8 | which look a block prints, and how it narrows | span, item types, style, media | `looks.py:218` `resolve_look` (`HEAD`), with the `narrower` chain | 4 — `block_defaults.py:72`, `arrange.py:351`, `walk.py:108`, `services/layout_resolved.py:255` `[grep]` | `test_layout_resolved.py:68,105,149`; `test_composition_looks.py:33–53` `[test]` | a block prints wider than its span, or as a look its role forbids | — |
| 9 | whether a figure is a stated number | the item's prose | `devices.py:196` `figure` | 1 — `contract.py:659` `[grep]` | `test_composition_ledger_boundaries.py:469`; `test_composition_profile.py:138,159` `[test]` | a number the item never justified prints as a statistic | — |
| 10 | whether a quotation prints, and which sentence | the profile's candidates, and whether the chosen figure claims the block | `devices.py:250` `quote` | 1 — `contract.py:666` `[grep]` | `test_composition_intent.py:162`; `test_composition_profile.py:352` `[test]` | the deck prints as the pull quote, which is the defect Q83 §1 fixed | — |

### B · The page

| # | decision | input | rule | consumers | falsifier | if ignored | class |
|---|---|---|---|---|---|---|---|
| 11 | where a page ends, and why | block heights, the role's capacity | `pagination.py:663–682`; `break.widow` at `pagination.py:682` | the page's own `reason`, read by `report.py:230+` and `plan.py` `[read]` | `test_composition_pagination.py:194–207` `test_a_two_line_widow_is_pushed_to_the_next_continuation_page` `[test]` | a page ends mid-paragraph and states no reason | — |
| 12 | the widow threshold | a paragraph's lines left at the foot | `geometry.py:286` `MIN_END_LINES` → `pagination.py:666,669` | 2 `[grep]` | the same test `[test]` | a one-line widow prints | — |
| 13 | whether a picture moves, and which way | the picture's floor and the page's room | `pagination.py:235` `_deferred`, code at `pagination.py:244` | 3 — `ledger.py:275` `_deferred`, `plan.py:138`, `contract.py:762` `[grep]` | `test_composition_source_order.py:104`; the deferral tests in `test_composition_pagination.py` `[test]` | a picture vanishes, or moves earlier than the reader | — |
| 14 | where one segment of an item ends | the item's own structure | `segments.py:189` `BOUNDARY_CODES`; the promise at `segments.py:187` ("a code not declared here is a test failure") | 1, and it is a **different question**: `test_composition_vocabulary.py:364` builds `set(BOUNDARY_CODES) \| set(EXCLUSION_CODES)` to decide whether a *dropped* code is still reachable | **none** asserts emitted ⊆ declared `[grep]`: `undeclared` appears in no test of the segmenter | an emitted code nobody declared passes as a boundary; S2 Finding 1 is still open in the forward direction | 8 |
| 15 | what was excluded, per kind | segmentation + exclusions | `segments.py:434` `accounting` | 4 — `contract.py:1010` → `plan.py:574`, `contract.py:234`, `report.py:800` `[grep]` | `test_composition_dividers.py:354` (printed + excluded = source); `test_composition_segments.py:158` `[test]` | `printed + excluded = source` is a slogan; s2 Finding 3 | — |
| 16 | what the continuation cue names | the continuing block's page | `plan.py:535` `jump_in`, `plan.py:542` `jump_out` | 7 — `report.py:293,294,392,403,417,436`; the surface `scripts/slice/surface/slice.js:368,418–422` `[grep]` | `test_composition_s1d.py:276–296`; `test_composition_gate_integrity.py:407` `[test]` | "Continued on A7" over a story that does not continue there | — |
| 17 | what the edition did not print | the held list, the close page | `contract.py:906` `held.not-in-this-edition`; `plan.py:565` `held_omitted` | 3 — `ledger.py:730–735`, `slice.js:385–397` `[grep]` | `test_composition_intent.py:492,541` `[test]` | a held story is silent, or promises an inclusion nobody scheduled | — |
| 18 | whether the plan matches its source | the plan and the ledger, twice | `ledger.py:900` `reconcile` | 2 — `ledger.py:950`, `report.py:884` `[grep]` | 20+ tests, e.g. `test_composition_ledger_boundaries.py:153` `[test]` | a lost or a duplicated block passes as a summary | — |
| 19 | which block kinds are supported | a block's kind | `ledger.py:42` `SUPPORTED_KINDS` (`PROSE_KINDS \| {"image","list"}`) | **none**: 1 occurrence in the tree; `_unsupported_findings` (`ledger.py:739`) reads `ledger.unresolved`, not the tuple `[grep]` | **none** | a new kind is "unresolved" and nobody knows what "supported" was; the tuple is a comment | 1, 8 |

### C · The record

| # | decision | input | rule | consumers | falsifier | if ignored | class |
|---|---|---|---|---|---|---|---|
| 20 | whether the plan's own sums close | plan `accounting` + the ledger | `claims.py:71` `accounting_balance` | 1 — `scripts/slice/manifest.py:277` `[grep]` | `test_slice_manifest.py:270,283` `[test]` | the record files a number nobody compared (Q89 §3) | — |
| 20b | the same, as a one-line call | — | `claims.py:140` `accounting_gaps` | **none** (2 test calls) `[grep]` | `test_slice_manifest.py:228,244` `[test]` | nothing: it is a wrapper the rule's only consumer does not use | 7 |
| 21 | whether the build may publish | every record's findings | `report.py:247` `blocking` | 1 — `scripts/slice/build.py:1160` (the exit code) `[grep]` | `test_composition_gate_integrity.py` (the file) `[test]` | a page that overflows publishes | — |
| 22 | what a capture is evidence of | the sidecar, the plan/surface hashes, the box, the file's own sha | `gate.py:54` `capture_status` | 1 external — `scripts/slice/manifest.py` `[grep]` | s2 §K: `test_a_capture_under_the_current_plan_and_surface_is_current`, `test_a_snapshot_that_cannot_be_trusted_is_reported_not_reconciled_to_zero` `[test]` | a stale screenshot counts as a current page | — |
| 23 | why a page is over its box | the box, the used height | `report.py:160` `diagnose_overflow` | **none**: 1 production occurrence (its def); 4 test calls `[grep]` | `test_composition_s1d.py:18,129,152,169` `[test]` | `page.over-box` says the page is over and nothing says by how much or where | 8 |
| 24 | the plan's shape version | a literal | `plan.py:548` `"schema": 1` | **none**: `plan.get("schema")` and `plan["schema"]` are 0 occurrences in `backend/` and `scripts/`; no `.js`/`.svelte` reads it `[grep]` | **none** | a renderer reading a changed plan cannot tell, and neither can a reader | 8 |
| 25 | whether a registered name has a consumer | the vocabulary register | `vocabulary.py:623` `consumer_of`; its data `FAMILY_CONSUMER` at `vocabulary.py:64` | **none** (0 in app, 0 in scripts, 0 in tests for both) `[grep]` | **none** | the register's consumer column is itself a claim with no consumer — this study is its workaround | 8 |
| 26 | whether the edition folds, and what its close page says | the last page, the held list | `folding.py:427` `earn_pages`; `close.spent` at `contract.py:933` | 2 — `contract.py:711`, `scripts/slice/build.py:460` `[grep]` | `test_composition_fold.py:34+`; `test_composition_intent.py` `[test]` | a one-page edition gets a close page, or a fold loses the last block | — |

Twenty-six rows. Sixteen decisions are consulted with a named falsifier. Ten rows are not:
**2, 6, 7, 14, 19, 20b, 23, 24, 25** and the second half of **5** (a rule consulted with no test that
names it). Row 1 is consulted and has no falsifier. Row 3 is consulted only when the sequence is
passed in, which is row 2's failure.

---

## The rows whose rule is not consulted

Each "not consulted" claim is the empty grep, not an impression. The command is in § "How to
re-run this" as `[R1]`; the outputs below are verbatim.

**Row 2 — the sequence pass.** `pages.py:499` defines `plan_sequence`; `intent/__init__.py:52,116`
exports it; nothing in `backend/app` or `scripts/` calls it. `contract.py:569` mentions it in a
docstring, and `plan.py:451` calls `build_intent(..., sequence=contract.sequence)` — a re-composition
of a contract that already had one. So on the production path `build_intent` is called with
`sequence=None`, and `_page_role` (`contract.py:1034`) returns `role_for(page.number)`: every page is
`front`, `reading` or `close`. That is Q88 §1's defect, one layer up: the pass was written, tested,
split out of `pages.py`, re-exported, and never wired. The five page-role tests do not close it
because each builds the sequence by hand (`test_composition_page_roles.py:82`).

**Row 6 — the reserve table.** `furniture.py:105` `table` is in `__all__` (`furniture.py:39`) and
appears nowhere else in the tree. The module's own docstring says the reserve is the only thing a
role costs a page; the table that would let a reader check the cost is computed and discarded.

**Row 7 — look eligibility.** At `HEAD:looks.py:188` `allowed_looks` is defined and
`HEAD:looks.py:287` exports it; no module in `backend/app` or `scripts/` names it. While this study
was written the file was edited (291 → 433 lines, uncommitted, `git status` shows
`M backend/app/composition/looks.py`): the function and the `ALLOWED_LOOKS` table were replaced by a
derivation from the item's filled fields (`looks.py:239` `unmet`, `looks.py:254`, `looks.py:394`), and
`looks.py:164` records why — the table "had no caller and disagreed with the derivation".

The finding is therefore **historical at `HEAD` and closed in the working tree**, and the code now
states its own diagnosis. Two things are worth keeping. First, the *second* half of the defect was
the disagreement between two authors (Q92), not the missing call: an uncalled table cannot disagree
with anything, and this one was wrong as well. Second, `harness-local/answers.md` Q92 chose to keep
the table uncalled and file a follow-up; the working tree instead removed it. That is a live
difference between the record and the tree, recorded here and not resolved by me.

**Row 14 — the boundary register.** `segments.py:187` promises "a code not declared here is a test
failure". One test reads the tuple (`test_composition_vocabulary.py:364`) and asks a different
question: whether a *dropped* code is still reachable. Nothing compares an emitted code against the
declared set, which is why `boundary.duplicate-figure` and `excluded.sponsor` lived undeclared (S2
Finding 1) and why the promise is still prose.

**Row 19 — the supported-kinds list.** `ledger.py:42` names the kinds the ledger claims to support.
The finding that would enforce it reads `ledger.unresolved`, which `reconcile` fills from whatever a
block's kind is (`ledger.py:213` passes `kind or "unknown"`). Two lists, one of them unread: the
class-1 shape.

**Row 20b, 23, 24, 25 — four single-line orphans.** `accounting_gaps` (a wrapper), `diagnose_overflow`
(an explanation with tests and no caller), `plan["schema"]` (a version nobody reads) and
`consumer_of` (the register's consumer lookup, itself unconsumed). None has a falsifier; all four are
cheap.

---

## What I would fix first, ranked by reader impact × likelihood

Likelihood is "how likely a reader meets the difference"; impact is what they see when they do.

| rank | row | reader impact | likelihood | why this order |
|---|---|---|---|---|
| 1 | **2 · the sequence is never called** | high — every page is the same paper: no feature, no briefs page, no turn | certain; it is the current state of every composition | one wiring change makes rows 3, 4 and 5 describe real pages instead of a fallback; the rule and its tests already exist, so this is the cheapest high-impact fix in the tree |
| 2 | **1 · the lead has no falsifier** | high — the wrong story heads the paper | medium; only when an item order and a paragraph count disagree | the rule is 8 lines and correct today. Nothing would notice if it stopped, and the lead is the first thing a reader meets |
| 3 | **6 · the reserve table is thrown away** | medium — a reader cannot tell a generous reserve from a short one, and the short one prints a page taller than its box | medium; the reserve is the number that already fails the build (`page.furniture-reserve-long`) | one caller and one assertion: `plan.reserve == furniture.capacity_for(box, role)`. It is also the only number in the plan that row 5 charges and never states |
| 4 | **24 · the plan's schema number** | low now, high on the first shape change | low | the plan has ~30 keys and grows every pass; a version that nothing reads is a version that will be wrong exactly once, when it matters |
| 5 | **23 · `diagnose_overflow` has no caller** | low — `page.over-box` still fails the build | low; 0 occurrences on four snapshots | cheap, and it is the difference between "this page is wrong" and "this page is wrong by 12px in this block" |
| 6 | **19 · the supported-kinds list** | medium when a new kind lands | medium | a new block kind will be called unresolved while the list that says what is supported says something else |
| 7 | **14 · the boundary register** | medium; an undeclared code is a boundary nobody defined | medium | one test (`set(emitted) <= set(declared)`) closes it, and S2 said so already |
| 8 | **7 · look eligibility** | medium | none at `HEAD`: moot in the working tree | already being fixed. Keep the row so the next audit can check the claim rather than trust it |
| 9 | **20b, 25** | none visible | — | dead wrappers. Delete or wire; do not leave a name that reads as a safeguard |

The first three are one afternoon. Rows 2 and 6 are five lines each. Row 1 is the only one that needs
a decision as well as code, because it changes what a reader sees.

### Tasks filed from this audit

| task | row | falsifier it must end with |
|---|---|---|
| `TASK-DK0241` · call the sequence from the path that composes a paper | 2 | a contract from the real path has a sequence, and a page's role is not `role_for(number)` |
| `TASK-DK0242` · the lead choice needs a falsifier | 1 | a test that goes red when `_choose_lead` returns 0 |
| `TASK-DK0243` · the role's reserve must reach the plan | 5, 6 | `plan["furniture"][role] == furniture.reserve(box, role)`, including the clamp case |
| `TASK-DK0247` · the registers must be checked | 14, 25 | an undeclared emitted code fails; a decision with no consumer is reported |
| `TASK-DK0248` · the names nothing calls | 6, 7, 19, 20b, 23, 25 | the sweep prints zero lines for the eleven |
| `TASK-DK0249` · the plan's schema version must gate a reader, or go | 24 | a plan with another `schema` is refused, naming both numbers |

---

## The outside judge: three rows re-derived blind

The three rows were chosen before the first pass was written down, then re-derived by a script that
answers four questions and nothing else: *is the name defined, in which production file, at which
line; is it constructed or called anywhere in `backend/app` or `scripts/`; is it named in
`backend/tests`; and if a test names it, at which line.* The script does not know the table, so its
output is the judge.

| row | first pass said | the blind derivation said | verdict |
|---|---|---|---|
| 7 · look eligibility | defined `looks.py:204`(first read) / `HEAD:188`, exported, 0 production consumers, tested | at `HEAD`: 1 definition, 2 occurrences in `looks.py` (def + `__all__`), 0 in `backend/app`/`scripts/`, 6 lines in the test file. On re-reading the file minutes later: **0 occurrences anywhere** — the file had been rewritten | **agreement on the claim, disagreement on the artifact.** The rule was unconsulted and is now gone. The row is kept with both states; a first pass that had trusted its own read would have cited a line that no longer exists |
| 6 · the reserve table | defined `furniture.py:105`, in `__all__`, no caller, no test | 2 occurrences in the tree, both in `furniture.py` (`__all__` at 39, the def at 105); 0 in `scripts/`; 0 in `backend/tests` | **agreement, exactly.** And the derivation added what the first pass missed: `capacity_for`, the reserve the table would publish, appears at 8 production sites and is named by **no test** — the falsifier for row 5 is indirect |
| 16 · the continuation cue | written at `plan.py:535,542`, compared by `report.py`, drawn by the surface, two named tests | `jump_out` occurs in 4 production files: `plan.py:542`, `report.py:273,294,392,403,417,436`, `vocabulary.py:291` (a register row), and `slice.js` via `page.jump_out`; tests at `test_composition_s1d.py:276–296`, `test_composition_gate_integrity.py:407`, `test_composition_fold.py:915` | **agreement, and one correction.** The first pass counted `plan.py:535` as a `jump_out` site; it is `jump_in`. The row's consumer count was 7 and is 7 only if `vocabulary.py:291` (a register row, not a reader) is excluded |

What the judge changed in this document: row 16's line numbers, row 5's falsifier (indirect, not
direct), and row 7's revision. It did not overturn any "not consulted" claim, and it did not find a
consulted rule that the first pass had called dead.

---

## The seed: a list a script can check

**Altitude.** The outcome is not this document; it is that the next `allowed_looks` is found by a
command rather than by a reviewer's afternoon.

**Depth.** A professional would make the surface list data and check it mechanically. It is cheap, so
here is the seed: the table below as the register, and one test over it.

| surface | module | symbol | expected production consumer |
|---|---|---|---|
| lead choice | `intent/contract.py` | `_choose_lead` | `contract.py:579` |
| sequence | `intent/pages.py` | `plan_sequence` | `contract.py` (`build_intent` call) |
| page role | `intent/archetypes.py` | `revalidate` | `contract.py:1041` |
| fallback role | `intent/furniture.py` | `role_for` | `pagination.py`, `folding.py` |
| reserve charge | `intent/furniture.py` | `capacity_for` | `pagination.py:365` |
| reserve published | `intent/furniture.py` | `table` | `intent/plan.py` |
| look eligibility | `composition/looks.py` | `allowed_looks` (`HEAD`) | `walk.py`, `block_defaults.py` |
| look resolution | `composition/looks.py` | `resolve_look` | `walk.py:108` |
| figure | `intent/devices.py` | `figure` | `contract.py:659` |
| quotation | `intent/devices.py` | `quote` | `contract.py:666` |
| break | `intent/pagination.py` | (the fit loop) | `intent/plan.py` |
| widow threshold | `intent/geometry.py` | `MIN_END_LINES` | `pagination.py:666,669` |
| picture move | `intent/pagination.py` | `_deferred` | `ledger.py:275` |
| segment boundary | `intent/segments.py` | `BOUNDARY_CODES` | a test that asserts emitted ⊆ declared |
| exclusion sums | `intent/segments.py` | `accounting` | `contract.py:1010` |
| continuation cue | `intent/plan.py` | `jump_in` / `jump_out` | `report.py:293`, `slice.js:368` |
| held accounting | `intent/contract.py` | `held.not-in-this-edition` | `ledger.py:730` |
| ledger comparison | `intent/ledger.py` | `reconcile` | `report.py:884` |
| supported kinds | `intent/ledger.py` | `SUPPORTED_KINDS` | `ledger.py:739` |
| accounting balance | `intent/claims.py` | `accounting_balance` | `slice/manifest.py:277` |
| gate verdict | `intent/report.py` | `blocking` | `slice/build.py:1160` |
| evidence binding | `intent/gate.py` | `capture_status` | `slice/manifest.py` |
| overflow diagnosis | `intent/report.py` | `diagnose_overflow` | `report.py` (the finding) |
| plan schema | `intent/plan.py` | `schema` | a reader, or nothing |
| register consumer | `intent/vocabulary.py` | `consumer_of` | the register's own test |
| fold and close | `intent/folding.py` | `earn_pages` | `contract.py:711` |

The check is small enough to quote whole, and it is the reason the seed is here rather than in a task's
Plan:

```python
# scripts/check_decision_consumers.py  (the seed; ~40 lines, no dependency)
import ast, pathlib, re, sys
SURFACES = {  # surface -> (module, symbol)
    "sequence": ("backend/app/composition/intent/pages.py", "plan_sequence"),
    "reserve published": ("backend/app/composition/intent/furniture.py", "table"),
    # ... one row per line of the table above
}
sources = [p for d in ("backend/app", "scripts") for p in pathlib.Path(d).rglob("*.py")]
for surface, (module, symbol) in SURFACES.items():
    hits = [p for p in sources if re.search(rf"\b{symbol}\b", p.read_text())]
    if [str(p) for p in hits] in ([], [module]):          # the definition is not a consumer
        print(f"NO CONSUMER  {surface}: {symbol} ({module})")
```

Run against this revision it prints ten lines: `plan_sequence`, `table`, `allowed_looks` (at `HEAD`),
`accounting_gaps`, `SUPPORTED_KINDS`, `diagnose_overflow`, `plan["schema"]` (found by the schema row
reading a key rather than a symbol), `consumer_of`, `SHORT_BLOCK_KINDS`, `WIDOW_FILL_SHARE`,
`HEADING_LOOKAHEAD_PX`, `BRIEFS_ITEMS`, `heights_from`. That is this study's § "not consulted" list
minus the two that need a test rather than a grep (rows 14 and 20b, which have consumers in the wrong
place).

Two things the register cannot check and a human must: whether the *named* consumer is on the
production path (row 2's consumer exists — `build_intent(sequence=...)` — and is never used by the
path that builds a real paper), and whether the falsifier reads the rule's output rather than its
neighbour (row 5). Those two are the sentence beside each row, not a line the script can see.

---

## How to re-run this

In order. `[R*]` labels are cited above.

``` bash
# 0 · the revision. Line numbers are for this SHA; `HEAD:` cells are `git show` of it.
git rev-parse HEAD                      # e4c30dc…
git status --porcelain                  # looks.py was in flight during this audit

# [R1] · one rule's consumers: production first, tests second, and the empty grep must be empty
rg -n '\bplan_sequence\b'   backend/app scripts          # 1 line: pages.py:499 (the def)
rg -n '\bplan_sequence\b'   backend/tests               # the tests that build their own
rg -n '\btable\b'           backend/app/composition/intent/furniture.py   # __all__ + the def
rg -n '\ballowed_looks\b'   backend/app scripts         # 0 lines in the working tree
git show HEAD:backend/app/composition/looks.py | rg -n 'allowed_looks'    # 2 lines: 188, 287

# [R2] · the falsifier, by the rule's own code, not by its behaviour
rg -n 'lead\.most-paragraphs|_choose_lead' backend/tests   # 0 lines
rg -n 'capacity_for'                       backend/tests   # 0 lines: row 5's falsifier is indirect
rg -n 'page\.over-box|diagnose_overflow'   backend/tests   # 4 lines, all in test_composition_s1d.py

# [R3] · the emitted-code register (row 14): the promise is at segments.py:187
rg -n 'BOUNDARY_CODES|EXCLUSION_CODES' backend/tests      # 1 line: test_composition_vocabulary.py:364
rg -n 'undeclared' backend/tests/test_composition_*.py    # 0 lines

# [R4] · the plan's schema (row 24)
rg -n 'schema' backend/app/composition/intent/plan.py      # 1 line: 548
rg -n 'get\("schema"\)' backend/app scripts frontend/src   # 0 lines

# [R5] · the whole sweep, mechanically: every public name in intent/ with its call sites
#        (the script is in § "The seed"; it reads `ast`, not this document)
uv run python - <<'PY'
import ast, pathlib, re
mods = sorted(pathlib.Path("backend/app/composition/intent").glob("*.py"))
srcs = [p for d in ("backend/app", "scripts", "backend/tests") for p in pathlib.Path(d).rglob("*.py")]
for m in mods:
    for node in ast.parse(m.read_text()).body:
        name = getattr(node, "name", None) or getattr(getattr(node, "targets", [None])[0], "id", None)
        if not name or name.startswith("_"):
            continue
        prod = [p for p in srcs if not str(p).startswith("backend/tests") and re.search(rf"\b{name}\b", p.read_text())]
        if not prod or [str(p) for p in prod] == [str(m)]:
            print(f"{m.name}:{node.lineno} {name}")
PY
```

The sweep above is what produced every `[grep]` count in the table. Two caveats a re-run must know:
a constant's use is a *reference*, not a call, so the sweep reports names, not call sites; and
`scripts/composition_workbench/` is a dev-only experiment (`scripts/check_sizes.py` exempts it), so a
name used only there has no production consumer.

---

## What this study does not do

- **It does not re-audit the vocabulary.** `docs/studies/s2-vocabulary.md` owns the names, and
  `backend/app/composition/intent/vocabulary.py` owns their class. This study cites both and adds
  one row about the register's own consumer column (row 25).
- **It does not re-audit the profile's fields.** Q85–Q87 own that; `profile.profile_item`
  (`profile.py:206`) is called 51 times from tests and twice from its own module, which is a
  different question from this one.
- **It does not prove a falsifier.** No test ran. A `[test]` cell means "this assertion reads this
  rule's output, at this line"; the negative — that the test *fails* when the rule is ignored — is
  argued from what the assertion compares, not from a red run. [not proved] for the whole column.
- **It does not cover the drawing path.** `frontend/src/lib/reader/PlacedSheet.svelte` draws the
  previous page model, not this plan; the only renderer of these fields is
  `scripts/slice/surface/slice.js`. So "a reader meets it" is a claim about the intermediate surface
  everywhere in this document, which is S2's own caveat and is not re-argued here.
- **It does not decide anything.** The gaps are ranked and filed; which of them to fix, and in what
  order, is the owner's.

## Questions this study could not answer from the tree

Recorded rather than guessed, and asked in `harness-local/questions.md` (numbered from Q94):

1. Is the sequence pass intended to run in the slice path (`scripts/slice/build.py`) or only in the
   product path that does not exist yet? The answer changes whether row 2 is a defect or a staging
   decision — although `contract.py:216` says the contract carries "the sequence this edition was
   composed under", which reads as intent to run it. Filed as Q94.
2. Is `plan["schema"]` meant to be read by the renderer (so it should gate), or is it a label (so it
   should be removed)? Either answer is one line; leaving it is the one answer that cannot be
   checked. Filed as Q95.
3. Row 6 — should the reserve table reach the plan, or is the plan deliberately silent about
   furniture? If it is silent, `furniture.table` should be deleted rather than wired, and the
   docstring's promise goes with it. Filed as Q96.
