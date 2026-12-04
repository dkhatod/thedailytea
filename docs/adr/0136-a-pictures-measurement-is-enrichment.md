# ADR-0136: A picture's measurement is enrichment, paid off the reader's critical path

- **Status:** proposed
- **Date:** 2026-06-23
- **Deciders:** dkhatod
- **Related:** ADR-0127, ADR-0121, ADR-0094 (amendments 01/03/07), DK0415,
  `docs/picture-facts.md`, `backend/app/services/picture_owed.py`,
  `backend/app/services/picture_sizes.py`

## Context

ADR-0127 fixed the *storage*: a picture's facts belong to its address, the debt is derived, and
the page reads the stored fact on the way to the facts builder (`picture_facts_resolve.with_stored_facts`).
What it did **not** touch is *when the decode runs*. The decode — a whole-file download (up to
`MAX_DECODE_BYTES`, 8 MB) plus the heavy measure (sharpness, contrast, palette, the quiet map, the
subject pass, the cut-out) — still ran **eagerly in the ingest**, on the reader's critical path:

- **It is the slow part of the fetch.** On the live paper the slowest source spent **238 s in the
  store**, and almost all of it in the decode: up to `MAX_QUALITY_PER_RUN` (24) whole-file downloads
  of up to 8 MB, each with a subject pass and a cut-out pass (seconds each). A whole-day run of the
  eager path was killed at **1.5 GB** of memory.
- **It is on the path the reader waits on.** A first edition is a manual compose that waits for
  `refresh_profile_sources` to fetch, and the ingest inside it decodes. A repeat manual compose
  also paid `OWED_PER_COMPOSE` (8) decodes before it printed, on the reader's request, for facts
  the next view would throw away.
- **It is redundant with the debt.** The eager decode writes the same address-keyed store the debt
  path (`picture_owed`) writes, and the page reads the store either way. The eager pass's only unique
  job was to populate the store *before* the very first render — which a background pass can do just
  as well, off the path the reader is on.

The page does **not** re-measure at render: it reads `picture_facts` (the payload, or the stored
fact the resolve fills in). So the decode must complete *before* the render that needs it — but that
render is the *next* one, not necessarily the *first*.

## Decision

**The ingest fetches; the worker measures; the page reads the warm store.** The reader never pays
for a measurement on a repeat view.

1. **The ingest writes a version fast.** `store_batch` records the picture's real size from one 64 KB
   range read (`fill_changed`) and nothing else. It no longer takes a decode budget, calls no decode,
   and logs no decodes. The version states what the source said plus the file's own size — the cheap
   truth — and the decode no longer blocks it.
2. **The decode is a continuous background pass.** In the worker, after a **scheduled** ingest
   (`_run_ingest`, `trigger == "schedule"`), a bounded slice of the paper's owed pictures is measured
   into the address-keyed store. It is off the reader's path (a job, not a request), bounded per pass
   so a pass is seconds not minutes, deduped by address (a picture is measured once, ever), and it
   runs the full passes the eager path did — the subject and the cut-out — *because it can afford
   them off the path*. A picture is either measured or owed, and the difference is visible.
3. **A first edition pays a bounded slice.** The one compose that runs on the reader's path with an
   empty pool is a first edition (`job.first_edition`); it measures a bounded slice so the very first
   render has its leads. Every *other* compose — repeat manual or scheduled — measures nothing: the
   store is warm from the scheduled ingest that ran a lead earlier.
4. **The page reads the store, unchanged.** `picture_facts_resolve.with_stored_facts` still fills
   `picture_facts` on the way to the facts builder. A header-size picture prints (a stated size is a
   real size, `_drawable`); the decode then adds the numbers the page negotiates with — contrast to
   reject a void, the palette to harmonise, the subject to crop, the cut-out to plate — and the next
   render is the better paper. Nothing in the curated layer changes: it still imports only contracts.

The byte ceiling and the "a budget is not a fact" rule move with the decode: `_whole_from` still
refuses a file past `MAX_DECODE_BYTES` as `refused`, and a picture a pass did not reach states
`unmeasured_reason: skipped`, never `missing`.

## Consequences

### Positive
- **The reader's path stops carrying the decode.** A repeat manual compose does no picture network
  work at all; the first edition does a bounded slice once. The 238 s of eager decoding per source is
  gone from the fetch.
- **The background can be *better* than the critical path allowed.** Off the path, the pass runs the
  full subject and cut-out passes without making the reader wait, so an enriched paper is the steady
  state, not a rare budget-luck event.
- **No new table, no new scoping rule, no migration.** The store is files (ADR-0127), the debt is a
  query, and the pass reuses `picture_owed.owed_rows` / `measure_owed`. Nothing about a picture's
  identity or retention changes.
- **The colophon stays honest.** The difference between a measured picture and an owed one is stated
  as a structured reason, so the paper can say when it is printing from a header rather than the file.

### Negative
- **The first render is plainer, for a moment.** A brand-new paper's very first edition (before the
  background has run) prints header-size pictures: correct shape and size, but no subject crop, no
  palette harmony, and a void is not yet rejected. The next scheduled ingest enriches it, and a
  re-render is the better paper. For a *new* paper the reader is actively choosing, this window is
  seconds-to-minutes; for an established paper the store is already warm and there is no window.
- **The drain is paced by the paper's cadence.** The background piggybacks on the scheduled ingest,
  which runs a lead before each scheduled compose. A large backlog drains over passes, not in one —
  the same shape ADR-0127 chose for the compose (`OWED_PER_COMPOSE`). Faster drain is a dial
  (`OWED_PER_INGEST`), not a design change.

### Neutral
- **The decode is now one pass, not two.** The eager and debt paths were two writers of the same
  store; the eager one is gone, so there is one writer and one budget to reason about.
- **`QualityBudget`, `desk_for`, `measure_changed` and `MAX_QUALITY_PER_RUN` are dead.** They wrapped
  `record_quality` for the ingest's batch decode; with the batch decode gone they are removed. The
  decode itself (`record_quality`, `_measured`, `Decoded`, `_whole_from`) is unchanged and now serves
  the background pass alone.

## Alternatives considered

- **Keep the eager decode, lower the allowance.** Spending less per run on the critical path still
  puts the decode on the path and still leaves a `skipped` row final until the debt is paid; it
  reduces the cost without removing the coupling, and the reader still waits for a speculative measure
  most of which a repeat view discards.
- **Lazily at render only.** The first render pays the cost and a reader who chose a cold paper waits
  for a whole-file download in their request — the exact critical path this ADR is removing.
- **A scheduled `picture_measure` job of its own.** A new job kind, a scheduler row and a retention
  rule for a fact that is a pure function of public bytes; the debt is already derived from the pool
  and the scheduled ingest is a place that runs off the reader's path and needs no new state.
- **A library for the measurement.** The cost is the download and the two model passes, not the PIL
  arithmetic, so no library (opencv, scikit-image, torch) shortens the critical path; the decoupling
  does. If the background cannot keep up later, the lever is a higher `OWED_PER_INGEST`, not a
  heavier dependency.

## References

- ADR-0127: a picture's facts belong to its address; an unmeasured picture is owed work.
- ADR-0121: the page negotiates with its material.
- DK0415: an unmeasured frame past `UNMEASURABLE_MAX_PX` paints blank, so a header-size picture still
  prints and the decode is what earns the size it states.
- `docs/adr/0127-*.md` "Consequences" — the store is derived and disposable; the debt is a query.
