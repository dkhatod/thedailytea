# Brief template

Copy this file to `harness-local/agent-workflow/briefs/<LANE>-<date>.md` and fill every line.
A line left as its angle-bracket text is an unfilled brief: return it, do not send it.

Rules for filling it, in one paragraph: the GOAL is reader-visible, the EVIDENCE is an artifact
and a command, the FALSIFIER is a defect that already fails, the OWNED list has no file owned by
another running lane, and the EXCLUDED list names the lane that owns each file you are not
allowed to touch. Say what a stage or route **does**, not what a file contains. Quote today's
measurement with the command that prints it.

```
LANE            <name>
BRANCH          lane/<name>          WORKTREE <path>          BASE <integration tip>
TASK            <TASK-ID, created by the lane>

GOAL            <one sentence: what the reader, user or next lane can now do>
OUTCOME BEYOND  <what this unlocks; never "more features">
STOPS           DESIGN | FIRST-RENDER | none: mechanical

OWNED           <files this lane may edit>
EXCLUDED        <files>  -> owned by <lane>
GOVERNING       <ADRs / contracts / docs that decide the edge cases>

FALSIFIER FIRST <the defect that must fail before the change>
                command: <one command>     expected now: <fail, with the value that disagrees>
                real inputs: <days / frames / pages>

EVIDENCE        artifact: <page at 100 %, JSON, diff behaviour, screenshot path>
                command:  <what proves it, and the count it must print>
                before/after: <what changes, and what must NOT change>

RULES           every command <= 10 min; unsure or heavy commands under memguard.sh <mb> <s>
                may run: <focused tests, focused composes>
                must not run: make verify-fast / verify-full (the manager closes the gate)
                no rebase/reset/force; no push; no PR unless stated
                no assertion, marker, ignore or baselined change to hide a red

EXIT            tip, files, exact counts, not-proved list, cleanup, and the one thing a
                reviewer should distrust about this evidence
```

## Before sending, check the four questions

1. What can a reader do now that they could not before?
2. Which single artifact proves it?
3. What is out of scope, and who owns it?
4. What is the nearest defect this lane could hide?

If any answer is missing, the brief is not ready. A returned brief costs one message; a bad
brief costs a lane.
