# bombadil-design — work log

**Wall clock:** 2026-12-16T05:25-05:00 → 2026-12-16T05:50-05:00 (25 min)   **Commands:** 26   **Guarded seconds:** unknown
**Tip at start:** 52c5eb8ff   **Tip at end:** 52c5eb8ff   **Files touched:** 2
**Claim:** `docs/bombadil-trial-design.md` (design only; no install, no run, no Playwright edit)

## LOG

```jsonl
{"t": "2026-12-16T00:25:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git rev-parse --short land/final5", "exit": 0, "why": "verify base sha 52c5eb8ff"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/bombadil-design /tmp/wt-bd land/final5", "exit": 0, "why": "own worktree; HEAD verified 52c5eb8ff"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/e2e_observation_class.py --json", "exit": 0, "why": "re-derive 441/62, 18/232/90/101, 69 never-in-CI, 11 smoke, 6 skipped"}
{"t": null, "stamp": "none", "cmd": "git show lane/e2e-triage:evidence/e2e-triage.md", "exit": 0, "why": "re-derive the 41-candidate triage: 1 duplicate / 33 different state / 7 keep"}
{"t": null, "stamp": "none", "cmd": "git grep -n -i 'append-only' -- AGENTS.md docs/adr docs/decisions.md", "exit": 0, "why": "find the invariant already believed: AGENTS line 64 + ADR-0138 §4"}
{"t": null, "stamp": "none", "cmd": "git grep -n 'accepted' evidence/reds.jsonl", "exit": 0, "why": "the row schema for a violation: source review + accepted.expiry + owner"}
{"t": "2026-12-16T05:45:00+00:00", "stamp": "observed", "cmd": "write docs/bombadil-trial-design.md", "exit": 0, "why": "the one-page design; not committed yet"}
```

## 1. Where I started, and why there

The brief named the counts as a hypothesis and demanded re-derivation from committed evidence. The
classifier is in-tree (`scripts/e2e_observation_class.py`); the triage is committed on
`lane/e2e-triage` (`e46aa9a83`), **not** on `land/final5`, so I read it with
`git show lane/e2e-triage:evidence/e2e-triage.md`. Ran the classifier read-only; every brief number
matched except pixels 85 → classifier **90**.

## 2. The recon that paid, and the recon that did not

**Paid.** (a) `--json` gave per-row `final`/`line`/`smoke`/`conditional_skip` so the surface and
its sequence tests were named by the classifier, not by eye. (b) Reading ADR-0138 §4 gave both an
immutable-edition rule *and* the exact settings surface that exercises it. (c) `scripts/reds.py`'s
docstring gives the row schema without guessing: `source: red|review`, `accepted.{expiry,reason}`,
`owner`, `found_by` with a citation that must resolve.

**Did not pay.** Looking for an in-tree `evidence/e2e-triage.md` or a Bombadil mention in docs:
the triage lives only on its unmerged lane branch, and Bombadil appears nowhere but the
classifier's print label. Both noted in Not proved.

## 3. Decisions, and what decided them

1. **Surface = paper settings v5, not the reader.** Settings has 3 sequence tests (two in
   `settings.v5.e2e.ts`, one never-in-CI at `reader.e2e.ts:843`), bounded form state, fake-API
   reset; the reader's 46 never-in-CI tests are mostly gesture/camera. Reversible in one line.
2. **Invariant = "a saved choice changes the next edition, never a stored one."** Quoted from
   AGENTS.md line 64 and ADR-0138 §4; already believed and enforced server-side, so the property
   tests a claim the tree owns rather than inventing one.
3. **Falsifier = two weeks, no human-real violation ⇒ delete; cost ceiling 30 CI-min/night, 300
   total.** The brief's own minimum, made numeric so "no result" can't drift into "keep it".
4. **Violations = `source: "review"` rows in `evidence/reds.jsonl`.** Bombadil is not in the
   ledger's `SUITES`, so a `red` row would lie about which suite reported it; `review` with a
   resolving `found_by` and a 14-day expiry is the ledger's own door.

## 4. Dead ends, with their price

Believing the triage was on `land/final5`: 3 commands (~1 min) before checking
`git branch --contains`. Believing `evidence/trial/DESIGN.md` was reusable: it is another lane's
adoption trial (pre-arm control), unrelated — 1 read, ~30 s.

## 5. What I could not find

A committed Bombadil property/spec API name list or prior note in this tree: BOMBadil v0.8.1's
exact default-property identifiers are not in the repo, so the design names defaults by behaviour
and says "names checked at install". A tool that printed the dependency's default property names
at a pinned version would have removed that caveat.

## 6. Where I waited

None ≥ 30 s.

## 7. What I would delete, and what I would keep

Delete: the one true duplicate `routes/papers/edition.api.e2e.ts:70` regardless of Bombadil.
Keep: the 90 pixel tests in Playwright — state exploration cannot judge pixels.

## 8. What I would tell the next lane, in three lines

The triage file is on `lane/e2e-triage`, not `land/final5`; `git show lane/e2e-triage:evidence/e2e-triage.md`.
The classifier's `--json` rows carry `smoke`/`conditional_skip`/`final`, so counts are a query.
ADR-0138 §4 already states the invariant — quote it, don't write a new one.

## 9. Honest numbers

- 25 min lane, 26 commands, zero Playwright/npx/browser runs (`evidenced` by this log).
- Classifier run ~0.2 s (`evidenced`, read-only script); no CI minutes spent (`evidenced`).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the classifier and triage paths; `git grep -n` was enough.
- `make explain` — `not_needed`: the classifier and ADR index answered directly.
- `make cost` — `not_used`: design-only lane, no commands with a cost to measure.
- `make verdict` — `not_used`: nothing to merge beyond a design doc and this log.
- `make lanes` — `not_used`: single-lane worktree, no overlapping claim to check.
- `make search` — `not_needed`: `git grep -n` was enough on a named-file set.
- `make reds` — `not_run`: read the ledger rows and `reds.py` docstring; no suite change.
- `make lane-start` — `not_run`: file written by hand from `docs/harness/WORKLOG.md`; the brief's
  cap favoured the design over the ritual.
- `make log-lint` — `not_used`: ran it once after writing; `bombadil-design.md` clean, 12 other tracked logs red on the base.
