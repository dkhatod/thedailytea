---
id: TASK-DK0279
title: "The extractor drops a link-only paragraph, and its text with it"
owner: "Dhruv Khatod"
branch: ""
base: "dd484321b8202408f4fdfb6581a99ed3db9cc391"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A paragraph whose whole content is a link reaches the payload with its text, on long bodies as on short ones. Nothing the
reader would have seen is dropped by the extractor, and nothing prints differently.

## Non-goals

- Deciding whether a link line is promotional (`TASK-DK0273`'s evidence, and a separate suitability decision).
- Changing the block shape `TASK-DK0273` landed.
- Re-freezing the existing snapshot: its material was extracted before this fix and is reported as a known loss.

## Definition

**Reading.** `TASK-DK0273`'s trace found a second frontier that hurts more than the href loss: for a body over 200
characters, extraction runs through `trafilatura.extract(..., include_links=False)`, which removes an anchor **and its
text**. A paragraph that is nothing but a link therefore never becomes a block — the newsletter link line the whole
thread is about. An inline link inside a sentence survives. Pinned by
`test_a_link_only_paragraph_is_still_lost_to_the_extractor` and raised as Q105.

**Assumptions.** (1) Keeping the text and dropping the target is strictly better than dropping both, and it is what the
short-body path already does. (2) `include_links=True` changes what the extractor emits, so the matching and stripping
that follow it must be proved unchanged on a body with inline links.

**Ambition.** Goal beyond the goal: the engine never loses a sentence a reader would have seen, whatever shape the source
wrapped it in.

**Rewritten ask.** Extract with links included on the long-body path, strip the markup for matching exactly as today, and
prove that (a) a link-only paragraph now becomes a block with its text, (b) an inline link's paragraph text is
byte-identical to before, (c) no other block count or text changes on a fixture corpus.

**Falsifier.** `test_a_link_only_paragraph_is_still_lost_to_the_extractor` inverts to a kept block with its text; a
before/after diff of every block's text on three fixture bodies (link-only, inline, mixed) shows changes only in the
first; and the frozen snapshot's known loss is stated, not silently "fixed".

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

1. Reproduce the loss on a >200-character body.
2. Switch the long-body extractor to keep links, strip for matching, and re-run the fixtures.
3. Assert the three comparisons above; mark the frozen snapshot's loss as known in the task's Artifacts.

## Progress
- 2026-11-11: the decided mechanism was measured first and **cannot work**: `include_links` is an
  output flag, and trafilatura removes an all-link paragraph in every mode; flipping it also
  regresses the inline-link paragraph through `_normalise_text`'s tag spacing (Artifacts §1).
  Substituted the working form of the same intent — flatten anchors on the extractor's input copy —
  and proved the three conditions (Artifacts §2-§3). Revert is one expression.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

### 1. Why the decided mechanism could not work (measured at `dd48432`)

The decision was "extract with links **included**, strip the markup for the matching step". The
first half does not do what the name suggests: `include_links` controls the *output*, and the block
is removed by the extractor's content model, not by that flag. trafilatura 2.3.1, one long page (a
filler paragraph, the link-only paragraph, the inline paragraph):

| probe | keeps the link-only text? | keeps the inline text? |
|---|---|---|
| `include_links=False` (today) | **no** | yes |
| `include_links=True` | **no** | yes, but `_normalise_text` breaks it — see below |
| `include_links=True, favor_recall=True` | **no** | yes |
| `include_links=True, deduplicate=False` | **no** | yes |
| link text 40 words long, in a `p` | **no** | - |
| link inside a `div` instead of a `p` | **no** | - |
| `output_format="txt"` | **no** | - |
| link plus **one word** ("Read …") | **yes** | yes |

So the rule is "a paragraph whose whole text is a link is chrome", and no flag lifts it. Worse, the
naive flag is a net **regression**: with `include_links=True` the extractor's HTML carries `<a>`
tags, `_normalise_text` replaces each tag with a space, and the inline paragraph becomes
`the filing ( docket 41 ) names three officials.` — no longer matching
`the filing (docket 41) names three officials.`. Measured: `belongs today: False`; with a
no-space strip, `True`. **Flipping the flag alone loses the inline-link paragraph and gains
nothing.**

### 2. What works, and what was therefore built

Flatten each anchor to the text it wrapped on the copy the extractor reads
(`feedparse._links_as_text`). The extractor still decides which text belongs; it simply never sees
an anchor, so a link-only paragraph is ordinary text to it. That copy is the extractor's input
only: the plain conversion reads the real `html`, so the payload, the `links` evidence and the
content hash are untouched, and `_normalise_text` (and therefore the matching) is unchanged, since
the extracted HTML has no anchor tags either way.

This is a **substitution inside the decided intent**, not a new rule: strip the markup for the
matching step — the strip happens before the extractor instead of after it, because after it the
text is already gone. `include_links` stays `False`; no other argument changes. The revert is the
one expression `_links_as_text(html)` back to `html`.

An ADR is **not** needed in my judgement: ADR-0010 already states "extraction is best-effort and
never loses text", and no new decision is recorded — the mechanism that implements it changed.
`docs/plugins.md` §3.1 is updated. If the owner wants a written note, it belongs in ADR-0010's
consequences, which is theirs to write.

### 3. The three comparisons (`backend/tests/test_feed_extraction_keeps_link_text.py`)

Bodies: `link-only` (filler + link-only + inline), `inline` (filler + inline), `mixed` (filler +
link-only + inline + a two-link paragraph + filler), plus a control whose link has a word beside it.
Every block text **before** the fix is a golden in the test; the assertion is that the before list
is an in-order subsequence of the after list, so nothing was removed, reordered or rewritten.

| body | blocks before -> after | texts added |
|---|---|---|
| link-only | 2 -> 3 | `The Vanishing River` |
| inline | 2 -> 2 | *(none)* |
| mixed | 3 -> 5 | `The Vanishing River`, `One and Two` |
| control (word + link) | 3 -> 3 | *(none)* |

`One and Two` is the same shape, not a second case: its whole text is two anchors. The control is
the boundary — one word beside the link and the extractor always kept it.

The boilerplate filter is unchanged on the page `test_rss_body.py` calls `_PAGE`: "Sacred margins"
and "Howard Beach" print; "Subscribe", "gift subscription", "Share this post", "Copyright" and
"About" still do not. The whole `-k "plugin or feed or ingest"` selection is 333 passed both before
and after the change, so no existing fixture moved.

### 4. The frozen snapshot is a known loss, not a recovery

`harness-local/freeze/long-read` was extracted **before** this fix. Its 144 blocks hold no
all-link paragraph, because the extractor had already removed those blocks when the edition was
fetched, and extraction runs before an item is stored: a stored version cannot acquire a block
without re-extraction. Nothing in this task reads that material to "repair" it.
`test_the_frozen_snapshot_was_extracted_before_this_fix` states it: no frozen block carries
`links`, so the snapshot predates the evidence and its missing link lines stay missing until the
source is fetched again.


## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A paragraph whose whole text is a link reaches the blocks with its text on a long body. | `uv run --project backend pytest backend/tests/test_feed_extraction_keeps_link_text.py -q` -> `test_a_link_only_paragraph_becomes_a_block_with_its_text` | 5 passed | that a reader wants every recovered line: whether it is promotional is a separate decision |
| No other block text changed on the fixture corpus. | same file -> `test_the_before_and_after_texts_differ_only_by_all_link_paragraphs` (goldens from `dd48432`) | added texts are exactly the all-link paragraphs; inline body identical | the real dev corpus: only the repo's fixtures were diffed |
| The boilerplate match still fires on the same page. | same file -> `test_the_boilerplate_match_still_fires_on_the_same_page` | `-k "plugin or feed or ingest"` 333 passed, and the `_PAGE` noises absent | pages with no test: nav/promo shapes this repo does not carry |
| The frozen snapshot's loss is stated, not repaired. | same file -> `test_the_frozen_snapshot_was_extracted_before_this_fix` | no frozen block carries `links` | that the source still carries the same link lines if re-fetched |
| The decided mechanism (`include_links=True`) cannot invert the loss. | Artifacts §1 probes | the link-only paragraph is dropped in all four modes | trafilatura versions other than 2.3.1 |
| Nothing else changed: ruff, pyrefly, sizes, tests. | `uv run ruff check backend`; `uv run pyrefly check backend`; `uv run python scripts/check_sizes.py` | All checks passed; 0 errors; 0 problems | - |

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
- **Current state:** implemented and committed; five tests added, one characterization test inverted,
  `docs/plugins.md` §3.1 updated. The mechanism is a substitution inside the decided intent and is
  named in Artifacts §2 for the owner to accept or revert.
- **Next action:** owner review of the substitution; then the usual merge.
- **PR:** none (not opened).
- **Merge commit:** -

## Verification

``` bash
uv run ruff check backend                       # All checks passed
uv run pyrefly check backend                    # 0 errors
uv run python scripts/check_sizes.py            # 537 files, 0 problems
uv run pytest backend/tests -k "plugin or feed or ingest" -q   # 333 passed
uv run pytest backend/tests/test_feed_extraction_keeps_link_text.py -q  # 5 passed
```

## Blockers
- none

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
