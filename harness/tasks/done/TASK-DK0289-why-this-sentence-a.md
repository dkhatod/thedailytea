---
id: TASK-DK0289
title: "Why this sentence: a device states its selection"
owner: "Dhruv Khatod"
branch: ""
base: "b75966b32303b3d041199fd61761207f0eebb403"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A device — a pull quote, a figure, a margin note — records **why this one**, in the same structured form as a page break,
and the craft layer has the numbers it will need to set them. A design, not code.

## Non-goals

- Writing implementation code, changing the engine, or rebuilding artifacts.
- Choosing final typography. This names the tokens and the rule; M4 sets them.
- The banker. `repeat_cost` and absorption depend on it later.

## Definition

**Reading.** The owner asked whether pull quotes and numbers feel *curated* yet. They do not. What exists is legality, not
judgement: `quotation.QUOTE_WINDOW = (90, 190)` admits any verbatim sentence of that length, and the plan records
`quote.verbatim-sentence`, which asserts the sentence really is in the text. A figure is refused without context
(`figure.number-with-context`). Placement and charge are structured and tested. So the engine decides *where* and *what it
costs*, and never *why this sentence*.

**Assumptions.** (1) A quote's word count is not a reason; a reason names what the sentence does for the story. (2) The
craft layer's numbers belong to the stance (ADR-0071 §5: ten-step scale, 15px/1.5 body, justify above a 2.4in measure,
hanging punctuation, pictures on baselines), not to a stylesheet. (3) The surface is a renderer, not the product reader.

**Ambition.** Goal beyond the goal: the second glance is earned — a device prints because it carries something the body
cannot, and the plan can say what.

**Rewritten ask.** Propose, on paper: (i) a small closed vocabulary of **selection reasons** for each device kind, each
with what evidence in the text supports it and what would refute it; (ii) how a device that cannot state a reason is
refused rather than printed; (iii) the craft tokens a stance must carry for M4, with the range each may take and the one a
default stance should use; (iv) what the reader would see differently. Read `docs/adr/0071`, `docs/paper-north-star.md`,
`http://127.0.0.1:8852/directions-scale.html`, `quotation.py` and `devices.py` first.

**Falsifiers.**

1. Every proposed reason is decidable from the text the engine holds — no reason requires taste it cannot compute.
2. Each reason comes with a counterexample that must NOT qualify, so the vocabulary cannot degenerate into "any sentence".
3. The token list names a default for each, and every default is traceable to a direction sheet or the north star.
4. The proposal says what it does *not* decide (typography, absorption), so M4 cannot mistake a design for a decision.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read the four sources; record what each already decides.
2. Write the reason vocabulary with evidence and refutations; the refusal rule; the token list with ranges.
3. State the reader-visible difference and the open questions, as a note in the task's Artifacts.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

### Design note — *why this sentence* (designer pass, 2026-11-11)

A design. No code written, no engine file changed, nothing rebuilt. Sources are named per claim:
`docs/adr/0071-a-composition-stance-proposal.md` (§1, §5, §6, §7), `docs/paper-north-star.md`,
`docs/adr/0078-a-look-is-chosen-by-what-the-item-carries.md` (§4–§6), `backend/app/composition/intent/quotation.py`,
`backend/app/composition/intent/devices.py`, and the direction sheet at
`http://127.0.0.1:8852/directions-scale.html` (referred to below as **the sheet**; CSS figures are its own).
Two files the task file does not name turn out to own deliverable 3: `backend/app/composition/stance/
typography.py` and `stance_file.py` (see §7 and §10).

Measured numbers come from the four bound plans under `harness-local/slice/out/` (`long-read`, `synthetic`,
`sparse`, `image-heavy` → `contract-a4.json`), read through `quotation.ranked()` and `devices.justify()` with the
predicates defined in this note. Corpus size is small and stated with every number: **66 eligible quote
candidates** (37 / 13 / 2 / 14) and **6 justified figure candidates** (5 / 1 / 0 / 0). Every rate below is
"of eligible candidates in that artifact". This is an indication, not a proof; §9 records what would settle it.

---

#### 1. What the material already decides (so the note does not re-decide it)

| fact | where | what it means here |
|---|---|---|
| *Where* a device prints, and what it costs | `Device.height_px` (`devices.py:99`); cost charged by the page, not the device (`devices.py` module docstring); moved with its block (`vocabulary.py:197`, `test_a_balance_move_moves_the_picture_and_the_quote_with_their_block`) | placement and charge are settled. Nothing here touches them. |
| A quote is *legal* if it sits in 90–190 characters and is a whole sentence | `quotation.py:72` `QUOTE_WINDOW`, `quotation.py:204` `_fragment` | the window alone refuses 45 of 98 sentences in `long-read` (33 short, 12 long) and 26 of 52 in `image-heavy` (18 short, 8 long); fragments and split artefacts refuse the rest (measured tally) |
| Refused outright: the item's first sentence, a fragment | `quotation.py:73` `QUOTE_NEVER` | unchanged |
| Ordering inside the window: declarative, no colon/semicolon, not navigation, not the deck | `quotation.py:74-79`, `_QUOTE_RULES` | this is a **tie-break**, not a choice. `ranked()` sorts by `(penalties, document order)` (`quotation.py:262-311`) |
| A figure is the **first** number in block order whose clause has context | `devices.py:196` `figure()`, docstring *"the first number the shown blocks state"*; `justify()` `devices.py:176` | a scan, not a selection |
| A device prints with one `Reason` | `Device.reason` (`devices.py:95`), `Reason(kind, code, params)` (`intent/terms.py`) | the shape deliverable 2 must use |
| The register holds one row per spelling | `vocabulary.py:96-108` `Row.one(family, decision, code, kind, witness)`; family **H** = the device record, `vocabulary.py:327-345` | a new code needs a row, a class, and a resolvable witness |
| The stance is already code with a closed key set | `stance_file.py:48-59`: `type` / `measure` / `pages` / `devices` / `air`; `stances.py:45` `DEVICES` | deliverable 3 is a *diff against an existing file*, not a green field |
| The scale is validated for floor 10.5px, order, and grid | `typography.py:30` `FLOOR_PX`, `typography.py:290-350` `scale_errors` | **not** for whether a size is sensible for its job |
| The measure is validated for justify floor ≥0.5in, columns 1–6, characters 40–100 | `typography.py:357-390` `measure_errors` | 2.4in and 52–62 characters are data, not constants |
| No stance token exists for pull-quote size, statistic size, margin width, margin-note length, hanging punctuation, crops, picture baselines, or column stagger | absence in `stance_file.py:48-59` and `stances.py` | §7 is the list of what M4 must add |

---

#### 2. The admission test a reason must pass (this is how the vocabulary stays closed)

A claim about a sentence is only a **reason** if all three hold:

1. **Decidable from the text the engine holds** — the predicate reads only `MaterialProfile.prose`, `cuts`,
   the item's blocks, its title and deck, or the plan. No lexicon beyond the closed lists the module already
   keeps (`CONJUNCTIONS` `quotation.py:88`, `NAVIGATION_WORDS` `quotation.py:121`, `FIGURE_CONTEXT_WORDS`
   `devices.py:133`), no tense parser, no model.
2. **Non-vacuous** — it admits at least one candidate in a corpus where a device is expected.
3. **Selective** — it admits **≤50%** of eligible candidates on any corpus. A predicate that admits most of the
   window is a *label*, not a choice, and belongs in `params`, not in the vocabulary.

Test 3 is not decoration: it killed a reason I wanted. `speaks-first-person` (any first-person pronoun) admits
**43%** of eligible sentences in `long-read` and **64%** in `image-heavy` — Blackbird Spyplane writes in the
first person, so "the writer is present" is what most sentences do there. It is refuted by its own selectivity.
The surviving form requires a **particular** as well (§3, reason 3) and falls to 8% / 0% / 0% / 0%.

The same test is the answer to the task's falsifier 2: a reason cannot degenerate into "any sentence in the
window" because the vocabulary must publish its admit-rate and one counterexample, both checked by a test.

---

#### 3. Pull quote — five selection reasons

Ranked **first to last**, and the rank is part of the record. Within a rank the existing `QUOTE_PREFERENCE`
penalties still break ties (`quotation.py:74-79`), then document order. One comparator, widened key:
`(reason_rank, preference_penalties, position)`.

| # | reason | evidence in the text the engine holds | a counterexample that must NOT qualify | what would refute the reason | measured admits |
|---|---|---|---|---|---|
| 1 | `quotes-a-voice` — the sentence is an utterance the writer is quoting | a balanced inner quotation `“…”` or `‘…’` holding **≥6 words** (so `_fragment`'s balanced-quote rule already guarantees it closes) | `The latest bugbear is “AI successionism”, the belief that AIs should rule.` — a scare-quoted *term*, 2 words inside the marks. Measured: refused | a corpus where the quoted voices are all procedural boilerplate ("“We are excited to announce…”"); the reason would then select press-release copy. Suitability (`TASK-DK0250`) would have to catch it, not this reason | **3%** (1/37), 0%, 0%, 0% |
| 2 | `names-the-thing` — the sentence says what the story's own term **is** | a copula (`is/are/was/were/means/refers to/is called`) **and** a content word from the item's title, stop-words removed | `The meeting is at four o'clock in the morning.` — copular, no title term. Measured: refused | two ways. (i) titles made of stop-words or of the publication's own name — the title term would then match anything. (ii) **the match is a literal substring** (`squash`, the module's own comparison): the title's `states` does not match the sentence's `state courts`, so a title and a sentence that talk about one thing in two forms fail to meet. Refuted if the reason, run on real titles, selects nothing at all | **3%** (1/37), **15%** (2/13), 0%, 0% |
| 3 | `speaks-as-a-witness` — the writer is present **and** holds a particular | a first-person pronoun (`I, my, me, we, our, us` …) **and** a stated particular: a `NUMBER` with `has_substance` (`devices.py:120`), or a number word from a closed list (`one … twelve, dozen, hundred, thousand`) | `First off, I gotta say, embrace your twenties, friend, and don't underestimate the latitude they give you.` — first person, no particular. Measured: refused. (This is the sentence the engine pulls **today** from `image-heavy`.) | a diary where every first-person sentence also carries a measurement (minutes walked, hours waited) — the reason would then admit most of the window. Refuted if the sentences it selects do not read as the writer's own testimony | 8%, 0%, 0%, 0% |
| 4 | `states-the-turn` — the sentence holds the argument's hinge | a contrast marker (`but, yet, however, instead, rather, though, although, whereas`) **not** in token position 0 | `But critics fail to distinguish two different ideas.` — the marker opens the sentence, so it continues someone else's sentence (the existing `declarative` rule demotes it). Measured: refused | a writer who uses `but` as a drumbeat; then the reason fires on 14% of a corpus and reads as noise. Refuted if the pulled sentences in a golden stop being the ones a reader would quote | **14%** (5/37), 0%, 0%, **14%** (2/14) |
| 5 | `repeats-the-knot` — this is where the piece **states** a phrase it returns to | a 3-content-word sequence, in `content()` terms, that occurs in **≥2 blocks** of the item and is stated here for the first time; the phrase must not be made only of the title's own words | a phrase repeated because the item's boilerplate repeats it (`subscribe to read more`, a sponsor line) — refused by `NAVIGATION_WORDS` (`quotation.py:121`) and by the first-statement condition | the phrase is a coincidence of two-block overlap; with a 3-gram threshold, that is likely. Measure precision by reading the 8 phrases the rule selects in `long-read` | **22%** (8/37), 0%, 0%, **29%** (4/14) |

**Union: 49% / 15% / 0% / 36%.** On three of the four bound plans a reasoned quote exists; on `sparse` (2
eligible sentences, 0 reasons) it does not, and the device is refused. That is the honest shape of the rule, and
the north star already licenses it: *"a page may carry one device, and it must earn it. A quiet page with no
device is legal and sometimes right"* (`paper-north-star.md`, "What this document supersedes").

**What changes on today's pages.** The engine currently pulls a sentence on **4 of 4**: `long-read` (reasoned —
`repeats-the-knot`), `synthetic` (no reason), `sparse` (no reason), `image-heavy` (no reason — the sentence is
*"First off, I gotta say…”"*). Under the rule, the quote prints on **3 of 4** and the *sentence changes* on
`synthetic` and `image-heavy`, away from the sentence with no reason and toward one with one. That is the whole
editorial claim of this note, and it is measured, not asserted.

**The reason travels as `params`, not as a code.** Precedent is in the module itself: `meaning()`
(`devices.py:160`) and `justify()` (`devices.py:176`) already return a closed `why` vocabulary
(`unit-with-clause`, `noun-with-clause`, `clause-with-noun`, `no-meaning`, `parenthetical`, `year-alone`,
`no-context`) carried in `params.why`, with four register rows total. Five reasons × three devices as *codes*
would add fifteen rows and fifteen witnesses for one behaviour. So:

```json
{"kind": "device", "code": "quote.reason",
 "params": {"reason": "repeats-the-knot",
            "evidence": {"phrase": "perfect stillness", "blocks": [3, 11]},
            "block": 8, "chars": 144, "verbatim": true}}
```

---

#### 4. Figure / statistic — seven selection reasons

The device is called a figure and rendered as a statistic; the reason vocabulary is about **which number the
story thinks with**. Ranked first to last.

| # | reason | evidence in the text the engine holds | a counterexample that must NOT qualify | what would refute the reason | measured |
|---|---|---|---|---|---|
| 1 | `derived-from-the-plan` — the paper counted it, from its own ledger | a field of the plan: `accounting.<kind>.{source,printed,excluded}` summed, `held` rows, pages, stories (`contract-a4.json` keys); the source line prints the field's name | the *proportion* the Ledger study prints in a label ("the tallest page is 88% full") — an average the paper computed, which is a statistic about the paper, not a count the plan states. Refused | a reader cannot tell a derived number from an invented one: then the source line ("derived · the paper can count", sheet) is not enough and the reason must be withdrawn | not applicable to item text: **the only reason available to the Ledger stance, whose signature device (ADR-0071 §1, "the count") has no path through `devices.figure()` at all today** |
| 2 | `says-it-out-loud` — a person in the story said this number | the `NUMBER` match lies inside a balanced quotation span of ≥6 words, tested against the **paragraph** (`Cut.text`, the text the engine already holds) and not the sentence | `He said the route was “number 15”.` — a name, not a quantity: refused by `has_substance` (`devices.py:120`, one digit) | the utterance's closing mark falls outside the sentence the splitter returns, so a sentence-level test cannot see it. **Measured both ways:** sentence-level **0/5** and 0/1 (in `long-read` the number is `$5 million` inside `“There was no sense of, ‘I'm going to make $5 million…’`, whose closing `”` sits in a later sentence — one `“`, no `”`); paragraph-level **2/5 (40%)**, which is the form proposed. The boundary is real: the quote side already refuses such a slice on `_fragment`'s `open-quote` (`quotation.py:204`), and the figure side has no span test at all | 2/5 (40%, paragraph-level), 0/1 |
| 3 | `the-largest-quantity-in-the-item` — the story's biggest stated number is its size | the match's magnitude (digits × `k/million/billion/bn`) is ≥ every other substantial number in the item's prose | a background total larger than the story's own figure (a `$2 billion` market in a story about a `$5 million` payout) | a corpus where the largest number is routinely background; measure how often the largest number is the one the sheet's hand-made statistics chose | would pick `5 million` on `long-read` — **the same value the engine prints today, now for a stated reason** |
| 4 | `states-a-share` — a rate, not a count | the token carries `%` or `percent` | `The discount is 50%.` — under the existing six-word clause rule (`justify()`, `devices.py:176`). Measured: refused | a paper whose material is all percentages (a markets page): the reason stops distinguishing | 0/5, 0/1 |
| 5 | `states-a-change` — the number moved | a verb of change in the clause (`lost, gained, rose, fell, grew, dropped, jumped, doubled, tripled, cut, increased, decreased`) | a static count with a change verb elsewhere in the sentence (`The report, released after the number fell, counts 412 pages`) — needs the verb's object to be the number, which this predicate does **not** check. Weaker than it looks | a corpus where the change verb is about something else in the clause; the `report…number fell` counterexample above is the standing risk | 0/5, **1/1** |
| 6 | `compares-two-quantities` | a comparative marker (`more than, fewer than, less than, up from, down from, compared with/to, twice, half, double, than`) **and** a second substantial number in the clause | `Between 2019 and 2020, 412 people were moved.` — two numbers, no comparison. Refused | the marker is a preposition in the clause (`less than a mile from the 412 pages`), which the predicate cannot separate from a comparison | **1/5**, 0/1 — the one admit in `long-read` is `$150` (an airfare), which an editor would not want at 58px. The weakest reason that actually fires |
| 7 | `headline-number` — the number the story's own title or deck promises | a `NUMBER` match in the title or the deck text | a year in the title ("2026 in review") — refused by `justify()`'s `year-alone` (`devices.py:176`) | it never fires. **Measured: 0 of 6** candidates across the four artifacts, because no title or deck in this material states a digit. Keep it, but do not claim it works |
| — | *(existing)* `number-with-context` | the legality facts — `has_substance`, `justify`, `meaning` | — | — | 6 candidates justified of 4 corpora's paragraphs |

**Starvation check.** Today a figure prints on 2 of 3 plans that have a justified candidate (`long-read`,
`synthetic`); with the vocabulary it still prints on both — the reasons do not starve the device. What they
change is the *reason the record states*, and on `long-read` the `$150` airfare that `compares-two-quantities`
admits is exactly why the rank order in the table matters: reasons 1–3 must outrank 6.

**A gap this note found, which the task did not ask about:** the sheet's own statistic — *"412 pages the
department published as a summary…"* — **cannot print today**. `FIGURE_CONTEXT_WORDS` (`devices.py:133`) holds
`people, minutes, hours, days, years, dollars, states…` and not `pages`, and `meaning()` returns `no-meaning`;
`justify()` returns `no-context`. Two independent refusals on the reference's own example. Either the context
list is widened (a closed list is fine; it is a data edit with a test) or the sheet's statistic is evidence that
the list is too narrow. This note does not decide which.

---

#### 5. Margin note — three selection reasons (proposed; no device exists)

`devices.py` has `figure()` and `quote()` and nothing else; `stances.py:45` registers `margin_note` as a device a
paper may print, and no selector fills it. So these three are the register's `proposed` class
(`vocabulary.py:47`), and the note cannot be tested. What is decidable is stated with its dependency named.

| # | reason | evidence the engine holds | a counterexample that must NOT qualify | what would refute it |
|---|---|---|---|---|
| 1 | `counts-what-the-item-states` — the note tallies quantities the story states, grouped by their noun (the sheet's *"3 egrets, 1 train, 11 minutes"*) | ≥2 `NUMBER` matches with `has_substance` and a context noun in the item's prose; the note's text is built from the `(value, noun)` pairs `meaning()` already returns | a tally of the **item's structure** (paragraphs, sentences, words, minutes-to-read) — a property of the text, not of the subject. Refused: the count must come from the prose's own numbers, not from the segmenter's counts | a story with three unrelated numbers produces a note that reads like a random sample. Refuted if a reader cannot tell what the three things have in common |
| 2 | `says-why-the-page-leads` — the note renders the plan's own lead reason (the sheet's *"We put this first because it is the only piece today that asks you to stop doing something."*) | the plan's `lead.reason` / `lead.overridden` record (`contract-a4.json`: `{kind: source, code: sequence, params: {…}}`, overridden `most-paragraphs`) | a note on a page whose role is `reading` — a continuation has no lead to explain, so the note would claim one. Refused by the page's role | **dependency: printing `params` as English needs a closed phrasing table, one template per code.** ADR-0071 §7 forbids an invented reason, so the note's text must be a rendering of a structured reason and never free prose. If no phrasing table is built, this reason cannot print and must be dropped |
| 3 | `carries-what-the-furniture-drops` — the margin holds a field the layout has no slot for | an item field that exists and is **not** consumed by the page's printed furniture (byline, `when`, read-minutes) | repeating a byline the page already prints under the head — refused because the furniture consumed it. That check is what makes the reason a choice instead of a duplicate | furniture changes and the note becomes a duplicate nobody sees. Refuted if a reviewer finds the same fact twice on one page |

---

#### 6. What I dropped, and why (an honest smaller vocabulary)

| dropped | why |
|---|---|
| **first-person alone** | failed the selectivity test: 43% of eligible sentences in `long-read`, 64% in `image-heavy`. Survives only in the narrower form `speaks-as-a-witness` (with a particular) at 8% / 0% |
| **`states-the-standing-claim`** (the sentence that argues in the present tense while the piece narrates in the past) — this is the only reason I found that reaches the sheet's **Broadside** quote, *"…their perfect stillness casts a spell."* | it needs a verb lexicon to know a tense, and this engine's "understanding" is explicitly token-level (`quotation.py:63` — *"Splitting on these is the whole of the 'understanding'"*). Undecidable here, so dropped, and the Broadside reference quote is therefore **refused** by this vocabulary |
| **`names-a-place`** (a proper noun the item returns to) | capi­talisation is the only signal available, and it fires on every sentence-initial word and on the publication's own name. Not selective, not falsifiable in a way that would change the design |
| **the last sentence of the piece** (the writer's chosen close) | it fits ~every item, so as a sole reason it degenerates into "any sentence in the window" — the exact failure the task names. Dropped |
| **the figure's own clause as a quote** (`turns-on-a-quantity`) | measured 0–8%, and the collision rule already exists: a quote may not take the block the page's statistic claims (`quote.block-claimed`, `vocabulary.py` growth row; `devices.quote()` `devices.py:250`). Printing the statistic's clause twice is the one repeat the `Device.repeats` docstring (`devices.py:90-96`) says emphasis may not do |
| **`speaks-first-person` as a *preference*** rather than a reason | it is now evidence *inside* `speaks-as-a-witness`, not a rank of its own |

**The reference quotes, tested against the vocabulary** (the sheet's own four, run through the predicates):

| direction | the sheet's quote | reaches |
|---|---|---|
| Broadside | "It's rare that you won't catch a white egret or two in the reeds…" | **none** — refused (§6, present-tense claim dropped) |
| Ledger | "Nothing was cut. Three stories were held, and the ledger prints why." | **none, and it must be none**: this is the *paper's* sentence, not a source sentence. ADR-0071 §7 — *"No invented caption, deck, statistic, quote or reason."* The study is evidence about a look, never about a composer (`paper-north-star.md`, "The visual reference index") |
| Field Notes | "Eleven minutes each way, subtracted from a queue I had not noticed I was standing in." | `speaks-as-a-witness` ("eleven minutes") |
| Spread | "Nobody sat still, and we were there to be seen declining to." | **none** — first person with no particular |

One of four is reachable. That is the cost of decidability and it should be said out loud: **a vocabulary the
engine can compute is narrower than a designer's taste, and the reference is a reference, not a template.**

---

#### 7. The refusal rule (deliverable 2)

A device that cannot state a reason is refused, in the shape the engine already uses for
`figure.withheld` / `no-quotable-sentence` / `look.unmet` — `Device(used=False, reason=Reason(...))`, frozen on
the placement rather than recomputed later (ADR-0078 §4's lesson), and the banker then takes its next banker
(`paper-stance-build.md`, "The banker's catalogue": pull quote → statistic → margin note → subhead → wider
measure → shorter page → air with a reason).

**One code, not three:**

```json
{"kind": "device", "code": "device.unearned",
 "params": {"device": "pull_quote",
            "considered": 12,
            "reasons": {"states-the-turn": 0, "repeats-the-knot": 0},
            "refused": {"first-sentence": 1, "short": 6, "long": 2}}}
```

`params.reasons` is the tally of reasons actually tested (all zero, or the reason that was found but whose
candidate the page could not take), and `params.refused` is the existing `ranked()` tally
(`quotation.py:262-311`) so the two answers — *nothing legal* and *nothing earned* — stay distinguishable.

It does **not** replace the existing refusals; they answer different questions, and the register's rule is one
row per spelling (`vocabulary.py:31`):

| code | the question it answers | status |
|---|---|---|
| `no-quotable-sentence` | is there any legal sentence at all? (`quotation.py:314`) | kept, family H, EXERCISED |
| `figure.withheld` / `figure.no-number-in-source` | is there a printable number at all? (`devices.py:196-249`) | kept |
| `quote.block-claimed` | legal and earned, but the page's statistic already claimed the paragraph | kept |
| **`device.unearned`** | **legal, and none of them states a reason** | **new** |

**Register rows** (`vocabulary_growth.py`, the "H · devices the tree grew after S2" block):

| row | code | class | witness |
|---|---|---|---|
| 1 | `device.unearned` | `EXERCISED` | `test_a_device_that_cannot_state_a_reason_is_refused` (asserts the params carry both tallies and that nothing printed) |
| 2 | `quote.reason` | `EXERCISED` | `test_a_pulled_sentence_records_which_reason_it_states` |
| 3 | `figure.reason` | `EXERCISED` | `test_a_lifted_number_records_which_reason_it_states` |
| 4 | `note.reason` | `PROPOSED` | `counterexample: a plan whose margin note printed` — the device does not exist |

**Cost, stated plainly.** `quote.verbatim-sentence` (`vocabulary.py:335`, `OBSERVED` — its witness is
`bound: long-read/contract-a4.json`) and `figure.number-with-context` (`vocabulary.py:327`) are **retired as
codes** and become `params` facts (`verbatim: true`, `with_context: "quantity-with-clause"`), because two
spellings for one fact is the defect ADR-0078 §6 exists to remove: *"One author for eligibility."* The bound
artifacts must be regenerated, the two rows move to `HISTORICAL` with a witness naming this task, and the
replacements start at `EXERCISED`, not `OBSERVED`, until a new plan is bound. **Alternative, less reversible in
the other direction and not chosen:** keep both codes and add `params.selection` — no artifact rebind, but the
code would keep claiming legality while the choice sat beside it.

---

#### 8. Craft tokens a stance must carry for M4 (deliverable 3)

The stance already exists as a file format (`stance_file.py:48-59`) and a type (`stances.py`). Everything below
is either a **range to add to an existing key** (the key exists, the validator only checks floor/order/grid) or a
**new key**. Defaults are the value a first stance should use.

**8a. Ten-step scale, existing keys `type.*_px` — ranges, from the sheet's own extremes.**

| step | range | default | source |
|---|---|---|---|
| `caption_px` | 10.5–11.5 | **10.5** | `FLOOR_PX` `typography.py:30`; sheet `.sp .cap{10.5px}`. 11.5 is the top because the sheet's only 11.5px text is the margin note (`.fn .note`), the largest thing it sets below body. The sheet's 9.5px labels (`.stat .u`, `.fn .note b`, `.sg .row b`) are **below the floor** and are refused — north star principle 7 is a product requirement, the sheet is artistic direction |
| `brief_px` | 13–13.5 | **13.5** | sheet `.ld .sub{13.5}`, `.sg .body{13.5}`; `STUDY_PX` `typography.py:56`. The sheet's 12.5px tables (`.ld table`) are off-scale → set at `brief` |
| `body_px` | 13.5–16 | **15** | ADR-0071 §5; sheet `.body{15px/1.5}`; Signal 13.5. **The disagreement resolves by rule, not taste:** the sheet sets Signal's 13.5px **ragged** (`text-align:left`) in three columns, so *a body below 15 must sit under the 2.4in justify floor and set ragged* — `body_px` and `justify_floor_in` are one check, not two |
| `deck_px` | 17–18 | **18** | ADR-0071 §5; sheet `.bd .deck{18}` |
| `second_px` | 22–24 | **24** | ADR-0071 §5; sheet `.bd .band{24}`, `.pull{24}` |
| `section_px` | 28–30 | **30** | ADR-0071 §5 |
| `title_px` | 40–46 | **46** | ADR-0071 §5; sheet Field Notes `46`, Ledger `40`, Spread `66` (a feature opener → `feature_px`) |
| `feature_px` | 60–68 | **68** | ADR-0071 §5; sheet Spread `66` |
| `display_px` | 98–104 | **104** | ADR-0071 §5; sheet Broadside `104`, Signal `98` |
| `turn_px` | 104–112 | **112** | ADR-0071 §5 |

**8b. Body and measure, existing keys.**

| token | range | default | source |
|---|---|---|---|
| body leading | 1.4–1.6, snapped to the 2.5px grid (`typography.py:36`, `derive_leading`) | **1.5** | ADR-0071 §5; `TARGET_LEADING` `typography.py:71` (0.86 for display → 1.50 for body) |
| `justify_floor_in` | 2.0–3.0 | **2.4** | ADR-0071 §5 ("justify only above 2.4in"); `measure_errors` floor ≥0.5in is a fence, not a range |
| `characters` | 45–75 | **52–62** | ADR-0071 §5; `measure_errors` fence 40–100. North star: *"52–62 characters are one study's measurements"* — a default, not a law |
| `columns_body` | 1–4 | **2, 3, 4** | north star, "What varies": measure 2–4 columns; `Measure` fence 1–6 |

**8c. New keys — the craft layer's device and page numbers (`TABLE_KEYS`/`TYPE_KEYS` gain them, `stance_file.py:56-59`).**

Ranges written as ± around a single number are **this note's judgement** (a stance must be able to differ a little
without becoming another design); where a range is quoted from a source, the row says so. §11 item 2 records the
consequence: the sheet supplies the defaults, never the ranges.

| token | range | default | source |
|---|---|---|---|
| `pull_quote_px` | 1.4×–1.8× body (21–27 at 15) | **24 = 1.6× body = the `second` step** | ADR-0071 §5 ("1.6× body"); sheet `.pull{24px/1.24}` |
| pull-quote leading | 1.2–1.28 | **1.25** (the grid's answer for 24px at the `second` target) | sheet `.pull{1.24}`; `TARGET_LEADING.second = 1.20` → `derive_leading` gives 12 rows = 30px = 1.25 |
| `pull_quote_rules` | none / spanning | **spanning, 2px above and 1px below** | sheet `.bd .pull`, `.sp .pull` (both spanning); Ledger and Field Notes set it rule-less, so it is a stance choice |
| `pull_quote_source` | none / line | **line, at `caption` (10.5), uppercase, 0.2em tracking** | sheet `.pull .src` (10px — below floor, raised to `caption`); ADR-0071 §5's hanging quotation mark on a pull quote |
| `statistic_px` | 44–120, snapped to the grid | **58** | ADR-0071 §5 ("44–120px with their clause and a source line"); sheet `.stat .v{58}`; Signal `120` |
| `statistic_clause` | must be a scale step | **`brief` 13.5** | sheet `.stat .l{13px}` is off-scale → the `brief` step (`STEP_USE`: "one-line summaries") |
| `statistic_source` | required | **`caption` 10.5, uppercase; text is the reason's own label — `stated` or `derived`** | sheet `.stat .u` *"figure · stated in the story"* / *"derived · the paper can count"*; ADR-0071 §5 "and a source line" |
| `margin_note_px` | {`brief` 13.5, `body` 15} | **`brief`** (the sheet's 11.5px italic is off-scale) | ADR-0071 §5 ("a margin note (4–6 lines)"); sheet `.fn .note{11.5px}` |
| `margin_note_lines` | 4–6 | **5** | ADR-0071 §5; banker cost +4..+6 rows (`paper-stance-build.md`) |
| `margin_width` | 0.18–0.24 of the measure | **0.21** (168/794 on the sheet's A4) | sheet `.fn .body{26px 1fr 168px}` |
| `crops` | a role → ratio table; every ratio's height must be a whole number of baseline rows at the stance's column width | **plate 3:2, cover 1:1, video 16:9, portrait 4:5, band 21:9** | ADR-0071 §5; sheet `.fn .vig{4:5}`, `.sp .plate` |
| `picture_baseline` | on (no other value is offered) | **on** — top and bottom on baselines, whole columns only, caption inside the picture's block | ADR-0071 §5; north star principle 7; sheet `.sp .cap` (credit right-aligned, in the block) |
| `column_stagger_lines` | 3–6 | **4** | ADR-0071 §5 ("column ends stagger by 3–6 lines") |
| `hanging_punctuation` | on / off | **on wherever the column is justified** | ADR-0071 §5; sheet `hanging-punctuation:always` on `.body` and `.pull`. **M4 note:** `hanging-punctuation` is a Safari-only property; the real implementation is a negative text-indent or a margin on the mark. The token is the *decision*, not the CSS |

**Where the directions disagree with each other, and what I chose.**

1. **Body 15 vs 13.5.** Resolved by a rule, not a vote: below the 2.4in justify floor the sheet already sets ragged, so a stance may set `body_px` down to 13.5 *only* when its narrowest column is under the floor. Both directions survive; the reader's floor (north star principle 7) is untouched.
2. **Statistic 58 vs 120.** I could **not** resolve this and did not invent a rule. A "the statistic may not exceed the page's own display step" check would refuse the sheet's Signal page (display 98, statistic 120), and Signal is the reference. `statistic_px` therefore stays a free range with the page-level constraint left open (§10).
3. **Title 40 vs 46, display 98 vs 104.** Ranges settle them; the default is the larger, because the ADR's ten-step values and the sheet's larger direction agree, and the north star's *"a strong image is small or absent"* discipline should not be traded for a smaller head.
4. **The sheet's 9.5px labels vs the 10.5px floor.** The floor wins, and this is the one place where the artistic direction loses to a product requirement (north star, "Decisions, experiments and open questions").
5. **Off-scale sizes in the sheet** — 9.5, 11.5, 12.5, 13, 40 (Ledger title, in range), 66 (in range), 98 (in range), 120 — are either brought onto the scale or refused, because `STEP_NAMES` is closed (`typography.py:40`) and a stance that silently accepts a size the scale cannot place makes every page's row count a guess (`typography.py` module docstring).

**Two rows above are not typography and must not be read as it:** `statistic_source` and `pull_quote_source`
are *labels* — reader-visible text that says where the number or the sentence came from. ADR-0071 §7 requires
every strange thing on a page to have a reason the reader can open; the source line is that reason's visible
edge.

---

#### 9. What the reader would see differently (deliverable 4)

The page stops pulling a sentence because it fits and starts pulling one because the piece turns there: on the four
bound plans the engine pulls four quotes today and one of them is *"First off, I gotta say, embrace your twenties,
friend"*, while under this rule it pulls three and every one of them can be named in a ledger line an editor would
accept ("the piece states 'perfect stillness' here and returns to it in block 11"). A statistic prints because the
story told it to — the largest number the piece states, or the number a person said out loud, or a count the paper
itself can stand behind — and each carries the source line that says which. And a page whose material has no
argument in it goes quiet instead of loud, because a device that cannot say why does not print, and the paper
spends the space on a margin note, a wider measure, or air with a stated reason instead.

---

#### 10. What this design does **not** decide

1. **Final typography.** §8 gives ranges and defaults; M4 sets the values, and the ten-step scale stays the arbiter.
2. **Absorption.** Whether a pull quote absorbs the rows it came from is the banker's arithmetic (`paper-stance-build.md`: "+5..+9 (adds) − rows absorbed"), and the banker is not built. `repeat_cost` is explicitly out of scope in the task's non-goals.
3. **The phrasing of a margin note in the paper's voice.** `says-why-the-page-leads` needs a closed template table, one per reason code. Without it the reason cannot print (ADR-0071 §7) and should be dropped. Not decided here.
4. **Whether the critic's `statless` means "no number where the material states one" or "no number where the material states one with a reason"** (ADR-0071 §6). The second is required if the figure's refusal rule is real, and changing it moves a critic term, which is a decision for the owner.
5. **The 50% selectivity threshold in §2.** It is the number that dropped first-person; it is a judgement, and the owner should agree it before it becomes a test.
6. **The knot's parameters** — 3 content words, ≥2 blocks, first statement. Tuned on 66 eligible sentences across four plans; too small to be evidence, and a 3-gram is a coincidence-prone threshold.
7. **Which device wins a contested paragraph.** `quote.block-claimed` already refuses the quote when the statistic claims the block; the reason vocabulary makes the quote a stronger claim, so the tie may now deserve the opposite answer. Not decided, because it is the banker's.
8. **Whether `derived-from-the-plan` may print on a page whose role is not the close or the front.** Ledger's stance exists to print counts, and a count derived from the plan is a fact about the paper, not the news. Where it may appear is a stance decision (§8's `pages.allowed`), not a device decision.

**Falsifiers, as the task requires each reason to have one.** Run each proposed predicate over the four bound
plans plus any golden, and refuse the reason if (a) it admits 0 candidates on every corpus, (b) it admits more
than 50% of eligible candidates on one, or (c) its stated counterexample string passes. What that test produced
here, in full: `speaks-first-person` failed (b) at 43–64% and was replaced by its narrower form; `says-it-out-loud`
failed (a) on a sentence-level span (0/5) and passes when the span is tested against the paragraph (2/5, 40%),
so the paragraph is the unit it must be written against; `names-the-thing`'s counterexample pair showed that its
title match is literal, so a title and its sentence can miss each other by an inflection (the other three
counterexample pairs — `states-the-turn`, `quotes-a-voice`, and `names-the-thing`'s refusal case — behaved as
stated). The margin-note reasons in §5 have **no** measurement, because the device does not exist.

---

#### 11. Where this task file asks for something the material cannot support

1. **"the craft tokens a stance must carry"** is not a green field: `backend/app/composition/stance/` already
   owns the stance as code and as TOML (`stance_file.py`, `stances.py`, `typography.py`), with a closed key set and
   a validator. The task file names ADR-0071 §5 and the direction sheet as the source of those numbers and does
   not name the module that would hold them, so a reader of the task could believe the tokens are unwritten. They
   are partly written (`STUDY_PX`, `TARGET_LEADING`, `Measure`, `FLOOR_PX`, `BASELINE_PX`); §8 is a diff against
   that file, and says which keys exist and which are new.
2. **"range" cannot be quoted from the direction sheet.** The sheet is five fixed sheets; it contains no ranges.
   Every range in §8 is synthesised from (i) the sheet's extremes across the five directions, (ii) the ADR's
   numbers, (iii) the 2.5px grid. Falsifier 3 of the task ("every default is traceable to a direction sheet or the
   north star") holds for the defaults, which are the sheet's or the ADR's own values; it cannot hold for the
   ranges. The north star itself says why: *"104px and 52–62 characters are one study's measurements … not treated
   as universal requirements."*
3. **Two of the sheet's numbers are not representable at all**: 9.5px is below the reading floor, and 120px is
   above the scale's top step (112). The first is refused by a product requirement, the second is allowed only
   because ADR-0071 §5 gives statistics a range outside the scale. The task's assumption (2) treats the craft
   layer as one thing; it is two — a closed ten-step scale, and a statistic that is deliberately off it.
4. **"a closed vocabulary of selection reasons" for a margin note cannot be decidable while the device does not
   exist.** There is no `note()` in `devices.py`, no renderer, and no test; §5's three reasons are the register's
   `proposed` class and their witnesses are counterexamples, not code. The deliverable is real as a *design*; it
   cannot be falsified as the task's evidence plan asks until the device is built.
5. **One of the five reference quotes cannot be a quote at all** — the Ledger's *"Nothing was cut. Three stories
   were held, and the ledger prints why."* is the paper's own sentence, and ADR-0071 §7 forbids an invented quote.
   So "the five directions" supply four testable reference quotes, not five, and the sheet's Ledger page is
   evidence about a look rather than about a composer (north star, "The visual reference index").
6. **The sheet is not in the tree.** `http://127.0.0.1:8852/directions-scale.html` is served from the owner's
   machine; `docs/studies/` does not contain it (searched). Every sheet citation in this note is therefore to a
   file that a reviewer cannot open from the repository, which weakens the evidence for anyone but the owner. If
   this note's token table is to be reviewed by anyone else, the sheet should be captured into `docs/studies/`.

**Reproduction.** The four plans are read with `quotation.ranked()` and `devices.justify()`; the predicates are the
ones stated in §3 and §4 verbatim, applied to `pages[].passages[].texts[]` of each plan. The measurement was a
throwaway script — no repository file was created or changed — and the counts above are its output. If the
vocabulary is accepted, the first implementation task should re-measure with the predicates as *code* and put the
counts in a test, so the admit-rates become the evidence rather than this paragraph.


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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
