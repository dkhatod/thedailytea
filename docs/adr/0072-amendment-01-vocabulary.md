# ADR-0072 amendment 01: the vocabulary, decided from the slice

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

> **Accepted amendments:** [amendment 02](0072-amendment-02-justified-image-promotion.md)
> adds a bounded exception for image promotion; [amendment 03](0072-amendment-03-non-consuming-devices.md)
> defines non-consuming quotes and pointers. They amend the invariants below; this document remains
> the historical record. Acceptance does not prove that the amended behavior is implemented.

- **Status:** **accepted** (owner, 2026-11-10), revision 2. The inventory stands; the governing
  rule is revision 2's: carry forward proved invariants, treat the vocabulary as provisional.
- **Date:** January 2027 (S2, after S1j).
- **Amends:** [ADR-0072](0072-composition-architecture-draft.md). **It does not replace it.**
  Choice **C — build alongside** stands. The milestone list F1–F6 stands. The dual-run rule, the
  legacy composer's frozen-rendering rule, and §7 "what would make this ADR wrong" all stand.
- **Decides:** which named element of the composition engine — code, reason or plan field — is
  kept, amended, dropped, or left a proposal. §4 and §6 of ADR-0072 named the seven archetypes,
  the banker and the sequence pass as the vocabulary the engine would need. They were built before
  one trustworthy edition existed. S1 is that edition; this amendment records what it proved.
- **Evidence:** [`docs/studies/s2-vocabulary.md`](../studies/s2-vocabulary.md). Every line below
  points at that document's row, and every row points at a test, a bound artifact, or a captured
  page. Nothing here is decided by reading intent.
- **Artifacts:** **three real-material snapshots** (`long-read`, `image-heavy`, `sparse`) plus the
  **synthetic fixture**, at `a4` and `phone`, surface `92b4fedc4036c3e3`,
  `harness-local/slice/out/*/{plan,contract,ledger}-*.json`, `out/manifest.json`, and the six
  captured pages in `harness-local/slice/shots/s1e-long-read-*.png` — **all six from `long-read`**.
- **Evidence is historical, not a gate result.** Those numbers describe surface `92b4fedc` at the
  recorded revision. The working tree has moved since (uncommitted surface changes), and
  `harness-local/` is git-ignored, so a reader cannot reproduce them from a clone. The commands are
  in `docs/studies/s2-vocabulary.md` § Method; treat every `[measured]` line as bound to that
  revision or not at all.

## 1. The decision in five lines

1. **139 elements** were inventoried across twelve families: **102 kept, 15 amended, 5 dropped,
   17 proposals.**
2. An element is kept only with a test, a measured occurrence or a rendered page. Where only one of
   the three exists, the keep carries the qualifier `test only` or `measured only`, in the study and
   here.
3. **Carry forward proved invariants; treat S1's vocabulary as provisional.** F2 may prototype
   editorial treatments against representative material, but none becomes committed architecture
   until it has a named reader purpose, a refusal case, and rendered evidence. A proposal is not
   architecture. A drop is not built either, and its removal from live code is a separate task (§4).
4. The four S1 seed items are `must` except item 2, and their order is **4 → 1 → 3 → 2** (§6).
5. The archetypes, the banker and the sequence pass were exercised by nothing in S1. They remain
   proposals, and §4 below says what would prove each.

### 1a. What "kept" is allowed to mean

A code occurring eight times proves that it occurred. It does not prove the semantics are right or
that a reader benefits. So each element carries one of four states, and only the fourth is
architecture:

| state | meaning | what it licenses |
|---|---|---|
| **Observed** | the code or field occurs in an artifact | nothing beyond "it runs" |
| **Mechanically checked** | a named falsifier rejects an incorrect result | a rule may be *enforced* |
| **Editorially validated** | a reader judged representative rendered cases, including a counterexample | a treatment may be *preferred* |
| **Adopted invariant** | we intend to enforce it beyond this slice, with an enforcement point | architecture |

The study's `[test]` / `[measured]` / `[rendered]` tags map to the first three. **Adopted invariants
in this amendment are exactly these six**, each with a named enforcement point:

1. the plan, the DOM and the capture are bound by hash, and a mismatch refuses (manifest);
2. source order is asserted **across** a page break (ledger `_compare_source_order`);
3. a page is named for its first **substantive** block (ledger `ledger.identity`);
4. a move is recorded with a direction that may only be later (deferral records);
5. nothing is printed twice and nothing silently disappears (ledger + accounting);
6. a cue is the page's own statement, and it is suppressed only when *the story that continues* is
   not on the next page.

Everything else in §2 is kept **provisionally**: it exists, it is tested or measured, and a later
slice may amend it without this ADR being wrong.

## 2. What S1 earned (kept, and the reason it exists)

Each line is vocabulary that did not exist before the slice.

| kept | its evidence |
|---|---|
| a page is named for its first **substantive** block — `SUBSTANTIVE_KINDS`, `identity_block`, `ledger.identity` | `[test]` `test_a_page_is_named_by_the_material_its_first_body_block_belongs_to`; `[rendered]` long-read A4 p6 heads the story whose tail it carries, p7 opens the next story with its own title |
| source order asserted **across** a page break | `[test]` the eight tests in `test_composition_source_order.py`; `[measured]` 0 ledger findings on four snapshots at two shapes (`slice-s1.md` § the ledger counted on four snapshots, 8 DOM snapshots bound) |
| a move is **recorded**, with a bounded direction | `pagination.picture-deferred` carries `block`, `from_page`, `to_page`, `needed_px`, `room_px`, `floor_px`; `[measured]` 8 moves, all later in reading order |
| the plate is chosen from the plan's **non-excluded** rows | `[test]` `test_the_plate_is_never_the_excluded_metadata_image`; `[measured]` long-read A4 p1 plate block 1, block 0 excluded |
| the cue is the **page's** field, printed in the folio, suppressed when the story ends | `[test]` `test_only_the_page_states_a_cue_so_a_reader_actually_meets_it`; `[rendered]` p1 "Continued on A2", p6 no out-cue; `[measured]` reserve 139.5 → 51.5 with both dates in `geometry.py` |
| a boundary the rules cannot establish is **named** (`boundary.unresolved`) | `[test]` 2 tests; `[measured]` 8 occurrences |
| the page box lives in **one home** | `[test]` `test_the_geometry_is_one_home_and_the_plan_carries_it`; `[measured]` 8/8 records fit, 0 unused remainder in 72 page records |
| a witness that may **refuse** a plan, and a snapshot that counts only when bound | `[test]` `test_a_dom_snapshot_is_bound_to_its_plan_and_renderer`; `[measured]` 8 current, 0 stale |
| a generous reserve is **reported**, never refused (`page.furniture-reserve-long`) | `[test]` `test_a_reserve_longer_than_one_snapshot_prints_is_recorded_not_fatal`; `[measured]` 13 notices |
| a start is **readable body**, not any line (`is_stub`, `note`, `drop_cap_block`) | `[test]` `test_a_stub_alone_does_not_count_as_the_front_start`; `[measured]` long-read A4 p1 notes [2, 3], drop cap block 4 |
| two openers in a row are one (`opener.repeated`) | `[measured]` long-read A4/phone p6 |
| material with no title prints under a **label**, never the lead's (`LABELS`) | `[measured]` image-heavy A4 p8 "closing matter" |

The families that were kept whole, with their counts and no row changed: segment kinds 4 of 5,
break reasons 9 of 12, devices 9 of 11, evidence-binding states 8 of 8, ledger falsifiers 15 of 23
suffix rows. Pagination findings keep 10: one declaration that no emitter can produce is dropped,
and two names that exist only in a study are dropped. Page findings keep 8 of 11.

## 3. Amended (15)

Each amendment changes one thing, and the reason is the study's row.

| from | to | because |
|---|---|---|
| `exclude.sponsor-copy` | `excluded.sponsor-copy` | one meaning has two spellings (`excluded.` for the marker, `exclude.` for the run) and a priority dict orders them |
| `boundary.duplicate-figure` | a **declared** boundary code | it is emitted 8 times and appears in no declared tuple, while the tuple promises exactly that check |
| `page.unbalanced` computed from the box | bound to the page's own `remainder_use` | the finding says "nothing is designed for the rest" while the plan separately records what is designed; nothing compares them |
| `identity` = every segment that begins on a page | a piece is material, not a one-line mark | long-read A4 p6 reports three pieces; the reader meets two, and `opener.repeated` already knows the mark is not a piece |
| `remainder_use` with two implementations | one | `_remainder_use()` has no caller and iterates an empty tuple |
| `continuation.capacity-break` | the page's own break reason | it is derived from `len(pages) > 1` and misnames editions that break on `segment-start`, `picture-deferred`, `stranded-heading` or `widow` |
| `continuation.not-enough-substance` | `continuation.single-page` | the condition is one page, not thin material |
| a cue on every content page, by position | a cue only where the **named story** continues on the named page | answers Q9: a cue over another story tells a reader two wrong things |
| `held.not-in-this-slice` | a product reason | a reader on the close page reads "not included in this slice" |
| plan `unresolved` / ledger `unresolved` | one word per meaning | the plan's key means "a boundary I could not establish"; the ledger's means "a block kind I cannot render"; the renderer already says `unsupported` for the second |
| `accounting` as a shipped summary | a checked summary | it disagrees with the ledger by the number of excluded duplicate figures (long-read 64/53/10, image-heavy 65/63/1) |
| `text.verbatim`, `body.once`, `context.preserved` | claims that name their falsifier | they are prose sentences carried in the plan, compared with nothing |
| `figure.withheld` prose `why` | structured code plus a note | `params.why` is prose on eight codes; no consumer may read it |

## 4. Dropped (5)

| dropped | why |
|---|---|
| `pagination.short-column` | declared in `report.RECORDED_CODES`, emitted by nothing, tested by nothing |
| `pagination.image-shrunk` | named in `docs/studies/slice-s1.md` § Fallbacks; no emitter. The live code is `pagination.picture-shrunk` |
| `pagination.page-overflows` | named in the same table; no emitter. The live code is `page.over-box` |
| `page.opening` | the study's sample contract still shows it; no emitter |
| page-level `devices` and `structure` | a second copy of the plan-level verdict, read only by the surface's "why this page" drawer |

**How they go.** One list, so §4 and §8 cannot disagree. Two kinds of drop need two kinds of check:

| name | location | kind | action | consumer / acceptance check |
|---|---|---|---|---|
| `pagination.short-column` | `report.RECORDED_CODES` | stale declaration | delete the name | grep: 0 hits in `backend/`, `scripts/`, `docs/`; the register test still passes |
| `pagination.image-shrunk` | study § Fallbacks (docs only) | stale documentation | delete the row, keep `pagination.picture-shrunk` | grep: 0 hits outside the study's history note |
| `pagination.page-overflows` | study § Fallbacks (docs only) | stale documentation | same, keep `page.over-box` | grep, as above |
| `page.opening` | study sample contract (docs only) | stale documentation | delete | grep, as above |
| page-level `devices` / `structure` | `plan` page fields + surface drawer | **live emitter** | delete from the plan; the drawer reads the plan's own verdict | one surface test: the drawer shows the plan's device reason for a page that has one, and nothing for a page that has none |

The three documentation drops are not behaviour; asking for "a test that fails while the code is
present" is the wrong instrument. Their acceptance is a **grep that finds no live reference** plus
the register test. Only the last row is live behaviour, and it keeps a test in both directions.

## 5. Proposals (17), and what they cost

**In the contract, proved by nothing (9):** `segment.other`, `boundary.sponsor-end`,
`boundary.held`, `break.folded`, `break.balanced`, `break.block-too-tall`, `page.jump-mismatch`,
`held.omitted-for-space`, and the page field `regions` as vocabulary.
**Ledger falsifiers with no test (8 rows, 16 codes):** `duplicated`, `items-missing`,
`items-mismatch`, `picture-extra`, `picture-duplicated`, `picture-identity-unstated`,
`repeat-missing`, `omission-unstated`.

A proposal **costs no work**: it is not built. It is kept as a name so a later slice does not
invent a second one, and it is promoted only by a page or a test that exercises it.

**Not built in the next slice, by this decision:** the seven archetypes, the banker, and the
sequence pass. S1 exercised none of them.

A refusal test alone does not earn an archetype — a perfectly refusing template can be visually
banal. An archetype is proved by all of:

- a stated **reader purpose** (what it helps a reader understand or enjoy);
- at least one page where it serves that purpose;
- a materially different input where it **changes or refuses**, with the reason recorded;
- desktop **and** phone judgement of the rendered page;
- no loss of source fidelity;
- a comparison against the simpler reading-page treatment, saying what the archetype added.

The banker is not proved by trading type size — that optimises toward a filled page, while ADR-0072
puts editorial justification first and protects legibility. A banker is proved by **editorial
negotiation**: a page where it chooses to move an image, move a block, change the arrangement, or
leave the space, with the choice recorded, and a reader able to see the result. A type-size trade is
one option among those, never the target.

The sequence pass is proved by a ranked edition — several stories actually printed — where every rank
carries `{kind, code, params}` and a reader can judge whether the order helps. Ordering reasons alone
are not enough.

**One thing that is not vocabulary and is still missing:** the register. `BOUNDARY_CODES` and
`EXCLUSION_CODES` say a code outside them is a test failure; nothing reads either tuple, and two
emitted codes are undeclared. One test — emitted codes ⊆ declared codes — makes the next version of
this amendment mechanical instead of careful. It is the first task this ADR asks for.

## 6. The four seed items, and their order

| rank | item | state | why it sits here |
|---|---|---|---|
| 1st | **account twice** (held stories, unemitted text) | `must` | the falsifier for the other three, and 90% built: the ledger reports 0 findings on four snapshots, and three of its own gaps are named in the study |
| 2nd | **move a block and say so** | `must` | order is asserted and picture moves are recorded; one general record plus one check that reads it finishes it, and item 3 needs it |
| 3rd | **choose the break by capacity** | `must` | the most proved item (8/8 fit); what is left is the paragraph split at a line boundary, which must be born as a recorded move |
| 4th | **a number is data** | `later` | unblocks nothing in the next slice, the `2023` case is already refused and recorded, and a stance contract is F1's field |

The one conflict is **1 before 3**: `paragraph.continued` is a recorded move. Done in the other
order it becomes a bespoke field beside `picture-deferred` — the class-7 duplication this
amendment exists to prevent.

**A rank needs an edition, not only a reason.** The order above is judged against a complete small
edition in which several stories print — not the held-story slice we have. Until such an edition is
captured, the order is a hypothesis with a rationale.

## 7. What would make this amendment wrong

- A kept element stops firing on a new snapshot: it was material-specific, not general.
- A proposal is exercised by one page and behaves well: it is promoted, and the "still proposals"
  list shrinks.
- A reader, looking at a captured page, rejects something kept here — for instance five A4 pages
  running-titled "Following". That is a reader's judgement, and no measurement in the study
  answers it.
- The real reader draws a plan and disagrees with the intermediate surface: every `[rendered]` line
  here is a claim about `scripts/slice/surface`, not about the product.

## 8. What this amendment does not do, and what S1 does not prove

It does not delete code, change a constant, or schedule F2–F5. The five drops are listed once, in
§4, with their checks; there is no second list. It does not reopen the paragraph rule's *decision*
(the owner has decided paragraphs may continue) — but see below, the *contract* is not yet approved.
It does not reopen the partial proof of item 1. It does not replace ADR-0072: the direction (build
alongside), the milestones (F1–F6), and the owner's review gate are unchanged.

**What S1 proves, stated as a boundary:**

> S1 proves bounded rendering and selected invariants for `long-read`, `image-heavy`, `sparse` and the
> synthetic fixture, **on the intermediate surface** (`scripts/slice/surface`). It does not prove
> edition-level curation, directory-day handling, the production reader, or visual quality across
> four real days. It has not composed a complete multi-story edition; the other selected stories are
> held.

**Paragraph continuation is a decision without a contract.** The owner decided paragraphs may
continue rather than stay atomic. That is intent. It is not yet a specification, and it does not
become committed architecture until a small proposal answers, with evidence:

- exact source offsets and reconstruction, including inline links and emphasis;
- line boundaries at the **actual rendered width**, including reflow when the measure changes;
- the minimum readable lines on each side, and heading adjacency;
- how a continued paragraph is identified and accounted for in the ledger;
- the fallback when a paragraph cannot split safely.

And one design constraint: **do not require one abstraction to cover both a deferred picture and
fragmented text** before their needs are seen side by side. They may share a record shape; they do
not have to share a rule.
