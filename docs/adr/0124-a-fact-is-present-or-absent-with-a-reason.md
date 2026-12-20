# ADR-0124: A fact is present, or it is absent with a reason and a re-fetch

- **Status:** proposed
- **Date:** 2026-12-02
- **Deciders:** owner (D230 rulings), DT1 lane
- **Related:** ADR-0088 (§ facts), ADR-0117 (an edition invariant is stated, never fatal),
  `docs/data-model.md` (versions are append-only), `docs/composition-engine.md` (structured reasons),
  `EXTENSIBILITY-GAPS.md` G19, G20, G25, G26, `harness-local/agent-workflow/evidence/foundation/BRIEF-DT1.md`

## Context

A page can be beautiful only from words and numbers the source really states. On the two real
nights three facts were missing or wrong and nobody was told:

- **The Anime diptych printed no show's own name.** 0 of 102 stored AniList payloads on 30
  November and 0 of 103 on 1 December stated `titles`: the plugin began asking for them on
  28 November (`9496f7b2`) and both nights' diptych episodes were stored at 19:56:44Z that day,
  five hours before it. A version is append-only, so nothing could repair what was stored.
- **A film's edge print said `37 MIN` where the source states `36:46`.** `ItemFacts.length`
  carried whole minutes only, though YouTube's payload states `contentDetails.duration` to the
  second for 203 of 203 videos on 1 December.
- **Two style values failed silently.** A block's own text that takes the folio role loses its
  words to the folio pass, and a rule whose `tone` is not one the reader draws comes out in ink.
  The shipped style stated `chalk` on 15 cover rules, which the reader never resolved.

The force behind all four is the same: the engine had no place to say *this fact is absent, and
here is why*, and no way to ask a source again for a field it had learned to state.

## Decision

**We will state every stored fact as present or as `fact.absent {field, source, version_predates,
versions}`, and we will repair a predating version only by writing a new one.**

1. **The second travels beside the minute** (`contracts/facts.py::Length.seconds`), filled from
   the source's own statement. `value` (whole minutes) stays for every consumer that read it; a
   host that can print the source's own duration prints it (`contracts/minutes.py::clock_text`,
   the proof sheet's edge print reads `36:46`).
2. **Which fields are worth a re-fetch, and how many items one night may re-fetch, are rows**
   (`facts/predates.json`): `{plugin, field, path, asked_since, triggers_refetch}` plus
   `per_night_cap`. `facts/predates.py` reads the store's versions against those rows and states
   one reason per field.
3. **The export states, the re-fetch command repairs.** `scripts/nightly_export.py` is read-only
   on the store and puts the findings in `export-status.json`; `scripts/refetch_predating.py`
   asks the source again through the plugin's own vocabulary (`plugins/anilist::restate`) and
   writes a **new** day beside the frozen one (`day-<date>-refetched.json`), never over it, with
   the re-fetch clock and the count in its header.
4. **Two style values a reader cannot draw are refused or stated** (`contracts/block_rows.py`,
   `flow/style_findings.py`): under tests and dev the style raises; in the nightly the paper
   prints and the plan carries the block and the value, per ADR-0117.

## Consequences

### Positive

- A designer never debugs a blank: the nightly says the field, the source and the date the
  stored version predates, so an absence has a cause and an owner.
- The re-fetch policy is one table. A new field, or a new source, is a row: the second consumer
  of the mechanism is YouTube's `duration_s`, with no engine line naming either source.
- Both real nights print the Anime diptych's own titles (薬屋のひとりごと 第3期,
  ブラッククローバー 第2期) and the 1 December film's edge print reads `36:46`.
- 15 cover rules that stated a tone the reader never drew now state the tone they draw. The
  composed cover is byte-identical before and after, so the repair is truth, not art.
- Immutability holds: no `UPDATE`, a new version, a new day file.

### Negative

- One more table to keep honest. If a row's `asked_since` is wrong, the reasons are wrong; each
  row carries a `why` and the measured counts it came from.
- The reader's `RULE_TONES` (`frontend/src/lib/curated/page-plan.ts`) and the loader's copy are
  two statements of one fact. A test reads the TypeScript and fails when they drift.
- The re-fetch can change more than the field it asks for when a page's choice reads that field
  (a bigger cover changes a bid), so its day file is a new edition, not an edit.

### Neutral

- The plan's schema version did not change: `Length.seconds` is optional and absent means the
  source stated none.
- The style-in-a-block findings use `kind: "layout"`, so they print through the reason sentences
  the style already owns.

## Alternatives considered

- **Re-fetching the whole item on every night.** It writes a version per item per night for
  fields nobody asked about, and it cannot repair a past night's cut (`fetched_at <= 05:30`).
- **Stating the absence on the page.** The reading page carries only its own article
  (art-direction §9); the absence belongs in the plan's findings, which the morning report and
  the colophon already print.
- **Accepting `chalk` as a rule tone in the loader.** The reader would still draw ink, so the
  loader would bless a silent failure. The repair is the row, and the reader's set is the fact.
- **A second copy of the predating scan in the re-fetch command.** One module, two hosts
  (`facts/predates.py`).

## References

- `backend/app/curated/contracts/facts.py`, `contracts/minutes.py`, `contracts/block_rows.py`
- `backend/app/curated/facts/predates.json`, `facts/predates.py`
- `scripts/nightly_export.py`, `scripts/refetch_predating.py`, `scripts/curated_store.py`
- `plugins/anilist/anilist/__init__.py::restate`
- `harness-local/agent-workflow/evidence/DT1/` (the design packet, the shots, the self-review)
