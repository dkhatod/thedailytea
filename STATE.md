# STATE — `lane/ops` — `make ops`, the loop's first command

Worktree `/tmp/wt-ops` (`git coworktree add --off origin/land/queue5`) from **`origin/land/queue5`
@ `6de507b4a`** (verified before anything else: `git merge-base --is-ancestor 6de507b4a
origin/land/queue5`). No queue6 exists on this clone (`git for-each-ref refs/remotes/origin/land/`),
so queue5 is the newest tip and the one the loop names. No OptMem. `timeout` is not on this host
(`perl -e 'alarm N; exec @ARGV' N …`); `rg` is at `/Users/dkat/.pi/agent/bin/rg` (checked with
`command -v rg` **in the shell the panel runs in** — a bg job in a sandbox without that PATH once
returned a false zero and made `make selftest` die on `FileNotFoundError: 'rg'`).

## The last thing that worked

`uv run python -m pytest harness/tests/test_ops.py -q` → **18 passed**. `make ops ARGS=--dry-run`
prints the 9-step plan and writes nothing.

## The next command

`make ops` (run A: the loop stops at step 1 — **the base's own selftest is red**, 3 reds, not mine),
then `make ops ARGS=--continue` (run B: the full page, stamped `RULER RED, continued on request`).

## The open question

The base's ruler is red: `who` answers nothing and refuses with no line, and `harness/bin/claims.py`
is `UNREGISTERED (new)`. Both are ~2 lines each and both are another lane's subject — **not fixed
here**, because `lane/ops` claimed 4 code paths and the brief says raise quality, not scope. That is
escalation row 1 on the page.
