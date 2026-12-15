# STATE — lane/rev-data-2 (review-only)

**Last thing that worked:** `evidence/reviews/data.md` 8,179 B; `make reviews --check` exit 0 with the
new row `2026-12-15-data2-instruments` (5 findings, all tracked) and 5 `data2-*` reds rows.
**Next command:** `make reds ARGS="--from <junit>"` — skipped here, `make reds` is 314 s.
**Open question for the owner:** `make life` prints a fresh *derivation* beside a `cut()` of the
appended cache *file*; the fix is to cut what was read. That is a design change, so it is a reds row
(`data2-cut-not-reproducible`), not this lane's edit.
