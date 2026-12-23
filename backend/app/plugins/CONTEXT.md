# Subsystem: plugins — the plugin SDK boundary and host

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `backend/app/plugins/sdk.py` · `backend/app/plugins/manifest.py` · `backend/app/plugins/host.py` · `backend/app/plugins/feedparse.py`

## Key contract/invariants
- `backend/app/plugins/sdk.py::FetchContext` is the complete plugin surface and `backend/app/plugins/sdk.py::SDK_VERSION` pins the contract; `backend/app/plugins/manifest.py::check_sdk_range` checks each manifest.
- The plugin import boundary is `pyproject.toml` `[tool.importlinter]`; plugin failures are typed by `backend/app/plugins/sdk.py::TypedFailure` and `backend/app/plugins/errors.py::ManifestError` covers manifest refusals.
- `docs/plugins.md` owns the manifest, item and fetch contracts; `docs/extension-seams.md` owns reserved seams.

## Call/data flow
- The worker scans plugin folders and `backend/app/plugins/host.py::PluginHost` validates manifests with `backend/app/plugins/manifest.py::load_manifest`, writes catalog rows, and calls each plugin's fetch entry point; shared feed parsing is `backend/app/plugins/feedparse.py`.

## Tests and commands
- `uv run pytest backend/tests/test_plugins_sdk.py backend/tests/test_plugins_manifest.py backend/tests/test_plugins_host.py -q`
- `uv run lint-imports`

## Known risks or uncertainty
- `backend/app/plugins/sdk.py::FetchContext` members are asserted by `backend/tests/test_plugins_sdk.py`; adding a member is a contract change, not a helper addition.
