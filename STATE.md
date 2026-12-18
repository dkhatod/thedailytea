# STATE — lane verify-changed-plugin-edges-1 (declare plugin load-site edges so a plugin-path diff selects its owning tests)

Base = `origin/land/final5` @ `dc03238a2`. Worktree `/tmp/wt-vcpe1`; branch
`lane/verify-changed-plugin-edges-1`; worklog
`evidence/worklogs/lanes/verify-changed-plugin-edges-1.md`. No merge, no push; land-suite /
verify-fast / verify-full never run.

## Decisions
- **Data rows, not a code rule.** One `[[visibility.data_edges]]` row per plugin folder
  (`plugins/<id>/**` -> the plugin's own tests + `test_plugin_host_repo.py`,
  `test_plugins_catalog.py`, `test_dk0164_kind_vocabulary.py`, plus
  `test_onboarding_suggestions.py` where the starter catalog reads its schema/manifest), one for
  the fixture plugin (`backend/tests/fixtures/plugins/secretdemo/**` ->
  `test_source_settings_db.py`), one for `backend/vulture_whitelist.py` ->
  `scripts/tests/test_vulture_ratchet.py`.
- **Declared beats load site.** `impact.select` skips `load site:` for files a data-edge row
  names; an undeclared load site still falls back loudly.
- **The loader is not a load site.** `load_site_files` no longer adds `site.loader`: `host.py`
  is imported (81 tests by closure), and the old line printed a false `load site:` sentence.
- **vulture_whitelist leaves blind pins** (15 -> 14) once declared.

## Proof at the final commit
- Fallback sites enumerated by touching each file and reading `verify_changed --base HEAD --plan`:
  8 plugin `__init__.py` + fixture `__init__.py` (`load site:`), 4 plugin submodules (empty
  selection), `backend/app/plugins/host.py` (false `load site:`), `backend/vulture_whitelist.py`
  (`no importer:`).
- Selection on the same probes, base `dc03238a2` -> lane tip (universe 889 test files):
  `shorts.py` suite -> **8 selected** (declared); `youtube/__init__.py` suite -> **8**;
  `youtube/plugin.toml` doc-only -> **8**; `vulture_whitelist.py` suite -> **1** (declared);
  `secretdemo/__init__.py` suite -> **1**; `host.py` suite -> **81 selected** (imports);
  new undeclared plugin `plugins/newplug/newplug/__init__.py` -> still `load site:` -> suite.
- `make verify-changed BASE=HEAD` on a comment probe in `plugins/youtube/youtube/shorts.py`:
  `selected 8 of 889 ... by declared (1 changed file(s), 8 declared test(s))`, static 5.5 s +
  tests 20.4 s = 30.0 s, **green** (62 passed, 2 skipped DB); the 8 selected files run green.
- Owning tests: `scripts/tests/test_impact_base.py` + `test_blind_inventory.py` +
  `test_verify_changed.py` + `test_verify_changed_selection.py` + `test_impact_frontend.py` +
  `harness/tests/test_visibility_load_sites.py` + `test_visibility_impact.py` +
  `test_scenarios.py`: **102 passed**.
- Checks at the final commit: `make check-sizes`, `make verify-static`, seam
  (`harness.py check --fail-on-seam`), `scripts/rederive.py`, `make tip-audit`,
  `make log-lint` — see worklog/report for each exit.

## Next command
Nothing owed on the code; a review of this lane's diff against `dc03238a2`.
