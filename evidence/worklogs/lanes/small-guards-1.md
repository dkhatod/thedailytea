# small-guards-1 — work log

## LOG

```jsonl
{"t": "2026-12-18T03:40:59-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git log --oneline -3 origin/land/final5", "exit": 0, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 7a90a7856 HEAD; echo $?", "exit": 1, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --check", "exit": 1, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "refresh"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_context_map.py::test_the_tracked_map_matches_this_tree -q", "exit": 1, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_static_argv_parity.py::test_both_static_stages_carry_the_context_map_check -q", "exit": 1, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=HEAD", "exit": 2, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=HEAD (stale map, no braces)", "exit": 0, "why": "proof"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=HEAD (stale map, braced)", "exit": 2, "why": "proof"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_context_map.py scripts/tests/test_static_argv_parity.py -q", "exit": 0, "why": "owning-tests"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=08386e4eb", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "check"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "seam"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py::test_a_shallow_checkout_does_not_excuse_a_sha_less_stamp -q", "exit": 1, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py scripts/tests/test_tip_stamps.py -q", "exit": 0, "why": "owning-tests"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_private_material.py -q", "exit": 0, "why": "owning-tests"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_page_shots.py scripts/edition_reel/tests/test_showcase_vocabulary.py -q -rs", "exit": 0, "why": "proof"}
{"t": null, "stamp": "none", "cmd": "git stash list", "exit": 0, "why": "recover"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "check"}
```

**Wall clock:** ~03:42 → ~04:55 (~73 min)   **Commands:** ~80   **Guarded seconds:** 224.1 s (final verify-changed) + 417 s (walls refresh)
**Tip at start:** 08386e4eb   **Tip at end:** de335d8ce + this worklog commit   **Files touched:** 12 (main lane) + 2 (cache branch) + 2 (shallow branch)

## 1. Where I started, and why there
The brief's first premise held for one fix of three. At **08386e4eb** (origin/land/final5 tip):
- **fix 2 is real**: `evidence/context-map.json` is stale (25 -> 35 `visibility.data_edges` rows; 2
  governing docs and 5 link-graph entries move too) and `scripts/context_map.py --check` exits 1
  while no Makefile arm, workflow or harness.toml trigger ran it.
- **fix 1 is not on this floor**: `scripts/tip_stamps.py` at 08386e4eb has no `--signal` verb and
  no shallow branch at all; the whole feature is on **lane/wall-signal-followups-1** (7a90a7856),
  which `git merge-base --is-ancestor 7a90a7856 HEAD` answers 1 for (unmerged; fork point 9c079cb3b,
  21 files ahead, while the floor is 217 files past it).
- **fix 3 is not on this floor either**: `scripts/edition_reel/tests/private_material.py` exists
  only on lane/fresh-clone-corpus-red-1 (e44d21c29) and land/76 — `git grep -rn private_material` on
  the floor finds nothing; the floor's tests carry no corpus guard at all.
- `scripts/tests/test_wall_signal.py` does not exist on the floor (the brief names it); the owning
  test for fix 1 lives on that lane's branch.

So: fix 2 was built and landed on the lane branch from the floor; fixes 1 and 3 were built as
commits **on top of those unlanded lane tips** (branches lane/small-guards-1-shallow off 7a90a7856
and lane/small-guards-1-cache off e44d21c29) so the lander can carry them when those lanes land.

## 2. The recon that paid, and the recon that did not
- `git merge-base --is-ancestor <review-sha> HEAD; echo $?` — the one command that told me two of
  three fixes could not be made on the floor; it should have been my first.
- `uv run python scripts/context_map.py --check` — exit 1, 0.21 s warm (0.27 s cold), message names
  the file and the fix (--write). That is the gate cost, well inside the ~2 s target.
- `git grep -n shallow -- scripts` — no match but two comments: the floor has no wall-signal code.
- `git diff -U0 Makefile` after wiring `MAP_CHECK`: running the gate found that
  **verify-static-changed swallowed every red ahead of the vulture snippet**. `VULTURE_RATCHET_SCOPED`
  carried a bare `;`, which ENDS a shell `&&` list: measured on a stale map, `context_map --check`
  exited 1, the snippet ran anyway, `check_sizes` was the only exit code and the gate printed
  "green for 2 file(s)" and exited **0**. Wrapping the snippet in `{ ...; }` makes it one command;
  same tree, gate exits 1 at "context-map: STALE". (Caught only because the gate echoed the STALE
  line between "doc citations" and "vulture" — the exit code alone looked green.)
- `wc -c docs/CONTEXT.md` = **1532** against a 1536 B L2 cap: the obvious doc home had 4 bytes of
  room, so the doc line went to `docs/testing-and-deployment.md` (governs the Makefile) instead.
- `git grep -n "VULTURE_RATCHET_SCOPED" Makefile`: two call sites, both tolerate a braced group.

## 3. Decisions, and what decided them
- **Where the map check runs**: one `MAP_CHECK` variable beside `CARD_CHECK`, called from
  verify-static's whole-tree arm (ahead of the linters: a stale map is a page fact a type count
  must not hide), from the shared `SCOPED_STATIC` chain, and from verify-static-changed's 0-changed
  arm. The scoped chain spells the bare command because a wrapper's `||` after a failing linter
  would blame the map. Reversal: delete three lines.
- **Fix the swallowing, in the same commit**: without it the map check's red never reached the exit
  code of a lane gate, so fix 2 would not have done anything. Cost: six comment lines and two braces.
- **Fix 1/3 on branches off the lane tips**, never on the floor: a guard for code that is not there
  cannot be tested or mutated. The side branches carry a note that they sit on unlanded lanes.
- **private_material derives the cache as `corpus.parent / "cache" / "edition-reel-pictures"`** and
  `missing_showcase` keeps two args: `test_showcase_vocabulary.py` is at 291/291 lines and
  `showcase_png.py` at 376/376 — a third parameter pushed the first 3 lines over budget and a named
  constant pushed the second 1 line over. No ceiling was raised and no code compressed.
- **docs/README.md verified date bumped 2026-12-17 -> 2026-12-18** because it governs the Makefile,
  which moved in my commit; the date is a field the map embeds, so the bump restaled the map and it
  was regenerated in the same commit (`check_doc_freshness` named it, not me).

## 4. Dead ends, with their price
- *The floor has the reviewed code* (~4 min): looked for `--signal` and `private_material.py` at
  08386e4eb, found neither, then spent the time working out which branch each belongs to.
- *`git stash push -- <paths>` in the shared repo* (~5 min): git answered "subcommand wasn't
  specified; 'push' can't be assumed", the chained `git stash pop` then popped **another lane's**
  stash (stash@{0}, lane/compose-prefix-cache-1) into my worktree with conflicts and materialised an
  untracked `page_prefix.py` + `memo.py`. Recovered with `git checkout HEAD --` + `rm`; the stash
  entry is intact (`git stash list` still shows it). **In a worktree that shares a repository, copy
  the file aside — never stash.**
- *Running the showcase compose tests* (~15 min lost): each run composes/screenshot pages and other
  lanes were saturating the machine; two fabric_exec calls hit the 120 s kernel cap and two
  `perl alarm` runs were killed mid-file. The proofs that landed: the fast skip run (0.86 s) and the
  unit tests (0.09 s); the cache-present run was launched with `nohup`.

## 5. What I could not find
Nothing told me at the start which reviewed lanes were **unlanded** relative to my floor. Three
`git log -1 <review sha>` calls answered it, but only after I had already read the code. A tool
that printed "pending lane branches touching scripts/tip_stamps.py: lane/wall-signal-followups-1
ahead of origin/land/final5" — one `make lanes`-like line, or `make find` printing branch
containment — would have saved the first ten minutes and stopped me wiring a guard against code
that is not on my tree. The brief set this trap for me: all three reviews were written on other
branches, and only one of the three code sites existed at the floor.

## 6. Where I waited
- Other lanes' gates (wt-wros1, wt-lpm1, wt-wfe1) at 100% CPU from 03:56 on: `uv run` + pytest
  wall times roughly doubled; two fabric_exec calls died at the 120 s kernel cap.
- The walls refresh at the final commit: sabotage 322.8 s, parameter-proofs 75.8 s, scenarios 7.7 s,
  parity 12.2 s (~7 min, and it must run ALONE: the first attempt ran while `make verify-changed`
  was running in the same worktree, sabotage left `scripts/verify_changed.py` mutated, parameter-proofs
  went 2 red and the gate was BASELINE RED. A sabotage line reading "tree unchanged (0 -> 0
  paths)" is the signal nothing else is mutating).
- No lock waits; `uv` built the worktree venv in 0.8 s each time.

## 7. What I would delete, and what I would keep
- **Delete**: the bare `;` inside `VULTURE_RATCHET_SCOPED` (now a `{ ...; }` group). It was a
  silent green on a red gate and nobody would have found it by reading the recipe.
- **Keep**: the recipe pins (`scripts/tests/test_static_argv_parity.py` for the vulture group, the new
  `test_both_static_stages_carry_the_context_map_check` in test_context_map.py). Three mutations of
  the Makefile each red one of them in 0.08 s.

## 8. What I would tell the next lane, in three lines
1. Before implementing a review followup, run `git merge-base --is-ancestor <review sha> HEAD`;
   two of this brief's three fixes were on branches that never reached the floor.
2. A gate that prints its green line is not a gate that exits 0 on a red — the stale map printed
   "green for 2 file(s)" while `context_map.py --check` exited 1; read the whole log, not `$?`.
   And your own worklog is a markdown doc the map counts: commit it, run `--write`, commit the map.
3. In a shared repo worktree use `cp` /tmp instead of `git stash`; a failed `push` still leaves
   `pop` able to take someone else's stash.

## 9. Honest numbers
- Gate cost of the new check: **0.21 s warm / 0.27 s cold** per invocation, 3 call sites — but a
  lane hits one per run (evidenced: `/usr/bin/time -p` above).
- Lane gate at the first fix commit: verify-changed BASE=08386e4eb = **static 18.2 s + tests 31.7 s
  = 53.5 s**, 85 passed, 4 of 902 test files selected (evidenced: /tmp/verify-changed-sg1.log, run id
  20261218T085225-907fd0156a). At the FINAL commit bf35735cb: **static 24.5 s + tests 194.5 s =
  224.1 s**, 234 passed, 1 skipped, 11 of 902 files selected (more because the sabotage catalogue
  row reaches test_sabotage, test_view and test_tip_audit; evidenced: /tmp/verify-changed-final.log,
  run 20261218T094300-8d305413fe).
- Walls at 9debb2382: sabotage **65/65 BITE in 322.8 s**, parameter-proofs 17/17 in 75.8 s,
  scenarios 49 in 7.7 s, parity 77 passed in 12.2 s; rederive report/size pins/census/reachable all
  green. tip-audit at bf35735cb: 87/88, 0 of 4 walls STALE — the one red is `suite_green.json`
  stale, the land receipt, which is the lander's to write (`make land-suite` is forbidden in a
  lane).
- Three detours the gates named on the way: the new Makefile line was UNCOVERED by the sabotage
  catalogue (a row was added), and the tracked map staled twice after rederive moved a doc (each
  reds the lane gate as designed).
- At de335d8ce (after the wall re-read): verify-changed BASE=08386e4eb = static 17.8 s + tests
  158.9 s = **181.2 s**, exit 0 (run 20261218T100450-b13003f8b5); tip-audit 87/88 with 0 of 4 walls
  STALE and the one red the land receipt; static_delta PASS; seam \"no seam touches detected\";
  check_sizes --changed 08386e4eb: 4 files, 0 over budget, 0 over ceiling.
- Fix 3 before: 7 tests red (review fresh-clone-corpus-red-1, evidenced by a review file; my own run
  with HEAD's guard showed "F" before the alarm). After: 8 skipped in 0.86 s (evidenced, this lane).
- Time lost to the false premise (fixes 1 and 3 not at the floor): ~10 min (unevidenced).
- Time lost to other lanes' load + compose tests: ~15 min (unevidenced).

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the reviewed files were named by the brief and I `git grep`ed them; I did
  not need a search for a thing whose path I already had).
- `make explain` — not_used (I read the recipes in the Makefile itself, which is what explain prints).
- `make cost` — not_run (no run big enough to price: tests I ran are 0.05–6.9 s).
- `make verdict` — not_run (no receipt to read at this sha; tip-audit --require-tip answers the
  merge-side question on a lane branch and is recorded in the report).
- `make lanes CLAIM=…` — not_run (no other lane claimed the files; the shared harness-local writes
  are the evidence dir, which is append-only per lane).
- `make verify-fast` / `make verify-full` — not_run (forbidden in a lane; the floor's receipt stands).
- `make evidence` — not_present on this floor's spelling for lanes (wrote to the shared
  `harness-local/agent-workflow/evidence/` directly, as HEAD.md says).
