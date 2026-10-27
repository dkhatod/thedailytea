# --- Setup (README.md, Setup) ---
# setup.sh bootstraps uv if missing, then runs scripts/setup.py.
# Non-interactive: make setup ARGS="--db cloud --test-db skip"
.PHONY: setup setup-check
setup:
	bash scripts/setup.sh $(ARGS)

setup-check:
	bash scripts/setup.sh --check

# --- Local dev servers (README.md, Setup) ---
# Ports come from .env (API_PORT, WEB_PORT); defaults 8000/5173.
API_PORT := $(or $(shell sed -n 's/^API_PORT=//p' .env 2>/dev/null),8000)
WEB_PORT := $(or $(shell sed -n 's/^WEB_PORT=//p' .env 2>/dev/null),5173)

.PHONY: dev-api dev-web dev-worker
dev-api:
	uv run uvicorn app.main:create_app --factory --reload --port $(API_PORT)

dev-web:
	cd frontend && npm run dev

dev-worker:
	RUN_WORKER=1 uv run python -m app.worker

# --- Verification (§13 CI gates) ---
.PHONY: verify-fast verify-full
verify-fast:
	uv run ruff check .
# project-excludes must come from the CLI: pyrefly 1.3 ignores it in pyproject.toml
# (facebook/pyrefly#1389). harness-local/ is gitignored scratch and holds probes
# that run under a separate interpreter, so it is not project source.
	uv run pyrefly check . --project-excludes 'harness-local/**'
	uv run lint-imports
	uv run pytest backend/tests harness/tests -x -q -m "not slow"
	cd frontend && npm run check

verify-full: verify-fast
	uv run pytest backend/tests harness/tests -q
	cd frontend && npm run test
	cd frontend && npm run test:e2e
	@echo "Docker boot runs in CI; see .github/workflows (OpenAPI drift runs in the backend job)"

# --- Harness shortcuts ---
.PHONY: harness-digest harness-promote
harness-digest:
	uv run harness/bin/harness.py digest --week $(ARGS)

harness-promote:
	uv run harness/bin/harness.py promote list $(ARGS)

.PHONY: docs docs-openapi docs-validate docs-drift

docs-openapi:
	uv run python backend/app/export_openapi.py
	cd frontend && npx -y openapi-typescript@7.13.0 ../openapi.json -o src/lib/api/generated/client.ts

docs-validate:
	uv run python scripts/validate_catalog.py     # §11 entries against schema
	uv run python scripts/validate_layouts.py     # presets: front_page, single_column, compact

docs: docs-openapi docs-validate

# `docs-validate`'s scripts (validate_catalog.py, validate_layouts.py) do not
# exist yet; keep drift independent of them so the CI gate works today.
docs-drift: docs-openapi
	git diff --exit-code openapi.json frontend/src/lib/api/generated
