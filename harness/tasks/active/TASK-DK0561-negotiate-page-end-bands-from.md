---
id: TASK-DK0561
title: "Negotiate page-end bands from real available material"
owner: "Dhruv Khatod"
branch: ""
base: "5b8c59bb5cc52e367539b5ac30d0aa94b16fee36"
status: IN_PROGRESS
subproject: composition
depends_on: []
created: "2026-12-06"
updated: "2026-12-06"
---
## Goal
A text-only desk can fill a large page-end hole with measured, eligible More stories. The page chooses among eligible forms by actual fit.
## Non-goals
Invent stories, repeat stories, take another desk's material, or erase intentional air when no offer fits. Do not fix the separate More-contents contradiction here.
## Definition
- **Assumptions and readings:** The user's approval covers a data-driven band fix. The scout's 63% hole is a hypothesis until reproduced against this checkout.
- **Questions asked:** The owner approved working on the band while the worker runs. The owner asks for a modular, data-driven engine.
- **Beyond the ask:** Make fit, eligible material and style limits explicit so another desk can use the same negotiation without code changes.
- **Raw material:** The page-end and band code, style rules, the scout's reproduction, composed pages, and structured reasons.
- **Method and tools:** Fail-first tests at the negotiation and composed-page boundaries, data-only knob tests, focused tests and real-reader inspection.
- **Independent proof:** A text-only large hole accepts eligible rows on two desks; competing offers, scarce material, story ownership and both frames remain truthful.
- **Rewritten ask:** Make page-end bands negotiate actual available stories and measured room, with style-owned limits and independently verifiable final pages.
## Budget
Use focused checks while iterating. Do not run an hour-long gate without a separate decision.
## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
## Evidence plan
- **Consumer and outcome:** The composed page prints eligible stories in measured page-end room.
- **Plausible failure:** A helper chooses rows but the final page rations them away, repeats stories, hides remaining air, or changes a different desk.
- **Falsifier:** A real page with a text-only pool and a large hole must place a band, report its reason and respect the data-defined limits. A sparse pool must not fabricate a fill.
## Plan
1. Reproduce and identify the exact limits and reasons at the real consumer.
2. Draft the gated ADR. Make the smallest style-driven negotiation change, red first.
3. Prove another desk, the data knobs, scarcity and frame behavior. Review real output and focused checks.
## Progress
- 2026-12-06: Owner approved investigating and fixing the band. The scout's reproduction is not yet independently verified on this checkout.
- 2026-12-06: Reproduced the scout's exact 63% text-only refusal (`spotlight/no_picture`, `rows/no_window`, `briefs/no_window`) in both frames. Red tests also showed the chooser preferring a short foot band over a taller offer. Drafted ADR-0142; the owner approved it. Changed rows and story limits as style data, bounded the printed pool by `band_max`, and measured the actual remaining gap for every form. Seven fast negotiation tests now pass, including a data-only row knob and sparse pool; this does not yet prove the composed page or visual result. j92 and j93 are running.
- 2026-12-06: j93 composed both frames and printed bands, but its natural holes were smaller than the 63% bug, so it does not prove the reported case. Added a controlled poured-page consumer test: page-end receives a real 63% closing-page hole and prints eligible rows, with a chosen structured reason. The same page test passes for News and a second Essays desk configured only as data. Nine focused tests pass. The phone large-hole proof is still at the band-negotiation boundary, not yet final-page or visual proof. The regression job j92 remains outstanding.
- 2026-12-06: j92 found two regressions: changing `band_max` silently raised the input pool because the pool used `max(band_pool, band_max)`, and an existing second-consumer test assumed source insertion order despite the new section hierarchy. Kept the knobs independent and updated the order assertion to check News's contiguous children and the new root position. j95 is checking the combined suite. j94 found one type error in a new test's JSON-scalar comparison; corrected it and reran Pyrefly (0 errors) and 11 focused tests (pass). The controlled final-page test now covers both frames and two desks; it is not a browser or natural-edition proof.
- 2026-12-06: j95 passed 31 band and edition-shape regressions on that revision. Removed the arbitrary schema ceiling on `rows` after a red test: the fitter now bounds its attempts by offered stories and the style's `band_max`, so large data values remain safe without an engine constant. Twelve focused tests and targeted Ruff/Pyrefly pass. j96 reruns the combined regression on this newer revision. Controlled page-end tests cover both frames and both desks; natural final-edition and 100% reader review are still not proved.
- 2026-12-06: j96 passed all 34 focused band, ownership, slack, and edition-shape tests on the final code revision. Rendered controlled 63% closing-page fixtures through the dev reader at 100%: `/tmp/band-proof-a4.png` shows nine items in two columns and `/tmp/band-proof-phone.png` shows four in one column; the bands and codas remain within the page. These use synthetic text and a constructed page, not a natural edition or a world-class visual comparison. Temporary fixture JSON was removed. Restarted the dev worker with the latest code (j98); j99 is generating a real edition.
- 2026-12-06: j99 generated real edition 11 with the reloaded worker. The real reader displayed it; native-scale A4 page 4 is captured at `/tmp/band-real-edition-11-p4.png`. Its article fills the page and it prints no From More band, so it cannot verify the reported 63% hole or the natural rendering of the new form. The controlled native-scale screenshots remain the only visual evidence of the new band. A mixed-desk final-page test now also proves the top-ranked foreign-desk story is excluded; 12 focused tests pass. The fast workspace gate j100 runs separately.
- 2026-12-06: Owner directed no gates and efficient targeted tests. Stopped j100 by request; do not treat it as a pass or a product failure. j96 passed 34 tests before a subsequent test-only foreign-desk assertion; the final focused 12-test file passes with that assertion. Do not run verification gates without a new owner instruction. Natural edition 11 did not exercise a large-hole band, so it is not proof of that case.
- 2026-12-06: Read edition 11's A4 plan via the authenticated reader endpoint. Its page 4 records `page_end.band_rationed` / `hole_too_small`, `hole_share: 0`; no band was eligible. This explains why the natural edition cannot prove the large-hole fix and avoids treating the absence of a band as a failure.
## Recall
### 2026-12-06T21:24:41+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-12-06T21:24:41+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
## Artifacts
- Pending.
## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| No behavior change is claimed yet. | Code review | In progress | Final page behavior |
## Blockers
- None recorded.
## Terminal Status
- **Current state:** IN_PROGRESS.
- **Next action:** Retain and run a faithful failing reproduction.
- **PR:** None.
- **Merge commit:** None.
## Verification
Focused tests first; final gate not yet run.
