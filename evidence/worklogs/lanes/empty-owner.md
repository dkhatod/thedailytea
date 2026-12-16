# lane/empty-owner — the three measures of "empty"

Branch `lane/empty-owner`, base `88b84959a`, worktree `/tmp/wt-eo`. Three commits.

## Where I started
`backend/tests/page_air.py` (the air instrument), `flow/pour_section.py` (the slack it records),
`flow/page_end_hole.py` (the ladder's hole) and `styles/magazine/art.json` (the critic's 0.2).
Composed the two measured nights in-process to see who names which page, instead of reading
`evidence/reds.jsonl`.

## Recon that paid
- Composing `day-2026-12-01-refetched` / `day-2026-11-30-refetched` and printing, per page, the
  sheet share, `Page.slack_px`, `Page.desk`, `run_ended` membership and the primitive roles
  (~200 s, twice). This refuted the brief's premise in one run: the orphan page is refused by the
  **desk** gate (`desk == ''`, a cross-desk rundown), not by a body-word gate.
- Calling `critic.rules.space.room` directly on the composed plan (~120 s). It already names
  p22/p29 and p30 `room.unexplained` with the slack px and the 220 px floor — so the orphan *is*
  classified today, by page and by slack. That changed the whole shape of the work.
- `check_sizes.py --budgets` grep: `backend/tests/test_curated_page_air.py` has a **budget of 118
  lines and is 83**, so the brief's "at exactly 118" confuses the budget with the size and the
  split it asks for was not needed.

## Recon that did not pay
- Reading `pour_section.py` end to end (~60 s): the fill trigger is a different question from the
  law and needed one paragraph, not a change.
- Looking for a reason-code registry (~90 s): codes are free-form, so a new code would not be
  refused — which is a reason to avoid adding one.

## What I could not find
- A producer that writes the page's own `finding` when its foot is unspent. The plan record still
  says `air: false`, `reasons: []`, `finding: null` for p29. Wiring it changes every composed plan.
- Any second invented frame height: `git grep -n '1056'` finds the air test's own negative proof,
  a font advance, a URL, a line count and the reds row's prose. No guard invents a height.

## Where I waited
Two full-night compositions twice (~100 s each run) and two pytest runs of ~98 s. Nothing hung.

## The one deletion I believe in
`AIR_SHARE` — a literal in a test module, with a docstring promising a style row that did not
exist. It is now `page.slack_max_share` in `magazine/words.json`, read by
`app/curated/flow/page_air.py::law_share`, and the test module keeps only fixture plumbing.

## For the next lane (three lines)
1. The plan record's silence is the remaining defect: `room.unexplained` names p29, the plan says
   nothing. A `Page.finding` in `fill_last_page` is the honest fix and needs the owner's call.
2. The law's floor and the pour's trigger are 43 px apart (177 vs 220 below the foot); p14 sits in
   the band. Moving either row is a one-line data change with a recorded consequence.
3. `page_end_hole.unserved` is the refusal as data; keep it if you fold the desk gate back.

## Estimates
- Brief's 50 minutes: not met, `evidenced` by the commit times (kickoff 0, first commit ~25 min,
  last ~95 min). The composition runs are the floor, not the reading.
- The 12-px/43-px band claim: `evidenced` (`reds.jsonl` p14 208 px, floor 220, law 177).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-15T19:49:17-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git grep -n '1056'", "exit": 0, "why": "searched for a second invented frame height: only the air test's negative proof"}
```
