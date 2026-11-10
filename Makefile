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
.PHONY: verify-fast verify-full verify-docs setup-browsers
setup-browsers:
	cd frontend && npm run test:e2e:install

verify-docs:
	uv run harness/bin/harness.py check --fail-on-seam
	uv run harness/bin/harness.py scrub
	uv run pytest harness/tests -q

verify-fast:
	uv run ruff check .
# project-excludes must come from the CLI: pyrefly 1.3 ignores it in pyproject.toml
# (facebook/pyrefly#1389). harness-local/ is gitignored scratch holding probes that
# run under a separate interpreter; frontend/scripts/ is hand-run tooling (font
# subsetting) that imports build-time-only deps not in the project env.
	uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**' --project-excludes 'scripts/composition_workbench/**'
	uv run lint-imports
	uv run pytest backend/tests harness/tests -x -q -m "not slow"
# The composition workbench: a plan that agrees with itself is not evidence, so its
# round-trip check (every block of every printed item appears in the drawn page)
# runs on every gate, not on request.
	uv run pytest scripts/composition_workbench/tests -q
	cd frontend && npm run check

verify-full: verify-fast
	uv run pytest backend/tests harness/tests -q -m slow
	cd frontend && npm run test
	@echo "Docker boot runs in CI; see .github/workflows (OpenAPI drift runs in the backend job)"

# --- Composition workbench (scripts/composition_workbench/README.md) ---
# Composes a scenario with every registered experiment and writes a local gallery.
# PYTHONPATH=backend, because one experiment calls the production layout solver.
.PHONY: workbench workbench-test workbench-serve
workbench:
	PYTHONPATH=backend uv run python scripts/composition_workbench/run.py $(ARGS)

workbench-test:
	PYTHONPATH=backend uv run pytest scripts/composition_workbench/tests -q

# The dashboard is a dev route in the app: `make dev-web`, then /workbench.
# This target only exists for the standalone HTML fallback gallery.
workbench-serve:
	python3 -m http.server 8830 --bind 127.0.0.1 --directory scripts/composition_workbench/.out

# --- Harness shortcuts ---
.PHONY: harness-digest harness-promote
# Open questions a delegated agent is waiting on. A subagent cannot reach the UI, so it
# asks through harness-local/questions.md; this prints what is still unanswered.
questions:
	python3 scripts/questions.py

# Task claims against evidence: does every claim name a probe that exists, and does the file say
# what is not proved? Reports a legacy task in progress; fails a task at READY_FOR_REVIEW or DONE.
audit-tasks:
	uv run python scripts/audit_tasks.py

# The same audit, failing on a task at READY_FOR_REVIEW or DONE. Legacy tasks are the backlog this
# prints; only new work is held to it.
audit-tasks-strict:
	uv run python scripts/audit_tasks.py --strict

harness-digest:
	uv run harness/bin/harness.py digest --week $(ARGS)

harness-promote:
	uv run harness/bin/harness.py promote list $(ARGS)

.PHONY: docs docs-openapi docs-validate docs-drift

docs-openapi:
	uv run python backend/app/export_openapi.py
	cd frontend && npx -y openapi-typescript@7.13.0 ../openapi.json -o src/lib/api/generated/client.ts

docs-validate:
	# The validators these lines used to call (scripts/validate_catalog.py,
	# scripts/validate_layouts.py) never landed. The checks live as tests: the §11
	# catalog and the §12 paper presets are validated there against the schema.
	uv run pytest backend/tests/test_onboarding_catalog.py backend/tests/test_default_paper.py -q

docs: docs-openapi docs-validate

# `docs-drift` is what CI gates on: regenerate, then fail if the committed
# artefacts differ. It does not depend on `docs-validate`, so a missing validator
# cannot block the drift check.
docs-drift: docs-openapi
	git diff --exit-code openapi.json frontend/src/lib/api/generated
