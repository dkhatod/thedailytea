# ADR-0088 amendment 12: what the paper printed

- **Status:** Accepted (OakNova holds the owner's ADR authority while the owner is away;
  DESIGN APPROVED 24 November 2026, six conditions)
- **Date:** 2026-11-24
- **Supersedes:** amendment 10 §1's two-stage ownership sentence (the editor's estimate as
  the printed figure). Amendment 10 remains the record of that design; §1 now points here.
- **Related:** ADR-0088 amendment 10 §2, amendment 11, decision 46 (audio has its own
  "to listen"), decision 58 (front indexes), decision 70 (a row's own words are priced)

## Context

The masthead stated 39½ minutes while the live paper printed about eight minutes of
reading. `flow/settle/settlement.py` said the settled plan "never changes the edition's reading
minutes: those belong to the editor's chosen words". Flow's fit step and the desk format
decide what actually reaches paper: a briefing prints a `mode=full` feature as a row, a
phone fit step prints one paragraph fewer than A4, and More prints titles, not reading.
The editor's reservation and the paper's extent were the same key with two meanings.

Two ledgers disagreed as well: a desk's printed subtotal and `edition.read` differed by a
quarter-minute, because the atoms were floored per item and the edition was not.

## Decision

1. **One owner, one counter.** `contracts.minutes.printed_words_by_item` is the single
   definition of the words an item printed: its own headline, line and set body blocks,
   each item once. The ledger prices those atoms, the critic sums them, and
   `harness-local/agent-workflow/evidence/merge/probe_truth_minutes.py` counts them. A
   primitive that names no item is the paper's furniture. A front index (cover, contents,
   a note, a cover section display) and a tail name an item without printing it again.
   More and the colophon are indexes: their title rows own **zero** printed minutes by
   this stated rule, not by their call order.
2. **Atoms are raw.** `item.<id>.printed = words / 238` for read and non-read items with a
   printed slot; a row's headline and line count, so a seated-full item printed as one row
   has one atom. No atom is floored. A row that prints no words of its own has no atom and
   shows no minutes slot at all — no `· min`, no dash, no `0 min`.
3. **The edition floors once.** `edition.read = floor(sum(atoms) * 4) / 4` for that
   frame's composed pages. The floor, not a round, guarantees the stated figure never
   exceeds the words on the paper. A frame printing under a quarter states no figure.
   `desk.<id>.read` and `edition.front` share the edition's quarters by largest remainder,
   so the displayed desk figures plus the front figure add up to the displayed edition.
   `desk.<id>.printed` is the raw atom sum, a diagnostic, never a reader-facing figure.
4. **Per frame.** Each frame composes its own paper and settles its own ledger; A4 and
   phone may state different figures because they printed different words. The 23 November
   "same words cost the same minutes" ruling still holds: identical blocks in two frames
   have the same atom at the same 238 wpm price.
5. **The remainder is separately labelled.** `item.<id>.more = source length − printed`
   only for read items. It prints as "N min more in Reader View" only when the formatted
   whole-minute N is at least 1; otherwise the tail carries no number. A watch or listen
   item has no `.more` key and never gets the tail (decision 46). One total reads
   `edition.more` on the contents/colophon and never on the masthead. PENDING:back2 names
   the colophon print.
6. **Seats keep room for the row.** With `articles="full"`, a seat may consume the whole
   sitting, so the editor reserves every item's own headline-and-line price before
   seating. The auto and preview presets already cap a seat and keep their cast.
7. **Keys and reasons stay typed.** Every printed figure carries its ledger key; reasons
   are `{kind, code, params}` and logs never name item content.

## Consequences

- The truth probe becomes a slow backend test over six captured days x A4/phone; it reads
  composed pages, not estimates. `test_curated_frame_truth.py` asserts both 23 November
  rulings together.
- A first broad reservation changed the live day's seated news features (6 to 2) and its
  pages. The preset-scoped reservation in decision 6 keeps every normal-preset seat and
  every desk's pages unchanged.
- A thin day may state no reading minutes at all. On `quiet-2026-11-10-desks` phone the
  shorter end panel now closes on page 2, so the paper has three pages instead of four in
  the probe's `goodbye=""` configuration (the old p03 end page merges into p02 and the
  colophon renumbers p04 → p03); its desk pages are unchanged. The dev review station
  composes with a scheduled goodbye and keeps four pages. Both are named on the AD sheet.
- The editor's ledger is a reservation, not a second statement. Any consumer that needs
  the stated figure reads the composed page plan's settled ledger.

## Verification map (25 November, Truth6c)

- **One counter.** `backend/app/curated/contracts/minutes.py:104`
  `printed_words_by_item` owns the atom; `:128` `printed_reading_words` is its thin sum for
  the critic (`backend/app/curated/critic/rules/length.py:10`). Flow settles from the atoms in
  `backend/app/curated/flow/book.py:139-145`, the ledger in
  `backend/app/curated/editor/ledger.py:156`, and the harness probe at
  `harness-local/agent-workflow/evidence/merge/probe_truth_minutes.py:48` counts the same
  primitives. No consumer re-prices item text.
- **Tests.** `backend/tests/test_curated_truth_minutes.py:74`
  `test_no_cell_states_minutes_the_paper_did_not_print`, `:86`
  `test_every_printed_word_has_one_owner_and_the_index_adds_up`, `:109`
  `test_a_row_with_no_printed_atom_shows_no_read_minutes`, `:133`
  `test_the_reader_view_tail_is_only_a_real_remainder` cover six days x A4/phone. The 23
  November equality ruling and the 24 November per-frame ruling live together in
  `backend/tests/test_curated_frame_truth.py:46`
  `test_identical_words_have_one_atom_in_both_frames` and `:64`
  `test_each_frame_states_what_that_frame_printed`. The preset-scoped reservation is held by
  `backend/tests/test_curated_desk_room.py:111`
  `test_a_rundown_edition_states_no_quarter_it_did_not_print` and `:186`
  `test_every_captured_desk_paper_keeps_its_room`.
- **Reservation scope.** `backend/app/curated/editor/desk_plan.py:96-103` reserves the row
  price only when `preset.articles == "full"`. Seats and pages per desk for all twelve cells
  are compared against the base tree in
  `harness-local/agent-workflow/evidence/truth6/report.md`.
- **Quiet-phone fork A.** The floor leaves `edition.read = 0` on `quiet-2026-11-10-desks`
  phone. The end panel closes on p02, so p03 vanishes: no invented quarter, no orphan unit.
  The true words are already one key (`backend/app/curated/styles/magazine/words.json:97`,
  `colophon.reading.under_minute`) and one branch
  (`backend/app/curated/flow/colophon_facts.py:100-104`); the masthead's branch is
  `backend/app/curated/contracts/minutes.py:241-246`. No new display code was needed. The AD
  sheet names quiet p02 and the vanished p03 in
  `harness-local/review/shots/truth6/`.
