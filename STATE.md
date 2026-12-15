# rev-code — STATE

**Next command:** read `scripts/facts.py --check` write path; confirm §52a still true at 771f3ffac.
**Open question:** brief names `harness/core/capacity_profile.py`, `scripts/reap.py`, `scripts/quick.py` —
all three are **ABSENT** at `origin/land/batch2` @ 771f3ffac (proved by `git cat-file -e`). Review their
bytes at their own shas, labelled UNMERGED.
**Last thing that worked:** `git coworktree add /tmp/wt-revc -b lane/rev-code origin/land/batch2` → 771f3ffac;
claim of `evidence/reviews/rev-code.md` + `evidence/reviews.jsonl` as lane `rev-code`.

## Subject sha map
| module | sha | on base? |
|---|---|---|
| `scripts/facts.py` | 771f3ffac | PRESENT |
| `scripts/life_sources.py` | 771f3ffac | PRESENT |
| `scripts/ops*.py` | 771f3ffac | PRESENT |
| `harness/core/capacity_guard.py` | 771f3ffac | PRESENT |
| `harness/core/capacity_profile.py` | c70ccc597 (lane/capacity-acceptance) | ABSENT |
| `scripts/reap.py` | f55025664 | ABSENT |
| `scripts/quick.py` | c8d2b572c | ABSENT |

## After the review (final)
**Done:** 7 rows in `evidence/reviews.jsonl` (`grid: code-2`), 13 `open` rows in `evidence/reds.jsonl`,
page `evidence/reviews/rev-code.md` (7610 B), worklog `evidence/worklogs/lanes/rev-code.md`.
`scripts/reviews.py --check` → **exit 0, 0 problems**.
**Next command:** correct LAW-QUEUE §62 (guard not on `771f3ffac`) or land `fcf6fdd28`.
**Open question:** is `facts --check` meant to be red at the head (3 stale rows)? Nobody owns refreshing it.
