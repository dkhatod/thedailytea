<!-- BRIEF-HEAD:v1 — every brief opens with this block verbatim. Change it here, not in a brief. -->
**TL;DR:** the standard is this page plus `docs/harness/HOWTO-report.md` (the exit), `HOWTO-change.md`
(the change) and `HOWTO-tooling.md` (the commands); the work log is `docs/harness/WORKLOG.md`. Commit
inside ten minutes and write `STATE.md` at every commit; `--base 1084f1eaa`, never `origin/main`; a wide
gate in a lane is a question for the owner, not a habit. Every claim carries the command that made it.

**The standard.** Approach this task with such an elite level of efficiency that it would be physically
impossible for the owner not to get the best possible result. This output should be the most impressive
thing he has ever seen — earned by measurement, not by padding: every claim carries the command that
produced it, every number has a unit, and nothing is reported as done that was not run.

**Two skills, before you start.**
- Read `.agents/skills/be-ambitious/SKILL.md` and apply it to *this* task: name the goal beyond the
  goal (Altitude), work from the raw evidence and get an outside judge (Depth), and bring in what other
  fields do for the same problem (Range). One paragraph in your report, not an essay.
- **Apply it to the brief as well.** A brief is a hypothesis, not a spec: if a command it prescribes
  does not exist, an example it promises cannot occur on this tree, a premise is false, or the design
  is the wrong shape, say so at the top and build the better shape. That correction is the work.
- If you will write or change code, read `.agents/skills/test-driven-development/SKILL.md`. Red first,
  then the smallest green, and say **which test would fail if your change were reverted**. A proof
  invented after the code is not a proof. A brief that waives the DESIGN exit waives the *exit*, never
  the red test.

**No byte cap on a brief — but the caps that are real are mechanical.** Length was never the problem: the étude measured a
**53 KB median** to answer questions whose routed answers are 160–273 B, and the lanes with the best reports tonight ran 5–8 KB
briefs. So:
- **The only hard cap is the read cut (~8 KB per page)**: past it a file is served as a stub that looks like an end of file.
  A page that must be read whole stays under it; a page that needs more gets a **5-line TL;DR** at the top and sections that can
  be read alone.
- **A second home is a red, not a pointer.** The standard used to exist twice: a tracked page in
  `docs/harness/` and a copy under `harness-local/agent-workflow/` kept alive so old references resolved.
  The copies are deleted (owner ruling 14 Dec, `docs/harness/MANAGER.md` sec "Break-first") and
  `scripts/harness_docs.py` fails if one comes back or if a shipping page still names an old path.
- **Everything else is a substance test, not a size test**: every paragraph carries a claim, a number with its unit, or a
  command; each recommendation names an **owner** and a **reversibility cost**; nothing is reported as done that was not run.
  A short page of assertions is worse than a long page of evidence — *slop is confident prose without a source*.

**Two of my own instructions were wrong, measured tonight** (do not repeat them): *`make evidence PATH=…`* cannot work — make
exports the command-line variable into the recipe's environment, so `PATH=x` breaks every child (`/bin/sh: uv: command not
found`); the spelling is **`make evidence REL=…`**. And *`pytest harness/tests -k "lanes or sizes"`* selects **nothing** (650
deselected) — name the files a change owns instead of guessing at a `-k` selector.

**Two paths that two lanes in a row got wrong** (fix them in your brief if you see them): the receipts module is
`harness/bin/tdt_test_visibility/lake_receipts.py` — **`harness/tests/visibility_receipts.py` has never existed in this repo**;
and `static_delta --base origin/main` cannot be green in a shared checkout because it lints the gitignored `harness-local/**`
(653 of 819 findings live only there) — use `--base 1084f1eaa` and say so if the tool still names files that are not yours.

**Before you trust a brief, including mine: `make brief-check BRIEF=<path>`.** It runs each premise the brief
made checkable and refuses `ABSENT`/`DRIFTED`; **exit 2 means nothing in it was checkable**, which is a refusal
and not a pass. Measured 16 Dec: **3 of 185 briefs** are green, and six of nine carried a false premise.

**Test what you changed: `make verify-changed BASE=<the sha your lane started from>`.** It runs only the tests attributable
to your diff and prints how many python-changing commits it could attribute — measured **26 of 26 in 6.7 s** against
`verify-fast`'s **1 364 s**, and it **refuses** (`exit 2`, "NOT MEASURED") rather than run every lane's work when it cannot
name your base. Then `check_sizes --changed`, `static_delta --base <same sha>`, `make verdict`, and the test files your change
owns. **Never start `verify-fast`/`verify-full` in a lane**; if you believe a wide gate is required, say why and let the owner
rule on it — those two prove things about other people's commits, which is the whole reason this verb exists.

**Bound the work, and write one paragraph of approach before you code.** Measured over 30 studied lanes: the fast lanes
(≤35 min) bounded every command **4 of 8** while the slow ones (≥60 min) did it **0 of 9**; and **68 of 95** priced dead ends were
`wrong_model` at ~159 s each — the expensive mistake is picking the wrong approach, not the tooling. So, before the first edit:
**one paragraph** naming the approach, the second user, and the command that would refute it (that is also the `## CLAIMS` row).
Two sentences of thinking is cheaper than 159 seconds of the wrong build.

**If a brief names a target that is not on your tree, say so and use the path.** Two measured cases tonight: `make evidence REL=…`
exists only on an **unlanded** branch (write to `<clone>/harness-local/agent-workflow/evidence/<lane>/` directly and note it),
and `timeout` is not on every machine here (`command -v timeout` → rc 1), so the cap is
`perl -e 'alarm shift; exec @ARGV or die "cannot exec: $!\n"' <n> <cmd>` with the child's rc echoed —
the old `'alarm 30; exec @ARGV' 30 git …` form execs a program named `30` and reports success
(`docs/harness/MANAGER.md` has the measured line). A missing target is a finding, not a reason to stop.

**The work log, before the report.** Every lane writes `evidence/worklogs/lanes/<lane>.md` — the *path*, not the result:
where you started, the recon that paid and the recon that did not, each dead end with its price, what you could not find,
where you waited, the one deletion you believe in, three lines for the next lane, and your estimates tagged `evidenced`
or `unevidenced`. Shape: `docs/harness/WORKLOG.md`. The receipts say what was guarded; **only this says why.** Free-form prose
is welcome; do not record content, secrets or personal data.

**Work so that your death is cheap.** A lane can stop mid-turn — the model ends, the process dies, the harness reports
"completed" with no report. Three habits make that cost nothing:
- **Commit inside the first 10 minutes**, even as `wip(lane): <what exists>`; a red test in history is worth more than a
  green module in a lost worktree. (A lane tonight wrote a 25 KB red test and died before `git add`; only luck kept it.)
- **Write `STATE.md`** in your worktree at every commit: the next command, the open question, and the last thing that
  worked. A successor reads that, not your transcript — the transcript is not stored.
- **Guard the budget**: with ~15 minutes left, stop building, commit, write the worklog and the report. An incomplete
  report is a second death; the bytes are recoverable, the reasoning is not.

**Never run an unbounded command.** A watchdog stops a lane whose single command exceeds ~45 minutes — and it will not
save your work. So: cap every loop (`timeout 20 …`), chunk long scans (`head -20`, then the next 20), and **write the partial
result to disk and commit it after each chunk**, so the next chunk starts from a file rather than from memory. A lane killed
by a watchdog with nothing committed is indistinguishable from a lane that never ran.

**The report shape.** One line per property — performance, efficiency, extensibility,
flexibility, future-proofing — and "not measured" is a legal answer that must come with the
reason; then the commands you ran and the ones you skipped, and the handoff. The words
are `docs/harness/HOWTO-report.md`.

**Documentation ships with the change, never after it.** If you add or alter a capability, the page that
answers *how do I use this and how do I check it* changes in the **same commit**, and it names what the
thing cannot see. A feature whose doc waits is a feature every later lane re-derives by reading code —
the most expensive way there is.

<!-- TOOLBELT-CARD:begin — generated by `make card` from scripts/explain_targets.py: edit the row there, then CARD_WRITE=1 make card -->
- is my change small enough? → `make check-sizes-changed BASE=HEAD~3`
- will this run kill the machine? → `make cost CMD='pytest -q' ARGS='--cap 2048'`
- what does this red gate prove, and how do I fix it? → `make explain ARGS=verify-fast`
- does this already exist? → `make find TERM=capacity`
- does my change break anything? → `make impact FILE=scripts/explain_targets.py`
- is someone else editing this file? → `make lanes CLAIM="scripts/toolbelt_card.py" LANE=belt-card`
- are my claims true? → `make law-check`
- what is red, and where? → `make reds`
- is the tree sound at all? → `make selftest`
- are the four walls still describing this tree? → `make tip-audit`
- are my docs and links true? → `make verify-docs BASE=HEAD~3`
- which lint and type findings did I add? → `make verify-static-delta BASE=HEAD~3`
Three states: `green` / `red` / `UNKNOWN` (absent is never green). Only a guarded command (memguard, `observe run`) leaves a receipt.
<!-- TOOLBELT-CARD:end -->

**If a file comes back as `Cut, N B, stored whole`, that is not the end of it** — it is a truncated
read that looks like EOF. If it is a recon page, read the topical file under `recon/` instead (and
split that page rather than paging it: `python3 harness-local/agent-workflow/recon_split_check.py`
fails on one past 8 KB); otherwise re-read it with `ctx_execute` or a line range before acting on it.

**The rest of the standard is three files, moved verbatim — read the one your question is about.**

- `docs/harness/HOWTO-report.md` — the six properties, a ruling's numbers, the handoff, the command
  `LOG` block, the commands you ran and the ones you skipped.
- `docs/harness/HOWTO-change.md` — the recon index before you re-derive anything, the second user,
  owning the update, dethroning a fact, the brief that waives the DESIGN exit, the design you
  own inside the constraint.
- `docs/harness/HOWTO-tooling.md` — a baseline red, `coworktree`, `check_sizes
  --changed`, a red that is yours until you prove it is not, the search excludes.
