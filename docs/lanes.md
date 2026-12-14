---
governs: scripts/lanes.py
verified: 2026-12-14
---

# Lanes: who is editing what, right now

Nine lanes shared one checkout and nothing anywhere said which paths were claimed. A finished
lane's file was copied over an unfinished lane's work and the lane had to re-derive it. Worktrees
prevent that by isolation; the **shared** checkout — the one a lane must use when its subject is
data in `.cache` — has no such protection. So a lane writes down the few files it is about to
change, and every later writer asks before copying.

One page, one tool: `scripts/lanes.py`, reached through `make lanes`.

```sh
make lanes CLAIM="backend/app/curated/compose.py scripts/x.py" LANE=fit
make lanes ARGS='--check backend/app/curated/compose.py'   # who holds it, since when
make lanes                                                 # every claim in this clone
make lanes ARGS='--release'                                # drop the claim this lane made
make lanes ARGS='--prune'                                  # drop the stale ones
```

## Claim

`CLAIM` takes 1 to 5 files (whitespace-separated) and `LANE` names the claiming lane. One JSON file
per lane records `{lane, paths, started, host, pid, branch}` — who, which files, since when, from
where, as which lane process, on which branch. Claiming a path someone else already holds still writes
the claim and prints `note: <lane> claims <path> since <time> (<age>)`: the ledger reports, it does
not arbitrate.

`pid` names the **lane**, not the command: the nearest ancestor of the command that is not a
per-command wrapper (`make`, `uv`, a fresh `bash`, a `python`), which is the agent or the terminal
window the lane runs in — see `scripts/lanes.py::owner`. That is what lets a claim made by one
`make lanes` still be recognised, and released, by the next: recording the process or the session
that ran the command made every claim read `stale` one command later (measured: `os.getsid(0)` was
15884 in one command and 16010 in the next, while the agent above them was the same pid).

## Check

`make lanes ARGS='--check <path>'` answers one question with one line:

```
free: backend/app/curated/compose.py
backend/app/curated/compose.py: claimed by you (fit) since 00:41 (just now) - release with: make lanes ARGS=--release
backend/app/curated/compose.py: claimed by fit since 00:41 (just now, pid 41754 on devbox, branch lane/fit)
```

Run it **before** writing a file you did not create, and before copying one file over another. It
never blocks the write: exit 1 is a fact to read, not a veto.

## Release and expiry

An advisory ledger that never forgets is bureaucracy, so a claim stops holding a path when either:

- it is older than `--ttl` minutes (90 by default), or
- the lane process that made it is gone (checked with `os.kill(pid, 0)`), **and only on the machine
  that made it** — another host's process table says nothing about this one, so its claim lives until the
  clock expires it (`scripts/lanes.py::stale_reason`).

A stale claim does not hold its path: `--check` prints `free:` with `stale claim by <lane>` beside
it. `make lanes` marks the row `stale`, and `--prune` deletes it. `--release` deletes this lane's
claim, or the one you name (`ARGS='--release fit'`); with neither it refuses to guess between two
other lanes' claims and exits 2 — guessing whose file to forget is how a lane lost its work.

## Where the ledger lives

`$TDT_LANES_DIR` if set, otherwise `<git-common-dir>/tea-lanes` — the same shared store
`harness/bin/friction.py` uses for its inbox (`scripts/lanes.py::lanes_dir`). **One ledger per clone,
shared by every linked worktree**, because the copy that cost a lane its work moved a file *between*
trees; a claim written in a worktree has to be visible from the checkout. Nothing about the ledger is
committed: it lives in `.git`, survives `git clean` and worktree removal, and a fresh clone starts
empty. Outside a git checkout the tool cannot place a ledger, so `--claim` fails and `--check` says
`free`.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | free, or the command did what you asked (including `no claims` and `no stale claims`) |
| 1 | `--check` found a live claim held by someone else |
| 2 | usage: no lane name, a directory, a pattern, more than 5 files, a path outside the checkout, an unreadable ledger, or a `--release` that would have to guess |

Measuring nothing is a legitimate green here: a clone with no ledger prints `no claims` and exits 0,
because absence is the normal state and the tool must not pretend otherwise.

`make` reports **any** failing recipe as `make: *** [lanes] Error <n>` and exits 2, so through the
target `1` and `2` are both non-zero. That is enough for `|| echo held`, and when a script must tell
*held* from *usage* it calls the tool directly:
`uv run python scripts/lanes.py --check <path>`.

## What a claim cannot be

A directory (`backend/tests/`), a pattern (`backend/**`) and a sixth path are refused with exit 2
and nothing written. A claim is a promise about files, not a tree; a promise about a tree is what
makes a registry territorial, and the point of this one is that it makes an edit surgical.

## What it costs

A file read and, when it has to name a lane, a process-table read: **one** `ps` and one small JSON
per claim, no daemon, no lock, no state outside the ledger. Measured on this checkout at load
average 6.3 (30 runs, `make lanes`):

| Command | Wall clock | Composition (what did not move) |
| --- | --- | --- |
| `make lanes ARGS='--check <free path>'` | 79 ms | 1–6 JSON reads, no `ps`; **0.2 ms of tool work** |
| `make lanes ARGS='--check <held path>'` | 98–114 ms | 1 `ps`, 1–6 JSON reads; 38 ms of tool work |
| `make lanes` (list, 6 claims) | 97 ms | 1 `ps`, 6 JSON reads; 31 ms of tool work |
| `make lanes CLAIM="…" LANE=…` | 119 ms | 1 `git rev-parse`, 1 `ps`, one write |

The wall clock moved ±20 % between runs at load averages 4.8–6.3 while the composition and the
in-process numbers held, so read the composition: the rest of each clock is interpreter start (~30 ms)
and `make` itself (~10 ms), which every target pays. The question a lane asks *before* writing — "does
anyone hold this?" — is answered in 0.2 ms of tool work, because a free path never needs the process
table.

`ps` is 27 ms of the rest, and it is what makes a claim's pid name the lane instead of the command
(`scripts/lanes.py::owner`). The cheaper identity — the lane name alone — would drop it to nothing and
cost name-free `--release` (a lane could not drop the claim it made with one command), so it stays.

There is no daemon, no lock and no state outside the ledger, so the only thing a lane can lose by
keeping it is a line in a command.
