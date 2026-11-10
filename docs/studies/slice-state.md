# Stock-taking: where the slice is

Written 2026-11-10 at `c0fd388`, revised after review. Evidence: eight bound records (`current`,
0 over-box) and **ten captures** — three A4 and two phone pages each for `long-read` and `image-heavy`,
under `harness-local/slice/shots/s1i-*` — plus `docs/studies/slice-pagination-numbers.md` and the tests
named below. Surface hash and revision are in `harness-local/slice/out/manifest.json`.

Two claims in the first version were wrong and are corrected here: the separator claim in §1, and the
causal direction of the `%23` collision in §4.

Scope note for grading: `docs/review-scope.md`.

## 1. What is proved

Each line is a claim with a falsifier that fails without the code.

| claim | evidence |
|---|---|
| the plan, the DOM and the capture are bound; a stale one is refused, not reused | manifest refuses on plan/surface/page-count/sha mismatch. Proven the hard way: after the agent's rebuild, all 8 records went `not current` and **no gate page was written** until a measured round ran |
| source order holds across a page break, and a move is recorded with a direction that may only be later | `test_composition_source_order.py`; 0 inversions on all 8 plans; 8 deferrals, all later |
| a page is named for its first **substantive** block; a divider is not a story | `ledger.identity`; long-read A4 p6 heads the story whose tail it carries, p7 opens the next under its own name |
| a continued paragraph is never interrupted | `ledger.drawn.continued-interrupted` refuses it; the failing case is fixed (a deferred photograph used to print between the halves) |
| a split is a slice of the source, and its offset states its unit | UTF-16 on the wire, converted once in `ledger.cut_in_characters`; 11 tests including emoji before/after/on the cut, a cut inside a surrogate pair refused by name, NBSP→space still refused |
| a cue names a page that continues the same story, and the folio prints the label the cue quotes | `A2 / 11`, `S2 / 16`; destination resolved from the continuing block; p6 prints both cues |
| no page is taller than its box | 8 records, all pages 1122.5 (A4) / 844.0 (phone), 0 over-box |
| **a repeat prints** unless that occurrence carries divider evidence, and a kept repeat counts on the printed side | `picture.repeat-kept` records each kept occurrence (block, identity, first printed); `separator.repeat` suppresses only on a divider `alt`/`role` or a stated thin wide strip; counterexamples in `test_composition_dividers.py` |
| there is one picture path, and one author for "which row prints" | the plate device is deleted; the row that draws carries the flag |

**Counts:** 1617 backend+harness tests, 360 workbench, svelte-check 0/0; **22** `paragraph.continued`
findings in the eight current contracts (44 drawn halves — the earlier "23" was a report figure, not a
counted one); 29 whole moves with reasons.

## 2. What is visually promising

Honest reading of the eight captures, no measured claim attached.

- **The A4 opening composes.** Headline, deck, byline, a photograph at a real size, the disclosure as
  a small credit, then the drop cap on a substantive paragraph. It reads as a page, not a stub.
- **The phone front now starts.** Two-row head with the whole title, then the lead paragraph in full.
  It reads as a text document — see §3 — but a reader gets a start.
- **The transition reads as a sequence.** A4 p6 ends the first story with its divider in source order
  and opens the second under its own opener; p7 carries the new story's own running head. This was the
  falsifier four reviewers used, and it now passes.
- **Cues are quiet.** The in-cue at the head and the out-cue at the foot are legible without competing
  with the text; the folio signature matches the cue's claim.
- **The deferred photograph lands correctly.** Phone p2 prints the paragraph tail, then the
  photograph, then the next paragraph — the sentence is no longer crossed by an image.

## 3. What is far from the north star

`directions-scale.html` is a curated object: many items, deliberate hierarchy, varied page
treatments, photography used as argument. What we have is **one story printed twice**, and the gap is
not polish.

| gap | evidence from this revision |
|---|---|
| **no edition** | one story per snapshot; the rest are held on a "rest of the paper" list. Nothing here chooses what follows what |
| **no lead-image decision** | the plate flag marks the **first picture row that prints**. On `long-read` that is the photograph; on an article whose first asset is a divider strip, the flag would mark the strip. *Drawing path* is fixed; *choosing an appropriate lead image* is unsolved |
| **no page variety** | every page is one column of body text with optional picture. Two adjacent pictures (`image-heavy` A4 p7: divider strip 172.1px, graphic 219.2px) read as "two assets happened here" |
| **spacing is assembled, not composed** | the figure on `long-read` phone p2 is flush against the next paragraph (0px) and only 13.3px from the one above |
| **the phone front is text-only** | the photograph needs 24.0px more than the page has at its floor; the trade is honest but it is not the curated outcome |
| **identity is still repeated once** | the phone transition prints the section title as a page heading and again after `Following`; A4 collapses the pair, the phone does not |
| **typography is scaffolding** | one family, placeholder paper name, no designed scale for pull quotes, captions or furniture |
| **a legal split can be two lines** | on `image-heavy` phone, p7 *ends* with a two-line part of a paragraph that begins there. Legal; whether a two-line part reads is undecided |

Not claimed and not measured anywhere yet: production reader, directory day, accessibility,
performance, resilience.

## 4. Two open items that qualify "closed"

Neither is a regression in this revision; both block calling the fidelity claim closed.

1. **A repeated image is not necessarily a separator.** The rule is identity + already-printed, and
   identity is not evidence of intent: a chart discussed twice in one article would be excluded and
   removed from source-picture accounting. A caption or credit would be positive evidence that an
   occurrence matters — but **absence of one is not evidence that it is decorative**, and the frozen
   image blocks carry `kind`, `url` and sometimes `alt`, with **no populated caption or credit field**,
   so absence cannot be used as proof on these inputs.

   Adopted policy (owner, after review):

   - **preserve a repeated occurrence by default** when its role is uncertain;
   - **suppress only on positive evidence** for that particular classification, recording the original
     occurrence and a structured reason;
   - keep confirmed decorative-divider handling **narrow and testable** (an explicit divider signal, or
     a thin wide strip that repeats) rather than a general claim about bare repeats;

   **Calibrated, not guessed.** The window is measured *as the reader meets it*: a divider is
   suppressed when its rendered aspect ratio is ≥ 3.5:1 **and** its rendered height ≤ 180px. In this
   corpus every publisher divider renders 172.1px tall at 657.6 wide (3.82:1), and the nearest picture
   that must keep printing — `image-heavy` block 28 — renders 219.2px (3.0:1). A 1.5:1 photograph is
   nowhere near the window. Result on the eight records: **every repeat that qualifies is suppressed,
   `repeats_kept` is empty on all four snapshots**, and a divider's *first* occurrence still prints,
   because first-print is the owner's rule. The stack on `image-heavy` A4 p7 therefore remains: block 27
   is the first print of that asset, not a repeat.
   - fix the `%23` collision **before** using identity as evidence at all.

   Counterexamples the tests must carry: a repeated chart with no caption, the known decorative
   divider, and two distinct URLs whose encoded paths previously collided.

   **Implemented.** A repeat now prints and is recorded as `picture.repeat-kept` (block, identity,
   first printed at block); the record rides the contract, the plan and the build report with a
   count per shape, and it does not block. Measured with `scripts/slice/build.py --check --measured`
   on the four snapshots that have bound artifacts: kept repeats `long-read` 1 (block 52, first
   printed at 24), `image-heavy` 2 (blocks 31 and 55), `synthetic` 0, `sparse` 0, the same at both
   shapes; 0 over-box and no blocking finding, so the gate stayed green. No page count and no page
   role moved; break *reasons* moved on `long-read` a4 p8 and `image-heavy` a4 p8 and p14, phone
   p14, p15, p20, p21 and p22, which is the height the kept occurrences now take.

   **What that measurement says about the shape bound.** Every divider this corpus actually carries
   is one 600×157 asset (3.8:1), so it satisfies neither half of the shape test
   (`height ≤ 100`, `width/height ≥ 4`) and it prints. The policy is not wrong about intent; the
   bound is narrow: a real publisher's rule is wider than 3:1 but fatter than 100px. Widening it is
   a decision for evidence, not a tweak to make the corpus pass again.

2. **`%23` identity collision.** `terms.asset_identity` **percent-decodes first, then splits** at `?`
   and `#` — so `…/a%23b/one.png` decodes to `…/a#b/one.png` and is truncated at the decoded `#`, giving
   `cdn.example/a` for *both* `one.png` and `two.png`. Two distinct pictures, one identity, and under the
   repeat rule one can be excluded as a repeat of the other. The fix is the reverse order: split on the
   raw string first, decode the path after. No frozen material hits it; the tracked fixture does.

Also carried: **the plate flag is a drawing-path flag, not a lead-image decision** — see §3.

## 5. The smallest complete-edition experiment

The next thing worth building is not another slice of one story. It is the smallest object that can
be judged *as an edition*, so the north star becomes measurable.

**Input.** One real snapshot (`long-read`) as the day's material, with its three to four items.
Nothing new frozen; no new corpus.

**Output.** A complete small edition, both formats. The page counts are **review budgets, not success
conditions**: 8 A4 pages and 12 phone pages, with the lead holding the front plus roughly two pages.
If this material needs a different number, the report says why. **No silent cutting of content, no type
shrink, no forced photographic page** to hit a count.

- one **candidate** contrasting page treatment — a full-width photographic page for the second story.
  It is a candidate, not a manufactured outcome: it must pass two questions, *is there an image that is
  content and worth that space*, and *does it help this story more than the simpler reading page does*.
  If not, the edition **withholds it with a reason**, and that refusal is a result.
- one **invitation** on p2, defined honestly as one of two things, never both:
  (a) the **real beginning** of the second story, which continues later, or
  (b) a **labelled teaser** that names a destination the reader can actually reach.
  The ledger and the reader must agree which it is.

**Editorial decisions that must be stated, not just made** — this is the part that connects to the
north star:

1. why the lead leads, as `{kind, code, params}` (we already emit `lead.most-paragraphs`);
2. why the second story is second, and why it gets the photographic treatment;
3. what the edition deliberately leaves out, and why (the held list must name a reason).

**Acceptance — fidelity first, five checks, then editorial judgement as a separate verdict:**

1. every selected story and **every picture occurrence** printed or explicitly accounted for;
2. exact continuation reconstruction and no interrupted paragraph;
3. truthful identity, cues, teaser destinations and held reasons;
4. fit and readable type at both widths;
5. a **rendered review of the whole edition sequence**, not a few selected pages.

Then, separately and as opinion: can a reader see the lead, sense a change of pace, understand why the
photograph is there, and find the next story? **Numbers describe; they do not judge.** Three
different-looking pages can still have no editorial reason to differ.

**Comparison against `directions-scale.html`**, on three axes only, each stated as a sentence and a
number where possible: hierarchy (how many items declare a level), pace (how many distinct page
treatments over 8 pages), material (photographs at what share of page height). Not "does it look
nicer".

**Deliberately out of scope.** No seven archetypes, no banker, no sequence engine, no multi-day
curation, and **no committed vocabulary without evidence**: if one simple page treatment is needed to make
the experiment visible, build the smallest reversible version and let the edition decide whether it
deserves to become reusable. If the experiment needs an archetype to work, that is a finding, not a
licence.

**One day is not robustness.** After the first edition, try a **photographic day** and a **thin day**
against the same rules before promoting any of its decisions into engine architecture.

**Why this is the smallest useful step.** It forces the three things the slice cannot test alone —
choice of lead, order, and page variety — while keeping every fidelity guarantee we have already paid
for. Eight pages is small enough to review in one sitting and large enough that "curation" means
something.

## 6. What this document does not claim

- nothing here is a verdict on the look; the captures are an intermediate surface;
- the eight records are bound to one revision, and `harness-local/` is git-ignored, so the numbers are
  historical rather than reproducible from a clone;
- the edition experiment is a proposal, not a decision.
