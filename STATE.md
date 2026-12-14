# STATE — `land/queue3`, the third landing pass

Worktree `/tmp/wt-land3` (`git coworktree add`, branch `land/queue3`) from
`origin/land/queue2` @ `39f532723`, verified before anything else.

## The next command

`git merge --no-ff lane/no-compat` (candidate 1 of 4).

## The open question

Whether `STATE.md` deserves to stay tracked. It conflicts **add/add on all ten
candidate branches** because it is a per-lane scratch file and every lane writes
its own; the integration branch neither reads nor contracts it. Resolution taken
here: **`--ours`, every time**, so a merge never imports a lane's private state.
The durable fix is `.gitignore` + delete, which is a change for an owner, not a
lander.

## What last worked

Base gates on the untouched tree `39f532723`:
`make explain` → `64 make targets · 23 with an entry · 1 alias · 40 declared
non-gate · 0 unclassified`, exit 0 ·
`check_sizes --changed 1084f1eaa` → 64 files, 0 over budget, 1 over ceiling
(`harness/tests/test_cli_split.py`, recorded debt), exit 0 ·
`static_delta --base 1084f1eaa` → **PASS**, 0 introduced.

Tooling: no `timeout` on this host — `perl -e 'alarm N; exec @ARGV' N …`.
`rg` present at `/Users/dkat/.pi/agent/bin/rg`.

## Decided before merge 1 (pre-flight, `merge-tree --write-tree --name-only`)

Re-derived counts (the queue doc was stale on every one): no-compat **6**,
harness-audit **9**, selftest **4**, knob-rename **1**, tables-shape-b **27**,
upkeep 4, claims 3, claims-gate 7, impact-gate 9, explain-split 1.
`knob-rename` and `explain-split` are the only clean merges; every other
candidate's sole unavoidable conflict is `STATE.md`, and `harness-audit` /
`claims*` / `impact-gate` additionally conflict in the **Makefile**.
