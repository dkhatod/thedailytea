---
id: TASK-DK0184
title: "Give the paper a curated editorial rhythm"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Develop and validate a coherent editorial direction that makes the paper feel curated and magazine-like without monotonous pages or arbitrary variation. Compare concrete treatments using real paper content, align with the owner, and implement an agreed, appropriately scoped improvement.

## Non-goals

- Do not duplicate TASK-DK0183's page-flow, complete-story selection, or omission policy work; coordinate before editing shared files.
- Do not change default page limits, selection windows, rankings, or archive behavior.
- Do not add random layouts, decorative changes without a reading purpose, or a setting for every design choice.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Curation is hierarchy and rhythm across a sequence, not maximum fill or random page variation. A small vocabulary of treatments on a consistent grid is a hypothesis, not an approved design. The balance between newspaper and magazine is undecided.
- **Questions asked:** The owner wants to compare newspaper and magazine directions, prioritize repetitive pages, and use the local app to inspect the actual paper. They have not yet selected a visual direction; compare real-content alternatives and ask before implementation.
- **Beyond the ask:** Consider editorial hierarchy, typography, visual rhythm and accessible reading across whole editions, including sparse and image-heavy days. Keep meaningful whitespace and avoid implying that an image determines a story's importance.
- **Raw material:** The owner's paper fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9, A5 and neighboring pages; actual article content and images; layout and rendering contracts; existing composition and frontend callers; TASK-DK0183's evolving policy and findings.
- **Method and tools:** Read relevant project instructions and design skills; inspect rendered pages and capture representative before states. Compare concrete treatments grounded in real content and editorial design. Align with the owner before implementation; inspect shared seams, recall rules, and coordinate with TASK-DK0183. Test at the consuming surface and visually review whole page sequences.
- **Independent proof:** Reproducible before/after renders across representative page sequences and sparse, text-heavy and image-heavy cases; automated checks for applicable layout and reading invariants; owner review of proposed visual direction; applicable verification gates.
- **Rewritten ask:** Make the paper feel deliberately edited through hierarchy, readable typography and restrained variation across pages. Compare visual directions with the owner, then implement and validate an agreed improvement without sacrificing reading integrity or overlapping the pagination work.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect the paper and current layout/rendering contracts; capture a baseline and identify design constraints and shared work with TASK-DK0183.
2. Develop and compare a small number of concrete editorial directions using real content; ask the owner to choose or refine one before building.
3. Scope the selected improvement, implement without overlapping active work, and validate whole-paper rhythm, reading integrity, accessibility, and the applicable gate.

## Progress
- Owner requested a separate task for another agent. The newspaper-versus-magazine balance is intentionally open; TASK-DK0183 remains responsible for pagination and complete-story policy.
- Owner confirmed the first comparison should address repetitive pages, explore both visual directions, and use the local app for the actual paper.
- Inspected the owner's actual edition in an isolated signed-in browser. It has one selected story over 11 pages; A2–A6 and A8–A9 are predominantly continuous text. Captured the cover, A5 spread, and image-bearing A7 spread under `/tmp/dailytea-dk0184/`. This makes long-form continuation a key rhythm case, not just a story-card layout problem.
- Owner asked to explore more freely within long stories. Made temporary, visual-only A5/A6 comparisons from the real edition: `/tmp/dailytea-dk0184/newspaper.jpg` and `/tmp/dailytea-dk0184/magazine.jpg`. Both highlight the existing “Mistake No. 3” line; neither is a measured pagination-safe implementation.
- Owner requested substantially different mockups and a visual pull-quote example before choosing. Prepared three two-page studies with real article text in `/tmp/dailytea-dk0184/editorial-studies.html`; they are disposable mockups with clipped or rearranged content, not working pagination. The journal's chapter heading is placeholder copy.
- Owner preferred the bold third study and asked for bolder curated variants, smaller pull quotes, preserved density, and impactful image placement. Applied the blank-page delta approach and prepared three further spread studies in `/tmp/dailytea-dk0184/bolder-studies.html`. They use a real embedded image as a scale sample, not as a claim it deserves promotion; added headings are placeholder copy.
- Owner liked the cinematic feel of direction 2 and the density of direction 3, but felt 3 lost some boldness. Prepared three refinements balancing both in `/tmp/dailytea-dk0184/density-studies.html`; they remain visual-only and may clip or rearrange text.
- Owner liked refinement 1 but wants the exploration to stay open, including odd and creative options. Prepared eight visual riffs in `/tmp/dailytea-dk0184/open-directions.html`, including high-contrast, photo-led, notebook, dossier, and color-wrap treatments. These mostly reuse the same spread structure, use placeholder headings and a real embedded image as a scale example, and are not functional pagination.
- Owner feedback: 3 (visual essay) balances image and density best; 5 is solid but less appealing. 8's color wrap creates curated emphasis, though repetition may become tiresome. 7 is intriguing but not a fit now. 1 has excessive contrast, 4 feels corporate and uniform, and 6's slants distract. Continue exploring rather than treat these as a final design selection.
- Owner clarified the ambition: an edition may be curated around principles that make it distinct from other editions; the paper should feel like a personal interpretation of the articles, with Spotify Wrapped as inspiration for personalization. A dependable signature and rare bolder surprises can coexist, particularly when space allows. Whether edition-to-edition variation will work remains a hypothesis to test visually.
- Owner welcomes grounded editorial elements and asks for simpler alternatives to an LLM. Initial inspection: edition item responses already contain title, source, author, body, image, section, placement, and structured reasons; `WhyHere.svelte` already presents stored reasons. These support factual edition framing and content-led treatments, but do not by themselves establish reliable themes or article significance.
- Owner approved comparing whole-edition sequences and offered `harness-local/` for experiments. Created `harness-local/experiments/editorial-rhythm/edition-sequences.html`: real long-read pages A1/A2/A5, plus labeled fictional multi-story and quiet-day sequences. The prototype can clip or rearrange content and does not implement or validate pagination, editorial inference, or accessibility.
- Owner liked all three sequences but wants bolder long reads and asks that video, audio and other aggregation formats become part of the rhythm. Added a fourth mixed-media sequence with real article excerpts and explicitly fictional media panels. Current design documentation calls for grouped media panels, not media inserted inside a story; placement, return to the article, plugin support and playback remain unproven.
- Owner asked to explore shared edition themes, different section themes, and both; they are open to media both between stories and between pages of a long read. Created `harness-local/experiments/editorial-rhythm/section-themes.html` with three comparative sequences and clearly labeled experimental section-return behavior. It is a visual study, not a claim that interleaving sections is supported or a decision to add advertising.
- Owner preferred study 1: one visual voice across an edition, with the ambition that individual editions become distinctive and memorable enough to revisit. This is a direction, not approval of a particular automatic theme-selection method, implementation, or interleaved reading policy.
- At the owner's request, explored edition identity and design principles in `harness-local/experiments/editorial-rhythm/edition-identities.html`: four three-page treatments of the same fictional edition, including a study explicitly grounded in hierarchy, grouping, alignment and contrast. A five-image reference sheet cites prior experiments; no external or motion references were used. This is a controlled comparison, not proof of theme inference, pagination, media playback or accessibility.
- Owner preferred 2 (visual essay) and 4 (edition signal); 1 felt too structured and SaaS-like. They want art, bold vision, a visual draw, and the feeling that each edition was made for them for that occasion. Preserve a coherent edition identity and reading density while exploring expressive, content-responsive visual moments; do not claim personalization or editorial inference the system cannot support.
- Created `docs/mockups/reader/edition-art-directions.html`: seven experimental two-page directions for final aesthetic feedback, using the same fictional story, illustrative geometric image, and media samples. Browser inspection found seven studies, fourteen pages, and no sheet overflow or media/folio overlap at the tested viewport. This does not validate production pagination, image quality, accessibility, or behavior at other viewports.
- Owner liked all the final directions and considers them examples of the desired composition; they do not want further aesthetic fine-tuning. They clarified that their favorite was 7, the unexpected pairing. Preserve the range as acceptable outcomes, not seven fixed production templates. Translating the visual direction into feasible composition behavior and resolving existing section, pagination, image, and personalization constraints remain open.
- Recorded the owner-aligned principles, mockup context, existing contracts, and unresolved implementation questions in `docs/editorial-direction.md`. Linked it from the page and composer design records. It is a direction document, not an ADR or a change to the implemented contracts.
- Image accounting, ten-story run. Froze the input from `harness-local/experiments/embeddinggemma/real-results.private.json` (source sha256 `42188105…`, frozen scenario sha256 `bbcf3331…`, 10 items, 3 sections, 411 blocks) with a manifest naming the converter hash, git revision and dirty state. New tooling: `freeze.py` (frozen input + manifest), `images.py` (one row per picture: source block → planned page → emitted drawing → reader page, with `plate`/`figure`/`inline`/`suppressed`/`omitted`/`unprinted` and `photograph`/`divider`/`missing`), and `scenarios/camera-three-pages.json` (the camera check: three pages, one distinct picture each, measured as one per page).
- Reproduced: editorial-calm 77 pages, production-solver 24 pages on the frozen corpus — the earlier page counts.
- Four defects found and fixed, each now a test:
  1. `part_runs` emitted an `inline` run for a picture with no text run to draw it inside; the reader painted nothing. Two banners were charged a row each and printed nowhere. Such runs now print as figures.
  2. The production adapter dropped the solver's `part`/`parts`, so every part looked like part 1 and the reader reprinted each cover on continuation pages (19 extra pictures, page counts still adding up).
  3. The production adapter dropped the solver's measured box and drawing plan; the emitter re-measured one placement at 46 rows on a 39-row page (the solver charged 28) and painted past the foot of the sheet. `Segment.display`/`rect` now carry the solver's own plan and the emitter publishes it.
  4. `page_fill` reported an over-full page as negative blank rows; it now lists `over` with the excess and the summary prints it.
- Reconciled after the fixes, by identity and page in the real reader: editorial-calm 73 pictures (7 plates, 29 figures, 37 inline) → 73 matched, 0 moved/missing/extra/broken, 0 page overflows. production-solver 73 pictures (5 plates, 6 figures, 27 inline, 35 omitted with `cut_moved_for_space` recorded) → 38 matched of 38 drawn, 0 moved/missing/extra, 0 overflows.
- Not reproduced: the old A16 picture on the old ten-story run. This is a new baseline with a named input hash, not a reconstruction of that run.
- Checks run on this revision: workbench+backend+harness fast suites (1493 passed, 9 skipped), `svelte-check` 0 errors, scheduler slow module 18 passed. Full `make verify-full` not yet run.
- Ledger hardening after review (two false greens):
  1. `suppressed` is no longer a claim the document can make about itself. A later part that says the cover prints as a plate is `suppressed` only when some part actually drew that plate; otherwise the cover is `unprinted` and the run fails. A cover is one picture drawn once, so the row is `plate` and the note names the parts that do not reprint it. `suppressed` now means exactly one thing: a second copy of a picture the plate already printed.
  2. Matching is by source identity — host, path **and query** — with reader proxy spellings unwrapped. A file-name fallback is allowed only while the name maps to one identity on both sides; otherwise the pair is reported `ambiguous` and matches nothing. Regression: two query-addressed pictures with one path, swapped between pages, now report two `moved` and fail.
- Production control relabelled: `Production solver (diagnostic partial plan)`, because the workbench passes `allow_ceiling_loss=True`. Its 24 pages, 6 short pages, 115 blank rows and 35 ceiling cuts are a study of what the solver loses, not evidence that a default production run would publish those cuts (a default run refuses instead). Stated in the label, the caveat and the decisions.
- Reproducibility narrowed to what is recorded: the freeze manifest now saves `ten-story.worktree.patch` (tracked changes, sha256 `0ffbea25…`) and `ten-story.untracked.tar.gz` (59 files, sha256 `dca973f8…`) beside the frozen scenario, so base rev `b095e65` plus those two files replays this run. Private material stays out of both (`harness-local/` is ignored).
- Re-ran the whole chain on this revision: frozen scenario sha256 `bbcf3331…`; editorial-calm 77 pages, 73 pictures (7 plate, 29 figure, 37 inline) → 73/73 matched; production-solver diagnostic plan 24 pages, 73 pictures (5 plate, 6 figure, 27 inline, 35 recorded cuts) → 38/38 drawn matched. Both: 0 moved, 0 missing, 0 extra, 0 broken, 0 ambiguous, 0 unprinted, 0 contradictions, 0 page overflows.
- Checks on this revision: workbench+backend+harness fast suites 1502 passed / 9 skipped; Pyrefly 0 errors; import-linter 5/5; svelte-check 0 errors. `make verify-full` still not run; gate stays open until the final revision.
- Reproducibility hardened, then proven on a clean tree. The freeze bundle had two real defects: `git status` collapses a new directory to one line, so the manifest listed 63 paths (4 directories) and the archive held 59 files while Git knew 125 — it now reads `git ls-files --others --exclude-standard`; and `stdout.strip()` ate the first status line's index column, recording `akefile` for `Makefile`. A restore test builds a throwaway repo, freezes a dirty tree, adds a worktree at `HEAD`, applies the patch, extracts the bundle and compares every file; a separate check restored the real corpus into `git worktree` and found 147 of 150 files identical (the three were edits after the freeze). The bundle is marked `private: true` in the manifest: an ignored output directory does not prove untracked paths elsewhere hold no owner material. After committing, the manifest describes a **clean** tree at revision `7c5614a` with no patch and no bundle, which is the strongest claim available.
- Production controls split into two honest outcomes on the frozen corpus: `production-default` (the solver's own policy) **refuses** — today's production outcome on this material — and `production-solver` remains the forced-partial **diagnostic** (24 pages, 35 ceiling cuts recorded). Reported together; the forced partial paper is never presented as a publication.
- Artistic comparison on the frozen corpus (same corpus, same reader, same page contract, six candidates). Pictures reconcile by identity and page in every candidate that printed: calm 73/73, wide 73/73, teaser 73/73, dispatch 73/73, diagnostic partial 38/38. Pages captured at full size into `harness-local/review/<tag>/` with `harness-local/review/index.html` as the contact sheet (`harness-local/tmp/shot.mjs` clips `Page.captureScreenshot` to each `[data-page]` box; a full-page shot of 77 sheets exceeds Chrome's limit).
- Measured trade-offs, page model held constant: calm 77 pages / 353 blank rows / 23 short pages / 12-page longest single-story run; wide 59 pages / 281 / 20 / 9; teaser 76 pages / 339 / 22 / 12 with 9 multi-story pages against calm's 3; dispatch 95 pages / 1659 blank rows / 86 short pages and **5 over-full pages** (A8 +16 rows, B28 +4, B33 +2, C55 +2, C64 +1). Dispatch draws its pictures correctly and does not hold its own page model, so it is not shippable as it stands. Content treatments accounted for: teaser prints clipped pointer text while the story prints in full (ADR-0065, proposed); dispatch opens a section on type alone when no plate is usable and does not promote pictures of unknown size, both recorded in its decisions.
- Ledger bug found by the widest candidate: page ordering used `lstrip("ABC")` and crashed on `D79`; it now orders by letter run then number, with a test.
- Checkpoint committed: `57f2e1c` (the ledger, frozen input and controls) and `7c5614a` (stale bundle on a clean freeze). No PR, per the owner.

## Recall
### 2026-11-08T01:23:06+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- No implementation or verification claimed yet.

## Blockers
- none

## Terminal Status
- **Current state:** NOT_STARTED
- **Next action:** An agent may investigate and develop alternatives; align with the owner before implementation and coordinate shared files with TASK-DK0183.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
