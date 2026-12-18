# STATE — lane stale-wall-stamp-signal-1

**Status: complete on branch `lane/stale-wall-stamp-signal-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-swss1.
Brief: harness-local/agent-workflow/briefs/stale-wall-stamp-signal-1.md.
Review read: harness-local/agent-workflow/reviews/ci-green-after-land74-1-pass2.json.
Work log: evidence/worklogs/lanes/stale-wall-stamp-signal-1.md.

## What shipped
- `scripts/tip_stamps.py --signal` (a mode of the certificate verb; reads `HEAD`'s stamp via
  `git show`, never the worktree copy, never writes): reds naming the wall, the moved input, the
  remedy (`uv run python scripts/rederive.py` / `make walls-refresh`) and
  `scripts/tip_stamps.json` to commit when HEAD's stamp is stale; says "commit
  scripts/tip_stamps.json" when the worktree copy is already refreshed.
- Wired first in the `make verify-changed` recipe — **not** in `verify-static-changed`: the
  sabotage wall's two catalogue gates run `make verify-static-changed BASE=HEAD` on a tree whose
  stamp is stale mid-refresh, and a HEAD-stale signal there gave 2 BASELINE RED rows.
- `tip_audit` validates the stamp's `sha`: `current()` requires the recorded `inputs` to match
  `git ls-tree HEAD` **and** `git ls-tree <stamp sha>` over the wall's paths; an unresolvable sha
  (the review probe 111111111) or one naming another tree grades STALE with a clause naming it.
  `_moved`/`_moved_clause` moved to `tip_stamps.py` so tip_audit stays under budget (592/613).
- Docs: HOWTO-tooling paragraph; Makefile comment; AGENTS/README/testing-and-deployment verified
  dates bumped (Makefile moved 2026-12-18); census/projection quotes/size budget re-derived.

## Next command
Nothing owed on code. Lander: merge, re-run `uv run python scripts/rederive.py` at the merged tip
and commit `scripts/tip_stamps.json` (wall re-reads cost ~217 s: sabotage 159 s + parameter-proofs
45 s + scenarios 5 s + parity 8.5 s), then `make land-check BASE=<floor>`.

## Open
- Run `make tip-audit ARGS=--require-tip`: the lander suite receipt red at the floor is expected.
