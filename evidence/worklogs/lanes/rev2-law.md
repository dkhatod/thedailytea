# rev2-law — work log

**Wall clock:** 2026-12-14T23:52:19-05:00 → 2026-12-15T01:05:00-05:00   **Commands:** 42   **Guarded seconds:** ~120
**Tip at start:** e9517d8a1   **Tip at end:** e9517d8a1   **Files touched:** 4
(`evidence/reviews/law.md`, `evidence/reviews.jsonl`, `evidence/reds.jsonl`, this log)

## LOG

```jsonl
{"t": "2026-12-14T23:52:19-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-14T23:58:00-05:00", "stamp": "observed", "why": "first probe: `make law-check` capped 240 s -> rc 1, 46 rule(s) 12 red(s), 4530 B.  The gate that enforces §63 is red on the base §63 certifies."}
{"t": "2026-12-15T00:31:00-05:00", "stamp": "observed", "why": "`make quick` capped 120 s -> rc 2, 24 s, 17910 B.  §42 is TRUE: the artefact exists and lands inside its own band."}
{"t": "2026-12-15T01:00:00-05:00", "stamp": "observed", "why": "`make reviews ARGS=--check` -> rc 0, 3821 B.  The row written by this lane is honoured."}
```

## 1. Where I started, and why there

`make lane-start LANE=rev2-law` first (LAW-QUEUE 68 landed two days before this review was
briefed, and the brief asks whether the law is true — so obeying it was the cheapest test of it).
Then `make law-check`, because §63 claims that gate exists: it exits 1 with **12 defects** on the
sha §63 says is `LANDED`. That single command refuted the law's own enforcement claim before any
rule was read.

## 2. The recon that paid, and the recon that did not

**Paid.** Importing `scripts/law_check.py` as a module and reusing its own `parse_law` /
`path_claims` / `target_claims` over the queue page — 37 rules and their path/target claims in one
pass, with no re-implementation to drift from the gate. It is how §60's under-claim surfaced: the
claim list was *empty of misses* because `reap.py` and `capacity_profile.py` are now on the base,
so the gate printed nothing while the header said `UNMERGED`.

**Paid.** `git ls-tree` against `origin/lane/devx-home` (§71 in flight: 4 files) and
`origin/lane/rev-law-2` (pass 1's artefact, not on `final4`).

**Did not pay.** A first attempt at a null-row probe used `reviews.rows_of` and got `None` back —
the function does not exist, and `hasattr` returned `None` silently, so the probe "passed". The
second attempt used the real name (`reviews.read`) and raised `AttributeError` immediately. A probe
that cannot fail is the same defect §48 names; I nearly filed the inverse of the truth.

## 3. Decisions, and what decided them

- **Two counts defined mechanically.** "Backed" = a committed test reds if the rule's content is
  violated (6 of 37: §42 §54 §57 §60 §63 §68). A looser definition naming every rule that mentions
  a gate would have said 11 and meant nothing.
- **§60 filed as stale, not unmerged.** The header is false and the code is real, which is the more
  dangerous direction: `law-check` only reds over-claims.
- **Eight bytes of `law.md` cost five edit rounds** to hold the 8 KB cap rather than delete a 37-row
  table. Shrinking the page was cheaper than shrinking the coverage.

## 4. Dead ends, with their price

- `bash` tool output was replaced by a context-mode pointer on three large reads (`make law-check`,
  the changelog, `evidence/reds.jsonl`); each cost a re-run through a sandboxed `ctx_execute` that
  printed only the answer. Roughly four minutes.
- `reds.jsonl` is not one JSON object per line: it opens with three `#` lines and a blank, so a
  naive `json.loads` per line fails on line 1. `reds.py` tolerates it; a reviewer's script does not.
- `make reds` is 280–314 s. Read the ledger rows directly instead, as REVIEW-PASS-2 permits.

## 5. What I could not find

- **No artefact for §40** (the 95-branch census) and **§44/§50/§51** (study-lane methods). Nine of
  37 rules are advice with nothing that reds.
- **No `worklog_lint.py`** anywhere on `final4`; §71 §72 §74 all depend on it.
- **No `if not rows` guard** in `scripts/reviews.py`, so §67's "an empty input must refuse" is
  still unlanded — I could not test it by emptying a tracked ledger without mutating one.

## 6. Where I waited

Nothing waited. The longest command was `make reviews --check` at 11 s; `make quick` was 24 s under
a 120 s cap. `make reds` was skipped on its measured 280–314 s cost, per the brief.

## 7. What I would delete, and what I would keep

**Delete:** §52's second half (unimplemented), §66 (a footnote to §59), §64 (a review page wearing a
rule's heading). **Merge:** §47 into §56 (same line of code), §69 §70 §73 into §63 (same class, all
three headerless). **Keep:** §63's gate — `test_law_check.py`'s 18 tests are the only reason the law
has a measured edge at all — and §68's `lane-start`, which is the one rule in the queue that changed
what a lane *does* on its first move.

## 8. What I would tell the next lane, in three lines

1. Run `make law-check` before reading the law: if it is red, the base is asserting a state it does
   not have, and every `LANDED` below is a claim, not a fact.
2. A rule marked `LANDED` may be reporting the defect it never fixed — §48 is, and `reviews.read`
   still dies on `null`. Read the code the rule names, never the header.
3. The law page is **gitignored**. Cite it by absolute path in the clone; a review of it cannot be
   committed, which is §71's rule refuting itself one level up.
