# Independent review of the instrument set — lane/instrument-review

I built none of these. That independence is the product. Nothing here was fixed.

**TL;DR:**
1. Two of nine subjects are on no branch and no disk (`blockers.jsonl`, `lanes-audit`); a third, `ETUDE.md`, has its only artefact in a commit message, so its 53 KB median is a number with no page.
2. **No instrument has a second reader:** `grep` over `Makefile`, `harness/harness.toml` and `.github/workflows/` finds 0 invocations of any of them, and the scorecard's own docstring agrees ("no target runs it").
3. A JSON `null` in the scorecard's captured artefact raises `AttributeError` instead of `NOT MEASURED`; the fix is one type-check at `facts.py:435`.
4. `make capacity-report` prints `—` in every `cpu_s` cell and **exits 0** while 0 of 85 receipts carry the field; the scorecard reads the same 85 rows, says `NOT MEASURED`, exits 2 — same tree, opposite verdicts.
5. Cost spans 200×: `capacity-report` 0.10 s · `reds` 2.9 s · `scorecard` 3.7 s · `census.py` 4.08 s · `harness-docs` **19.1 s**; only the last is priced above a lane's patience.

**Premise correction.** The brief says "subjects on disk now". At the integration tip `27c2b20dc` on
`feat/postgres-slices-a-f`, `harness/scorecard/`, `harness/reds/`, `evidence/worklogs/`, `evidence/context/`
and `evidence/lean/` do not exist: they are on unmerged lane branches. Each subject is reviewed at the tip SHA
that carries it (`git log --all --oneline -1 -- <path>`), named below so the verdict survives a rebase.
Seconds are `/usr/bin/time -p` `real`, warm venv, one run unless stated.

| # | subject | branch @ sha | secs | verdict | clause failed |
|---|---|---|---|---|---|
| 1 | `make scorecard` | `lane/scorecard` @ `712be16a8` | 3.7 | trustworthy with the stated gap | 4 refusal |
| 2 | `make reds` (`scripts/reds.py`) | `lane/green-base` @ `e3c25a897` | 2.9 | trustworthy with the stated gap | 1 bound |
| 3 | `make capacity-report` | `27c2b20dc` | 0.10 | not yet worth reading (its cpu_s column) | 4 refusal |
| 4 | `evidence/worklogs/blockers.jsonl` | — | — | **NOT PRESENT (not landed)** | — |
| 5 | `evidence/context/ETUDE.md` | — | — | **NOT PRESENT (not landed)** | 1 bound |
| 6 | `SESSION-MINING.md` + `session-usage.jsonl` | `lane/session-miner` @ `1293e3371` | 0.33 | trustworthy | — |
| 7 | `evidence/lean/CENSUS.md` + `census.py` | `lane/lean-repo` @ `09bbb64d8` | 4.08 | trustworthy | — |
| 8 | `make harness-docs` | `lane/harness-docs` @ `688f938f4` | 19.1 | trustworthy with the stated gap | 2 second reader |
| 9 | `make lanes-audit` / closure shape | — | — | **NOT PRESENT (not landed)** | — |

## Per subject

**1 · `make scorecard`.** Every cell names its artefact and the function
computing it; 11 of 17 rows in a fresh worktree say `NOT MEASURED` with the exact missing path. Fails **clause 4** once: `facts.py:435` guards the failure *sentinel* (`isinstance(document, str)`) but
not `None`, so a valid JSON `null` in `sources/studies.json` raises `AttributeError`, exit 1. The empty study
list *is* refused ("lists no study", exit 2), so the guard is one type-check short. *Fix:* `if not
isinstance(document, dict) or not document.get("sha"):`. *Owner:* `lane/scorecard`. *Also:* exit 2 means both
"a fact is NOT MEASURED" and "the tree is dirty" (`--check`), and the Makefile legend prints both on one line,
so a CI caller cannot separate them.

**2 · `make reds`.** The ledger refuses well: a dirty tree exits 2 rather
than quoting a number it cannot vouch for. Fails **clause 1**: the published invocation does not run. `make
reds` alone → `reds: exit 2 — no report to read at None`, because the flag is `--ledger`, not the positional
path the brief suggests (`reds.py: error: unrecognized arguments: evidence/reds.jsonl`). Exit 2 carries three
meanings — dirty tree, no report, and `the suite did not produce a report to read (exit 2); 1 error in 8.72s`
— the last of which means bare `make reds` **runs the suite**: 11.92 s cold, 2.93 s warm. *Fix:* default
`--ledger evidence/reds.jsonl`, and print which of the three produced 2. *Owner:* `lane/green-base`.

**3 · `make capacity-report`.** 0.10 s, cheapest in the set,
good shape (per-class p50/p95, kills, 85 rows). Fails **clause 4**: an em dash in every `cpu_s` cell and
**exit 0**. Independent: `grep -c cpu_s .cache/tdt-visibility/runs/receipts.jsonl` → `0`, and the receipt's
keys are `['branch','cap_mb','cmd','dirty','exit','peak_mb','seconds','sha','timeout_s','ts']`. The
scorecard, on the same 85 rows, prints `cpu_s: NOT MEASURED (field landed after these rows)`, exit 2. *Fix:*
reuse the scorecard's `Cell`, print `NOT MEASURED (0 of 85 receipts carry cpu_s)`, exit 2. *Owner:* capacity
lane.

**4 and 5 · `blockers.jsonl`, `ETUDE.md`.** Both **NOT PRESENT** on any of 20+ branches (`git log --all
--oneline -- '*blockers*'` → no commit; `find` over `/tmp/wt-etude` and `harness-local/` → no `ETUDE.md`).
The étude's only artefact is commit `a44bab435`'s message ("54 KB at the median and 1 in 5 was routed");
`git ls-tree lane/doc-etude` has no `evidence/` at all, so the page a reader re-derives it from does not
exist — what `HOWTO-report.md` forbids (numbers in a commit *and* a tracked page). The set's most
consequential clause-1 failure.

**6 and 7 · `SESSION-MINING.md` + `session-usage.jsonl`, `CENSUS.md` + `census.py` — both trustworthy.**
These are the pages the other seven should be written to. The session page corrects itself in public:
`**Still unmeasurable, and not inferred:**`, `**"Per-lane spend NOT MEASURED" is false as written.**`
Cross-check both ways: `grep -c '' session-usage.jsonl` → `431`; `json.loads` over every line →
`parsed 431 kinds 11`, matching "431 aggregate rows". The census cross-checks exactly: `ls docs/adr/*.md |
wc -l` → `231`, `cat docs/adr/*.md | wc -c` → `1663212`, against its table's `231 | 1 663 212`, and it names
its own blind spot ("No receipt records which page a lane opened") and calls a proposed instrument a
non-command (`make worktrees` | **does not exist**). 0.33 s and 4.08 s. *Not cleared:* `sweep_worktrees.py`'s
"23 worktrees removed safely" is **NOT MEASURED** — the sweep is destructive and I did not re-run it.

**8 · `make harness-docs`.** It verifies what it claims: the TL;DR rule is a
parse, not a byte count (`harness_docs.py:206,220,222` — over the read cut a `**TL;DR:**` must open the page
and be five lines). Fails **clause 2** in its last line: `harness-docs: 18 pointers resolve (<= 5 lines) · 12 pages
under the 8192 B read cut · 6 over it with a TL;DR` never counts findings, so a failing run ends on a green
sentence one line after its finding (`AGENTS.md:111: live reference to the moved page …`, exit 1). *Fix:* end
with `· 1 finding`. *Owner:* `lane/harness-docs`. *Unreproduced:* a first run returned 0, later runs 1 twice.

## The deliberate lie, pasted end to end

One line, valid JSON, in the artefact the scorecard compares — it **guessed: it raised**.

```
$ cp harness/scorecard/sources/studies.json /tmp/studies.bak \
  && echo 'null' > harness/scorecard/sources/studies.json
$ uv run python -m harness.scorecard --md ; echo "EXIT=$?"
EXIT=1
  File "…/harness/scorecard/facts.py", line 435, in trust
    if isinstance(document, str) or not document.get("sha"):
AttributeError: 'NoneType' object has no attribute 'get'
```

The neighbouring case *is* refused (`studies":[]` → exit 2, `lists no study`), so the guard is one
type-check short rather than a design gap. Run on a copy in my own worktree (`/tmp/studies.bak` restores
it); a dirty tree for `scorecard --check` also refuses with 2.

## The three fixes that would most raise trust, ranked by blast radius

1. **Move the guarded-run receipts out of the per-worktree gitignored `.cache/`.** `scorecard` renders 11 of 17
   rows `NOT MEASURED` in every fresh coworktree for one reason: `no receipts.jsonl at <worktree>/.cache/tdt-
   visibility/runs/receipts.jsonl`. Two instruments read that file and no lane's worktree has it, so the
   harness's own bill is unreadable exactly where lanes read it. *Owner:* harness owner; *cost:* one
   `.worktreeinclude` line or a `--receipts` default. Blast radius: 2 instruments × every lane.
2. **One `Cell` type for absence, adopted by every instrument.** The scorecard has it; `capacity-report`
   bypasses it and prints `—` with exit 0 on the same missing field. Making `Cell` the only way to render a
   number fixes defect 3 and stops its re-invention. *Owner:* harness core; *cost:* one import and one call
   site per new row. Blast radius: every instrument that prints a number.
3. **Give each instrument one non-human reader.** None of the six is invoked by any target, gate or script,
   so a wrong one costs a lane an hour and is never caught mechanically. A `make instruments` that runs all
   six and exits on the first non-zero would have found the `null` crash and the `—` column without me.
   *Owner:* director / `harness.toml` owner; *cost:* one Makefile target. Blast radius: all 6.
