# Subsystem: platform — the cross-cutting error kernel and request ids

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `backend/app/platform/errors/`

## Key contract/invariants
- `backend/app/platform/errors/registry.py::REGISTRY` is the closed catalog of error codes; `backend/app/platform/errors/handlers.py::install_error_handlers` renders RFC 9457 responses.
- `backend/app/platform/errors/request_ids.py::ensure_request_id` owns the request id echoed in header and body; `docs/api-errors.md` owns the wire contract and categories.
- No business logic lives here; layers raise `backend/app/core/errors.py::AppError` and the boundary translates it.

## Call/data flow
- `backend/app/main.py` installs the handlers; `backend/app/platform/errors/wire.py::problem` builds the problem body; tests assert the registry and OpenAPI agreement.

## Tests and commands
- `uv run pytest backend/tests/test_error_contract.py backend/tests/test_error_contract_db.py -q`

## Known risks or uncertainty
- An unregistered error code returns 500 with no detail; a new code is a catalog row in `backend/app/platform/errors/registry.py` first.
