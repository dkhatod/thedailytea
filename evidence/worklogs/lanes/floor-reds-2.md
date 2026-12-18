# floor-reds-2 — work log

**Wall clock:** 2026-12-17T~22:00-05:00 → 2026-12-17T22:38-05:00   **Commands:** recorded below
**Tip at start:** 9c079cb3b   **Tip at end:** (this commit)   **Files touched:** docs/testing-and-deployment.md,
evidence/context-budget.json, STATE.md, this log

## LOG

```jsonl
{"t": "2026-12-17T22:32:49-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~22:02", "stamp": "derived", "cmd": "uv run python scripts/context_budget.py --check; --json", "exit": 1, "why": "reproduced the red at 9c079cb3b: T3 47780 B > pinned 47397 B (4 accepted of 5 pinned); T3 minimal = AGENTS.md 4066 + docs/README.md 6142 + docs/testing-and-deployment.md 17800 + harness/README.md 19772"}
{"t": "~22:08", "stamp": "derived", "cmd": "git diff dc03238a2..9c079cb3b -- AGENTS.md docs/README.md docs/testing-and-deployment.md harness/README.md", "exit": 0, "why": "only docs/testing-and-deployment.md changed (+5 lines / +383 B): the pass3 TL;DR block, exactly the T3 growth"}
{"t": "2026-12-17T22:26:00-05:00", "stamp": "observed", "cmd": "edit docs/testing-and-deployment.md: TL;DR 383 -> 280 B + tighten 14 prose clauses without dropping facts", "exit": 0, "why": "file back to 17417 B, T3 = 47397 B exactly; no baseline raise"}
{"t": "~22:27", "stamp": "derived", "cmd": "uv run python scripts/context_budget.py --check; --write; --check-evidence; uv run python scripts/context_map.py --check", "exit": 0, "why": "green at recorded floor: 5 accepted of 5 pinned, 0 new, 0 grown; evidence refreshed; context-map green"}
{"t": "~22:29", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_context_budget.py scripts/tests/test_agent_context_layers.py scripts/tests/test_context_map.py -q", "exit": 0, "why": "49 passed in 10.01 s"}
{"t": "~22:30", "stamp": "derived", "cmd": "doc gates: check_doc_citations, check_doc_headings, check_doc_freshness, vocab, adr_index --check, harness_docs; make verify-static-changed BASE=9c079cb3b; make check-sizes; static_delta --base 9c079cb3b; harness check --fail-on-seam --base 9c079cb3b", "exit": 0, "why": "all green; sizes 2235 files / 1671 budgets / 0 over budget; static PASS; seam no touches; check_read_cut --check red 5 findings pre-existing at 9c079cb3b, not this file"}
{"t": "~22:33", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "all pins match at f28c44f4f; 0 of 4 walls to re-read"}
```

## 1. Where I started, and why there

Clean worktree /tmp/wt-fr2 at origin/land/final5 @ 9c079cb3b; OptMem skipped. The brief's red
reproduced before any edit: context_budget --check exit 1, T3 47,780 B vs the accepted floor
47,397 B (4 accepted of 5 pinned). The task route was not the mistake: T3's minimal set is
AGENTS.md 4,066 + docs/README.md 6,142 + docs/testing-and-deployment.md 17,800 +
harness/README.md 19,772 = 47,780 B. The baseline at dc03238a2 measured the same route at 47,397 B.

## 2. The recon that paid, and the recon that did not

Paid: `git diff dc03238a2..9c079cb3b -- <T3 minimal docs>` showed only docs/testing-and-deployment.md
changed: +5 lines / +383 B, the `**TL;DR:**` block added by agent-docs-2-trim-pass3 (commit
02d0e13a8) to clear the read-cut red. 383 B is exactly the 47,780 - 47,397 gap. Did not pay:
attempts to find a duplicated pointer sentence across the four T3 minimal docs (sentence-similarity
scan found none) — the honest offset was tightening the new TL;DR and prose in the same page.

## 3. Decision, and what decided it

Trim docs/testing-and-deployment.md by exactly 383 B, keeping its TL;DR (check_read_cut needs it)
and every fact, command, path and number: the TL;DR goes 383 -> 280 B; 14 prose clauses tighten
without loss (e.g. "before paying for another run" -> "first", nightly list, timeout paragraph,
scheduler paragraph, worktree heading, shared-cloud-db and observability bullets). File returns to
17,417 B, T3 to 47,397 B = the recorded floor exactly; baseline untouched (never raised).

## 4. Dead ends, with their price

None worth a build attempt; the similarity scan over the four T3 docs was ~2 s and found no
duplicated pointer. Editing the T3 route in context_budget.py was rejected: no mis-route, the
floor was measured on this exact set.

## 5. What I could not find

A lower baseline row caused by this lane: T3 sits exactly at the pin. `--write-baseline` can lower
L3: current without_tldr is 21 vs pinned 24 (a pass3/floor-reds-1 effect, not this lane); left for
the lander/floor owner. No T3 lowering available.

## 6. Where I waited

Nothing waited; every command returned in seconds (slowest: owning pytest 10.0 s, check-sizes ~2 s).

## 7. What I would delete, and what I would keep

Deleted nothing wholesale; kept the TL;DR and every factual clause in docs/testing-and-deployment.md.
Keep the T3 route as data; the honest fix was bytes in the routed page.

## 8. What I would tell the next lane, in three lines

- The T3 red was 100% the pass3 TL;DR in docs/testing-and-deployment.md (+383 B = the exact gap).
- Trim the routed page itself; keep check_read_cut's TL;DR or the page re-reds.
- Run `--write-baseline` only after checking which row the tree improved (here L3 24 -> 21, not T3).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named every file; grep/diff answered the route question.
- `make explain` — `not_used`: read scripts/context_budget.py and context_budget_floor.py directly.
- `make cost` — `not_run`: no expensive command; the widest was pytest at 10 s.
- `make verdict` — `not_needed`: no merge or push; the lander decides.
- `make lanes` — `not_used`: one lane in its own worktree; the range's diff told the story.
