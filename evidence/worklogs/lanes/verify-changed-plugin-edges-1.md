# verify-changed-plugin-edges-1 — work log

**Wall clock:** 2026-12-17T20:41:24-05:00 → 2026-12-18T02:20:00-05:00   **Commands:** 12   **Guarded seconds:** unknown
**Tip at start:** dc03238a2   **Tip at end:** (this lane tip)   **Files touched:** 9

## LOG

```jsonl
{"t": "2026-12-17T20:41:24-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "touch probe + uv run python scripts/verify_changed.py --base HEAD --plan on each plugins/**/*.py, backend/app/plugins/host.py, backend/vulture_whitelist.py", "exit": 1, "why": "enumerate fallback sites"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_impact_base.py scripts/tests/test_blind_inventory.py -q", "exit": 0, "why": "red-first fixtures"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"scripts/tests/test_impact_base.py scripts/tests/test_blind_inventory.py scripts/tests/test_verify_changed.py scripts/tests/test_verify_changed_selection.py scripts/tests/test_impact_frontend.py harness/tests/test_visibility_load_sites.py harness/tests/test_visibility_impact.py harness/tests/test_scenarios.py\"", "exit": 0, "why": "102 passed"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=HEAD (comment probe in plugins/youtube/youtube/shorts.py)", "exit": 0, "why": "selected 8 of 889 green"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"<the 8 declared youtube tests>\"", "exit": 0, "why": "62 passed 2 skipped"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"scripts/tests/test_vulture_ratchet.py\"", "exit": 0, "why": "8 passed"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=dc03238a2", "exit": 0, "why": "impact 698/700, catalogue 697/700"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=dc03238a2", "exit": 0, "why": "green"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base dc03238a2", "exit": 0, "why": "no seam touches"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py --only <4 new plugin edge entries>", "exit": 0, "why": "4/4 BITE"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins at final commit"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "only suite_green stale (never land-suite)"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "our log green; 27 pre-existing reds unchanged from base"}
```

## 1. Where I started, and why there

The caller is `scripts/verify_changed.py`: when `impact.select` returns `fallback` (or no tests) the
gate runs `make verify-fast` — 889 test files in this tree. The brief named plugin load sites and
`backend/vulture_whitelist.py`; I read `scripts/impact.py`,
`tdt_test_visibility/selector_closure.py` (`LOAD_SITES`, `DataEdge`, `is_declared`),
`harness/harness.toml` (`[[visibility.data_edges]]`), and the view.py edge review
(`scoped-static-citations-1-pass2`) before editing.

## 2. The recon that paid, and the recon that did not

Paid: touching every `plugins/**/*.py`, the fixture plugin, `backend/app/plugins/host.py` and
`backend/vulture_whitelist.py` and reading `verify_changed --base HEAD --plan` for each — that
enumerated all four fallback shapes:
- `plugins/*/*/__init__.py` (8 plugins) + fixture secretdemo: `load site: ... is opened by path`;
- `plugins/*/*/*.py` submodules (rss/paging, substack/archive, youtube/durations, youtube/shorts):
  attributed by imports but 0 tests reach them → empty selection → whole suite;
- `backend/app/plugins/host.py`: **`load site:` was false** — the loader is imported; the closure
  already read 81 tests but the fallback threw them away because `load_site_files` added
  `site.loader`;
- `backend/vulture_whitelist.py`: `no importer:` (pinned blind; really the argv of vulture,
  pinned by `scripts/tests/test_vulture_ratchet.py`).
Did not pay: grepping every test for a plugin id string (many use `plugin_id` as data only); the
owning tests are the ones that load the real plugins dir or read the manifest.

## 3. Decisions, and what decided them

- **Data rows, not a code rule.** The plugin edge is a loader/app fact, so one
  `[[visibility.data_edges]]` row per plugin folder (`plugins/<id>/**`) names its owning tests —
  the plugin's own tests plus `test_plugin_host_repo.py`, `test_plugins_catalog.py`,
  `test_dk0164_kind_vocabulary.py`; `test_onboarding_suggestions.py` where the starter catalog
  reads its schema/manifest. Rows for the fixture plugin and `backend/vulture_whitelist.py` too.
- **Declared beats load site.** `select()` ran `load site:` before the declared rung, so a
  declared plugin row could never win; the rung now skips files a row names (`is_declared`).
- **The loader is not a load site.** `load_site_files` dropped `site.loader` — the sentence was
  false for `host.py` and hid its real 81-test import edge. `declared_load_sites` still names the
  loader for `make impact`.
- **vulture_whitelist leaves blind_pins (15 → 14)** because a declared edge now places it.

## 4. Dead ends, with their price

- First fixture for the loader test failed `no importer:`: `scan_roots` was `["scripts"]`, so the
  fixture's `backend/` tree was never scanned for importers. Same for `plugins/` relative imports
  in the submodule fixture. Fixed by declaring the fixture layout the graph reads.
- Sabotage anchor: removing the vulture row from `blind_pins.json` broke
  `blind-inventory-pin-ratchet`'s `find='"pinned": 15,'` anchor (INEFFECTIVE on `tip-audit`).
  Re-anchored to 14→15 and added four new mutation rows for the new guards; each BITE.
- Size budgets: `impact.py` hit 701/700 and `sabotage_catalogue_gates.py` 717/700; trimmed
  docstrings and merged the removal-mutation test into the declared-edge test → 698 and 697.

## 5. What I could not find

No other python file routes to the whole suite beyond the cases above and the pinned blind list
(`impact.blind_files` = 14, all pinned). `plugin.toml` / `config.schema.json` were doc-only
before (not a fallback); they are now attributed by the same folder rows.

## 6. Where I waited

Capacity queue for the 8-test selection (~110 s at cpu 4/4 held by other lanes; the tests
themselves ran in 3.2 s).

## 7. What I would delete, and what I would keep

Keep the undeclared load-site fallback: a new plugin folder (`plugins/newplug/newplug/__init__.py`)
still prints `load site: ... is opened by path, not imported` and routes to the suite — the
mapping exists, the safety net stays. Nothing to delete; the `load_site_files` loader line was
the one false claim and it is gone.

## 8. What I would tell the next lane, in three lines

1. A plugin folder change selects its ~8 owning tests, not 889; run
   `verify_changed.py --base HEAD --plan` after touching one to see the list.
2. If you add a plugin, add its `plugins/<id>/**` row (and its tests) in
   `harness/harness.toml`; `test_blind_inventory.py` pins the existing rows and the sabotage
   catalogue has one mutation per new guard.
3. `make impact FILE=plugins/youtube/youtube/shorts.py` still shows fan-in 1 via the package; the
   branch selection comes from the declared row, not the closure.

> §10 backfilled by `ci-green-after-land76-1` (make log-lint red at 3b048f13b): the lane wrote none; values are `not_known` unless the worklog records the verb.

## 10. Tools I did not use, and why

- `make find` — not_known: the lane worklog records no use of it.
- `make explain` — not_known: the lane worklog records no use of it.
- `make cost` — not_known: the lane worklog records no use of it.
- `make verdict` — not_known: the lane worklog records no use of it.
- `make lanes` — not_known: the lane worklog records no use of it.
