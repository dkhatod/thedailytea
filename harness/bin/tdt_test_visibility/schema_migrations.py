"""Additive lake migrations and indexes, executed after the table manifest."""

from __future__ import annotations

MIGRATIONS: tuple[str, ...] = (
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS skip_reason VARCHAR",
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS name_fingerprint VARCHAR",
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS total_us BIGINT",
    "ALTER TABLE test_coverage ADD COLUMN IF NOT EXISTS runner VARCHAR",
    "ALTER TABLE coverage_runs ADD COLUMN IF NOT EXISTS runner VARCHAR",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS killer VARCHAR",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS killer_reason VARCHAR",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS killer_cap_s INTEGER",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS killer_cap_mb INTEGER",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS killer_peak_mb INTEGER",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS killed_s DOUBLE",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS killed_count INTEGER",
)

INDEXES: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS product_spans_route_idx ON product_spans (route, ended_unix_ms)",
    "CREATE INDEX IF NOT EXISTS runs_started_at_idx ON runs (started_at)",
    "CREATE INDEX IF NOT EXISTS test_coverage_run_idx ON test_coverage (run_id)",
    "CREATE INDEX IF NOT EXISTS test_coverage_source_idx ON test_coverage (source_file)",
    "CREATE INDEX IF NOT EXISTS selection_runs_pr_idx ON selection_runs (pr)",
    "CREATE INDEX IF NOT EXISTS report_usage_name_idx ON report_usage (name)",
)
