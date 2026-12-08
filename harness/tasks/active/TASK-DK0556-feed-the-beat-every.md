---
id: TASK-DK0556
title: "Feed the beat: every picture the paper has reaches the page"
owner: "Dhruv Khatod"
branch: ""
base: "809d338042e8f8f5f3640d7c731b10d0b0c7c065"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0551"]
created: "2026-12-06"
updated: "2026-12-06"
---

## Goal

The paper's pictures are *fed* to the engine before taste is ever involved. Done means: on the dev edition
0f4a8ede (5 Dec) the beat negotiation is offered every picture the material has (not 4 of 262), the print-density ask
sizes to the best probed rendition and says what it reached, the dramatic forms are priced by one negotiation that sees
desks' material, and a page with an open art error goes back through the negotiation instead of printing. Judged at
100 %: the biggest picture in the paper is no longer 31 % of a page (A4) or 18 % (phone), and at least one dramatic
beat (full-bleed, poster, dark room) lands on a real night without a test fixture.

## North star

*Aim at the paper, not the page.* DK0551's north star: the engine offers **bold, measured arrangements of the story
and its pictures** (a new beat form is one style row and one small geometry module; the negotiation core never
changes). This task is what makes that reachable on real material: a form that nothing is offered to is not a form.
The laws it obeys, from DK0551 and AGENTS.md:
1. **The page negotiates with its material (ADR-0121).** The material offers; the layout asks; one negotiation chooses
   by measured fit. When nothing fits, the layout changes, never the material by force.
2. **Unmeasured is never placed** (DK0471). The engine places only what it can see.
3. **A picture never buys rank by itself:** scene quality is a multiplier in [0, 1], so `price <= salience`.
4. **Choices are data; procedures are code.** `leaf_cap`, the density floor and the form switches are style rows.
5. **Every choice states its reason** `{kind, code, params}`, naming its knob.

## Non-goals

- No new beat forms and no geometry (DK0551 lanes 2-7 own them). This task feeds them.
- No change to the seven-day freshness window (DK0551 owner decision).
- No lowering of the density floor by constant: the ask is resized to the best rendition and the floor is stated, not
  weakened (a change of floor is the owner's, with a before-after).
- No Anime desk work: the dev sources are youtube, google_news and substack.
- The room (DK0554) is a consumer of GAP-53 only; its form, ledger and ground word stay there.

## Definition
- **Assumptions and readings:** The paper looks flat because pictures never reach the negotiation, before any taste
  call. I read "feed the beat" as four independent causes, each measured on the real compose path of edition 0f4a8ede
  (probes `harness-local/probes/beat_diag.py`, `pool_diag.py`; plans in `/tmp/tea/plan_0.json`, which may be wiped,
  regenerate with the probe). I chose a task apart from DK0551 so its lanes keep their own ledger.
- **Questions asked:** The owner chose, on 6 December, to move the beat findings out of the room task into a clean task
  file with the north star; the rest follows the recommended calls below and is adjusted if the owner answers otherwise.
- **Beyond the ask:** A top art director does not tune a layout whose material was never put on the table: first
  count what the paper owns (262 items, 229 body stills, 90 videos), then what each gate refuses and why, then size
  the form to the material. The deliverable is a *census* of the pool (one table per edition) as much as a fix.
- **Raw material:** The stored plan JSON and the DB payloads of the dev edition: 262 pool items, `payload.image` of the
  90 videos, `best_form` probed renditions (`maxresdefault` 1280x720), `beat.json` (`leaf_cap: 1`, mosaic, step,
  `room_wash` enabled: false), the critic findings on the plan (`ghost.absent` x6, `ma.unplanned` x4,
  `legible.below_floor` x7, `art.rendition.below_density` x10+).
- **Method and tools:** Instrument the real compose path read-only; write the failing census first; change one cause at
  a time; render the same night at 100 % in the real reader before and after.
- **Independent proof:** The census table (pool size per stage: offered, measured, density-passing, landed) before and
  after; the critic's error counts on the same plan; the before-after render on 5 Dec and one other night.
- **Rewritten ask:** Make the picture pool, the print-density ask, the beat negotiation's reach and the critic's
  refusal state what they do and stop starving the paper, on the real edition, proved by a census and a render.

## Budget
- The manager sets a proportionate budget. No full verify gate until the final revision; targeted tests per cause.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The beat negotiation, walls and the room (DK0554's photo ground), which read the same offer;
  the reader sees larger pictures and at least one dramatic beat on a real night.
- **Plausible failure:** A fix that offers more pictures but lets unmeasured or duplicate ones through (breaks law 2 and
  the uniqueness law), or one that raises print size by lowering the density floor (pictures print soft).
- **Falsifier:** A pool of three videos with no body offers three thumbnails (red today, offers none); a 1280x720 still in
  a 1.4-density box states the density it reached and picks the next shape, not a blur; a page with `legible.below_floor`
  does not print the art over type without a scrim. Valid cases that must still pass: an unmeasured still is refused; one
  file under two URLs is offered once (`beat.duplicate_source`).

## Plan

Each cause is a milestone with a falsifier that fails first, a data row, a reason and an eye test (law 3 of AGENTS.md).

### C0 · The census (first, read-only, it fixes the numbers we aim at)
`harness-local/probes/pool_census.py`: for an edition, print per stage the count of pictures (material, offered,
measured, refused by gate with the gate's code, density-passing, placed). Output a table into
`harness-local/agent-workflow/evidence/beat-feed/`. Falsifier: today's table says offered 4 of 262.

### C1 · GAP-53, one offer of every picture the material has
- **Change:** `flow/picture_offer.py`: for an item return its body stills, its top-level `payload.image` and its best
  probed rendition (`best_form`), as `{item, url, w, h, measured, source: body|top|probed}`. `beat/offer.py::edition_stills`
  reads it, so does the room (DK0554 M3) and the wall. Dedupe by content identity (DK0551's `BeatPool`).
- **Scope:** the editor's ten ordered stories stay the *priority*; the rest of the pool is offered after them, so a
  better still from the 9th story or from a watch desk can win by measured fit.
- **Data:** `beat.json` `offer_scope: "ordered" | "pool"` (default `pool`), `offer_max_per_story`.
- **Falsifier:** three videos with no body block offer three thumbnails; the same pool at `offer_scope: ordered` offers
  none (knob test). Second consumer: the wall reads the same function with no new code.
- **Reasons:** `beat.offer` `{offered, from_body, from_top, from_probed, refused: {code: n}}`.

### C2 · GAP-54, size the box to the best probed rendition
- **Change:** the print-density ask (`art.rendition.below_density`) takes `best_form` and states the density reached; a
  YouTube cell asks `maxresdefault` before `hqdefault`; a shape that cannot reach the floor *at its best rendition*
  falls to the next shape with the reason `art.rendition.density_reached` `{need, have, rendition}` (today: only
  `below_density`, then the plain shape prints soft).
- **Not done:** the floor (1.0-1.4) stays. The result is the shape that fits the pixels, stated.
- **Falsifier:** a 1280x720 still offered a 1.4 box states `have 1.0, need 1.4` and falls to the shape it fills at 1.0;
  a 480x360 never prints above its density; the census `density-passing` column rises.

### C3 · GAP-55, one negotiation for beats and desks
- **Change:** the beat negotiation runs after the desks have declared their material (today desks compose after it, so a
  12-video watch page never meets a cinema form). The desks' offers enter the same pool; `leaf_cap` stays a knob but is
  read per *kind of page* (news leaf vs. cinema), a style row, not a global 1.
- **Data:** `beat.json` `leaf_cap` -> `leaf_caps: {news: 1, cinema: 2}`; `room_wash.enabled` stays DK0551 lane 3's.
- **Falsifier:** the 12-video watch page's thumbnails reach `negotiate_beat`; the cinema cap changes with a data edit
  and nothing else; the news cap is unchanged on the 2 Dec news edition.

### C4 · GAP-56, an open art error sends the page back
- **Change:** a finding the critic rates `error` on a page (`ghost.absent`, `ma.unplanned` over its budget,
  `legible.below_floor`) is returned to the composer once as a *constraint* (add a scrim, restore the head, fill the
  unplanned air with the next measured block) and re-negotiated; the second failure prints with the reason
  `critic.printed_with_error` so nothing is silent.
- **Data:** `critic.json` `refuse_on` list of codes (default: the three), `retries: 1`.
- **Falsifier:** the stored plan's seven `legible.below_floor` pages print with a scrim or a smaller art, and the
  critic's error count on the same plan drops; a code removed from `refuse_on` prints as today (knob test).
- **Risk:** a retry loop. One retry, stated, no more.

### C5 · Judge and prove (law 6)
Before-after at 100 % on the 5 Dec edition and one other night, A4 and phone, side by side, saved in
`harness-local/agent-workflow/evidence/beat-feed/`. Targets: the largest picture above 31 % (A4) and 18 % (phone)
of a page; at least one dramatic beat lands on real material; open art errors on the plan fall from 17 to the critic's
own residue with each stated. Self-review with no round limit against Businessweek / NYT Magazine picture pages.

### Order and dependencies
C0 -> C1 -> C2 -> C3 -> C4 -> C5. C1 unblocks DK0554 M3 (the room's photo ground); C2 unblocks its density answer.
DK0551 lane 2 (renderer integration) lands in its own file; this task needs only lane 1 (done 5 Dec). The ADR for the
offer and the critic loop is drafted before C1 (it touches `docs/extension-seams.md`).

### Gaps to record as we go
GAP-53..56 are the spec of C1..C4 (`docs/composition-engine-gaps.md`). Any defect seen twice here gets its ADR line
before a third fix.

### Open questions (each with my pick; I continue on the pick)
1. Should `offer_scope: pool` show *pool* items to the editor's ordering, or only to measured fit? Pick: measured fit,
   ordered stories break ties.
2. Does a video thumbnail count as a "still" for a full-bleed beat? Pick: only at `maxresdefault`, never `hqdefault`.
3. Is the critic loop (C4) in this task or its own? Pick: here, as the last milestone; split it if it grows past one commit.

## Progress
- 2026-12-06 (C0, the census): `app/curated/dev/pool_census.py` (+ `tests/test_curated_pool_census.py`, 2 tests) counts the pictures by stage from the plan, the facts and the composed paper; no database needed. First read, `live-2026-11-16-desks`, a4 and phone: 322 items, 620 pictures in the material (265 own, 355 body); the beat is offered 30; **12 of 620 are measured**; the scene gate refuses 527 as `unmeasured:absent`, 79 `missing_file`, 2 `unmeasured_past_ceiling`; 26 pictures print, the largest 50 % of its page (a4) and 33 % (phone). Finding: on a capture that carries no picture facts the beat starves by *measurement*, not by offer; the offer gap (265 own pictures) is real but the measurement gap is larger. Evidence: `harness-local/agent-workflow/evidence/beat-feed/census-before*.txt`.
- 2026-12-06 (C0, the real edition): `harness-local/probes/pool_census_live.py` runs the service on the dev profile (5 Dec, empty history) and prints the census. a4: 262 items, 386 pictures (157 own, 229 body); **233 measured and usable; 4 sit in a story the plan orders; 3 reach the beat; the beat lands one lead (price -0.39) and no flow beat**; 30 pictures print, the largest **31 % of page 1** (a4) and 48 % (phone, p15); art findings `ghost.absent` 6, `ma.unplanned` 3 (a4), `legible.below_floor` 1, `ma.unplanned` 5 (phone). The number the goal quotes (31 %) reproduces. The 229 other usable pictures belong to the long tail and to videos in desks' rows: they meet no beat, because a beat lands on a story's own image block and the ordered stories' stills are mostly the cover's claim. So the offer widening of C1 changes nothing alone; the lever is a page that can *host* a picture from the tail (C3). Evidence: `evidence/beat-feed/census-live-before.txt`.
- 2026-12-06 (premise check, owner chose C3 "desk pages host beats", any rendition by density): the real edition refutes two premises. (1) **The renditions are not starved.** All 90 videos state a probed 1280x720 and the ladder (320, 480, 640, 1280); `art.rendition.below_density` on a4 p14 says `have 480x360, need 464x348`: the *box* is 464 px, because the YouTube `feature` form (`feature.type_led`) is a type-led page whose hero is ~14 % of the sheet by design (the 2 Dec p22 render is a 465-px hero over a 140-px title). The density ask resizes nothing there; C2 as written (size the box to the best rendition) is already how the ladder works, and the open question is the *form's* box, not the pixels. (2) **Desks already host cinematic forms** (`feature`, `wall`, `plate`, `room` in `desk_forms.PROCEDURES`), so "a 12-video watch page never meets a cinema form" is stale. What the census does show: a4 p14-16 print 5 of 6 YouTube pictures at 1 % of the sheet; the lead's and the top stories' stills are the cover's claim, so no beat lands. Both are art-direction calls, not plumbing; asked of the owner.
- 2026-12-06 (the cinema card, owner chose "the picture takes the page"): `FeatureSpec.card_trim_bleed` (desk row, on for `youtube`): a type-led feature page prints its still trim to trim at its own shape and the title takes the room left down to its floor; refused with `feature.card_bleed_refused {card_h_px, room_px, floor_px}` and the old framed card when the title cannot hold its phrase. Why not a full-page bleed: a 16:9 still cannot exceed 40 % of a portrait A4 sheet without cropping, and the bleed law refuses to crop a thumbnail whose lettering is its subject (`_earns_bleed`), so 40 % is the whole-fit maximum. Tests `test_curated_feature_cinema.py` (knob, refusal), neighbours green. Live 5 Dec a4: largest picture **31 % -> 40 %** (p14, rendition 1280x720 for a 795x447 box: density reached); phone p25 card 390x292 (26 %), biggest phone picture still the 48 % news picture. Evidence `evidence/beat-feed/census-live-after-cinema.txt`. No seam changed, so no ADR; C2 (density ask) and C3 (desk offers) stand re-scoped as not needed; C4 (art-error retry) and C5 (judge) remain.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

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

## Blockers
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

### Progress, 6 December

C1 (the offer) is built as `flow/picture_offer.py` (`pictures_of`, `pictures_of_all`: top-level picture first, then body
stills, one offer per address) and has its first consumer, the room's photo ground (DK0554 M3). The beats do not read it
yet: a beat lands on an image *block* of the stream, and a top-level picture has no block, so offering it to
`negotiate_beat` needs a form that can land a block-less picture (DK0551 lane 2). Finding: `PictureFacts` already carries
`subject`, `focus`, `quiet_region.luma` and `palette`, so the measure exists; the gap was the offer, not the facts.
C0 (census), C2-C5 not started. The probes need the dev database.
