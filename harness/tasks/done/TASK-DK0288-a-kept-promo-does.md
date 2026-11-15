---
id: TASK-DK0288
title: "A kept promo does not print under the article's title"
owner: "Dhruv Khatod"
branch: ""
base: "79d35c618c30fbec311b19c7d71b2b5272954a1b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A block we could not prove belongs to the article never carries the article's head. It prints, it prints in order, and it
is labelled for what it is — the publisher's own material — so a reader is never told the article wrote it.

## Non-goals

- Deciding that these blocks are promos and excluding them. That needs link evidence from a fresh fetch (see Blockers).
- Any phrase list ("Read our…", "Check out…"). Excluded by review twice.
- Placement: `TASK-DK0286`/`TASK-DK0287` own where the block prints.

## Definition

**Reading.** The owner read `long-read` A9 and asked whether the item was being split into a closing note. It is not: A9
holds blocks 46–49, which are the **newsletter's recommendations for other articles** — "Understand and resist Broke
Behavior.", "Miuccia Prada is worth $4.8B… Read our Spyplane Deep Dive.", "This is why hemmed jeans look horrible…". They
are kept as `exclusion.unresolved` because the per-block rule cannot prove they are furniture, and — after `DK0270` P1b —
they print under the **article's own title**. So the paper attributes the publisher's cross-promo to the article.

The owner's instinct ("it is closing *for the article*") is right about genuine closing material and wrong about these
blocks — they are not the article's end at all; the article's last block is a picture. The defect is identity, not
placement.

**Assumptions.** (1) A block in a closing run that survives the per-block rule is, by definition, **not proven to be the
article's own text** — so it must not carry the article's head. No classification is needed to say that; the existing
disposition already says it. (2) `region_label`/`own_title` are the one home for the words. (3) A label is cheap and
reversible; an exclusion is neither.

**Ambition.** Goal beyond the goal: the paper never claims authorship it cannot prove — the same rule as the head, applied
to the tail.

**Rewritten ask.** Every kept block of a closing run prints under a publisher label ("Also from this publisher"), not
under the article's title; the label comes from one home; and no page whose head is the article's carries such a block
unlabelled.

**Falsifiers.**

1. `long-read` (A4 and phone): blocks 46–48 print with the publisher label, and no page headed with the item's title
   carries them unlabelled.
2. The label is not used where it does not apply: a closing run with no kept blocks produces no label; ordinary article
   text never carries it.
3. Excluded blocks (43–45, 49) still do not print, and the disposition table from `DK0270` is unchanged.
4. The words live in one place, and a test fails if two homes disagree.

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

1. Decide the label's home (segments) and the plan field that carries it per block/region.
2. Render it in the surface and assert on the plan.
3. Rebuild once and check long-read A4 and phone.

## Progress
- 2026-11-11: evidence recorded (link targets, fetched payloads, classification) and the owner's decision read back onto it. Label only.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- **The four front-page promo lines, classified.** `long-read` lead item *On having zero motion*, newest version
  `7fe82600-9ac8-4d5d-bb14-1a70cdf470a3` (item url `blackbirdspyplane.com/p/on-having-zero-motion`):

  | # | anchor | target host | self-host? | wrapper? | at | sentence tail |
  |---|---|---|---|---|---|---|
  | 1 | here | substack.com | no | yes — `substack.com/redirect/…?j=<signed>` | 354 | "…& more are here." |
  | 2 | here | blackbirdspyplane.com | **yes** | no | 54 | "…entire planet is here." |
  | 3 | here | blackbirdspyplane.com | **yes** | no | 157 | "…socks and more is here." |
  | 4 | here | substack.com | no | yes — `substack.com/redirect/…?j=<signed>` | 50 | "…activewear is here." |

  Rows 2–3 are self-links to the publisher's own domain. Rows 1 and 4 point at a redirector whose destination is **not in
  the payload**, so host comparison cannot label them without one request per link.
- **The measurement behind the decision.** Over the 123 newest versions of the profile's pool
  (`f34296cd-54b6-4815-8a19-727686f95c4f`): 1,263 links — **134 self-host (11%)**, 20 `substack.com/redirect`, 1,109
  other hosts. A self-host rule would recognise one in nine links.
- **Host-based exclusion: considered and rejected on measurement.** The obvious rule — *a block whose targets all point
  at the publication's own host is the publisher's own promo* — recognises 134 of 1,263 links (11%) and is blind to rows 1
  and 4 above, which sit behind the opaque redirector. Resolving the redirect costs one request per link, and a rule that
  needs the network to see two of the four lines it was written for is not a rule we can test offline. The label costs
  nothing and lies about nothing.
- **Material that carries the evidence** (not an edition: newest version per item, no window, no seen set):
  `harness-local/corpus/refetch/latest/long-read/{material.json,manifest.yaml}`, sha256 `202008e07bb3…`, 123 items,
  3,962 blocks, **768 carrying `links`** (864 distinct targets). The four snapshots' equivalents are beside it.
- **The handover that made it possible:** `export_edition.py --mode latest-versions` (`body_of` copies `links`;
  `model.parse_links` reads it back), 5 tests in `scripts/composition_workbench/tests/test_export_edition_links.py`.
- PR URL: none (data and tooling, no shipped reader change).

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

## Decided by the owner, 2026-11-11: **label only, no exclusion.**

The measurement settled it: of the profile's 1,263 links, **134 are self-host (11%)**, 20 go through an opaque
`substack.com/redirect/…`, and 1,109 point elsewhere. Two of the front page's four promotional lines sit behind that
opaque redirector, so a host comparison cannot classify them without one request per link. **Host-based exclusion was
considered and rejected on measurement** — that reasoning is the record, and the label is what remains.

## Blockers

- ~~The stronger fix needs a fresh fetch.~~ It has one: 4,178 payloads now carry targets. The evidence still could not
  carry an exclusion rule, which is why the decision above is a label. These blocks are provably the publisher's because their targets point at other
  articles — evidence we only started keeping in `TASK-DK0279`. The frozen corpus predates it, so on this material the
  label is the honest maximum.
  **Resolved 2026-11-11:** the corpus no longer predates it. `export_edition.py --mode latest-versions` now exports the
  newest version per item and the material carries the targets (768 of 3,962 blocks on `latest/long-read`), so an
  exclusion rule *could* be written and measured on this material tomorrow. It was not, on the numbers in Artifacts:
  host-based exclusion sees 11% of links and misses two of these four lines.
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
