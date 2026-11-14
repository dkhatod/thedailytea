# ADR-0072: the composition architecture — decided: build alongside (C)

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted** by the owner, January 2027. Decision: **C — a new composition
  path beside the existing one**, dual-run, with the legacy composer kept for archived
  editions. This supersedes the draft's "undecided" status and cancels the remaining
  option-A test: the owner chose the overhaul over further incremental probing of the old
  page model.
- **Date:** January 2027.
- **Related:** ADR-0071 (the stance proposal), `docs/e2-probe.md`, `docs/baseline-provenance.md`,
  `docs/studies/baseline-a.md`, `docs/studies/frozen-inputs.md`, ADR-0060/0062/0063 (accepted),
  0064–0066, 0068 (proposed).
- **History:** drafted while T3/T3b's workbench-only evidence was still being separated from
  production evidence; accepted once the owner chose the overhaul. Sections 2–5 record the
  evidence as it stood, kept so the decision can be re-read against what was known.

## 1. The question

The paper is correct and undecided. It prints every block once, measures every page and
accounts for every hold — and it produces the same page shape for a long read, a photographic
day, a directory and a two-block notice; it prints 6 of 20 pictures and, until T3b, called
that `clean`; it has no page whose job is to invite; and on the directory day it prints two
consecutive `opening` pages that compete.

How should the composition layer be built so the paper looks designed on an ordinary day?

| option | meaning |
|---|---|
| **A · evolve** | extend the production composer's page decisions and renderer where they block the design |
| **B · replace the core** | keep selection, accounting, publishing; change how pages are planned |
| **C · build alongside** | a new planning model and renderer, dual-run |
| **D · hybrid** | different treatments by material: composed front, navigable reference section, photo essay |

## 2. What the evidence supports today

From `docs/e2-probe.md` (artifact A′ — the **Spread workbench prototype**) and from T3/T3b:

- **the workbench never loses a block, page or picture silently**, but it did report `lossy`
  only after T3b; before that an omission was a paramless code under a `clean` status;
- **the picture ceiling is structural in that vocabulary**: one plate or one strip per story,
  6 of 20 pictures on an image-heavy day, and **10 of 14 omissions have no gesture that could
  print them**;
- **a contents page exists and can carry shape** (lead, page numbers, holds) for ~37 lines —
  so orientation was never a missing page kind;
- **the invitation half is not a date alone.** Adding the date would not make a list of titles
  invite; the sparse day shows the contents sheet is *emptier* (5%) than the story opener it
  displaces (27%);
- **two consecutive opening pages** on the directory day, and a badge that could point at the
  second: the recipe applies the opening treatment per story, not per edition.

## 3. What the evidence does **not** support

- Any claim about the **production** composer's page vocabulary, picture ceiling, or cover
  behaviour. T3/T3b changed `scripts/composition_workbench/`, not `backend/app/composition/`.
- Any claim that a production change is impossible or cheap. The smallest-change test was run
  against the prototype because it was faster; that is a limitation, not a result.
- Any claim about the **reader on a phone**: the phone captures show the workbench surface,
  with horizontal framing the product does not have.

## 4. What the production path already has (checked, not assumed)

- `editions.local_date` and `composer_version` are stored; the reader has `edition.localDate`
  and uses it in existing UI. So "the paper cannot print the date" is a **prototype** fact, not
  a product one. Where the date belongs is still an open design choice.
- `services/compose.py` orchestrates selection, contents reservation, solving, recovery and
  duplication release; `services/selection.py` imports `arrange`, `layout`, `feed`, `pipeline`.
  A "switch at one function" is a **goal**, not a fact.
- Artifact A exists: 24 real-reader pages at 1440 and 390, 6/6 **capture** checks (completeness,
  viewport, dimensions, containment, non-blank, unique). It is a verified capture of the paper,
  not a verified paper.

## 5. The evidence that must exist before this ADR decides

1. **A side-by-side on reconciled material**: the production path and the prototype, both
   labelled (A vs A′), on the same frozen snapshot, with the same first page question asked of
   each.
2. **One bounded production test of the least invasive change** against the first-page problem:
   e.g. reserve page 1 for contents/lead composition in the production composer, or enable an
   existing look that already draws a cover, and capture it through the real reader at both
   widths. If that reaches the experience, option A has its evidence and this ADR should choose
   it and cancel the foundation tasks.
3. **Three days, not one cover**: a sparse day, a long-read day, and an image-heavy day.
4. **Explicit outcomes per option**: what each path can express, what extending it costs
   (complexity, contract pressure, reader change), and what remains unknown.
5. **The picture ceiling in production terms**: is 6 of 20 a property of the production page
   model too, or only of the prototype's vocabulary?

## 5b. Production evidence that now exists (T3p)

The production probe (`docs/studies/production-probe.md`) answered §5.2, and three of its
findings change this draft:

1. **Production already prints the date.** `MONDAY, NOVEMBER 9, 2026` is drawn by the
   reader's nameplate, before and after any change. "The paper cannot print the date" was a
   property of the Spread workbench only. The invitation problem is therefore *not* an input
   problem in production.
2. **A contents block is legal and prints nothing.** Adding `{"key": "contents", "look":
   "contents", "from": ["latest"]}` to the front section passes `validate_layout`, reserves its
   rows, and yields **0 pointer rows**, because the pointer may only name a section printed
   *after* it (`from: ["front", "latest"]` is refused as `bad_value`), and in that solve the
   later section printed nothing. Page 1 grew from 92.3% to 100% full and gained no invitation.
   Verdict: **A-partial** — the settings-only change moves the page, not the experience.
3. **Two compatibility walls, both real and both small.** A stored schema-3 layout carries
   `feed.types`, which the current save validator refuses (`unknown_key`) although the composer
   ignores it; and `load_seen` reads the whole seen table with no clock filter, so a past day
   is behind its own seen set and cannot be re-composed without artifact B's candidate pool.

What this does **not** establish: that production cannot invite. It establishes that the
*pointer* cannot name the lead as the design is currently shaped, which is a narrower and
more fixable claim than "no cover kind".

## 5c. Status of the production evidence after review (do not over-read §5b)

The probe's review found four over-claims, now corrected in
`docs/studies/production-probe.md`:

- **the changed page was never rendered.** The captures are an *existing* edition; the
  before/after table compares two `ComposeService.plan(..., fullest=True)` previews. It proves
  what the planner does, not what a reader would see;
- **`fullest=True` is diagnostic.** It treats the subject section specially, leaves other
  sections at normal eligibility, and permits ceiling loss; a normal compose never passes it.
  Zero pointer rows therefore says what happened *in that diagnostic*, not that a later-section
  pointer is generally useless;
- **"fill" was reach, not coverage.** `bottom_row / rows_per_page` is the lowest occupied row.
  It is a lower bound, not a measure of empty columns or gaps;
- **"the lead prints in full" was a placement count.** Completeness needs the lead's frozen
  source ranges compared against printed ranges on every continuation page; that was not run.

What survives as established: production prints the edition's date; a contents block is legal,
reserves rows and can print zero rows when its only permitted target has nothing; stored
schema-3 layouts carry `feed.types` that the save validator refuses although the composer
ignores it; and a past day cannot be replayed because the seen set has no as-of clock and the
bundle has no candidate pool (a replay gap, not a composition defect).

## 5d. The experiment T5 must be, reframed

T5 is **not** "change the pointer so page 1 prints a row". It is a controlled comparison with
a rule fixed before the run:

1. **Resolve the target semantics first.** ADR-0045's prose allows targets *at or after* the
   block's own section; the validator only accepts later sections. Settle which is intended,
   then test.
2. **A control where the later section has eligible stories.** The zero-row result came from a
   target with nothing to print; without a populated control the pointer's usefulness is
   untested.
3. **Matched renders, in the real reader.** Same eligible material, one variable, both widths,
   before and after, labelled A.
4. **Two shapes of edition**: a one-story day where no index is required, and a multi-story day
   where orientation might earn space.
5. **Pointer semantics tests** before adopting: target already visible on the same page; a
   later story in the same section; omitted or cut target; ordering, duplicates, page letters,
   continuation; reservation and refresh stability.
6. **A successful pointer is evidence about one capability** — not proof that production can
   deliver the experience; a failed pointer is not proof that it cannot.

## 6. The decision, and what it does not decide

**Decided (owner, January 2027):** pursue a *new composition experience*; stop investing in the
legacy composer; do not resume incremental experiments on it. That is the overhaul.

**Still to validate — nothing below is settled by the decision above:** the exact composition
model, the renderer boundary, the page vocabulary, the editorial-intent mechanism, the stance
abstraction, and the migration path. They are proposals until an end-to-end slice renders a
real edition and survives review. An agent may challenge any of them with evidence, and should.

## 6a. The proposed architecture (a proposal, not a template)

**Option C, as proposed.** A new composition path beside the existing composer:

- **What it is:** a stance engine — stance data, a ten-step typographic scale, named page
  archetypes, the banker, a sequence pass — producing a versioned page plan that the reader
  draws with a new renderer for those page shapes.
- **What it is not:** a change to the reader's views, to selection, to storage of the
  existing editions, or to the archive's rendering of papers already printed.
- **Why C and not B:** the reader must draw the new page shapes (bands, fields, quotes,
  statistics, the turn), so the rendering path changes as well as the planning. That is C by
  definition.
- **Why not A:** the owner's call after the probes. A was tested and reached its ceiling:
  a contents block cannot fit on page 1, the free row can only carry a lead extent, and the
  page shape itself never changes.

**The legacy composer stays, and only for what it already printed.** No porting of its
vocabulary, no shared intermediate representation, no "make the old solver understand
stances". An archived edition renders through the renderer version it was published with.

**What is deliberately not inherited from the old design:** the 12-column placement grid as
the composition unit, the walk/arrange/solve pipeline, the block styles (`lead/story/brief/
rail/panel`) as the page vocabulary, and the "fill every cell" instinct. The studies in
`docs/studies/` are the design target; the old composer is the fallback for old papers.

**First milestones, in order:**

1. **F1 · typography + stances as data** — the ten-step scale, the baseline grid, stance
   files for Broadside and Field Notes, a loader that validates and refuses.
2. **F2 · page archetypes + blocks** — the seven archetypes with required furniture and
   refusals; the block model with pins, conflicts and the leftover rule.
3. **F3 · the banker + fit** — editorial justification first, fit last; no page trades type
   size for legibility.
4. **F4 · sequence + critic terms** — bounded search over the archetypes; `widow`,
   `level-columns`, `float-drift`, `statless`, `banal`.
5. **F5 · the renderer for the stance pages** — what the reader draws for a stance plan.
6. **F6 · shadow gate** — one frozen input, two strategies, hard invariants vs editorial
   differences; a failed run never touches the published edition.

Each milestone ships behind a flag, is proved on the four frozen snapshots
(`docs/studies/frozen-inputs.md`), and is reviewed with the owner's five questions
(`harness-local/agent-workflow/handoffs/visual-review.md`, personal workflow, not tracked) before the next one starts.

## 6b. Superseded: the provisional reading

If the production test in §5.2 reaches a page that invites, **A** wins and the stance engine
stays a design reference. If it cannot, and the ceiling in §5.5 is also structural in
production, **B** is the smallest option that changes the page model without rebuilding the
product. **C** is justified only if the rendering path must change as well as the planning.
**D** is a content-architecture answer (front, reference section, photo essay) and can sit on
top of whichever of A–C wins.

## 7. What would make this ADR wrong

- If the production test succeeds, most of the design work here becomes a reference library.
- If production already has a cover kind that is switched off, the "no cover" claim was about
  the prototype only.
- If the reader cannot render the prototype's page vocabulary at phone width without new
  chrome, then C is the only option that reaches the experience — the opposite conclusion.

## 8. Consequences of leaving this open

Nothing in production changes. T3/T3b stay in the workbench, which is where they belong. The
owner's visual questions keep their weight: a page that orients but does not invite is not
solved by a badge, a date or a filled rectangle.
