# STATE — lane/devx-home

**Next command:** `make verify-docs BASE=1084f1eaa` for the two doc edits, then push.
**Open question:** should `harness-local/agent-workflow/LAW-QUEUE.md` be tracked? The five status
headers that take `make law-check` from 11 reds to 0 live in a gitignored file, so no other checkout
has them. A tracked law page creates a second home unless the `harness-local/` copy is deleted.
**Last thing that worked:** `make log-lint` in a worktree with **no** `harness-local/` —
`§10: 3 of 14 have a block · corpus: 0 report-only · enforced: 2 tracked, 0 red`,
`LOG: enforced 4 tracked, 1 red (land-final.md)`, exit 1. And `make law-check` → 0 reds, exit 0.
