# STATE — lane/dx-lake-run-cache-1

Base: land/land-79 @ 9b62c56b7
Tip: see git log (cache code + docs/map + derived pins + worklog)
Next: land/steward runs `make walls-refresh` / `rederive.py` at the merge tree to re-sign stale wall stamps (test_tip_audit ×4, test_wall_signal ×2).
Open: docs/testing-visibility.md edited (gated docs/ trigger) with the cache contract row; manager review noted.
Limits: cache only selected python stage, all-or-nothing, exact clean sha + six-field env fingerprint + collected nodeid subset; collection cost measured 0.66 s one small file; no escape-rate numeric delta (no judged truth run in shared lake).
