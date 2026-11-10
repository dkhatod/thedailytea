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

## Ask

A subagent **cannot reach the UI**, so `ask_user_question` is not in your tool list however the
profile reads. Do not try it and do not treat the absence as a reason to guess. Ask through a file:

1. write the question to `harness-local/questions.md`, one block each: the one-line question, where
   it bites (`file:line`, or page and snapshot), the options you considered, your recommendation
   first, and which item it blocks;
2. the manager writes answers to `harness-local/answers.md` and messages you;
3. check that file before each item. If the answer is missing, take the most reversible option, keep
   going, and say in the report which one you took and why.

The manager is told when a question lands: a watcher on the TUI session steers a note into the
conversation for every unanswered block, and `make questions` prints them. So write the question
first and keep working — you do not need to wait for the reply to make progress on the rest.

Ask when the brief is ambiguous, when two designs are plausible, when a claim cannot be proved with
what you have, when the choice shows to a reader, or when the data says the brief is wrong. Silence
is not a decision. Asking is a correct outcome.


## Name the failure class before you test

`.agents/skills/evidence-discipline/SKILL.md` carries nine classes of defect we have actually hit:
two authors, unbound claim, plan-not-output, witness-writes-intent, early stop, boundary
off-by-one, duplication, stale record, silent omission. Each entry says what fails and the shape of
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
