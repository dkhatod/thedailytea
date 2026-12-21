# DESIGN — the treatment arm, the power, the confounders, the stopping rule

Lane `trial` · base **`origin/land/batch2` @ `771f3ffac`** · read-only over records.
Companion: `CONTROL.md` (the 4/16 baseline and why 1/16 is the honest primary), `control.jsonl`.

## 1. What is measured in the next 12 lanes

**Where the first action is read.** From the lane's work log at
`harness-local/agent-workflow/evidence/worklogs/lanes/<lane>.md`, in this order, and the rung used is
recorded per lane as `read_from`:

1. `LOG` — the fenced jsonl block under `## LOG`, when present: the first entry whose `cmd` is not
   setup (`git coworktree add`, `cat briefs/…`, `ls`, `pwd`, `cd`, `git status`, `git commit`,
   `echo`, `mkdir`, `export`).
2. `prose` — else §1–§2, the first command that seeks a repo fact (the study's own rule,
   `harness/session/utilization.py`). Reason §1–§2 is lost: only **3 of the 16** control lanes carry a
   `LOG` block (`python3 /tmp/gen_ctl.py`), so the strict rule alone yields N=3, not N=16.
3. `absent` — no work log. **Excluded and counted**, never scored 0.

**What counts as routed.** Two sets, fixed now, primary named first:

- **Narrow (PRIMARY)** — the first action is `make find`, `make fact`, or `make explain`: *the verbs
  the arm actually prints*, observed on this base. This is the causal quantity: it is the only
  definition the intervention can move. **Baseline 1 of 16** (`worktree-truth`, `make find
  TERM=shared_checkout`; `python3 /tmp/gen_ctl.py`).
- **Broad (SECONDARY, as pre-registered)** — the study's set, incl. `make lanes|verdict|cost|
  scorecard|verify-*`. **Baseline 4 of 16.** Reported so the pre-registered number stays visible —
  but three of its four hits are verbs the arm does **not** print, and one (`doc-etude`) is routed by
  the claim kit itself, which every lane runs. A broad win is not evidence the arm worked.

**How TTC is computed.** CLAIM → the first command whose output the lane demonstrably used, where
*used* means a later `LOG` row's `why`, a re-run of that command, or §3 naming what it returned.
A `LOG` row without a non-null `"t"` cannot enter TTC; the lane is then `TTC = NOT MEASURED` with
its reason, **never 0 and never imputed**. This is a hard constraint, measured:

```
# timestamped rows / total rows, per LOG block
ci-coverage 5/54 · devx-synthesis 4/24 · doc-etude 2/34 · facts 19/19 · session-adapters 3/15
TOTAL 33/146 timestamped
```

**Only 33 of 146 log rows carry a clock.** The TTC half of the claim is therefore *unmeasurable
from the existing record* — the 12 treatment lanes must log `"t"` (`stamp=observed`) or the −25 %
claim gets `NOT MEASURED`, and an unmeasurable claim is not a win.

**Who decides.** An **adjudicator lane named before the data** — `claim-kit-verbs` (builder) and
`trial` (player) are both barred. Proposed: `session-miner`, which already owns the log corpus.
Binding: it reads the 12 logs with the arm's printed `next` lines **stripped** (cannot tell a treated
lane from an untreated one); it publishes the per-lane `read_from`/`TTC` table *before* any
aggregate; its `routed` calls go to `evidence/trial/treatment.jsonl` with the command quoted, so a
reader disagrees with the rule, not the number.

## 2. Power — the experiment is too small, and saying so now is the point

N=12, baseline p = 0.25 (4/16). One-sided binomial, computed:

| bar | P(true under H0 p=0.25) | power at the pre-registered p=0.55 |
|---|---|---|
| ≥5/12 | 0.158 | 0.888 |
| ≥6/12 | 0.054 | 0.739 |
| **≥7/12** | **0.014** | **0.527** |
| ≥8/12 | 0.003 | 0.304 |

- **Detectable difference.** To hold false-positive ≤ 5 % *and* keep 80 % power at N=12, the true
  rate must be **p ≥ 0.656 — 2.62× the baseline**. A rise from 4/16 to 8/16 (p = 0.5) is **below**
  the detectable threshold: this design has ~30 % power against the very effect it pre-registered.
- **The risk of calling a coin-flip a win.** At the pre-registered target (≥8/16 ≈ 8/12) the
  false-positive risk is 0.3 % — *safe*. At the falsifier bar (6/16) it is **5.4 %**: the falsifier
  fires on pure noise about once in eighteen trials. So the two rules are asymmetric in the worst
  way: the *target* is nearly unreachable honestly (30 % power) and the *falsifier* is nearly
  triggerable by chance. Expect **"not falsified, not confirmed"** as the modal outcome — 6/12 has a
  95 % CI of [0.25, 0.75], which contains the baseline.
- **Consequence, stated before the data:** N=12 cannot settle this. The deliverable is the
  adjudicated `k of 12` with its CI and the TTC table — **not** a verdict. Settling the claim needs
  N ≥ 30 at p≈0.5; N=12 buys a robust *instrument*, not a robust *answer*.

## 3. Stopping rule — no peeking

1. **Fixed N = 12 consecutive lanes** that start after the arm is on their base. Not 12 convenient
   lanes; the count is by lane start time, and the roster is frozen when the first one starts.
2. **One look.** The adjudicator publishes once, at N=12. **No interim aggregation**, and no
   stopping early on a good or bad run. A trial that stops when it looks good cannot report a
   false-positive rate.
3. **Pre-emptions are counted, not hidden.** A lane that dies before its first move is `absent`,
   recorded, and does **not** count toward 12 — it extends the roster.
4. **Expiry:** 12 lanes **or 2027-01-15**, whichever comes first. At expiry the row posts whatever
   `k` it has, with N said out loud.
5. **The register is the stopping contract.** The row is written to `claims.jsonl` *now*; editing its
   `predicted`/`falsifier` after the first lane starts is the failure this file exists to prevent.

## 4. Confounders, named

| # | confounder | how it bites | control |
|---|---|---|---|
| 1 | **lane inherits a base without the arm** | the arm is on `land/batch2` only; 50 of 56 logged lanes sit on a base that does *not* contain `8cb82c817` (`git merge-base --is-ancestor`, 50 pre / 6 post). An untreated lane would read as a failure of the arm | before scoring, `git merge-base --is-ancestor 8cb82c817 <lane base>`; untreated lanes record `untreated` and do **not** count toward 12 |
| 2 | **documentation-only lanes** | no verb fits a doc claim; the arm prints **nothing** for a `README`-only claim (observed) so it cannot be routed | classify the claim's path class first; doc-class lanes are `not_applicable`, counted separately, excluded from both `k` and `N` |
| 3 | **`not_known` vs `not_needed`** | §10 `not_needed` is the **healthy** value (correct choice); `not_known` is a **briefing defect**. Reading both as "skipped the kit" inflates failure | score only the **first move**; §10 is reported beside it and never merged into `k` |
| 4 | **verbs print only when the target exists** — **FALSE as measured** | class comes from the path **extension**, not existence: a claim on the absent `evidence/trial/NOPE.md` still printed `make fact` + `make find` (wording adapted: *"does the path … still hold?"*). A lane can be shown a verb whose target is missing | record the exact `next` lines per lane; absent path ⇒ `target_absent`, a verb without a target is not a usable route |
| 5 | **the arm fires inside the claim kit** | `make lanes` *is* the vehicle; broad-routed credits it, so the treated lane can look routed by running the thing that shows it the verbs | never count `make lanes` as routed in the narrow primary |
| 6 | **live corpus drift** | 4/16 pinned vs 10/55 live (18.2 %); logs append (doc-etude 6 → 34 rows) | pin the control at 16; report drift separately |

## 5. Pre-registration

The register **exists on this base** (`claims.jsonl`, 10 rows, schema
`{id,lane,claim,predicted{effect,confidence},falsifier,owner,implements,written,expires,outcome}`),
so the brief's `NOT PRESENT (register unlanded)` does **not** apply. Row added by this lane:
`id = 2026-12-14-trial-routed-first-move`, `confidence 0.55`, `expires 2027-01-15`, owner `trial`,
with `predicted.effect` naming **both** baselines and the narrow one as primary.
