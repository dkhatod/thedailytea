# Subsystem: reader client — draw the projected edition wire

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `frontend/src/lib/reader/` · `frontend/src/lib/reader/settings.ts` · `backend/app/schemas/reader.py`

## Key contract/invariants
- The reader draws the projected wire from the edition plan endpoint and never re-paginates or reads stored judge fields; `docs/reader.md` owns modes, camera, chrome and printing.
- Preference ownership is split: server preferences are `backend/app/schemas/reader.py`, device preferences live in `frontend/src/lib/reader/settings.ts`, account preferences are API-owned (`docs/auth-and-api.md`).
- Browser calls go through SvelteKit server helpers (`frontend/src/lib/server/api.ts`); the browser never calls FastAPI directly (`docs/ARCHITECTURE.md`).

## Call/data flow
- Edition routes load the payload and plan through `frontend/src/lib/server/api.ts`; components under `frontend/src/lib/reader/` render primitives, camera and gestures own movement, and `frontend/src/lib/reader/settings.ts` owns device persistence.

## Tests and commands
- `uv run pytest backend/tests/test_reader_prefs.py -q`
- `cd frontend && npm run test:unit -- src/lib/reader`

## Known risks or uncertainty
- A wire or plan contract change updates `docs/reader.md` and `docs/composition-engine.md` together; browser-local preferences are not server state.
