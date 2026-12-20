# ADR-0100: a section is a record a paper owns

> **Implementation notice (2026-12-12):** The routes and migration numbers below are design history. Desk and treatment shipped in revisions 27 and 28, not 21 and 22. [Section defaults](0100-amendment-01-a-section-is-a-row-with-its-price.md) are style rows. [Reader choices](0138-a-reader-states-a-sections-room-hiding-and-order.md) use `profile_desks` (revision 33), not `profiles.desks`. See [GET and PUT /v1/profiles/{profile_id}/desks](../../backend/app/api/v1/paper_desks.py), not the proposed sections API.

- **Status:** accepted (owner decision 56, 24 November 2026); code starts in r12
- **Date:** 2026-11-24
- **Deciders:** owner (decisions 49 and 52-55, 24 November 2026); draft by the Desk98 lane for OakNova
- **Related:** ADR-0092 (an edition is a sequence of desks), ADR-0097 (a source states a shape),
  ADR-0088 amendment 10 §6c-§6d, ADR-0093 (an item is a kind over facets);
  `docs/curated-edition-design.md` §13, §14; `docs/mockups/curated-edition/settings-v5.html`;
  migrations `0021_profile_source_desk`, `0022_profile_source_treatment`
- **Doc tier:** `gated`. See §8. No implementation may land before this ADR is accepted and merged.

## Context

Today the six desks are code. `editor/desks.py:12` states the closed tuple `DESK_IDS`
(`news`, `local`, `watching`, `listening`, `long_reads`, `more`). `editor/desks.py:13` routes
every item through one hard-coded ladder. `editor/desk_plan.py:42` states each desk's name and
form as `DESK_META`. `editor/desk_plan.py:52` states which desks cost reading minutes as
`READING_DESKS = ("news", "long_reads")`. A seventh desk needs an edit in both files and a new
reason path. No reader can make one.

The owner decided a desk is something a reader creates (decision 52). The reader's word is
**Section**. Records are per paper. A reader has several papers, so one record cannot serve
them all. The owner also decided the claim rule (53), the size rule (54) and the item choice
(55). `docs/mockups/curated-edition/settings-v5.html` is the target settings UI: it draws the
section sheet, the add-a-section flow, the per-source move and the per-source treatment.

What the product holds today, and what this ADR must keep:

- **A per-paper source move exists.** `profile_sources.desk` (migration 0021) is the reader's
  move of one source to a desk in one paper. It reaches the editor as
  `Edition.source_desks` and emits `{kind: "desk", code: "desk.stated", params: {desk}}`.
- **A per-paper treatment exists.** `profile_sources.treatment` (migration 0022) is
  `always_feature`, `list_only` or `NULL` (`editor/treatment.py:1`). This ADR does not change it.
- **A per-paper settings document exists.** `profiles.layout` is JSONB with a generated
  `layout_schema` integer (`migrations/0001:244`). `core/papers.py:1` states the pattern: a
  preset is copied into each paper as user-owned JSON and then edited independently.
- **The form is the only thing flow reads from a desk.** `flow/deskflow.py:45` prints a desk by
  `desk.format`, and `flow/deskflow.py:322` maps the form to a section order. Flow reads no name,
  no rule and no number of items from the record.
- **The facts carry no shape yet.** `contracts/facts.py:155` has `kind` and no shape field.
  ADR-0097's `payload.shape` is accepted, and not built. The shape step of this ladder is
  therefore empty at first.

## Decision

### 1. A desk is a record

A paper holds an ordered list of desk records. A record states these fields.

| field | type | what it decides | may it be empty? |
|---|---|---|---|
| `id` | string, a slug | the `desk_id` in the plan, the ledger and every reason | no |
| `name` | string | the printed name of the section | no |
| `rule.kinds` | list of item kinds | the kinds this record claims | yes |
| `rule.shapes` | list of ADR-0097 shapes | the shapes this record claims | yes |
| `rule.length_min_minutes` | integer or `null` | the least stated length this record claims | yes |
| `rule.sources` | list of source ids | the sources the reader chose for it | yes |
| `rule.bundle` | string or `null` | the one bundle the reader chose for it | yes |
| `rule.everything` | `true` or absent | this record claims every item no other record claimed | no (absent) |
| `format` | one of the five form names | how the section prints | no |
| `position` | integer | where the section prints in the paper | no |
| `hidden` | `true` or absent | the reader hid this section | no |

The five form names are closed, and they are code: `feature`, `briefing`, `agenda`,
`watch_grid`, `digest` (`contracts/editorial.py:412`). A record names one of them. It states no
template, no block, no size and no type. Rejected: a record that carries its own form as a
template. The style owns templates (§14.8), and data must not reach the composer.

**A record may not do these things.**

- It may not name a form outside the five, a kind outside `ItemKind`, or a shape outside
  ADR-0097 §2.
- It may not claim a source's treatment. `always_feature` and `list_only` stay on the paper's
  link to the source, and they decide how an item prints, not where it goes.
- It may not state a room weight, a minute count, a page count, a pixel size or a colour. Room
  is the reader's per-paper data (`Edition.desk_rooms`), and §14.4 keeps the arithmetic.
- It may not state the lead rule, the pairing rule, the rundown row count or the notice count.
- It may not carry prose, a reason, or an expression. The rule vocabulary is closed.
- It may not be added by a plugin (ADR-0092 §10). A plugin states kinds, shapes and facts.

### 2. Claim precedence is by specificity

The owner decided this (decision 53). One item belongs to one record. The ladder runs in this
order. Each step emits one structured reason `{kind, code, params}`.

| step | claim | reason | today |
|---|---|---|---|
| 1 | a source the reader moved to a section in this paper | `{kind: "desk", code: "desk.stated", params: {desk}}` | `editor/desks.py::desk_for` |
| 2 | a record that names chosen sources, and holds this item's source | `{kind: "desk", code: "desk.sources", params: {desk, source}}` | none |
| 3 | a record that names one bundle, and holds this item's bundle | `{kind: "desk", code: "desk.bundle", params: {desk, bundle}}` | none |
| 4 | a record that accepts this item's stated ADR-0097 shape | `{kind: "desk", code: "desk.shape", params: {shape, desk}}` | none (no fact carries a shape) |
| 5 | a record that accepts this kind **and** a length rule the item meets | `{kind: "desk", code: "desk.length", params: {kind, desk, minutes}}` | `editor/desks.py::rung_code` |
| 6 | a record that accepts this kind | `{kind: "desk", code: "desk.kind", params: {kind, desk}}` | `editor/desks.py::rung_code` |
| 7 | the record with `rule.everything` | `{kind: "desk", code: "desk.fallback", params: {kind, desk}}` | `editor/desks.py::desk_for` |

Four rules make the ladder exact.

1. **Step 1 covers a stated desk with an unknown id.** The item falls through the ladder, and
   the reason says what the paper stated:
   `{kind: "desk", code: "desk.fallback", params: {stated, desk}}` (`editor/desks.py::desk_for`).
2. **A length-guarded claim outranks a bare kind claim.** This is why a fifteen-minute article
   reaches Long reads and a five-minute article reaches News, while News still prints first.
3. **List order is the print order only.** Reordering never changes which items a section gets
   (decision 53). A reader who drags a section up changes a page, not a claim.
4. **One source and one bundle belong to one section.** A source chosen by two sections, or a
   bundle chosen by two, is refused at write (§5). A source the reader moved (step 1) leaves any
   chosen list it was on.
5. **A hidden section claims, and prints nothing.** Its items leave the paper with
   `{kind: "limit", code: "desk.hidden", params: {desk, items}}`. They do not fall to More: a
   reader who hides Watching does not want the videos in More.

   > **Superseded in part (20 December 2026 owner final ballot; #129; [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md)).** “They do not fall to More” is superseded: an eligible item whose winning destination is explicitly hidden goes **strictly to More** (destination More, reason `desk.hidden` with the actual hidden owner and fallback destination), never to another open desk, claim, lead, feature or band even when another claim matches. Source assignment precedence: user exclusions/mutes first (no home, including More); a valid explicit open source assignment wins over a hidden topical match; an assignment to an explicitly hidden desk goes to More only and never retries topics; otherwise rank applicable claims before visibility, where a hidden winner goes to More only and a hidden loser does not veto an open winner. Never-enabled opt-in is not explicitly hidden. Keep the non-hideable fallback, outline order, user scope, old editions and structured reasons. See also [ADR-0138](0138-a-reader-states-a-sections-room-hiding-and-order.md).
6. **Two records may not claim the same kind unguarded.** Long reads guards `article` with a
   length rule, so News and Long reads both name `article`; that is the only allowed repeat.
   §5 refuses every other repeat at load.

Rejected: list order as the claim order (the mockup's own model,
`settings-v5.html:deskTest`). It cannot print News first and route a long article to Long reads
unless the rule grows an exclusion, and an exclusion is specificity with a worse name. Rejected:
topics as a claim. A topic needs a classifier, and that is a separate ADR (decision 55).

### 3. Size comes from the form and the sitting

> **Clarified (#129, 20 December 2026; [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md)).** No blanket expiry of briefing or row forms. Compulsory generic follow-on preview walls end; eligible briefs supporting a designed lead are a choice, never the mechanism that proves completeness. A booking ceiling is not a quota. Form-driven size rules and the absence of a cap field stand.

The owner decided this (decision 54). No section has a size control. The paper states its own
cut with a reason.

| form | cost | size |
|---|---|---|
| `briefing` | reading minutes | scales with the sitting (decisions 39, 42) |
| `feature` | reading minutes | scales with the sitting (decisions 39, 42) |
| `watch_grid` | room on the page | fixed by its form (decision 44) |
| `agenda` | room on the page | fixed |
| `digest` | room on the page | fixed |
| the `everything` record | room on the page | fixed (decision 43) |

So a record states no count and no scaling flag. The size rule reads `format` only: `briefing`
and `feature` scale, the other three do not. Rejected: a `scales_with_sitting` field. It states
the form's fact a second time, and two statements can disagree. Rejected: a `cap` field on the record. It is a
second place to state a size, and the mockup's fixed numbers (8/8/6/6/2, More 16) are a drawing
of one day, superseded by decisions 43, 44 and 54.

`editor/desk_plan.py:52` today states `READING_DESKS` by hand. After this ADR it is derived:
the reading desks are the records whose form costs reading minutes. The pending Rhythm4 rule
(`_desk_row_caps`, decision 39) narrows to the same set, so the two rules agree by construction.

Nothing in this ADR sets an item count. The paper still needs a stop, and it keeps the three
stops it has today: `capped_briefs` reads a briefing's share of the minutes
(`desk_plan.py:194`), `BRIEFS_PER_DESK` is the ceiling of that count (`editor/constants.py::BRIEFS_PER_DESK`),
and `RUNDOWN_ROWS` caps the rundown in total (`editor/constants.py::RUNDOWN_ROWS`). The Sitting editor
(decision 48) will replace the first stop with "what the desk's minutes buy". This ADR gives
that editor one input it cannot get today: `format` per record. Rejected: a count per record.
It would freeze today's number into data on the day the Sitting editor removes it.

### 4. The paper stores the reader's differences, not a copy

The six default records live in code (`editor/desk_records.py`, with a `DEFAULTS_VERSION`).
A paper stores one JSON document on its row: `profiles.desks`, JSONB, not null, default
`{"schema": 1, "edits": {}, "added": []}`. `edits` holds, per default id, only the fields the
reader changed (`name`, `format`, `position`, `hidden`). `added` holds each section the reader
created, in full. The loader merges the defaults and the document; the reader's value always wins.

So an improved default (a better rule, a new default section such as a Programme desk in r12)
reaches every paper that did not edit it, with no data migration. A new default section takes
the position before the `everything` record. A reader's edit is never overwritten.

Rejected: copying the six defaults into each paper at creation (the `DEFAULT_LAYOUT` pattern,
`core/papers.py:1`). It freezes today's defaults into every paper, and each later default change
needs a migration per paper. Rejected: a `profile_desks` table. The list is read whole at the
start of one compose and written whole from one sheet; rows buy no query the product makes and
add a partial-write failure. Rejected: records inside `profiles.layout`. That document's schema
belongs to the retired composer (decision 29); two owners in one column is a defect waiting to
happen. Rejected: Python constants only. A reader cannot edit them (decision 52).

### 5. Validation at load refuses a bad document

Validation runs at WRITE. `PUT` and `POST` refuse a bad document with a 422 and one sentence
that names the section and the allowed set; nothing invalid is stored. The loader runs the same
checks once per compose. A stored document can still fail there (a schema older than a later
rule, a bug). Then the paper still arrives: it composes from the six defaults plus the reader's
source moves, and states `{kind: "limit", code: "desk.document_refused", params: {error}}` in its
reasons and once in the operator log (the error code, never item content). Rejected: stopping the
compose. A missing morning paper costs the reader more than a paper with default sections, and
the defaults are a stated fallback, not a guess.

The reader is told in the paper itself: the contents prints one quiet line, "Your sections could
not be read today; the paper used its default sections." (a `words.json` key), only on a day
the fallback ran (owner decision 57).

| defect | the refusal |
|---|---|
| an unknown form | `section "s9": format "poster" is not one of feature, briefing, agenda, watch_grid, digest` |
| an unknown kind | `section "s9": kind "recipe" is not one of article, episode, video, album, track, podcast, upcoming` |
| an unknown shape | `section "s9": shape "poster" is not an ADR-0097 shape` |
| a claim that claims nothing | `section "s9": the rule names no kind, no shape, no source and no bundle` |
| two sources and a bundle | `section "s9": a rule states chosen sources or one bundle, not both` |
| a source or a bundle chosen by two sections | `source "src_41" is chosen by sections "f1" and "tech"` |
| a repeated kind | `sections "news" and "s9" both claim kind "article" with no length rule` |
| no `everything` record | `the paper has no section that catches the rest` |
| two `everything` records | `sections "more" and "s9" both catch the rest` |
| a repeated id or position | `two sections are at position 3` / `section id "tech" is used twice` |
| an unknown schema | `paper sections: schema 4 is newer than this engine reads (1)` |

Two cases are not defects:

- **A source the paper no longer holds.** The loader drops the id from the rule and records
  `{kind: "limit", code: "desk.source_gone", params: {desk, source}}`. A deleted source must
  never stop a paper from composing.
- **A record with no items.** It prints nothing and keeps its one line in the contents
  (decision 50, ADR-0092 §8).

### 6. The reader's edits, and the seam that carries them

A reader edits four things (decision 52): the name, the form, the place in the paper, and
hide. `settings-v5.html` is the target UI, and its words are the words:
`paper-desk-sheet.png` draws one sheet, and `paper-add-desk-sources.png` draws the add flow.

| the UI says | the record holds |
|---|---|
| **Sections of your paper** — "The paper sorts what arrives into these." | the ordered list |
| **Name** | `name` |
| **Format · choose by picture** (Briefing, Agenda, Watch grid, Feature, Digest) | `format` |
| **Place in the paper** (Move up, Move down) | `position` |
| **Hide from the paper** | `hidden` |
| **Add a section** — "A section appears in the paper when it has items." | one new record |
| **Which items** (Article, Video, Podcast, Events; **Or a bundle**; **N sources chosen**) | `rule.kinds`, `rule.bundle`, `rule.sources` |

Four chips, not seven kinds. The reader chooses a word, and the record stores facts kinds:
Article is `article`; Video is `video` and `episode`; Podcast is `podcast`, `album` and `track`;
Events is `event`. `upcoming` has no chip: More catches it by the fallback. A record written by
a later tool may state any kind, and §5 validates it against `ItemKind`.

The browser talks to SvelteKit only. SvelteKit proxies to the internal FastAPI routes:

- `GET /v1/papers/{paper_id}/sections` returns the document and the derived state of each
  section (its item count for the day, its format, whether the paper holds sources for it).
- `PUT /v1/papers/{paper_id}/sections` replaces the whole document. Validation is §5, and a
  refusal is a 422 with the sentence above.
- `POST /v1/papers/{paper_id}/sections` adds one record and `DELETE .../{section_id}` removes
  one. Both are thin: they read, edit the list and write the whole document.

Every route takes `user_id` from the session. Another user's paper returns 404, never 403
(repo invariant). A source's move and its treatment keep their present routes on
`profile_sources`. This ADR adds no new column to `profile_sources`.

**Adding a desk later is out of scope.** The seam is the document: a `schema` number, a closed
rule vocabulary, and a loader that refuses what it does not know. A later change may let a
plugin ship a *desk preset* (a record plus the sources it names) or let a reader share one. That
change needs its own ADR, because it crosses the plugin boundary. A plugin still states no desk
and no form.

### 7. The six default records

These records reproduce today's behaviour exactly, with today's ids, names, forms and order.
`SITS_WELL_MINUTES` is 15 (`constants.py`).

| pos | id | name | rule | format | reading minutes | reason today |
|---|---|---|---|---|---|---|
| 1 | `news` | News | kinds: `article` | `briefing` | yes | `desk.kind` |
| 2 | `local` | Local | kinds: `event` | `agenda` | no | `desk.kind` |
| 3 | `watching` | Watching | kinds: `video`, `episode` | `watch_grid` | no | `desk.kind` |
| 4 | `listening` | Listening | kinds: `podcast`, `album`, `track` | `digest` | no | `desk.kind` |
| 5 | `long_reads` | Long reads | kinds: `article`, length ≥ 15 min | `feature` | yes | `desk.length` |
| 6 | `more` | More | `everything: true` | `digest` | no | `desk.fallback` |

Two facts of the table are worth a sentence. News and Long reads both name `article`, and
Long reads guards its claim with the length rule, which is the one allowed repeat (§2 rule 4).
`upcoming` items reach More by the fallback, because no record claims that kind
(`contracts/common.py:32`).

### 8. Migration, and the test that proves it

The six records land in one change with the code that reads them. The old constants go: no
`DESK_IDS`, no `DESK_META`. Every `desk_id` in every plan, ledger and reason stays the same
string, so no stored edition is reinterpreted.

The oracle is the corpus. The test is
`backend/tests/test_curated_desk_records.py::test_the_six_default_records_reproduce_every_corpus_day`.
For each day of `tests.test_curated_editor_corpus.corpus_days()` and for the refetched desk day
`live-2026-11-16-refetched-desks`, the test builds the plan twice: once from the constants at
the parent revision (a checked-in digest, `backend/tests/curated_fixture/plan-digests.json`),
once from the six records. It compares the two digests, which hash the plan without
`schema_version` and without the new record fields. A difference fails, and the test names the
day and the desk. Two more tests prove the refusals of §5 on a bad document, and one proves a
source moved to a reader section still wins (decision 53 step 1).

### 9. Consequences

**Positive.** A reader makes a section, renames it, gives it a form and moves it, with no code
change. The engine states one reason for every claim, in the same vocabulary as today. A form
change becomes data. `desk_plan.py` loses `DESK_META`, so a seventh section costs no file edit.

**Negative.** A compose reads and validates a JSON document, which is a new failure mode on the
compose path. A stored document that fails the load check falls back to
the defaults (§5), so the reader's own sections vanish for that day; the reason and the operator
log must make that visible at once. The tests grow a fixture digest that must be regenerated with
a written reason when a plan changes on purpose.

**Neutral.** The reader's word is "Section" in the settings UI, and the contract keeps `desk`
in its ids and codes. A rename of the contract would touch every reason code and every stored
plan, and it buys no reader outcome. A reader sees "Section"; the plan says `desk_id`.

**Modules.** The numbers below are today's line counts and the expected direction. Each file
stays under the 700-line ceiling (`make check-sizes`).

| module | today | after |
|---|---|---|
| `editor/desks.py` | 34 | splits: `editor/desk_records.py` holds the model, the loader and the refusals; `desks.py` keeps the ladder of §2 |
| `editor/desk_plan.py` | 462 | shrinks: `DESK_META` and `READING_DESKS` are read from the records |
| `editor/types.py` | — | `Edition` gains `desks: tuple[DeskRecord, ...]` beside `source_desks` |
| `repositories/profiles.py` | 164 | grows by one read and one write of the document |
| `services/curated_compose.py` | 571 | passes the paper's records into `Edition`, as it passes `source_desks` today |
| `api/v1/desks.py` | new | the three routes of §7, thin over the repository |
| `core/papers.py` | — | unchanged: a new paper starts with an empty `edits` document |

**The Sitting editor (decision 48) reads three things from a record:** its `format` (does this
section cost reading minutes), its `position` (the order it spends them in), and its claim
(which items are its candidates). It reads no count, because it computes one.

## Alternatives considered

- **Keep Python constants and add a seventh by hand:** rejected. Decision 52 makes a section the
  reader's; a reader cannot edit a tuple.
- **A `profile_desks` table:** rejected in §4. The document is read whole and written whole.
- **Records inside `profiles.layout`:** rejected in §4. Two owners in one column.
- **A `cap` field per record:** rejected in §3. It states a size twice, and decision 54 removes
  the control.
- **List order as the claim order:** rejected in §2. It cannot both print News first and send a
  long article to Long reads.
- **Topics as a claim:** out of scope (decision 55). A topic needs a judged classifier and its
  own ADR.
- **A plugin that states a desk or a form:** rejected (ADR-0092 §10). The plugin boundary stays
  where it is.
- **Renaming `desk` to `section` in the contract:** rejected in §10. It touches every stored plan
  and every reason code for no reader outcome.
- **A count per record:** rejected in §3. The Sitting editor removes the number, not the other
  way around.

## References

- Owner decisions 49 and 52-55, 24 November 2026 (`harness-local/inbox/decisions.md`).
- `docs/curated-edition-design.md` §13, §14.2, §14.4, §14.8, §14.10.
- `docs/mockups/curated-edition/settings-v5.html` (the section sheet, the add flow, `deskTest`,
  `deskOf`, `caps`) and `docs/mockups/curated-edition/desks.html`.
- ADR-0092 (desks as a sequence), ADR-0097 (shapes), ADR-0088 amendment 10 (§6c, §6d).
- Code at `e7e931fa`: `editor/desks.py`, `editor/desk_plan.py`, `editor/treatment.py`,
  `flow/deskflow.py`, `contracts/editorial.py:407`, `contracts/facts.py:155`,
  `repositories/profiles.py`, `migrations/0021`, `migrations/0022`.
- `harness-local/agent-workflow/evidence/merge/MANIFEST.md` (the Rhythm4 landing condition: only
  the reading desks scale with the sitting).
- Numbering: ADR-0098 is the reader's follows (accepted, decision 30), ADR-0099 the link
  submitter (decision 47). This ADR is 0100.
