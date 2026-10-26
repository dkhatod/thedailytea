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

`WeatherPanel` has one optional prop: `onweather?: (theme: WeatherTheme) => void`.
It is a callback prop, not a DOM/custom event. `WeatherTheme` is also re-exported
from the component module. The union is `neutral | clear | heat | cloudy | rain |
thunder | snow | blizzard | fog | wind`.

Initialize the parent's theme to `neutral`. The panel calls back with `neutral`
on mount, before loading a new place, when changing/clearing location, on
failure, when the observation expires, and on unmount. A successful observation
calls back with its mapped theme (unknown provider codes map to `neutral`).

`WeatherBackdrop` has one optional prop: `theme?: WeatherTheme`, default
`neutral`. Put it before relatively positioned page content inside a positioned
container. Its decorative absolute layer is hidden from accessibility APIs,
ignores pointer events, and has no lightning/flashing. A visible, keyboard-accessible
Pause/Resume weather animation button sits outside that layer in normal flow for
animated themes. It pauses all decorative motion without changing the observation
or theme callback. Pause state is local to the component and survives theme changes.
Under reduced motion decoration stays static and the unnecessary pause control is
hidden. Do not put the entire component inside an `aria-hidden` or pointer-disabled
parent, because it now includes an interactive control. No global styles or body
attributes are changed. Panel background can be customized with
`--weather-panel-background` (default warm paper).

## Boundaries

- Browser APIs and automatic restoration only run on mount, never during SSR.
- When a panel update removes the currently focused control, focus moves to Change
  location (after selection) or the city input (after change/clear). Surviving
  controls and focus elsewhere are left alone, including on restore and background
  completion. Focus repair runs after the DOM update and is skipped on unmount.
- No provider requests until an explicit search/geolocation action or restoration
  of a valid remembered location. Geolocation is never re-requested on restore.
- Direct, credential-free requests only to fixed Open-Meteo origins; no backend,
  account, logging, cookies, or application URL changes. Provider requests contain
  the city query or rounded coordinates, as explained before opt-in.
- Only `{ version: 1, label, latitude, longitude }` is persisted under
  `dailytea.weather.location.v1`; coordinates are rounded to two decimals.
- A restored/selected place triggers one forecast request, with a ten-second
  timeout. No polling, watch, or automatic retry. Search requires submit; choosing
  a result requires a separate button activation.
- Observations older than 90 minutes or over five minutes in the future are
  rejected. A one-shot expiry timer resets a displayed observation to neutral;
  it does not fetch. Errors offer manual retry.
- Clear cancels work and removes storage. A generation guard also ignores late
  geolocation callbacks and obsolete fetch responses. Unmount clears timers and
  aborts requests. Storage failures leave the feature usable for the visit and
  clearly warn if a saved location could not be removed.
- Open-Meteo supplies WMO codes, not hazard alerts. `heat` uses >=32°C for otherwise
  dry/non-fog conditions; `wind` uses >=40 km/h; `blizzard` is a decorative snow
  plus >=50 km/h theme, not a claim of an official blizzard warning.

`weather.ts` exports pure location validation/rounding, WMO mapping, observation
validation, freshness helpers, and shared types. `storage.ts` is a replaceable
storage adapter. `provider.ts` exports provider calls (injectable fetch) and pure
city-result validation.

## Checks

From `frontend/`:

```sh
npm run test:unit -- --run src/lib/weather/weather.test.ts
node src/lib/weather/browser-check.mjs
./node_modules/.bin/svelte-check --tsconfig ./tsconfig.json
npx @sveltejs/mcp svelte-autofixer ./src/lib/weather/WeatherPanel.svelte
npx @sveltejs/mcp svelte-autofixer ./src/lib/weather/WeatherBackdrop.svelte
```

The standalone browser check bundles in memory, starts no server, mocks all
provider responses and geolocation, and uses existing Playwright Chromium and
WebKit installations. It tests no-request default, permission denial, explicit
manual selection, rounded persistence, restoration, provider failure, callback
reset, cancellation/clear, keyboard focus transfers, no focus theft on restore,
Pause/Resume animation, and reduced-motion decoration. No real provider data
or permission prompt is exercised. Firefox requires manual verification in this
environment. Real provider reachability, deployment CSP allowances and provider
terms/rate-limit suitability must be checked before release.
