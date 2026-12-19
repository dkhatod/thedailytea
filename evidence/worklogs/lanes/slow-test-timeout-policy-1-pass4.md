# slow-test-timeout-policy-1-pass4 — work log

**Wall clock:** 2026-12-19T11:05:00-05:00 → 2026-12-19T11:30:00-05:00 (~25 min)   **Commands:** see LOG   **Guarded seconds:** unknown
**Tip at start:** 9c24e08e7   **Tip at end:** bb02f29b7   **Files touched:** STATE.md, evidence/worklogs/lanes/slow-test-timeout-policy-1-pass3.md, evidence/worklogs/lanes/slow-test-timeout-policy-1-pass4.md, evidence/context-map.json, scripts/tip_stamps.json

## LOG

```jsonl
{"t": "2026-12-19T11:05:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/slow-test-timeout-policy-1-pass4 /tmp/wt-slow1p4 lane/slow-test-timeout-policy-1-pass3", "exit": 0, "why": "base 9c24e08e7"}
{"t": null, "stamp": "none", "cmd": "read brief, docs/harness/HEAD.md, reviews/slow-test-timeout-policy-1-pass3.json followup 1, pass3 worklog, STATE.md; git diff --name-only 9c7d2eb36..9c24e08e7 (6 files) and b07129852..9c24e08e7 (STATE.md, evidence/context-map.json)", "exit": 0, "why": "docs/prose provenance only"}
{"t": null, "stamp": "none", "cmd": "edit evidence/worklogs/lanes/slow-test-timeout-policy-1-pass3.md: Tip at end -> 9c24e08e7; edit STATE.md: Final clean tree -> 9c24e08e7 (identical to b07129852 except STATE.md + evidence/context-map.json), pass4 done/proof lines; write this worklog", "exit": 0, "why": "review followup 1 provenance"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "new worklog + STATE captured"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=9c24e08e7", "exit": 0, "why": "docs-only arm: 0 python files differ, linters NOT run"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=9c24e08e7", "exit": 0, "why": "PASS new 0 pre-existing 0"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=9c24e08e7", "exit": 0, "why": "green vacuous, docs-only"}
{"t": null, "stamp": "none", "cmd": "make check-comments ARGS=--changed", "exit": 0, "why": "0 unmarked comments"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "0 red"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "96/97 checks; sole red lander-owned suite_green receipt; walls STALE until scenarios re-read"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'docs(lane): correct pass3 Tip at end and STATE proof'", "exit": 0, "why": "docs commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean-tree rederive: evidence/worklogs/lanes/ is a scenarios input; scenarios re-read green, scripts/tip_stamps.json rewritten"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'chore(walls): refresh pass4 wall stamps'", "exit": 0, "why": "final wall certificate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean-tree rederive: 0 of 4 walls to re-read"}
{"t": null, "stamp": "none", "cmd": "edit STATE.md Proof to name the final docs commit and stamp commit; uv run python scripts/context_map.py --write; git commit -m 'docs(lane): final STATE proofs for pass4'", "exit": 0, "why": "final clean tree"}
{"t": null, "stamp": "none", "cmd": "final clean-tree gates: make verify-static-changed BASE=9c24e08e7; make verify-static-delta BASE=9c24e08e7; make check-sizes-changed BASE=9c24e08e7; make check-comments ARGS=--changed; make log-lint; uv run python scripts/tip_audit.py --require-tip; uv run python scripts/rederive.py; uv run python scripts/context_map.py --check", "exit": 0, "why": "docs-only arm / NOT MEASURED honest; static_delta PASS; sizes 0 over; comments 0 unmarked; log-lint 0 red; tip_audit 96/97 (lander receipt only) 0/4 walls STALE; rederive 0/4 walls; context-map green LAST"}
```

## 1. Where I started, and why there

At review(slow-test-timeout-policy-1-pass3) followup 1: pass3's own worklog header left `Tip at end` as
`this branch's HEAD (the pass3 docs/wall commits)`, and STATE.md's Proof named `b07129852` as the
"Final clean tree" while the pass3 branch tip is `9c24e08e7`. The review re-ran every measurement at
`9c24e08e7` and found them all holding, so the fix is provenance, not numbers: no code, test or
policy prose changes.

## 2. The recon that paid, and the recon that did not

- Paid: `git diff --name-only 9c7d2eb36..9c24e08e7` prints the exact 6 files the pass3 worklog header
  already lists — so `Files touched` and `Tip at start` (`9c7d2eb36`) were accurate and only
  `Tip at end` needed the real sha.
- Paid: `git diff --name-only b07129852..9c24e08e7` prints only `STATE.md` and
  `evidence/context-map.json`: the pass3 final commit is the stamp commit `b07129852` plus a docs
  commit no wall reads, which is exactly the wording STATE now uses.
- Paid: reading `scripts/tip_inputs.py` and the pass3 worklog: `evidence/worklogs/lanes/` is a
  scenarios input, so this worklog plus the pass3 header edit stale scenarios and need one clean-tree
  rederive and stamp commit; `STATE.md` and `evidence/context-map.json` are read by no wall.
- Bought nothing: none — every read changed the edit.

## 3. Decisions, and what decided them

- `Tip at end` set to `9c24e08e7`, the branch tip the review named, not a new pass4 sha: the header
  describes the pass3 lane's own commit range, which is fixed at `9c24e08e7`.
- STATE Proof states the pass3 final commit is `9c24e08e7` and that its tree equals `b07129852`
  except `STATE.md` and `evidence/context-map.json` (from the git diff above), rather than renaming
  the clean-tree measurement to a commit it was not taken at.
- Pass4's own stamp commit is named in STATE after it exists, so the next reviewer can check the
  wall receipt against the real sha instead of a bowdlerised label.
- Wall stamps refreshed from clean-tree `rederive.py`, never hand-edited: the certificate is the
  external judge of the inputs digest.

## 4. Dead ends, with their price

No dead end. The one trap avoided for free by reading pass3's dead ends: editing the worklog after
the stamp commit re-stales scenarios; this worklog's text was final before the stamp commit so the
final docs commit only moves STATE.md and the context map, which no wall reads. One measured cost:
the scenarios re-read (6.7 s committed in `scripts/tip_stamps.json` at `f5c410527`; the reviewer's independent `make scenarios` at `bb02f29b7` measured 49 cases 5.9 s green) at the docs commit.

## 5. What I could not find

No gap at this pass besides the one the pass3 review already disclosed: the 900 s slow deadline is
still not the effective bound under `make tests`/`verify-changed` at this base (`TIMEOUT ?= 600`
bounds the selected child) until land-79's `_selected_timeout` lands, and CI static 33 s is cited
from `ci-land-78-reds-1`, not re-measured here. A tool printing the effective selected-child
deadline at this tree would stop the re-derivation.

## 6. Where I waited

Clean-tree `rederive.py` ~21 s (scenarios re-read 6.7 s committed receipt plus the pin audit); `tip_audit` ~11 s;
`verify-static-changed` ~10–16 s; `static_delta` ~5–8 s; every other gate under 2 s.

## 7. What I would delete, and what I would keep

Delete the free-text `Tip at end` escape hatch from the worklog shape: every lane discovers one commit
too late that its own final sha cannot be written inside the commit that carries it; a header field
say `Tip at end: <final content sha>` filled by the lander or derived by `log-lint` from the branch
would be true without a followup pass. Keep `rederive.py` as the only way stamps change, and keep
`STATE.md` as the one page that says which sha each measurement was taken at.

## 8. What I would tell the next lane, in three lines

Run `git diff --name-only <pre-stamp>..<tip>` before calling any tree "final": a stamp commit is
rarely the branch tip. `evidence/worklogs/lanes/` is a scenarios input; finish every worklog edit
before the stamp commit. Put the stamp commit's real sha in STATE, not a nickname.

## 9. Honest numbers

- Docs-only: 0 python/test files differ from `9c24e08e7` (evidenced: `git diff --name-only`,
  `verify-static-changed`).
- Files touched: 5 tracked — STATE.md, pass3 worklog header line, this pass4 worklog,
  evidence/context-map.json, scripts/tip_stamps.json (evidenced: `git diff --stat 9c24e08e7..HEAD`).
- `rederive`: scenarios re-read once at the docs commit (6.7 s committed receipt, evidenced:
  `scripts/tip_stamps.json` sha transition `fe2437611 -> f5c410527`; the reviewer's independent
  `make scenarios` at `bb02f29b7` measured 49 cases 5.9 s green), 0 of 4 walls STALE on the final
  clean tree (evidenced: rederive output).
- `verify-static-changed` docs-only arm: 0 python files differ, linters NOT run (NOT MEASURED for
  lint by design; evidenced: command output).
- `tip_audit --require-tip`: 96/97, sole red the lander-owned `suite_green` receipt, 0 of 4 walls
  STALE (evidenced: command output).
- Time spent in wall re-reads: 6.7 s committed receipt (evidenced: `scripts/tip_stamps.json`; the reviewer measured 5.9 s at `bb02f29b7`); everything else read/edit (~20 min, unevidenced).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make cost` — not_needed (docs-only)
- `make explain` — not_used (no gate read needed)
- `make find` — not_used (grepped directly)
- `make lanes` — not_used (own worktree; no claim conflict)
- `make verdict` — not_used (lane does not merge; scoped checks only)

## Ambition and reframe

*(Added in pass5 after review of pass4 found this section absent from the tracked pass4 blob; the
work it describes is what pass4 actually did, recovered from its diff and commands. Pass6 reworded
the Altitude bullet to the auditable claim and re-signed scenarios.)*

- **Altitude — the outcome:** the next reviewer re-derives nothing. Every provenance claim names
  the exact commit (`9c7d2eb36`, `9c24e08e7`, `b07129852`, `2c6b0267f`), not a nickname, and the
  wall receipt (`scripts/tip_stamps.json`) is auditable: `tip_stamps.current` recomputes the input
  digest at HEAD and at the stamp sha, so a hand-edited sha or digest reds STALE; `tip_audit.walls`
  accepts the recorded green state — the signer's word, not independent re-execution; independent
  wall runs are separate evidence. *(Reworded in pass6: an earlier "cannot hand-edit" overstated
  enforcement — `scripts/tip_stamps.json` is tracked and writable.)*
- **Depth — the method:** raw git relationships, not prose: `git diff --name-only 9c7d2eb36..9c24e08e7`
  = 6 files; `git diff --name-only b07129852..9c24e08e7` = `STATE.md` + `evidence/context-map.json`
  only; the affected wall refreshed by clean-tree `rederive.py` (never a hand-edited stamp), with the
  real stamp commit `2c6b0267f` named in `STATE.md`.
- **Range — the borrowed habit:** the build/legal attestation habit — a record binds the exact
  content tree, not a human label; it keeps the pass3 final commit `9c24e08e7` distinguishable
  from the pass4 stamp commit `2c6b0267f`.
- **Reframe term:** **content-addressed attestation**. Rival term: **release tagging**. Sign: a
  tag or label survives later commits and says nothing about the bytes it was read at; a
  content-addressed attestation binds the exact tree digest and is stale the moment the tree moves.
