# land-q54 — `lane/view-claims` rebased onto a moved `land/final5`; every conflict was a derived number

Lane `land-q54`, worktree `/tmp/wt-lq54` (own), branch `lane/land-q54`, landed `lane/view-claims`
@ `6793893f7` (never pushed; local branch). **Base:** `origin/land/final5` = `b88af8a04` (the brief
named `3fa1113ef`; moved by land queues 51/52/53). Rebase → merge `--no-ff`, push
`HEAD:refs/heads/land/final5`.

## What the rebase cost

Six lane commits replayed on `b88af8a04` (merge base `6f6c48204`); four conflicted, and every
conflict was the same class — a **re-derived number or stamp, not a prose choice**:

| conflict | base said | lane said | resolution |
|---|---|---|---|
| `STATE.md` (×2) | land-q53's state | view-claims' lane state (`97479997c`, `view.py` 405 L) | base kept in the lane commits; this landing writes its own at the tip |
| `docs/projection-layer-design.md` §3/§6 | `probes/engine_ab.py`, `evidence.py` IR `lanes_ledger,receipts`, tip-audit `54·24·3·10·17`, sum 262 | pre-rename `scripts/engine_ab.py`, `51·24·3·10·14`, sum 258 | took the base's prefixed path and counts; `census.py` + `rederive.py` then re-derived the real numbers at the rebased tree |
| `evidence/projection/census.py` / `.json` | `tip-audit checks 65` | `63` (its own rebase's read) | took 65 (the rebased tree runs 65 checks); census.json re-derived |
| `scripts/tests/test_view.py` | walls baseline docstring `65 checks` | `63 checks` | took 65 — same baseline byte count 413 B |
| `scripts/tip_stamps.json` | four walls at land/final5 shas | walls read at `5f35fb55f` | took the base's stamps; the lane's walls-refresh commit went **empty** and was dropped, replaced by a real refresh at the rebased tip |

The lane's `knob->parameter` walls-baseline commit (`5c21d500e`) also replayed empty: its changes
were only to lines already re-derived from the base.

## Re-derived at the rebased tip (`3ef2a243b`)

- `scripts/rederive.py`: census updated (94 in universe), `EXPECTED 168` unchanged, reachable
  `295/9/1/2` unchanged, report green.
- The view-claims worklog is itself a **tip-audit record**: census read tool tip-audit consumers
  **55 · 24 · 3 · 10 · 18**, sum `83 + 82 + 55 + 43 = 263`, `orphan_lines 38587` (base `38498`);
  this landing worklog adds one more record, so the landing commit re-derives **56 · 24 · 3 · 10 ·
  19**, sum 264.
- §3 `evidence.py` IR reads `receipts` alone: pass-2 tightened `lanes_ledger` to quoted/identifier
  matches, and `evidence.py`'s `tea-lanes` mention is a backticked prose word. Doc row corrected
  to census, not the reverse.

## The brief's premise I could not reproduce

The brief says pass 2 fixed doc §4's `claims` row to **Folded 1**. The tip says
`| claims | claims.jsonl (the lane ledger tea-lanes is not read: make lanes stays that page) |
claims, lanes | 2 |`. The Reads cell and the test docstring name the ledger unread, and the census
IR for `view.py` is `claims,explain_tables,parameter_proofs,reds,registry,reviews,tip_stamps` (no
`lanes_ledger`) — those two over-claims are fixed. The **Folded 2** column is owned by
`evidence/projection/census.py::VIEW_GROUPS` (`folded = len(modules)`), and
`test_projection_census.py` asserts `folded == len(modules)`; changing it is a census group redesign,
not a rebase resolution. Reported, not redesigned here.

## Walls re-read at the rebased tip — all four, because Makefile moved

`make walls-refresh` at `3ef2a243b`: all four stale (1 of n inputs changed: **Makefile**, the new
`view` target). Re-read green: sabotage **43/43, exit 0** (105.1 s in refresh, 143.8 s re-run at
`79ba5f024` on the same input tree), parameter-proofs 17/17, scenarios 49 cases, parity 76 passed.
Stamps recorded at `3ef2a243b`; `tip-audit --require-tip` at `79ba5f024` → **65/65, 0 red, 0 of 4
STALE, exit 0**. No red reading signed.

## Checks at the rebased tip (`79ba5f024`)

- owning tests `test_view.py test_view_failures.py test_view_claims.py test_projection_census.py
  test_script_cli_imports.py` → **62 passed**
- `view claims --full` cmp `harness/bin/claims.py` **identical, 504 B**; real temp-root corrupt
  register probe: claims.py exit 2, `view.main(["claims", ...], root=tmp)` exit **2/2/2/2** in
  brief/full/json/map (the module `main` takes `root=`; there is no CLI `--root` flag — a CLI
  probe with `--root` returns the unknown-flag exit 2, which proves nothing)
- parity trio **76 passed** · `check_sizes --changed b88af8a04` **0 over budget** (4 files;
  `census.py` 929 L is recorded debt, unchanged from base) · ruff check 0 · ruff format 0
  (2 371 files) · pyrefly 0 errors · reachable `--check` as pinned · `report.py --check` green
- `rederive.py`: census/EXPECTED/reachable/report unchanged, `walls-refresh: 0 of 4 to re-read`

## Three lines for the next lane

1. Every conflict in this rebase was a number the census owns; resolve to the **base's newer
   shape**, then let `census.py` recompute — never paste the lane's pre-rebase count.
2. A landing worklog mentioning `tip-audit` moves its own consumer count; re-derive after adding
   it, and update §6's row *and* the sum line.
3. A CLI probe of `--root` on `view.py` exits 2 for the wrong reason — the temp-root probe is
   `view.main(..., root=tmp)` in Python (see `test_view_claims.py`).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T13:38:30-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "65/65, 0 red, 0 of 4 STALE at 79ba5f024"}
```
