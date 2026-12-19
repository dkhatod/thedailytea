# HOWTO-report — what your exit owes

Moved verbatim from `HEAD.md` on 2026-12-14, when it passed 8.8 KB and a read of it
returned a stub that looked like EOF. `HEAD.md` is still the law; this is the detail
it points at.

**Six properties, one line each in your report** — not essays, and "not measured" is a legal answer
that must come with the reason:

- **performance** — the wall time this adds to a gate or an interaction, with the command that timed it;
- **efficiency** — what it costs per run (peak RSS, rows read, tokens), because a fast wrong answer is
  still the expensive one;
- **extensibility** — the data a second caller changes, and the second caller you can name today;
- **flexibility** — what is a choice (data/style row) versus a procedure (code), and why each is where
  it is;
- **maintainability** — headroom before and after, churn, and the owner left behind (or the reason it
  is not measured);
- **future-proofing** — what happens when this changes: what is versioned, what is additive, and what
  would force a rewrite of records already stored.

A design that is fast but cannot be extended, or extensible but unmeasurable, fails the bar it did not
meet — say which one you traded and why, rather than claiming all six.

**A ruling's numbers live in the commit and in a tracked page — never only in a gitignored evidence file.**
`harness-local/` is not versioned, so evidence a decision rests on has no history: a contradiction tonight
had to be re-derived from 1 148 stored plans because `changes.json` v1 could not be recovered. Put the
decisive numbers in the commit message and in the doc that owns the decision, and let the evidence folder
hold the work.

**Leave a handoff for the next lane, in one paragraph.** What you would put on screen at the moment you
started, and anything that cost more than one command. It is the same paragraph you would want to find
waiting for you, so write it for that person and not for a report.

**Keep a command log.** Open `harness-local/agent-workflow/scratch/logs/<your-lane>.jsonl`
before your first probe and append one line per command you run — `{"t": "HH:MM", "cmd": "<exact text>",
"exit": <code>, "why": "<one word>"}` — or, if writing a file is awkward in your harness, close your
report with a fenced `LOG` block in the same shape. In order, exact text, exit code. It is **reported**
evidence, not observed (nothing wraps your shell), useful for order, cost and hesitation, and never
proof of a command's effect. One line per command; do not stop working to
maintain it.

**List the tools you considered, and the ones you skipped** (or one line `none needed: <why>`). Not a
confession: a datum the next brief is written from. Measured: lanes grep first and reach for a lookup verb
never — write it down plainly. No fixed list is owed: the lint's `KIT` (`explain`, `cost`, `verdict`,
`lanes`) only feeds a coverage count.

**`make cost` — 0 of 4 lanes ran it:** `make cost CMD='pytest …' ARGS='--cap <MB>'` says fits / killed at N MB / unknown, so you price the run instead of the re-run.

**Reviewing rather than building?** `recon/blind-review.md` holds the practice: the
blindness edge by function, four triggers for checking a doc against an artefact, and the rule that every finding needs a
second independent path to the same number.

## The command log: a stamp you did not observe is `null`

Three lanes tonight **invented minutes** — filled `"t": "HH:MM"` from ordering because the format asked for a time and
gave no way to say "I do not have one". Two caught themselves and corrected the log; that self-correction was more work
than the format fix.

So the format permits — and prefers — honesty:

```json
{"t": null, "stamp": "none",     "cmd": "...", "exit": 0, "why": "read"}
{"t": "10:59", "stamp": "observed", "cmd": "...", "exit": 0, "why": "commit"}
{"t": "~10:55", "stamp": "derived",  "cmd": "...", "exit": 1, "why": "between two anchors"}
```

- **observed** — a clock you read, a commit time, a file mtime you checked, a receipt's `ts`;
- **derived** — order plus an anchor; say which anchor;
- **none** — no stamp exists (a file read leaves no trace).

**Beware the clone's birthtime**: `%SB` on an APFS coworktree file is the *source* inode's birth, so a worktree file can
appear to predate its claim. Read `%Sm`.
