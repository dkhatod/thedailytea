# Lane land-q52 — state

Landing `lane/impact-fix` @ 0b59b3ec0 (recall's two false negatives: `harness/tests/test_core_ids.py` static import so
`ids.py` selection contains its killing test 22/813; `scripts/impact.py` `_test_directories()` subtracts
`graph.layout.scan_roots` so `seam_impact.py` is not a test helper and falls back `no importer` 0/813; sabotage catalogue
rows for both guards; census/doc re-derived).
Rebased onto `origin/land/final5` = 4aee42709 (moved from b2830ef7c → 3771fc6f1 by land queue 51): census re-derived
(orphan_lines 38492, impact.py 549 lines), stamps re-signed at the rebased tree (`make walls-refresh`: sabotage 43/43
guards bit, parameter-proofs 17/17, scenarios 49, parity kept at its own sha), tip-audit 65/65 checks · 0 red · 0 of 4
STALE · exit 0; the tip-audit baseline pin moved 63 → 65 checks (it was latent: the test skips unless all four walls
sign green) and the projection doc rows follow it.
Next command: `make verify-changed BASE=origin/land/final5`.
