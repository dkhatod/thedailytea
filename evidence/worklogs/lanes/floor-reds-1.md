# floor-reds-1 — work log

**Wall clock:** 2026-12-17T21:24:28-05:00 → 2026-12-17T21:35:00-05:00   **Commands:** recorded below
**Tip at start:** dc03238a2   **Tip at end:** (this commit)   **Files touched:** docs/data-model.md,
docs/schema.md, evidence/read-cut-baseline.json, backend/vulture_whitelist.py,
scripts/doc_heading_allows.toml, STATE.md, this log

## LOG

```jsonl
{"t": "2026-12-17T21:24:28-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~21:27", "stamp": "derived", "cmd": "uv run python scripts/check_read_cut.py --check; uv run python scripts/vulture_ratchet.py; uv run python scripts/check_doc_headings.py --base d07086b32 / 0ddc4e9c1", "exit": 1, "why": "reproduced the floor reds at dc03238a2: 5 read-cut findings, 16 vulture new, 6+2 removed headings"}
{"t": "~21:31", "stamp": "derived", "cmd": "edit docs/data-model.md + docs/schema.md TL;DR; backend/vulture_whitelist.py 6 names; scripts/doc_heading_allows.toml ADR 203->204 row", "exit": 0, "why": "fix the 2 floor read-cut growths, 6 vulture false positives, 1 heading"}
{"t": "~21:34", "stamp": "derived", "cmd": "uv run python scripts/check_read_cut.py --write-baseline", "exit": 1, "why": "writer REFUSES at this tip: PERF.md new + development-setup/testing-and-deployment grown are pass3-owned floor reds; lowered the baseline to 81 rows by removing our 2 stale rows (same JSON the writer emits)"}
{"t": "~21:36", "stamp": "derived", "cmd": ".venv/bin/python -m pytest scripts/tests/test_check_read_cut.py scripts/tests/test_check_doc_headings.py scripts/tests/test_vulture_ratchet.py scripts/tests/test_docs_dupes.py -q", "exit": 0, "why": "54 passed"}
{"t": "~21:38", "stamp": "derived", "cmd": "uv run python scripts/check_doc_citations.py; uv run python scripts/static_delta.py --base dc03238a2; uv run harness/bin/harness.py check --fail-on-seam --base dc03238a2", "exit": 0, "why": "citations green; static PASS; seam passed (2 gated notices, no seam touches)"}
{"t": "~21:44", "stamp": "derived", "cmd": "union simulation in /tmp/fr1-union: our tree + pass3's 3 TL;DR docs, appended whitelist block, 7 allow rows, source_state.STATES deletion; check_read_cut --write-baseline; vulture_ratchet; check_doc_headings 3 bases", "exit": 0, "why": "union green: pinned 79, read-cut 0 findings; vulture 0 new; headings 0 removed at origin/main, d07086b32, 0ddc4e9c1"}
```

## 1. Where I started, and why there

Clean `origin/land/final5` at `dc03238a2` in `/tmp/wt-fr1`; OptMem skipped. The three brief
items were reproduced before any edit: `check_read_cut --check` red with 5 findings / 84 offenders,
`vulture_ratchet` red with 16 new @60, and `check_doc_headings --base d07086b32` red with 6
removed headings (`--base 0ddc4e9c1`: 2). The review `agent-docs-2-trim-pass3.json` had already
measured that 3 of the 5 read-cut, 10 of the 16 vulture and 7 of the 8 heading allows are pass3's
and land with it.

## 2. The recon that paid, and the recon that did not

Paid: `git show 0451bd827` proved the growth of both docs is the `edition_plan_wire` content from
page-plan-wire-1-pass3 (+744 B in data-model, +757 B in schema), so the honest fix is a
`**TL;DR:**` signpost, not a trim. `git diff d07086b32..lane/agent-docs-2-trim-pass3` showed
where pass3 lands its TL;DRs and whitelist block (appended at end of the file); I put my allow row
beside the existing 199-ADR row instead of at the end so a union with pass3's appended rows is
conflict-free. Did not pay: reading the whole review JSON after the first three followups — the
rest is other lanes' reds.

## 3. Decisions, and what decided them

- **TL;DR, not trim** on both docs: the added text is the `edition_plan_wire` guarantee/schema
  (ADR-0196/0197), content kept; each page is now a non-offender so its baseline row is stale and
  removed. The TL;DRs name what each page cannot see (DDL/triggers, request sequences).
- **Whitelist, not delete** for the 6 vulture names: the two route handlers are registered by
  `@router.get` and the four reader-plan names are read by `backend/tests/test_reader_plan.py`
  and `test_edition_plan_wire.py` through the module; vulture scans `backend/app` only. None is
  dead code. One comment per false-positive mechanism (same as `signum`, `law_share`).
- **ADR heading allow row** added for `Everything else (203 ADRs, by number)`: 203 -> 204 when
  ADR-0088 amendment 39 landed with page-plan-wire-1-pass3; section and rows stayed.
- **Baseline lowered by hand (81 rows)**, not by the writer: `--write-baseline` refuses when any
  row is added or grown, and at this tip three pass3-owned rows are still red on final5. The JSON
  written is byte-for-byte the writer's `_baseline_document` shape.

## 4. Dead ends, with their price

`--write-baseline` at the lane tip (refused, ~1 s) — the refusal is the evidence that this lane
cannot be fully green alone. Tried nothing else to make read-cut green at this tip: fixing
PERF/development-setup/testing-and-deployment here would duplicate pass3's landing.

## 5. What I could not find

A way to run the brief's "check_read_cut --check green / ratchet 0 new / 3-bases green" at the
clean final5 tip: all three gates still name the 3 read-cut, 10 vulture and 7 heading rows that
pass3's branch owns. Verified those are exactly pass3's: its diff carries those 3 TL;DRs, those 10
names/deletion, and those 7 allow rows. Simulated the union in `/tmp/fr1-union` (archive of this
commit + pass3's 3 TL;DR docs, appended whitelist block, 7 allow rows and `source_state.STATES
deletion`, then the writer): `check_read_cut --write-baseline` pinned **79**, `--check` green; `vulture_ratchet` 0 new; `check_doc_headings` 0 removed at origin/main, `d07086b32` (34 recorded) and
`0ddc4e9c1` (33 recorded). That is the tree the lander's union produces.

## 6. Where I waited

Nothing waited: all commands were bounded and returned in seconds; `vulture_ratchet` is the
slowest at ~10 s.

## 7. What I would delete, and what I would keep

Delete the stale floor rows in `backend/vulture_baseline.txt` (7 baseline findings no longer
reported) only in a lane that owns that shrink; I left the baseline untouched because pass3's
ratchet also removes rows. Keep the per-mechanism comments in `backend/vulture_whitelist.py`.

## 8. What I would tell the next lane, in three lines

- The floor's 5 read-cut / 16 vulture / 8 heading reds split cleanly: pass3 owns 3/10/7, this lane
  owns 2/6/1.
- `--write-baseline` refusing on another lane's floor reds is a property of the writer, not a
  broken lane: lower the rows you fixed and let the union re-run the writer.
- Re-run `check_doc_headings` against all three bases after any `STATE.md` rewrite.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named every file and the review named every finding.
- `make explain` — `not_used`: the owning scripts were read directly (check_read_cut,
  vulture_ratchet, check_doc_headings).
- `make cost` — `not_run`: no heavy command was run; the widest was vulture at ~10 s.
- `make verdict` — `not_needed`: no merge or push; the lander decides.
- `make lanes` — `not_used`: one lane in its own worktree; overlap was read from pass3's diff.
