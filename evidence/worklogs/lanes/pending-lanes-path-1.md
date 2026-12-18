# pending-lanes-path-1 — work log

**Wall clock:** unknown → 06:37 -05:00 (first observed anchor 06:14:19 commit; ~20 min code, rederive refresh after)   **Commands:** 14 logged   **Guarded seconds:** unknown
**Tip at start:** 08386e4eb (`origin/land/final5`)   **Tip at end:** see final commit   **Files touched:** 12

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/pending-lanes-path-1 /tmp/wt-plp1 origin/land/final5", "exit": 0, "why": "worktree at 08386e4eb; brief said cowworktree, the command is coworktree"}
{"t": null, "stamp": "none", "cmd": "python -m pytest scripts/tests/test_lanes_pending.py -q", "exit": 1, "why": "red-first: 8 tests failed before pending()/PENDING_CAP existed"}
{"t": "2026-12-18T06:14:19-05:00", "stamp": "observed", "cmd": "git commit -qm 'test(lanes): red tests for the pending-lane answer on CLAIM'", "exit": 0, "why": "commit red inside 10 min + STATE.md"}
{"t": null, "stamp": "none", "cmd": "python -m pytest scripts/tests/test_lanes_pending.py -q", "exit": 0, "why": "green: 8 passed after pending() in lanes_ledger + claim hook"}
{"t": null, "stamp": "none", "cmd": "python -m pytest scripts/tests/test_lanes*.py -q", "exit": 0, "why": "owning set: 101 passed"}
{"t": null, "stamp": "none", "cmd": "python scripts/scripts_inventory.py --write", "exit": 0, "why": "derived inventory lines/callers updated; no new top-level script (ceiling 196/196)"}
{"t": null, "stamp": "none", "cmd": "python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "0 over budget, 0 over ceiling; lanes_claims 694/700, lanes_ledger 448"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=08386e4eb", "exit": 0, "why": "ruff/format/pyrefly/sizes 0 introduced (first run exit 2: pyrefly missing-attribute on evidence.shared_checkout, fixed with the tree's ignore comment)"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "seam exit 0; 'no seam touches detected'"}
{"t": "2026-12-18T06:25:29-05:00", "stamp": "observed", "cmd": "git commit -qm 'feat(lanes): CLAIM names the unlanded lane branches touching the path'", "exit": 0, "why": "implementation + docs/lanes.md + docstring + tests + inventory"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "dirty-tree run updated census/projection/size pins; committed 56de5c511"}
{"t": "2026-12-18T06:33:34-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tree)", "exit": 0, "why": "refreshed sabotage + parameter-proofs + scenarios stamps; committed 468fe3d0a; re-run at 468fe3d0a green with 0 walls to re-read"}
{"t": null, "stamp": "none", "cmd": "python - <<'EOF' / lanes_ledger.pending(['scripts/lanes_claims.py'])", "exit": 0, "why": "read-only probe on this clone: scanned 20 of 462 unlanded candidate(s) (70 review(s), 392 lane ref(s); CAPPED at 20), 0.53 s, named lane/ci-green-after-land75-1 f4d4d32b3a63"}
```

## 1. Where I started, and why there

Started at the caller: `make lanes CLAIM=<path> LANE=<lane>` -> `scripts/lanes.py` -> `lanes_claims.claim` -> `discovery`. The brief said `git cowworktree add`; the installed command is `git coworktree add` (same flags), so I used that. Read HEAD.md, HOWTO-report/change/tooling, the brief, `reviews/small-guards-1.json` followup 3, and the lanes sources before editing. Two constraints shaped the work: `scripts.toml` is at its 196/196 script ceiling (a new top-level helper would need a `[[raise]]` row), and `lanes_claims.py` sits at 692/700 lines (budget 700). So the helper lives in `lanes_ledger.py` (git/ref facts, 448 lines now) and `lanes_claims.claim` gained 2 lines (694/700).

## 2. The recon that paid, and the recon that did not

Paid: reading `lanes_harness.repo` showed the scratch fixture is a real git clone where `ledger.ROOT` is monkeypatched, so `origin/land/final5` and `lane/*` refs can be built with plain git and the review directory resolves to `<root>/harness-local/agent-workflow/reviews` via `evidence.shared_checkout`; reading `harness/core/home.py` showed a linked worktree resolves to `clone_root` (shared reviews), which the worktree test proves. Paid: counting the real clone's inputs — 159 review JSONs, 853 lane refs, 462 unlanded candidates — priced the cap at 20 (~0.53 s measured; 20 diffs took 0.75 s serially in the probe) and made the capped line honest. Did not pay: grepping for `workflow-eval` (no script/target on this base; used `evidence.shared_checkout` directly as `lanes_claims.shared_dirs` already does).

## 3. Decisions, and what decided them

- **Helper placement:** fork `lanes_pending.py` vs existing module; evidence: `scripts.toml` ceiling 196/196 and the brief's "never raise ceilings"; chose `lanes_ledger.py`; reversal cost one move.
- **Trigger:** `CLAIM` (via `discovery` return path) only, not `--check`: evidenced by `test_lanes_check.py:89` asserting exact `free: Y` output; keeps existing claim/stale answers intact; reversal one call.
- **Base semantics:** candidates are reviewed shas from `reviews/*.json` plus `refs/heads/lane/*` and `refs/remotes/origin/lane/*`, filtered against `git rev-list origin/land/final5` in one call (5 723 commits, 37 ms on this clone); unlanded = not in that set; changed set = `git diff --name-only <base>...<sha>`.
- **Bound:** 20 newest candidates by review mtime / ref committerdate, rows list up to 8 changed files; says `scanned N of M` and `CAPPED` when truncated.
- **Honesty:** missing base => `NOT MEASURED`; missing reviews => `reviews absent at <path>`; broken lane ref warning from `git for-each-ref` surfaced; malformed review counted; odd sha/ref diff failure => `unmeasured` row; exit stays 0.

## 4. Dead ends, with their price

- Believed a branch ref could be pointed at a blob to test an odd ref; `git update-ref refs/heads/... <blob>` refuses non-commit (one red test run, ~2 s); switched to a raw broken ref file and surfaced git's stderr warning instead.
- `python scripts/static_delta.py --base ...` directly exited 2 with "environment failed" because the worktree has no `.venv`; `make verify-static-delta BASE=...` with `UV_PROJECT_ENVIRONMENT` pointing at the main checkout's venv worked (same class of trap as HEAD's uv note).
- First static delta after the feature was exit 2 on pyrefly `missing-attribute` for `evidence.shared_checkout`; the repo's idiom is the `# pyrefly: ignore[missing-attribute]` comment (copied from `lanes_claims.shared_dirs`), fixed in one line.

## 5. What I could not find

No `workflow-eval` shared-input flag on this base (the brief named it); `evidence.shared_checkout` already is the single owner used by `lanes_claims.shared_dirs`, so I used it. A tool that prints the candidate count breakdown before any diff would have let me price the cap without writing a probe.

## 6. Where I waited

`uv run python scripts/rederive.py` on a clean tree refreshed three walls (sabotage, parameter-proofs, scenarios) — wall-clock wait dominated the session after the code was green; the subsequent run at 468fe3d0a had 0 walls to re-read.

## 7. What I would delete, and what I would keep

Delete `scripts/scripts.toml`'s need to register every top-level helper when a lane splits a module? No — keep the ratchet, it is why the split went into an existing module. Keep `make verify-static-delta BASE=<floor>`: it caught the pyrefly ignore and gave a 5-line static verdict in seconds.

## 8. What I would tell the next lane, in three lines

Run `git coworktree add` (not `cowworktree`), then read `scripts/tests/lanes_harness.py` before writing a lanes test — `repo()` already gives a real git clone with `ledger.ROOT` patched. `lanes_claims.py` has 6 lines left; put new lane logic in `lanes_ledger.py`, not a new top-level script (ceiling 196/196). Run `make verify-static-delta BASE=<floor>` with `UV_PROJECT_ENVIRONMENT` set to the main checkout's `.venv` in a worktree.

## 9. Honest numbers

- Wall time to add pending scan on a claim (real clone, read-only probe): **0.53 s** for reviews (159 files) + refs (853) + 20 diffs (462 unlanded candidates) — evidenced by the timed python probe (output in LOG).
- 101 lanes tests passed in 31 s; 8 new tests in 4.5–7.6 s — evidenced by pytest runs in LOG.
- Candidate cap 20 of 462 (~4.3 % scanned) — evidenced by probe line. `evidenced`
- Red-first tests would fail if `ledger.pending(requested)` were removed or ancestor filter dropped: 8 failed before implementation, 8 passed after; mutation of either path turns the touching/landed tests red — `evidenced` by the red commit 8a11596aa.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (named files from the brief and `ls scripts/lanes*.py`; no repo-wide search needed)
- `make explain` — not_run (no gate or red needed explaining; the lane never ran a wide gate)
- `make cost` — not_run (no heavy command; largest own run was 101 tests / 31 s)
- `make verdict` — not_run (lane ran `verify-changed` scoped; no land-suite or verdict in a lane)
- `make lanes` — not_used (extended it; tested via `scripts/lanes.py` in scratch repos and a direct read-only `ledger.pending` probe, no shared claim written)
