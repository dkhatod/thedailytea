New here? `make help` prints the card; `make explain ARGS=--map` the whole inventory.

# The harness standard, routed by a question

The law a lane works under is tracked here, so it can be reviewed, diffed and rolled back like any
other file. The copies that used to hold it under `harness-local/agent-workflow/` are **gone, not
pointers** — a second home is a red (`HEAD.md`), because two homes disagree within a month. The
manager edits these pages too, through a lane like everyone else. `make harness-docs` fails if a copy
comes back, or if a page that ships still cites the old path.

**Before you start**

- What changed since my brief was written? → `STANDARD-CHANGELOG.md` (14 Dec is archived in
  `STANDARD-CHANGELOG-2026-12-14.md` and `STANDARD-CHANGELOG-2026-12-14-early.md`)
- Where does the loop stand today? → `harness-local/agent-workflow/HANDOFF-CURRENT.md` in the
  **shared main checkout** (a snapshot; if a command disagrees, the command wins). It is deliberately
  not carried into a lane worktree — a lane that needs the loop's state asks the manager
- What am I held to, and what do I type for my question? → `HEAD.md` for the standard; this page routes the questions, and `make explain ARGS=--map` is every target
- What does a finished report look like? → `HOWTO-report.md`
- How do I write a page that earns its bytes? → `WRITING.md`
- What shape is a lane's work log? → `WORKLOG.md`

**While you build**

- How do I recon before re-deriving anything? → `HOWTO-change.md`
- Which tool answers this, and why is a tool unused? → `HOWTO-tooling.md`, `TOOLBELT.md`
- Which tests are worth keeping, and what is on the deletion queue? → `docs/test-value.md`, `docs/test-taxonomy.md` — `make test-value ARGS=--deletion-queue` · `make test-taxonomy` · `make test-health`
- Where does a new harness file go — layer, role, make verb or not? → `MAP.md`
- What is the lane ritual, and what is an exemplar? → `LANE-RITUAL.md`, `EXEMPLARS.md`
- How long does a lane take, and did a landing stay green? → `LIFECYCLE.md` (`make life`)
- How is a brief shaped, and how is an owner answered? → `TEMPLATE.md`, `ANSWERING.md`
- What are the framework and the capacity limits? → `FRAMEWORK.md`, `CAPACITY.md`
- Where does the reader's wait go, and how far are we from 10x? → `PERF.md` (`make eval`, `make check-perf`)
- What is the agent-facing gate, and why is a rule with no witness refused? → `OBLIGATIONS.md`
- How well is the machine running, what moved, and which rot is next? → `WORKFLOW-EVAL.md` (`uv run python scripts/workflow_eval.py`)

**When something is red**

- Is this red mine or pre-existing? → `HOWTO-tooling.md`
- What does the failure cost, in seconds and megabytes? → `CAPACITY.md`
- How do I land it, and what do I report? → `LANDING.md`, `HOWTO-report.md`

**When you are the manager**

- What does a manager own, and what may it not do? → `MANAGER.md`
- Where is the plan for developer experience, context and studies? → `DEVX-PLAN.md`, `CONTEXT-PLAN.md`, `STUDIES.md`

**One owner each, and a worktree starts with all of it.** Law is tracked here (`HEAD.md`, `HOWTO-*`,
`WORKLOG.md`); the agent loop and commissions are `harness-local/agent-workflow/` (manager-owned, door:
`harness-local/AGENTS.md`, read after `HEAD.md`). A work log lives at `evidence/worklogs/lanes/<lane>.md`
— the one note a commit may carry — and `.worktreeinclude` copies door and protocol into each worktree.

**What stayed behind, on purpose.** The close-out form that owns *what counts as done*
(`STANDARD.md`), the per-lane commissions and the voices stay in `harness-local/agent-workflow/briefs/`;
the recon pages stay in `harness-local/agent-workflow/recon/`. Those are working evidence and
commissions, not law, and they are not versioned. Promoting either one is a decision with an owner,
not a tidy-up for the next lane that notices them — and once promoted, the copy it came from is
deleted, because the promoted set in `scripts/harness_docs.py` has exactly one home each, here.

**The only mechanical length.** A page read whole stays under 8 KB; a longer page opens with a
five-line `**TL;DR:**` before its first section, so a reader who stops there knows where to jump.
There is no byte cap — length that saves a lane an hour is cheap (see `WRITING.md`). `make
harness-docs` checks the read cut, and it never asks a page to be short.
