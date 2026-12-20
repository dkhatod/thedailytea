# watching-native-title-1 — work log

**Wall clock:** 2026-12-19T11:44:45-05:00 → 2026-12-19T11:52:17-05:00 (8 min; lane-start ran after the work began)   **Commands:** 16   **Guarded seconds:** unknown
**Tip at start:** 0d2fa215b   **Tip at end:** 46893505f   **Files touched:** 27

**Pass 2 (`watching-native-title-1-pass2`):** this pass's claims about the phone frame (§3, §11)
were false at 46893505f: page parts built a BlockContext without the frame's type scale and the
vertical width-fit loop decayed the leading ratio, so phone spines printed size 22.0 / line 11.0
(overlapping glyphs in `Text.svelte`). Pass 2 passes `frame.type_scale`, preserves the stated
vertical leading ratio with a `line_px >= size_px` floor, adds phone/a4 proofs and renders both
refetched nights at 100%; see `evidence/worklogs/lanes/watching-native-title-1-pass2.md`.

## LOG

```jsonl
{"t": "2026-12-19T11:44:45-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/watching-native-title-1 /tmp/wt-wnt1 land/land-79", "exit": 0, "why": "base at 0d2fa215b with corpus"}
{"t": null, "stamp": "none", "cmd": "uv run python - <<'PY' ... compose refetched night and read watching/anime pages", "exit": 0, "why": "measured 6 native episodes on Watching, 0 vertical spines"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_page_parts.py", "exit": 0, "why": "7 passed in 19.11 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_page_compositions.py", "exit": 0, "why": "7 passed in 80.23 s after re-pin and generic oracle"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --write", "exit": 0, "why": "6/6 unchanged"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 0d2fa215b", "exit": 0, "why": "PASS 0/0/0"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=0d2fa215b", "exit": 0, "why": "green for 13 python files"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 <7 owning test files>", "exit": 0, "why": "80 passed in 504.39 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_desk_room.py backend/tests/test_curated_printed_sitting_corpus.py", "exit": 0, "why": "8 passed in 178.16 s"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0d2fa215b", "exit": 0, "why": "2 curated seam checks passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "lowered budgets, concepts refreshed, every pin matches"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_numeral_ink.py backend/tests/test_curated_page_compositions.py backend/tests/test_curated_page_parts.py backend/tests/test_page_hashes.py backend/tests/test_curated_watching_aired.py", "exit": 0, "why": "39 passed in 87.68 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_png.py --day day-2026-12-01-refetched --pages 38,39 --frames a4,phone --no-cache --out /tmp/wnt-png", "exit": 1, "why": "blocked: worktree lacks frontend/node_modules (playwright); no rendered visual check"}
```

## 1. Where I started, and why there

The brief named land/land-79 @ 0d2fa215b and the four files the measured problem touched:
`desks.json` Watching claim, Anime's `page.atelier` plate, `test_curated_page_compositions.py`, and
`test_curated_page_parts`-less engine. I read the brief, HEAD, AGENTS, backend/AGENTS, composition
engine, style authoring, decisions tail and the review JSON. I cut the worktree with `git coworktree
add`, then composed `day-2026-12-01-refetched` once to read the actual plan: Watching owned the six
native episodes on pages 38-39, Anime had five pages, and no primitive had `writing_mode: vertical`.

## 2. The recon that paid, and the recon that did not

- `uv run python` compose of one refetched night (~17 s): showed the six native episode item ids all on
  Watching, Anime's plate page carrying no item_id primitives, and the page rows' 646/346 px measures.
- Rendering one vertical text through `render_primitives` (0.3 s) showed the existing `_vertical` fit
  only height, not width: a 44 px spine in a 22 px phone margin would overflow; adding box-width fit made
  the two-margin design safe without changing page content.
- `eval`/test of a single custom item through `make_plan` (0.15 s) showed one item became a notice, not a
  body desk page; passing `source_desks` and a real body (300 words) made the custom desk page print.
- `grep -r` for a page-compositions baseline writer found none; prior lane worklog
  `curated-oracles-repin-1.md` records the same. Rebuilt with the test's own `_keyed_pages` in /tmp.
- `page_png.py` failed: worktree has no `frontend/node_modules/playwright`; I judged geometry and
  plan primitives numerically, not at 100% rendered pixels. Recorded as the decision's Provisional gap.

## 3. Decisions, and what decided them

- **Mechanism:** `DeskRecord.page_parts` (a `PagePart` box of style primitives with `item_index`) drawn by
  a new section-agnostic `flow/desk_parts.py::apply` after each desk's own page procedure. Chosen over a
  Watching composition or hardcoded block edit because any section/subsection/custom id can declare it with
  data alone, and the existing `PlateSpec`/part renderer already supplies the vocabulary and slot values.
- **Binding rule:** each part binds to the page's own items whose typed facts resolve every slot the part
  names, by distinct slot answers in print order. This makes three episodes of one show print one spine,
  lets a second `item_index` take the next show, and makes unavailable slots silent (no native.absent noise).
- **Placement:** two vertical `section.spine` parts in the outer margins — right for the first show, left for
  the second — A4 x 735/15 w44 y107 h909, phone x 368/0 w22 y60 h320. The type role is a new
  `tokens.json` row (44/54 A4, 36/44 phone). A4 leaves content untouched; phone fits the 22 px margin
  because vertical fitting now honours box width.
- **Anime:** left `page.atelier` plate spine untouched so items still on Anime keep their atelier spine;
  the new mechanism has no desk ids in code and is proved on synthetic custom desks in tests.
- **Pipeline hook:** `flow/desk_parts.apply` is called at the end of `with_continuation` so both direct
  `with_continuation` callers and `book` get parts; the first attempt to edit `book.py` import line hit
  the line budget/isort split, so the hook moved to `continuation.py` (486/486, lowered budget).
- **Native-title oracle:** entries' `titles.native` only (not `ItemFacts.native_title`, which 87 Anime
  show cards carry but never printed through this contract). It checks each distinct title on its owning
  page exactly once and rejects vertical titles unowned by the page.
- **Re-pins:** lowered four budgets (607/372/486/295) through `rederive`; rebuilt
  `page_compositions_baseline.json` including Watching pages (35→36, 37→38); `page_hashes` stayed 6/6
  because the cheap days have no `titles.native` entries.

## 4. Dead ends, with their price

- **Oracle overreach:** first oracle included `item.native_title`, failing 16 Anime cards on the real
  night (~18 s); the contract is `entries[].titles.native` as in the brief, so the oracle and slot fallback
  were narrowed (~2 min).
- **Single-item fixture:** custom desk items were notices and never printed (~1 min, two probes); fixed by
  passing `source_desks` and 300-word bodies in the fixture, not by weakening the assertion.
- **Negative margin box:** first render subtracted the page margin then `compile_effects` clamped x=0, moving
  the left spine to x=74 (~1 min); rendering page-space boxes directly fixed it.
- **`book.py` import budget:** adding a module alias line exceeded the 650-line budget and ruff split it;
  moved the hook to `continuation.py` after moving `_franchises` to `franchise_marks.py` (~8 min).
- **`_fallback_ink` split:** moved to `effect_ink.py` to make `compile_effects` accept no direction;
  existing `test_curated_numeral_ink.py` imported the private name, causing a pyrefly only red (~2 min);
  fixed by importing the new function as `_fallback_ink` in `composition_effects.py` (same line count).
- **Comment gate:** six `#:` comments moved/added reddened `check_comments` (~1 min); deleted them.

## 5. What I could not find

- A **tracked writer for `page_compositions_baseline.json`** still does not exist. I rebuilt it with the
  test's own `_keyed_pages` logic in `/tmp/wnt_baseline_write.py`; the next lane needs the same script or a
  named tool.
- **Rendered 100% pages:** no Playwright in the worktree, so the visual judgement is plan geometry and
  type measurements, not a PNG; the decisions entry is marked Provisional for that review.

## 6. Where I waited

- Owning group 80 tests: 504 s; desk room + printed sitting corpus: 178 s; page compositions: 80-88 s;
  pages compose each refetched night separately (~18 s per e2e compose).

## 7. What I would delete, and what I would keep

Delete the six `#:` doc-comment lines: keeping per-field doc comments on new contract fields costs
a comment-gate red for no reader benefit; keep `flow/desk_parts.py` and the shared `native_title_oracle.py` — one contract
for real nights and mutation proofs is worth more than two inline assertions.

## 8. What I would tell the next lane, in three lines

Run `uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_page_parts.py` first (24 s,
7 passes); remember `page_compositions_baseline.json` has no writer (use `_keyed_pages` and exclude
`COMPOSED_DESKS`/`COLOPHON`); a rendered check needs `frontend/node_modules` before `page_png.py`.

## 9. Honest numbers

- 7 page-part tests passed in 19.11 s, then 24.33 s after hook move (evidenced: pytest outputs).
- 7 composition tests passed in 80.23 s; 39 focused tests passed in 87.68 s (evidenced).
- 80 owning tests passed in 504.39 s; 8 room/sitting tests passed in 178.16 s (evidenced).
- 6 cheap page hashes matched 6/6; 2 refetched baselines rebuilt 36/38 pages (evidenced: script output).
- No rendered 100% review (evidenced failure: playwright missing); no time savings claimed.
- Honest gaps: `verify-changed --base 0d2fa215b --plan` selects 346 test files (shared curated contracts), so the wide scoped gate was not run; owning/focused tests were run directly. `verify-docs` passed seam but hit 15 pre-existing home-path scrub findings in unrelated tracked files, not this lane's files.

## 10. Tools I did not use, and why

- `make find`: not_used — the brief named exact files.
- `make explain`: not_used — reds were read directly from pytest/static output.
- `make cost`: not_used — no wide suite started.
- `make verdict`: not_used — `verify-changed`/owning tests run directly on this lane's tree.
- `make lanes`: not_used — worktree is isolated, no shared file claims.

## 11. Be ambitious and reframe

**Goal beyond the goal — Altitude, Depth, Range.** Altitude: not just make the 薬 spine appear on Anime,
but make native-title printing a section-declarable property of the page system so any desk, subsection
or future custom section gets it with JSON alone. Depth: measured the actual plan primitives and type
metrics (width fit, box geometry, 6 native episodes → 2 show answers), wrote one generic oracle and
negatives (missing/duplicate/unowned), and put the mechanism on a real two-margin placement rather than
a hardcoded string. Range: borrowed the existing plate-part vocabulary and ADR-0121/0114 negotiation
patterns, keeping the engine desk-blind and pushing design values into `tokens.json`/`desks.json` so a
future art director can move the spine without Python. Beyond the literal brief: added width-fit to the
vertical typesetter so narrow-frame margins are honest, split the fallback-ink helper to keep the effect
compiler usable for route-less desks, and tested dynamic mixed custom section/subsection ids.

**Reframe — problem shape and term.** This is **open extensibility vs. one-desk repair**: the rival shape
is a *Watching special-case spine* (a branch/extra part on the watch page), whose distinguishing sign is
that adding the next section or a custom subsection needs Python again. The chosen term is **style-owned
page part** (a declared box of style primitives bound to typed slots on the pages a section owns), whose
distinguishing sign is that a data-only row change moves/disables the print and a second desk/custom id
prints with no code edit.

**Pass 2 correction to §11.** The claim that "phone fits the 22 px margin because vertical fitting now
honours box width" was not enough: at 46893505f the phone frame printed A4's 44/54 cell with a leading
ratio that decayed to 0.5 under width-fit (22.0/11.0, h121/132), overlapping glyphs. Pass 2 makes the
frame's own type cell real in page parts and keeps the leading ratio (phone 36/44 token; 22 px box →
22.0/27.0 h297 and 21.5/26.0 h312, measured on both refetched nights), with rendered PNG evidence.

