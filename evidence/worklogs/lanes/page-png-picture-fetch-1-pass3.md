# page-png-picture-fetch-1-pass3 — work log

**Wall clock:** 2026-12-19T19:02:00-05:00 → ~19:30-05:00 (~28 min)   **Commands:** 20   **Guarded seconds:** ~45 s
**Tip at start:** bb911359813cc595af396e1aa32a87117fa1a451   **Tip at end:** 4338b4a72 (code+tests+docs+worklog+derived+walls tree; the final worklog/STATE/context-map receipt commit follows it and the report names the final sha)   **Files touched:** picture_fetch.py, new hardening test file, docs, lane worklogs/STATE, derived context-map/report/tip_stamps/walls as rederive writes

## LOG

```jsonl
{"t": "2026-12-19T19:02:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/page-png-picture-fetch-1-pass3 /tmp/wt-pic1p3 lane/page-png-picture-fetch-1-pass2", "exit": 0, "why": "worktree at bb9113598"}
{"t": "2026-12-19T19:10:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch_hardening.py -q -m 'not slow'", "exit": 1, "why": "red first: 8 failed, 2 passed (unicode hosts crashed/loopback, truncated SVG fetched=1, PIL ImportError accepted)"}
{"t": "2026-12-19T19:12:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch_hardening.py scripts/edition_reel/tests/test_picture_fetch.py -q -m 'not slow'", "exit": 0, "why": "after fixes: 39 passed, 2 deselected"}
{"t": "2026-12-19T19:14:00-05:00", "stamp": "observed", "cmd": "mutation A: revert Unicode/numeric guards; pytest hardening -m 'not slow'", "exit": 1, "why": "6 failed, 4 passed; restored"}
{"t": "2026-12-19T19:14:00-05:00", "stamp": "observed", "cmd": "mutation B: revert numeric length bounds; pytest malformed/mixed", "exit": 1, "why": "2 failed, 4 passed, 4 deselected; restored"}
{"t": "2026-12-19T19:14:00-05:00", "stamp": "observed", "cmd": "mutation C: SVG magic-only accept; pytest hardening", "exit": 1, "why": "1 failed, 9 passed (truncated SVG cached); restored"}
{"t": "2026-12-19T19:14:00-05:00", "stamp": "observed", "cmd": "mutation D: PIL ImportError return True; pytest hardening", "exit": 1, "why": "1 failed, 9 passed; restored"}
{"t": "2026-12-19T19:18:00-05:00", "stamp": "observed", "cmd": "make verify-static-delta BASE=bb9113598; check_comments; check_sizes", "exit": 0, "why": "after S314 noqa placement + ruff format: PASS 0/0/0; comments 0; sizes 0 over (694/700 + new 140-line test)"}
{"t": "2026-12-19T19:20:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py scripts/edition_reel/tests/test_picture_fetch_hardening.py -q", "exit": 0, "why": "41 passed in 12.89 s including both slow real-reader nodes (node_modules symlink added)"}
{"t": null, "stamp": "none", "cmd": "git merge-tree --write-tree --name-only HEAD <ref>", "exit": 1, "why": "trial conflicts match review: floor 0; land-79/watching/band 7 state/derived; slow/inventory/debloat 3; ledger/more-source 6"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=bb9113598", "exit": 0, "why": "scoped static green; see final report"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=bb9113598", "exit": 0, "why": "final receipt in report and section 11"}
```

## 1. Where I started, and why there

Read the pass3 brief, docs/harness/HEAD.md, the pass2 review JSON (2 blockers + 3 followups), be-ambitious, the pass2 worklog/STATE, and `picture_fetch.py` / its tests. Reproduced both blockers red-first on the passive tree before editing: `validate_url('http://①②⑦.0.0.1/x')` and `fetch_missing([...])` raised `ValueError` in `_ipv4_number`; fullwidth and Arabic-Indic digit hosts resolved through IDNA to `loopback`; a 5000-digit ASCII host exceeded Python's int conversion limit; a `b"<svg"` body with `image/svg+xml` returned `fetched=1` and wrote `<hash>.svg`; and `PIL` ImportError returned `True`. Red run: 8 failed, 2 passed in 2.79 s.

## 2. The recon that paid, and the recon that did not

- Paid: reading `_numeric_label`, `_ipv4_number`, `_literal_ip` and `validate_url` showed `str.isdigit()` and `int(label, 10)` disagree on Unicode digits, and that Python's IDNA codec maps circled/superscript/fullwidth digits to ASCII numbers (e.g. `①②⑦` -> `127`), so fixing only `.isdigit()` would still let non-ASCII hosts reach DNS as numeric or punycode. Refusing non-ASCII hosts before IDNA/DNS plus ASCII-only digit checks and length bounds closes both the crash and the mapping path.
- Paid: running `static_delta` immediately after the first edit caught ruff `S314` on `ET.fromstring` and `RUF100` from a misplaced `noqa`; moving `# noqa: S314` to the parse line and `ruff format` made static_delta 0 introduced.
- Paid: checking `node_modules` in the new worktree: the symlink was not carried, so the two slow reader tests initially skipped; linking `/tmp/wt-pic1/frontend/node_modules` ran them (41 passed, 0 skipped).
- Did not pay: trusting `git merge-tree --name-only` output parsing by `awk NF`; it counted `Auto-merging` lines as conflicts. Re-parsing only `CONFLICT ... in <path>` matched the review's 7/3/6 conflict sets.

## 3. Decisions, and what decided them

- Host policy: numeric labels accept ASCII digits only and bounded lengths (decimal <=10, octal label <=12, hex <=8 digits) so `int()` cannot raise even for huge labels; any non-ASCII host returns named `invalid-url` before IDNA/DNS, because IDNA maps Unicode digit labels to ASCII numbers and no safe numeric equivalence exists here. ASCII loopback/private canonicalization, any-resolved-address refusal, redirect revalidation and connect pinning from pass2 are unchanged.
- Batch semantics unchanged: `fetch_missing` validates each URL independently, records one `FetchFailure(id, "invalid-url")` per bad URL and continues fetching valid ones; a mixed batch proves valid fetched + invalid counted, no cache entry for invalid.
- Byte policy: SVG is validated structurally with ElementTree after rejecting `<!DOCTYPE`/`<!ENTITY` and over-`DEFAULT_MAX_BYTES` bodies, requiring a well-formed complete document whose root tag is `svg` (no namespace or SVG namespace). Truncated `<svg` fails `invalid-image` and is never written; valid minimal SVG caches as `.svg`. Raster validation still requires magic kind match plus Pillow `verify()`; if `PIL` cannot import, `_valid_image` returns `False` (fails closed as `invalid-image`), never `True`.
- Test placement: `test_picture_fetch_hardening.py` is a new 140-line file because `test_picture_fetch.py` was already 665/700 and budgets may only be lowered, never raised; no `size_budgets.json` change.
- Docs state exact behavior in `docs/composition-engine-operating.md` and `scripts/edition_reel/README.md`: SVG structural parse/no-DOCTYPE/ENTITY/root/cap, PIL missing fails closed, non-ASCII/malformed numeric hosts `invalid-url`, and `invalid-url` in the cause list.

## 4. Dead ends, with their price

- First SVG edit put `# noqa: S314` on the `import xml.etree.ElementTree` line; `static_delta` reported the unused noqa (RUF100) and the real `S314` on `ET.fromstring` (~20 s).
- First `git merge-tree --name-only` tally used `awk 'NR>1 && NF'`, which included `Auto-merging` lines and overcounted every ref (~1 min); the corrected sed extracted 7/3/6 conflict files exactly. No product conflict in any ref.
- Existing pass2 test file 665/700 had only 35 lines of headroom; adding the hardening tests there would have exceeded the ceiling, so a new file was the reversible split instead of compressing tests.

## 5. What I could not find

No live unavailable URL was fetched in pass3; checks used loopback stubs and the real SvelteKit reader with the frontend fixture. The reviewer's followup that neither page error-capture path is individually forced remains true: the slow corrupt-cache test passes with only settle `noteImage` disabled (init error listener catches), passes with only the init listener disabled (settle `naturalWidth===0` catches), and fails only when both are disabled (1 failed, 30 passed). I corrected the pass2 worklog wording rather than adding a forced-removal product test; a test that makes the reader remove an `img` before settle is still absent. Also no live iconv/IDNA corpus URL test exists; the policy is deliberately refuse non-ASCII hosts.

## 6. Where I waited

No >= 30 s waits in pass3. Owning full test run took 12.89 s (41 passed); fast subset 9.25 s; red run 2.79 s; mutations each 0.56-1.62 s. Shared Vite was not started by these tests except the two real-reader slow nodes; node_modules symlink and corpus were present.

## 7. What I would delete, and what I would keep

Delete the notion that `str.isdigit()` and `int()` agree on user input, and that a content-type/magic sniff proves a complete SVG. Keep the single `_address_refusal` policy, the explicit non-ASCII/IDNA refusal boundary, bounded numeric parsing, structural SVG validation with DTD/ENTITY refusal, and fail-closed Pillow import.

## 8. What I would tell the next lane, in three lines

1. Treat every URL host as untrusted bytes before IDNA/DNS: allow ASCII digits only, bound label length, refuse non-ASCII hosts as `invalid-url`; never let `int()` or `getaddrinfo` decide a malformed host.
2. Validate every image kind structurally before writing cache: SVG needs a complete XML document with an `svg` root and no DOCTYPE/ENTITY; missing Pillow must reject rasters, not accept them.
3. Keep hardening tests in `test_picture_fetch_hardening.py` (41 owning nodes incl both slow real-reader nodes when `frontend/node_modules` is linked) and run all four mutations if touching host parsing or `_valid_image`.

## 9. Honest numbers

- Owning tests: 41 passed, 0 failed, 0 skipped in 12.89 s (29 fast + 2 slow pass2 nodes + 10 new hardening nodes); fast subset 39 passed in 9.25 s; red-first 8 failed / 2 passed in 2.79 s. `evidenced` by pytest rows/LOG.
- Mutations: revert Unicode/numeric guard 6 failed/4 passed; revert length bounds 2 failed/4 passed/4 deselected; SVG magic-only 1 failed/9 passed; PIL ImportError fail-open 1 failed/9 passed; all restored with git checkout clean. `evidenced` by LOG.
- Static: `make verify-static-delta BASE=bb9113598` PASS 0 introduced, 0 pre-existing, 0 fixed (ruff/format/pyrefly/sizes); sizes 0 over (picture_fetch 694/700, new test 140 lines under default 700; size_budgets.json unchanged); comments 0 unmarked. `evidenced` by commands in section 11.
- Diff: pass3 commits on top of bb9113598 change only `scripts/edition_reel/picture_fetch.py`, new `scripts/edition_reel/tests/test_picture_fetch_hardening.py`, two docs, lane worklogs/STATE, and derived state/report/stamps/context-map; 0 files under `backend/app`, `frontend`, or `plugins/` (no product code). `evidenced` by git diff stat.
- Time cost: two blockers and followup docs dominated; no benchmark claimed. `unevidenced`.

## 10. Tools I did not use, and why

- `make find`: `not_known` — located files by brief paths and grep.
- `make explain`: `not_used` — read source and checks directly.
- `make cost`: `not_run` — no heavy suite started.
- `make verdict`: `not_run` — no merge/push; lane report names checks.
- `make lanes`: `not_used` — single dedicated worktree.

## Ambition and reframe

**Goal beyond the goal (Altitude):** a fetching evidence tool must treat every host string and every served byte as adversarial until a named refusal or structural proof exists, so a malformed input becomes a counted cause (not a traceback, not a cached broken file) and the run still completes for valid peers. **Types that fit:** Altitude and Depth; Range skipped as a narrow two-blocker hardening whose borrowed methods (SSRF host canonicalization, XML DTD/entity refusal, decoder fail-closed, mutation falsification) are already used in the prior lane. **Altitude ladder:** rung 1 would add a try/except around `int()` and a size check on SVG; rung 2 (reached) makes host parsing total (ASCII-only digits, length bounds, non-ASCII refusal before IDNA/DNS), batch-continuing named causes, and byte validation structural for SVG plus fail-closed Pillow, with red-first tests, four mutation proofs, and independent real-reader/mutation judges. **Depth:** worked from the exact reviewer falsifiers and raw Python/IDNA behavior, found the 5000-digit int-limit crash and the fullwidth/Arabic-Indic IDNA mapping as adjacent malformed-host cases, and verified the slow real-reader tests and mutations independently. **Range:** borrowed from SSRF egress parsing (canonicalize before resolve, refuse ambiguity), XML security (reject DTD/entity before parse, require complete root), and evidence discipline (named causes, no cache side effects on refusal). **Reframe:** the defect is not "missing a `try/except`" but **partial total functions at trust boundaries**: `validate_url` promised a named cause yet could raise or delegate a malformed host to IDNA; `_valid_image` promised decode proof yet accepted an unparsed SVG or an unavailable dependency. The fix makes refusal total and proves the boundary with mutations; it does not expand product scope. **Honest limits:** no product code, no live dead/404/IDN fetch day, no forced reader-removal test for one page capture path, and budgets were kept (new file split) rather than raised.

## 11. Checks

- `make verify-static-changed BASE=bb9113598`: green for 3 changed python files (`picture_fetch.py`, `test_picture_fetch_hardening.py`, derived `test_check_sizes_write_tree.py`); 20 duplication/explain tests passed in 3.91 s; ruff/format/pyrefly/sizes/doc sweeps/context-map/vocabulary/citations green; comments 0 unmarked.
- `make verify-changed BASE=bb9113598`: green at 4338b4a72 — 105 passed, 0 failed, 0 error, 0 deselected, 0 skipped; static 10.0 s + tests 61.7 s = 74.2 s; selected 10 of 885 test files (including both changed test files); base given by --base. An earlier run at 5a62a7d22 was also green 105/74.8 s.
- `make verify-static-delta BASE=bb9113598`: PASS (0 introduced/0 pre-existing/0 fixed).
- `uv run python scripts/check_sizes.py --changed --base bb9113598`: 0 over budget, 0 over ceiling; picture_fetch 694/700, new hardening test 140/700-default.
- `uv run python scripts/check_comments.py --changed bb9113598`: 0 unmarked comments added.
- `uv run harness/bin/harness.py check --fail-on-seam --base bb9113598`: no seam touches detected (doc-change gate only).
- `uv run python scripts/rederive.py`: clean at 5a62a7d22, every pin matches; size-pin write-tree pin updated for the new test file (size_budgets.json unchanged, no budget raised); report unchanged; walls refreshed 2 of 4 at c305240f0 (parameter-proofs 46.1 s green, scenarios 5.8 s green) and 0 of 4 stale at 5a62a7d22.
- `make log-lint`: enforced 236 tracked logs, 0 red after opener row corrected to exact `lane start`.
- `make tip-audit`: 96/97 pass, sole red = stale lander suite receipt `evidence/suite_green.json` read at f3dab3b70fdc; 0 of 4 walls STALE at 5a62a7d22 (sabotage 6be76d140, parameter-proofs c305240f0, scenarios c305240f0, parity 7e9e6a090).
- Trial merge/order note for lander: subject is clean against `origin/land/final5` 746ebe584 (floor ancestor). Against land/land-79 0d2fa215b, lane/watching-native-title-1 46893505f, its pass2 16b2cecfc, lane/curated-band-fixture-once-1 b47e3955e, its pass2 54ecb585c, lane/curated-band-gap-fill-1 8b1dc68e7: 7 conflicts (STATE.md, evidence/context-map.json, harness/report/report.html, harness/report/report.md, scripts/reachable_pins.json, scripts/tests/test_check_sizes_write_tree.py, scripts/tip_stamps.json). Against slow-test-timeout-policy-1-pass6 f4a697374, scripts-inventory-last-change-1 70811c83d, debloat-batch-b-1-pass3 09eee24ed: 3 (STATE.md, evidence/context-map.json, scripts/tip_stamps.json). Against landing-obligation-ledger-1-pass5 585ccabee and curated-more-source-truth-1-pass4 ca2d7d2d0: 6 (STATE.md, context-map.json, report.html, report.md, test_check_sizes_write_tree.py, tip_stamps.json). Zero backend/app/frontend files. Recommended lander order: merge after floor/land-79 and watching/band; take both sides for scripts/size_budgets.json when present; run scripts/size_pins.py --write, scripts/rederive.py, context_map.py --write last; re-read/re-sign walls at merged tip; write lander STATE.md; run land-suite receipt.
- No merge/push; review queued as `page-png-picture-fetch-1-pass3`.
