# Frozen input snapshots

Four input snapshots, frozen by hash on 2026-11-03 from the dev database (dummy data).
Each one lives under `harness-local/freeze/<name>/` as `material.json` plus `manifest.yaml`.
`harness-local/` is ignored by Git, so the story text stays on this machine and only the
hashes below belong to the repository.

Each `material.json` is a workbench scenario (`schema: 1`) written by
`export_edition.py`. Check a hash, then load it in a fresh process:

    shasum -a 256 harness-local/freeze/<name>/material.json

    PYTHONPATH=backend:scripts uv run python -c "import json,sys; \
      from composition_workbench.model import scenario_from_dict; \
      s=scenario_from_dict(json.load(open(sys.argv[1])), origin='frozen'); \
      print(len(s.all_item_ids()))" harness-local/freeze/<name>/material.json

All four load this way on the revision in the manifests: 4, 5, 9 and 1 item versions. The
item ids inside `material.json` are the exporter's `item-NN` placeholders, so the real
version ids live in `manifest.yaml`.

## Inventory

| snapshot | edition | items | edition_items rows | blocks | pictures | `material_sha256` |
|---|---|---|---|---|---|---|
| **long-read** | `7c510ca9-3606-4414-ba42-7839ffe06704` (2026-10-20, 28 pages) | 4 | 30 | 144 | 20 | `175d6e60f10e0cb2c49357267d9e7f58bd2e994114760474f159b10a23acc6b9` |
| **image-heavy** | `3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5` (2026-11-03, 24 pages) | 5 | 29 | 142 | 20 | `d1b46af70af60f5e6ed0f70d9098b2ef6dea35f385c62cc36e56a2f60bfa7375` |
| **directory** | `1d6a525a-6d71-4264-9609-2f3e9069a71b` (2026-10-21) | 9 | 9 | 1978 | 25 | `33032bc558fce1b5b0ec35fa530695cdd581e0af06cd3964cf1b660f9ea67022` |
| **sparse** | `792e747d-eed4-4df3-b945-4c781b5c7fda` (2026-10-21, 1 page) | 1 | 1 | 2 | 0 | `778241918674879fab128af6b9c1517765630dbea1c69f9a3336ea97ef057c09` |

All four: `source: edition`, `git_rev: 9060088`, `dirty: yes`
(`docs/studies/baseline-a.md` and `scripts/composition_workbench/experimental/surface.py`
were untracked in the tree that read the database).

"items" counts distinct item versions. "edition_items rows" counts printed parts: a long
item that prints on several pages is one item and several rows. "blocks" counts the blocks
the exporter keeps, once per version, so a split item is not counted twice.

## What each snapshot can and cannot prove

| snapshot | can prove | cannot prove |
|---|---|---|
| **long-read** | how the composer and the reader handle four long reads over 28 pages: measure, continuation, jump heads, and the cost of a page that carries one story | nothing about the items the sections rejected; 30 printed parts hide the candidates they came from |
| **image-heavy** | picture accounting on a day where every item carries a picture: crops, plates, which images print and which are suppressed (verified in artifact A's `capture.json`: 19 `img` nodes and 29 `data-item` nodes at both a4 and phone, against 20 picture blocks in this snapshot's kept bodies) | that a picture was available for any other item; the payload has no verdict on why an image was used or dropped |
| **directory** | the hardest single item in the corpus: one article of 1580 blocks that cannot all print, so reference handling, holds and accounting are measurable | the full directory as its source published it; only the blocks the version stored, and no record of the pages it was allowed |
| **sparse** | an honest short page: one item, two blocks, one page, no filler, no invented plates | anything about selection pressure; with one item there was nothing to choose between |

## What none of them is

**None of these is artifact B.** `export_edition.py` reads `edition_items`, so every
snapshot holds *selected* material. It has no candidate pool, no section settings (sources,
tags, pages, window, order, empty sentence, overflow), no block configuration, no seen
state, no claim state and no clock beyond `local_date`.

The settings do exist in the database — `editions.frozen_sources` and
`editions.frozen_layout`, hashed in each manifest — but no exporter reads them. A replay
that needs them is a **partial replay** and must say so. To build artifact B, a future task
must freeze the candidate pool those two columns point at, plus `profile_item_seen` and
`profile_sources` for the same user, in one read-only transaction.

## How the four were chosen

- **long-read** `7c510ca9`: 4 versions over 30 rows and 28 composed pages. The data offers a
  more extreme single read, `6bc628b0` (one 84-block article split over 11 parts, 924
  blocks). It was not chosen because continuation across *several* long reads, which drives
  jump heads, needs more than one story. `6bc628b0` is the better material for a
  one-story continuation experiment.
- **image-heavy** `3b1b04ce`: every one of its 5 items carries a picture, and it is the same
  edition artifact A captured, so the frozen input and the captured render describe one day.
  Data check: the payload holds 160 image blocks across the 29 rows and 20 across the 5
  versions; the earlier survey's larger totals were rows, not pictures.
- **directory** `1d6a525a`: the only kind of edition that holds the meetup item
  (`706173b6`, "Meetups Everywhere 2026: Times & Places", 1580 blocks). The item did appear
  in an edition, so this snapshot is a full export, not a partial one. Editions `ca3d7e7f`
  and `cc2c4567` hold the same item with fewer neighbours.
- **sparse** `792e747d`: 1 item, 2 blocks, no pictures, 1 page. The database has no edition
  with 2 or 3 items and no pictures that also has short text: only two editions have 2–3
  items and zero pictures, `aa31ab05` (2 items, 0 blocks — nothing prints) and `a0df8f96`
  (2 items, 1791 blocks — not sparse). `aa31ab05` is the alternate if the question is what
  the composer does when there is nothing to print.

## Evidence of the search

The selection queries are kept next to the snapshots: `harness-local/freeze/_survey.py`
(all 688 editions, aggregated by item count, blocks and picture blocks), `_shortlist.py`
(detail for eight candidates) with their text output, and `_manifest.py` (writes the four
manifests from the database and the material). Nothing was composed and no row was written:
every connection was opened read-only.

## The limit of this set

Four days prove that the same inputs give the same result. They do not prove the result is
good, and they do not stand in for the candidate pool. Use them for artifact A and A′
questions (rendering, layout, accounting); refuse them for artifact B ones.
