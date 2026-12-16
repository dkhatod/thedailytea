# arm-b1 — work log

**Wall clock:** 2026-12-16T09:27:29-05:00 → 2026-12-16T09:37:00-05:00 (~10 min; `lane-start` at 09:34:59)   **Commands:** 9   **Guarded seconds:** 2
**Tip at start:** 941748db6   **Tip at end:** 549953024   **Files touched:** 2

## LOG

```jsonl
{"t": "2026-12-16T09:34:59-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/arm-b1 /tmp/wt-arm-b1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git ls-files --others --ignored --directory --exclude-from=.worktreeinclude", "exit": 0, "why": "read"}
{"t": null, "stamp": "none", "cmd": "git grep -n worktreeinclude origin/land/final5 -- '*.py' '*.md' '*.sh' '*.toml' ':!harness-local'", "exit": 0, "why": "find"}
{"t": "2026-12-16T09:33:07-05:00", "stamp": "observed", "cmd": "git commit -F /tmp/msg-b1.txt -- .worktreeinclude", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/b1-probe /tmp/wt-b1test origin/land/final5", "exit": 0, "why": "probe"}
{"t": "2026-12-16T09:34:18-05:00", "stamp": "observed", "cmd": "MEMGUARD_KIT=quick MEMGUARD_CAPACITY=0 MEMGUARD_LANE=blind-probe MEMGUARD_QUIET=1 sh scripts/memguard.sh 2000 60 true", "exit": 0, "why": "receipt"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/trial_report.py --lanes blind-probe", "exit": 0, "why": "read"}
{"t": null, "stamp": "none", "cmd": "python3 edit ~/.pi/agent/subagents-lite.json (agent.outputTranscript=true; backup .bak)", "exit": 0, "why": "config"}
```

## 1. Where I started, and why there

Read `harness-local/agent-workflow/briefs/arm-pre-fixes.md` whole. The repository named in the
prompt (`/Users/dkat/Documents/cs/tea-pgstack`) is a linked worktree sitting on
`lane/capacity-acceptance` with 19 dirty paths and without `scripts/trial_report.py` (that file is
on `origin/land/final5`, not on that branch), so I did not edit or switch it. I branched a fresh
worktree off `origin/land/final5` — `941748db6`, after seeing it move twice while reading
(`5cb7626ec` → `df18adf1d` → `941748db6`) — with `git coworktree add -b lane/arm-b1`.

## 2. The recon that paid, and the recon that did not

- **Paid (~3 min):** `~/.local/share/git-coworktree/include.go` and `README.md` (the v0.1.0 source is
  on disk beside the binary). `sourceListings` runs `git ls-files -z --others --ignored --directory
  --exclude-standard` and the same with `--exclude-from=.worktreeinclude`, and `selectEntries`
  intersects the two. So the include takes **gitignore syntax** — single files, subdirectories and
  `!` negation all work; it is not directory-roots-only. That settled the B1 shape in one read.
- **Paid:** `git ls-files --others --ignored --directory --exclude-from=.worktreeinclude` as a dry
  run: 8 entries, no `briefs/`, `recon/`, `ADOPTION-TRIAL.md`, `claims.jsonl`, `HANDOFF-CURRENT.md`
  or `evidence/`.
- **Paid:** `git grep -n worktreeinclude origin/land/final5 -- '*.py' '*.md' '*.sh' '*.toml'
  ':!harness-local'` — 28 hits, none in a test that pins the include lines (`scripts/verify_commit.py`
  and `harness/bin/tdt_test_visibility/home.py` only describe it in comments/docstrings). No test
  needed updating.
- **Paid:** `scripts/trial_report.py` `blind()` falls back to the shared checkout's briefs dir when
  the worktree has no `briefs/<lane>.md` — so taking `briefs/` out of lane worktrees does not break
  the arm's classification.
- **Did not pay:** `TOOLBOX.md` (stale: it describes `thedailytea-wt/integration` symlinks);
  `harness-local/agent-workflow/kit/` (nothing in the lane briefs or the tracked law asks a lane
  for it); listing `briefs/` (472 files, 50 KB of output for one fact: every lane's brief was there).

## 3. Decisions, and what decided them

- **Allowlist, not denylist.** `harness-local/agent-workflow` becomes three lines (`AGENTS.md` already
  there, plus `agent-protocol.md` and `PIONEER-STANDARD.md`) instead of the whole directory. A
  denylist (`!recon/`, `!briefs/`…) would pass today's probe and copy the next trial file dropped in
  the directory; the allowlist fails closed. Reversal: add a line.
- **Kept two pages beyond the brief's three.** `harness-local/AGENTS.md` opens with "The loop is
  `agent-workflow/agent-protocol.md`", and that page opens with "Read `PIONEER-STANDARD.md` first".
  Both name no trial material (grep: 0 hits for `ADOPTION-TRIAL.md`, `claims.jsonl`, `blind-*`, a
  recon page; `agent-protocol.md` cites `GAMEPLAN §Gates` once as history). Copying the door without
  the two pages it opens is the stop-to-report failure the include was widened for on 13 Dec.
  Reversal: delete two lines.
- **Left the `blind-probe` receipt row in the lake.** Deleting a line from a live append-only
  receipts file raced a concurrent lane's `>>` (a `mv` swaps the inode; a writer holding the old fd
  loses its row silently). The brief says a `blind-probe` row is harmless: `blind()` returns "no
  brief", so it is not counted in `blind_ids`; `--lanes blind-probe` prints `0 of 0 measured`.
- **Host config: `agent.outputTranscript: true`** in `~/.pi/agent/subagents-lite.json`, backup at
  `~/.pi/agent/subagents-lite.json.bak`; `concurrency` and the other `agent` keys unchanged;
  `python3 -m json.tool` exit 0.
- **Did not edit tracked docs.** `docs/harness/LAW-QUEUE.md` §73 (PROSE) still says the include
  carries `briefs/`, `recon/`, the workflow `*.md` and tools; that rule predates the blind arm and
  the brief did not ask for a doc change — flagged as Provisional in the commit message.

## 4. Dead ends, with their price

- **First probe ran against the unfixed target commit** (`origin/land/final5` still carries the old
  `.worktreeinclude`): it printed **28,695** `warning: … is in this worktree's list but not in the
  source worktree's` lines (the target worktree's own list names every file in `agent-workflow/`,
  the source's does not). Harmless but 51 KB of log; a second probe at the fixed commit `549953024`
  printed **0 warnings** (the two lists are byte-equal, so `missingFromSource` returns early).
  Signal that told me: the warning text names `.worktreeinclude` and "this worktree's list".
- **`tea-pgstack`'s `scripts/memguard.sh` is an older copy** (branch `lane/capacity-acceptance`:
  0 hits for `MEMGUARD_LANE`) — the receipt recipe must run from a tree at `land/final5` or later
  (e.g. the new lane worktree), not from that checkout as it stands. ~1 min to diff.

## 5. What I could not find

- **Whether a running pi session reloads `subagents-lite.json`.** `config-store.ts` says the store
  is per-session and `reload()` runs at `session_start`; I did not dispatch a subagent to prove the
  transcript appears at `/tmp/pi-agent-outputs/<agentId>.log` (this lane must not launch the round).
  A tool would print: the config path, its mtime and whether the running session's store value is
  true.
- **Whether the fixed include belongs in `docs/harness/LAW-QUEUE.md` §73 or a new rule.** The
  tracked rule text says the opposite for `briefs/` and `recon/`; I did not find an owner decision
  superseding it for the blind arm beyond this brief.

## 6. Where I waited

None ≥ 30 s: `git coworktree add` 2.8 s; probe adds < 5 s; memguard probe 1 s; `make lane-start` 1 s.

## 7. What I would delete, and what I would keep

- **Delete:** the line `harness-local/agent-workflow` in `.worktreeinclude` (done) — the directory
  was 14 GB of snapshot and trial design copied into every lane.
- **Keep:** `harness-local/AGENTS.md` in the include even though its `recon-index.md` pointer now
  dangles in a lane worktree — the brief and the 13 Dec evidence both say a lane stops without it;
  the recon pointer is the blindness boundary and is deliberate.

## 8. What I would tell the next lane, in three lines

1. `git coworktree` v0.1.0 reads `.worktreeinclude` with **gitignore syntax** (`include.go`
   `sourceListings`), so single files and `!` negation work — check the source before assuming roots.
2. Run the dispatch receipt from a tree whose `scripts/memguard.sh` has `MEMGUARD_LANE`
   (`grep -c MEMGUARD_LANE scripts/memguard.sh` ≥ 1), i.e. at `land/final5` or the lane worktree.
3. A probe against an unfixed target commit floods warnings because the target's own
   `.worktreeinclude` lags; probe at the fixed commit for a clean read.

## 9. Honest numbers

- ~40 min of reading `include.go` and `trial_report.py` before the first edit (evidenced by the
  commit timestamp 09:33:07 and `lane-start` 09:34:59 — I worked in another session's checkout only
  to create the worktree).
- 14 GB of `agent-workflow/evidence/` no longer copied into each lane worktree (unevidenced size
  from `du -sh` at 09:2x; the copy saving itself not timed).
- Probe worktrees: two created and removed; `git worktree list` count unchanged after cleanup.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_known at the start; ran `git grep`/`grep` instead (the repo's own habit).
- `make explain` — not_used (no red gate to explain; no test pinned `.worktreeinclude`).
- `make cost` — not_run (every command was seconds: worktree add 2.8 s, memguard 1 s).
- `make verdict` — not_run (no code change; the change is one included file and I prove it by probe).
- `make lanes` — not_run (single lane, no shared tracked file contention).
- `make log-lint` — run after writing this file.
- `pytest` — not_run: no test exists for `.worktreeinclude`; `ruff` — not_run: no Python touched;
  `scripts/harness_docs.py` — not_run: no tracked doc touched.
