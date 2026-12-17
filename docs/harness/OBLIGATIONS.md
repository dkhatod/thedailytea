# Obligations — the agent-facing gate: plain English rules, an owned checker, a witness

**TL;DR:** `harness/obligations.toml` is a frozen, versioned set of eight acceptance criteria from
this week's review blockers; each names an **existing owned checker command** (never a second copy
of a rule) and a **witness** — the planted violation that makes the checker fail. The English is the
title; the checker is the law. A rule with no witness is refused. `scripts/obligations_check.py`
(`make obligations`) prints **pass / VIOLATED / NOT MEASURED** per rule with its cost and exits
0/1/2; a changed digest refuses (exit 2), and `--freeze --version <N>` is the owner's only writer.
It is a declared **non-gate spike** until a review decides whether it joins verify-static.

## The schema (`harness/obligations.toml`)

- `[frozen]` — `version` (positive integer) and `sha256` over the canonical file text, where the
  `sha256` value itself is blanked so a digest cannot cover itself (trailing whitespace on the
  `sha256` line is part of the canonical text and is preserved by a rewrite).
- `[[obligation]]` — each rule has:
  - `id` — kebab-case, printed on every run and named on a reject;
  - `rule` — one plain-English acceptance criterion (the title);
  - `applies_to` — repo-relative globs matched with `Path.full_match`; with `--base <ref>` only
    rules whose glob matches a changed path run, otherwise every rule runs. Each rule's globs
    cover the inputs its checker reads (its scan roots, config and data files; e.g.
    `parameter-guards-hold` includes `backend/tests/**/*.py`, `doc-citations-resolve` root `*.md`,
    `scripts/**/*.md`, `Makefile` and `**/*.py`, `card-current` the full import closure of
    `scripts/toolbelt_card.py` including `scripts/explain_provenance_lane.py`);
  - `severity` — `blocker` or `advisory` (recorded for the follow-on gate; this spike rejects on any
    VIOLATED);
  - `checker` — argv words of an **existing owned gate or command** (no shell), run from the repo
    root; e.g. `uv run lint-imports`, `uv run python scripts/check_sizes.py`,
    `uv run pytest scripts/tests/test_blind_inventory.py -q`;
  - `owner` — the file or gate that owns the rule the checker measures;
  - `witness` — `sabotage:<row-id>` (a row in `scripts/sabotage_catalogue*.py`) or
    `fixture:<repo-relative path>`; `--verify-witnesses` checks every witness exists;
  - `checker_digest` — optional, 64 lowercase hex chars, only where a checker's owner publishes a
    digest (none does today; the sabotage row id is the owner link this spike reads).

The existing gates are the checkers, not a second home: the obligations file adds no rule and no
scanner. A rule whose checker is not already owned by the floor is a new gate, not an obligation.

## The freeze and version rule

Any hand edit to the file changes its canonical digest; the next run **refuses** with exit 2 —
"the rule set moved under the run" — rather than measuring a rule set nobody agreed to. The only
writer is `--freeze --version <N>`, and **N must be strictly greater than the recorded version**:
`--freeze` with no `--version`, or with a version not greater than the current one, refuses and
leaves the file byte-identical. `make obligations ARGS="--freeze --version 2"` bumps the version and
rewrites `sha256` together, locating the `[frozen]` table header by line (the header comment also
names it); the new digest is checked on the next run.

A **lane claim** could carry the same digest later (`scripts/lanes.py` already records the claim's
sha): `make lanes` would refuse a claim whose frozen digest differs from this file, so two lanes
cannot run under two rule sets on one branch. Described, not built in this spike.

## The three states and the exit table

| state | meaning | overall exit |
|---|---|---|
| `pass` | checker exited 0 | 0 when every selected rule passed |
| `VIOLATED` | checker exited non-zero (not 2/126/127/124); the rule id is named on the reject line | 1 (reject) |
| `NOT MEASURED` | checker missing/unavailable, timed out, exited 2, or the rule has no checker command | 2 (never pass) |

| runner exit | meaning |
|---|---|
| 0 | accept — every selected rule passed, 0 VIOLATED, 0 NOT MEASURED |
| 1 | reject — at least one VIOLATED rule, named with its detail |
| 2 | NOT MEASURED or refused — digest mismatch, missing/invalid witness, malformed file, zero rule matched the diff, or a checker that could not measure |

GNU make collapses any non-zero recipe to its own exit **2**; the runner's code is the
`obligations: runner exit <N> — …` line on stderr (`scripts/obligations_check.py` called directly
keeps 0/1/2).

When one rule is VIOLATED and another NOT MEASURED, exit 1 names the broken rule and prints the
unmeasured ones beside it. A selector with `--base <ref>` that matches nothing is exit 2 NOT
MEASURED, not a quiet green. `--verify-witnesses` prints one line per rule and exits 0 only when
every witness resolves.

## What a witness is, and what this cannot see

A witness is the planted violation that makes the checker fail: a **sabotage row id** (the
catalogue already owns the exact mutation and restores the file byte for byte) or a **fixture
path** on the tree. No witness, an unknown sabotage id, or a missing fixture refuses the whole file
before any checker runs. `--verify-witnesses` checks **existence only** — it never applies the
mutation. What the runner cannot see: a checker that exits 0 without measuring its rule, a rule
whose `applies_to` glob misses a path it should cover, or an untracked file outside git's diff. The
spike was proved on the real tree (accept, plant a violation, reject naming the rule, restore,
accept) and the four suggested blockers with no catalogue row or fixture on this tip (census,
receipt, docs numbers, product-fact count) are deliberately absent rather than given invented
witnesses.

## Using it

```
make obligations                             # every rule: state, cost, summary — accept / reject
make obligations ARGS="--base <sha>"         # only rules whose applies_to matches the diff
make obligations ARGS=--verify-witnesses     # every witness exists (8/8 ok)
make obligations ARGS="--freeze --version 2" # owner: bump version and recompute digest
```

The page is declared a non-gate in `scripts/explain_non_gates_lane.py` (`make explain ARGS=obligations`)
and registered in `harness/selftest.toml` as `[[registered]]`: no CI workflow and no `verify-*`
gate runs it yet. The test suite is `scripts/tests/test_obligations_check.py` (three states, digest
and freeze refusals on a copy of the shipped file, sha-line whitespace, witness refusals,
`applies_to` scoping and the shipped rules' checker inputs, and the three mutations that must
turn red). The study with the measured accept/reject and costs lives under the untracked work area
(`records/studies/`, this spike's `obligations-spike-2026-12-17.md`), and the lane's work log is
`evidence/worklogs/lanes/obligations-spike.md`.

**Follow-on, not built here:** wire the runner into verify-static or land-check after review; carry
the frozen digest in the lane claim (`scripts/lanes.py`); add sabotage rows for the four blockers
without witnesses; and decide whether `severity = "advisory"` gets a separate exit tier.
