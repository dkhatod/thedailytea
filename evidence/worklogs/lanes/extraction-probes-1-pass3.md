# extraction-probes-1-pass3 — work log

**Wall clock:** 2026-12-17T16:20:00-05:00 → see `git log -1` (~30 min)   **Commands:** 10   **Guarded seconds:** unknown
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

## Proof at the final commit (filled after rederive)
