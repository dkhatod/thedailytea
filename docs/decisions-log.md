# Decisions log: what is decided, what is hypothesis, what is not proved

One line per decision. This file is the durable home the conversation cannot be. A handoff cites
the entry it depends on; when an entry is superseded, it is marked, not deleted.

| # | Decided | Hypothesis | Evidence (artifact, revision) | Not proved | Next falsifying test |
|---|---|---|---|---|---|
| 1 | Pursue the overhaul; stop incremental work on the legacy composer | a stance engine can produce a designed paper on an ordinary day | ADR-0072 accepted; `docs/e2-probe.md` (A′ probes), `docs/studies/production-*.md` (production probes) | that the stance engine reaches `docs/studies/directions.html` quality | one rendered stance edition, reviewed blind against the old paper |
| 2 | Keep the reader; replace only how pages are planned and drawn | the reader can draw a stance page without its views changing | ADR-0072 §6; baseline A captures; T5c's reader-only change | that the reader's seam accepts a new page model at both widths | S1's renderer path, then a real-reader render of a stance plan |
| 3 | Typography and stances are data | a stance is a file, not a code path | `backend/app/composition/stance/` (F1), 43 tests | that two files generalise to five directions, or that a stance changes *decisions* rather than ink | compose two editions from two stances on the same material and compare page sequences |
| 4 | A device may not consume text it does not display | a pull quote that repeats a sentence is honest; one that replaces its paragraph is not | S1 correction (in progress), reviewer finding of 460/555 characters lost | that repetition is editorially better than replacement in every case | S1's multi-sentence fixture, plus an owner read of a page with both treatments |
| 5 | The oracle is the emitted reader content, not the plan's ranges | an independent emission ledger can fail a plausible plan | S1 reviewer: removing pictures and emptying passages both returned no findings | that an emission ledger catches every loss class (order, duplication, partial text) | deliberately broken plans must fail the ledger |
| 6 | Held items are "not included in this edition/slice" | promising a next edition without a queue is a lie | `production-probe.md`, `slice-s1.md`, the same defect in two surfaces | that a real archive route exists for held items | a held item renders a working destination or no link |
