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
- **Sabotage:** `blind-inventory-pin-ratchet` re-anchored to 14 -> 15, and four rows added for the
  new guards (`declared-plugin-load-site-ignored`, `plugin-loader-called-a-load-site`,
  `plugin-edge-pin-row-missing`, `declared-submodule-tests-dropped`) — each BITE.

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
  tests 20.4 s = 30.0 s, **green** (62 passed, 2 skipped DB).
- Owning tests: impact/blind/verify_changed/frontend/visibility/scenarios: **102 passed**.
- Sizes: `check_sizes.py --changed dc03238a2` 0 over budget (`impact.py` 698/700,
  `sabotage_catalogue_gates.py` 697/700).
- Static: `make verify-static-changed BASE=dc03238a2` green; seam:
  `harness.py check --fail-on-seam --base dc03238a2` no seam touches.
- `make verify-changed BASE=dc03238a2` at the lane tip: selected 13 of 889 (imports + 2 changed
  test files + 1 declared census file -> 2 declared tests); the 2 reds at the pre-refresh tree were
  `test_tip_audit.py` wall stamps, cleared by `scripts/rederive.py` at the final commit.
- `scripts/rederive.py` at the final commit: census/projection quotes/walls refreshed;
  `make tip-audit ARGS=--require-tip`: walls ok, only `suite_green.json` stale (no land-suite in a
  lane); `make log-lint`: this lane's log green (27 pre-existing reds are other lanes, unchanged from base `dc03238a2`).

## Next command
Nothing owed on the code; a review of this lane's diff against `dc03238a2`.
