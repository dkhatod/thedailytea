# Homepage and sources separation

> **Partly expired.** Keep home focused on opening papers. The instructions below to manage an account-wide source list are historical. [ADR-0140](adr/0140-sources-belong-to-a-paper.md) places source management in a paper. When a paper is available, the [old route](../frontend/src/routes/sources/+page.server.ts) forwards to its source list and preserves the query.

Original status: Approved by the requester on 2026-10-26. Implemented; `make verify-full` passed on the approved longer run, including both 200-test Chromium browser invocations after edition-view status was added. Focused homepage checks also pass in WebKit. Firefox remains a manual validation step.

## Intent and agreed scope

Make `docs/mockups/homepage/homepage.html` the visual reference for the real signed-in `/home` page. Move the existing `/home` source-management experience to `/sources` without losing its actions, settings popup, validation, job polling, or latest-edition link. The root route keeps its existing signed-in redirect to `/home`.

The user approved browser-only weather-location persistence across visits, subject to changing later. Do not implement account persistence or location history.

## Homepage

Reproduce the mockup's warm paper palette, newspaper masthead, dateline, navigation, greeting, cover shelf and wooden rails, Covers/List toggle, quiet states, and colophon. Support narrow screens, keyboard navigation, and reduced motion. Use the existing application typography where possible; do not introduce remote font tracking merely to match the mockup.

Use real available paper and edition data. The current homepage loader exposes the default paper, its sources, and newest edition. Start with that supported contract; render its single-paper hero rather than inventing additional papers or extending backend APIs. Never fabricate story headlines, source counts, reading-time estimates, unread states, or schedules. If available edition metadata does not include a headline, present the paper name and edition number instead. A future multi-paper API can feed the same view model.

The section heading is `New today`, as requested. Read status means the edition was opened successfully in this browser, not finished. Both cover and list presentations show `Read` or `New today` (the unopened state), keyed by stable paper ID and edition number in browser storage. Hover/prefetch and failed reader loads never mark a view. Returning home, storage events from another tab, focus and page restoration refresh status. Blocked or malformed storage shows `Status unavailable`, not an invented read state. Clearing browser data resets this local history; there is no account/cross-device sync. The displayed composition date remains the edition's actual date.

Covers and list entries navigate to the existing canonical edition reader. No mock reader modal. With no edition, show an honest empty state linking to `/sources` to generate one. Backend failure is distinct from an empty edition list. Existing authentication remains required.

Navigation must point only to implemented destinations: Home, Sources, and existing paper settings when available. Exclude mock navigation destinations and the Lab controls. Generation remains accessible on `/sources`, not a duplicate form on the new homepage.

## Source-management migration

Move the existing route controller, server actions, overview, and associated tests to `/sources`. Update source-settings path helpers, form actions, compose-job redirects, popup close links, and callers that intend source management. Preserve reader wordmarks and successful login/onboarding redirects to `/home`. Add a clear Home/Sources navigation path on the source-management screen.

Builder decision: update the old `/home?settings=...` entry point to redirect to the equivalent `/sources` URL where practical, so saved settings links are not silently ignored. Do not retain duplicate mutation actions at `/home`.

## Weather and privacy

The default is neutral: no invented weather, no automatic location prompt, and no location lookup before a choice exists. Show a location control explaining that coordinates are sent to the weather provider.

Offer `Use my location`, manual city search, `Change location`, and `Clear location`. Browser geolocation is a one-time lookup, never a watch. Permission denial and unsupported geolocation leave manual selection available. Manual city results require explicit selection, including region/country labels to distinguish matching names.

Builder decision: use Open-Meteo forecast and geocoding endpoints, with visible provider attribution. These external requests disclose the browser's IP address and selected coordinates or city query to the provider. No API key or paid service is added. Provider availability, rate limits, and deployment terms remain external constraints; verify suitability before release. Prefer direct browser requests for this optional integration, with no credentials, fixed provider origins, bounded timeouts, and explicit error handling. FastAPI remains internal and is not involved.

Persist only a versioned location record (display label and coordinates rounded to approximately city-level precision) in localStorage. Validate stored values and handle unavailable storage. No weather or coordinates in logs, URLs, cookies, or account records. Do not share location via application-server requests. Clearing removes the record and cancels outstanding weather work. Do not silently re-request geolocation on later visits; weather uses the remembered place until changed.

Keep storage, weather-code mapping, and provider calls in separate small modules so account-level persistence can replace the storage adapter later without redesigning presentation.

Fetch current weather once when a saved location is restored or changed. Do not poll or make this finite newspaper a live dashboard. Display the place, temperature, conditions, and observation time. Failed or stale weather uses the neutral presentation with an actionable retry; do not label old weather as current. Abort obsolete requests so responses for a previous place cannot replace a newer selection.

## Animation

Requester correction approved: the delivery is a full-screen entrance, not an inline homepage section. Port the original mockup SVG artwork, scenery, bicyclist throw, rolling paper, and unfolding/zooming sheet with its original geometry and timing. Latest requester correction: play only on the first homepage arrival after successful login or completed signup setup. A short-lived HTTPOnly pending-delivery cookie is consumed by the homepage loader. Ordinary Home clicks, subsequent visits, reloads, and history navigation must not replay the scene. Preserve required signup onboarding, then redirect successful setup to `/home` rather than directly to the reader. A small bottom-centered Skip button and Escape dismiss the scene. Completion reveals the real homepage; no inline delivery strip or Replay control. Show a compact mockup-style weather chip in the masthead dateline at the top right, including icon, temperature, condition and selected place when available. Clicking the chip opens optional location settings in a popover; do not let setup dominate the newsstand. Missing/failed weather shows a neutral set-location control, never invented conditions.

Map provider weather codes deterministically to supported themes; missing or unknown codes use neutral. Avoid flashing lightning. Keep homepage controls inert only while the entrance is playing. Do not steal focus on initial arrival; constrain Tab to Skip while modal, and restore focus to the homepage heading if the departing scene owned it. No-JavaScript rendering keeps the homepage accessible without an overlay.

Honor `prefers-reduced-motion`: static weather and bypass the full-screen entrance immediately, including if the preference changes during playback. Favor opacity and translation of decorative graphics rather than scaled live text. Decorative layers must ignore pointer events and be hidden from assistive technology. Timers and requests are cleaned up on navigation.

Firefox needs manual validation in this environment; Chromium/WebKit results are not Firefox evidence. This change must not modify the reader's gallery motion implementation.

## Verification and exclusions

Tests must prove source actions and settings links target `/sources`, authentication and root redirects remain intact, real edition links work, and empty/error states do not invent content. Test storage validation, denied geolocation, weather-code mapping, failed requests, stale-response cancellation, manual location selection, clear, and reduced-motion behavior. Run Svelte autofixer and targeted unit/browser checks before broader repository gates.

Run `make verify-full` before declaring READY_FOR_REVIEW. Record environment blockers rather than bypassing gates. No backend schema, plugin, composer, reader layout, account preference, continuous tracking, location history, demo data, or nonexistent navigation is part of this work.
