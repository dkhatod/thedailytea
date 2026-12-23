# Subsystem: onboarding — starter catalog and first-paper preparation

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `backend/app/onboarding/catalog.py` · `backend/app/onboarding/configured_defaults.py`

## Key contract/invariants
- `backend/app/onboarding/catalog.py::STARTER_SOURCES` is versioned repository data; `backend/app/onboarding/configured_defaults.py::CONFIGURED_DEFAULTS` is the configured default set. The mix is curated, not a ranking (`docs/onboarding.md`).
- Preparation and selection writes are service-owned: `backend/app/services/onboarding_prepare.py` and `backend/app/services/onboarding_setup.py`; the request sequence is `docs/user-flows.md`.

## Call/data flow
- The onboarding API routes call the onboarding services; the catalog feeds the prepare and create endpoints described in `docs/onboarding.md`.

## Tests and commands
- `uv run pytest backend/tests/test_onboarding_catalog.py backend/tests/test_onboarding_selection.py -q`
- `uv run pytest backend/tests/test_onboarding_db.py -q`

## Known risks or uncertainty
- `backend/app/onboarding/configured_defaults.py` is data, not a hidden second catalog; a default change updates `docs/onboarding.md` and the catalog tests.
