# The toolbelt — fewer choices, same capability, one vocabulary

**TL;DR:** one belt of four verbs, one vocabulary of three states and one refusal, fewer choices for the same capability.
A lane sees L0 plus its brief; progressive disclosure is the design, not a courtesy.
**The door is `make help`:** the four agent verbs, then `make explain ARGS=--map` for the whole inventory and `README.md` for the question router.
Unused is a symptom, not a diagnosis: the four-cause triage (invisible, not worth it, blocked, wrong shape) decides the fix.
A zero is a question, never a verdict: retire a target only on B or D with three lanes of evidence.

**The question.** Not *"do we have too many tools"* (capability is cheap) but **"does a lane have to know the inventory to
get an answer?"** If yes, every tool we add taxes every lane, and the separation we built to reduce risk becomes the load.

## The measured load — a snapshot (14 December 2026, base `1084f1eaa`)

**A snapshot, not a current count.** Every number below is the `harness-audit` lane's census at its base
`1084f1eaa` (14 Dec, `evidence/worklogs/lanes/harness-audit.md`); this page is not re-derived. Run
`make explain ARGS=--map` for today's inventory: that command prints the gate table, and its
`# NN gates catalogued; …` census line read **111 make targets · 35 with an entry · 3 alias · 73
declared non-gate · 0 unclassified** at `c0ca5ef29`.

| surface | size | evidence |
|---|---|---|
make targets | **59** | `make explain`: 59 targets · 23 with an entry · 1 alias · 35 declared non-gate |
distinct tools actually used | **~20** | receipts, 85 runs: pytest 37 · pytest_counts 12 · static_delta 6 · harness 3 · docs-drift 3 · verify-static 3 · 14 other bands |
targets never used in 85 guarded runs | ~39 | the same receipts, grouped |
refusal words a lane must know | **≥9** | `STALE` `NO RUN` `UNKNOWN` `NOT MEASURED` `BROKEN` `UNTRACKED` `accepted` `bypass` `incomplete` |
documents a lane might read | 55 root + 50 briefs + 12 recon + 231 ADRs | `CONTEXT-PLAN.md` §1 |
duplicated measurements found by lanes | **6 pairs** | tonight's reports (air ×2, foot slack ×2, `gitutil`/`tree_source`, claims/receipts, title/lines, `designed_air`/`slack.over_limit`) |
false brief premises | **12** across 4 lanes | ci 2 · suite 3 · scorecard 5 · lane-identity 2 |

**Reading:** capability is not the problem — **39 of the snapshot's 59 targets never ran**, and nine refusal words for what is really three
states. The bloat is in the *interface*, and it is the kind that costs a lane a wrong first move rather than a wrong answer.

## 1. One belt: four verbs, and everything else is internal

**`tdt` does not exist yet — so no doc may cite it** (measured 2026-12-15: `command -v tdt` prints nothing, there is no
`[project.scripts]` entry, and no Makefile target of that name). Everything below this line in section 1 is a design, not a
shelf. What a lane holds today is `make help` for the four agent verbs, `make explain ARGS=--map` for the full
inventory and `README.md` for the question router; `git grep -n 'tdt ask'` finds this page and nothing runnable.

```
tdt ask   <question>        → the routed answer: file + command (replaces find/explain's "which one" half)
tdt check <scope>           → green/red/unknown for a scope (replaces verdict, static_delta, verify-*, report --check, reds)
tdt run   <what> [--cap]    → run something through the guard (replaces the raw pytest habit + memguard's interface)
tdt claim <path…>           → ownership (already the one universal command; keep the name)
```

`make` keeps working — the verbs are **one front door**, not a rewrite. `tdt` is a thin dispatch (~60 lines) over the
targets that already exist; its `help` prints the three states, the one refusal, and the four verbs, in under 15 lines.
**The test of the belt:** a fresh agent, given only `tdt help`, answers five real questions from tonight in ≤ 2 commands
each. If it reaches for a fifth verb, the belt is wrong — not the agent.

## 2. One vocabulary: three states, one refusal

``` 
OK                    — checked, and it passed, at a named sha
BROKEN(reason)        — checked, and it failed; the reason is a pointer to the row that failed
UNKNOWN(reason)       — could not be checked; here is exactly what would make it checkable
```

Everything else is a **reason code inside `UNKNOWN`**, not a new word:
`STALE` → `UNKNOWN(stale: key …)`, `NO RUN` → `UNKNOWN(no run: checked N runs)`, `NOT MEASURED` → `UNKNOWN(not measured: …)`,
`BROKEN` → `BROKEN(holds no test)`; `UNTRACKED`, `accepted`, `bypass`, `incomplete` become **ledger states**, not output
states. **Why this matters more than it looks:** a lane that must learn nine words to read a table spends its first command
deciding what a word means. Three states and a reason string is one concept with unbounded precision — the same trade as
`{kind, code, params}` over prose reasons, which the repo already made for the gate.

## 3. Progressive disclosure: a lane sees L0 + its brief, nothing else

| layer | contents | who reads it |
|---|---|---|
**L0** | 4 verbs · 3 states · 1 refusal rule | every lane, every session (≤ 1.5 KB) |
**L1** | its brief, one recon topic, the work-log shape | the lane, per task |
**L2** | modules, gates, studies, ADRs, the ledger | whoever maintains that seam |

**Rule:** if answering an L1 question requires reading an L2 document, the brief is incomplete — that is a *brief defect*, and
it is countable (the 12 false premises tonight are L1 defects, each with a location).

## 4. Unused is a symptom, not a diagnosis — the four-cause triage

**Corrected by the owner, 14 Dec:** a tool nobody used may be a bad tool, an invisible tool, a badly documented tool, or a
tool whose moment never came — and those four have four different fixes. Counting runs and retiring is the cheapest possible
error, because it deletes the instrument and leaves the cause.

| cause | the signature in our data | the probe that confirms it | the fix |
|---|---|---|---|
**A. invisible** | the brief never names it; the lane's log shows the neighbouring habit (`grep`) | work log §5, interview `knew_about_tool: false` | the *brief* names the verb, and L0 prints it for the task class — a docs fix, not a tool fix |
**B. not worth it** | the lane knew it and chose the slower path deliberately | `why_not_used: not_needed` + its reasoning | narrow the tool's claim (it is a specialist, not a default) |
**C. blocked** | an error, a limit, a refusal the lane worked around | `why_not_used: blocked` + the error text | a seam fix (tonight: claim rejected a directory, 2 of 4 lanes) |
**D. wrong shape** | used once, then abandoned mid-task | `why_not_used: wrong_shape` + the command that followed | redesign, not a docs tweak |

**Applied to tonight, honestly:** `make cost` (0 of 4) is **A** — no brief mentions it, and the CPU pain it answers was felt
twice. `make find` (1 of 4, one lane wrote *"I grepped"*) is **A with a B flavour** — lanes know a search habit, not a verb.
The claim limits are **C**. `make verdict` used exactly where a red existed (2 of 4) is **B — correct behaviour**, not a gap.
**So: one docs fix, one brief fix, one seam fix, and one tool we should stop worrying about.** Nothing is retired on a count.

**The retirement rule, restated:** a target may only be retired when the triage has classified it **B or D** with ≥ 3 lanes of
evidence, or when a superseding verb exists and has been used by ≥ 2 lanes. **A zero is a question, never a verdict.**

**Applied 18 Dec (lane `recon-verbs-debloat-1`, amended by `recon-verbs-debloat-1-pass2`):** `make find` is
deleted — the question it answered is `make search` plus the concept ledger. The evidence: 219 of the 229 tracked
lane logs name `make find`, 218 carry a §10 row and 214 of those read `not_used`/`not_known`/`not_needed`
(110/73/31) plus 4 `wrong_shape`; the scorecard measured `find` in 2 of 92 guarded runs (2 %). `make lake` is
deleted as a duplicate alias of `make adoption`, which the selftest's `adoption` row runs in every `make
selftest` (15 floor lane logs name `make selftest`) and `followups-1.md` names. `make owns` and `make measure`
were deleted on 18 Dec and **restored** the same day by the pass-2 lane: the rule was not met (1 of 229 lane logs
each, `not_used`; 0 guarded receipts; `make search` 1/229 as `not_needed`, `make concepts` 8/229 (2 LOG rows),
and neither answers either question). `make help` now names `make search` for recon; the per-verb §10 rows went
with them (a log lists the tools it considered, or `none needed: <why>`). Receipts:
`evidence/worklogs/lanes/recon-verbs-debloat-1.md`.

## 4b. Make the belt self-announcing, because "agents aren't proactive" is a design fact

Night's finding: nobody runs a command they have not been told exists, and `docs/harness/README.md`'s question router is
*passive* (a list a lane may read after it has already chosen its first move). Three cheap changes make the belt announce itself:

1. **The claim kit prints the verbs** (needs `tdt`; not built), not just the path ownership: `Claimed 2 paths. For this lane class, start with: tdt ask
   "<your question>" · tdt check <scope>`. It is the one command every lane runs (4 of 4 tonight), so it is the only place
   guaranteed to be seen.
2. **`briefs-lint` requires every brief to name at least one verb** (or say in one line why the lane needs none). A brief
   that names none is the mechanism by which cause **A** is created.
3. **The work log records the choice**, not just the outcome: `tools: make search (no) · make cost (no) · why: did not know it
   existed` — an enum (`not_known` | `not_needed` | `blocked` | `wrong_shape`), so the triage is a query and the interview is
   its summary.

## 5. Separation is only good when the seam is one owner

The six duplicated measurements are not a discipline failure; they are the cost of splitting a fact across lanes without a
single owner. The rule already exists (*one owner per fact*); what is missing is a **check**: a `facts.jsonl` line per
published number, with its owner and source, so two instruments cannot publish the same fact under two names. That is
`CONTEXT-PLAN.md` §3 applied as a guard rather than a convention.

## 6. What "excessive building" would look like, and how we would know

It would look like exactly what we did tonight, if the instruments had readers nobody used. The test is not how much we
built but **how many of the new instruments a lane reached for without being told** — receipts count that
(`make scorecard`'s adoption row), and the answer today is honest and unflattering: `cover 0`, `judge 0`, `verify-commit 0`,
`find 2 of 85`.

**The next instrument we build should be the smallest one that turns one of those zeros into a used tool** — and the toolbelt
is the reason it would be used: one name, one place, four verbs.
