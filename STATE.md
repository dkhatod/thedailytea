# STATE — land/batch2

Next: land the three clean branches (tier-audit · no-logos-wip · proof-of-use), then pick the two
cleanest of the conflicted set by measured conflict size (`git merge-tree --write-tree`), then
repair `wire-or-retire` (split the 400-char `declared=` string, no `--write`).

Open: which two of cover-register / deletions / selftest-env / value-ledger / ops conflict least
at this tree. Measuring before choosing.

Last: worktree created at `81ff4584d` (verified `origin/land/batch`).
