# STATE — land/batch2

Next: land the three clean branches (tier-audit · no-logos-wip · proof-of-use), then pick the two
cleanest of the conflicted set by measured conflict size (`git merge-tree --write-tree`), then
repair `wire-or-retire` (split the 400-char `declared=` string, no `--write`).

Open: which two of cover-register / deletions / selftest-env / value-ledger / ops conflict least
at this tree. Measuring before choosing.

Last: worktree created at `81ff4584d` (verified `origin/land/batch`).

_Resolved 2026-12-14 in merge of `lane/ops` @ `3994e7796`: that branch's own STATE.md notebook is
preserved in history (`git show 3994e7796:STATE.md`); a lane notebook has one live "Next:", so the
integration branch keeps its own. No fact was dropped — STATE.md is not a registry._
