# Independent review of the instrument set — lane/instrument-review

**STATUS: WIP — skeleton committed for durability. Findings follow in the next commits.**

I built none of these instruments. That independence is the product.

## TL;DR

_(filled below as each subject is measured)_

## Premise correction (read this before the grid)

The brief's subject table says "subjects on disk now". On the integration branch
`feat/postgres-slices-a-f` at `27c2b20dc`, most of them are **not on disk**: `harness/scorecard/`,
`harness/reds/`, `evidence/worklogs/`, `evidence/context/`, `evidence/lean/` are absent. They live
on unmerged lane branches. Each subject is therefore reviewed at the tip SHA of the branch that
carries it, and every verdict below names that SHA so the review is reproducible after a rebase.

## The grid

_(per subject: verdict · the one defect that matters · the clause it fails · cheapest fix + owner ·
seconds)_

## The deliberate lies

_(one per instrument family: input, command, output showing refusal or guess)_

## The three fixes that would most raise trust across the set

_(ranked by blast radius)_
