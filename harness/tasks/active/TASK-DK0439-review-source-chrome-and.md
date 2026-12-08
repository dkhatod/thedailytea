---
id: TASK-DK0439
title: "Review source chrome and crown evidence"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal
Review selected picture refusals and the crown's rendered tradeoff without exposing private content.
## Non-goals
Do not change product code, corpus, reference artifacts, database, existing servers, or expectations.
## Definition
- **Assumptions and readings:** TASK-DK0431 identifies a causal branch, not the editorial correctness of each refusal. Preserve ambiguous content.
- **Questions asked:** None needed; the owner specified the privacy and isolation boundaries.
- **Beyond the ask:** Separate observable image identity from inference and compare the same stories across reflows.
- **Raw material:** The refetched corpus, selected facts and source/body image data, actual composed output, and renderer.
- **Method and tools:** Use isolated private temporary evidence, inspect available images and render in a private browser if feasible.
- **Independent proof:** Match corpus hash and selected identities, then inspect actual image and rendered output rather than classifier labels alone.
- **Rewritten ask:** Review every selected refusal and compare crown on and off visually by story, recording uncertainty and the smallest safe recommendation.
## Budget
- Review only the selected sample and affected spread; do not run the full suite.
## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
## Evidence plan
- **Consumer and outcome:** The editorial owner needs evidence to protect content and judge the affected spread.
- **Plausible failure:** A filename or missing image can misrepresent the image; page numbers can compare unrelated stories.
- **Falsifier:** Inspect source and body images when available and trace shared story identities across both rendered outputs.
## Plan
1. Verify corpus provenance and derive selected refusals in an isolated directory.
2. Examine available source and body image evidence without publishing private data.
3. Compare renderings by identity if an isolated renderer is feasible; record limits.
## Progress
- Recreated a private review sample. All 13 old-facts images were retrieved and inspected; the contact sheet is local and contains source content. Twelve are video stills with subject footage or topic graphics; one is an article's stylized portrait. The portrait alt equals the stated creator, supporting its classification as author furniture. No selected video still was established as purely decorative.
- All 12 derived video-still URLs contain a video ID present in the same source item; the article image URL occurs in its payload. This verifies association at the source-record level, not the truth or relevance of every image.
- Composed the same current inputs with crown off and on in private artifacts. This is not a rendered reader comparison. All 52 item IDs remain, but 23 have different ordered whitespace-token sequences in item-tagged text primitives and 9 have different picture primitive counts. These are leads, not proof of loss. The rendered spread and complete content continuity remain unreviewed.
- Capture b0390a35-1b3a-4458-8919-ecaf4a101a29 records why a video host is not semantic proof of chrome.
- Offline continuation confirmed the plan and ledger hashes and located a candidate old facts file, but could not bind it to the facts actually used for the frozen crown plans. The candidate is from a baseline comparison, not a demonstrated plan input. Stopped before assigning editorial intent or omission. The plan inputs predate the later video-classifier change; their exact facts were not frozen with a verifiable hash.

## Recall
### 2026-11-19T23:12:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Private evidence: `harness-local/agent-workflow/evidence/dk0439-review/`: contact sheet, 13 image files, source association ledger, scripts, crown plans and continuity ledger. The artifacts contain source content; do not publish them. Original r10 screenshots and product files were not changed.
- Refetched corpus SHA-256 `e9a399e11cfbd25befd64be808fe3debd61043b0af69b92c6e0136f228ea1f88`; contact sheet `b9358a9747bf94954275ceea36d1d209f21bc0e1a54fca0c7b4f1bc726f0c41d`.
- Offline attribution and facts-binding stop: `harness-local/agent-workflow/evidence/dk0439-review/continuation-offline.md` and `facts-binding-stop.md`. Per-story attribution is private and contains source text. The candidate old facts file is ephemeral and is not bound to these plans.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The sample's video images are not demonstrated to be decorative | Private contact sheet and source ledger, generated by `PYTHONPATH=backend PYTHONDONTWRITEBYTECODE=1 .venv/bin/python harness-local/agent-workflow/evidence/dk0439-review/pictures.py` | 13 of 13 fetched; 12 video images contain subject footage or graphics, and one portrait's alt matches the article creator. | Editorial rights, full corpus prevalence, or proof that every still improves the paper. |
| Crown changes more than the presence of story IDs | `PYTHONPATH=backend PYTHONDONTWRITEBYTECODE=1 .venv/bin/python harness-local/agent-workflow/evidence/dk0439-review/crown.py` and `continuity.private.json` | Off 12 pages; on 13. Both have 52 tagged IDs; 23 of 52 differ in ordered tagged text tokens and 9 in picture counts. | Whether differences reflect loss rather than layout, duplicate text or editorial cuts; visual quality or untagged content. |
| Some plan-level text differences include shortened or absent body roles | Frozen plan and private attribution ledger, normalized per-story role comparison; see `continuation-offline.md` | Eight on bodies are strict prefixes of their off bodies; three on plans have no body-role tokens where off has some. All nine changed tagged picture counts rise from zero to one. | Intentional preview versus omission, matching source facts, article mode, image loads, untagged content or rendered appearance. |
| The candidate older facts cannot establish the facts used for these plans | Inspect `crown.py`, plan keys and earlier matrix script/log; verify corpus and artifact hashes; see `facts-binding-stop.md` | Crown generation did not save or hash its runtime facts pool. An old baseline facts file exists; an earlier matrix reported 107 of 322 items differ from its then-current comparison pool. | Whether that candidate equals the exact crown input, or what any changed story's correct editorial treatment is. |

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
- The exact source facts and editorial mode used by the frozen crown plans are not independently bound to those outputs. Do not infer preview versus omission from a different facts revision. The plans predate the later video-classifier change and cannot establish its behavior.
- Rendered crown-on/off pages and full story-level continuity were not reviewed. A token comparison of plan primitives is not a consumer-level visual proof.
- Recommend retaining all video-host stills conservatively until positive semantic evidence shows an individual image is decorative. Host and path alone prove source, not semantic content. The byline portrait has stronger independent evidence for furniture, but its editorial treatment still needs owner judgment.
- No baseline change is supported. Full gates were not run for this review; the shared worktree is dirty and concurrently edited.

## Terminal Status
- **Current state:** Partial review. The refusal sample has private visual evidence; the crown comparison has plans only. The goal is not complete.
- **Next action:** Recover independently bound frozen facts, editorial plan and presentation semantics for these exact crown plans before story-level attribution; otherwise request permission for a new fingerprinted comparison when resources permit. Only then compare affected stories and, when safe, rendered pages and image loads. Do not infer from newer facts.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
