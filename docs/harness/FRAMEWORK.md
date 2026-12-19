# The dev-x framework — five seams, one log, and how to tie the next thing in

**TL;DR:** an extensible frame for dev-x work: five seams, one event log, one metric registry.
A number may not exist without a registry stanza, and an instrument meets four clauses before it is published.
Tying in the next project is six steps and about an hour of thinking, not a build.
The framework refuses more than it accepts (section 7); recursive self-improvement is three edges and one guard.

**What this is.** Not a dashboard and not a test suite: an **extensible frame** for any dev-x work we take on — a new
instrument, a new gate, a new art reader, a new queue — so that each one costs a *connection*, not a build, and every one
of them feeds the same data that tells us whether it helped.

The frame exists because of a pattern we lived twice tonight: `engine_ab` produced a changes record, the ruling row read it,
the ruling exposed a 651.8 s cost, the cost justified two readers, the readers read the records the composer already wrote.
**Each artefact was the next one's floor.** The frame is that pattern made explicit, so the third time is cheap.

## 1. The five seams (nothing else is allowed to be the integration point)

| seam | what it owns | where it lives | extension cost |
|---|---|---|---|
**E — the event log** | *what happened*, typed, append-only | `<runs>/events.jsonl` (+ receipts as its `run.finished` rows) | one new event type, one line |
**M — the metric registry** | *what a number means*: name, owner, formula, unit, failure mode, rung, readers | `metrics.toml` (data, never code) | one stanza |
**I — the instrument contract** | *when a number may be published*: 4 clauses below | `make scorecard` gate | a blind review |
**L — the lane lifecycle** | *how work moves*: claim → first commit → green → landed → later red | events, derived | free (it is a query) |
**Q — the qualitative channel** | *why the lane took that path* | `evidence/worklogs/lanes/*.md` + `interviews.jsonl` | one file per lane |

**The one rule that makes it a framework rather than five features:** every seam is **append-only and derived-from**.
Nothing writes to two places, and every published number is a *query* over the log or a *link* to the artefact that owns
it. `make report` taught us the failure mode of the alternative: two pages computing the same thing and disagreeing
(`28 of 46` vs `57 targets`).

## 2. The event log, v1 — the backbone

One file, one line per event, no rewriting (corrections are new events):

```json
{"v":1,"ts":"2026-12-14T18:02:11Z","type":"lane.claimed","lane":"scorecard","paths":["harness/scorecard"],"cwd":"/tmp/wt-score","sha":"1084f1eaa"}
{"v":1,"ts":"...","type":"run.finished","lane":"scorecard","cmd":"pytest harness/tests/test_scorecard.py","exit":0,
 "seconds":41.2,"cpu_s":38.7,"peak_mb":604,"cap_mb":4000,"sha":"1084f1eaa","dirty":false,"njobs":1}
{"v":1,"ts":"...","type":"gate.blocked","lane":"x","gate":"verdict","reason":{"kind":"stale_run","code":"SUITE_STALE","params":{"path":"tests/api/test_editions.py","run":"2026-12-13T…"}},"sha":"…"}
{"v":1,"ts":"...","type":"landing.merged","lane":"scorecard","commit":"abc1234","pushed":true,"rings":3}
{"v":1,"ts":"...","type":"lane.closed","lane":"scorecard","outcome":"landed","worklog":"evidence/worklogs/lanes/scorecard.md","estimates":{"evidenced":2,"unevidenced":1}}
```

Fields are **additive**; `v` bumps only on a breaking change and old rows stay readable (the receipts lane learned this the
hard way: a loader that crashes on old rows is a regression, not a migration). Retention: rotate by month
(`events-2026-12.jsonl`), never delete; aggregates are recomputable, so a rotation cannot change a published number.

**Why this is the future-proofing move.** Without it, every new question needs new instrumentation (the receipts file
already proves it: it was built for one question and answered five). With it, a new question is a `jq`/pandas pass over
history — lead time, change-failure rate, "which gate blocks most", "what did a lane cost before it was abandoned".
**One log, many readers** is the whole trick.

## 3. The metric registry — a number may not exist without a stanza

```toml
[[metric]]
name     = "lead_time_p50"
owner    = "events.jsonl (lane.claimed → landing.merged)"
formula  = "p50(landing.ts - claim.ts) per lane with both events"
unit     = "minutes"
fails    = "no stamp on either end → NOT MEASURED (0 of N lanes stamp their end)"
rung     = "none — it is an outcome, not a parameter"
readers  = ["make scorecard", "kaizen lane"]
kill_if  = "correlates with nothing for 3 months, or is computed from fewer than 10 lanes"
```

Rules: **`fails` is mandatory** (what it prints when it cannot see), **`readers` is mandatory** (an instrument with one
reader is a script — the second reader is proof it is a seam, not an ornament), and **`kill_if` is mandatory** (a metric
nobody would delete is a metric nobody thought about). `make scorecard --check` reds when a published metric has no stanza,
so the registry cannot quietly drift from the page.

## 4. The instrument contract — four clauses before anything is published

1. **Bound**: every cell names the artefact and the command that produced it (`NOT MEASURED (<reason>)` is legal, an
   unlabelled estimate is not).
2. **Second reader**: named *before* the instrument lands (the queue, the report, a lane's first command).
3. **Reviewed blind**: 20 minutes, by an agent that did not build it. Tonight this found seven unguarded CI checks; a
   creator's summary never would have.
4. **Discloses its blindness**: one sentence a stranger can act on — *"it costs a read, so it can only tell you about a
   paper that already exists"* (`make cover`'s own limits, in six lines).

Plus the performance clause: a page a lane will not run is not an instrument. **Scorecard < 5 s, `make find` < 0.5 s,
`make cover` ≈ 1.3 s** — measured, best of 3, printed on the page.

## 5. Recursive self-improvement — three edges and one guard

```
        ┌──────────────────────── E (events) + M (registry) + Q (work logs) ───────────────────────┐
        ▼                                                                                            │
 make scorecard  ──▶ signal (EWMA moved, adoption fell)  ──▶ one lane fixes it  ──▶ étude before/after
        ▲                                                                                            │
        │                              kaizen lane, monthly                                          │
        └──────── briefs + HEAD amended (each amendment names its log line) ◀───────────────────────┘
```

- **Edge 1 (mechanical):** a change-detector over the event series produces *signals*, so nobody has to notice.
- **Edge 2 (qualitative):** work logs → brief amendments, each naming the line that motivated it and the minutes it should
  save; reverted if the next month's dead ends do not fall.
- **Edge 3 (structural):** a repeated obstacle becomes a *missing seam*, upgraded into the framework — not a fourth
  workaround. (Tonight: `make find` existed because lanes re-derived counts; the interview exists because reports do not say
  what a lane reached for.)
- **The guard (recursion has to stop somewhere).** *Who reviews the reviewer?* Three limits: (a) every instrument gets a
  blind review; (b) every amendment carries its own falsifier and its own expiry; (c) a metric that changes **without** a
  matching event change is presumed wrong — the page is regenerated, never hand-edited.

**What "obstacles and inconveniences become a thing of the past" honestly means:** not that nothing goes wrong — that each
class of obstacle is met *once*, turns into a seam, and never costs a lane the same minutes twice. The measure is the work
log's §5 ("what I could not find") shrinking month over month, with the amendments kept only where it does.

## 6. Tying in the next dev-x project — six steps, ~one hour of thinking

1. **Name the decision**, not the tool (the exemplar's move #1). If it cannot change a decision, do not build it.
2. **Pick the seam**: does it emit events (E), publish a number (M+I), change the lane lifecycle (L), or explain a lane (Q)?
   More than one seam in v1 means the scope is too big.
3. **Write the stanza before the code**: name, owner, formula, unit, **fails**, **readers**, **kill_if**. If `fails` is
   hard to write, the instrument cannot refuse — fix that first.
4. **Name the second reader** and the command they will run.
5. **Write the étude**: the same small real task, old path vs new, timed, published, deleted. That is the before/after a
   reviewer will believe.
6. **Blind review it**, then land it with the number in the PR body.

## 7. What the framework refuses

- A dashboard that cannot print `NOT MEASURED`.
- A metric without a kill criterion, or an instrument without a second reader.
- A second rendering stack for the same numbers (link, do not restate).
- A daemon where a kernel lock will do (`flock` releases on SIGKILL; a stale daemon bricks every lane).
- A number promoted from prose to a page without a command behind it.

## 8. RSI, stated operationally

Recursive self-improvement here does not mean a model rewriting itself; it means **each failure class becomes a seam, and
each seam produces the data that finds the next class**, with the loop measured. The template, from tonight:

| step | example |
|---|---|
**1. one accident** | a lane "completed" mid-sentence with an untracked 25 KB test |
**2. name the class** | *a status that reads green while the work is unmeasured* (the same class as five deleted numbers) |
**3. the seam** | `lane.closed` requires `{commits ≥ 1, report, worklog}`; anything less is `outcome: incomplete` |
**4. the mechanism** | commit within 10 min (wip allowed) · `STATE.md` at every commit · budget guard at 15 min left · heartbeat at 0 commits / 25 min |
**5. the measurement** | scorecard row `lane completions: shaped N · incomplete M (0 commits, no report)`; target `incomplete = 0` |
**6. the guard** | an `incomplete` lane is never counted as work landed, and its recovery is a CONTINUE with the same tip |

**The rule that keeps the recursion honest:** a seam is only real when a *future accident of the same class* costs nothing.
If the next lane of this type still loses its bytes, the seam was a comment.

## 9. Maintainability — a sixth property, with a forecast instead of a feeling

Size budgets answered "is this file too big *now*". They never answered **"when will it be, and who pays"**. Maintainability is
the property that decides whether tonight's work is still cheap in six weeks, so it becomes measurable:

| signal | source | the decision it changes |
|---|---|---|
**budget headroom** | `check_sizes` (already warns at 90 %) | a file at 99 % may not take another feature — split or stop |
**churn** | `git log --since=90.days -- <path>` count | a file that changes 12×/quarter and is at 99 % is a **forecast**: *hits budget in ~N weeks* |
**fan-in** | import graph (the impact gate builds it) | high fan-in + high churn = the file everyone breaks; it earns tests before features |
**owners** | who last touched it ≥3 times in 90 days | a module with no owner is an orphan: rename, adopt, or delete at the next audit |
**test contact** | which test files executed its blobs (lake) | a high-churn file with no coverage is where tomorrow's red is born |
**duplication** | shingle overlap (planned `make docs-dupes`) | two copies of a rule drift; one owner per fact |

**`make upkeep`** prints the ranking: `risk = churn × (lines / budget) × (1 + fan-in) × (1 if untested)`, the top ten with a
forecast line (`scripts/lanes.py: 773/700, 9 commits/90d, fan-in 14, no owner → split now`), and an **orphan list** (no owner, no
test, no reader). It runs in `selftest`'s manifest because it *is* an instrument, and its cost is a git log pass (< 2 s).

**The report gains a sixth property**: *maintainability* — one line for the files you touched: headroom before/after, churn, and
whether you left an owner. "Not measured" is legal only with the reason.

## 10. Autonomy — front-loaded alignment, not silence

**Corrected by the owner (14 Dec): asking is not a cost, an avoidable stall is.** Work should be **front heavy**: early questions
are how a lane and the owner come to share a vision, and a lane that guesses at intent to look autonomous is worse than one that
asks three good questions before its first commit. Autonomy is *what happens afterwards*, when the context is already shared.

| metric | source | target |
|---|---|---|
**front-load ratio** | owner interactions in the first 15 % of a lane's wall clock ÷ all of them | **high is good** — ≥ 60 % |
**alignment questions before the first commit** | the lane's log | encouraged; **no upper bound** |
**mid-flight unblocks** | steers after the first commit that are not intent changes | ≤ 1 per lane |
**late intent changes** | a ruling that invalidates work already done | **0** — a late change is a *briefing* defect |
**stalls while the owner is inactive** | minutes where the lane waited with no owner present | **0** |
**deferred decisions** | `ANSWERING.md` shape 4 rows with expiries | all expired ones re-read |

**When the owner is inactive, the lane does not stop.** In order: (1) **read the record** — `recon/`, `EXEMPLARS.md`, the ADRs,
`STANDARD-CHANGELOG`; (2) apply **the exemplar test**: *what would the six moves in `EXEMPLARS.md` do here?* Aim at the decision,
name the second user, measure the cost of asking, read the owner's records, refuse over answer, put the number in the commit and the
page; (3) take **the most reversible in-scope option** and **say that you took it** (`AGENTS.md`'s provisional path); (4) write a
`DEFERRED (<question>, <falsifier>, <expiry>)` row so the choice is reviewable, not invisible. Never idle, never invent intent.

**And asking well is a skill with a shape:** one question, the fork, your recommendation, the evidence you already have, and what
you would do if unanswered. That is `ANSWERING.md`'s mirror: the lane asks the way it wants to be answered.

## 10b. Memory — durable decisions go to OptMem, not to a work log

A work log explains a lane; **OptMem holds the durable decisions** so the next session starts aligned: one line per decision, ≤ 280
bytes, no secrets, no logs. Recorded tonight: the CPU-first capacity rung, the reds ledger with expiry semantics, no-copy worktrees,
the exit-code trap, the test-smart default, the landing cadence, and the front-heavy alignment rule. A decision that lives only in a
work log is re-litigated by the next session; a decision in OptMem is inherited.

## 11. The adapter — the harness on a project that is not this one

The seam that lets a **second project** run the harness is three pieces of data, not code; the
primitives live in `harness/core/`, the config lives in the project.

- **`harness/harness.toml`** — the project's own tables: `[paths] corpus`, `[domain_paths]`,
  `[seam_warn]`, `[seam_checks]` (per seam, an argv that runs without a shell), `[capacity]` rungs,
  `[doc_triggers]`.
- **`harness/selftest.toml`** — the instrument registry: one `[[instrument]]` row per gate, one
  `[[registered]]` row per copied-but-ungated entry point (anything `harness/*/*.py` with an entry
  marker that the project does not gate).
- **`harness/bin/env.py::configure(root)`** — the one place a root and its config are loaded. No
  `harness.toml` is a real default (`_FALLBACK_CFG`: corpus `harness/corpus`, seam gate off), and
  `check --fail-on-seam` then **fails closed at exit 2** — the adapter is what turns the gate on.

**The copy boundary** is literally `harness/core/` + `harness/bin/` top level. **Not** copied:
`harness/bin/tdt_test_visibility/` — 71 files, 16 188 Python lines of the tea's test-visibility
product, which assumes `frontend/`, `backend/app/`, vitest/pytest and `.cache/tdt-visibility` — and
`harness/corpus/` (the tea's scenarios, though `[paths] corpus` already points elsewhere).

**What runs on the toy** (`harness/tests/fixtures/p8-toy/`, 7 files: the toy plus its two config
files). Proved in-tree by `harness/tests/test_p8_toy.py`, with zero edits to harness code:
`core/proc.py::run` and its `TIMEOUT` sentinel; `core/ids.py::parse`; `env.configure`'s fallback;
`check --fail-on-seam` — exit 2 without the adapter, exit 0 when the toy's `[seam_warn]` +
`[domain_paths]` + `[seam_checks]` name its own seam; `core/selftest.py` all green (`1 instrument ·
1 answer · 1 refuse · 1 invoked`, data alone). Measured by the P8 lane's probe and not pinned here:
`core/capacity.py report`'s honest refusal (needs ≥5 rows/class) and `scripts/memguard.sh`'s class
guard.

**One owner for the home primitives:** `HOME_ENV`, `run_root` and the shared-checkout resolution
live in `harness/core/home.py`; `harness/bin/tdt_test_visibility/home.py` re-exports them so the
tea's callers keep that import path. No `harness/core/` module imports `harness/bin/`.

**The product-fact count — definition, number, rule.** The regex is the P8 brief's, over the raw
text of every file under the two roots, counted as **occurrences** not lines, docstrings included,
`__pycache__` excluded:

    grep -rEoh 'backend|frontend|scripts/|evidence/|thedailytea|Tea' harness/core harness/bin | wc -l

Measured 16 Dec 2026 on `5cb7626ec`: **147** = `harness/core` **48** · `harness/bin` top level **2**
· `harness/bin/tdt_test_visibility` **97**. Re-measured after the home move: **146** = `harness/core`
**48** · `harness/bin` top level **2** · `harness/bin/tdt_test_visibility` **96** (the one
`backend/` path fact in `HOME_ENV`'s comment was reworded; core stayed 48). (The first measurement,
lane `p8-toy` @ `d5ccb1432`, said 80; the same files give 147 on that tip — `git diff
d5ccb1432..5cb7626ec -- harness/core harness/bin` is empty — so 80 miscounted: 9 is how many core
*files* match, and 148 included one match cached in a `__pycache__` `.pyc`.) **The rule: the count
only falls.**
`harness/tests/test_product_facts.py` pins 48 / 2 / 96 and reds in both directions — a new fact
names the set and says move it into `harness/harness.toml`; a fall says lower the pin in the same
commit. The fix for a fact is data in the adapter (`[capacity.classes]` for `capacity_report.py`'s
class mapping, a `prefix` key for the `TDT_` namespace, `[paths] corpus` for the scenarios); the
denominator never widens, and no fact is hidden by a comment.
