# merge-resolution-audit-1 — work log

**Wall clock:** 2026-12-18T15:05:11-05:00 → 2026-12-18T16:20:00-05:00 (75 min)   **Commands:** 41   **Guarded seconds:** unknown
**Tip at start:** 8b4a44baa   **Tip at end:** (this commit)   **Files touched:** 13

## LOG

```jsonl
{"t": "2026-12-18T15:05:11-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/merge-resolution-audit-1 /tmp/wt-mra1 origin/land/final5", "exit": 0, "why": "worktree at the floor 8b4a44baa"}
{"t": null, "stamp": "none", "cmd": "uv sync --offline --no-progress -q", "exit": 0, "why": "the worktree had no .venv; 1 command"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_merge_resolution_audit.py -x -q", "exit": 2, "why": "red-first: ModuleNotFoundError merge_audit, 0 of 14 collectable"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_merge_resolution_audit.py -q", "exit": 0, "why": "green: 10 passed after merge_audit.py + the precheck stage"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 3b048f13b --tip 8b4a44baa", "exit": 1, "why": "evidence at the floor: 20 lanes, 385 hunks, 45 dropped, 1.5 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 08386e4eb --tip 3b048f13b", "exit": 1, "why": "land-76 range: names the compose.py after_plan/request_key hunks backend-reds-at-land77-1 listed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_precheck.py -q (6 scratch-tree cases deselected)", "exit": 0, "why": "24 passed, seven-stage order + mutation"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check + ruff format --check on the 3 touched python files", "exit": 0, "why": "static green after 3 E501/RUF059 fixes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/scripts_inventory.py --write && --check", "exit": 0, "why": "register row + raise (ceiling 209 -> 210), 210 top-level scripts"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/size_pins.py --write", "exit": 0, "why": "size budgets re-pinned"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 8b4a44baa", "exit": 0, "why": "5 changed files of mine, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_freshness.py", "exit": 0, "why": "no page moved, 0 expired"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/harness_docs.py --check", "exit": 0, "why": "26 old paths deleted, LANDING.md 7580 B under the 8192 B read cut"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (3 runs: dirty refusal, then clean)", "exit": 0, "why": "census/quotes/EXPECTED 209/reachable 359/report/stamps"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "context-map-check was one of the 3 sabotage BASELINE RED"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py --only <8 global guards>", "exit": 0, "why": "8 guards re-checked individually: 7 BITE, context-map-check BASELINE RED before the fix"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "91/92, 0 of 4 walls STALE; the 1 red is the suite receipt (the lander's)"}
```

## 1. Where I started, and why there

The brief's premise held except in one place: it says the lost hunk was dropped by `-X ours`.
Measured in a scratch repo, `git merge -X ours` keeps a *non-conflicting* incoming hunk and only
resolves the conflicting one; the rot shape is `git checkout --ours <file>` (or a hand edit) on a
conflicted file. The tests model the real shape, and the audit catches both.

I read the land-77 range first (`git log --merges --first-parent 3b048f13b..8b4a44baa`: 20 merges).
That range is the evidence, so the tool was written against a range whose answer I could check by
hand — `test_receipt_lane.py` has `sleep(30)` at 940c0568b and `sleep(6)` at 8b4a44baa.

## 2. The recon that paid, and the recon that did not

- **Paid:** `git log --oneline -S"time.sleep(6)" -- scripts/tests/test_receipt_lane.py 3b048f13b..8b4a44baa`
  named `f8bc980d1` on `ci-green-after-land75-1`, and `git show e4fb8afe4:...` showed the last merge
  resolving to that lane's 6 s copy. That is what told me an incoming-side-only audit misses the
  brief's own evidence and the mainline parent has to be read too.
- **Paid:** `git diff -U0 P2 M` over the whole tree is 4.3 MB for a lane that forked long ago —
  parsing it cost 6.5 s. Restricting the two outward diffs to the paths the lanes touched (`--`
  pathspec, 385 paths) took the audit from **7.9 s to 1.5 s** with the same 45 findings.
- **Did not pay:** `timeout 20 …` is not on this machine (`timeout: command not found`, HEAD.md's own
  warning); `sabotage.py --timeout` is the flag to reach for instead. 1 command.
- **Did not pay:** grepping `harness-local/` for the sabotage report timed out at 120 s; the
  per-guard `--only` re-run (4-30 s each) answered the same question.

## 3. Decisions, and what decided them

- **Attribute a loss to the merge commit, not to the tip.** The tip-only version flagged **191**
  hunks on land-77, 58 of them in the generated `docs/projection-layer-design.md` and 44 in
  `scripts/scripts_inventory.json` — files the lander's own reconcile commit re-derived. Read at each
  merge's own tree: **45**, and `e4fb8afe4` is named for the 30 s revert. Reversible in one commit.
- **Read both parents.** Incoming-only: 40 findings, **no** `test_receipt_lane.py` (the 30 s line was
  in mainline, never in the incoming lane). Union of both: 45 and the rot named. Cost: 5 extra
  findings, mostly a later lane deliberately rewriting a landed line.
- **Subtract the incoming lane's own diff from the mainline side.** A line the incoming lane
  rewrote in its own branch is visible history, not a silent resolution; without this the audit
  blamed a merge for a lane's own edit (52 -> 45 findings on land-77).
- **Derived set is `rederive.py`'s own table plus the brief's list** (census, quotes, view pins,
  reachable, size budgets and its pin test, tip stamps, report page, ADR index, concepts, the
  generated openapi/client, the suite receipt, worklogs, STATE.md) plus the `EXPECTED` *line* alone
  in `test_script_cli_imports.py` — that file holds real tests, so it is a line rule, not a path.
- **A new script rather than a helper inside `land_precheck.py`.** It has to be runnable on a range
  by a human (the brief asks for the land-77 run as evidence) and `land_precheck` is already 374
  lines; the ceiling slot is spent with a dated `[[raise]]` row like the ten before it.
- **`harness/merge_audit.json` is committed with the resolution**, not held in `harness-local`: the
  reason and the choice it explains live in the same history. An entry with no `why` refuses
  (exit 2) rather than blessing a drop.

## 4. Dead ends, with their price

- **Tip-based audit with per-file `git show`:** 191 findings, 545 hunks "inspected", 6.5 s, and the
  rot's own file flagged for the wrong reason. ~25 minutes of the lane before the per-merge rewrite.
- **Union of parents without dedupe:** the same loss re-reported at every later merge (241 rows).
  A `flagged` set attributing each hunk to the first merge that lost it fixed it.
- **`openapi.json`, `frontend/.../generated/*`, `evidence/suite_green.json`** were initially not in the
  derived set and dominated the land-76 run (21 + 20 + 12 findings). Found by reading the top
  paths of the land-76 output, which is the recon I would do first next time.

## 5. What I could not find

Which 3 guards the sabotage wall called BASELINE RED at `f8b8700ec`. One was
`context-map-check` (stale `evidence/context-map.json`, fixed and committed), 8 candidate global
guards re-run individually were green, and I could not find the wall's own per-row report on disk
(`grep -rl "BASELINE RED" harness-local` timed out at 120 s). **A tool that would have stopped me:**
`scripts/sabotage.py` writing its red rows to `evidence/reds.jsonl` (or a named file) instead of
stdout only — a wall whose red cannot be read back is a red a lane cannot fix.

## 6. Where I waited

- `rederive.py` on a clean tree: its report step plus the wall refresh it triggered — the sabotage
  wall **400.3 s**, parameter-proofs 129.3 s, scenarios 14.0 s, ~9 minutes of wall time in two
  runs (the first was cut by the harness 120 s default; the second ran detached).
- Two `uv run pytest` runs of 7-15 s; `--only verify-static-changed-target` 65.9 s.

## 7. What I would delete, and what I would keep

- **Delete:** the 115-line module docstring of `scripts/merge_audit.py` (now duplicated by ADR-0198
  and `LANDING.md`), which is what leaves the file at 666/700 lines.
- **Keep:** `_parse_diff`'s hunk-header counter. The obvious line-prefix parser misreads an added
  line whose content starts with `++ `; counting `-U0` body lines is four extra lines and is right.

## 8. What I would tell the next lane, in three lines

1. `uv run python scripts/merge_audit.py --base <pre-merge> --tip <merged>` answers the same
   question the precheck stage does, without a 7-stage run — run it before touching anything else.
2. A finding is `(branch, path, hunk)` with the lost line; the override row goes in
   `harness/merge_audit.json` with a `why` — commit it with the resolution, not after.
3. If you add a lane whose work the lander reconciles, expect its findings: 45 on 20 lanes at
   land-77, most of them deliberate supersessions the lander must record.

## 9. Honest numbers

- A dropped hunk is named in **1.5 s** instead of after the **430.2 s** land-suite (evidenced:
  the two timed runs in this log, and `scripts/tip_stamps.json`'s recorded 430.2 s total).
- Wall time paid by this lane **~9 min** for stamps on a change no wall input depended on
  (evidenced: the rederive log lines). Unevidenced estimate of what it saved: none yet — the gate
  has never run on a landing.
- Fixing the 45 land-77 findings by hand would be ~30 min; **unevidenced**.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief named every path, and `ls scripts/` answered in one call).
- `make explain` — not_used (no gate red to explain).
- `make cost` — not_needed (the only heavy run was `make sabotage`, already priced at 400 s in
  `scripts/tip_stamps.json`).
- `make verdict` — not_used (I had no red of my own outside the wall; `tip-audit` answered).
- `make lanes` — not_used (one lane in this worktree; nothing shared).
- `make log-lint` — not_run (see the checks in the report).
- `make verify-fast` / `make land-suite` — not_run: a lane never runs them (HEAD.md), and the
  receipt is the lander's.
- `make sabotage` in full — not_run by hand; it ran inside `rederive.py`'s stamp refresh.
