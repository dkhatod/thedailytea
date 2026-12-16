# STATE — lane curated-prune-templates

**Lane:** `lane/curated-prune-templates` @ base `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-cpt` · **Branch:** `lane/curated-prune-templates`.
**Latest:** `38f8f3d77` (code `ba3e8cd45`, census `045b42292`, walls `38f8f3d77`).

**Next command:** none — the lane is complete; the owner reviews ADR-0088 amendment 38 (proposed,
gated tier) and merges. Scratch DBs `dailytea_cpt_1216{,b,c,d}` dropped.

## What exists

- `arrange.walked` no longer calls `search.templates`; it adds the template offer's composes
  (`sum(len(names)) * len(steps)`) to `composed_calls`, so `layout.candidate_budget`'s bound and
  the 10 editorial axis trials/issue are unchanged. `search.templates` stays for
  `test_curated_crown.py`; `templates_for` stays for crowns; `deskflow._composer` first fit and
  `page.template` untouched.
- `backend/tests/test_curated_walk_templates.py`: red at base (`template_calls` 1 != 0), green
  after; also pins composes-before-axes 4 and allowance 1 (naive prune breaks both).
- Proof (study `records/studies/data/curated-prune-2026-12-16/after/`): before 5 warm issues
  156 composes, compose p50 40.14 s, templates 80 composes/issue 0 wins 400/400 incumbent paper
  17.8 s = 45.1 %; after 76 composes, p50 25.03 s, `edition_items` identical (77 rows), 229
  `edition_id`-derived leaves/issue (226 cut/edition + 3 binding), 0 other, findings identical
  except binding; paired issue 7 51.77 -> 24.95 s.
- Docs: ADR-0088 amendment 38 (proposed), `docs/decisions.md` Provisional entry,
  `docs/composition-engine.md` §3, comments in `arrange.py`/`templates.py`/`deskflow.py`,
  `docs/adr/README.md` regenerated.

## Checks

- owning tests: new test green; 20 passed + 2 xfail on the four curated files, the one heavy
  crown test that timed out at 300 s under load 12 passed alone in 60.7 s.
- `check_sizes --changed 8c4d8e04f`: 0 over budget; `static_delta --base 8c4d8e04f`: PASS.
- `rederive.py` at `38f8f3d77`: every pin matches (census 55/24/2/10/19; scenarios re-read green
  49 cases at `045b42292`).
- `tip-audit --require-tip` at `38f8f3d77`: 65/65, 0 red, 0 of 4 stale.
- `make verify-changed BASE=8c4d8e04f`: static stage green (19 tests, ruff, format, pyrefly,
  lint-imports, sizes); `make tests` (253 attributable files) queued on the capacity guard behind
  other lanes' `verify-fast` (cpu 4/4 held, 151 s / 900 s) and was stopped before the suite ran.
