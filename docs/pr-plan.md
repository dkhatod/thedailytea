# PR plan: one PR, reviewed by evidence

Decided 2026-11-10. Shape: **one pull request** from `feat/section-matching-tags` to `main`, reviewed by
evidence rather than line by line. The branch is 293 commits ahead, 844 files, about 146,700 insertions —
too large to read, so the review artifact is the evidence pack below, and the gates are what make it
mergeable.

## The four gates, in order

1. **The tree is finished** — the four refactors landed (intent, `ArticleReader`, `harness.py`,
   `release`/`recovery`), `make check-sizes` green at rebaselined budgets, no agents in flight, clean tree.
2. **`origin/main` merged** — anilist and youtube adapted to the reworked source convention
   (`docs/merge-plan-main.md`), their two test files green, plus the parity test: each new source produces
   items that reach the composition ledger.
3. **`make verify-full` green on this branch** — Playwright, OpenAPI drift, Docker boot. Not run on this
   branch yet, and it is the only e2e proof we have.
4. **The app is established** — it boots, a source is added, a paper is generated, the reader opens it at
   1440 and 390. The slice surface does not count: it is a dev harness, not the product.

## The evidence pack (the review artifact)

Every number below gets updated at PR time; this is the structure.

| section | what it says |
|---|---|
| **What this is** | one paragraph: the composition engine, the source/plugin rework, the workflow tooling; the composer runs beside the legacy (ADR-0072 C), so no reader is switched over by this PR |
| **What it proves, with numbers** | the slice: 8 bound records, 0 over-box, 22 `paragraph.continued`, 0 interrupted paragraphs, cues matching destination folios; the engine: 1600+ tests, `verify-full` green; the sources: anilist + youtube produce through the host and reconcile in the ledger |
| **What it does not prove** | `docs/review-scope.md` verbatim: no edition, no curation, no art direction, the production reader untouched, directory day absent, the intermediate surface |
| **How to check it** | the commands: `make verify-fast`, `make verify-full`, `make check-sizes`, `make questions`; the three capture paths; the gate page |
| **What moved, by area** | file counts per area with the one-line reason each area exists |
| **What is deliberately deferred** | S3 drop removals, S4 seed order, the edition experiment, the source-parity for non-article material |
| **Risks accepted** | 146k diff, one review unit; mitigations are the gates, the packs, and the fact that nothing user-visible changes without the merge of main's sources |

## After the merge

Continue from `main` on a fresh branch. The composition work that is deliberately not in this PR — the
edition experiment, the drop removals, the design pass on the five reader-visible gaps — becomes the first
work after the merge, so `main` carries a truthful "what this is" rather than a half-built composer.

## Why not earlier, why not later

- **Not earlier:** the source rework must not drift further from main, but a PR that merges while its own
  refactors are in flight describes a tree nobody finished, and `verify-full` would be measuring a moving
  target.
- **Not later:** main is adding sources at a steady rate, and the 14 files both sides touch are exactly
  `services/sources.py`, the sources API, the settings surface and the add-menu e2e. Every week of holding
  pays that conflict twice — once now, once in the PR.

The deadline is therefore not a date but a queue position: **merge main and run `verify-full` immediately
after the refactors land**, not after the edition experiment.
