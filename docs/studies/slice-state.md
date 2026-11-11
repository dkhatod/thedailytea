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
| **a named divider is deleted wherever it appears; a shape alone must repeat**; a repeat without evidence prints and counts on the printed side | `separator.divider` records each deleted occurrence (identity, block, rendered height, rendered ratio, and the signal that fired: `name`, `alt`, `role` or `shape-repeat` with the block that printed first); `picture.repeat-kept` records each preserved repeat; counterexamples in `test_composition_dividers.py` — a wide screenshot that appears once prints |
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
| **no page variety** | every page is one column of body text with optional picture. `image-heavy` A4 p7 used to stack a divider strip (172.1px) above a graphic (219.2px) and read as "two assets happened here"; the strip is now deleted (Q24), so the page carries the graphic alone. The variety itself is still unsolved |
| **spacing is assembled, not composed** | the figure on `long-read` phone p2 is flush against the next paragraph (0px) and only 13.3px from the one above |
| **the phone front is text-only** | the photograph needs 24.0px more than the page has at its floor; the trade is honest but it is not the curated outcome |
| **identity is still repeated once** | the phone transition prints the section title as a page heading and again after `Following`; A4 collapses the pair, the phone does not |
| **typography is scaffolding** | one family, placeholder paper name, no designed scale for pull quotes, captions or furniture |
| **a legal split can be two lines** | on `image-heavy` phone, p7 *ends* with a two-line part of a paragraph that begins there. Legal; whether a two-line part reads is undecided |

Not claimed and not measured anywhere yet: production reader, directory day, accessibility,
performance, resilience.

## 4. Two open items that qualify "closed"

Neither is a regression in this revision; both block calling the fidelity claim closed.

1. **A repeated image is not necessarily a separator, and a single image can be one.** Identity is
   not evidence of intent: a chart discussed twice in one article would be excluded and removed from
   source-picture accounting. A caption or credit would be positive evidence that an occurrence
   matters — but **absence of one is not evidence that it is decorative**, and the frozen image
   blocks carry `kind`, `url` and sometimes `alt`, with **no populated caption or credit field**, so
   absence cannot be used as proof on these inputs. The owner has since decided the other half too,
   in two steps: Q24, that a divider is deleted wherever it appears, including the first time; and
   Q25, that only a **name** decides alone while a **shape** must repeat.

   Adopted policy (owner, after review, Q25): **a name decides, and a shape needs a repeat.** If the
   block's `alt`, its `role`, or the asset's identity path contains `linebreak`, `divider`,
   `separator`, `rule` or `ornament`, that block is a divider and is deleted wherever it appears,
   first occurrence included, with `evidence` = `alt`, `role` or `name`; the five real dividers in
   this corpus are named (`…/2024/05/floating_linebreak_600px-1.png`), so they go. A block that is
   only *shaped* like one — rendered ratio ≥ 3.5:1 **and** rendered height ≤ 180px, the height the
   page draws (`column_w * h / w`), never the source height — is deleted only when the same identity
   already **printed** in this item, recorded `shape-repeat` with `first_printed_at_block`, because a
   wide short block is equally a rule and a wide screenshot. A repeat with no evidence at all still
   prints as `picture.repeat-kept`, since identity is not intent and absence of a caption proves
   nothing. A deleted divider sits on **neither** side of `printed + excluded = source`, its space
   collapses with no mark, and the scope is one item.

   **Measured** (fixed-point measured round, 2026-11-11, four snapshots): six dividers deleted by
   **name** — `long-read` blocks 24 and 52, `image-heavy` blocks 27, 31 and 55, all
   `floating_linebreak_600px-1.png` at 172.1px and 3.82:1 at the A4 column (93.7px at the phone) —
   plus `synthetic` block 21 by `alt`, and `sparse` none; **no `shape-repeat` fired anywhere**, so
   that path is proved by tests only. Six of the previous round's twelve deletions come back: the
   four wide screenshots (`long-read` 55 and 57 at 158.3px/4.16:1 and 160.7px/4.09:1, `image-heavy`
   57 and 59 at 141.5px/4.65:1 and 160.7px/4.09:1) and two wide mocks (`long-read` 63,
   `image-heavy` 64, 59.8px at 10.99:1). Page counts, against `57c4da0`: `long-read` A4 10 → 11,
   phone 16 → 16; `image-heavy` A4 14 → 14, phone 23 → 24; `sparse` 1 and `synthetic` 5 unchanged.
   Accounting balances on all eight records, `repeats_kept` is empty everywhere, and no page is over
   its box at either shape. Thin pages: `long-read` A4's closing page moved one page later and got
   fuller (126.0px/0.157 → 185.8px/0.231); `image-heavy` A4 lost its thin closing page (109.0px);
   `image-heavy` phone **gained** one (blocks 62–64, 161.2px, share 0.272) because the returned mock
   at block 64 no longer fits on the page before it. Every returned picture prints with
   `pagination.picture-below-floor`, which is the record the paper already had for a short picture.
   The A4 DOM of `long-read` and `image-heavy` is bound to the plan; their phone DOM alternates
   between two plans under measure → place → re-measure — the same at `c02cd45`, so it is a
   pre-existing instability of the round, not of this rule, and their phone numbers are plan-level.

   Counterexamples the tests must carry: a named divider that appears once, the same twice (both by
   `name`, never `shape-repeat`), a 4.17:1 screenshot once (prints, noted below the floor), the same
   screenshot twice (the second is `shape-repeat`), a 3:1 graphic at 219.2px once and repeated (both
   print), a repeat with no shape and no name (prints, `picture.repeat-kept`), the `image-heavy`
   pair, a repeated chart with no caption, and two distinct URLs whose encoded paths previously
   collided. `backend/tests/test_composition_dividers.py` carries all of them.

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

**Composed through the paper's own structure.** The material file already carries
`sections → blocks → items`; the engine currently reads `items` and ignores the rest. The edition is
composed **through that structure**: section order, block order within a section, and each block's item
list are honoured, and a block's `max` cap is respected. An edition that ignores the settings proves
nothing about the product — it would be a paper about a paper.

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
