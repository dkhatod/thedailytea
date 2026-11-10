# Stock-taking: where the slice is

Written 2026-11-10 at `c0fd388`, after the adjacency, separator, split-unit and plate-device passes.
Evidence: eight bound records (`current`, 0 over-box), eight captures under
`harness-local/slice/shots/s1i-*`, `docs/studies/slice-pagination-numbers.md`, and the tests named
below. Surface hash and revision are in `harness-local/slice/out/manifest.json`.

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
| a repeated picture inside one article is the publisher's separator, not content | `separator.repeat`; 4 blocks saved; the space collapses; accounting excludes separators from **both** sides so removal is not "a picture went missing" |
| there is one picture path, and one author for "which row prints" | the plate device is deleted; the row that draws carries the flag |

**Counts:** 1612 backend+harness tests, 360 workbench, svelte-check 0/0; 23 paragraph
continuations and 29 whole moves with reasons; 44 drawn halves reconcile across the 8 DOMs.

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
| **a legal split can be two lines** | `image-heavy` phone p7 starts a page with a two-line part. Legal; whether it reads is undecided |

Not claimed and not measured anywhere yet: production reader, directory day, accessibility,
performance, resilience.

## 4. Two open items that qualify "closed"

Neither is a regression in this revision; both block calling the fidelity claim closed.

1. **A repeated image is not necessarily a separator.** The rule is identity + already-printed. A
   *chart* repeated inside one article (the same figure discussed twice) is excluded and removed from
   source-picture accounting by that rule. Proposed minimal counterexample, to be tested before the
   rule is called done: **a repeated picture that carries a caption or a credit is content and prints;
   a bare repeated asset is a separator.** A caption is the publisher's own claim that the image is
   content, so it is evidence rather than a shape heuristic. Owner decision required.
2. **`%23` identity collision.** `terms.asset_identity` splits before percent-decoding, so
   `…/a%23b/one.png` and `…/a%23b/two.png` both reduce to `cdn.example/a`. Combined with rule 1, a real
   picture can be excluded as a repeat of another. No frozen material hits it; the tracked fixture does.
   Fix is small and already on the list (#30).

Also carried: **the plate flag is a drawing-path flag, not a lead-image decision** — see §3.

## 5. The smallest complete-edition experiment

The next thing worth building is not another slice of one story. It is the smallest object that can
be judged *as an edition*, so the north star becomes measurable.

**Input.** One real snapshot (`long-read`) as the day's material, with its three to four items.
Nothing new frozen; no new corpus.

**Output.** A complete small edition, both formats:

- A4: **8 pages** — lead (front + 2), second story (2), third story (2), one closing page carrying
  the held list;
- phone: **12 pages**, same order, reflowed;
- one **contrasting page treatment** placed deliberately (a full-width photograph page for the second
  story), so the edition has at least two page types and the choice is explainable;
- one **invitation** on p2: a short second item's opening paragraph, so a reader has a reason to turn.

**Editorial decisions that must be stated, not just made** — this is the part that connects to the
north star:

1. why the lead leads, as `{kind, code, params}` (we already emit `lead.most-paragraphs`);
2. why the second story is second, and why it gets the photographic treatment;
3. what the edition deliberately leaves out, and why (the held list must name a reason).

**Acceptance — four questions a reviewer can answer from captures:**

1. Can a reader say *what leads and why*?
2. Can a reader say *what to read second*, without a caption telling them?
3. Do the two page treatments differ for a reason that survives being stated aloud?
4. Do the four proved invariants still hold on the edition (fit, order, identity, cue)?

**Comparison against `directions-scale.html`**, on three axes only, each stated as a sentence and a
number where possible: hierarchy (how many items declare a level), pace (how many distinct page
treatments over 8 pages), material (photographs at what share of page height). Not "does it look
nicer".

**Deliberately out of scope.** No seven archetypes, no banker, no sequence engine, no multi-day
curation, no new vocabulary beyond the two decisions above. If the experiment needs a new archetype to
work, that is a finding, not a licence.

**Why this is the smallest useful step.** It forces the three things the slice cannot test alone —
choice of lead, order, and page variety — while keeping every fidelity guarantee we have already paid
for. Eight pages is small enough to review in one sitting and large enough that "curation" means
something.

## 6. What this document does not claim

- nothing here is a verdict on the look; the captures are an intermediate surface;
- the eight records are bound to one revision, and `harness-local/` is git-ignored, so the numbers are
  historical rather than reproducible from a clone;
- the edition experiment is a proposal, not a decision.
