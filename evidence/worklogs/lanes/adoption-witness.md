# adoption-witness — work log

**Wall clock:** 2026-12-15T05:09:00-05:00 → 2026-12-15T05:24:00-05:00 (~15 min of a 50 min brief)
**Tip at start:** a7f8ac82b (stacked on `lane/adoption-truth`)   **Files touched:** 9 + this log

Next step for a fresh agent: read the report to the manager first; the five findings are closed and
green, and `scripts/tests/test_kit_receipts.py`'s two failures are pre-existing at a7f8ac82b (the
`capacity.py` under `python3.9` traceback), proved in `/tmp/clean-aw`.

## LOG

```jsonl
{"t": "2026-12-15T05:09:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T05:10:00-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/adoption-witness /tmp/wt-aw lane/adoption-truth", "exit": 0, "why": "the stack, from the main checkout so .env and node_modules come with it"}
{"t": "2026-12-15T05:11:00-05:00", "stamp": "observed", "cmd": "git show 21ab4548e:evidence/reviews/adoption-truth.md", "exit": 0, "why": "the review: five claims hold, the sixth is half false in the field the trial reads (-> /tmp/review-aw.md)"}
{"t": "2026-12-15T05:14:00-05:00", "stamp": "observed", "cmd": "MEMGUARD_RECEIPTS=/tmp/aw-lake/receipts.jsonl sh scripts/memguard.sh 3000 900 uv run --no-project --with pytest ... python -m pytest scripts/tests/test_lanes_claim_verbs.py harness/tests/test_session_report.py scripts/tests/test_kit_wiring.py harness/tests/test_scorecard.py", "exit": 1, "why": "5 failed, 57 passed: the label-only row printed `match: log+receipt`, the review's forgery reproduced"}
{"t": "2026-12-15T05:16:00-05:00", "stamp": "observed", "cmd": "git commit -- scripts/tests/test_lanes_claim_verbs.py harness/tests/test_session_report.py scripts/tests/test_kit_wiring.py", "exit": 0, "why": "five reds committed before any fix (f3ae7dc60)"}
{"t": "2026-12-15T05:18:00-05:00", "stamp": "observed", "cmd": "git commit -- harness/session/receipts_rows.py scripts/lanes_claims.py harness/session/schema.py harness/session/report.py harness/scorecard/facts.py harness/tests/test_scorecard.py docs/harness/ADOPTION.md", "exit": 0, "why": "the five fixes (12e634798)"}
{"t": "2026-12-15T05:19:00-05:00", "stamp": "observed", "cmd": "MEMGUARD_RECEIPTS=/tmp/aw-lake/receipts.jsonl sh scripts/memguard.sh 3000 900 uv run --no-project --with pytest ... python -m pytest scripts/tests/test_lanes_claim_verbs.py harness/tests/test_session_report.py scripts/tests/test_kit_wiring.py harness/tests/test_scorecard.py", "exit": 0, "why": "94 passed: both arms of the flip, the mention table, the contradiction text, the comment case"}
{"t": "2026-12-15T05:19:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py", "exit": 1, "why": "1 over budget: backend/app/curated/flow/pieces.py 701/694, identical at a7f8ac82b in /tmp/clean-aw"}
{"t": "2026-12-15T05:20:00-05:00", "stamp": "observed", "cmd": "uv run --no-project --with 'ruff>=0.16,<0.17' ruff check <9 touched files>", "exit": 0, "why": "All checks passed; every ruff format red left is pre-existing at a7f8ac82b"}
{"t": "2026-12-15T05:21:00-05:00", "stamp": "observed", "cmd": "uv run --no-project python -c '...kit_corroborated over the shared lake...'", "exit": 0, "why": "161 rows, 14 named, 14 corroborated under BOTH rules: the tightening costs nothing on real receipts"}
{"t": "2026-12-15T05:21:00-05:00", "stamp": "observed", "cmd": "uv run --no-project python -m harness.session.report --telemetry /tmp/aw-tel/telemetry.jsonl --receipts /tmp/aw-tel/absent.jsonl", "exit": 0, "why": "`torn 1` now followed by `torn  line 1: lane 'adoption-instrument' contradicts 'lane/some-other-lane'`"}
```

## Decisions

- **Finding 1, where the scoreboard asks.** `witnessed()` calls
  `harness.session.receipts_rows.kit_corroborated(row, verb)` through a two-line `_corroborates`
  wrapper, so "nothing else is allowed to be called adoption" is one rule and not two. An adapter
  that cannot be imported refuses the row: a missing rule must not become a quiet yes.
- **Finding 2, the rule.** The payload counts only as a word an interpreter would execute: a
  `python`/`python3` head with the payload as its own argument (`-m module` included), `make <kit>`
  at the head, or the payload executed directly. `sh -c 'echo scripts/quick.py'`,
  `true scripts/quick.py` and `make quick` under a `lanes` label are all refused. `expect=` makes
  "the guard's `kit` must equal the verb" explicit where the trial reads it.
- **Finding 2, what it still cannot prove.** `make lanes --help` invokes the real
  `scripts/lanes.py`, so it counts: a receipt proves the verb's script was *started* under the
  guard, never that it read a lake, answered, or was needed. That sentence is in
  `kit_corroborated`'s docstring. A nested `sh scripts/memguard.sh` is refused (two guards deep).
- **Finding 3.** `telemetry_summary` carries `torn_why` (first `TORN_SHOWN = 5`), and `render`
  prints each under the count with a remaining number: the count stays, the diagnosis arrives.
- **Finding 4.** A column-zero `#` line no longer resets `current`; a variable line still does. One
  clause and one test, no recipe in today's Makefile hits it.
- **Finding 5.** The page says *witness* (a receipt can carry the word `find`; it cannot witness a
  run that did not happen) and `log+receipt` is "agreement, not independence" — one lane typed both
  rows. The blockquote's one true sentence (a receipt proves a verb ran, never that it was needed)
  is untouched.
- **One word outside the brief's five:** `facts.py` and `_label` said "no command in the row
  **names** that verb"; after finding 2 the rule is *invokes*. `harness/tests/test_scorecard.py`'s
  golden string moved by that one word.

## What the review measured, and what is still true

An inserted `"stamp":"derived"` row with a later clock still changes what the log says; it buys
`log only`. A **label-only** receipt buys `log only` too now (f3ae7dc60 red → 12e634798 green).
The one number this instrument will never print is unchanged: **how many of those runs were needed**
(`efficient uses ÷ (efficient + vagueness)`, ADOPTION.md line 107) — a receipt proves a command ran,
not that the lane needed the answer, read it, or changed a decision.

## 10. Tools I did not use, and why

- `make find` — `not_known`: I needed "who calls `kit_corroborated`" and reached for
  `grep -rn kit_corroborated`, which is exactly the habit this page measures. The verb would have
  answered it; I did not think of it until the audit line asked.
- `make explain` — `not_known`: the same gap for "what owns the receipt schema"; read the two files
  instead.
- `make cost` — `not_needed`: a CPU-light brief and the heaviest command was 94 tests in 5 s, every
  call under `memguard.sh` with a cap.
- `make verdict` — `not_needed`: no shipped test was in question; the two reds were proved
  pre-existing at a7f8ac82b in `/tmp/clean-aw` by content.
- `make lanes` — `not_used`: I edited the scoreboard `make lanes` prints and never ran it; the tests
  called `lanes_claims.scoreboard` directly. That is one row short of a self-check on my own change.
