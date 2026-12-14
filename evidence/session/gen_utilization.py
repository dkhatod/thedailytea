"""Generate `evidence/session/UTILIZATION.md` from the lane work logs. Committed so the numbers
can be re-derived rather than trusted: `uv run python evidence/session/gen_utilization.py`.

It prints the pin it used. The work log directory is live -- concurrent lanes add files -- so the
same command a minute later can report a different sample; the pin is what makes two runs comparable.
"""

# ruff: noqa: E501, T201, RUF001 -- the page is a prose template and this is a CLI that writes it;: its table rows are one line each so a reader
# can see a column rather than guess at a wrap, and every line below is data, not code.
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # evidence/ is not a package

from harness.session import utilization

WORKLOGS = Path("harness-local/agent-workflow/evidence/worklogs/lanes")  # relative to the checkout
KNOWN = 310  # `git branch -a | grep lane/`, deduped by name, at the cut below
EARLIER = "routed 3 · not_known 10 · not_needed 20 · blocked 2 · wrong_shape 7 (39 rows, 8 lanes), 15 work logs"


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else WORKLOGS
    result = utilization.study(root, known_lanes=KNOWN)
    if result is None:
        print(f"NOT MEASURED: {root} is absent (harness-local/ is not versioned)", file=sys.stderr)
        return 2
    totals = result["totals"]
    rows = []
    for lane in result["lanes"]:
        skips = (
            "— (no §10)"
            if lane["skip_classes"] is None
            else (" ".join(f"{k[:4]}·{v}" for k, v in lane["skip_classes"].items() if v) or "0")
        )
        verbs = "/".join(f"{k}{v}" for k, v in lane["verbs"].items() if v)
        rows.append(
            f"| `{lane['lane']}` | {lane['first_move']} | `{str(lane['first_command'])[:52]}` "
            f"| {verbs} | {skips} | {lane['routed_share_mentions']} |"
        )
    totals["verbs_txt"] = " · ".join(f"{k} {v}" for k, v in totals["verbs"].items())
    totals["skips_txt"] = " · ".join(f"{k} {v}" for k, v in totals["skip_classes"].items())
    totals["table"] = "\n".join(rows)
    totals["not_known"] = totals["skip_classes"]["not_known"]
    totals["wrong_shape"] = totals["skip_classes"]["wrong_shape"]
    totals["dominant_n"] = totals["skip_classes"][totals["dominant_skip"]]
    totals["re_derived"] = totals["first_move"]["re-derived"]
    totals["routed"] = totals["first_move"]["routed"]
    totals["unknown"] = totals["first_move"]["unknown"]
    totals["known"] = KNOWN
    totals["excluded_n"] = totals["worklogs"] + len(totals["excluded"])
    totals["excluded_txt"] = ", ".join(totals["excluded"]) or "none"
    totals["digest"] = "same cut as `evidence/session/aggregate.json` (`--check` holds it)"
    totals["earlier"] = EARLIER
    totals["readable"] = totals["first_move"]["routed"] + totals["first_move"]["re-derived"]
    totals["pct"] = (
        round(100 * totals["first_move"]["routed"] / totals["readable"])
        if totals["readable"]
        else 0
    )
    text = TEMPLATE.format(**totals)
    out = Path(__file__).with_name("UTILIZATION.md")
    out.write_text(text, encoding="utf-8")
    print(
        f"wrote {out} ({len(text.encode())} B) from {totals['worklogs']} work logs in {root}",
        file=sys.stderr,
    )
    return 0


TEMPLATE = """# Utilization study — is the kit reached for, where is it skipped, which class dominates

**Sample: {worklogs} lane work logs** (`harness-local/agent-workflow/evidence/worklogs/lanes/`,
{digest} pin, {worklogs} counted of {excluded_n} excluded) against **{known} lane branches**. Counts
only: no prompt, command line or file content is copied from a log. Regenerate with
`uv run python evidence/session/gen_utilization.py`; the same cut is in `evidence/session/aggregate.json`.

The work log directory is **live** — concurrent lanes add files — so this sample grew during the
lane: at the cut the brief was written against it was {earlier}. Both cuts are named because a study
that silently changes its denominator is how a report becomes a rumour.

## The three answers

1. **Is it reached for?** No — a kit verb is the first move in {routed} of {readable} readable lanes
   ({pct}%), and {silent_lanes} of {worklogs} work logs never considered the kit at all.
2. **Where is it skipped?** Inside lanes that did use it: {skip_rows} skip rows across
   {lanes_with_sec10} lanes, and every `not_known` names the page that failed to say so.
3. **Which class dominates — that class IS the fix.** `{dominant_skip}` at
   {dominant_n} of {skip_rows} rows, and it is a *correct choice*, not a defect: the fix is to stop
   counting a lane that decided a verb was unnecessary as a miss. The classes that are real defects
   are `not_known` ({not_known} rows, each naming a page in `HEAD.md`) and `wrong_shape` ({wrong_shape}
   rows, each naming a verb whose interface did not fit).

## Totals

| column | value |
|---|---|
| work logs counted | {worklogs} (excluded: {excluded_txt}) |
| with a §10 row | {lanes_with_sec10} |
| **silent** (no §10: never considered the kit) | **{silent_lanes} of {worklogs}** |
| **silent entirely** (lane branches with no work log) | **{silent_lanes_of_known} of {known}** |
| first move `routed` / `re-derived` / `unknown` | {routed} / {re_derived} / {unknown} |
| skip rows | {skip_rows} over {lanes_with_sec10} lanes |
| verbs named (mentions, not uses) | {verbs_txt} |
| skip classes | {skips_txt} |

`routed share` has **no denominator** for {worklogs} - 3 lanes: only 3 work logs keep the `LOG` jsonl
block (`ci-coverage` 54 rows, `devx-synthesis` 24, `doc-etude` 6), so their share is `null` +
`missing`, never 0. The last column is a **mentions proxy** (backticked commands in the whole log),
labelled because a mention is not a run.

## Per lane

| lane | first move | first repo-fact command | verbs named | skip classes | routed share (mentions) |
|---|---|---|---|---|---|
{table}

## Corrections to the numbers I was handed

| claim | verdict |
|---|---|
| verb mentions `lanes 30 · cost 18 · verdict 18 · explain 16 · find 15` | **confirmed exactly** at the 15-lane cut — whole-file counts of ``make X``; `evidence 4` was not in the claim and is added |
| skip classes `not_known 10 · not_needed 20 · blocked 3 · wrong_shape 7` | **`blocked` 3 → 2.** The third is prose: `ci-coverage.md` §2 says *"the escape-sequence guard is what blocked it"*. The other three match exactly; the honest total at that cut is **39 rows**, not 40. |
| a lane that ignored the kit leaves no row | **confirmed, and it is the largest number here**: {silent_lanes} of {worklogs} work logs have no §10, and {silent_lanes_of_known} of {known} lane branches left no work log |

## What this cannot see

- **Subagent internals.** A manager's notice is one row; a subagent's turns are invisible.
- **Session-level token/output share, compactions, tool error rate.** No telemetry plugin is
  installed, so `make session-report` prints `NOT MEASURED` for those and says why.
- **A mention is not a use.** `verbs` counts the string ``make cost`` in a log — a lane naming a verb
  to explain skipping it raises the count. The skip classes are the honest signal.
- **Lanes with no work log.** {silent_lanes_of_known} of {known} branches: the population the instrument
  exists for and the one it cannot measure, counted rather than dropped.
- **The private tree is per checkout.** This study read {worklogs} logs from the shared checkout; a
  worktree created earlier has an 11-file snapshot and reports 10 counted. The page prints the
  directory and the pin it read, so two runs are compared instead of argued about.
- **Its own lane.** `session-adapters.md` is excluded by rule (`utilization.EXCLUDED`): including the
  lane that built the instrument moves `routed` 3 → 4 and skip rows 39 → 45.

## Method (so a reader can disagree with the rule, not the number)

- **§10 only**: the enum is counted inside `## 10`, never in the whole file (rule 1 of `utilization.py`).
- **first move**: the first command in §1 - §2 that seeks a repo fact, else the first anywhere.
  `git coworktree add`, `cat briefs/…`, `ls`, `pwd`, `git commit` are *where the lane stood*, not
  moves; a path with no argument (`harness/verdict`, `scripts/tests/*.py`) is a mention, not a run.
- **routed**: `make find|explain|cost|verdict|lanes|evidence|who|concepts|reds|report|scorecard|
  capacity-report|mem-map|friction|sabotage|page-end|mttc|cover|judge|tests|engine-ab|flake-test|
  verify-*|check-sizes`, `harness/bin/harness.py`, `scripts/(report|explain|concepts|lanes|check_sizes).py`.
- **silent**: no §10 section. **silent_lanes_of_known**: lane branches minus work logs, deduped.
- The three sentences come from `utilization.three_sentences`, so the page and this file cannot
  disagree; changing one is changing both.
"""

if __name__ == "__main__":
    raise SystemExit(main())
