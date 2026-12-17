# STATE — lane compose-prefix-cache-1

Base = `origin/land/final5` @ `34d5c55b4`; stacked branch merged:
`lane/compose-walk-speed-1-pass2` @ `9de37df36` (contains `lane/compose-walk-speed-1` @ `65d989d74`).
Worktree `/tmp/wt-cpc1`; branch `lane/compose-prefix-cache-1`. No merge, no push.

## What is done

- merge of pass2 onto final5: conflicts only in derived census/§6/STATE/pins; code auto-merged.
  Resolved: combined `census_classes.py` rows (land_train + compose_bench) within 167-line budget;
  census import from `evidence.projection.census_classes` (HEAD); derived pins left at HEAD and
  re-derived next.

## Next command

`uv run python scripts/rederive.py` on the clean merged tree; then re-quote projection §6;
then implement A1–A4, probes C3–C6 with red-first tests.

## Open question

Bench gate: paired n=5 `make bench` p50 −0.45 s vs 4.562 → ≤ 4.11 s; identical edition_items
sha256 + normalised page_plan bytes (binding-only diff allowed).
