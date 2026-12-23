# Subsystem: api — the HTTP entry boundary

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `backend/app/api/deps.py` · `backend/app/api/v1/` · `backend/app/main.py` · `backend/app/schemas/`

## Key contract/invariants
- Routers stay thin: validate, call a service, map the result; `pyproject.toml` `[tool.importlinter]` owns the import boundary and SQL lives in `backend/app/repositories/`.
- `backend/app/api/deps.py::require_user` is the one place a request becomes an authenticated user; `backend/app/api/deps.py::require_same_origin` enforces the origin rule. `docs/auth-and-api.md` owns the cross-cutting contracts.
- `openapi.json` owns routes, fields and responses; `docs/api-errors.md` owns the error wire.

## Call/data flow
- `backend/app/main.py` mounts every router under /v1; a route opens a request session (`backend/app/api/deps.py::get_session`), calls a service, and returns a schema from `backend/app/schemas/`.
- SvelteKit server helpers are the only caller; the worker has no HTTP surface (`docs/ARCHITECTURE.md`).

## Tests and commands
- `uv run pytest backend/tests/test_auth.py backend/tests/test_error_contract.py backend/tests/test_openapi_artefact_is_fresh.py -q`
- `uv run lint-imports`

## Known risks or uncertainty
- A new route must land in `openapi.json` and its error responses must follow `docs/api-errors.md`; `docs/user-flows.md` owns the request sequence.
