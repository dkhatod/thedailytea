---
governs: Makefile harness/harness.toml scripts/check_sizes.py
verified: 2026-12-16
---

# The Daily Tea — personal newspapers from reader-chosen sources

Own the outcome. Raise quality, not scope. Keep a rule only if it improves a
real decision or prevents a failure. Prefer making the mistake impossible.

## Load only what the change needs
- Start at the caller. For intent or contracts, use [the topic map](docs/README.md#start-by-task),
  then read the relevant section and verify today's behavior at its consumer.
- Before editing `backend/` or `frontend/`, read that directory's `AGENTS.md`.
- Searching text: `make search TERM=<pattern>` is the one command — it names the binary it used,
  says what that binary hides, and refuses (exit 2, "the search did not run") instead of printing
  an empty result. Bare `rg` returns 127 in some lanes while `command -v rg` succeeds, and an empty
  answer from a search that never ran reads exactly like "no matches".
- For contract changes, check matching rules in `harness/harness.toml`:
  `auto` regenerates in CI; `gated` requires human review and an ADR for
  design changes, not copy edits; **stop** on `spec` until an accepted ADR
  and human review cover it. See `docs/extension-seams.md`.
- For tools or private feedback only: [harness guide](harness/README.md).
  No required skills, task files, logs or delegation. Never commit work notes —
  except the one lane work log at `evidence/worklogs/lanes/<lane>.md`
  (shape: [WORKLOG](docs/harness/WORKLOG.md)), tracked so a review can read why a
  lane worked as it did.
- The standard behind these rules (report shape, recon, landing, work log) is
  tracked in [docs/harness/](docs/harness/README.md), routed by question;
  its old `harness-local/` paths are gone, not pointers, and `make harness-docs`
  proves it.

## Decide and build
- Own diagnosis, bounded fixes, independent checks and current docs. Resolve
  intertwined defects when a small reversible fix prevents rework.
- Ask early when confused or when intent, docs and behavior disagree.
  Check facts first. Give a concrete fork and your recommendation: “Does
  muting this writer affect one paper or all? I'd keep it local.”
- Docs explain past choices, not limits on a better product. If the owner
  is unavailable, use current intent and the real consumer to choose the
  most reversible in-scope option. Mark durable assumptions **Provisional**
  in [decisions](docs/decisions.md) with why and what would change them.
- Wait for approval before changing intent, public contracts, scope,
  dependencies or security policy, spending money or acting irreversibly.
  Continue independent work. Never treat silence as approval.
- Share work only when useful. Agree on outcome, ownership, exclusions and
  a counterexample. Verify the combined result yourself, not a status report.
- One owner per fact. Search before adding. Prefer typed, narrow interfaces,
  existing seams and platform features. No speculative framework or mutable globals.
- Split unrelated responsibilities before growing a module. About 700 Python
  lines or 1,900 per Svelte surface; `make check-sizes` enforces budgets. Never
  raise a ceiling or compress code to pass. Review coupling as well as correctness.
  `check_sizes.py --write` records a **budget** (this file's current length, i.e. debt)
  and is the documented path for intentional growth; the **700 ceiling** is the hard line and
  moving it is what "never raise a ceiling" forbids.
- A setting must change a perceptible outcome, have a good default and take
  one sentence to explain. Show automated decisions and why.
- For hot paths, compare representative work before/after (queries per issue,
  latency per interaction, peak memory). Check scale, not just a tiny fixture.
  Preserve keyboard, focus, contrast, reduced motion and failure recovery.

## Non-negotiable contracts
- Every repository query takes `user_id`. Foreign resource → 404, not 403.
- `editions` and `item_versions` are append-only. Never update either.
- Plugins import only the SDK. No internal services or DB. Network via `ctx.http`.
- Browser → SvelteKit → internal FastAPI. Never log secrets or item content.
- Reasons are `{kind, code, params}`, never prose. Reject unreasoned rankings.

## Composition and visual work
- [ADR 0121](docs/adr/0121-the-page-negotiates-with-its-material.md): material offers,
  layout asks, one negotiation chooses by measured fit. If nothing fits,
  change layout, never force material.
- Choices are data; procedures are code. Designer-tuned values belong in style
  rows. Every choice names its parameter in a structured reason for the colophon.
- A form, negotiation or style mechanism needs two proofs: change data alone
  and the paper changes; another desk or source uses it with data alone.
- A defect seen twice signals a missing foundation. Record an ADR before a third fix.
- Start with an idea and references from other art forms. Mock real material.
  Judge in the real reader at 100% beside a world-class reference. Fix and
  render again until the page rewards attention. Tidy is not done.

## Prove and maintain
- Mechanical edit: check the result. Behavior: ask what could look right but
  fail in use. Show it fail before and pass after on the same input. Inspect
  emitted output independently of the plan or helper that produced it.
- Check the nearest unaffected neighbor: change one paper, inspect another;
  correct a source, reopen an old issue. Try a misleading match: a linked
  caption isn't necessarily navigation. Require independent evidence to discard it.
- Update the authoritative doc when a guarantee, interface or owner changes.
  Link rather than duplicate. Expired sections, old search hits, memories and
  proposals never override current contracts. Flag gaps; don't invent requirements.
- Iterate on focused checks. A typo needs a diff and link check, not a suite.
  Review substantive docs with `make verify-docs BASE=<integration-ref>`;
  run the code suite with `make verify-fast` — **advisory**, not a merge gate —
  and the seconds-fast `make verify-static` before committing; the merge
  question is `make verdict`, below. For changed seams include branch commits:
  `uv run harness/bin/harness.py check --fail-on-seam --base <integration-ref>`.
- The merge question is `make verdict`: does every module this change touches have an
  executed owner test at this sha, and did the change introduce a failure? It runs no
  suite — it reads the lake (0 evidence complete, 1 a named gap or an introduced red,
  2 unmeasurable, 3 usage). `make verify-fast` is **advisory for a change**: run it when
  you want the suite, not as a merge prerequisite. The full verification runs in CI
  nightly (`nightly.yml`: the slow Python lane, the CI-eligible Playwright suite,
  Vitest), and `make verify-full` is its local one-command equivalent; CI runs the
  observed backend cut on a pull request and on a push to
  `main` only, so *advisory* is about blocking a merge, never about running — a branch
  pushed with no PR runs nothing, and the lake holds no row for it.
  Cite checks, counts and limits. Reproduce unrelated failures on the base
  (`make verify-static-delta` says whether a red is yours; never hand-build
  a clean worktree to find out).
  Never weaken assertions, widen ignores or move baselines to hide a failure.
- Test visibility: [docs/testing-visibility.md](docs/testing-visibility.md) — query the lake
  (`observe report|sql|digest|brief|affected`) before rerunning suites.
- Before editing a file in a shared checkout, claim it: `make lanes CLAIM="a.py b.py" LANE=<name>`
  (≤5 files, no directories, advisory and expiring) and release with `ARGS=--release`. The ledger is
  shared by every worktree of the clone, because the loss this prevents happened *between* trees.
- Report friction as you hit it, not in your final message: `make friction OBS='obstacle → cost →
  smallest fix'`. One line, no path to remember. No sensitive data. Agents file only; never read
  or search the inbox.
