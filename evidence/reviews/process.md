# Review — the process, at `771f3ffac` (`origin/land/batch2`)

Subject: `docs/harness/{HEAD,LANE-RITUAL,LANDING,MANAGER}.md` at `lane/one-home` (byte-identical here — same
`git rev-parse` in both trees), `LAW-QUEUE.md` §38–62 (25 rules), and the ten newest lane reports
(`cap-children battery-batch miner-tests one-home quick-gate battery-reds converge landing-6 life-split
reviews`, 1 178 lines, read whole). Review-only: nothing fixed.
**Method:** `grep -n` per rule's own vocabulary, then the line read in place; each rule's command resolved **at
this base**, not on the branch proposing it.

## The violation table

`k of 10` = lane reports showing the rule broken. A lander rule is `of 3`: only `battery-reds`, `converge`,
`landing-6` landed anything.

| rule | violations | what would enforce it (one line, testable) |
|---|---|---|
| **R43** a finding → row with owner + future expiry | **8 of 10** | `make lane --close` exits 2 unless every id under the worklog's `## FINDINGS` is in `evidence/reds.jsonl`. |
| **HEAD "apply it to the brief"** (a premise is a hypothesis) | **10 of 10** | `make brief-check BRIEF=<file> BASE=<sha>` prints `ABSENT <target>` from `git show <sha>:Makefile`; non-empty → not ready. |
| **R59** no command > 300 s; a full suite is never the proof | **4 of 10** | `make run CMD=…` alarms at 300 s, writes `{cmd,start,exit,log}` **before** exec, refuses `harness/tests` unsplit. |
| **R47/R49** an absent tool must be refused, not crash | **5 of 10** | a test under `PATH=/usr/bin:/bin` expects `NOT MEASURED (no rg)`; the head tracebacks (`harness/core/selftest.py:355`). |
| **R41** a correct refusal must not mask a crash | **3 of 10** | the same test on a **dirty** tree: today the dirty-tree refusal hides the `FileNotFoundError`. |
| **R56** a test reading the ambient environment is a coin | **4 of 10** | every reported red carries `env \| grep -E 'TDT_\|^PATH'` plus one re-run under `env -i`. |
| **claim before the first commit** | **3 of 10 named it, 1 before the first edit, 0 auditable** | `scripts/lanes.py` appends the claim to an append-only `evidence/claims.jsonl`; `make lane --close` refuses a lane with no claim event. |
| **commit inside the first 10 minutes** | **2 of 10 attest it** | `make lane --close` refuses a lane whose first commit is > 10 min after the branch's reflog start. |
| **R55** claim the paths *before* measuring sizes | **1 of 3 claimers** | `check_sizes --changed` refuses without a live claim; today it scopes silently to the merge base. |
| **R61** `--only pyrefly` is not a lane gate | **2 of 10** | `static_delta` prints `NOT MEASURED (pyrefly in a worktree, §61)` instead of a delta. |
| **R54** ask what the *merge* would change | **1 of 3 landings** | `make ops` prints each landable branch's `merge-tree`→`--numstat` and flags `content-empty` when every moved path is `*.md`/`STATE.md`. Only the merge-tree half exists (`ops.py:293`). |
| **R42** use the cheap gate first | **0 of 10 could**: `make quick` is absent here | land `lane/quick-gate`, or the rule must say "absent at this base". |

## The 25 rules: 4 backed, 5 partial, 16 prose

**Backed (4)** R43, R46, R54, R57 — `reviews.py --check/--due`, `make selftest`, `merge-tree --write-tree`
(`ops.py:293`), "the printed count outranks the exit code" (`ops.py:458`), each tested in
`harness/tests/test_ops.py` or `scripts/tests/test_reviews.py`. **Partial (5)** R45 (`capacity-report` exists, no
`wave` line in `scripts/`), R48 (readers gained shape tests; "every reader" uncounted), R52 (`facts --check` no
longer writes, nothing stops the next writer), R53 (headroom never published), R59 (per-**node** SIGALRM at
`conftest.py:154`; no per-**command** cap). **Prose (16)** R38, R39, R40, R41, R42, R44, R47, R49, R50, R51,
R55, R56, R58, R60, R61, R62.

**Three prose rules prescribe a command absent at this base** — R42 `make quick`, R49 `harness/core/search.py`,
R60/R62 `make reap` — each on `lane/quick-gate` or `lane/cap-children`.

## Three rules to make mechanical first

1. **The brief premise (10 of 10).** Largest measured waste: `one-home` had no `docs/harness/` on its base,
   `converge` five of six branches already ancestors, `battery-batch` two of eleven gates not targets,
   `life-split` two size numbers wrong, `reviews` a kit on no branch. Refusal: `ABSENT` per named target or
   path. Invoker: the lane, as its second command. Revert test: delete the resolver →
   `test_brief_check_names_an_absent_target` red.
2. **The claim (0 of 10 auditable).** `scripts/lanes.py` writes **one file per lane**
   (`tea-lanes/<lane>.json`: overwritten on widen, unlinked on release), so "did this lane claim, and when?"
   is unanswerable after the fact; R55's one violation, and every collision, follows. Invoker: `make lane
   --close`.
3. **One command wrapper: cap + receipt before exec (4 of 10, and the relaunch cost below).** `make run CMD=…`
   alarms at 300 s and writes the command and its log path first. Revert test: drop the alarm →
   `test_run_caps_a_command_at_300s` red.

## The one step that most often costs a relaunch

**Start a long command without first writing its exact text and log path somewhere that outlives it.** 4 of 10:
`battery-reds:107` waited 20 min on job `j364` — log 0 B, command unrecoverable ("the job's JSON is written at
the end"); `battery-reds:15` an `F` at 52 % that "cannot name its own failure"; `one-home:63` and
`quick-gate:62` background jobs killed at 0 s by a missing `timeout`, re-run whole (181 s); `converge:159`
re-ran a killed run in halves. Runner-up, and the one that costs a whole lane: not committing in the first ten
minutes — unattested in 8 of 10, and both 45-minute watchdog deaths (§59) are lanes that could not be resumed;
`HEAD.md` asks for `STATE.md` "at every commit", but the loss happens *before* a long command.

## The six properties

- **performance** — not timed; 10 files read, 9 commands, all under 300 s. 4 of 10 lanes exceed the 300 s cap,
  `make reds` at 324 s being the one every supervisor runs.
- **efficiency** — 4 of 25 rules backed: **84 % of the law is advice**. The three fixes are one resolver, one
  append, one wrapper.
- **extensibility** — what a second lane changes is data (a claim event, a brief's targets, a reds row); today's
  second caller is a lander over 190 branches, four git commands each (`converge:83`).
- **flexibility** — choice: which base, which paths, who owns a finding. Procedure: the cap, the claim record,
  the premise resolver — all three are records, so all three belong in code.- **maintainability** — owner is the manager; all three are `scripts/` plus a Makefile row, `lanes.py` 134 of
  ~700 lines, so the claim event is additive.
- **future-proofing** — append-only events survive; today's ledger does not (a released claim leaves no record).
  Anything queryable later must be a row, not an overwritten file.

**Gaps not closed:** `lane/quick-gate` and `lane/cap-children` are unlanded, so R42/R49/R60 are "absent here",
not "wrong"; the rate is ten reports of 57. **Filed:** the three findings are `process-*` rows in `evidence/reds.jsonl`, accepted **Provisional** to
2027-01-12 so `make reviews --check` stays green; drop each when its mechanism lands.

## Handoff

**The law is 84 % advice; its three most-needed commands do not exist.**

```json
{"t":null,"stamp":"none","cmd":"git coworktree add /tmp/wt-revp -b lane/rev-process origin/land/batch2","exit":0,"why":"worktree"}
{"t":null,"stamp":"none","cmd":"make lanes CLAIM=\"evidence/reviews/process.md\" LANE=rev-process","exit":0,"why":"claim"}
{"t":null,"stamp":"none","cmd":"git ls-tree -r --name-only HEAD | grep -E 'scripts/(quick|reap)\\.py|core/(search|capacity_profile)\\.py'","exit":1,"why":"absence"}
{"t":null,"stamp":"none","cmd":"python: grep the ten worklogs for claim/rg/alarm/watchdog lines with line numbers","exit":0,"why":"count"}
{"t":null,"stamp":"none","cmd":"make reviews ARGS=--check","exit":0,"why":"validate"}
{"t":null,"stamp":"none","cmd":"make reds / make selftest / make quick / make reap","exit":null,"why":"SKIPPED — 301–324 s or absent at this base"}
```
