# land-q59 — work log

**Wall clock:** 2026-12-16T20:31:38-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 6296bfc74   **Tip at end:** 6296bfc74   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T20:31:38-05:00", "stamp": "observed", "why": "lane start"}
```

## 1. Where I started, and why there

`git fetch origin` then `git rev-parse origin/land/final5 lane/land-suite-parallel` → `480625e49` and
`718f1c833cbf`; merge-base `0aab0be8e` (40 commits behind the floor). Worktree `/tmp/wt-lq59` via
`git coworktree add -b lane/land-q59 /tmp/wt-lq59 origin/land/final5`; `git rebase --onto
origin/land/final5 0aab0be8e` on a copy of the lane branch (`lane/land-q59`), leaving the reviewed
lane branch untouched. First read was the brief and `docs/harness/HEAD.md`.

## 2. The recon that paid, and the recon that did not

- `git diff --stat <mb>..lane` before rebasing named the 17 files and told me the conflicts would
  be derived-only (`STATE.md`, `census.json`, projection doc §6, `docs/concepts.md`,
  `tip_stamps.json`) — no code conflict occurred.
- `git grep -l -E "tip-audit|tip_audit"` with and without the commit prefix explained the census
  drift: `STATE.md` is in the `docs` bucket (39 KB read, one 5-line diff explained docs 3→2) and
  the lane's new worklog is a `records` row (24→25).
- Did not pay: a full `grep -rn PINNED_WRITTEN_50` over the tree (it reads 20 log pages before
  reaching `scripts/tests/test_check_sizes_write_tree.py`); the test that owns the pin is what
  answered it.

## 3. Decisions, and what decided them

- Wall-only commits (`699e11105`, `8df2a7a80`) arrived empty against the floor's `tip_stamps.json`
  and were resolved to base, per the brief: walls re-read once at the rebased tip, never signed
  from a stale input.
- The receipt commit arrived empty too; the receipt is re-taken at the rebased tip and committed
  alone (the digest is over `git ls-files -s` minus the receipt).
- `docs/projection-layer-design.md` §6 tip-audit consumer row follows `census.json` at the final
  tree (the doc test owns that equality).

## 4. Dead ends, with their price

- First `scripts/rederive.py` run on the dirty tree reported only census and skipped the report
  page and stamps: the two commit-pinned artefacts need a clean tree (one extra run, seconds).
- Read the brief's `harness.toml` premise (`[profile.ci] max_njobs = 4`) against the tree: at the
  floor `[profile.ci]` names no width (the one rung that must not clamp) and
  `[profile.laptop-shared]` is 2; the brief's number is stale, the tree's clamp is the design.

## 5. What I could not find

Nothing missing so far; `make evidence REL=…` exists at this base (only `make evidence PATH=…` is
the broken spelling).

## 6. Where I waited

`make lane-start` printed `capacity: waiting` (other lanes' `parameter_proofs` held 4/4 CPU);
waited ~38 s, then it proceeded. The owning test batch ran serial (123.8 s) because the lane's
parallel argv is in `land_check.py` and `make land-suite`, not bare `pytest`.

## 7. What I would delete, and what I would keep

Keep `scripts/rederive.py`'s clean-tree refusal for the report page and stamps: it is the reason a
lane cannot commit a dirty-tree report. I would delete the four stale one-off review followups'
repeat cost by naming the followup file in the brief, but the brief already carries them.

## 8. What I would tell the next lane, in three lines

- Re-derive census after the worklog and STATE exist: both are tracked files whose text changes the
  consumer buckets (`tip-audit` docs/records).
- Wall-only and receipt-only lane commits rebase to empty; drop them and re-read/re-run once at the
  tip — never carry a base-tip certificate.
- `scripts/rederive.py` skips report+stamps on a dirty tree; commit the derived pins first, then run
  it clean.

## Estimates (evidenced | unevidenced)

- Rebase conflicts are derived-only (evidenced: 6 conflict files, all derived).
- `make walls-refresh` after the Makefile move re-signs all four walls (evidenced: 2 tip-audit tests
  red naming `Makefile` stale).
- Parallel `make land-suite` wall at this tip ~380 s at 2 workers (unevidenced until the run).
