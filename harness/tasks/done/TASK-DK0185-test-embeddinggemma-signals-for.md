---
id: TASK-DK0185
title: "Test EmbeddingGemma signals for composition"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Test the owner's exact EmbeddingGemma GGUF loading snippet and, if possible, evaluate whether its embeddings supply useful composition signals on real or representative content. Report reproducible evidence and limits, including whether any composed output was actually produced.

## Non-goals

Do not change production composition, ingestion, configuration, or other agents' work. Do not claim embeddings generate page designs or disclose private content in logs. Do not download alternative model artifacts without identifying the substitution.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asks for an experiment, not a production feature. The model embeds content; existing composition is required to render an edition. Preserve active changes and do not use private content outside local execution.
- **Questions asked:** The owner supplied the exact snippet and requested a practical composition test; no further decision is needed to try it. Ask before substituting a different GGUF or accessing private material without appropriate scope.
- **Beyond the ask:** Check artifact provenance, exact runtime support, finite normalized vectors, meaningful comparisons, and honest limitations rather than treating model loading as proof of curation. The owner approved a real, user-scoped edition comparison and asked to evaluate visual formatting against `docs/paper-page-design.md` and `docs/editorial-direction.md`; preserve the original edition and distinguish production rendering from exploratory mockups.
- **Raw material:** The supplied snippet and model card; actual Hugging Face repository file list; local runtime and hardware; existing composition contracts and safe representative article fixtures.
- **Method and tools:** Use isolated temporary dependencies and workspace; run the supplied snippet unchanged; if it fails diagnose the root cause, then use a documented supported route only with an explicitly identified artifact. Compare model signals with simple baseline and inspect composed output only if integration is feasible without production changes.
- **Independent proof:** Exact commands and exit status, model identity and checksum, embedding shape and finite values, reproducible fixture comparisons, and a rendered result only if actually generated.
- **Rewritten ask:** Test whether the specified local GGUF can yield useful, valid semantic signals for the paper and show concrete composition evidence or clearly identify blockers.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect hardware, artifact availability, runtime and existing composition fixtures; recall relevant rules.
2. Run the owner's exact snippet and diagnose any failure; verify a supported runtime and artifact before proceeding.
3. Compare signals on appropriate fixtures and, if feasible, compose and inspect a paper; record evidence and gate the task appropriately.
4. For a real user-scoped edition, compare model and lexical signals and assess source-grounded visual hierarchy, image use, density, and continuity against the two design records. Reuse production rendering where safe; label any unsupported visual treatment as a prototype, not production behavior.

## Progress
- Owner requested the exact SentenceTransformer GGUF snippet and a practical composition experiment.
- The supplied snippet failed: SentenceTransformer tried to load a Transformers configuration from the GGUF-only repository and did not start llama.cpp. The repository does not list the requested `embeddinggemma-2-Q6_K.gguf`; owner approved trying the listed `embeddinggemma-2-UD-Q6_K_XL.gguf` instead.
- Built `llama-embedding` from llama.cpp `f477f795cb071baf5b8af6488378366a72034ac4`; tested artifact revision `031f0d4b35536f69ab3509d4893c923264fcf253`, SHA-256 `dc84f042bc3ffbe6122b3b38b2fb299d66f5f37b276c9d458db85d4a4f1e6ba3`. Text vectors had 768 finite, unit-normalized values. Query/document retrieval cosine: matching 0.8774, unrelated 0.5488.
- Five explicitly synthetic stories: the two expected related pairs scored highest (0.9159 and 0.9121); simple lexical Jaccard also ranked those pairs highest. A greedy nearest-neighbor experiment reordered the stories and passed both orders to existing `place`, each one page with five placements and no cuts. This is not evidence of improved curation on real articles or a recommended production ranking policy.
- Built a simplified, clearly labeled HTML illustration from the composer's placement rows. Browser inspection found 10 articles and no clipped article boxes. It is not the production renderer, a measured visual-parity proof, or an image inference test.
- Owner signed in and authorized a read-only account-scoped database inventory and use of a temporary comparison from owned source items. Selected the two newest text-bearing articles per source (10 articles, five sources), embedded the title plus the first 1,600 body characters, and compared 45 pairs. The top four semantic pairs were same-source; four of the top five were also among the lexical Jaccard top five. This small, source-confounded sample does not demonstrate improved curation.
- Composed four selected source articles in two orders using `place`: interleaved baseline versus similarity grouping; both plans had 20 pages and zero reported cuts. Rendered them using an isolated copy of the production Svelte reader, without saving or publishing an edition. A separate lead-and-briefs format study used the same item identities but only the lead as a full story; it is not an equal-depth comparison. The model did not select that visual format.
- Found a fidelity blocker: the first full-story input had 39 original blocks but placements covered only 0–37, leaving a non-empty heading outside the ranges with no cut. Instrumentation confirmed the plate-removal path reduced that item's measured blocks from 39 to 38 by removing its body image at index 8. This likely shifts placement indices relative to the original source body. Recorded follow-up TASK-DK0186; do not claim full-story integrity.

## Recall
### 2026-11-08T03:11:30+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/experiments/embeddinggemma/probe.py`, `results.json`, `visualize.py`, `comparison.html` (local, synthetic fixtures).
- `/tmp/tea-embedding-compare.jpg` (browser screenshot of simplified illustration).
- `harness-local/experiments/embeddinggemma/comparison-report.private.html` and linked screenshots (private real-source comparison); local preview inputs and data are owner-readable only.
- `harness/tasks/active/TASK-DK0186-preserve-source-block-indices.md` (follow-up integrity issue).

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=backend uv run python harness-local/experiments/embeddinggemma/probe.py
  result: pass; text embeddings and two synthetic composition plans generated
- kind: criterion_met
  criterion: Requested snippet attempted without substitution
  evidence: SentenceTransformer raised ValueError because GGUF-only repository lacks a recognized Transformers config; requested file is not in repository.

## Blockers
- Full-story fidelity remains unproven: a source heading fell outside recorded placement ranges without a cut in both real-source plans; TASK-DK0186 records the suspected index-shift mechanism. No visual-quality or real-world curation improvement is established. Image embedding was not tested; it requires separate projector/runtime support. The user-specified exact Q6_K filename was not present in the chosen repository.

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
