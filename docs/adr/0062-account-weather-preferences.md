# ADR-0062: Account weather preferences

- **Status:** accepted
- **Date:** 2026-11-08
- **Deciders:** Project owner
- **Related:** TASK-PG0012, TASK-PG0016, ADR-0026

## Context

A signed-in reader needs to restore weather settings across devices without storing forecasts or precise device coordinates.

## Decision

Store at most one weather preference row per user, deleted with the account. Store a temperature unit and either no location or a versioned location with a label and latitude and longitude rounded to two decimal places. Enforce complete locations, coordinate ranges, and known units in the database. An absent row means unsaved defaults: no location and Fahrenheit. The authenticated API replaces the full preference set and scopes every query to the current user. It does not store observations.

For TASK-PG0016, extend the preference contract across the API, service, and repository with an explicit location mode: `manual` or `device`. A manual location remains fixed until the reader changes it. A device location requests a fresh device position on app entry or reload, subject to browser permission; it does not continuously track movement. If the request fails, use the last saved location and tell the reader it may not be current. Clear resets the location and mode to the manual default while retaining the unit. Existing records and older clients default to manual so existing locations do not silently opt in to geolocation. A fresh device result updates the saved rounded location. Use a new migration rather than changing an already-applied migration.

## Consequences

### Positive

- Settings can be restored without retaining weather observations or full coordinate precision.
- Database constraints and account deletion protect the stored state.

### Negative

- A location label and approximate coordinates still reveal potentially sensitive location information to the server operator.
- Two decimal places reduce precision but do not anonymize a location.
- Device mode requests location again on entry; permissions differ by browser and device. Explicitly disclose this behavior.

### Neutral

- Clearing a location keeps the unit and saved preference row.

## Alternatives considered

- **Device-only storage:** does not restore settings across devices.
- **Store forecasts:** serves stale data and retains more information than needed.
- **Infer mode from the location label:** labels can change and cannot establish consent to request device location.

## References

- `docs/data-model.md`
- `docs/auth-and-api.md`
