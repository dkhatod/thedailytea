# Blind review — the seventh artefact, and the only one that can overrule the author

**TL;DR:** a review overrules the author only with the five independence conditions and a named
sha; its verdict is a fixed JSON file, `scripts/review_verdict.py --check` gates the land, every
follow-up goes to `FOLLOWUPS.md`, and a follow-up that is a *class* also gets a guarded row in
`scripts/defect_classes.json` (`scripts/tests/test_defect_classes.py`).

**Why it belongs in the kit.** Every other artefact measures; this one **disagrees**. Tonight it found what no metric did: seven
checks running in no workflow, an `AGENTS.md` claim that was false in three copies, six instruments invoked by nothing, a
`capacity-report` printing `—` with exit 0. In each case the author's own summary was confident and wrong.

## The five independence conditions (a review that lacks any of them is a second opinion, not a review)

1. **A different context**: the reviewer did not build it, and is given the **artefact's bytes at a named sha**, never the author's
   description of them.
2. **No author summary in the packet** — a summary is the very thing under test. If one is provided, it is labelled `CLAIM (unverified)`.
3. **A grid to fill**, so the review cannot drift into taste: *bound · second reader · discloses blindness · **refusal*** — plus, for
   a page, *what the reader saw first / skipped / could not tell*, and for **code** one more column: ***input provenance***.

   **Input provenance — which production function produced this test's input?** Or `fabricated`, with the reason that shape is
   the honest one. A test that builds its input by hand kills mutants of its own literal, scores well on a mutation map, and
   proves nothing about the page a reader actually gets. Measured, 15 Dec: the test pinning `make quick`'s verdict fed
   `"quick: exit 2 — unmeasurable, 3 red(s)"` — a string no invocation produces — while the real child prints ten lines ending
   in a 263-character footer. The mapper it was pinning survived on a **ten-character margin**, and the test could not see it.
   **`fabricated` is allowed; silence is not.** A reviewer writes the cell as `<function>()` or `fabricated — <why>`, and a
   review that leaves it blank is `not yet worth reading` however clean the code is. **Status: `PROSE`** — no check reads this
   cell yet; the check that would make it real is `review-provenance` (a review row whose findings grid lacks the column is a
   red), and it is not built.
4. **One deliberate lie per family** — a malformed input, a null, a future timestamp, a duplicated key — because *“does it refuse?”*
   is the only clause a reviewer can answer objectively.
5. **A verdict vocabulary**, not prose: `trustworthy` · `trustworthy with the stated gap` · `not yet worth reading`. Anything else is
   an essay.

## The ledger — `reviews.jsonl`

```json
{"id":"2026-12-14-instruments","subject":"evidence/reviews/INSTRUMENTS.md","subject_sha":"cbf33e60f",
 "reviewer":"instrument-review","independence":"blind-fresh","grid":"4 clauses + lie",
 "findings":["scorecard: JSON null → AttributeError","reds: bare invocation does not run","capacity-report: — with exit 0"],
 "verdict":"trustworthy with the stated gap","tested":["null","empty list"],"at":"2026-12-14T13:31Z",
 "expires":"2027-01-14","backfilled":false}
```

**Rules that make it a ledger and not a scrapbook:**
- **A review is of a sha.** When the subject moves, the review is `STALE` until re-run — the same rule as `make cover` and the
  exhibit's links.
- **`backfilled: true`** for the three reviews we ran before this ledger existed (docs · workflow · instruments), quarantined from
  any “review coverage” total, exactly like the claims register.
- **An unaddressed finding is a `reds` row**, not a paragraph: a review that produces prose nobody tracks is a diary.

## The verdict file — `harness-local/agent-workflow/reviews/<lane>.json`

The prose report stays; the JSON is the record. A review's **verdict file** (untracked; the reviewer writes it, or the
manager from the review's closing block) has this fixed shape:

```json
{"lane": "lane/x", "sha": "<reviewed tip>", "verdict": "trustworthy | trustworthy with the stated gap | not yet worth reading",
 "blockers": [{"claim": "...", "command": "...", "exit": 1}], "followups": [{"finding": "...", "owner": "...", "reversal": "..."}],
 "could_not_check": ["..."], "gap": "..."}
```

`gap` is optional prose naming the stated gap when the verdict is `trustworthy with the stated gap`;
it is a separate key from `could_not_check` because an accepted limitation need not be a check that
could not run. `trustworthy with the stated gap` is refused unless the gap is recorded — either
`could_not_check` non-empty or `gap` non-empty; plain `trustworthy` needs no gap.

**Rule.** A landing may proceed only with verdict `trustworthy` or `trustworthy with the stated gap` AND
`blockers: []`; every `followups` entry is appended to `FOLLOWUPS.md`; `blockers` non-empty reopens the lane.

**A follow-up that is a class gets a defect row.** The manager classifies each `followups` entry
with one marker: `"class": "<name>"` or `"one-off": "<why>"`. A `class` must name a row in
`scripts/defect_classes.json` — otherwise `scripts/review_verdict.py --check` exits 1
(`CLASS WITHOUT A ROW`); a `one-off` stays in `FOLLOWUPS.md`. A row is
`{class, finding, guard, since, owner}`, where `since` is the ISO date the class was first
identified, the document's `measured` is `{at, base}` (the date and sha the roster was last
re-measured at), and `guard` is a real pytest nodeid (`<path>.py::test_name`).
`scripts/tests/test_defect_classes.py` reds if a row has no guard, a class is duplicated,
`measured` or `since` is missing/malformed, or a guard nodeid names no unskipped test; it runs
every guard green. It cannot tell whether the guard is the *right* test for the class — that is
the manager's review of the row.

The lander runs `uv run python scripts/review_verdict.py --check <verdict.json>` before merging; exit ≠ 0 refuses the
landing (exit 1 names the refusal, exit 2 `NOT MEASURED` means the file is absent). `--followups <verdict.json>`
prints the rows ready to append. The verdict file is read from the shared checkout's
`harness-local/agent-workflow/reviews/` first (`harness.core.home.shared_checkout`), then a worktree-local copy, so
a stale clone cannot hide a newer verdict; the train passes the lane tip to `check` and refuses `STALE` when the
verdict's `sha` is not that exact tip (a delta review at the tip is required).

**The floor refuses a code lane without it**: `make land-check BASE=<sha> LANE=<lane>` (also
`ARGS='--lane <lane>'`, or `scripts/land_check.py --base <sha> --lane <lane>`) answers first with
a `review` check (the seven stages do not run when it refuses) and asks
`git diff --name-only <base>..HEAD`: a diff that touches code — a file with a code suffix
(`.py .ts .svelte .sh .sql .css .html …`, the list is `CODE_SUFFIXES` in `scripts/land_check.py`),
a workflow YAML under `.github/workflows/` (a change there moves the gate itself; `is_code`'s
`CODE_PATTERNS`) or named `Makefile`/`Dockerfile` — needs
`harness-local/agent-workflow/reviews/<lane>.json` (the lane's branch without `lane/`) to pass
`review_verdict.check`: exit 2 NOT MEASURED when the file is absent, exit 1 with the validator's
named refusal (BLOCKED, NOT LANDABLE, …), exit 0 on a landable verdict. A docs/config/evidence-only
diff owes no verdict and passes without asking; `pyproject.toml`, `harness/harness.toml` and
`openapi.json` stay config. Without `--lane` the floor is unchanged (seven stages), and **CI never
passes it**: the verdict file is untracked under `harness-local/` and absent from a fresh checkout,
so the rule is a lander-side gate, not a workflow check. What it cannot see: whether the verdict
was earned, or that `sha` names the reviewed tip — that is `scripts/reviews.py`'s ledger question;
and it reads `git diff <base>..HEAD` only, so uncommitted or untracked code in the working tree
does not trigger it (the pins stage refuses a dirty tree, but it runs after the review check).

## Before the diff: the reviewer's lake brief

A reviewer reads what the lake already proved at the lane sha before paying for heavy tests:

```sh
uv run python scripts/review_verdict.py --brief <reviewed-tip> --base <base>
```

It is read-only (no tests run) and reuses the merge gate's content join (ADR-0192) and owner-test
mapping. It prints: runs at the reviewed sha or matching content with `TRUSTED` / `PARTIAL` /
`UNKNOWN`; the expected and recorded env fingerprint/scope; owner-test nodeids with passed,
failed and skipped outcomes; coverage/could-not-check gaps; and the exact observed command to
backfill a missing test. `TRUSTED` requires a whole-change content proof (clean at the sha, or a
dirty run whose recorded worktree blobs match every changed path), a recorded env that matches
the current env, and a non-receipt run: a wrong sha/content, missing or mismatched env, dirty run
without recorded blobs, killed run and receipt table are `UNKNOWN` or `PARTIAL`, never green.
A missing lake or unresolved sha/base exits 2 and says `UNKNOWN`; an empty lake says no trusted
suite run, never `0` passed.

How a reviewer uses it: cite only `TRUSTED` rows instead of rerunning their command; put each
`## Could not check / gaps` line that blocks a claim in the verdict JSON's `could_not_check`
(or `gap`); run the `## Must run fresh` backfill command from a clean worktree at the reviewed
sha (`TDTOBS_TESTS_OBSERVE=verify-changed make tests FILES="..."` lands test-bearing rows in the
lake). A module with no owner test needs a test written that names it. The brief searches the
reviewed sha and the newest 32 lake shas; other history is not searched, receipts carry no
per-test rows, and the brief makes no judgement about whether the code is right.

## Where it plugs into the flow

| gate | rule |
|---|---|
**before an instrument is `trusted`** | a review row with `verdict != not yet worth reading` and `expires` in the future |
**before a land** | required: `scripts/review_verdict.py --check <verdict.json>` exits 0 (landable verdict, `blockers: []`, and a recorded gap when the verdict is `trustworthy with the stated gap`); exit ≠ 0 refuses the landing. `make land-train LANES="…"` runs the same check for **every** lane before its first merge: a missing verdict (exit 2) or any `blockers` (exit 1, naming the lane and the count) refuses the whole train; a lane already an ancestor of the floor is skipped and named. Only the train tip carries a green suite receipt — intermediate merges have none (`tip-audit` reads `HEAD` only), the bisect caveat in `HOWTO-tooling.md` |
**on a review follow-up** | a one-off goes to `FOLLOWUPS.md`; a class also gets a row in `scripts/defect_classes.json` with a real, unskipped guard (`scripts/tests/test_defect_classes.py`) |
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
