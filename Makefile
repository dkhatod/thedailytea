# --- Setup ---
# Bootstrap a checkout. Idempotent, so it doubles as a health check.
.PHONY: setup setup-check
setup:
	uv run python scripts/setup.py

setup-check:
	uv run python scripts/setup.py --check

# --- Verification (§13 CI gates) ---
# `check-scaffold` runs first: it reports which foundation pieces are missing.
# While TASK-0001-foundation.md is in active/ it is advisory (exit 0); once the
# foundation is done it fails `verify-fast` until the scaffold is complete.
.PHONY: check-scaffold verify-fast verify-full
check-scaffold:
	uv run python scripts/check_scaffold.py

verify-fast: check-scaffold
	uv run ruff check .
	uv run ruff format --check .
	# pyrefly 1.3 ignores project-excludes from config files (facebook/pyrefly#1389),
	# so the excludes are passed on the CLI.
	uv run pyrefly check . --project-excludes 'backend/migrations/versions/**' --project-excludes 'plugins/**'
	uv run import-linter lint --cache-dir .cache/import-linter
	# Seam gate, loose mode: touching a seam_warn path without a recall record
	# (in any active task file) or a passing rule sensor fails the build.
	uv run python harness/bin/harness.py check --fail-on-seam
	uv run python harness/bin/harness.py scrub
	# Generated docs must match the database (ADR-0004). Needs Postgres; the
	# script exits 0 with a note when no database is reachable, so a contributor
	# without one sees a skip rather than a failure (§1).
	uv run python scripts/gen_schema_doc.py --check
	uv run pytest backend/tests harness/tests -x -q -m "not slow"
	cd frontend && npm run check

verify-full: verify-fast
	uv run pytest backend/tests harness/tests -q
	cd frontend && npm run test
	cd frontend && npm run test:e2e
	@echo "OpenAPI/client drift + Docker boot run in CI; see .github/workflows"

# --- Harness shortcuts ---
.PHONY: harness-digest harness-promote
harness-digest:
	uv run harness/bin/harness.py digest --week

harness-promote:
	uv run harness/bin/harness.py promote

.PHONY: docs docs-openapi docs-validate docs-drift

# TODO(step 13): uncomment once scripts/export_openapi.py and the generated
# client exist. `check-scaffold` already reports them as missing.
# docs-openapi:
# 	uv run python scripts/export_openapi.py
# 	cd frontend && npx openapi-typescript openapi.json -o src/lib/api/generated/client.ts
#
# docs-validate:
# 	uv run python scripts/validate_catalog.py     # §11 entries against schema
# 	uv run python scripts/validate_layouts.py     # presets: front_page, single_column, compact
#
# docs: docs-openapi docs-validate
#
# docs-drift: docs
# 	git diff --exit-code openapi.json frontend/src/lib/api/generated

docs-openapi docs-validate docs docs-drift:
	@uv run python scripts/check_scaffold.py docs
