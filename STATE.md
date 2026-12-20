# STATE — dx-p0-baseline-safe-diff-1

- Worktree /private/tmp/wt-dxp0, branch lane/dx-p0-baseline-safe-diff-1, base 9b62c56b7; skip OptMem; headless only; no product behavior/docs/generated edits; no merge/push/peer roots.
- Scope (Astra-4 P0): safe/reviewable existing baseline comparisons and writes in scripts/page_hashes.py and backend/tests/page_compositions_baseline.py plus owned tests. No new baseline format/manifest/desk-scoped repin.
- Done: page_hashes scoped --write merges at (day,frame,style), preserves untouched keys, refuses missing/foreign baseline before compose (exit 2); full write regenerates; comparison names every moved page keyed by desk#ordinal plus added/removed desks and page counts. page_compositions_baseline default is read-only A4 desk#ordinal keyed diff with first changed primitive path, intentional exclusions, exit 0/1/2; --write preserves other nights and refuses corrupt JSON.
- Evidence: 21 owned unit tests passed (red first 13 failed/8 passed); page_hashes --check 6/6 1.6s; real keyed diff 36/36 + 38/38 match, baseline sha unchanged; verify-static-changed green (20 passed 7.10s, 0 new comments, sizes 0 over); verify-changed green (94 passed 0 failed 0 skipped, 195.4s); seam no touches; static_delta PASS new 0.
- Files: scripts/page_hashes.py, backend/tests/page_compositions_baseline.py, backend/tests/test_page_hashes.py, backend/tests/test_page_compositions_baseline.py, STATE.md, evidence/worklogs/lanes/dx-p0-baseline-safe-diff-1.md.
- Next: commit worklog/STATE + code; report to manager via Fabric; no push/merge.
- Open question/gap: docs cleanup lane should mention the read-only keyed diff and scoped-write safe behavior in docs/testing-visibility.md or docs/composition-engine-operating.md; full semantic test kit remains next lane.
