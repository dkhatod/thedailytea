# Lane telemetry-default-on — state (final)

Branch `lane/telemetry-default-on` off `origin/land/final5` (7d95332c6). All work committed:
default-on settings (`telemetry`, `telemetry_dir` = repo/harness-local/performance, aliases,
`telemetry_kinds` kinds selector), ingest hooks, lake spans PK source_id (v4 rebuild), compose-stages
empty note, docs, tests (backend/tests/test_telemetry_defaults.py,
harness/tests/test_visibility_span_key.py), pins re-derived and walls refreshed.
Checks: verify-changed BASE=7d95332c6 green (2086 passed); check_sizes --changed green; static_delta
green; rederive + walls green; tip-audit --require-tip at the final commit.
