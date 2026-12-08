---
id: TASK-DK0551
title: "Investigate half-empty article continuation"
owner: "Dhruv Khatod"
branch: ""
base: "625561846a739c5816e041492ef7ecb879eb1f27"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal
Make continuation-page composition offer bold, measured arrangements of the story and its pictures. Explain why YouTube appeared in More.

## Non-goals
Do not relax the seven-day freshness window to feature old YouTube videos.

## Definition
- **Assumptions and readings:** The screenshot and linked edition are the same paper; verify rather than assume cached corpus matches it.
- **Questions asked:** Owner chose a general composition fix and requested bold, artistic layouts using existing mockups. Owner kept the seven-day freshness window for old YouTube videos, waived unrelated existing size-check failures, and asked not to run make verify-fast. Owner permits an extra page when an immersive image earns it. A future reading-depth study may negotiate earlier author-respecting cuts; do not change cuts silently in this task.
- **Beyond the ask:** Identify the structural failure and the decision evidence needed for a general remedy.
- **Raw material:** The live reader, edition data, composition plan, source material, and selection code.
- **Method and tools:** Inspect the authenticated reader and trace decisions through code and recorded data.
- **Independent proof:** Match the live article and video to their edition records and relevant code; report missing evidence.
- **Rewritten ask:** Explain why this paper left half a page empty and why a YouTube item stayed in More, and identify evidence-backed remedies.

## Budget
- Preserve unrelated work; use a failing reproduction and live-reader visual evidence.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The reader needs a truthful explanation of this edition.
- **Plausible failure:** A similar cached plan or a generic code path could be mistaken for the live decision.
- **Falsifier:** Compare IDs and layout with the live edition and inspect actual selection records.

## Plan
1. Inspect the live edition and source data.
2. Trace layout and selection mechanisms.
3. Reproduce the defect and design measured, data-driven alternative layouts.
4. Implement and verify in the reader against references and the project gates.

## Progress
- 2026-12-04: Live edition 5d66a15a-0471-436c-ba65-5ecfb3ab266a page 6 records zero bottom slack while its right column is empty. The article image is requested at width 430; the original is 1980 by 2630. YouTube items are recorded as spilled_by_desk; the exact selection cause remains unproved. Owner approved a general fix and bold art direction. All four listed videos predate the seven-day carry-over window. The selector excludes items older than seven days; the complete individual selection trace remains unproved. `make check-sizes` reports 14 pre-existing problems; owner waived unrelated failures. Baseline: `uv run pytest backend/tests/test_curated_pour.py backend/tests/test_curated_page_end.py backend/tests/test_curated_page_end_slack.py -q --disable-warnings --maxfail=1`: 45 passed. No fix or visual mock has been produced yet.

## Recall
### 2026-12-04T23:18:55+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
- **Current state:** Art direction + curation spec written. Mock v9 (`steep-mock-v9.png`) shows the beat vocabulary as a *field*, not a grid: over-lead (picture owns the top, breaks the top margin), jut (still floats on a plane, breaks the side margin), foot bleed (full-width crop at the foot), leaf pair (the announcing page reserves the room — no half-empty page), dark room (page tinted with the scene's sampled color), **mosaic leaf** (out-of-place stills as a full-bleed 3×2 color grid — the record of the making), and **room wash** (the scene dissolves into the paper as a tint behind a fully-furnished text page) — and the same story laid out on the **phone frame (390×844)**: over-lead, step (full-bleed jut), leaf (whole screen), dark room. Three owner reviews folded in: (1) 0–1 full-page images in news, preview law, lead as workhorse; (2) the vocabulary grows — forms gain geometries (full-top, edge-to-edge, jut past margins, planes), and the engine must curate all of it itself; (3) the ghost shadow form is dead (read as a half-empty, distracting page) → room wash; the duotone is dead (reads gray) → natural-color mosaic leaf; new selection law: bold forms are always dedicated pages, never a decoration inside a text page. `CURATION.md` specifies the engine's five-step negotiation (offers → constraints → price → select with `{kind,code,params}` → the steep's clock), all knobs as style rows per frame (a4/phone), the frame table, and the outside judge (real reader at 100% + judge model + 253-article replay diff). The scene test earned its keep in the mock: three showcase picks failed it (text-screenshot jut, collage foot-bleed, book-page leaf) and a promo banner ("G.I.F.T.S. WEEK") was refused from the mosaic. `immersive_beat.py` not started; build order in `CURATION.md`. The forced plate trial still renders but is judge-rejected; nothing is enabled in search.
- **Next action:** On the owner's go, build `immersive_beat.py` per `CURATION.md` § Build order (negotiation core → over-lead → jut/step with a `plane` block type → foot bleed + leaf pair with cross-page reserve → dark room + room wash → mosaic leaf → phone frame rows → judge taught on spreads with seams; knob test + second-consumer test + replay diff). Read `harness-local/agent-workflow/studies/immersive-reading/{CURATION,ART-DIRECTION,TODO}.md` first — they hold the decisions, the curation, the material legality, and the mock recipe.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

- 2026-12-04: A side-column offer uses the existing picture negotiation and passes targeted tests. Applied offline to the live plan it selects the next source picture, but the 100% visual mock is not yet the immersive standard; retain IN_PROGRESS. Owner permits an additional page for earned art and identifies earlier-cut negotiation as future work.

- 2026-12-04: Replayed the exact live plan with the stored article facts. The side-column offer placed the article's next picture at x=414, width 306; this proves the offer reaches the real material, not that it meets the art bar. The before/after synthetic falsifier failed first; five targeted tests pass, including overlap, duplicate, style-floor, source variation, and reading order. The current-size report shows no new violation in these files.
- 2026-12-04: Built an offline real-material full-page image / continuation study at `/tmp/tea-immersive-mock.png`. It is a visual mock, not a composed plan. It uses the source's coastal image at its position between body blocks 13 and 15; preserve all words and verify full page flow, crop negotiation, reading order and folios before calling it implemented. The column-sized side offer does not meet the requested immersive art bar by itself.
- Next: wire an earned image-led candidate into the existing composition candidate walk before the pour, not by inserting and renumbering pages after composition. Compare measured fit with the text-first candidate and preserve the editor's chosen cut. Test style knob and a second independent source. Prove output via the full reader; do not run make verify-fast at the owner's request.

- 2026-12-05: Found that the shared page-end offer could repeat a picture when its URL query differed. A new regression failed, then passed after reusing `src_key`. Focused checks: Ruff and Pyrefly pass; 27 page-end tests pass. The immersive full-page candidate is not implemented: the existing candidate axis currently emits form recipes, not arbitrary article-picture plate offers. Do not claim the task finished or commit the side offer as the immersive solution.

- Immersive candidate progress: a source-ordered full-width body-picture offer now reaches the ordinary pour from an explicitly named candidate. A corpus replay of the target article places blocks 8–12 on page 9, picture block 13 at 646×858 on page 10, and blocks 14–19 on page 11; no reading-order references are missing. This is not yet enabled by the candidate search or validated in the reader. On that corpus, the incumbent has 28 pages, rhythm score 0.1538, cost 96268.6; the plate has 29 pages, rhythm score 0.1429, cost 117847.4. The current acceptance would reject it. The judge must understand deliberate art and surrounding flow before enabling selection; do not bypass its veto or silently shorten text. Focused verification: Ruff, Pyrefly, and 39 immersive, page-end, tempo, and pour tests pass.

- 2026-12-05: Fixed two real defects the reader inspection exposed. (1) `composition.py::_replaced` erased the `air` flag of untouched pages when a desk re-drew its sheets, so a "From More" band landed inside the story's air page — untouched pages now keep their air. (2) `page_end.py` offers (own picture, side picture, band) now respect air pages; `immersive_plate.py` splits only the story's own items into the air continuation; `pour.py` opens a fresh page after a foreign section follows an air page. The v3 replay renders the plate + furnished continuation correctly in the real reader (intercepted plan; screenshot `harness-local/agent-workflow/studies/immersive-reading/engine-plate-spread-v3.png`). Focused verification: Ruff, Pyrefly clean; 73 tests pass across immersive, page-end, pour, tempo, and judge integration. Owner direction 5 Dec: build the beat family (bleed/duet/plate/crop) with a tempo model and seam law; engine only; feature stories only; `bash open` for visual review. In progress, uncommitted.

- 2026-12-05: Art-direction phase. Wrote `ART-DIRECTION.md` ("The Steep": the text is the water, the picture is the leaf, the tempo is the steep's clock). Surveyed the demo pool (253 articles, 593 in-body image blocks with measured scene facts: ink/edge/flat/focus/palette) and curated 5 stories; downloaded hero stills at native size; two first picks failed visual review (a lettered interior shot, a book-page collage) and were replaced (the coast 1600×2125, the Kali portrait 1456×1821). Built hand-laid mock spreads at the engine's geometry with the reader's own fonts (Newsreader/Fraunces) and palette; iterated v3→v6 across two owner reviews: (1) full-page images cap at 0–1 in news, the top-half lead form added as the workhorse, the preview law (continuation affordance only on the story's end page); (2) the article's unshown stills used sporadically ("shadow" form) and the author's anchor respected as the picture's first offer. Read the repo's EXTENSIBILITY-GAPS.md and mapped the beat family to the gaps it closes (G23 rendition-per-form, G42 box-height crop, G27 treatment-as-drawing-rule, G33/G36/G37 scene quality + subject-safe crop, G38 ink-on-picture, G29 salience×scene, G22 no raw hole on any frame, G31/G40 forms as candidate rows). No engine code changed in this phase; no gate run. Mock v6 and the revised build order (lead first) are recorded in `harness-local/agent-workflow/studies/immersive-reading/TODO.md`; awaiting the owner's verdict on the mock before starting `immersive_beat.py`.
- 2026-12-05: Review round 3 (owner: the shadow "makes it feel like a whole empty half of page" and is distracting; the duotone "feels so gray"; boldness must never detract from reading). Killed the ghost-shadow form: the scene now witnesses as a **room wash** — a tint (mix(scene avg, paper, 8%), measured #eae7de for the worth story) behind a fully-furnished two-column text page; no shape, no half page; the dark room's mechanism at reading strength. Killed the duotone: the mosaic became a **full-bleed color mosaic leaf** — 3×2 grid edge to edge, natural color, hairline paper tint for unity, one still twice in two crops (G42), ≥3 stills required; a promo banner still ("G.I.F.T.S. WEEK") was refused from the grid by the scene test. New selection law recorded in `CURATION.md`: bold forms (leaf, dark room, mosaic) are always dedicated pages; a text page never carries a picture decoration that pulls the eye from the reading column. Spec, TODO and this task updated. No engine code changed; no gate run. Screenshot `harness-local/agent-workflow/studies/immersive-reading/steep-mock-v9.png`.

- 2026-12-05: Boldness round (owner: "we shouldn't be limited to showcasing like that"; manga jut; engine must curate itself; phone + A4). Wrote `CURATION.md`: the engine's five-step negotiation per beat (offers / constraints: scene, subject-safe crop, preview, seam, cap / price: salience × scene × novelty, picture alone never buys rank / select with `{kind,code,params}` reason / the steep's clock with cross-page room reserve), all knobs as style rows per frame, the a4/phone frame table, and the outside judge (real reader at 100% + judge model + 253-article replay diff). Applied the frontend-design skill two-pass: stripped the all-caps mono eyebrow tells from every page, one bold spend (the dark room), drop cap carries section identity. Mock v7 exposed three scene-test failures in my own picks (text-screenshot jut, collage foot-bleed, book-page leaf) — replaced with showcase-legal stills after auditing all candidates (aerial, coast, cinematic still, one collage tile crop, artwork poster with lettering legal). Mock v8 adds the field geometries (over-lead, jut on a plane breaking the margin, leaf pair with the announcing page reserving the room) and the phone frame (390×844: over-lead, step, leaf, dark room) for the same story; dark-room tints are sampled (mix(scene avg, ink, 0.45): poster → #50341f, coast → #495152), not picked. No engine code changed; no gate run. Screenshot `harness-local/agent-workflow/studies/immersive-reading/steep-mock-v8.png`; awaiting the owner's verdict before starting `immersive_beat.py`.
- 2026-12-05: Review round 4 (owner: "i don't like reusing same images in same edition"). Recorded the **uniqueness law** in `CURATION.md`: one source still = at most one placement per rendition; a spent still is removed from that edition's offer pool, so the pool shrinks as the paper is composed; A4 and phone editions are separate papers with separate pools. Deduped the mock: E's mosaic lost the door-poster repeat and the poster crop (the dark room owns it) — its six tiles are now six different stills (Kali portrait, coast photo, snow+bird, door poster, rings, the tall studio still); the phone section now runs four different pictures (aerial over-lead / cinematic step / coast leaf / poster dark room). Mock v10 (`steep-mock-v10.png`) renders the deduped sheet; the scene test and material audit re-confirmed every tile is showcase-legal in the mosaic's harvest context. No engine code changed; no gate run.

- 2026-12-05: Review round 5 (owner: likes v10 except E/F same pic, D empty space; asked for the gameplan). Verified by md5 that `mo-songs-2.jpg` and `plate-hero-20min-songs.jpg` are the same file — the uniqueness law was being enforced by filename, not by source identity. Fixed at the source level: E tile 4 now the framed-print still (`m2-worth-5`), E's six tiles are six distinct sources, none equal to F's door leaf. D's reserved room read as a dead band: the leaf now **lands in the reserved room on p.1** (full width, edge to edge, in the flow — the author places the picture) and **p.2 runs full of continuation text**, so the pair reads as one beat and no page is half-empty; p.2's text written for the story. Mock v11 renders both fixes; verified by crop. No engine code changed; no gate run. The curation spec gains the rule: the dedup key is the source still's content identity, not its filename.

## Implementation plan


## Implementation plan (5 Dec, owner: go — be ambitious, extensibility/modularity vital)

**The law this build obeys:** a new beat form is *one style row + one small geometry module*;
the negotiation core never changes. Forms are data (`beat.json`), the procedure is code.
Every choice returns `{kind, code, params}` naming its knob. A picture never buys rank by
itself: scene quality is a multiplier in [0, 1], so `price <= salience` by construction.

**The seams (verified, 5 Dec):**
- Knob rows: `contracts/<x>.py` model + `styles/magazine/<x>.json` + optional field on
  `Style` + part in `STYLE_PARTS` (`styles/__init__.py`). Pattern: `art.py`/`Mood`.
- Facts: `PictureFacts` = capacity, palette (OKLCH clusters, night/accent/ink hex),
  quiet regions (share, box, luma, contrast), subject box, `affordance.refusal`
  (closed set: no_picture, no_address, missing_file, author_image, source_chrome,
  beacon, void, unmeasured_past_ceiling), `measured`/`unmeasured_reason`.
  Unmeasured = the engine cannot see it = never place it (the whole law, DK0471).
- Integration point: `flow/book.py` ~line 397 — `candidate.treatment("immersive_plate")`
  → `offer_plate(...)` reshapes the built sections pre-pour; reason appended to
  `findings` (`layout.immersive_plate`). The beat core plugs in the same shape.
- Frame geometry: `frame.content_px`, `frame.height_px - margins`, `frame.columns_px[0]`,
  `type_scale`.

**Build order (lanes; each lands with its knob test + second-consumer test, gate green):**

**Lane 1 — negotiation core (no renderer dependency).**
- `contracts/beat.py`: `BeatStyle` — knobs: `leaf_cap: int = 1` (full-page pictures per
  edition, news), `wash_mix: float = 0.08` (scene→paper tint share), `dark_room_mix: float =
  0.92` (the inverse, the room's own colour), `mosaic_min_stills: int = 3`,
  `lead_picture_share: float = 0.5` (top-half picture), `dedupe: bool = True`;
  `BeatFormRow` — `form_id` (lead | leaf_room | dark_room | mosaic | room_wash | jut | step),
  `full_page: bool`, `min_stills: int = 1`, `may_mid_story: bool` (seam law),
  `w_scene: float = 1.0` (the scene weight). Validation: a row that no form module carries
  refuses to load (the row names a form the paper cannot draw).
- `styles/magazine/beat.json`: rows for `lead` + `leaf_room` first; the other five forms
  present as rows, marked `enabled: false` until their geometry lands (data-first: the
  negotiation already prices them; the switch flips when the geometry exists).
- `flow/beat/pool.py`: `BeatStill` (item_id, block_index, url, facts, salience) +
  `BeatPool` — dedupe by **content identity**: normalised address AND measured fingerprint
  (px_w, px_h, palette ink hex); `take(still)` spends and shrinks the pool; a spent still is
  gone from every later offer (the owner's uniqueness law).
- `flow/beat/gates.py`: the chain, in order — scene (refusal set + unmeasured → refuse),
  boundary (`may_mid_story` False and the story does not end the page → refuse),
  uniqueness (fingerprint already spent → refuse), cap (full-page count >= leaf_cap →
  refuse). Each gate returns the structured reason or None. One function per gate; the
  chain is a list, so a gate is added by appending a row.
- `flow/beat/forms.py`: `BeatForm` binds a `BeatFormRow` to a geometry builder; a
  `FORMS: dict[str, BeatForm]` registry; lane 1 registers `lead` (head + picture over
  `lead_picture_share` + text to foot) and `leaf_room` (the picture in the room the text
  reserves, full width edge to edge, in the flow — the v11 D fix). A row for a form with no
  registered geometry prices but is not selectable until `enabled`.
- `flow/beat/negotiate.py`: `negotiate_beat(story, pool, beat, frame, *, ends_page, spent)
  -> BeatDecision | None` — the five steps: gather the story's stills into the pool →
  gate each (form, still) pair → cap → price `salience * scene * novelty - room - ink`
  (novelty = share of the pool unspent; scene = measured quiet/subject quality in [0,1];
  ink = the form's full-page cost; room = remaining budget share) → select (quietest on
  ties) → record `Reason(kind="layout", code=f"beat.{form_id}", params={{knob...}})`.
- `tests/test_immersive_beat.py`: (1) falsifier — one file under two URLs offers one
  placement, the twin is refused `beat.duplicate_source` (the E/F md5 bug); (2) preview
  law — mid-story `leaf_room` refused, end-page offered; (3) cap — second full-page leaf
  refused `beat.leaf_cap`; (4) knob test — change only `beat.json` (`leaf_cap` 1→0) and the
  decision changes; (5) second consumer — a second story's stills negotiate through the
  same core on data alone.

**Lane 2 — renderer integration (the over-lead lands in the paper).**
- `book.py`: a `candidate.treatment("immersive_beat")` path beside `immersive_plate`;
  the decision's geometry becomes an `offer_lead(...)` that splits the stream like
  `offer_plate`; reason `layout.immersive_beat` with the form id in params.
- The leaf_room decision becomes an in-flow picture with its reserved room (the v11 D
  shape): measured text run + edge-to-edge picture + continuation page.
- Proof: a composed edition renders the lead form; the colophon shows the reason;
  `make verify-fast` green.

**Lane 3 — dark room + room wash (the tint family).**
- Geometry: the page takes `mix(scene_palette.ink, paper, dark_room_mix)` as its ground;
  the leaf lands on it (dark room) or the tint sits behind a full two-column text page
  (room wash, `wash_mix`). Scene facts come from `PictureFacts.palette` (already
  measured — the mock's `#50341f` and `#eae7de` become computed values).
- Knob test: `wash_mix` 0.08→0.0 flips the wash off, data only.

**Lane 4 — mosaic leaf.**
- `mosaic_min_stills` gate; the grid is the whole page, natural colour, hairline tint;
  tiles are the unspent stills in pool order; every tile a different source (the pool
  guarantees it).

**Lane 5 — jut + step (the seam-touching forms; needs the `plane` block type, G27).**
- The only lane that touches a shared seam: a renderer block type. Its own ADR check via
  `harness.toml` doc triggers; recall record required.

**Lane 6 — phone is data.**
- The same `negotiate_beat` runs on the phone frame (`frame` narrower, caps from the
  frame's own rows); the mock's phone section is the expected output; a test asserts the
  phone decision differs from A4 only where the room differs.

**Lane 7 — the judge + the replay.**
- Teach the critic on the steep spreads (it must call D's dead room a defect before the
  fix — falsifier first); the 253-article replay diff shows the change in the paper.

**Progress ledger (tick as each lands):**
- [x] Art direction: mock v11 + CURATION.md (all forms, laws, vocabulary)
- [x] Lane 1: beat core + beat.json + tests (5 Dec) — `flow/beat/{pool,gates,forms,negotiate}.py`
  + `contracts/beat.py` + `styles/magazine/beat.json` (7 form rows, 5 knobs) + `Style.beat`.
  12/12 tests green (falsifier, laws, knob, second consumer, extensibility), ruff clean,
  plate suite unharmed. Build lesson: a **slot** (head/flow/page) landed on the form row —
  the knob test proved a form and its rival must never price for the same room; the layout
  asks one of three questions, only the answering forms bid. Captured in the harness inbox.
  GAP-11..14 recorded in docs/composition-engine-gaps.md (content hash, salience authority,
  scene predicate, scene fixtures). Next: Lane 2 — book.py integration, the over-lead in a
  real edition.
- [ ] Lane 2: book.py integration, over-lead + leaf_room in a real edition
- [ ] Lane 3: dark room + room wash
- [ ] Lane 4: mosaic leaf
- [ ] Lane 5: jut + step (+ plane block type, ADR)
- [ ] Lane 6: phone by data
- [ ] Lane 7: judge taught + 253-article replay

**If /tmp was wiped:** mock source `/tmp/steep-mock-v8.html` must be regenerated from
`studies/immersive-reading/CURATION.md` + the materials dir; the render recipe is in
`studies/immersive-reading/TODO.md` (open with `?v=N`, materials copied to `/tmp/materials/`).

## Lane 1 (details superseded by the plan above; kept as the original frame)

Goal: the curation procedure of `CURATION.md` as code — the offer pool with spend-tracking,
the gate chain, the price, the selection, every choice recorded as `{kind, code, params}`.
Extensibility law: **a new beat form is one style row + one small geometry module; the
negotiation core does not change.** The forms are data (`beat.json`), the core is code.

Files (new): `contracts/beat.py` (BeatStyle + BeatFormRow), `styles/magazine/beat.json`,
`flow/beat/{__init__,pool,gates,forms,negotiate}.py`, `tests/test_immersive_beat.py`.
Files (changed): `contracts/style.py` (`beat: BeatStyle | None = None`), `styles/__init__.py`
("beat" in STYLE_PARTS). Renderer integration (book.py treatment) is lane 2; this lane is the
pure decision module, proven by tests: (1) falsifier — same file under two names dedupes to
one placement with a structured reason (the E/F bug); (2) preview law — a mid-story leaf is
refused, the end-page is offered; (3) cap — the second full-page leaf is refused by the row;
(4) knob test — changing only `beat.json` changes the decision; (5) second consumer — a second
story negotiates through the same core on data alone.
- [x] Mini-lane GAP-11: content hash at ingest (5 Dec) — `Quality.content_hash` (sha256 of
  the source bytes, measured in `picture_quality.measure`), `PictureFacts.content_hash`
  (additive optional, no schema bump), `facts_payload` maps it, and the beat pool's key
  prefers the digest with the fingerprint fallback. 13/13 beat tests (the digest test
  proves the exact key; the falsifier keeps the fallback), 276 picture-desk tests green.
  The E/F bug class is closed at its source, not patched downstream.
- [x] Lane 2: beat in the real flow (5 Dec) — `flow/beat/offer.py` (salience from the
  plan's reading order = GAP-12 resolved; the edition's pool excludes the cover's claim
  and the opener; the over-lead's height gate refuses a picture past the negotiated share
  with a reason, never moves material) + book.py wiring (the beat frame, the reasons into
  the colophon). Four flow tests on the morning edition: the over-lead rides a `beat.lead`
  reason, the opener is never offered, the share knob flips confirm/refuse on data alone
  (the flow's knob test), and the lead prices above the later story. 17/17 beat tests,
  7/7 plate, ruff clean. Lesson captured: the opener exclusion belongs in book.py, where
  the opener is known before the pool is built.
