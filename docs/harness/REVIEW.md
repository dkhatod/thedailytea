# Blind review — the seventh artefact, and the only one that can overrule the author

**Why it belongs in the kit.** Every other artefact measures; this one **disagrees**. Tonight it found what no metric did: seven
checks running in no workflow, an `AGENTS.md` claim that was false in three copies, six instruments invoked by nothing, a
`capacity-report` printing `—` with exit 0. In each case the author's own summary was confident and wrong.

## The five independence conditions (a review that lacks any of them is a second opinion, not a review)

1. **A different context**: the reviewer did not build it, and is given the **artefact's bytes at a named sha**, never the author's
   description of them.
2. **No author summary in the packet** — a summary is the very thing under test. If one is provided, it is labelled `CLAIM (unverified)`.
3. **A grid to fill**, so the review cannot drift into taste: *bound · second reader · discloses blindness · **refusal*** — plus, for
   a page, *what the reader saw first / skipped / could not tell*.
4. **One deliberate lie per family** — a malformed input, a null, a future timestamp, a duplicated key — because *“does it refuse?”*
   is the only clause a reviewer can answer objectively.
5. **A verdict vocabulary**, not prose: `trustworthy` · `trustworthy with the stated gap` · `not yet worth reading`. Anything else is
   an essay.

## The ledger — `reviews.jsonl`

```json
{"id":"2026-12-14-instruments","subject":"evidence/reviews/INSTRUMENTS.md","subject_sha":"cbf33e60f",
 "reviewer":"instrument-review","independence":"blind-fresh","grid":"4 clauses + lie",
 "findings":[{"ref":"instruments-scorecard-null","text":"scorecard: JSON null → AttributeError","caught_by":"review"},
             {"ref":"instruments-reds-bare","text":"reds: bare invocation does not run","caught_by":"review"},
             {"ref":"instruments-capacity-dash","text":"capacity-report: — with exit 0","caught_by":"review"}],
 "verdict":"trustworthy with the stated gap","tested":["null","empty list"],"at":"2026-12-14T13:31Z",
 "expires":"2027-01-14","backfilled":false}
```

**Rules that make it a ledger and not a scrapbook:**
- **A review is of a sha.** When the subject moves, the review is `STALE` until re-run — the same rule as `make cover` and the
  exhibit's links.
- **`backfilled: true`** for the three reviews we ran before this ledger existed (docs · workflow · instruments), quarantined from
  any “review coverage” total, exactly like the claims register.
- **An unaddressed finding is a `reds` row**, not a paragraph: a review that produces prose nobody tracks is a diary.
- **Every finding says who caught it**, in `caught_by`.

## Who caught it — the one field that measures whether a gate *catches*

We can say whether a gate **runs**. `caught_by` is the field that says whether it **catches**: the two review passes of
14–15 Dec produced 39 findings, and the gates found **none of the ones a reviewer named** — an untracked law page, a
one-directional `UNMERGED` check, six rules with no check behind them, a green legend on an unmeasurable stage. That
ratio *is* the harness's effectiveness, and it was one field away.

- **The closed set is what the row's text can prove:** `gate` (the row names the target or test that red'd), `review` (a
  human-level pass found it), `owner` (only a decision could settle it). There is no fourth value for “unclear”.
- **`null` is the refusal, not a class.** Where the record proves none of the three — today the three findings on the
  author's own critique row, whose `independence` is `not_applicable (author)` — the finding is `null`. It prints as
  `nm`, it is **excluded** from the denominator, and the count is printed beside it. An absent `caught_by` key is a red;
  `sometimes` is a red; `null` is an honest measurement of what the ledger cannot place.
- **The line carries its denominator:** `make reviews` prints
  `gate 1/36 (3%) · review 35/36 · owner 0/36 · nm 3` — no percentage without the sample it is a percentage of, and no
  sample without the count that was left out of it. Quarantined rows count here (the question is who found the finding,
  not whether the verdict is coverage), so backfilled findings are in the sample and author findings are `nm`.
- **The number has to change a decision.** The next line names the **class** a gate should own next: the subject with
  the most `review`-caught findings, taken from the row's own `subject` rather than invented. Today:
  `gate should own next: make selftest — 4 review-caught finding(s)` (its scan is `harness/`-only, its invoker is a
  `rg`, an absent `rg` tracebacks, and its green page calls three landed targets `NOT ON THIS TREE`).

**What it cannot see.** It cannot audit the claim: a reviewer who writes `gate` may be wrong about which instrument
red'd first, and it counts the class that found a defect, not the gate that *could* have. It also cannot tell a finding
nobody recorded from a defect that is not there.

## Where it plugs into the flow

| gate | rule |
|---|---|
**before an instrument is `trusted`** | a review row with `verdict != not yet worth reading` and `expires` in the future |
**before a land** | not required — but `make value` shows which lands have one, and a `NO METRIC` + `NO REVIEW` land is the first deletion candidate |
**monthly** | `make reviews --due` lists stale or expiring reviews; expired ones are red |
**on the reviewer** | a second reviewer may review a review (the “who reviews the reviewer” recursion stops at a named row, an expiry, and a falsifier) |

## The page review — the art workflow we have never run

Instruments got reviewed; **no page ever has.** `make crit` (the art critique) is the same protocol with a different grid: *what did
you see first · what did you skip · what could not you tell · what would you cut.* Twenty minutes, one real page at 100 %, no code.
**It is the only artefact that can overrule a pixel count.**

## What it cannot do

It cannot prove absence (a reviewer who misses a defect is not evidence that there is none), it cannot review its own subject, and
**a review without a stale-check is worse than none** — it certifies a tree that has moved.

## How many reviewers, and how do we know what they miss

**The owner's question — “do we need more independent reviewers if stuff keeps breaking?” — has an empirical answer, not a
feeling.** Tonight: instruments (1 review, 6 subjects) → **3 defects no gate caught**; docs (1 review) → 1 false claim in 3 copies;
workflow (1 review) → **7 checks running in no workflow**. **Yield ≈ 1 finding per 2 subjects.** That justifies a rate, not a crowd.

**The rate, as a study arm:** every **N-th landed branch** (N = 5) gets one blind reviewer attached, drawn from a **rotation** (never
the author, never the same reviewer twice in a row), given the sha and the artefact pack with no author summary. Measure:

- **yield** = findings not caught by the lane's own gates ÷ reviews run (tonight ≈ 0.5);
- **unique-yield** = findings only that reviewer saw;
- **cost** = reviewer minutes + the lane's wait.

**And the ambitious part — estimate what a single review misses, with capture–recapture.** Run **two independent reviewers** on the
same subject for a sample of reviews (say 1 in 10). Let A = findings from R1, B = from R2, C = the overlap. The **Lincoln–Petersen**
estimate of the true defect count is `A·B / C`, so the **missed** count is `A·B/C − |A ∪ B|`. If two reviewers agree on everything
(C = |A ∪ B|), the subject is either clean or the review grid is too coarse — and that is exactly the signal a single reviewer
cannot give you.

**What it refuses:** it does not add reviewers because something broke. **It adds a reviewer when `unique-yield` stays above zero for
three samples** — a reviewer who never finds anything the gates would not have caught is a second gate, not a review.
