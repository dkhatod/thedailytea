# Optional browser weather

## Parent interface

```svelte
<script lang="ts">
  import WeatherPanel from '$lib/weather/WeatherPanel.svelte';
  import WeatherBackdrop from '$lib/weather/WeatherBackdrop.svelte';
  import type { WeatherTheme } from '$lib/weather/weather';

  let theme = $state<WeatherTheme>('neutral');
</script>

<div class="weather-scene">
  <WeatherBackdrop {theme} />
  <div class="content">
    <WeatherPanel onweather={(next) => { theme = next; }} />
    <!-- Page content -->
  </div>
</div>

<style>
  .weather-scene { position: relative; isolation: isolate; }
  .content { position: relative; }
</style>
```

`WeatherPanel` accepts optional callback props:
- `onweather?: (theme: WeatherTheme) => void`
- `onobservation?: (observation: { weather: Weather; place: WeatherLocation } | null) => void`
- `onunit?: (unit: TemperatureUnit) => void`
It is a callback prop, not a DOM/custom event. `WeatherTheme` is also re-exported
from the component module. The union is `neutral | clear | heat | cloudy | rain |
thunder | snow | blizzard | fog | wind`.

Initialize the parent's theme to `neutral`. The panel calls back with `neutral`
on mount, before loading a new place, when changing/clearing location, on
failure, when the observation expires, and on unmount. A successful observation
calls back with its mapped theme (unknown provider codes map to `neutral`).

`WeatherBackdrop` has one optional prop: `theme?: WeatherTheme`, default
`neutral`. Put it before relatively positioned page content inside an isolated
container. Its fixed, viewport-wide decorative layer sits at z-index 0; the page
content should sit above it (the homepage uses z-index 2). It is hidden from
accessibility APIs and ignores pointer events. Thunder uses a gradual nine-second
lightning glow/bolt instead of the mockup's rapid full-screen flashes. The
mockup-derived motifs include sunlight, drifting clouds, rain, falling snow and
drifts, fog bands, wind streaks and leaves. Counts and intensity follow the mockup:
80 rain versus 140 thunder drops, 60 snow versus 170 blizzard flakes, 7–13-second
snowfall versus 1.4–3-second diagonal blizzard travel, three fog bands, 26 wind
gusts and 12 colored leaves. All animated motifs pause together and are static
or hidden under reduced motion. A compact, keyboard-accessible
Pause/Resume control is fixed at the bottom right for animated themes, so weather
changes do not shift the page layout. It pauses all decorative motion without changing the observation
or theme callback. Pause state is local to the component and survives theme changes.
Under reduced motion decoration stays static and the unnecessary pause control is
hidden. Do not put the entire component inside an `aria-hidden` or pointer-disabled
parent, because it now includes an interactive control. No global styles or body
attributes are changed. Panel background can be customized with
`--weather-panel-background` (default warm paper).
At night the shared backdrop uses `docs/mockups/homepage/night-mode.html` as its
reference for the warm sky, crescent, stars and lamplight.
Clouds, precipitation and fog dim the moon and stars; the
stars stay fixed, while the moon and its glow scroll away with the page.
Sources, Archive and Profile use the Home heading palette on dark night
surfaces; text on light newspaper and source cards keeps its dark ink.

## Boundaries

- Browser APIs and automatic restoration only run on mount, never during SSR.
- When a panel update removes the currently focused control, focus moves to Change
  location (after selection) or the city input (after change/clear). Surviving
  controls and focus elsewhere are left alone, including on restore and background
  completion. Focus repair runs after the DOM update and is skipped on unmount.
- No provider requests until an explicit search/geolocation action or restoration
  of a valid remembered location. Device mode requests location once per
  authenticated session in the current app entry; a full reload starts a new
  entry. Revalidation and panel remounts use the saved location without another
  device request. Explicit device requests remain available. Manual and legacy
  preferences never request geolocation automatically.
- Provider requests go directly to fixed Open-Meteo origins without credentials.
  They contain the city query or rounded coordinates, as explained before opt-in.
  After an explicit device-location choice, a separate request sends rounded
  coordinates and the browser IP to BigDataCloud to resolve a city and region.
  The lookup times out after three seconds and never blocks the weather forecast;
  if it fails, the label remains `Your selected area`. The name is saved with the
  account preference. A stale result cannot overwrite a newer location or clear.
- The panel restores and saves account preferences through the same-origin
  `/api/weather/prefs` proxy. The account stores only a nullable location
  `{ version: 1, label, latitude, longitude }`, an `F` or `C` unit, and a
    `manual` or `device` mode, not
  observations or forecasts. Coordinates are rounded to two decimals; rounding
  does not anonymize a location, and the label and approximate coordinates are
  visible to the server operator. Legacy browser-storage preferences are not
  automatically imported into an account.
- Reads return an opaque session-bound write token. Every write carries the
  token from the reader's load; a missing, expired or changed session cannot
  receive queued choices. A layout-scoped queue orders writes and panel reloads
  across remounts. On an authentication or token conflict the panel discards
  its displayed place, stops saving and asks the reader to reload; it does not
  retry the choice for another account.
- Navigation, returning to a visible tab, and cross-tab session notifications
  clear the displayed place and solar state before reloading account settings.
  A late read from an earlier session is discarded or canceled without blocking
  the new session, and reloads wait for queued writes to settle. Cross-tab
  signals contain no account or location data;
  BroadcastChannel and storage notifications are best-effort, with visibility
  refresh as a fallback.
- The tab-local observation cache includes the account ID and rounded-coordinate
  key, never the write token. Navigation hides it until the session is verified.
  A changed session or account discards the in-memory observation; a cache
  restored after a page reload is used only for the same verified account.
  The login page and a current-session 401 remove this cache, including its
  account and coordinates. Temporary failures leave it hidden for a later
  verified retry; stale 401 responses cannot remove a newer session's cache.
- Display units default to Fahrenheit. `onunit` reports restoration and changes
  so the parent can format its weather chip consistently. Use the shared
  `formatTemperature` helper; provider data and theme thresholds stay in Celsius.
  Switching units does not fetch weather. Clearing the place keeps the unit choice.
- A failed device refresh retains the saved location and informs the reader. A
  successful refresh saves rounded coordinates and the resolved label. Clear resets
  mode to manual. Device location is never watched continuously.
- A restored/selected place triggers a forecast request, with a ten-second
  timeout. Search requires submit; choosing a result requires a separate button
  activation.
- Observations older than 90 minutes or over five minutes in the future are
  rejected. A one-shot expiry timer resets a displayed observation to neutral;
  it does not fetch. Errors offer manual retry.
- Clear cancels work and saves a null account location. A generation guard also
  ignores late geolocation callbacks and obsolete fetch responses. Unmount clears
  timers and aborts requests. Preference failures are reported in the panel.
- Open-Meteo supplies WMO codes, not hazard alerts. `heat` uses >=32°C for otherwise
  dry/non-fog conditions; `wind` uses >=40 km/h; `blizzard` is a decorative snow
  plus >=50 km/h theme, not a claim of an official blizzard warning.
- Profile appearance is stored per account as Auto, Day, or Night. Auto uses
  sunrise and sunset for the saved weather location and refreshes solar data
  when its forecast expires. If solar data is unavailable, it uses the device's
  local clock: day from 6 a.m. to 6 p.m. No new location permission is requested.

`weather.ts` exports pure location validation/rounding, WMO mapping, observation
validation, freshness helpers, and shared types. `preferences.ts` loads account
preferences and serializes writes. `panel-preferences.ts` manages one panel's
load, save and invalidation lifecycle. `storage.ts` retains the legacy storage adapter;
the account preference path does not import it. `provider.ts` exports provider
calls (injectable fetch) and pure city-result validation.

## Checks

From `frontend/`:

```sh
npm run test:unit -- --run src/lib/weather/weather.test.ts
node src/lib/weather/browser-check.mjs
./node_modules/.bin/svelte-check --tsconfig ./tsconfig.json
npx @sveltejs/mcp svelte-autofixer ./src/lib/weather/WeatherPanel.svelte
npx @sveltejs/mcp svelte-autofixer ./src/lib/weather/WeatherBackdrop.svelte
```
To check account appearance against a real backend, set `TDT_REAL_E2E_URL`,
`TDT_REAL_E2E_USERNAME`, and `TDT_REAL_E2E_PASSWORD`, then run
`npx playwright test tests/account-appearance-real.e2e.ts`. Use a disposable
account: this check changes its saved appearance to Night. Without these
variables the check is skipped.

The focused fake-backend suite can use
`npx playwright test --config playwright.appearance.config.ts tests/account-appearance-fake.e2e.ts`.

The standalone browser check bundles in memory, starts no server, mocks all
provider responses and geolocation, and uses existing Playwright Chromium and
WebKit installations. It tests no-request default, permission denial, explicit
manual selection, rounded persistence, restoration, provider failure, callback
reset, cancellation/clear, keyboard focus transfers, no focus theft on restore,
Pause/Resume animation, and reduced-motion decoration. No real provider data
or permission prompt is exercised. Firefox requires manual verification in this
environment. Real provider reachability, deployment CSP allowances and provider
terms/rate-limit suitability must be checked before release.
