# STATE — lane/small-guards-1

## Next command
`uv run python scripts/rederive.py` on the clean final commit, then
`make verify-changed BASE=08386e4eb` once more; report and review are written.

## Open question (answered, recorded for the lander)
Fix 1 (tip_stamps shallow excuse) and fix 3 (private_material picture-cache guard) name code that
is NOT on origin/land/final5 08386e4eb. They are committed on branches off the unlanded lane tips:
- lane/small-guards-1-shallow off lane/wall-signal-followups-1 (7a90a7856) -> 248e79014
- lane/small-guards-1-cache off lane/fresh-clone-corpus-red-1 (e44d21c29) -> 16cdc2787
Fix 2 landed here: eec9e529f (map refresh + MAP_CHECK wiring + the verify-static-changed chain fix
that was swallowing every red ahead of the vulture snippet) and 00c2eb14e (docs/README.md verified
date + map refresh).

## Last thing that worked
verify-changed BASE=08386e4eb: static 18.2 s + tests 31.7 s = 53.5 s, 85 passed, exit 0;
static_delta PASS; seam exit 0; check_sizes --changed 08386e4eb: 0 over.
