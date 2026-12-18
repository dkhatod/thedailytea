# docs-scrub-pre-existing-1 — work log

**Wall clock:** 2026-12-17T21:52:48-05:00 → (closed)   **Commands:** 15   **Guarded seconds:** ~330
**Tip at start:** dc03238a2   **Tip at end:** 2900d9647   **Files touched:** 8

## LOG

```jsonl
{"t": "2026-12-17T21:52:48-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/docs-scrub-pre-existing-1 /tmp/wt-dsp1 origin/land/final5", "exit": 0, "why": "worktree at floor dc03238a2; read brief, HEAD.md, scrub.py, test_scrub.py"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py scrub", "exit": 1, "why": "floor had 2 findings: STATE.md:10 home path and harness/report/test-taxonomy-queue.json:2689 synthetic fixture email in a nodeid"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=dc03238a2", "exit": 1, "why": "first shape put the exemption in scrub.py and tests in test_scrub.py, reddening both 120/120 and 184/184 budgets"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_scrub.py harness/tests/test_scrub_reserved.py -q", "exit": 0, "why": "12 passed after moving the exemption to emails.py and tests to test_scrub_reserved.py"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base dc03238a2", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins unchanged; scenarios wall re-read 6.4 s / 49 cases green; tip_stamps.json refreshed"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=\"--require-tip\"", "exit": 2, "why": "81/82 pass, 1 red: suite_green.json stale at this tree (land-suite prohibited in lane)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=dc03238a2", "exit": 0, "why": "PASS: 0 introduced across ruff, format, pyrefly, sizes"}
{"t": null, "stamp": "none", "cmd": "make verify-docs BASE=dc03238a2", "exit": 2, "why": "seam+scrub+citations+ADR+harness-docs+vocab green; pytest 1116 passed, 1 skipped, 1 pre-existing product-fact pin red (PREEXISTING-ISSUES row 13)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "worklog edit is a census consumer: tip-audit records 91->92, total 141->142; projection doc re-quoted; sabotage wall then re-read 174.1 s, 59/59 guards bit; stamps committed"}
```

## 1. Where I started, and why there

At floor `origin/land/final5` = `dc03238a2`, `uv run harness/bin/harness.py scrub` reported
two findings, not the six the reviews named: the six worklog/test home paths were already
reworded by `f0da5bcfe` (merged at `010f12993`). The live two were `STATE.md:10` (a personal
home path in an otherwise relative study-data location) and
`harness/report/test-taxonomy-queue.json:2689` (a pytest nodeid quoting a synthetic bad-email
fixture).

## 2. The recon that paid, and the recon that did not

`git log --oneline -- harness/bin/scrub.py` and `--grep=scrub` found the earlier six-finding
repair and its reasoning, so I did not re-touch already-clean worklogs. Grepping
`test_bad_emails_are_rejected` found the fixture in `backend/tests/test_signup_rules.py`
builds the address by concatenation (`a@` + `b` * 250 + `.com`), which is why the source never
matched and only the generated report did.

## 3. Decisions, and what decided them

- `STATE.md:10` is a filesystem path, not content: redact the absolute prefix and keep the
  repo-relative `harness-local/...` location.
- The report's address is a deliberately invalid test fixture, not a person: add `non_identifying`
  to `harness/bin/emails.py` (its owner: which address shapes cannot identify) with a narrow
  `REPEATED_LABEL` exemption (one-letter local part, one repeated domain character, at least 16
  repeats) and a reason comment. `scrub.py` calls it on the existing email line, staying at its
  120/120 budget; the positive and near-miss tests join `harness/tests/test_scrub_reserved.py`. A
  real address has a varied local part or domain.

## 4. Dead ends, with their price

Considered changing the fixture in `test_signup_rules.py` to a reserved domain, but the committed
taxonomy queue embeds the exact nodeid and its tests/pins read that artefact; regenerating it
would touch generated counts unrelated to the scrub red. The narrow allowlist is reversible and
changes no test data.

A first shape put the regex and both tests in `harness/bin/scrub.py` and
`harness/tests/test_scrub.py`; both sat exactly on their recorded budgets (120 and 184) and
`make check-sizes-changed BASE=dc03238a2` reddened on both. Moved the address-shape decision to
`emails.py` and the tests to `test_scrub_reserved.py`; no ceiling raised, no code compressed.

## 5. What I could not find

No other tracked file matched scrub's patterns at the floor; no personal identifiers were found
in `scripts/tests/test_arm_trace.py` (already reworded to `~/...`). `make verify-docs` reaches
pytest and stops on `test_product_facts.py::test_the_product_fact_count_only_falls` (pin 48 vs
measured 47 in `harness/core`); base dc03238a2 reproduces 47, matching `PREEXISTING-ISSUES` row 13
(owned by `base-reds-3`), so I did not move that pin.

## 6. Where I waited

Nothing waited on a long run; scrub and the focused scrub tests are under a few seconds.

## 7. What I would delete, and what I would keep

Nothing deleted. Keep the address-shape decision in `emails.py` beside the reserved-domain rule,
so the next generated-report false positive has a precedent. The worklog itself moved a census
count (`tip-audit` records 91 -> 92, total 141 -> 142) and re-read two walls (scenarios and
sabotage) at their new inputs; that cost is recorded, not hidden.

## 8. What I would tell the next lane, in three lines

- Run `uv run harness/bin/harness.py scrub` before trusting a review's finding count; the floor moved.
- A generated report can embed a test parameter even when the test source is split by concatenation.
- Redact personal paths; allowlist only the synthetic fixture shape with a comment and near-miss test.

## 10. Tools I did not use, and why

- `make find` — not_used (the brief named the files; read them directly)
- `make explain` — not_used (no gate red to explain)
- `make cost` — not_used (scrub and focused tests ran in seconds, no large cap)
- `make verdict` — not_run (no merge question with a claim file)
- `make reds` — not_run (no unexplained red)
- `make lanes` — not_used (lane owns its own worktree)
