# Pointer semantics: what a contents entry may name

- **Task:** T5a. An investigation with a recommendation. No code was changed.
- **Date:** 2026-11-09.
- **Question (ADR-0072 §5d.1):** ADR-0045 says a contents block points at sections *at or after*
  its own; the validator (and ADR-0072 §5b) say *later* only. Which is intended? The answer
  decides whether "the pointer names the lead" is legal.
- **Method:** every claim below is measured, not read. Three scripts:
  `harness-local/probe/t5a/semantics.py` (the save validator under `DEFAULT_LAYOUT`),
  `stored_layout.py` (the same sweep against the stored dev profile layout) and
  `own_section.py` (the solve, using the same
  helpers as `backend/tests/test_layout_contents.py`). No headless capture: nothing here is
  reader-pixel evidence, so no viewport applies.
- **Headline:** the premise in the task and in ADR-0072 §5b is **false**. The validator accepts
  a target in the block's **own** section. It refuses only sections that print earlier. ADR-0045
  §2 and the code agree. The disagreement is between the ADR's *vocabulary* (pages) and
  everyone's *expression* (section index), and it has one reader-visible consequence that no
  test covers: a pointer that names the reader's own page.

---

## 1. Requirements trace: every sentence of ADR-0045 that constrains a target

Cited as `file:line`. "Validator" is `backend/app/services/layouts.py`. "Composer" is
`backend/app/composition/contents.py` (reserve, fill, refresh) plus
`backend/app/composition/plan.py` (page letter).

| # | ADR-0045 sentence | where | validator | contents.py at reserve | contents.py at refresh | test today |
|---|---|---|---|---|---|---|
| 1 | "A contents block points at what the paper prints **later**" | `:1` (title) | contradicts: accepts the block's own section (`:373` `sections[index:]`) | no notion of "later" (`:78-81`) | no notion of "later" (`:201-212`) | none |
| 2 | "every key must be a section of this layout that prints **at or after** the block's own section" | `:44` | **implemented exactly**: `:205` passes `_later_keys(sections, index)`, `:367-378` collects `sections[index:]`, `:452-454` appends `bad_value` for a name not in that set | reads `spec.from_sections` names as given (`:118`) | fills from `printed` per section (`:213-220`) | `test_layout_contents.py:41` (later saves), `:57-64` (earlier refused), `:52-54` (non-section refused). **Nothing pins the own-section case** |
| 3 | "At least one" target | `:44` | `:443-447` `required` | `reachable = any(matched.get(key) …)`; zero rows when no target matched (`:79-80`) | `printed` per section, empty when nothing printed (`:201-212`) | `test_layout_contents.py:45-49`; `test_contents_reservation.py:111-121` |
| 4 | "**Earlier sections are refused** (owner's call)" | `:52` | consistent: `:452-454` | unreachable: the composer would accept one (`own_section.py` case C fills from an earlier section when called directly) | same | `test_layout_contents.py:57-64` |
| 5 | "A pointer names a **page the reader has not turned to yet**. Pointing back at a page already past is not a contents line" | `:52-54` | **not implemented anywhere**: the rule is stated in pages, the code checks a section index; a section spans several pages and two sections can share one | — | — | **none**. The nearest precedent is the brief rule in `plan.py:116-121`, which drops a pointer when `target == placement.page` |
| 6 | "A contents entry is a pointer to an item the named section prints **in full**" | `:58` | not a validator concern | `:79` reachability is a matched-set test, not a print test | `:201-212` reads the **placements**, so a pointer exists only for an item the paper printed | `test_layout_contents.py:143-164` (letter is the solved page); `test_compose_service.py:453-491` |
| 7 | "If a story is cut for space, its pointer has no page to name, so the pointer is not printed … the spare rows stay empty" | `:61-66` | — | rows reserved regardless (`:78-81`) | — | `test_layout_contents.py:166-181`; `walk_entries.py:157-166` pads the reservation only when every entry printed |
| 8 | "The page letter is resolved after the layout, like a jump pointer … `display.pointer` holds the page where the item prints **in full**" | `:68-72` | — | — | `plan.py:108-112` keeps the **first** lead/story page per item; `plan.py:138` stores it | `test_layout_contents.py:143-164` |
| 9 | "Revisit only if a pointer must name a section that prints *before* the block" | `:91-93` | the split-pass change is **not** needed for at-or-after: `selection.py:603` records every section's decision before `compose.py:462` fills | — | — | `own_section.py` cases A and B: an own-section pointer fills and assigns a letter |
| 10 | "A reader can build 'What's inside' from any section that prints **later**" | `:104` | same contradiction as #1 | — | — | none |
| 11 | The block may not take items of its own: "never claims an item and never marks one seen" | `:61` | — | `selection.py:219-240` gives a contents block `items=()` | `fill` reads `pending`, not placements it created | `test_compose_service.py:453-491` (a story the front page prints in full is not a pointer) |
| 12 | A pointer whose target was cut writes **no cut row** | `:113-115` | — | — | `plan.py:135-137` drops it silently | `test_layout_contents.py:166-181`; `compose.py:623-633` also filters contents cuts from the "Left out" page |
| 13 | The archive is refused on a contents block | `:47-49` | `:432-437` `bad_value` | — | — | `test_layout_contents.py:67-76` |

**Every sentence that constrains *which* section a target may be maps to code. Sentence 5 — the
only one stated in pages — maps to nothing.** That is the requirement that is not implemented,
and it is the requirement the design intent rests on.

---

## 2. The conflict, stated precisely

The task names a conflict between the ADR prose and the validator. There is no such conflict.
Side by side, the two agree:

> ADR-0045:44 — "every key must be a section of this layout that prints **at or after** the
> block's own section"

```python
# backend/app/services/layouts.py:367-378
def _later_keys(sections: Sequence[object], index: int) -> frozenset[str]:
    """The section keys that print at or after this one. …
    A contents pointer names a page the reader has not turned to yet, so a
    section that printed earlier cannot be a target (ADR-0045 §2).
    """
    keys: set[str] = set()
    for section in sections[index:]:          # :373 — `index`, not `index + 1`
```

```python
# backend/app/services/layouts.py:452-454
    for index, name in enumerate(names):
        if isinstance(name, str) and name not in later:
            errors.append({"field": f"{field}.from[{index}]", "code": "bad_value"})
```

Measured, twice — against `DEFAULT_LAYOUT` and against the stored profile layout
(`fbacdab6…`, sections `front`, `latest`), by `harness-local/probe/t5a/semantics.py`:

| block sits in | `from` | result |
|---|---|---|
| `front` (index 0) | `["front"]` — its own section | **ACCEPTED** |
| `front` | `["latest"]` | ACCEPTED |
| `front` | `["front", "latest"]` | **ACCEPTED** |
| `front`, second block | `["front"]` | **ACCEPTED** |
| `latest` (index 1) | `["front"]` | refused `bad_value` at `from[0]` |

So the real conflict is three-cornered:

1. **Word vs expression.** ADR-0045 speaks in **pages** where the code speaks in **section
   indices**. `:52-54` "a page the reader has not turned to yet" is a strict page predicate. The
   section predicate is neither necessary nor sufficient for it: one section prints over many
   pages, and two sections can share one page.
2. **Title vs table.** The same ADR's title (`:1`) and consequence (`:104`) say *later*; its
   decision table (`:44`) says *at or after*. Both readings have prose behind them, so a reader
   can quote either. The code settled it silently in favour of the table.
3. **Intent vs reader.** No code applies the page predicate to a contents pointer, so the block
   can name the page it is standing on. Measured, `own_section.py` case B — a contents block
   placed *after* a story in its own section, on a one-page section:

   ```
   A1 row  6 front/main    look=story     —  the story's own headline
   A1 row 24 front/inside  look=contents  pointer=A1   ← "A local model beats a frontier lab … A1"
   ```

   The reader is on A1 and is told to turn to A1. The briefs path already forbids this
   (`plan.py:116-121`, `and target != placement.page` at `:120`); the contents path has no such
   guard (`plan.py:126-138` drops only when the target printed nowhere). It is reachable from
   the settings surface, which offers the block's own section as a target
   (`frontend/src/lib/settings/SettingsSurface.svelte:427-434`, `sections.slice(at)`), and the
   reader draws whatever letter is stored (`frontend/src/lib/looks/Contents.svelte:20-27`).

### 2b. The production probe's decisive claim is wrong, and it shaped T3p

`docs/studies/production-probe.md:66` and `:97` state that "`from: ["front"]` on the front
section is refused as `bad_value`" and that "`from: ["front", "latest"]` is **refused** … The
pointer may name only a section printed after this one." ADR-0072 §5b item 2 repeats it. It is
not true, and it was never true: `_later_keys` with `sections[index:]` is byte-for-byte the
function that the first commit adding the look wrote (`7e3d66e`, then `layouts.py:327-338`, now
`:367-378`). No script in `harness-local/probe/t3p/`
reproduces the refusal; the claim has no artifact.

This matters more than a typo. The probe's conclusion — "A-partial: the pointer cannot name the
lead as the design is currently shaped" — was drawn from a restriction that does not exist. What
the probe actually measured stands: a contents block on page 1, naming a section with nothing to
print, printed **zero** pointer rows. That is a *reach* result about one diagnostic solve
(ADR-0072 §5c already says so). It is not a semantics result, and it is not evidence that page 1
cannot invite.

**Correction owed by the owner** (this study may not edit `docs/production-probe.md`): §2's row
"…and it may only name a *later* section" and §3's second bullet must be replaced with "it may
name its own section too; a pointer to the reader's own page is not suppressed".

---

## 3. The three candidate rules

Each rule is stated as a predicate and priced by what it allows, what it breaks and what it
costs to enforce.

### 3.1 Later only (what the ADR's title says)

Predicate: `target_section_index > block_section_index`. One-line change at `layouts.py:373`
(`sections[index + 1:]`).

- **Allows:** a front-page pointer at `latest` when `front` prints first. Exactly the case the
  collection already works in — and the case the probe actually used.
- **Forbids:** the block's own section, so a section that spans A1–A2 cannot point from A1 at
  the story that prints on A2. That is a legitimate contents line: the reader has not turned to
  A2 yet. This rule refuses a true statement to prevent a false one.
- **Breaks:** stored papers. A layout with `from: [its own section]` saves today and would be
  refused on re-save — a new compatibility wall of the same kind as the `feed.types` one the
  probe found. Nothing enforces the rule in the composer, so old editions keep printing.
- **Cost:** one line, plus a test.

### 3.2 At or after (the status quo, and the ADR's decision table)

Predicate: `target_section_index >= block_section_index`. Implemented at `layouts.py:373` and
mirrored at `SettingsSurface.svelte:431-434`.

- **Allows:** everything 3.1 allows, plus same-section targets — including the case where the
  target sits on the reader's own page.
- **What breaks, measured (`own_section.py`):**
  - **The own-page pointer.** Case B prints `pointer=A1` on A1 (§2, point 3). A lie by
    redundancy, drawn by the real renderer.
  - **Ordering.** `fill` walks `spec.from_sections` in authored order (`contents.py:118`;
    `test_layout_contents.py:203-207` pins "the author's order is the order the pointers are
    tried"), so `from: ["front", "latest"]` yields letters `A1, B1` but
    `from: ["latest", "front"]` yields `B1, A1`. Under 3.1 print order is guaranteed by the
    validator; under 3.2 it is only guaranteed by the author. The settings surface appends in
    tick order (`SettingsSurface.svelte:437-440`), so a reader who ticks the later section first
    gets a descending list — a contents list whose letters go B1 then A1. One line in
    `toggleFrom` (insert at the print-order position) removes it.
  - **Duplicates.** Harmless: `_names_of` dedupes section names (`arrange.py:182-194`) and
    `fill` dedupes item versions (`contents.py:115`, `:122`, `:130`). Measured: `["latest",
    "latest"]` is accepted and yields one row per story.
  - **Reservation and refresh stability.** Unchanged in kind. `reserve` charges
    `max × POINTER_MAX_LINES` from layout facts only (`contents.py:78-81`, `page_bounds.py:82`);
    `refresh` accepts a re-solve only when `story_rows` matches, and `story_rows` excludes
    pointer blocks (`contents.py:149-163`, compared at `:234`). An own-section pointer therefore cannot move a
    story — it can only add a redundant row.
  - **Which sections a pointer may name is over-permissive by exactly one section**, and the
    extra one is the only one that can produce a same-page pointer.
- **Must be tested if kept:** the own-page drop does not exist, so keeping 3.2 means *deciding
  that an own-page pointer is acceptable*. That decision has no defender in the ADR.

### 3.3 Forward pointer from the block's position (the ADR's own sentence, in pages)

Predicate: `target_page` comes strictly after the page the pointer itself prints on. This is the
rule of ADR-0045:52-54 and the rule briefs already use (`plan.py:116-121`, equality test at
`:120`).

- **What it means for the validator: nothing at save time, and that is the point.** Pages do not
  exist before a solve (`reserve` runs before the walk: `compose.py:462`; the letter is assigned
  after it, `plan.py:126-138`). So the page rule **cannot** be a save-time rule, and the
  save-time rule must stay a superset. At-or-after is that superset: it is the largest set of
  targets that can ever satisfy the page predicate — with one documented exception (a section
  that prints earlier could, after a re-solve, land on a later page; that is not worth modelling
  because the composer builds pages in layout order).
- **What it means for the composer:** one predicate at plan time, beside the existing drop:

  ```diff
  --- a/backend/app/composition/plan.py
  +++ b/backend/app/composition/plan.py
  @@ -135,3 +135,8 @@
           target = first_full_page.get(placement.item_version_id)
           if target is None:
               continue
  +        # A pointer names a page the reader has not turned to yet
  +        # (ADR-0045 §2). The reader can see its own page: naming it is a
  +        # lie by redundancy, and the brief path already refuses it.
  +        if target == placement.page:
  +            continue
           contents.append(replace(placement, display={**placement.display, "pointer": target}))
  ```

  Proposed, **not applied**. Equality rather than a page-order comparison, because equality is
  the test the briefs path already uses and a page-order comparator would be new code.
- **Cost:** the dropped pointer's reserved rows stay blank on that page. That is the established
  behaviour for a target that was cut (`plan.py:125-129`, `walk_entries.py:157-166`), so it is
  not a new defect — but it is a visible empty band, and it is *why* the validator should keep
  refusing earlier sections: the cheapest way to not pay for a blank band is to refuse the
  target at save time.
- **What it decides about the design question:** "the pointer names the lead" is **not legal**
  under this rule either, and should not be: the lead prints on page 1, so a page-1 pointer to
  it is dropped. What is legal, and is what the design intent actually needs, is "page 1 names
  the stories that print on later pages". That capability exists today; T5b can test it.

---

## 4. Recommendation

**Adopt 3.3, expressed as 3.2 at save time and one plan-time predicate.** Keep
`layouts.py:373` as it is (`sections[index:]`), keep `SettingsSurface.svelte:431-434` as it is, and
add the page predicate after `plan.py:137` so a contents pointer is dropped when it names the page
it prints on — the rule briefs already follow. Reject 3.1: it refuses a true line (a section
spanning A1–A2) and creates a new save-path compatibility wall, for a bug it does not fix (the
own-page pointer can still be produced by a later section that starts on the block's page).

**Reason, one sentence:** the ADR's intent is a statement about pages ("a page the reader has
not turned to yet"), a section index cannot express it, the code and both surfaces already agree
on the largest save-time superset, and the one missing guard is a four-line predicate in the
place where pages are known — the same guard the sibling feature has had since it was written.

Two prose changes follow, and they are the owner's to accept (a human merges the ADR):

- ADR-0045:44 keeps "at or after"; ADR-0045:1, `:52-54` and `:104` change from "later section" to
  "later page", because "Earlier sections are refused" remains true only as the save-time
  superset. Wording:

  > A target may be the block's own section or any section that prints after it; the save path
  > refuses an earlier one. A pointer prints only when its story prints on a later page than the
  > block. A pointer that would name the page the reader is on is not drawn.

- The `_later_keys` docstring (`layouts.py:368-371`) loses its page sentence, which the function
  does not implement, and states the superset relation it does implement.

Two small changes are worth the owner's attention but are **not** part of the semantics:

- **Store `from` in print order** (`SettingsSurface.svelte:437-440`): insert the ticked key at
  its print-order position instead of appending. Without it, §3.2's ordering defect survives the
  recommendation, and a contents line can name `B1` above `A1`. One line, no server change.
- **The probe's correction** in §2b, which is owed before T5b cites the probe again.

### The smallest test set that pins it

Existing tests are named where they already cover a row. "New" means the semantics above are
unpinned without it.

| # | test | asserts | today |
|---|---|---|---|
| 1 | **target already visible on the same page** | a contents block after a story in its own one-page section draws **no** pointer row, and writes no cut row (`plan` level, `own_section.py` case B) | **new** — nothing suppresses it |
| 2 | **a later story in the same section** | a two-page section: the block on A1 names a story that prints on A2 and stores `pointer == "A2"` | **new** — no test places a pointer and its target in one section across pages |
| 3 | **an omitted or cut target** | no pointer row, no cut row, the reserved rows stay spare | exists: `test_layout_contents.py:166-181`, `walk_entries.py:157-166` |
| 4 | **ordering** | `from` is walked in authored order (`contents.py:118`, pinned at `test_layout_contents.py:203-207`), and the surface stores it in **print order**: ticking `latest` then `front` must still save `[front, latest]` | walk half exists; the surface half is **new** — today `toggleFrom` appends in tick order (`SettingsSurface.svelte:437-440`), so a descending list is one click away |
| 5 | **duplicates** | `from: ["latest", "latest"]` saves and writes one pointer per story; an item printed by two sections gets one pointer | **new** (composition-level dedupe exists at `contents.py:115-130` but is untested) |
| 6 | **page letters** | the letter is the first page the story prints **in full**, never a continuation page (`plan.py:108-112`) | partly: `test_layout_contents.py:143-164` asserts a solved page; the continuation case is **new** |
| 7 | **continuation** | a pointer never continues: one placement, one page, `part == parts == 1` (§3 of the page contract) | **new** at the contents level (`test_layout_contents.py:183-201` asserts rows only) |
| 8 | **reservation and refresh stability** | the reservation is `max × POINTER_MAX_LINES` whatever prints (`test_contents_reservation.py:89-108`), collapses when no target matched (`:111-121`); and after the predicate at #1 drops a pointer, the second solve keeps every story's page, block and row (`story_rows`, `contents.py:234`) | reservation exists; the refresh-after-drop case is **new** |
| 9 | **the save-time superset, pinned** | `from: [own section]` **saves**, `from: [earlier section]` does **not** — so the boundary cannot drift silently in either direction | **new**: `test_layout_contents.py:57-64` pins only the earlier side |

Nine tests, seven of them new. Every one is at a level the repo already tests at
(`validate_layout` for #9, `place` for #1–#7, `reserve`/`refresh` for #8), so no new fixture is
needed.

---

## 5. What this does not decide

- **Whether a pointer on page 1 improves the paper.** Nothing here measures the reader. T5b is
  the controlled comparison (ADR-0072 §5d.2–5d.4): a populated control, matched renders in the
  real reader at both widths, one variable, and two edition shapes. This study fixes the rule
  that comparison needs; it makes no claim about the outcome. Note that the rule it fixes
  **removes** one option T5b might otherwise have tested: a page-1 pointer can no longer name a
  story that already prints on page 1, so the control must be a populated target on a later
  page.
- **Whether the design intent is good.** "Page 1 invites by naming what is inside" is now known
  to be *legal and reachable*; whether it invites is a design question with a captured answer,
  not a semantics question.
- **Whether the own-page pointer is worth a blank band.** If T5b shows a same-page pointer is
  desirable (it is not: the reader can see the story), the predicate at #1 is four lines to
  remove. That reversibility is why it is the recommendation rather than the one-line validator
  change.
- **Whether the reservation should collapse after a drop.** Today a dropped pointer leaves its
  rows blank. Reclaiming them would make the reservation depend on the solve, which contradicts
  ADR-0053 ("the rows are a layout fact before the solve"). Not proposed.
- **Whether a successful pointer is evidence about the architecture.** It is not (ADR-0072 §5d.6):
  one capability is not a page model.

---

## Appendix: artifacts

| file | what it holds |
|---|---|
| `harness-local/probe/t5a/semantics.py` | the save-path sweep in §2, against `DEFAULT_LAYOUT` |
| `harness-local/probe/t5a/stored_layout.py` | the same sweep against the stored dev profile layout |
| `harness-local/probe/t5a/own_section.py` | the three solve cases: own section before the target, own section after it (the own-page letter), and a full-name `from` |

Reproduce: `uv run python harness-local/probe/t5a/semantics.py` (and the other two). Read-only;
no database write, no edition composed, no capture.
