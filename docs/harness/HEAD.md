<!-- BRIEF-HEAD:v1 — every brief opens with this block verbatim. Change it here, not in a brief. -->
**TL;DR:** the standard is this page plus `docs/harness/HOWTO-report.md` (the exit), `HOWTO-change.md`
(the change) and `HOWTO-tooling.md` (the commands); the work log is `docs/harness/WORKLOG.md`. Commit
inside ten minutes and write `STATE.md` at every commit; BASE = the sha your lane started from
(`git merge-base HEAD @{upstream}` prints it), never `origin/main`; a wide gate in a lane is a
question for the owner, not a habit. Every claim carries the command that made it.

**The standard.** Every claim carries the command that produced it, every number has a unit, and nothing
is reported as done that was not run.

**Two skills, before you start.** Read `.agents/skills/be-ambitious/SKILL.md` and apply it to *this*
task (Altitude, Depth, Range — one paragraph in your report) and to the brief: a brief is a hypothesis,
not a spec — if a command it prescribes does not exist, a premise is false, or the design is wrong, say
so at the top and build the better shape. If you will write code, read
`.agents/skills/test-driven-development/SKILL.md`: red first, smallest green, and say **which test would
fail if your change were reverted**; a brief that waives the DESIGN exit waives the *exit*, never the
red test.

**No byte cap on a brief — but the caps that are real are mechanical.** The best reports ran 5–8 KB briefs. So:
- **The only hard cap is the read cut (~8 KB per page)**: past it a file is served as a stub that looks like an end of file;
  stay under it, or open with a **5-line TL;DR** and sections that stand alone.
- **A second home is a red, not a pointer.** The standard lives once in `docs/harness/`; `scripts/harness_docs.py`
  fails if a copy comes back or a shipping page names an old path.
- **Everything else is a substance test, not a size test**: every paragraph carries a claim, a number with its unit, or a
  command; each recommendation names an **owner** and a **reversibility cost**; *slop is confident prose without a source*.

**Before you trust a brief, including mine: `make brief-check BRIEF=<path>`.** It runs each premise the brief
made checkable and refuses `ABSENT`/`DRIFTED`; **exit 2 means nothing in it was checkable**, which is a refusal
and not a pass. `make evidence` takes `REL=…`, never `PATH=…` (make exports it and breaks every child); name test
files, never a `-k` selector.

**Test what you changed: `make verify-changed BASE=<sha>`** where BASE = the sha your lane started from
(`git merge-base HEAD @{upstream}` prints it). It runs only the tests attributable to your diff, and it **refuses**
(`exit 2`, "NOT MEASURED") rather than run every lane's work when it cannot name your base. Then `check_sizes --changed`,
`static_delta --base <same sha>`, `make verdict`, and the test files your change owns. **Never start
`verify-fast`/`verify-full` in a lane**; if you believe a wide gate is required, say why and let the owner rule on it —
those two prove things about other people's commits.

**Bound the work, and write one paragraph of approach before you code.** Before the first edit: **one paragraph** naming
the approach, the second user, and the command that would refute it (that is also the `## CLAIMS` row). Two sentences of
thinking is cheaper than building the wrong thing.

**The work log, before the report.** Every lane writes `evidence/worklogs/lanes/<lane>.md` — the *path*, not the result;
fields and shape: `docs/harness/WORKLOG.md`. The receipts say what was guarded; **only this says why.** Never record
content or secrets.

**Work so that your death is cheap.** A lane can stop mid-turn, and the harness reports "completed" with no report.
Three habits make that cost nothing:
- **Commit inside the first 10 minutes**, even as `wip(lane): <what exists>`; a red test in history is worth more than a
  green module in a lost worktree.
- **Write `STATE.md`** in your worktree at every commit: the next command, the open question, the last thing that
  worked. A successor reads that, not your transcript.
- **Guard the budget**: with ~15 minutes left, stop building, commit, write the worklog and the report; an incomplete
  report is a second death.

**Never run an unbounded command.** A watchdog stops a lane whose single command exceeds ~45 minutes and will not
save your work. Cap every loop with `perl -e 'alarm shift; exec @ARGV or die "cannot exec: $!\n"' <n> <cmd>`
(`timeout` is not on every machine here — `command -v timeout` → rc 1), chunk long scans (`head -20`), and **write the
partial result to disk and commit it after each chunk**. A lane killed with nothing committed is indistinguishable from a
lane that never ran.

**The report shape.** One line per property — performance, efficiency, extensibility, flexibility,
future-proofing — and "not measured" is legal with its reason; then commands run and skipped, and the
handoff. The words are `docs/harness/HOWTO-report.md`.

**Documentation ships with the change, never after it.** If you add or alter a capability, the page that
answers *how do I use this and how do I check it* changes in the **same commit**, and names what the thing
cannot see — a feature whose doc waits is re-derived by reading code, the most expensive way there is.

<!-- TOOLBELT-CARD:begin — generated by `make card` from scripts/explain_targets.py: edit the row there, then CARD_WRITE=1 make card -->
- is my change small enough? → `make check-sizes-changed BASE=<sha>` — about a second
- will this run kill the machine? → `make cost CMD='pytest -q' ARGS='--cap 2048'`
- what does this red gate prove, and how do I fix it? → `make explain ARGS=verify-fast`
- does this already exist? → `make find TERM=capacity`
- does my change break anything? → `make impact FILE=scripts/explain_targets.py`
- is someone else editing this file? → `make lanes CLAIM="scripts/toolbelt_card.py" LANE=belt-card`
- are my claims true? → `make law-check` — about two seconds: one git read per branch a rule declares, and one line per rule
- what is red, and where? → `make reds` — ~10-30 min (both suites); read: `make view ARGS=failures` (~2 s)
- is the tree sound at all? → `make selftest` — about 90 s: runs every registered instrument, valid and invalid
- are the four walls still describing this tree? → `make tip-audit` — 0.2 s: it reads the catalogues and runs no proof, which is the whole point
- what is my base (`git merge-base HEAD @{upstream}` prints BASE = the sha your lane started from), and what do I type before I land? → `make verify-changed BASE=<sha>`, `make quick BASE=<sha>`, `make verdict` — seconds scoped — measured 16 Dec at `7d95332c6` on `scripts/impact.py`: 4 of 817 test files, 47 passed, 28.5 s; the fallback is the whole suite, 639.5 s measured earlier
- are my docs and links true, and which lint and type findings did I add? → `make verify-docs BASE=<sha>`, `make verify-static-delta BASE=<sha>` — tens of seconds
Three states: `green` / `red` / `UNKNOWN` (absent is never green). Only a guarded command (memguard, `observe run`) leaves a receipt.
<!-- TOOLBELT-CARD:end -->

**If a file comes back as `Cut, N B, stored whole`, that is not the end of it** — a truncated read.
Read a recon page's topical file under `recon/` instead (`python3 harness-local/agent-workflow/recon_split_check.py`
fails past 8 KB); otherwise re-read with `ctx_execute` or a line range before acting.

**The rest of the standard is three files, moved verbatim — read the one your question is about.**

- `docs/harness/HOWTO-report.md` — the six properties, a ruling's numbers, the handoff, the `LOG`
  block, commands run and skipped.
- `docs/harness/HOWTO-change.md` — recon before re-deriving, the second user, owning the update,
  dethroning a fact, the design you own inside the constraint.
- `docs/harness/HOWTO-tooling.md` — a baseline red, `coworktree`, `check_sizes --changed`, a red that
  is yours until you prove it is not, the search excludes.
