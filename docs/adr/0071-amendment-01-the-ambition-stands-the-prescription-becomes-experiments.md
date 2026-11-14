# ADR-0071 · Amendment 01: the ambition stands; the prescription becomes experiments

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11) — this amendment revises ADR-0071, it does not replace it. ADR-0071 is
  accepted **as amended**; where the two disagree, this document wins.
- **Date:** 11 November 2026.
- **Deciders:** Dhruv Khatod.
- **Related:** `docs/paper-north-star.md` (the separation this amendment adopts), ADR-0072 (build alongside),
  ADR-0076 amendment 01 (*a choice is not an outcome*), ADR-0078 (capability is derived), ADR-0079 (a label locates),
  ADR-0081 (a voice is a face and an alignment), ADR-0084 (a page states its head once).

## Why this amendment exists

ADR-0071 identifies the right problem — *a paper can be mechanically correct and still feel like nobody edited it* — and one
of its ideas is load-bearing: **the edition is one object with one voice**. But read as a specification, too much of it is a
recipe: fixed gesture budgets, required page roles, exact type sizes, and a spacing banker that fills leftover space with
devices. Followed literally it replaces *"every page is two columns and a rule"* with *"every page follows a more elaborate
editorial recipe"*, which is the same failure one level up.

The goal is not an engine that can decorate a newspaper. It is an engine that can **notice what is worth emphasising, compose
around it, and know when to leave it alone.** `docs/paper-north-star.md` already says this better than ADR-0071 does — it calls
the six beats *lenses, not quotas*, and states that satisfying every rule can still miss the experience.

## What stays, unchanged

1. **One edition-wide voice.** The paper is one object, not a set of independently styled cards. A quiet continuation, a dense
   page of briefs and a bold opening all belong to the same edition. **One voice is not one grid.**
2. **Every page must have a job.** The composer must be able to say *what this page is for* — inviting, orienting, reading,
   resting, closing. A page that serves none of those across a whole edition is worth questioning.
3. **Material honesty.** Nothing invented to fill space: no caption, quote, statistic or editorial explanation that the source
   does not carry. What the material can support decides which treatments are possible.
4. **Frozen decisions.** A selected treatment and its reasons travel with the edition, so an archive does not silently become a
   different paper when today's stance changes.
5. **Correctness and editorial judgement are separate witnesses.** Mechanical checks establish facts; a human judges whether
   the edition invites, varies, and is intentional. A red overflow is a hard failure. A flat page needs context.

## What changes — five revisions

### 1 · Roles are descriptions, not slots

A role **explains** a page; it never forces one to exist. A one-page edition may invite, orient and conclude on one sheet. A
long read may need several reading pages and no turn at all. The turn rule already in force says it plainly: *a turn changes the
experience relative to its neighbours; calling a page a turn does not make it one* (ADR-0084 §3).

### 2 · Device quotas and negative labels move to experiments

The gesture budget (2 up to six pages, 3 up to sixteen, 4 after that, never adjacent) is a **plausible experiment, not a law**.
A sparse edition may deserve zero gestures; a picture-led edition may earn two striking neighbours as a deliberate sequence; a
long read may earn one interruption or none.

The proposed critic labels — `statless`, `banal`, `level-columns` — identify pages to **inspect**. They cannot, alone, identify
bad pages. A beautifully set unadorned page is not banal for lacking a device; balanced columns are not a wall; a number is not
worth displaying because it exists.

**The replacement rule, which is testable:** *a gesture must have a job and a reason, and repetition across an edition deserves
review.* The engine must be able to choose quietness deliberately, not merely fail to spend a budget.

### 3 · The banker serves the reading, not the empty rectangle

A banker that reaches for a pull quote, statistic or note whenever a page has a hole makes the layout look full and the paper
worse: it rewards finding something that **consumes** space rather than the best way to present the material. The order the
composer must consider is fixed, and it is an order, not a menu:

1. **Can the current material be laid out better** without harming reading?
2. **Can a valid opening of the next story fit** — if the section and ordering rules permit it? *(This is the page-10 case: a
   story ends at 30% and the next starts a page later. The answer was not a device.)*
3. **Is there a material-grounded treatment that genuinely improves this page?**
4. **Or is the short page a legitimate consequence** — and can the paper state why?

A pull quote is there because it is a good editorial second glance, not because its height balances a column. When it repeats
source text deliberately, the ledger must recognise that as an **explicit device**, never as a lost or duplicated paragraph.

### 4 · Craft numbers become tested ranges, stated per surface

The craft layer is right to take typography seriously; its exact values are not architecture. The north star already says 104px
and 52–62 characters are **one study's measurements**. A phone, a desktop page, zoomed text, a reader's own text setting and a
different script do not share one comfortable geometry.

**Requirements** (protect these): a real reading floor, support for the reader's text settings, comfortable measure and leading
at the rendered size, no clipping or obscured content, a crop justified by the material, and browser evidence for the surface
actually shipped.

**Design** (test these): exact scales, proportions, and crop choices — held in a stance or an experiment, where they can change
after visual review.

### 5 · Capability is not suitability

ADR-0078 says a look may carry an item when the item has the fields the look needs. That is **capability**. It is not
**suitability**: a video description may contain enough text to fill a column and still be a poor article; a usable image is not
necessarily a worthy lead. A song, an event, a video, a short link and a long investigation must not have to impersonate a
newspaper article to earn space.

### 6 · "Nothing lives in a template" becomes a four-part boundary

Some presentation must live in renderer code, style rules and components; calling it all data does not make those choices
disappear. The promise that is testable is narrower and stronger:

- the **composition artifact** records the decisions that matter for this edition;
- the **reader** faithfully renders those decisions;
- the **archive** reproduces from the frozen artifact;
- **neither side silently invents a decision the other cannot account for.**

### 7 · The proof loop is a candidate judge until it is bound

The experimental judge and critic files exist. That does not establish that they judge the current production path, the real
reader, or the variety of editions we care about. So: **the workbench provides candidate checks, and each must be connected to
the actual consumer and proved able to fail on a relevant bad case.**

Goldens are a useful **regression** set, and four to six of them can also teach a composer to perform for its examples. So they
sit beside varied and adversarial material — sparse days, long stories, multiple sources, a failed image, media without art,
multilingual text, large reader text, mixed sections — and human review of real editions continues. **A critic score is not
"would I open tomorrow's paper?"**

## The revised decision

> Compose one coherent edition from the reader's selected material. Choose hierarchy, page roles and visual treatments in
> response to what the material can support and what the reader needs. Preserve source truth and reading comfort. Record the
> choices needed to reproduce the edition. Use mechanical checks to prove what was drawn, and human review to judge whether the
> edition is inviting, varied and intentional.
>
> **Stances, archetypes, gesture budgets and a spacing banker are candidate techniques — not obligations the paper must
> satisfy.**

## The question above every implementation task

> **Did this make *this particular edition* more worth reading — or did it merely make the engine better at producing pages that
> resemble the study?**

That standard is higher than a green suite or a beautiful single mockup, and it is the one the north star sets.

## What this amendment does not decide

- **How many stances exist**, how the day's stance is chosen, or whether a reader may re-roll one. The owner's ruling today
  (a stance is **chosen from the material, with a structured reason**; a reader may override with a reason of their own) is
  recorded elsewhere; this amendment only refuses to make "five stances and a rotation" a requirement.
- The gesture budget's **actual numbers**, on either side. They are an experiment with a falsifier, not a law.
- Any **specific type scale**, which belongs to a stance or an experiment.
- Whether a **banker exists at all** as a component; what is forced is its *order of consideration*, not its mechanism.

## Consequences

- `TASK-DK0271` (the banker) is re-scoped to the **four-step order**, with step 2 — *a valid opening of the next story* — ahead
  of any device. Its falsifier is the page-10 case: 905px of sheet after a story ends, and the answer must be text, not a quote.
- `TASK-DK0250` (media suitability) is promoted: capability is a gate, suitability is a ranking, and they are different modules.
- The critic's labels become **inspection prompts**, and its scores never gate a merge. The seven mechanical invariants
  (`DK0322`) stay hard.
- Tonight's evidence is the amendment's strongest argument: **the largest source of air in the paper was a wrong ruler**
  (the box stated 18px/27px and 35.2 characters; the page draws 15px/22.5px and 42), not a missing device. A banker bolted on
  before the ruler was fixed would have decorated a page whose text was measured wrong.
