# extraction-probes-1-pass3 — work log

**Wall clock:** 2026-12-17T16:20:00-05:00 → 2026-12-17T18:55:00-05:00 (~155 min)   **Commands:** 26   **Guarded seconds:** ~900
**Tip at start:** 79b754cb9   **Tip at end:** see `git log -1`   **Files touched:** STATE.md, docs/projection-layer-design.md, merge resolutions (provenance rows JSON, trial_report.py, derived docs/pins), this worklog

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/extraction-probes-1-pass3 /tmp/wt-ep1p3 lane/extraction-probes-1-pass2", "exit": 0, "why": "worktree from reviewed pass2 lane"}
{"t": null, "stamp": "none", "cmd": "git merge --no-edit origin/land/final5", "exit": 1, "why": "10 conflicts (docs/adr/README, concepts, projection doc, census, explain_provenance.py, reachable_pins, test_check_sizes_write_tree, tip_stamps, trial_report, view) — resolved derived/docs/pins to final5, projection doc kept --ours with citation repaired, provenance rows JSON drops final5's 4 deleted targets, trial_report keeps grab-probe and drops faces"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 1, "why": "STATE.md:31 stale backticked explain_provenance.py:569 citation (blocker) — reworded to drop it and pointed the projection doc at scripts/explain_provenance_rows.json:863"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_doc_citations.py -q", "exit": 1, "why": "2 failed / 12 passed before rederive (concepts ledger stale after the ingest split merge); fixed by rederive"}
```

## What changed
- **STATE citation fix:** `STATE.md` no longer backticks the past-the-end `explain_provenance.py` line;
  the note names the file and points the provenance citation at
  `scripts/explain_provenance_rows.json:863` (the tip-audit row after final5's four dropped targets
  removed rows above it). `docs/projection-layer-design.md` §6 carries the same shifted line.
- **Merge onto final5 @ `ab6df69e9`:** derived/docs/pins resolved to final5 then re-derived;
  `scripts/explain_provenance.py` stays the rows-JSON loader with final5's row removals applied to
  `scripts/explain_provenance_rows.json` and the tip-audit row taking final5's `ci:verify.yml`
  invoker; `scripts/trial_report.py` keeps `grab-probe` and drops `faces`; `STATE.md` kept
  --ours.

## 10. Tools I did not use, and why

- `make find` — not_needed: the review named the files and values.
- `make explain` — not_used: no gate red needed a reading.
- `make cost` — not_used: no suite or compose ran; scoped tests only.
- `make verdict` — not_used: base is `origin/land/final5`, not a merge gate.
- `make lanes` — not_used: the lane worked in its own worktree.

## Proof at the final commit (tree clean)
- **Citation sweep:** `uv run python scripts/check_doc_citations.py` → **exit 0** ("every pointer
  names code that is there"); `scripts/tests/test_check_doc_citations.py` → **14 passed** (was 2
  failed / 12 passed at 79b754cb9).
- **Doc-citation sabotage:** `uv run python scripts/sabotage.py --only doc-citation-symbol` →
  **1/1 BITE** (red docs/README.md:82 `repositories/read_state.py::gone` — no such symbol; green
  sweep); full wall **47/47 BITE** green at `be6bfd376` (161.1 s), stamp fresh at the final tip.
- **Census:** `scripts/tests/test_projection_census.py` → **10 passed**; census re-derived at the
  committed STATE/worklog — universe 96, orphans 88 (23 view / 27 one-off / 38 different), explain
  101 (43 code + 14 docs + 21 tests + 23 records), selftest 90, tip-audit 114, the fourth tool 46,
  sum 351; EXPECTED 181; reachable live 316 / manual 9 / one-shot 1 / orphan 0; projection quotes +
  `scripts/view.py` census budget 19801.
- **Sizes:** `scripts/tests/test_check_sizes_write_tree.py` → **1 passed** after
  `scripts/trial_report.py` 695 -> 691 and both >=50 name pins moved (ROWS `d480f1ba…`, WRITTEN
  `8e14b28b…`).
- **Owning tests:** `test_explain_provenance.py`, `test_trial_report.py`, `test_view.py`,
  `test_projection_quotes.py`, `test_check_sizes.py`, `test_land_train_derived_docs.py` green
  (census-budget fixtures moved 19777 -> 19801; the land-train test passed after STATE stopped
  carrying the two consumer-grep words the train page omits).
- **rederive at the final commit:** every pin matches (ADR index, concepts, census,
  projection quotes, EXPECTED, reachable, report); **0 of 4 walls to re-read**; exit 0.
- **verify-static-changed BASE=0ddc4e9c1:** green for 87 changed file(s), 0 over budget, 2 over
  ceiling (recorded debt: the youtube plugin and the gates-table script).
- **Seam:** `harness.py check --fail-on-seam --base 0ddc4e9c1` passed.
- **tip-audit `--require-tip`:** **69/70 pass, 0 of 4 walls STALE**, tree clean; the one red is the
  lander's suite receipt (`make land-suite`, never run in a lane).
- **log-lint own:** the pass3 log passes both rules when isolated (1 tracked log, 0 red, exit 0);
  the repo-wide run stays at its pre-existing reds (17 §10 / 15 LOG), none of them this log.
