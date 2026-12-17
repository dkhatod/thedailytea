# extraction-probes-1-pass4 — work log

**Wall clock:** 2026-12-17T17:50:00-05:00 → 2026-12-17T18:30:00-05:00 (~40 min)   **Commands:** 14   **Guarded seconds:** ~300
**Tip at start:** 13a35a6d1   **Tip at end:** see `git log -1`   **Files touched:** merge resolutions (final5's explain_provenance_rows.py architecture + source overlaps), STATE.md, derived pins from rederive, this worklog

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/extraction-probes-1-pass4 /tmp/wt-ep1p4 lane/extraction-probes-1-pass3", "exit": 0, "why": "worktree from reviewed pass3 lane"}
{"t": null, "stamp": "none", "cmd": "git merge --no-edit origin/land/final5", "exit": 1, "why": "20 conflicts; resolved to final5's explain_provenance_rows.py + census_classes_different.py + size_pins.py architecture, deleted lane-side scripts/explain_provenance_rows.json, took final5 for the widened test/sabotage/census overlaps, kept lane's concurrency code/tests/docs"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches after resolution (census universe 96, EXPECTED 184, reachable 321)"}
```

## What changed
- **Resolution to final5's moved architecture:** `scripts/explain_provenance.py` stays final5's
  public door over `scripts/explain_provenance_rows.py`; `evidence/projection/census_classes_different.py`
  and `scripts/size_pins.py` retained; obsolete lane-side `scripts/explain_provenance_rows.json`
  deleted; `STATE.md` and `docs/projection-layer-design.md` point at
  `scripts/explain_provenance_rows.py:592` (the current tip-audit row).
- **Source overlaps resolved:** `backend/tests/test_ingest_accounting.py`,
  `backend/tests/test_telemetry_source.py`, `scripts/sabotage_catalogue_gates.py`,
  `scripts/tests/pyrefly_suppressions.toml` take final5's newer content (same or wider coverage);
  `scripts/size_budgets.json` and its pin test reconcile via `scripts/size_pins.py`.
- **Pass1–pass3 substance kept:** `HOST_CONCURRENCY = 16`, `SHORTS_CONCURRENCY = 16`, the
  burst/rate guard test, one-wave Shorts test, `docs/plugins.md` budget line,
  `yt_app_probe.json` `is_short_by_id` map, study/ledger corrections, citation hygiene.
- **Derived pins re-derived at the final commit:** census, projection quotes, report, stamps.

## 10. Tools I did not use, and why

- `make find` — not_needed: the review named the conflicts and values.
- `make explain` — not_used: no gate red needed a reading.
- `make cost` — not_used: no suite or compose ran; scoped tests only.
- `make verdict` — not_used: base is `origin/land/final5`, not a merge gate.
- `make lanes` — not_used: the lane worked in its own worktree.

## Proof at the final commit
See the final section updated after rederive and the owning tests.
