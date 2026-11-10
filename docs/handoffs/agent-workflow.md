# The workflow card

One page. Every brief inlines this instead of re-explaining it. It exists because the logs
say where the tokens go: 8,082 bash calls across 14 sessions, 1,056 separate `pytest` runs,
4,824 commands prefixed with `uv`, and 427 `sips` conversions in agent loops. The loop below
replaces that with two commands and one habit.

## The loop

1. **Read the code you will change, and its callers.** `rg <symbol>` before the first edit.
2. **Write the failing test.** Run only it. Report the assertion, not the log.
3. **Make the smallest change that passes.** Ponytail order: does this need to exist, does the
   platform or stdlib do it, does an existing function here do it, then write it.
4. **Run the narrow set once more.** Red, then green, on the same command.
5. **Run the gate once, at the end.** Not after each item, not twice.

## The commands

| purpose | command |
|---|---|
| one test file, failing fast | `uv run pytest backend/tests/test_x.py -k name -x -q --tb=line` |
| the whole gate | `make verify-fast` |
| docs only | `make verify-docs` |
| find a symbol | `rg -n "symbol" path/` |
| type check without the suite | `uv run pyrefly check path/to/file.py` |

Rules for the output: `-q --tb=line -x` always. Print the failing test name and the first
assertion. Never paste a full suite log into a report; give counts and the one line that failed.
Do not run a command twice to "confirm" — a second identical run proves nothing the first did not.

## Captures are on request, not on every gate

A capture run shoots **the pages under judgement**, not every page at both widths. The manager
runs it, or the owner reviews the running page directly. An agent never runs it.

```text
node scripts/slice/shoot-pages.mjs <url> <width> <height> <prefix> <mobile> <pages>
```

`<pages>` is a list like `1,2,6`. The **measurement** still covers every page, because that is
cheap and it is the witness. The **images** are the expensive part: a full sweep is six runs,
about 97 PNGs and megabytes nothing reads. Reference the PNG from the gate page directly; do not
convert each page to webp as part of the flow.

A page that was never captured is **not captured**, which is not the same as **stale**. Only a
capture whose plan, surface or page count no longer matches is stale.

## What you never do

- Never capture screenshots, convert images, or judge the look. That is the manager's gate. If a
  claim needs pixels, say which measurement would settle it and stop.
- Never run `harness task`, `harness recall`, `harness capture`, or `harness use`. The session
  that opened the work owns the task file and the ledger. Name a finding; do not file it. (Same
  rule in `AGENTS.md` under "Delegation".)
- Never hand-edit a generated artifact (a gate page, a manifest, a caption). Generate it, or
  report that it cannot be generated.
- Never commit, push, or open a pull request unless the brief says so.
- Never widen scope. A second defect is a named finding in the report, not a second commit.

## Asking is part of the job

This is a duty, not a courtesy, and it applies to the manager as much as to the agent. An
unguessed ambiguity is worth more than a fast wrong answer. Two failures cost us the most this
week: a guess encoded into code and tests (an amended commit that rewrote someone else's work),
and a question that arrived in a report after the work was already built.

### What to ask about

Ask whenever you want, and certainly when any of these is true:

| trigger | example from our own work |
|---|---|
| the brief is ambiguous, or has two readings that lead to different code | "do not touch the task file" — create, or edit? |
| two designs are both defensible and the brief picked neither | a section opener vs a "continued" mark |
| a claim cannot be proved with what you have | the look, without a capture |
| **the change shows to a reader** | where a cue sits, what the folio prints, how a title behaves on the phone |
| the data says the brief is wrong | a reserve measured on pages that were missing a line |
| a number you were given disagrees with the artifact | "88px is five lines" — it is 3.3 |

### How to ask, when you have no UI tool

A subagent **cannot reach the UI**; `ask_user_question` does not exist for it, whatever the
profile lists. The channel is a file:

1. **write** to `harness-local/questions.md`, one block per question:

   ```text
   ## Q<n> · one line
   - where: file:line, or page and snapshot
   - blocks: which item
   - options: A … | B … | C …
   - recommend: A, because …
   ```

2. **keep working** on everything that does not depend on the answer — do not stall;
3. **read** `harness-local/answers.md` before each item; `make questions` lists what is open;
4. **no answer** → take the most reversible option, and say in the report which one you took and
   why. Silence is not a decision.

The manager is notified when a question lands (a watcher steers a note into its session), so the
reply is minutes, not a report away.

### What the manager owes you

- **The brief names the forks it expects you to hit**, so asking is not a surprise.
- **A fast answer**, or an honest "not decided yet — take the reversible option".
- **The trajectory with every steer**: what is done, what remains, whether to keep going. Three
  corrections in a row with no status line reads as failure and produces either an early stop or an
  over-correction.
- **A question that the brief should have answered is a defect in the brief**, not in the agent.
  The manager records it.

## Name the failure class before you test

`.agents/skills/evidence-discipline/SKILL.md` carries ten classes of defect we have actually hit:
two authors, unbound claim, plan-not-output, witness-writes-intent, early stop, boundary
off-by-one, duplication, stale record, silent omission, orphan and widow. Each entry says what fails and the shape of
a test that would fail for it.

A brief names the classes at risk ("classes at risk: 2, 6"). Your Plan names the test shape you
chose, and the test must fail for the **class**, not just the instance. A test that passes while
the class is still possible is the defect wearing a green tick.

## The report

Six lines, no prose padding:

```
Claim:        one sentence, in the reader's terms
Evidence:     [measured|tested|viewed] the command, the numbers, the file and revision
Not proved:   what the evidence does not cover
Scope:        what you changed, one file per line, with its responsibility
Findings:     defects you saw and did not fix, each named with its evidence
Blockers:     anything that stops the work, or "none"
```

A "not proved" line is a good report. A false "proved" is not.
