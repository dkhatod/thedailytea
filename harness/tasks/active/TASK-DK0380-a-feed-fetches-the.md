---
id: TASK-DK0380
title: "A feed fetches the full story"
owner: "Dhruv Khatod"
branch: ""
base: "22da2f920107ed0c2edd9be9cf4dd9f1d61830d8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

When a feed item is an excerpt, the feed source fetches the linked page and extracts the full story (on by default, a per-source switch off), so BBC News and Ars Technica stories can be features instead of rundown rows.

## Non-goals

No headless browser. No paywall bypass. No change to the curated engine beyond the facts it already reads.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Owner, 16 Nov: on by default; BBC's and Ars's feeds carry only excerpts today (17 of 27 real RSS items).
- **Questions asked:** Default on or opt-in (owner: on). ADR shape, rate limits and robots policy go to the owner in the ADR.
- **Beyond the ask:** Suggest BBC News and Ars Technica as news sources where the sources card suggests sources; record each fetch outcome as a structured fact.
- **Raw material:** plugins/rss, app/plugins/feedparse.py (trafilatura already), the fetch layer (ctx.http, SSRF guard), the real corpus excerpts.
- **Method and tools:** One warm DeepSeek delegate (DK0374, facts and excerpts), ADR first, TDD with recorded pages.
- **Independent proof:** Recorded BBC and Ars pages extract to full bodies; a paywall and a robots refusal keep the excerpt; the facts no longer mark them excerpts.
- **Rewritten ask:** Make an excerpt feed print its stories in full, politely and safely.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** ingest stores whole stories; facts and the editor read them; the owner reads a paper of full articles.
- **Plausible failure:** a fetch that floods hosts, ignores robots, prints a paywall stub, or breaks a run on real characters.
- **Falsifier:** recorded pages for each refusal kind; a live capped smoke run; a real corpus day before and after the fetch.

## Plan
1. ADR-0091 (+ amendment 01), accepted by the owner.
2. SDK module fullstory.py + the rss plugin switch; facts state the outcome.
3. A real day before/after; the character sanitiser.

## Progress
- 2026-11-16: built by DK0374; owner accepted ADR-0091 and amendment 01; suggestions for news sources go to step 6.

## Recall
### 2026-11-16T15:40:43+00:00 plugins: INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- see commits 32eb39a3, c68a4bea, c1f1c0b7; ADR-0091 and amendment 01

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A feed entry that is only a summary is completed from the story it links to. | `uv run pytest -q backend/tests/test_plugin_fullstory.py` | 22 passed; live BBC feed: 33 items (was 0), 23 excerpts, 10 fetched, 23 capped | Two publishers measured live (BBC, HN); the extractor's quality elsewhere is unmeasured. |
| The fetch obeys robots.txt; a wall or a failure keeps the excerpt and says so. | `-k "robots or paywall or failed"` on the same file | passed: disallow, longer-path allow, one robots read per host, 404 is not a ban, a wall keeps the excerpt | No live robots refusal or paywall was seen; both are proven on recorded pages only. |
| One fetch per item version, and the fetched story survives later runs. | three consecutive live ingests of dk0368's sources | `rss feeds` stored `new 20`, then `new 0`, then `new 0`, the story re-applied from `ctx.state` | Not proved over time: state holds 200 stories per source and nothing has aged out yet. |
| On a real day the paper prints stories, not summaries. | `harness-local/corpus/real/fullstory-2026-11-16.json` → facts; `pytest -q test_curated_editor_corpus.py` | excerpts **3 → 0** on the 25 items both captures hold; 27 of 39 items carry a fetched story; the day features four 5–6 minute articles for 52 of 60 minutes | The *page* effect is unproven: both new days are refused over one glyph (U+21A9), so no page count exists for them. |
| An outcome the contract does not carry is never guessed at. | `pytest -q backend/tests/test_curated_facts.py -k story` | 3 passed (fetched, paywall, unknown → none) | Nothing printed on a page reads the fact yet; it is a record. |
| No text a fact states carries a character nobody can print. | `pytest -q backend/tests/test_curated_facts_corpus.py -k "nobody_can_print or html_entity"` | passed over every corpus day, incl. both 24 MB days; 8 raw payloads carried one and none survives | NFC and the ligature table are the only text changes made; a character the *face* lacks is out of scope by decision. |

### Artifacts (delta this round)

- `backend/app/curated/facts/clean.py` (`readable`, `prose`, `_UNREADABLE`, `_LOOK_ALIKE`, `_joins_emoji`).
- `backend/app/curated/facts/{body,build,pictures}.py` — every text field through `prose`, picture labels through `readable`.
- `backend/tests/test_curated_facts.py` (+5: controls, tab/newline control, NFC, emoji joiner, U+21A9 kept), `backend/tests/test_curated_facts_corpus.py` (+1 property).

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:** committed (32eb39a3, c68a4bea, c1f1c0b7); the page effect waits on the typeset glyph fallback.
- **Next action:** gate READY_FOR_REVIEW at a quiet tree; PR at cut-over.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
