# STATE — lane/claim-prune

**DONE — all three fixes green. Tip 31cbbb11f.**

1. `--prune` takes three witnesses (`owner_note` + `recent_commit` + age), `--dry-run`, `--window`
   (90 default), and prints every prune with its age and every keep with its reason.
   `scripts/tests/test_lanes.py`: 45 passed. Real ledger dry run: 4 kept (commit witness), 9 would prune.
2. A directory and a glob expand to the files they name, cap 5, printing `expanded …`, the exact
   `claim: make lanes CLAIM="…"` line, and the `N over / keep these 5 / over the limit` shape.
3. `docs/adr/README.md`: six sections routed by question + generated list of all 230 ADRs
   (231 files = 230 + TEMPLATE.md). `scripts/adr_index.py --check` → 230/230.

**Docs shipped in the same change:** `docs/lanes.md` (witness table, expansion), `briefs/HEAD.md`
claim line, worklog at `harness-local/agent-workflow/evidence/worklogs/lanes/claim-prune.md`.

## Open, for the lander
- Two of the brief's numbers were wrong on this tree (documented in the worklog §1): `--prune`
  already existed (the bug was inside `stale_reason`), and the ADR status counts are 207/24/41/166/0,
  not "14 prose / 0 field".
- `evidence/recovery/` does not exist in a fresh worktree, so the brief's own example claim now
  answers "holds no file" — correct, but surprising.
