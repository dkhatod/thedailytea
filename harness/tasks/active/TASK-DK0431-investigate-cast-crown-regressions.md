---
id: TASK-DK0431
title: "Investigate cast crown regressions"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal
Distinguish a reader-visible cast regression from a stale baseline with controlled evidence.

## Non-goals
Do not modify code, fixtures, expectations, user data, or commit.

## Definition
- **Assumptions and readings:** TASK-DK0428 reports two failures without attribution. HEAD is a comparison base, not necessarily the only intended state.
- **Questions asked:** None needed; the owner specified investigation and read-only boundaries.
- **Beyond the ask:** Explain output differences and uncertainty before recommending any expectation change.
- **Raw material:** The live corpus, test assertions, actual page plans, git base and dirty diff.
- **Method and tools:** Run the same tests and structural probes in an isolated temporary baseline. Trace changes without altering the tree.
- **Independent proof:** Same-input base and current observations and structural rhythm measurements distinguish hypotheses.
- **Rewritten ask:** Reproduce both failures and compare the same live input and reader output with a safe base. Explain cause and proof limits without changing product code.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The reader receives a page plan with a legible entry and no avoidable cast of equals.
- **Plausible failure:** Stale page numbers or an intended reflow can look like regression; changed intermediate output can hide reader-visible loss.
- **Falsifier:** Compare identities, order, cast pages, crown findings and output geometry on the same corpus. A baseline pass alone does not prove regression.
- **Classes:** stale record, plan not output, order and continuity, silent omission.

## Plan
1. Reproduce both failures and inspect input and diff.
2. Compare a safe isolated HEAD baseline on identical corpus and environment.
3. Trace cause and report structural consequences, limits and recommendation.

## Progress
- **Correction:** The earlier baseline claim is invalid. The shared editable venv imported the dirty `app`, not the archived app. The previous claims that both tests fail on HEAD and that structures match are withdrawn.
- Repeated the tests and structural comparison with an explicit backend path, checks before and after pytest, and checks at each test setup. The archived HEAD passes both tests; the current tree fails both.

### Controlled follow-up
- Used the two explicitly selected backend paths. Each process asserted the real paths of its imported app, book, review, styles and flow modules. The archived process produced old facts; the current process produced current facts and ran all compositions. Both used the same corpus. The old facts were validated by the current contract after changing only `schema_version` metadata to `2`; no v2 compatibility conversion ran. The editorial plan hash had already matched after schema normalization.
- The matrix crossed old/new paper style, old/new facts and old/new short-column behavior. `old-short` is a reversible no-op of `PageFiller._leaves_a_column_short`, not an assertion that all old flow code was restored. Crown was separately disabled and enabled. Each of the eight combinations printed all 52 planned item IDs; this does not prove all words or images were preserved.

| Style | Facts | Short-column | Crown off: pages / cast / contested | Crown on: pages / cast / contested / crown findings |
|---|---|---|---|---|
| old or new | old | old-short or new | 13 / 7 / (11,12) | 13 / 7 / (11,12) / 0 |
| old or new | new | old-short or new | 12 / 7 / (11,12) | 13 / none / (7,8), (9,10), (11,12) / 1 |

- Old versus new facts differed for 107 of 322 items. Disabling the new `is_source_chrome_picture` call in all three producer modules made all 322 current facts match the old facts after schema normalization and restored the old matrix. Selective interventions show that disabling the call in `facts.build` alone restores cast 7 and no crown; disabling it only in `facts.body` or `facts.pictures` does not. The 52 selected IDs had 13 recorded `source_chrome` edits before that build intervention. This establishes the top-level picture refusal as the relevant producer change for this live outcome, not that each edit was editorially correct. `facts/build.py:66,179-180` rejects the picture; lines 80-88 may promote a body picture. The classifier is at `facts/pictures.py:134-156`; the crown search consumes the resulting composition and cast measurement at `flow/arrange.py:291-320`.
- Frozen-front experiment used the test's **non-refetched** live day and exact front serialization, without a judge. It is not the refetched live case above. With either short-column setting, the results were:

| Paper style | Facts | a4 pages / hash | phone pages / hash |
|---|---|---|---|
| old | old | 16 / `d7b0d7d62609bf38` | 28 / `4b99fa9866ae4803` |
| old | new | 15 / `6098c8e5105cb86e` | 22 / `d2ab3f73621133df` |
| new | old | 16 / `032b9d107880f60b` | 28 / `fc410da289d195b9` |
| new | new | 15 / `a2f07141e405ec2d` | 22 / `297b16a9831874a8` |

- Independent single-type restoration showed that restoring only old `types.folio` in the new paper style returned the two new-facts front hashes to `6098c8e5105cb86e` and `d2ab3f73621133df`; restoring any one of the other five changed type entries did not change the new hashes. The changed folio size and line height are at `styles/magazine/paper.json:343-346`. Front comparison also found geometry changes and, on phone, folio text changes; page references can reflow. Thus the exact frozen hash has independent style and facts causes. This samples only the live day, not all eight frozen combinations.
- Failure capture `a069f823-9964-4999-ba90-2047e2f80cda`; lesson capture `13d6272f-dc0c-4bd6-a408-40443a8ce59b`. The first attempted follow-up failed before running because `python` was not on PATH; an unrelated lookup lacked `rg`. Neither was evidence.

## Recall
### 2026-11-19T22:18:48+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- Follow-up probes `/tmp/dk0431-matrix.py`, `/tmp/dk0431-nochrome.py`, `/tmp/dk0431-mechanism.py`, `/tmp/dk0431-front-diff.py`, `/tmp/dk0431-style-fields.py`; output `/tmp/dk0431-matrix.log`, `/tmp/dk0431-nochrome.log`, `/tmp/dk0431-part-*.log`, `/tmp/dk0431-style-fields.log`. The private old-facts transfer `/tmp/dk0431-facts-old.json` is mode 0600 and must not be published.
- Base `e9bf68e990be6b0124e539322d0868b6530e3add`, archive `/tmp/dk0431-baseline.rhTZOe` (canonical `/private/tmp/dk0431-baseline.rhTZOe`); current `/Users/dkat/Documents/cs/thedailytea`.
- Probe `/tmp/dk0431-corrected-probe.py`; test logs `/tmp/dk0431-corrected-baseline.log` and `/tmp/dk0431-corrected-current.log`; structural logs `/tmp/dk0431-structure-baseline.log` and `/tmp/dk0431-structure-current.log`. The probe was subsequently corrected to hash `type`, `w_px`, and `h_px` rather than nonexistent fields; test invocations did not change.
- Both corpus paths resolve to `/Users/dkat/Documents/cs/thedailytea/harness-local/corpus/refetched`; the archive uses a symlink. `live-2026-11-16-refetched.json` SHA-256 `e9a399e11cfbd25befd64be808fe3debd61043b0af69b92c6e0136f228ea1f88` in both. The logs also record all six style file hashes and fixture paths and hashes.
- Fixture facts SHA-256 `ed49bdfd50bd231a28a2cad0ee96592975e386cefce1031f8ef61113b3554dec`; fixture editions `f330bc93dc8ff5203176abf83cd91816d6113104164e3a1d44c263736630d815`, identical in both trees. These files are located but are not claimed to be the live corpus.
- The archive style `paper.json` hash is `bf55bc809d1ae9d32ecfa5bc39881ae9f7c8dd9f1f58900bb1276d28d5ea78d6`; current `7265ec584db47ecada68c23ebcb261b1239e3e9b7acba495b43bba88cb1fc308`. Paper typography changed, and blocks, rules and words also have changed file hashes; the diff shows schema version changes in those three.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Tests differ against the true archive | Run the command below; the plugin asserts test module and book paths on each setup | Archive: 2 passed. Current: 2 failed at lines 139 and 178. The current finding crowns news page 7 and cast_pages is empty. | The correct product behavior, or which individual edit caused the difference. |
| The compared live inputs are not identical after processing | 322 facts and plan, serialized as sorted compact JSON, recursively excluding schema_version, SHA-256 | Archive facts `6112ed56cafe4f2ba4a5d3d571daacf443f8724822c5d98edc30909744ef32df`; current `6fdf64a6093fefd2e45fae3273d0bbec35117028f6fe75906ff4c2e1d572125f`. Plan matches `5e057d8cd03aba9059c0e91c0faf09483ff02aaa393400c7b9b3aa3ca3e21bf9`. | Exact fact fields responsible for reflow, and causal attribution. |
| Crown behavior and structures differ | Compose on each tree with crown enabled and disabled. SHA-256 hashes of ordered primitive type, role, item_id, x_px, y_px, w_px, h_px are in structural logs. | Archive: crown off/on both 13 pages, cast (7,), no crowned finding. Current: crown off 12 pages, cast (7,); on 13 pages, no cast, crowned news p7; spread (7,8) becomes contested. For crown on, page 1 hashes `a5abc2efd5ab7ebf8e6b5b5d75b3ce66ac864e6cfb7c4e3d976e44b827881bb7` vs `aff9e139d7a7c8efb1d4b81a523afcce4228a0a8c5abcd43018c822f7be89be4`; page 2 `fd6761fc7502e9851be71934f2df421d3e3ec3e1abae8502de299c03bee02910` vs `c071ae607f10149a1710de51d2ef26cbc2a20723ce1e9c0defcb129e15dd3796`. | Text and visual quality, full model equality, or the change in isolation responsible for the crown. |

## Verification
The follow-up producer and matrix commands were:

```sh
TREE=/tmp/dk0431-baseline.rhTZOe
cd "$TREE" && env PYTHONPATH="$TREE/backend" PROBE_ROOT="$TREE" DUMP=old PYTHONDONTWRITEBYTECODE=1 /Users/dkat/Documents/cs/thedailytea/.venv/bin/python /tmp/dk0431-matrix.py
TREE=/Users/dkat/Documents/cs/thedailytea
cd "$TREE" && env PYTHONPATH="$TREE/backend" PROBE_ROOT="$TREE" PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /tmp/dk0431-matrix.py
```

The same Python and corpus were used in both runs. Exact earlier test command, once for each tree:

```sh
TREE=/tmp/dk0431-baseline.rhTZOe # or /Users/dkat/Documents/cs/thedailytea
cd "$TREE"
env PYTHONPATH="$TREE/backend" PROBE_ROOT="$TREE" PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /Users/dkat/Documents/cs/thedailytea/.venv/bin/python /tmp/dk0431-corrected-probe.py
```

The script calls `pytest.main` with `-c /dev/null -p pytest_asyncio.plugin -p no:cacheprovider --import-mode=importlib -s -q --tb=short` and both exact test node IDs in `backend/tests/test_curated_cast.py`. It imports and asserts `app`, `book`, `review`, `styles`, `tests`, the test module, and critic fixture originate in the selected backend before pytest and after it; the setup hook checks the actual collected module and `book` during both tests. It resolves and hashes style fragments, fixture JSONs and the live corpus before execution. Structural-only runs used the same command with `SKIP_TESTS=1` after correcting hash field names. Two preliminary pytest invocations stopped before collection because strict config referenced disabled plugins; these were not test results. No full gate ran.

## Blockers
- The controlled interventions isolate a producer branch, but do not establish whether its picture refusals are correct or whether a contested crown is acceptable. Do not call the pin stale or rebaseline it before editorial review.
- No browser render or visual review was performed. Item-ID presence cannot detect omitted body copy or wrongly removed pictures. Review the selected `source_chrome` removals and rendered crowned spread before an editorial decision. Structural hashes cover only stated primitive fields.
- The requested systematic-debugging skill file is absent from `.agents/skills/systematic-debugging/SKILL.md` and from the archive. Evidence-discipline and be-ambitious were read.
- Full verification and review gate were not run. The tree is concurrently dirty.

## Terminal Status
- **Current state:** The former clean-HEAD conclusion is withdrawn. The current live crown difference is causally linked to top-level source-chrome picture refusal. Live frozen fronts have independent source-facts and folio-style causes. Quality and full-content preservation remain open; no baseline change is authorized by these probes.
- **Next action:** Review the 13 selected source-chrome edits and the rendered crown-on spread for editorial correctness and retained content; decide whether behavior or the expectations should change only after that review.
- **PR:** none requested.
- **Merge commit:** none.
