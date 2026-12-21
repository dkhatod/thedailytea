# ADR-0088 amendment 13: one honest editorial cut

- **Status:** accepted with conditions, 2026-11-28 (revision 3 plus §Acceptance conditions; the owner delegated acceptance to the manager after independent review)
- **Date:** 2026-11-28
- **Deciders:** the owner; OakNova conveys the decisions
- **Related:** ADR-0088 amendments 10 §3 and 12, ADR-0102, ADR-0092 (desks), TASK-DK0485;
  EngineMap report §4 and §10 (`harness-local/agent-workflow/evidence/engine-extensibility-map/REPORT.md`);
  first review (`harness-local/agent-workflow/evidence/bodycut-design/REVIEW.md`);
  second review (`harness-local/agent-workflow/evidence/bodycut-design/REREVIEW.md`, R1–R9)

## Context

A News article can print a teaser today. The teaser ends with the hard-coded sentence at
`flow/column_items.py:365`. The label `preview.tail` in `words.json:29` is unused. The reader
receives an opening and a promise, not an edited piece. On the measured live day the lead
prints 124 of 13,067 source words (`foundation-shots/REPORT.md` §3); the full-policy lead
prints 12,626 words across 39 A4 pages (`paper-real-route-base/README.md:63-68`).

Seven places decide how much of an article prints (EngineMap §4): `Preset.articles`,
`modes.enough_to_read` and `more_to_read`, `modes.sits_well`, the `article`/`text_extent` gate,
`contracts.minutes.preview_words` and its callers, `rules.json` `section_rules` and its fit
move, and `flow.preview_cut` with `settle/settlement.py:74`. They disagree. A fit step
changes the count by a paragraph. A desk format can turn a feature into a row after the
editor priced a body; amendment 12 states minutes no frame printed.

`contracts/breaks.py` already states every legal paragraph break with a score and reasons
(`ItemFacts.breaks`). No production consumer reads that fact. Amendment 10 §3 specified
fitted previews at scored breaks; the code never implemented the hand-off.

A second independent review of revision 2 found five blockers that a first build would hit:
the `whole` critic rule would reject every legal cut (R1), a second 15-minute threshold
survived in `editor/desks.py:24` (R2), printed label figures had no key path (R3), the body
counter disagreed with the facts counter on bylines and captions (R4), and the claimed
convergence proof was false because head length feeds back into fit (R5). The revision map
with the fix for each finding is in
`harness-local/agent-workflow/evidence/bodycut-design/DESIGN.md` §"Revision 3"; the complete
consumer and keying audits that ground the one-authority claim are in that packet §"Process
audit".

The owner ruled on 28 November 2026, and OakNova confirmed the consequences after the review:

- A one-paragraph teaser plus "continue" is a defect. Short and medium articles print in full.
- A long article over 15 minutes ends at one edited cut at a scored natural break, honestly
  labeled. Both label figures are body minutes.
- A cut **continues across printed pages up to its edited end**. It carries no jump line, no
  repeated display title and one label at its end. Fit may move the end only to an earlier
  legal break, with a structured reason. Fit never owns the editorial cap.
- A 4–6 minute cut window prices **long cuts only**. An unseatable medium is not cut: the
  editor features fewer items and the article becomes a row with a structured reason.
- A cut is not a second-class form. It keeps the ADR-0102 long-read pacing its printed length
  earns and never travels through `mode="preview"`.
- A4 and phone are judged equally. No CSS text shrink, no filler, no desk reorder, no new
  reader setting. No Reader resume, no FormRoute, no regulars.

This amendment gives the cut one owner and one typed result. It applies to `kind="article"`
with full text; the form gate for other kinds and excerpts stays a form gate.

## Decision

### 1. Two typed records, one editor decision

We add one contract module, `contracts/body_cut.py`, holding `CutRule`, `BodyCut` and
`PrintedBody`. All three are frozen `CuratedModel`s. Reasons stay `{kind, code, params}`;
no Python module holds reason prose.

```
CutRule:
  short_max_minutes:   int  # 3, inclusive floor for a feature
  medium_max_minutes:  int  # 15, INCLUSIVE upper bound of a full article
  min_printed_minutes: int  # 4, inclusive
  max_printed_minutes: int  # 6, inclusive

BodyCut:
  kind:         Literal["full", "at_break"]
  end_block:    Index | None         # None means the whole body
  block_indices: tuple[Index, ...]   # source indices of `blocks`, in order
  blocks:       tuple[BodyBlock, …]  # copied from ItemFacts in source order
  body_words:   int                  # one counter, over this printed prefix
  total_words:  int                  # one counter, over the whole source body
  break_at:     Break | None         # a scored break from contracts/breaks.py
  reason:       Reason               # kind="editor"
  label_key:    str                  # empty for a full cut

PrintedBody:
  edition_id:       str
  frame_id:         str
  item_id:          str
  item_version_id:  str
  cut_id:           str              # deterministic hash of the bound identity and cut
  cut:              BodyCut          # the editor decision this frame began from
  end_block:        Index            # the final block this frame printed
  break_at:         Break | None     # a legal break, never a bare paragraph guess
  printed_words:    int              # amendment 12's unparameterized atom
  body_words:       int              # the same counter, body-role filter
  printed_minutes:  float            # the ledger's quarter figure, from this record
  printed_number:   LedgerNumber     # key `item.<id>.cut.<cut_id>.printed`
  total_number:     LedgerNumber     # key `item.<id>.cut.<cut_id>.total`
  reason:           Reason           # kind="editor" or kind="layout"
  label_key:        str
```

`BodyCut` lives on `EditorialPlan.features[].cut`. A reading feature owns one cut; a row,
a notice, a pairing and an upcoming item own none. The floor for a feature is
`item.length.value >= short_max_minutes`, so a 3-minute article still qualifies.

`PrintedBody` lives on `PagePlan.printed_bodies: dict[str, PrintedBody]`, keyed by item id
within this frame. One record covers a cut that spans pages: it states the final `end_block`,
not a per-page end. A `PagePlan` validator requires `edition_id` and `frame_id` to equal the
parent plan's values, `item_version_id` to equal the facts' version for that item, and
`cut_id` to hash those fields with the cut kind, end block, break index and the `CutRule`
fingerprint. A record built from another version is refused, not silently associated.

The editor owns the cap and the first break. Flow renders `BodyCut`, reports `PrintedBody`
and may move the end only as §2 allows. Flow never re-decides the editorial cap.

### 2. Cross-page continuation, fit and the monotone end

A cut may continue across printed pages up to its edited end. The page kit already states
the rule (`docs/curated-edition-page-kit.md:137-143`: no jump line; "every block of the body
prints once, in order"), and `pour_page.py` already runs the text onto the next page.
A continuation prints no display title again and no new label until the cut's final block.
The label primitive is `group_id="tail"`, which amendment 12 already excludes from the atom
counter (`contracts/minutes.py:94-101`). The end panel and Reader seam are unchanged.

A fit step may shorten a cut only when all four hold:

1. The new end is a legal break inside the same cut window (§3).
2. The new `end_block` is earlier than the current cap. Within one compose the cap starts
   at the editor's `end_block` and never moves later; §6 proves termination.
3. The new cut keeps at least `min_printed_minutes × words_per_minute` body words.
4. `PrintedBody.reason` is `layout.cut.shortened` and names both breaks, both word counts,
   the frame id and the `cut_id`.

Fit never moves the end later, never chooses a non-break block, and never changes
`EditorialPlan.features[].cut`, the editor's reason or the style thresholds. If no legal
break fits, the arrangement tries another template; when none works, it refuses with
`layout.cut.no_fit`, naming the cap and the attempted end. A short or medium article prints
whole: fit closes room by moving the article or choosing another arrangement, never by cutting
its prose or shrinking its type.

### 3. Scoring, legal breaks and the one threshold

`contracts/breaks.py` keeps one job: `state_breaks` states every legal paragraph break, its
words before, its minutes after, its score in milli and its `BreakReason`s. Scores and their
reasons do not change.

Legality gains one absolute rule. A break after a paragraph is legal only when a **later
`paragraph` block with words** remains. A positive sum over `PROSE_KINDS` is not enough: a
tail of `paragraph → subhead → image` currently passes because the subhead carries words
(`contracts/breaks.py::_next_printed`, `facts/words.py:30`). `_next_printed` stays solely for scoring
the next word-bearing block; it no longer decides legality. A `paragraph → subhead → image`
tail is therefore not a legal end. The `paragraph → image`, image-only, quote/list boundary,
colon, dash and 60-word controls stay in the same matrix.

There is **one** threshold with explicit inclusive semantics: `CutRule.medium_max_minutes`
is the largest length that prints full. A length `<= medium_max_minutes` prints full; a
length `> medium_max_minutes` is cut. `SITS_WELL_MINUTES` at `editor/constants.py:75` is
deleted, and each consumer moves to the same rule:

- `editor/cut.choose_cut`: full when `length.value <= rule.medium_max_minutes`, otherwise
  consider a window break.
- `editor/desks.desk_for`: `long_reads` only when `length.value > rule.medium_max_minutes`;
  a 15-minute medium therefore routes to `news`. Desk routing is not a second cut decision.
- `editor/modes.sits_well` and `more_to_read` are deleted; `mode_of` keeps only the form
  gate and returns `"full"` for a printable article.

The editor applies the policy in `editor/cut.py`:

1. Read the item's stated length, body words and legal breaks.
2. Short or medium: return a full `BodyCut`, whatever the sitting holds.
3. Long: keep breaks whose `words_before` lies in the inclusive window
   `[min_printed_minutes × wpm, max_printed_minutes × wpm]` (952–1,428 words at 238 wpm).
4. Pick the highest score in the window. Ties keep the later break; ties after that keep
   body order. The result is deterministic.
5. Copy blocks and their source indices through the chosen break into `BodyCut` and state
   one editor reason.
6. With no window break, keep the item as a row with `limit.cut.no_break`; never print a
   teaser.

A 15-minute medium has 3,570 words and spends 15 of a 60-minute sitting and of the desk cap
(`editor/constants.py:18`, `editor/desk_plan.py:92`); it is not bounded by six minutes. A
medium that cannot be seated stays a row with `room.medium_no_sitting`, and the edition
features fewer items. It is never cut. The 4–6 window prices long cuts only. With integral
minutes there is no hole between 3 and 4 (`facts/words.py::stated_minutes`). CI pairs a derived
15-minute case with a real 16-minute item, both recorded with provenance (§Verification map).

### 4. One style key, and no second-class form

One key in `styles/magazine/rules.json` holds the thresholds:

```
"body_cut": {
  "short_max_minutes":   3,
  "medium_max_minutes": 15,
  "min_printed_minutes": 4,
  "max_printed_minutes": 6
}
```

`contracts/style.py` validates it as `CutRule`. The service and dev review pass
`style.body_cut` and `style.words_per_minute` into `edit()` as required keyword-only
arguments. The editor reads no other source for these numbers. `CutRule` has no default in
`editor/constants.py`; a test helper loads the same house style so production and tests use
one path.

The cut does **not** use `Mode="preview"`:

- `Feature.mode` stays `"full"` for both `cut.kind="full"` and `cut.kind="at_break"`; a v5
  feature validator forbids `"preview"`. The `Mode` token remains in the shared literal for
  reading v4 records only, and a v5 input with `articles="preview"` is refused.
- `SectionRule` gains an optional `cut_kind`. `Style.section_for` accepts it. The house
  rules route `article,full,cut_kind=at_break` to the `article` section; the old
  `article,preview → mixed` row is deleted. `contracts/rules.py:146-153` and
  `flow/desk_words.py:16` pass the cut kind.
- `editor/longread.py` reads `Feature.cut.kind` and printed body words, not just mode. A cut
  that prints at least `LONG_READ_WORDS = 1200` body words keeps ADR-0102 pacing: its own
  pictures down the body, one verbatim pull-quote, and subhead air. A cut below that
  threshold follows the same rule as any other article below it. `prints_full` still refuses
  an article a desk prints as a row.
- `editor/signals.py`'s `preview_reason` is retired. Its sentence and the `preview` colophon
  lines are deleted from `words.json`; neither says "prints the opening" again.
- `flow/edition_sections.py`'s mixed stream holds short full articles. The tail is printed only for
  an `at_break` cut that this frame really prints as a body and that holds a remainder.

`Preset.articles` is no longer a cut authority: no selector branch reads it, and a v5 compose
does not write it. The field stays optional on `Preset` so immutable v4 records still load.
`setby.articles` is removed from the style.

`preview_paragraphs` disappears from `Style`, `fit.moves[2].params`, every editor and service
signature, `contracts/minutes.py` and `settle/settlement.py`. `fit.step=3` stays as
`fit.edition_scale` (`rules.json:225-231`); picture growth remains step 2.

### 5. Pricing, one counter and explicit keys

`settle/settlement.py` keeps `_frame_mode`: a briefing, agenda, watch-grid or digest desk
prints its items as rows, so a cut feature on such a desk contributes only its headline and
line. `printed_words(item, mode, cut)` prices the editor's cut blocks only when `_frame_mode`
returns `"full"`; a row never inherits the cut's words.

There is **one** word counter with **one** role filter. `PROSE_KINDS` moves next to
`BlockKind` in `contracts/common.py`; `facts/words.py` re-exports the same set instead of
defining a second one. `contracts/minutes.py` owns `WordAtom(words, role, block_kind,
group_id)` and `printed_atom_words(atoms, body_only=False)`. With no role filter it is
amendment 12's ledger atom; with `body_only=True` it keeps only `role="body"`, a kind in
`PROSE_KINDS`, and a body group, excluding `pull:`, `caption:`, `quote-by:` and `tail`.
`printed_words_by_item(pages, body_only=...)` only groups its result by item; it holds no
second arithmetic. `facts/words.block_words` is a thin adapter to the same function, so a
`BodyCut`'s `body_words` and the body-filtered atoms of a frame agree by construction.

Body blocks keep `group_id="body:<index>"`. A repeated pull-quote is stamped `pull:<index>`
on its parts at `_pull_quote_items`; a byline part is stamped `quote-by:<index>`; a caption's
own lines are stamped `caption:<index>` at `_image_item` and `_described_lines`. An `in_place`
author quote keeps `body:<index>` and is counted once, for its text only. The unparameterized
counter still counts every printed atom, as amendment 12 owns. The quote-byline and
image-caption counterexamples are named tests, not assumptions (§Verification map).

The label's two numbers are `LedgerNumber`s carried on `PrintedBody`:

- `item.<id>.cut.<cut_id>.printed`, value `floor_quarter(body_words / wpm)`;
- `item.<id>.cut.<cut_id>.total`, value `reading_minutes(BodyCut.total_words)`.

`flow/printed_body.py` builds a `Keyed` with those two numbers and the style's label text.
`flow/plan_assemble._stamp_numbers` leaves primitives that already carry numbers alone, and
`_candidate_keys` returns no keys at all for `group_id="tail"`: a tail that arrives unkeyed
stays unkeyed, so the critic's `number_unkeyed` refuses it. Text matching never decides a
printed figure.

### 6. The honest label and its settle rule

The label key is `labels.body_cut.tail` in `styles/magazine/words.json`:

```
"Printed {printed} of {total} min · the rest in Reader"
```

`labels.preview.tail` and the hard-coded sentence at `flow/column_items.py:365` are removed. No
Python module holds the words. The label primitive carries the item id and `group_id="tail"`,
so a tap opens the item version in the Reader from its start; exact resume stays out of scope
and the phrase names availability, not position.

Both figures are body-only and both are keyed by §5. A full cut prints no label. A cut whose
remainder is under one whole minute prints no label. The label's key and values are bound to
`PrintedBody.cut_id`.

The label is added after settle, so it can change fit. The composer uses a **ratchet**, not a
monotone-at-fixed-scale claim:

1. Let `B = (b1 < b2 < … < bN)` be the legal breaks at or before the editor end for one cut.
   Pass 0 starts at the editor end. `flow/cut_trace` stores the cap and refuses any fit
   candidate later than the current cap with `layout.cut.no_fit`.
2. Each re-compose may only keep or lower the cap: `E(p+1) <= E(p)`. The cap is never
   re-lengthened, including when a shorter head frees room.
3. The head number of an `at_break` feature is keyed from that pass's own cut body words;
   the label and its two numbers come from that pass's emitted atoms. No figure is taken
   from the previous pass. Editions with a cut re-compose only at the scale chosen in pass 0.
4. `cut_label_fingerprint = (cut_id, end_block, body_words, label_text, block_refs, scale,
   ledger_values)`. Accept on two consecutive equal fingerprints.
5. If the cap cannot move and the fingerprints still differ, refuse with
   `layout.cut.label_mismatch` naming both fingerprints and the pass count. Never print a
   stale figure.

**Proof and bound.** The cap takes values in the finite ordered set `B`, so it can strictly
decrease at most `N` times. Once it stops decreasing, the head number, the label text, the
tail's two keyed values and the emitted block refs are pure functions of the cap, the cut,
the facts, the fixed style scale and the settled atoms; the compose is deterministic and the
ties are ordered. The next pass therefore repeats the fingerprint, which is accepted. A
compose ends in at most `N + 1` passes (initial pass plus `N` re-composes), and never by
printing a number from an earlier pass. The head-shrink cycle in REREVIEW §2b is impossible
under this rule: after the end moves from B4 to B3, a fit attempt at B4 is refused instead of
reinstating the larger head. The falsifier test asserts exactly that sequence and the
`layout.cut.no_fit` reason.

The rejected alternatives are "label from the previous pass" (a stale figure is possible),
"pin the head to the stated length" (the paper would state minutes it did not print), and the
old "monotone at fixed scale" claim (`flow/column_items.py:399-416` makes head length ledger-derived,
so a shorter cut frees room for a later end). The ratchet wins because it needs only one cap
per cut in `flow/cut_trace` and no new product-wide rule.

### 7. Refusals and reason codes

Every new code gets a `reason_text` sentence and, where the paper claims it, a colophon label
in `words.json`, added in the same change. No reason is prose in Python. The item stays
a row when the editor refuses a cut; the reason names why.

| code | kind | case |
|---|---|---|
| `cut.full` | editor | A short or medium reading article prints whole. |
| `cut.at_break` | editor | A long article ends at the scored break the editor chose. |
| `room.medium_no_sitting` | room | A medium cannot be seated; it stays a row and the edition features fewer items. |
| `limit.cut.no_break` | limit | No legal break lies inside the window; no teaser is printed. |
| `limit.cut.length_untrusted` | limit | The stated length is an extraction artefact; no cut is priced. |
| `limit.cut.no_full_text` | limit | The source sent an excerpt or an unrecoverable body; the item is a notice or row. |
| `layout.cut.shortened` | layout | Fit used an earlier legal break; params name both breaks, the words, frame and `cut_id`. |
| `layout.cut.no_fit` | layout | No legal earlier break fits, or a later break was attempted; the arrangement tries another template or refuses. |
| `cut.at_non_break` | critic | A printed body ends at a block that is not a legal break. |
| `cut.two_authors` | critic | The frame end differs from the editor end without `layout.cut.shortened`; also names a lost, duplicated or out-of-order body ref. |
| `cut.label_mismatch` | critic | Label minutes disagree with the body-filtered atom counter for this frame. |
| `cut.teaser` | critic | A cut prints fewer words than the window minimum or ends after one paragraph. |
| `cut.no_record` | critic | A frame prints a cut body without a `PrintedBody` record. |

The `reasons.no_sentence` rule refuses a code with no sentence; the test names each code
above. The critic also refuses a lost block, a duplicated block and an out-of-order body.
`whole()` reads the prefix from the same `PrintedBody` and no longer rejects a legal cut.

### 8. Schema version and what stays out

`SCHEMA_VERSION` moves from `"4"` to `"5"`, and `SchemaVersion` gains `"5"`. The shape
change covers `Feature.cut`, `PagePlan.printed_bodies`, `CutRule`, `Style.body_cut`, the
removal of `Style.preview_paragraphs`, a v5 feature that forbids `mode="preview"`, and the
new `SectionRule.cut_kind`. The magazine style files move to schema 5 in the same change.
Editions are immutable; v4 editions stay as records. `flow/versions.py:14-22` refuses a
compose that mixes versions. Test fixtures that hard-code `"4"` are mechanical updates.

Out of scope: exact paragraph resume in the Reader; FormRoute, programme, recipe and
Ranking regulars; the Regular fingerprint and desk record; grammar-to-JSON; desk order,
art moves, CSS text shrink, filler, and new reader settings.

## Consequences

### Positive

- A reader sees a substantial article that reads to an edited ending and one honest label.
  A cut can span pages without a jump line, as the page kit already requires.
- One editor decision reaches the ledger, the renderer and the critic. The cut authorities
  collapse to `editor/cut.choose_cut`; the form gate stays a form gate. The complete consumer
  list in DESIGN §"Process audit" is the basis of this claim, not an assertion here.
- The scored-break fact produced today becomes a real consumer, with the image-tail defect
  fixed at the same time.
- Bylines, captions and repeats are excluded by one role filter, so the label and the facts
  counter cannot disagree on a valid `BodyBlock`.
- Every printed minute carries its own key from `PrintedBody`; text matching cannot invent one.

### Negative

- A long article ends before its source ends. The Reader holds the rest, from the top.
- The editor pass needs the style's cut rule; the editor no longer knows only the pool and
  the preset. About 134 `edit()` call sites, mostly tests, move to one style-loading helper.
- The final label depends on settled atoms. The ratchet may refuse an unstable paper instead
  of stating a figure it cannot prove.
- Reason codes, style labels, fixture versions and the critic's rule map move with the
  contracts.

### Neutral

- `Mode="preview"` remains a historical token for v4 records; no v5 feature emits or accepts it.
- `Preset.articles` remains an optional historical field; no v5 compose writes or reads it.

## Verification map

The revision-3 packet is
`harness-local/agent-workflow/evidence/bodycut-design/DESIGN.md`. CI proof uses tracked
minimal corpus extracts with provenance. The 15-minute case is derived from a real 14-minute
item; the 16-minute twin is a real captured item (`555249f7-…` in
`harness-local/corpus/measured/live-2026-11-16.json`, sha256
`933f75d1…509925`, version `2e9ad66b-…`), copied verbatim into a tracked extract. Both
provenance notes state their origin. Private full corpora skip when absent and stay as
evidence. The acceptance probe compares emitted blocks, editor cut, frame record, body-filtered
`printed_words_by_item`, keyed label numbers and text on A4 and phone. It runs the cut,
label-truth, identity, legality, single-counter and ratchet falsifiers as parametrized cases.
A reviewer who did not build the work reads A4 and phone pages from the same full corpus at
normal size before the task closes. No product code or test was changed by this draft.

## References

- EngineMap report §4 (seven authorities) and §10 (BodyCut seam)
- FoundationShots report §3 (124 of 13,067 words in the live lead)
- Real-route base cases: `harness-local/agent-workflow/evidence/paper-real-route-base/README.md`
- ADR-0088 amendment 10 §3 (scored breaks), amendment 12 (one printed-word counter)
- ADR-0102 (long-read pacing); page kit §5, §7.2
- `facts/{breaks,words}.py`, `contracts/{common,editorial,minutes,page_plan,rules,style,breaks}.py`,
  `editor/{constants,modes,desks,longread,signals}.py`,
  `flow/{preview_cut,settlement,pour,pieces,sections,book,plan,write}.py`,
  `critic/rules/{membership,ledger,__init__}.py`, `styles/magazine/{rules,words}.json`

## Acceptance conditions

The delta review of revision 3 approved it with changes. These conditions are part of
the decision. The build meets each one, and each has a named test or a grep check.

1. **Settle keeps cut numbers.** `Ledger.settle` reprices only keys of the form
   `item.<id>.printed` with no `.cut.` segment. Test: `test_cut_numbers_survive_settle`.
2. **One counter sees every block kind.** Primitives from unbreakable items carry
   `block_kind`, so the one counter counts in-place headings and quotes. Test:
   `test_one_counter_counts_in_place_headings_and_quotes`.
3. **No fit demotes; it never fails the day.** When no legal break fits after all
   arrangements, the feature becomes a row with the reason `room.cut_no_fit`, and the
   paper is composed again. Test: `test_no_fit_demotes_a_long_feature_to_a_row`.
4. **Pass bound.** A refused `no_fit` attempt is resolved inside its pass. Fingerprints
   come only from emitted pages. The bound is `N + 1` passes, and every pass emits a page.
5. **Pull quotes come from the printed body.** A pull quote comes only from blocks at or
   before `PrintedBody.end_block`. Test: `test_pull_quote_comes_from_printed_prefix`.
6. **One body figure.** For an `at_break` cut, the head and section labels state the
   same body minutes as the tail, keyed from that pass's `PrintedBody`. Test:
   `test_head_and_tail_state_the_same_body_minutes`.
7. **Every cut reason has a sentence.** Each of the 13 cut reason codes has a style
   sentence. Test: `test_every_cut_reason_has_a_style_sentence`.
8. **Schema 5 is complete.** The schema-5 bump updates every hard-coded `"4"` in
   `backend/tests` and the `curated/4` binding. Check: `rg '"4"' backend/tests`.
9. **The feature floor stays.** `can_feature` keeps a floor: `short_max_minutes` comes
   from `CutRule`. Tests: a 3-minute feature and a 2-minute row.
10. **v4 plans are untouched.** The cut rule does nothing on a v4 plan. Test:
    `test_v4_plan_has_no_cut_findings`.
11. **The audit is corrected.** The design's audit is corrected: the two stale lines are
    fixed, B is 33 entries, and the twin's best break is after block 25 at 1,395 words.
12. **Size ceilings hold.** `flow/column_items.py` stays within its ceiling: show the net line
    count, or move the stamping into a small new `flow/` module. Check: `make check-sizes`.

Source: `harness-local/agent-workflow/evidence/bodycut-design/DELTA-REVIEW.md`. The manager
confirmed D1 in the source code (`contracts/editorial.py:286-292`).

