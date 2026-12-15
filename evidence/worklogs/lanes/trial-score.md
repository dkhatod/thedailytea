# trial-score — the arm's own lanes, scored with the control's rule

**Absolute path of this log:** `/Users/dkat/Documents/cs/tea-pgstack/evidence/worklogs/lanes/trial-score.md`
**Worktree:** `/tmp/wt-tscore` (`git coworktree add /tmp/wt-tscore -b lane/trial-score origin/land/ready`,
`git rev-parse` → `71781af91ab7b71eed437c6b329fd4927767b999` before the first edit). Branch `lane/trial-score`.
**Study lane:** read-only over records; the only files written are `evidence/trial/SCORE.md`, one row in
`evidence/reviews.jsonl`, and this log. **Search binary:** `command -v rg` → `/Users/dkat/.pi/agent/bin/rg`.

## 1. What the lane found, in five sentences

The arm was live on every lane in the window (`git merge-base --is-ancestor 8cb82c817` → YES, 12 of 12
branches, 6 of 6 heads), so **no lane is "older base"**. **Not one** of the 10 post-arm work logs carries a
`## LOG` block (`grep -c '## LOG'` → 0 in all 10) and **not one** of the 15 lanes quotes the arm's printed
`next  make …` line, so the pre-registered strict rung yields **N = 0 of 15** and "printed" is *derivable* for
3 lanes (`rev-gates`, `rev-code` doc → `fact`+`find`; `land-protect2` harness → `explain`+`fact`), never
observed. On the prose rung the treatment is **narrow 0 of 8, broad 0 of 8**, against a pinned control of
**4 of 16 broad, 1 of 16 narrow**. `TTC` is `NOT MEASURED` (0 timestamped rows in 10 logs) and 7 of 15 lanes are
**excluded and named**, so the position is `INSUFFICIENT (N=8)`: 12 readable lanes to fire or spare the
falsifier (`< 6/16`), ≥ 30 for power. The limit is the record, not the arm — the one lane that documents
being shown `explain`+`fact` (`land-protect2`) moved on with `git merge-base --is-ancestor`.

## 2. Where the numbers are

`evidence/trial/SCORE.md` (8 190 B ≤ 8 KB) holds **both tables**: Table A the 16 control lanes with their
first repo-fact command and its broad/narrow flags (`control.jsonl`), Table B the 15 lanes in the window with
`log` / `LOG` / `arm` / first command / narrow / broad, and §6 the position. One row in
`evidence/reviews.jsonl` (`grid: "trial"`, no findings — a finding would need a reds row this lane did not
claim, and the counts live in the note).

## 3. Problems hit, and what they cost

- **The two log directories.** `evidence/worklogs/lanes/` (10 files, the new home) and
  `harness-local/agent-workflow/evidence/worklogs/lanes/` (57 files, the old one) both exist on this base.
  Only `cap-children` of the 14 had its log in the old one, so the search had to be per-ref
  (`git for-each-ref` + `git ls-tree`) to find `rev-data-2` and `rev-law-2`, whose logs live on their own
  unmerged branches. Cost: ~6 commands, and one wrong first guess (`ls harness-local/…/lanes` → "ABSENT" for
  13 of 15) that looked like a finding and was a path error.
- **`rg -c` with a directory argument exits 127 here** (`rc=127` on an otherwise valid pattern); `grep` is the
  reliable form on this PATH. Cost: one wasted command, and a reminder that `rg` is a shim (`§47`).
- **The read tool serves long files as a stub** (`Cut, 8175 B`) — `sed -n`/`grep` on the file is the way, which
  is also what `rev-data-2` reports. Cost: 3 reads re-issued.
- **`make reds` was skipped** as instructed (280–314 s); nothing in this lane needed it.

## 4. Six properties, one line each

- **performance** — the lane added no runtime path; the two things it did run cost `python3 scripts/reviews.py
  --check` (≈0.4 s) and `claim_kit.py --dry-run` (≈0.1 s, ×3). Not measured beyond wall observation; no gate
  slowed.
- **efficiency** — reading records only: ~40 commands, no suite, no `make reds`, peak RSS unmeasured (no
  `make cost` run — see §5).
- **extensibility** — the second caller is the next trial adjudicator: `SCORE.md`'s rule columns are mechanical
  (`# | lane | log | LOG | arm | first command | narrow | broad`), so 12 more lanes append rows without changing
  the procedure.
- **flexibility** — the four choices are **data** (which lanes, which command was first, which rung), the rung
  order and the verb sets are **procedure** (copied from `CONTROL.md`/`utilization.py`, not re-invented), and
  the one judgement stays visible in the `prose` column rather than in code.
- **maintainability** — no code changed; the owner left behind is the trial (`claims.jsonl` row
  `2026-12-14-trial-routed-first-move`, expires 2027-01-15) and this page (expires 2027-01-12). The page is at
  8 190 B against an 8 KB brief cap, so the next lane must cut before it adds.
- **future-proofing** — the scores are stamped to `71781af91`; logs are append-only, so a re-derivation may
  move a first move with no error anywhere. What would force a rewrite: a lane that starts writing `## LOG`
  blocks again makes the strict rung non-empty and the prose rung incomparable.

## 5. The five I ran, and what I skipped

Ran: `git merge-base --is-ancestor` (arm ancestry), `git for-each-ref` + `git ls-tree` (log hunt),
`grep -c '## LOG'` / `grep -n 'next  make'` (the two zeros), `python3 scripts/claim_kit.py --dry-run` (what
the arm prints, per class), `python3 scripts/reviews.py --check` (0 problems, 21 rows). Skipped: `make reds`
(280–314 s, instructed), `make cost` (no expensive run to price — and that is the honest answer for a
records-only lane), `make selftest`/`make verify-*` (no code changed).

## 6. Handoff, one paragraph

What I would put on screen when starting: the window has **no LOG blocks**, so any study that pre-registers a
LOG-rung measurement is measuring a corpus that stopped carrying one — fix that before adding lanes, or the
arm will keep looking unmeasurable for a reason that has nothing to do with verbs. The cheapest high-value
next step is not more lanes: it is one line in the lane brief ("close with a `LOG` block, `"t"` stamped") plus
the 12-lane adjudication, because 12 readable lanes at the current 8/15 readable rate means ~10 more lanes
started. Two arm defects are worth a lane of their own: `UNLANDED` in `scripts/claim_kit.py:370` is dead code
(`fact` prints though declared unlanded, which is the failing test `CONTROL.md` found), and a claim on an
absent path still prints verbs. And this lane is itself a datum: it meant to log with stamps and did not open
the sidecar before the first probe, so every `"t"` in its own LOG is `null` — the rule needs the log opened
before the work, not after.

## LOG

```jsonl
{"t": null, "cmd": "git fetch origin --quiet; git rev-parse origin/land/ready", "exit": 0, "why": "verify-base"}
{"t": null, "cmd": "command -v rg", "exit": 0, "why": "rg-path"}
{"t": null, "cmd": "git coworktree add /tmp/wt-tscore -b lane/trial-score origin/land/ready", "exit": 0, "why": "setup"}
{"t": null, "cmd": "ls evidence/worklogs/lanes | wc -l; ls harness-local/agent-workflow/evidence/worklogs/lanes | wc -l", "exit": 0, "why": "corpus"}
{"t": null, "cmd": "git for-each-ref --format='%(refname:short)' | while read r; do git ls-tree -r --name-only $r | grep worklogs/lanes/; done", "exit": 0, "why": "find-logs"}
{"t": null, "cmd": "git merge-base --is-ancestor 8cb82c817 <ref>  # 12/12 branches, 6/6 heads; NO for harness-audit, instrument-review", "exit": 0, "why": "arm-live"}
{"t": null, "cmd": "grep -c '## LOG' evidence/worklogs/lanes/*.md  # 0 in all 10", "exit": 0, "why": "strict-rung"}
{"t": null, "cmd": "grep -l '## 10\\.' evidence/worklogs/lanes/*.md | wc -l  # 0", "exit": 0, "why": "skip-classes"}
{"t": null, "cmd": "grep -n 'next  make' evidence/worklogs/lanes/*.md  # 0 hits", "exit": 1, "why": "verb-block-quoted"}
{"t": null, "cmd": "rg -c 'make explain|make fact|make find' evidence/worklogs/lanes/", "exit": 127, "why": "wrong-tool"}
{"t": null, "cmd": "python3 scripts/claim_kit.py --dry-run evidence/reviews/GATES.md  # fact+find", "exit": 0, "why": "arm-doc-class"}
{"t": null, "cmd": "python3 scripts/claim_kit.py --dry-run harness/core/life_sources.py  # explain+fact", "exit": 0, "why": "arm-harness-class"}
{"t": null, "cmd": "python3 scripts/claim_kit.py --dry-run evidence/trial/SCORE.md  # fact+find on an absent path", "exit": 0, "why": "confounder-4"}
{"t": null, "cmd": "git show lane/rev-data-2:evidence/worklogs/lanes/rev-data-2.md | sed -n '1,16p'", "exit": 0, "why": "first-move"}
{"t": null, "cmd": "git show lane/rev-law-2:evidence/worklogs/lanes/rev-law-2.md | sed -n '1,16p'", "exit": 0, "why": "first-move"}
{"t": null, "cmd": "sed -n '1,40p' evidence/worklogs/lanes/land-reviews.md  # a 15th lane in the window, log found late", "exit": 0, "why": "missed-lane"}
{"t": null, "cmd": "grep -c '\"t\"' evidence/worklogs/lanes/*.md  # 0 of 10 -> TTC NOT MEASURED", "exit": 0, "why": "ttc"}
{"t": null, "cmd": "python3 -c \"...Counter(r['verdict'] for r in reviews.jsonl)\"  # 13/1/6", "exit": 0, "why": "blind-proxy"}
{"t": null, "cmd": "grep -n UNLANDED scripts/claim_kit.py  # definition only -> dead code", "exit": 0, "why": "arm-defect"}
{"t": null, "cmd": "python3 scripts/reviews.py --check", "exit": 0, "why": "ledger-valid"}
{"t": null, "cmd": "git commit -m 'trial(score): ...'", "exit": 0, "why": "commit"}
```
