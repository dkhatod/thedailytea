# ADR-0063: Account appearance preference

- **Status:** Accepted
- **Date:** 2026-11-09
- **Deciders:** Project owner
- **Related:** TASK-PG0018, ADR-0062

## Context

Readers can choose Auto, Day or Night. The interim implementation stores the choice in browser local storage. It is shared by accounts using that browser, does not follow the reader to another device, and may be unavailable. The weather context consumes the choice independently of the weather location and condition.

## Decision

After this ADR is accepted, store one appearance preference per user, separate from weather and notebook preferences. Permit `auto`, `day` and `night`; absent rows default to `auto`. Add a migration with a user foreign key, account-deletion cascade and database constraint for the allowed values. Scope every repository query to the authenticated user.

Provide authenticated GET and PUT endpoints through the existing SvelteKit proxy pattern. GET returns the session-resolved user ID, `{saved, preferences: {time_preference}}`, and an opaque, unguessable session-bound write token. PUT validates and replaces `{time_preference}` only when `X-Appearance-Token` matches the current session; missing or mismatched tokens return 409 without a write. The token is not derived from a user ID. On rejection the client discards pending choices, reloads the active session, and informs the reader without automatically retrying. Responses are private and not cached. The preference owner supplies the value to `HomeWeather.timePreference`; solar resolution remains separate. The browser never calls FastAPI directly.

For migration from the interim browser choice, an existing saved account value wins. If the account has no saved value and the browser contains a valid explicit choice, offer it for import rather than silently assigning a device-shared choice to an account. Once imported or declined, the account value is authoritative. Do not delete the local value until a successful import or an explicit decline. Define failure and retry behavior in the implementation.

Until acceptance, local storage is an interim device-only choice. It defaults to `auto`, handles unavailable storage, and must not be presented as account persistence.

## Consequences

### Positive

- A saved choice follows the account without coupling it to weather settings.
- Explicit import avoids silently transferring a choice between accounts on a shared browser.

### Negative

- The account feature needs a migration, API, and error handling. The interim choice is not account-scoped.
- A local choice can appear only after client startup and may cause a visual change.

### Neutral

- Auto uses the existing solar resolver; this decision does not change its fallback or location behavior.

## Alternatives considered

- **Keep local storage only:** does not follow the reader across devices.
- **Add appearance to weather preferences:** couples independent controls and risks overwriting full weather snapshots.
- **Automatically import local storage:** may copy another account's choice on a shared device.

## References

- `docs/auth-and-api.md`
- `docs/data-model.md`
- `docs/adr/0062-account-weather-preferences.md`
