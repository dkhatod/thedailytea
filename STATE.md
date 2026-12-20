# STATE — lane/dx-lake-run-cache-1-pass2

Base: lane/dx-lake-run-cache-1 @ 665d6918d
Branch: lane/dx-lake-run-cache-1-pass2 (worktree /private/tmp/wt-dxcache2)
Tip: this branch tip; see the review JSON / worklog committed at the tip.
Closed: review blocker (every non-hit prints exact reason, exit codes preserved); production-ingest provenance (unit fixtures ingest via lake.ingest_run; integration test drives observe run + auto-ingest + real head/env/collect); missing tests (opt-out, all-or-nothing, skip-in-green, new/missing nodeid, collection error, dirty, every miss reason); gated docs edit recorded as ADR-0199; pass1 worklog/STATE stale tip and counts corrected.
Next: independent DeepSeek review; lander refreshes wall stamps/rederive at merge if needed.
Limits: cache only selected python stage; all-or-nothing; exact clean HEAD sha + six-field env fingerprint + collected nodeid subset; collection still costs pytest --collect-only; no escape-rate numeric delta (no judged land-suite truth at this sha).
