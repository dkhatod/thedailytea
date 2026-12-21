# obligations-spike — the agent-facing gate, set up thin

**Base:** `origin/land/final5` = `90565a148` (fetched; worktree `/tmp/wt-obl`).
**Branch:** `lane/obligations-spike`. **Reckoning:** ~75 min, 2 commits (code + proof/worklog),
no merge/push.

## LOG

```jsonl
{"t": "~06:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/obligations-spike /tmp/wt-obl origin/land/final5", "exit": 0, "why": "lane worktree at the brief's base"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/obligations_check.py --verify-witnesses", "exit": 0, "why": "8/8 witnesses resolve in the sabotage catalogue"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_obligations_check.py -q", "exit": 0, "why": "19 tests, including the three red mutants"}
{"t": null, "stamp": "none", "cmd": "make obligations (clean scratch worktree at 56bf87661)", "exit": 0, "why": "accept 8/8, 29.50 s"}
{"t": null, "stamp": "none", "cmd": "make obligations (same tree with evidence/projection/zz_probe.py planted)", "exit": 1, "why": "reject naming blind-inventory-pinned; make wraps the runner's 1 as 2"}
{"t": null, "stamp": "none", "cmd": "make obligations (violation removed)", "exit": 0, "why": "accept 8/8 again, 27.75 s"}
```

**Wall clock:** ~06:00 → ~07:30 (derived)   **Commands:** 6 logged, many probes   **Guarded seconds:** unknown
**Tip at start:** `90565a148`   **Tip at end:** `56bf87661` + this log's commit   **Files touched:** 18

## 1. Where I started, and why there

The brief named the four documents to read first (`HEAD.md`, `harness.toml`, `selftest.toml`,
`explain_*` tables, `sabotage_catalogue*`, `check_sizes`, `lanes.py`, `MAP.md`, `REVIEW.md`). I read
those from the tree at the base and verified every suggested command and row id before writing a
line. The brief's premise held for the shape (frozen TOML, stdlib runner, non-gate verb, explain +
selftest registration, doc + study), but **the suggested 8-rule set is half-witnessed on this tip**:
four suggested checkers (`test_projection_census.py`, receipt test, `test_view`/docs numbers,
`test_product_facts.py`) have no sabotage row and no fixture that makes them fail, and
`test_projection_census.py` runs its writer on a clean `HEAD` worktree so a working-tree mutation
cannot red it at all. I applied the registry's own rule — no witness, no rule — and wrote eight real
rules whose witnesses are real sabotage rows. That correction is recorded in `harness/obligations.toml`
and `docs/harness/OBLIGATIONS.md`.

## 2. The recon that paid, and the recon that did not

- `scripts/sabotage_catalogue*.py` AST names (47 rows): the only witnesses that are executable
  mutations with byte-exact restore. Paid for every rule's witness field.
- `wc -l scripts/explain_provenance.py` = 699/700 and `scripts/explain_non_gates.py` = 698/700:
  adding the new target could not grow either; `explain_provenance_lane.py` moved the dataclass and
  nine lane rows, following the existing `explain_non_gates_lane.py` splice. Paid.
- timing the candidate checkers before choosing: `test_blind_inventory.py` 22 s (single test 9 s),
  `test_projection_census.py` 4.5 s, **`test_view.py` 77 s**, `tip-audit --require-tip` 4.8 s,
  `test_land_check.py` 2.2 s. The 77 s checker was dropped from the set before it was ever baked in.
- `make card ARGS=--check` exit 2 on a drifted card was make's `Error 1` wrapper, not the tool's
  contract; the recipe now echoes `obligations: exit $rc — 0 accept · 1 reject · 2 NOT MEASURED`.
- Recon that did not pay: reading `REVIEW.md` at length before checking whether any current review
  verdict had blockers matching a sabotage row — most recent verdicts were clean or about other
  lanes; the sabotage catalogue was the useful index.

## 3. Decisions, and what decided them

- **8 rules = 8 real sabotage witnesses.** The alternative (a `fixture:` pointing at something no
  test reads) would have made `--verify-witnesses` green over a false claim. Cost to reverse: low,
  adding a rule is a data edit + `--freeze --version N`.
- **`--freeze --version N` requires an explicit strictly-greater N.** A digest covers the file with
  its own `sha256` blanked; without a previous-version record the runner cannot know a bump was
  intended, so the owner states it and an equal/lower N refuses. Cost to reverse: low.
- **`--base` scopes; no base runs all.** The clean-tree proof needs `make obligations` to name every
  rule's state and cost; `--base` filters and a zero-match is exit 2 NOT MEASURED, never a green
  that measured nothing.
- **Split `CLASSES` out of `evidence/projection/census.py`.** The new script became a page-orphan
  that needed a class, `census.py` sat at its recorded 929-line budget, and the table is data —
  `evidence/projection/census_classes.py` now owns it (165 lines); `census.py` fell to 781.
- **Receipt checker = `scripts/tests/test_land_check.py`, not `make tip-audit --require-tip`.**
  `tip-audit`'s suite-receipt check is red on any lane that moved tracked files until the lander's
  `make land-suite`; the receipt test isolates the receipt rule and is green on a lane tip.

## 4. Dead ends, with their price

- **`make lane-start LANE=obligations-spike`** blocked >60 s in the capacity guard (another lane
  held CPU 4/4); killed the command and wrote the `## LOG` block by hand with `stamp: "none"`.
  Price ~60 s.
- **Generated card order moved** when provenance rows were spliced first: `make card --check` went
  red on ordering, not content; `CARD_WRITE=1 make card` re-rendered it (15 lines, 1 140 B). Price
  5 min including the double-check that no row was lost.
- **Census re-derive after the Makefile legend edit**: the first commit's `census.json` was stale
  relative to the amended Makefile, so `test_projection_census.py::test_the_committed_census…`
  red in `verify-changed`. Re-derived again and updated the doc's seven drifted numbers. Price one
  25 s verify-changed run + ~10 min diffing the doc.
- **`make obligations` exit code through make**: the runner exits 1 on reject but make reports 2
  for any failed recipe; the legend line on stderr is the fix, learned from `card`/`denominator`.

## 5. What I could not find

- A witness that makes `scripts/tests/test_projection_census.py` fail on this tree: the test runs
  `evidence/projection/census.py` inside `git worktree add --detach HEAD`, so a working-tree
  sabotage mutation is invisible to it, and no catalogue row mutates `docs/projection-layer-design.md`
  or `evidence/projection/census.json`. A tool that would have stopped the search: a catalogue
  coverage query `sabotage --target tests/...` or a fixture named on the test itself. Same gap for
  receipt, product-fact count and docs-numbers obligations: they need sabotage rows (owner review,
  because they move the sabotage wall) before they can enter this registry honestly.
- An existing `checker_digest` exposed by any checker tool: none here; the field is reserved and
  documented, the `sabotage:<row-id>` link is the owner link today.

## 6. Where I waited

- `make lane-start` in the capacity guard: >60 s, abandoned (see §4).
- `make verify-changed BASE=90565a148`: ~40 s capacity wait plus ~155 s selected tests (includes
  `test_view.py`'s 77 s, selected because `scripts/view.py`'s census budget line moved).
- Proof runs: 29.50 s accept, 27.90 s reject, 27.75 s restore — 24 s of each is
  `scripts/tests/test_blind_inventory.py` (its single unpinned-file test is 9.2 s; the whole file
  is kept because the rule is the whole inventory).

## 7. What I would delete, and what I would keep

- **Delete:** the 22 s whole-file blind-inventory checker from this spike's default run could be a
  9 s targeted test if a later gate wires it into every commit; today it is a manual verb and the
  full file is the honest rule.
- **Keep:** `--verify-witnesses` as its own mode and on every run — it is the one check that stopped
  four rules from entering with unprovable witnesses, at 0.1 s.

## 8. Three lines for the next lane

1. Run `scripts/obligations_check.py` on a *clean* worktree at your tip before claiming accept;
   `test_projection_census.py` compares against `HEAD`, so uncommitted `census.json` is a false red.
2. If you add a Makefile target, expect the provenance/explain tables to be at their 700-line
   budgets (`explain_non_gates.py` 698, `explain_provenance.py` 699) — splice a sibling table, do
   not raise a ceiling; re-render the card (`CARD_WRITE=1 make card`) and re-derive.
3. To add one of the four certificate-style obligations, add its sabotage row first (the row is the
   witness); then `make obligations ARGS="--freeze --version 2"` after editing `harness/obligations.toml`.

## 9. Estimates

- Evidenced: obligations runner 485 lines, 19 tests 0.65 s, clean accept 29.50 s wall; reject
  27.90 s; restore 27.75 s; witness verification 8/8 in 0.1 s; checker costs 0.08–23.4 s (blind
  inventory dominates). `verify-changed` selected 18 test files/246 tests, 155 s, 2 red before the
  fixes in §4.
- Unevidenced: time to review the spike and decide the gate wiring; cost of adding sabotage rows
  for the four missing witnesses; whether a claim-carried digest needs a `--freeze` claim field or
  just the file digest.

## 10. Tools I did not use

- `make find` — `not_used`: the brief named every file to read and the sabotage catalogue was the
  index for witnesses.
- `make explain` — `not_used`: read `explain_non_gates*.py` and `explain_provenance.py` directly to
  place the row.
- `make cost` — `not_used`: timed each candidate checker once by hand; the 77 s `test_view.py` was
  rejected on that reading.
- `make verdict` — `not_used`: this spike is a declared non-gate; no land verdict was asked for.
- `make lanes` — `not_used`: single-lane worktree, no shared file claims to check.
