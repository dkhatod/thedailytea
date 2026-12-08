---
id: TASK-DK0559
title: "Per-paper sources, main sections and the per-paper Sources page"
owner: "Dhruv Khatod"
branch: ""
base: "5b8c59bb5cc52e367539b5ac30d0aa94b16fee36"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-06"
updated: "2026-12-06"
---

## Goal
Each paper owns its sources and shows them in four main sections (News, Rooms, Anime, YouTube) with sub-sections. A section with no sources prints nothing on the paper. Sources are added and managed per paper, from a section row, and the global Sources page goes away.

## Non-goals
A starter Anime source (owner ruled: Anime starts empty). Custom reader-named sections. Per-paper Look. Moving source data between papers. Changing the composition engine's layout rules.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Rooms" is the full-bleed topic room Google News topics print in (`look: showroom`, form `room`), so it is the home of the Google News topics, a sub-group of News. A source already links to a paper (`LinkedSource`); what is global is the page, nav and redirects. "Shows up as a section": a section prints only when a source feeds it. This is already true for printing (empty desks print nothing) and is made true in settings copy and contents.
- **Questions asked:** Starter Anime source? No, it starts empty. What is Rooms? The Google News showcase. Several papers per account? Yes. Sub-sections? Yes.
- **Beyond the ask:** A section row shows its sources and an Add control that files the new source into it. A source's kind decides its section by data, so no per-plugin code.
- **Raw material:** `app/onboarding/configured_defaults.py`, `routes/sources/+page.svelte`, `lib/paper/SourceManager.svelte`, `Mastbar.svelte`, `lib/server/sourceActions.ts`, `desks.json`, ADR-0138, ADR-0139.
- **Method and tools:** Failing test first per step. Real browser at 100% for the settings and sources pages.
- **Independent proof:** New account: Anime has no stories and does not print. Add an AniList source from the Anime row: the next edition prints Anime. A second paper does not see it. `/sources` lands on the current paper's page.
- **Rewritten ask:** Make a paper's sources its own, managed from its own page and from its section rows, so every main section exists in settings and prints only when fed.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The reader's settings page, the paper's contents page, and the dev worker's composed edition.
- **Plausible failure:** A source added from a row is linked to the account, not the paper, so a second paper shows it. Or an empty section still prints a header.
- **Falsifier:** Two papers on one account: a source added in paper A is absent from B's page and edition. A paper with no Anime source has no Anime page and its quiet line names Anime. Both must fail before the change.

## Plan
Order matters: 1 and 2 need no UI; 3 to 5 depend on 2.

1. **Main sections as data.** Group the style so News (with the Google News "rooms" as its topics), Anime and YouTube are the front sections; others move under More or News. Edit `desks.json` positions and `parent`; no code. Test: the plan lists these first, in this order (knob test: change a position, the order changes).
2. **Empty sections do not print.** Confirm the quiet line and contents omit a section with no sources, and make mute-when-quiet the default for every section that has a parent. Falsifier: new account, Anime has no page.
3. **Per-paper Sources page.** New route `/papers/[slug]/sources` (move `routes/sources`, keep `SourceManager`). `/sources` and `/home` redirect to the account's last-opened paper; with none, to the first. Update `Mastbar`, `lib/paper/routes.ts`, `status.ts`, `connections.ts`, `sourceActions.ts` redirects and the e2e paths.
4. **Add from a section row.** `SectionList` row gets "Add source". It opens the per-paper page with `?section=<desk>` which pre-selects the plugin kinds that desk claims (read from the desk's claim, no per-plugin code) and files the new source with `desk=<id>`. Reuse the Library per-source Section field.
5. **Settings reads sources per paper.** `sourcesByDesk` already counts a paper's sources; add a plain "No sources yet" row state and sort sourced sections first within a group.
6. **Docs.** ADR-0140 (sources are per paper; the global page is retired); update `docs/README.md` front-door if it names the page.

Each step lands with its own failing test; the browser check at the end walks the Independent proof above.

## Progress
- 2026-12-06: Step 1 done (positions as data, test). Step 2 data done: all sections but news/more mute when quiet. Contents tests fail on a clean checkout too; reasons in j65. ADR-0140 accepted.
- 2026-12-06: Steps 3-5 done. `/papers/[slug]/sources` wraps the one source manager and 404s another paper; `/sources` forwards with the query. Section rows have Add source (plugin from `feedOf`). Parity mirror reordered. Browser: forward, Anime row link and setup card checked. Step 6: ADRs 0139/0140 accepted.
- 2026-12-06: Filing is by claim (engine), so no `section` field is written; `/sources` links without a paper id keep forwarding. Generated topics now sort under News (positions shift). Stored search items lacked `topics` until refetched (j69).

- 2026-12-06: Correction: steps 3–5 are incomplete. The route accepts only the default paper; section assignment and two-paper isolation remain unproved. Paper-route source creation now passes `profile_id`; removal uses the per-paper unlink endpoint. Both have focused red-first action tests (5 passed); svelte-check: 0 errors, 3 warnings. The j69 refetch did not prove topic ingestion.

- 2026-12-06: Added scoped `GET /v1/profiles/{id}` and switched the paper Sources load and generation to the requested ID. Added red-first frontend tests for a second paper and generation redirect; 18 focused frontend tests pass, 11 focused backend tests pass, import-linter 13/13, svelte-check 0 errors (3 warnings). Real two-paper isolation and other source actions remain unverified.


- 2026-12-06: Source toolbar: opening Add a source shifted its summary into a separate row. Replaced wrapping layout with a shared grid; browser measured unchanged button and search coordinates at 1200 px and 390 px, both controls independently hit-testable, and no horizontal overflow at 390 px. Focused frontend tests: 78 passed; svelte-check: 0 errors, 3 existing warnings. Playwright regression is running.
- 2026-12-06: j70 recorded four contents failures from the earlier broad quiet-desk mute: missing combined quiet sentence; no expected condensation; missing More in phone and A4 live contents. The broad change was backed out; this run does not prove current behavior. Do not change expectations without distinguishing source-less sections from sourced but quiet sections.


- 2026-12-06: j72 settings focused checks passed 273 tests; svelte-check 0 errors and 3 warnings. Browser: News/Technology Add source opens Google News setup with the current paper and section in its URL. Source toolbar open state preserves both hit targets and puts the panel beneath them.
- 2026-12-06: Began deriving News topic desks from the selected paper's followed, enabled, unmuted Google News topic/search feeds, in both settings and compose. Added red-first tests for no static topic menu, named feed normalization, and preservation of temporarily absent topic choices; 27 focused topic/choice tests pass. Real generation on this revision and two-paper isolation remain unproved. A combined compose test command exceeded 60 seconds and was stopped; no pass is claimed.


- 2026-12-06: Listening mismatch: settings counted only explicit profile-source desk assignments; the editor also files individual items by style claims, including facts.outlet Switched On Pop and podcast kinds. Red-first render test and real browser now show “No sources assigned · Stories may be filed here automatically”; explicit counts say “assigned”. This removes the false implication but does not yet list automatically contributing sources. Focused render/outline tests 12 passed; svelte-check 0 errors, 3 warnings.
- 2026-12-06: j75 toolbar Playwright tests did not run: the configured Playwright Chromium headless-shell executable is missing. Browser manual checks passed; do not claim the automated test passed.


- 2026-12-06: j76 used an isolated Postgres worker database: three API tests passed, including adding and removing a feed on the second paper and preserving a shared source on the other. j77 falsified section GET isolation: a foreign paper returned 200 instead of 404. Added ownership checks before both GET and PUT; j79 passed all three tests including foreign-paper GET and PUT 404. Browser end-to-end isolation remains open.
- 2026-12-06: Automatic source attribution must distinguish editor proposals from material actually printed. The editorial plan carries proposed desk item IDs, while page-plan pages carry the actual `desk` and printed primitives; `edition_items` records printed items. A last-edition view must use the actual page/primitive placement, intersect it with `edition_items`, and remain scoped by user and paper. Shared pages and different frames need explicit treatment. It must not claim to predict every future automatically filed story or confuse past contributors with sources explicitly assigned now. The design still needs a real consumer test, including fit/move cases.


- 2026-12-06: j78 launched system Chrome, but both toolbar tests reached a fake-server 404 before the control: the stand-in API did not implement the newly required `GET /v1/profiles/{id}`. Added a scoped fake profile route; j80 reruns the unchanged toolbar assertions. The earlier missing-binary failure and this fixture failure are not product toolbar assertions.


- 2026-12-06: j80 automated toolbar regression passed in system Chrome: 2/2 at 390 and 1200 px. The fake API now serves known paper IDs and rejects unknown IDs.
- 2026-12-06: Started last-edition contributor display: final frame page marks attribute item IDs by explicit desk group or page desk; sources are intersected with edition_items, scoped to reader and paper, and labeled “Seen in the last edition”, separate from explicit assignment. Unknown shared-page marks are not guessed. A unit falsifier covers shared pages, moved items and multiple frames; settings render/outline 13 passed; actual workspace shows recent contributors without mobile overflow; import-linter 13/13 and svelte-check 0 errors (3 warnings). Real-Postgres API integration j81 is pending; this is not yet a complete list of every possible future source and it is not yet proven for all shared-page forms.


- 2026-12-06: j81 attribution integration failed because its `_composed` helper created a legacy edition. j82 independently confirmed zero curated page plans. Replaced the fixture with a real curated paper and compose; j83 passed both the actual printed-source check and cross-user 404 check against disposable Postgres. Legacy editions have no page-plan attribution and correctly make no claim about recent sources.
- 2026-12-06: A real page showed Archaeology on a Technology page. Prefer an explicit primitive desk group over the page desk; the red-first unit test now covers that mixed-page case. The live workspace now attributes technology and archaeology sources to their own sections, rather than both to Technology.


- 2026-12-06: Final focused backend check: 30 topic, contributor, desk-choice and owned-route tests pass; ruff and Pyrefly pass. Real settings shows source names in their observed sections. Attribution describes the last edition across its frames, not every source that could be filed later; marks without an identifiable desk are not guessed. The original Listening screenshot has not been reproduced against the current latest edition, and browser two-paper isolation is still open.


- 2026-12-06: Source-attribution review at 1440 px exposed machine aliases in the section outline (`news-archaeology`). Use the source’s readable name instead; the browser now shows Archaeology, Google News, and Platformer. When a recent contributor is present, omit the redundant automatic-filing explanation but keep “No sources assigned.” Focused render and attribution tests passed; j84 passed: real Postgres confirms the readable source name is used even when its alias differs.


- 2026-12-06: Added j85, a real-Postgres two-paper test for a named Google News search: the following paper has its generated desk before fetch, the second paper does not, unrequested static World is absent, and real curated compose puts the tagged item in the generated desk. It passed in j85.
- 2026-12-06: Quiet-section work still needs a reliable source-to-desk association. No recent story is not evidence of no followed source; explicit assignments alone miss editor-filed sources. Do not suppress all quiet desks again or treat last-edition contributors as the full source inventory.


- 2026-12-06: j86 used a disposable Postgres and real curated composition to reproduce the reported Listening case: an automatically filed Switched On Pop source appears under Listening in the API’s recent contributors. The two-paper followed-Archaeology composition also passed. The exact screenshot edition remains historical, and this does not make last-edition observations a complete future source inventory.
- 2026-12-06: Accessibility review found that every section’s link was named only “Add source” in a link list. Each now has the accessible name “Add source to <section>”; a red-first render test covers it. The focused settings tests pass 14/14; svelte-check has 0 errors, 3 warnings.


- 2026-12-06: Rechecked the two quick j70 contents failures on the current revision: both pass after the broad quiet-mute change was backed out. The two slow live fixtures remain unverified on this revision.
- 2026-12-06: Outline reorder previously swapped one flat row, allowing News to move below its own topics. A red-first test now requires parent branches to move together and children to move only among siblings; buttons disable at sibling boundaries. Focused settings tests 16/16 and svelte-check 0 errors (3 warnings). In the browser, moving News down moved Anime first and kept all six News topics below News; no save was made.


- 2026-12-06: The actual Add source from News setup previously assigned a Google News source directly to the News parent, overriding its dynamic topic claim. A red-first action test now keeps Google News added from News automatic, while adding from a specific topic still assigns that topic. Focused source-action and settings render tests pass 16/16; svelte-check 0 errors (3 warnings). This action test and j85’s real compose test cover the two halves, but their full browser-to-edition chain is not yet proved.


- 2026-12-06: A saved flat section order placed a newly followed topic after all previously ordered sections, outside News. Red-first tests now require hierarchy-preserving sibling order in both the settings draft and editor; ADR-0138 records the outline rule. The frontend focused tests pass 27/27, backend topic/desk-choice tests pass 18/18, and ruff/Pyrefly/svelte-check pass (three existing Svelte warnings). j87 passed a saved order followed by a new topic through real curated compose, as well as the Listening integration.


- 2026-12-06: Restarted the development worker as j88 so real future editions use the current source and outline code. j89 reached edition 10 but its immediate snapshot ran before reader render and the grep exited 1. A subsequent real-reader snapshot showed Archaeology with 14 items and confirmed the edition opened. Final focused frontend checks after the minor outline punctuation fix pass 27/27, with 0 Svelte errors and 3 existing warnings.


- 2026-12-06: The real edition 10 contains “News … 17 in More” and also “More is quiet today.” The latter comes from editorial `no_new_items` before the layout sends overflow to More (`desk_contents.quiet_sentence`); an existing code comment names this known unresolved foundation. Do not hide the sentence blindly: the contents must represent final overflow while preserving truthful empty-desk and fit behavior, including both frames. Needs a red-first real-reader proof and a foundation-level fix.


- 2026-12-06: j90 passed both cross-user add refusal (404 with no account source created) and selected-paper add/remove in disposable Postgres. Real browser edition 10, generated by the reloaded worker, lists Archaeology with 14 items. The j89 script exited 1 because it captured before the reader finished rendering, not because the edition failed.


- 2026-12-06: Added draft ADR-0141 for the repeated pre-layout/settled-contents mismatch. A fast real-contents falsifier marks the final `more.items` count and expects a measured More row rather than “More is quiet today”; both A4 and phone currently xfail strictly. This is an explicit known failing contract, not a fix or a substitute for a full real-reader fit proof. The existing settle loop recomposes from printed words but does not yet carry the final More presence into the next contents measurement.


- 2026-12-06: j91 passed both existing live-contents cases after 150 seconds, but those tests only require the word “More” to appear and can pass when it appears in the false quiet sentence. The new strict xfails test the opposite claim explicitly; a final-page/fit test is still needed. `book._compose_at` measures contents and sets the body offset before `collect_more` and `more_pages` know the actual overflow; `settle_winner` currently carries printed-word prices, not More’s final presence and page reference. A fix must feed that evidence into a subsequent measured pass and handle changes in contents page count and cycles.


- 2026-12-06: Reviewed the independent scout’s large empty-page band report. Treat the cut-story gap as separate from ADR-0141’s false quiet line. `BandForm.rows` already means the maximum rows tried by `_fitted` for a non-picture grid, but its validated maximum is 3; a second `rows_max` knob would duplicate that existing meaning unless a distinct minimum/preference is proved necessary. The scout’s proposed 9 rows can consume up to 12 offered items, while the shape still states `band_max: 3` as the maximum stories per band; resolve that contract in data and tests rather than ignore it. The chooser currently scores foot-anchored candidates using only fixed foot air, although `page_end` later measures the gap above them; do not assume it compares their real remaining air. Need a retained faithful reproduction, a second desk, style-only knob proof, real final pages in both frames, no duplicate/foreign-desk stories, and reader review. No band fix is claimed.

## Recall
### 2026-12-06T19:54:36+00:00 api: INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
