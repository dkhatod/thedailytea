# org-map — work log

**Wall clock:** 2026-12-16T10:13:21-0500 → (open)   **Tip at start:** 4faad4ca5   **Files touched:** docs/harness/MAP.md, docs/harness/README.md, STATE.md, this log

## LOG

```jsonl
{"t": "2026-12-16T10:13:21-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T10:20:00-05:00", "stamp": "derived", "cmd": "uv run python scripts/vocab.py", "exit": 0, "why": "five doc checks on the draft MAP.md"}
{"t": "2026-12-16T10:24:00-05:00", "stamp": "derived", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 0, "why": "every path in MAP.md verified with git cat-file -e"}
{"t": "2026-12-16T10:26:00-05:00", "stamp": "derived", "cmd": "git ls-files scripts | grep -E '^scripts/[^/]+\\.py$' | wc -l", "exit": 0, "why": "168 non-__init__ top-level scripts, 92 unnamed in Makefile"}
{"t": "2026-12-16T11:05:00-05:00", "stamp": "observed", "cmd": "git rebase origin/land/final5", "exit": 0, "why": "pass 2: rebased onto fbd312df5"}
{"t": "2026-12-16T11:10:00-05:00", "stamp": "derived", "cmd": "for f in scripts/*.py; do grep -qF \"$(basename $f)\" Makefile || echo $f; done | wc -l", "exit": 0, "why": "pass 2: 91 of 168 named nowhere under grep -F basename rule (comments included)"}
{"t": "2026-12-16T11:12:00-05:00", "stamp": "derived", "cmd": "mv docs/harness/MAP.md /tmp; uv run pytest scripts/tests/test_harness_docs.py -q", "exit": 1, "why": "pass 2: guard fails on rm MAP.md (1 failed, 11 passed)"}
```

## 1. Where I started, and why there

The brief asks for one page, no files moved: `docs/harness/MAP.md`, the organization constitution
(layers, roles, decision rule, four agent verbs, naming, one worked example).

## 2. The recon that paid, and the recon that did not

Paid: counting the tree before writing — `git ls-files scripts | grep -E '^scripts/[^/]+\.py$' | wc -l`
= 169 (168 excluding `__init__.py`, the pin's EXPECTED), 92 of them named nowhere in `Makefile`;
108 Makefile targets in 187 target-and-`.PHONY` lines; 10 recipes carry `$(KIT_GUARD)`
(`verify-fast`, `search-selftest`, `law-check`, `quick`, `selftest`, `knob-proofs`, `lanes`,
`lane-start`, `log-lint`, `harness-docs`). Also: `scripts/explain_targets.py::NON_GATES` and
`scripts/explain_non_gates.py` already classify `engine-ab`; `scripts/view.py::VIEWS` holds the
named views; `scripts/law_check.py` is in `harness/selftest.toml` (`[[registered]]`) with
`scripts/tests/test_law_check.py`, so it is the gate example that meets every clause.

Did not pay: `git log --all -S 'FULL=1'` (none) and `-S 'check BASE='` (only `lane/landing-floor`)
to chase the brief's `check BASE=` / `land-check BASE= [FULL=1]` — the verbs are planned, not on
`origin/land/final5`.

## 3. Decisions, and what decided them

- The four agent verbs table names **today's** spelling (`make verify-changed BASE=`, `make quick
  BASE=`, `make land-gate`) and the owner's names (`make check`, `make land-check`) only in a
  sentence that admits they are planned and not built — so `scripts/vocab.py` counts them as
  planned (22 → 24) instead of red.
- Role examples are real tracked files verified with `git cat-file -e HEAD:<path>`; the gate
  example is `scripts/law_check.py` (`scripts/check_doc_headings.py` is in an `[[excluded]]` glob
  in `selftest.toml`, so it fails the brief's "a `selftest.toml` row" clause).
- `evidence/` "never a script" is stated with its measured exceptions (`evidence/tier/counts.py`,
  `evidence/projection/census.py`, `evidence/bombadil/seeded-defect.sh`).
- Linked from `docs/harness/README.md` only; `HEAD.md`'s toolbelt text is the generated card
  between `TOOLBELT-CARD` markers, and adding a sixth line to "the five commands" would break
  `scripts/tests/test_tool_inventory.py`.

## 4. Dead ends, with their price

Searching docs for a second home of the layer/role taxonomy: none (`MAP.md` was the only match).

## 5. What I could not find

A `selftest.toml` row for `scripts/check_doc_headings.py` (it is `[[excluded]]`), and any track of
`make check` / `make land-check` / `FULL=1` on `origin/land/final5`.

## 10. Tools I did not use, and why

- `make find` — `not_known`: the brief named the files to read and the recon was counts on a fixed path.
- `make explain` — `not_used`: the census was read from `scripts/explain_targets.py`'s source and `docs/harness/HEAD.md`'s card.
- `make cost` — `not_used`: every command was a stdlib script or one grep under 5 s; no suite ran.
- `make verdict` — `not_run`: the brief says do not merge or push; no red met.
- `make lanes` — `not_used`: one lane in one worktree, no shared file to claim.

## Three lines for the next lane

- `docs/harness/MAP.md` is the vocabulary; moves of `scripts/` into `gates/views/probes` answer to it.
- When `lane/landing-floor` lands, repoint the four-verbs paragraph: drop "planned and not built".
- Role examples were chosen against the tree at `4faad4ca5`; re-verify paths if one moves.

## 11. Pass 2 — the review's three findings

- **Probe contract**: `[[registered]]` is not "no row" — it is a row that names the entry and
  says why it is not judged (`harness/core/selftest.py`); `scripts/engine_ab.py` has one
  (`harness/selftest.toml:528`). The row and worked example now say never `[[instrument]]`,
  never refuses, `[[registered]]` allowed.
- **Named nowhere**: 91 of 168 under the rule now stated in the parenthetical (`grep -F` of the
  basename anywhere in `Makefile`, comments included); the old 92 came from a word-boundary rule
  the doc never named. `108 targets` held; target-and-`.PHONY` lines re-measured 187 → 189 at
  `fbd312df5`.
- **Guard**: adding `docs/harness/MAP.md` to `check_examples.LIVE_HARNESS` would NOT guard it —
  `extract()` does `if path.exists()` and sweeps a missing page silently. Guarded instead by
  `scripts/tests/test_harness_docs.py::test_map_page_exists_and_is_routed` (page on disk + README
  still routes to it); deleting MAP.md reds it. Follow-up: no check resolves the README router's
  bare `*.md` names in general.

## 12. Landing (land-queue 43)

- Rebased the three commits onto `origin/land/final5` `9ee33fc8d` (moved from `fbd312df5`; 25 commits,
  `scripts/review_verdict.py` landed). Conflict: `STATE.md` took the lane's file.
- Numbers re-measured at the merged tree: 169 top-level `scripts/*.py` (170 with `__init__.py`), **92**
  named nowhere (rule unchanged); `Makefile` 108 targets / 189 target-and-`.PHONY` lines / 10 `KIT_GUARD`
  recipes held; `harness/selftest.toml:527` `[[registered]]` held.
- `scripts/rederive.py` re-derived census (MAP.md adds page mentions): the three §6 consumer rows'
  docs/records counts moved (records +1, -1, +1) and `docs/projection-layer-design.md` §6 rows plus the
  252-mention sum were updated to the census; `EXPECTED` 169, reachable live 291 unchanged.
