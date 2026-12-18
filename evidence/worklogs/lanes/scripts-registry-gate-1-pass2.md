# scripts-registry-gate-1-pass2 — work log

**Wall clock:** 2026-12-17T21:21:29-05:00 (lane-start written at the end; work began ~20:50) → ~22:10 (~80 min)   **Commands:** ~55   **Guarded seconds:** ~1200
**Tip at start:** dc03238a2 (`origin/land/final5`, merged into the lane tip 10564075f)   **Tip at end:** this log/STATE commit   **Files touched:** 92 in the merge + 8 pass-2 edits

## LOG

```jsonl
{"t": "2026-12-17T21:21:29-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~20:50", "stamp": "derived", "cmd": "git coworktree add -b lane/scripts-registry-gate-1-pass2 /tmp/wt-srg1p2 lane/scripts-registry-gate-1; git merge --no-edit origin/land/final5", "exit": 0, "why": "9 conflicts exactly as the review predicted"}
{"t": "~21:00", "stamp": "derived", "cmd": "resolve 4 hand conflicts (census.py, rederive_docs.py, HOWTO-tooling.md, CONTEXT.md) + 5 derived via --ours", "exit": 0, "why": "floor CONCEPTS_JSON + lane inventory step; census.py back to 777"}
{"t": "~21:05", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (first pass)", "exit": 1, "why": "size pins refused: evidence/projection/census.py merged 778 exceeds recorded budget 777 — trimmed to 777, then rc 0"}
{"t": "~21:10", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 1, "why": "§4 index Reads cell kept docs/concepts.md by hand after --ours; census groups say scripts/concepts.json -> edited the cell, 10 passed"}
{"t": "~21:20", "stamp": "derived", "cmd": "mutation: remove base>OPENING_CEILING check -> pytest -k rebased_opening", "exit": 1, "why": "red proof for the ratchet loophole fix; restored -> 18 passed"}
{"t": "~21:25", "stamp": "derived", "cmd": "real register base 193 + ceiling 193 -> scripts_inventory.py --gate", "exit": 1, "why": "base_ceiling 193 exceeds pinned cap 186; restored rc 0"}
{"t": "~21:30", "stamp": "derived", "cmd": "rederive.py at committed tip 8aba01f38 -> tip-audit reads sabotage, parameter-proofs, scenarios, parity", "exit": 0, "why": "stamps refreshed at 8aba01f38; committed as 756b2e81b"}
{"t": "~21:40", "stamp": "derived", "cmd": "rederive.py at 756b2e81b", "exit": 0, "why": "every pin matches; walls-refresh 0 of 4"}
{"t": "~21:50", "stamp": "derived", "cmd": "check_sizes --changed dc03238a2; verify-static-changed BASE=dc03238a2; static_delta --base dc03238a2; harness check --fail-on-seam; tip_audit --require-tip", "exit": 0, "why": "0 over budget, census 777/700 named debt; static delta PASS; seam 0; tip-audit 81/82 sole red = suite receipt (lander)"}
```

## 1. Where I started, and why there

The review (`reviews/scripts-registry-gate-1.json`) at `10564075f` gave 0 blockers and five
followups; the brief turned them into a pass-2 merge onto `origin/land/final5` @ `dc03238a2`
(9 conflicts: 5 derived, 4 hand) plus three closures. I read the review, the original brief, the
lane's STATE.md and the lane's worklog before touching the worktree.

## 2. The recon that paid, and the recon that did not

- **Paid:** checking the budget row for every conflicted file *before* running rederive
  (`grep scripts/rederive_docs.py scripts/size_budgets.json`) — it showed 112 and 160, so the
  114/161 collisions were trimmed by hand first; the only refusal left was census.py 778 vs 777,
  found by rederive in one second.
- **Paid:** diffing the projection doc floor-vs-merged after the census test failed — the §4
  Reads cell is hand-written by design (`projection_doc.section4_rows` keeps it), so the stale
  `docs/concepts.md` cell was a merge-resolution miss, not a tool bug.
- **Did not pay:** trying to count gates by grepping script stems in `explain_gates.py` — targets
  are hyphenated (`check-sizes`), so stems undercount; the review's 33/42 finding stands and the
  fix is wording (target-level catalogue), not a new instrument row.

## 3. Decisions, and what decided them

- **Pin `base_ceiling` as a module constant (`OPENING_CEILING = 186`) and refuse `base > pin`.**
  It closes the review's loophole (base+ceiling moved together) without breaking scratch trees
  that use small bases (a lower base only tightens the ratchet); `scripts_inventory.py` stays at
  466/466 by trimming its docstring.
- **MAP Graduation bullet reworded, not an `[[instrument]]` row added:** `explain_gates.py`
  catalogues make targets/CI steps, not script files; only 7/42 role=gate rows are named there
  and 35 have selftest rows, so declaring 33 new instruments would be paperwork, not a gate.
- **Restore the lane's 5-line `skip` block in census.py** (floor's form was semantically identical
  and one line longer): 777 lines matches the lowered 777 budget without touching the budget.

## 4. Dead ends, with their price

- First `rederive.py` run took ~10 s and stopped at size pins (census 778/777); recomputing
  `base_ceiling` arithmetic from raise rows was a dead end — the required raise rows are already
  counted, the base was the hole.
- Tried to make the rederive-at-tip fixpoint by re-committing stamps: committing `tip_stamps.json`
  moved the tip again; `rederive` at the new tip was green and reported 0/4 walls to re-read
  (~0 s), so the stamp commit is the fixpoint, not a loop.

## 5. What I could not find

- No conflict in `harness/scripts.toml` or `scripts_inventory.json`, as the brief promised.
- `evidence/suite_green.json` stays stale at this tip by design: the lane never runs
  `make land-suite`; the receipt is the lander's.

## 6. Where I waited

- `rederive.py` at `8aba01f38` ran four wall reads (~273 s: sabotage 175 s, parameter-proofs
  61 s, scenarios 7 s, parity 12 s). `test_land_train_derived_docs.py` took 86 s; the owning
  scripts tests 53 s.

## 7. What I would delete, and what I would keep

- Keep `OPENING_CEILING` in `scripts_inventory.py` (the gate owns the anchor) and the new
  scratch-tree test; delete nothing else. The duplicated HOWTO blocks belong to
  `howto-tooling-duplicate-1` (`8c13c9860`); I edited both copies identically so either order
  lands cleanly.

## 8. What I would tell the next lane, in three lines

- Resolve derived pins `--ours` and rederive; but any **hand-written cell** in a conflicted doc
  (§4 Reads in `projection-layer-design.md`) can still be stale — run the owning test, not only
  the writer.
- Check the recorded budget of every conflicted code file before the first rederive; trimming
  two docstring lines is cheaper than a refused run.
- A clean-tree rederive after a derived commit is cheap when no wall input moved: it prints
  `0 of 4 wall(s) to re-read` and exits 0.

## 9. Pass 2 — closing the review followups

- **Ratchet loophole (followup 1):** `OPENING_CEILING = 186` anchor + `base > pin` refusal;
  new test + mutation (red when check removed, 18 pass restored); real register base 193 +
  ceiling 193 → `--gate` rc 1.
- **MAP Graduation bullet (followup 2):** `explain_gates.py` catalogues gates by make target or
  CI step (never by script file); a gate with no verb (`scripts_inventory.py`) is reached through
  its test and row.
- **HOWTO order sentence (followup 3):** both copies name the scripts census step before census;
  the duplicated page belongs to `howto-tooling-duplicate-1`.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the review named every conflict and followup)
- `make explain` — not_used (no red gate to explain; tip-audit named the suite receipt)
- `make cost` — not_used (four wall reads ran inside rederive; owning tests < 60 s)
- `make verdict` — not_run (no merge question; no claim file in this lane)
- `make lanes` — not_used (lane owns /tmp/wt-srg1p2)

