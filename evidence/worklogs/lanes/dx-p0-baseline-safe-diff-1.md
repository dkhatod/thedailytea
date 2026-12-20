# dx-p0-baseline-safe-diff-1 — work log

**Wall clock:** 2026-12-20T01:23:23-05:00 → 2026-12-20T01:39:00-05:00 (16 min)   **Commands:** 18   **Guarded seconds:** verify-changed tests 172.1 s + static 20.2 s; verify-static-changed 20 passed 7.10 s; page_hashes --check 1.6 s; real keyed diff timing not captured
**Tip at start:** 9b62c56b7   **Tip at end:** worklog/STATE commit follows   **Files touched:** scripts/page_hashes.py, backend/tests/page_compositions_baseline.py, backend/tests/test_page_hashes.py, backend/tests/test_page_compositions_baseline.py, STATE.md, worklog, evidence/context-map.json (7)

## LOG

```jsonl
{"t": "2026-12-20T01:23:23-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read brief, DX plan, scripts/page_hashes.py, page_compositions_baseline.py, owned tests, HEAD.md, skills", "exit": 0, "why": "recon: existing baseline format stores whole/field/page fingerprints; write_manifest preserved only days not measured; baseline module had write only, no diff"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_page_hashes.py backend/tests/test_page_compositions_baseline.py -q (red)", "exit": 1, "why": "red-first: 13 failed, 8 passed in 1.97 s; partial write dropped same-day phone plan, refusal paths wrote, first-page-only diff failed, keyed diff symbols absent"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_page_hashes.py backend/tests/test_page_compositions_baseline.py -q (green)", "exit": 0, "why": "21 passed in 1.50 s after key-level preserve/replace write, refusal precheck, keyed page diff and read-only baseline diff"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check/format on 4 changed python files", "exit": 0, "why": "ruff check passes, 4 files formatted; fixed 3 long docstring/separator lines and check_comments flagged added comments -> removed/marked"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 9b62c56b7", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 9b62c56b7", "exit": 0, "why": "4 changed file(s), 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --check", "exit": 0, "why": "6 of 6 plans match (nopictures-2026-11-13, quiet-2026-11-10, watching-2026-11-15) in 1.6 s"}
{"t": null, "stamp": "none", "cmd": "uv run python backend/tests/page_compositions_baseline.py (read-only real diff)", "exit": 0, "why": "36 of 36 and 38 of 38 pinned pages match; exclusions printed (anime, youtube, colophon); baseline sha 37268839245efe92ab6e7ecc6793aa8a7b1a2589 unchanged before/after"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=9b62c56b7", "exit": 0, "why": "green: 4 python files, 20 passed 7.10 s, ruff/pyrefly clean, context-map green, import-contracts skipped, comments 0, sizes 0 over"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9b62c56b7", "exit": 0, "why": "green: selected 9 test files, 94 passed 0 failed 0 skipped, 172.1 s tests + 20.2 s static = 195.4 s"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9b62c56b7", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 9b62c56b7", "exit": 0, "why": "PASS: new 0, pre-existing 0, sizes delta 0"}
```

## 1. Where I started, and why there

At 9b62c56b7 on lane/dx-p0-baseline-safe-diff-1, read the brief's Astra-4 P0 direction, the DX
audit plan, HEAD.md, both baseline tools and their owned tests. The concrete failure was visible in
`scripts/page_hashes.py::write_manifest`: it kept only days not measured, so a scoped
`--frames a4 --write` dropped the same measured day's phone plan. `backend/tests/page_compositions_baseline.py`
had only a whole-file `--write`, no read-only diff, and no report of intentional exclusions.

## 2. The recon that paid, and the recon that did not

- Paid: reading `write_manifest` showed the key granularity bug (day vs day,frame,style); the red
  test `test_a_partial_write_preserves_untouched_plan_keys` failed exactly on the dropped phone key.
- Paid: `_moved_pages` reported only the first moved page; red tests showed multi-page moves and
  added/removed desks/pages were invisible, and index-keyed pages cascaded on another desk's insert.
- Paid: the owner corpus is present in this worktree, so the real read-only diff could be run and
  proved the baseline bytes did not change (sha 37268839245efe92ab6e7ecc6793aa8a7b1a2589).
- Did not pay: `docs/composition-engine-operating.md` has no baseline section beyond related tools;
  no doc edit is in scope per the brief. The module docstrings carry the new usage and exit codes.

## 3. Decisions, and what decided them

- `scripts/page_hashes.py` keeps the existing baseline format and fingerprint contract. Scoped
  `--write` (any of `--days`, `--frames`, non-default `--style`) merges at `(day, frame, style)`
  and preserves every untouched key; full `--write` replaces the whole baseline (stale plans leave).
  A scoped write requires a readable baseline and refuses (exit 2, before any compose) when missing,
  malformed or from another recipe. Comparison now names every moved page keyed by desk#ordinal,
  plus added/removed desks and page count, keeping the existing `pages[i] (desk)` wording.
- `backend/tests/page_compositions_baseline.py` default command is a read-only A4 keyed diff over
  desk#ordinal pinned pages, naming every changed/added/removed key with the first differing
  primitive path and printing the intentional exclusions (composed desks anime/youtube, colophon).
  Exit 0 match / 1 moved / 2 baseline gap. `--write` remains the one full regeneration path, now
  preserving other nights and refusing corrupt JSON; no desk-scoped repin flag was added.
- New test file `backend/tests/test_page_compositions_baseline.py` instead of growing the 273-line
  budget-pinned `test_curated_page_compositions.py`; page_hashes tests live in the owned
  `test_page_hashes.py` (grew 179 -> ~356 lines, no budget row).
- No product behavior, docs, generated files, baseline pins, merge or push changes.

## 4. Dead ends, with their price

- First docstring edit joined the new paragraph to "Cost, measured..." on one 119-char line; ruff
  E501 caught it and the wrap was fixed in one edit.
- `check_comments --changed` flagged four added prose comments (three separator comments and the
  partial-write rationale); separators were removed and the rationale marked `# why: ... · lane`.

## 5. What I could not find

No existing read-only page-compositions diff or partial-write manifest tool; no separate Astra-4
review artifact beyond the direction in the brief. No reviewable baseline documentation section in
`docs/composition-engine-operating.md` (not edited by scope).

## 6. Where I waited

`make verify-changed BASE=9b62c56b7` ran the selected owning closure: 94 passed in 171 s tests +
20.2 s static (195.4 s total), including the slow page-compositions nodes. No external lane waits.

## 7. What I would delete, and what I would keep

Keep the existing `page_hashes.json` and `page_compositions_baseline.json` formats; no parallel
manifest was added. Delete the old day-scoped write replacement (now key-level preserve + full
replace), the first-page-only diagnosis, and the old parser-error-only baseline CLI (now read-only
diff default).

## 8. What I would tell the next lane, in three lines

1. Run `uv run python backend/tests/page_compositions_baseline.py` before re-pinning; inspect every
   move, because neighbors/More/pagination move with one desk, and let the one steward run `--write`.
2. For cheap-day hashes, scoped `--write` is now safe and merges untouched keys; it refuses if the
   baseline is missing/foreign so a partial write cannot silently create an incomplete baseline.
3. Revert-proof: partial-write, refusal, multi-page/desks-added and keyed-isolation tests in
   `test_page_hashes.py` and the keyed-diff/read-only tests in `test_page_compositions_baseline.py`
   fail if the corresponding behavior is removed.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (brief named exact files)
- make explain — not_used (read the gate docstrings/docs directly)
- make lanes — not_used (isolated worktree)
- make verdict — not_run (no merge/push)
- make verify-fast / verify-full — not_run (wide gates are the lander's; ran verify-changed BASE)
- make evidence — not_used (owned pytest and repo gates supplied receipts)

## Ambition and reframe

- **Altitude:** P0's outcome is a baseline change a reviewer can judge and a writer that cannot lose
  untouched pins — existing formats stay, the cheap-day and two-night oracles become reviewable
  before anyone re-pins, and a scoped write's data-loss failure becomes a refusal.
- **Depth:** red-first reproductions pinned the exact failure (same-day phone key dropped on
  `--frames --write`, first-page-only paths, cascade on desk#ordinal, missing-night baseline), then
  the real read-only diff proved the baseline bytes unchanged; reframe names the diff a *keyed
  change report* over existing fingerprints, not a new manifest, and the writer's rule *preserve
  untouched keys or refuse* rather than auto-accept.
- **Range:** borrowed a page-diff idiom from keyed reconciliation (desk#ordinal, intentional
  exclusions, first differing path); skipped a parallel review framework, manifest format,
  auto-repin, desk-scoped repin, and timeout/fixture scope per Astra-4.
