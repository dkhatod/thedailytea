# Lane telemetry-default-on — state

Branch `lane/telemetry-default-on` off `origin/land/final5` (7d95332c6). Implemented: Settings
`telemetry` (on) / `telemetry_dir` (default `<repo>/harness-local/performance`) / `telemetry_kinds`;
config mixins; telemetry kinds + socket report split; worker ingest hooks via `worker_refresh`;
lake spans PK includes `source_id` (SCHEMA_VERSION 4, guarded rebuild); compose-stages EMPTY_NOTES;
docs updated. Tests green in owning files. Next: commit, `make verify-changed BASE=7d95332c6`,
`check_sizes --changed`, `static_delta --base`, rederive at final commit, tip-audit --require-tip.
