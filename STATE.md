# STATE — lane/visuals-10x-1

## Last thing that worked
- `make pictures-probe` (scripts/probes/pictures_probe.py) added and registered: Makefile verb,
  `explain_non_gates` row, `explain_provenance` row, `harness/selftest.toml` `[[registered]]`,
  owning test `scripts/tests/test_pictures_probe.py`. 29 passed
  (`pytest -q scripts/tests/test_pictures_probe.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py`).

## Baseline (measured 2026-12-17, 16-source dev pool, scratch DBs dailytea_vis_*)
- Production worker shape (http=None): cold first edition wall 64.8 s = refresh 15.3 + compose 49.5,
  **0 pictures decoded** — `worker._run_compose` passes `http=None` to `pay_owed_for_paper`, which
  returns immediately (`if http is None: return`), and `_refresh` closes its own client.
- With an http client supplied (pipeline actually runs): cold wall 104.3 s = refresh 15.8 +
  pictures 37.7 + compose 50.7. 8 pictures decoded (OWED_PER_COMPOSE), 0 of the 12 the plan placed.
  Per-model: birefnet-portrait 23.5 s / 4 runs (+4.5 s session reloads, 7.6 s pre/post),
  realesr-general-x4v3 1.4 s / 13 tile runs (3 enlargements, 2.1 s), u2netp 0.62 s / 8, ppocr 0.15 s / 11.
- Second bug: `picture_sizes._measured` calls `_remember_facts` BEFORE `_state_subject`/
  `_state_cutout`/`_state_enlargement`, so the address-keyed store never contains subject/cutout/
  enlargement facts — the page never sees what the models measured.

## Next command
- Implement levers red-first: L1 worker http client for the pictures stage; L2 store after passes;
  L3 first-edition slice cheap-only (no matte/upscale) + dedupe addresses; L4 parallel batches,
  session reuse, ORT threads; L5 delete dead path.

## Open question
- Whether the first-edition slice skips matte/upscale entirely (facts state `cutout_absent:
  over_budget`) with the scheduled-ingest background pass keeping cut-outs for leads.
