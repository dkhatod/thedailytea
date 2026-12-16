# E2E delete-candidate triage — all 41 witnesses hand-checked

Base: `land/final5` @ `3660b1e70` (worktree `/tmp/wt-e2et`, branch `lane/e2e-triage`).
Line numbers and slugs are as of `3660b1e70`. After `lane/demo-sample-removal` deleted the
sample edition, `routes/papers/edition.e2e.ts` reads `/papers/<profile>/editions/2` from the
stand-in API (`tests/fake-api.mjs`): row 12's test moved to `:108`, row 14's to `:135`, and
row 13's `an unknown edition is a 404` was demo-only and is deleted with the sample edition.
`/papers/demo/editions/42|999` no longer exists; fixture slugs are served by the stand-in API.
Candidates: the 41 `delete_candidate` rows printed by
`scripts/e2e_observation_class.py --json` (the classifier's `delete` class: a test whose
normalised assertion-quote set is a subset of its witness's, or of the same-file union).
Method: static read of every candidate and every witness directly in the `.e2e.ts` files
(setup, route, fixture, condition, assertion). Nothing was run, deleted or edited.

Verdict vocabulary (from `harness-local/agent-workflow/briefs/e2e-classify.md`):
- **true duplicate** — same route/fixture/state, same assertion; the witness really covers it.
- **different state** — same assertion text, different route/fixture/setup/condition.
- **keep** — witness shares no meaningful assertion, or the candidate is the only test of its state.

## Table

| # | candidate | witness | verdict | reason |
|---|---|---|---|---|
| 1 | `routes/archive/archive.e2e.ts:168` requires sign-in | `routes/login/tabs.e2e.ts:52` sign-in tab swaps the form back on /register | different state | candidate is `test.use({ javaScriptEnabled: false })` → `page.goto("/archive")` 303 to `/login`; witness is a JS `page.click('a[href="/login"]')` form-tab swap on `/register` |
| 2 | `routes/home/covers.e2e.ts:212` malformed edition marker reports Status unavailable rather than Read | `routes/home/covers.e2e.ts:185` blocked browser storage shows Status unavailable without blocking navigation | different state | setup: `localStorage.setItem(viewKey(3), "not-a-view-marker")` vs a `get()` that throws `SecurityError` — different fault, same `.list .chip` text |
| 3 | `routes/home/delivery.e2e.ts:327` reduced-motion first entry is consumed, not deferred until motion returns | `delivery.e2e.ts:219` naturally unfolds / `:152` masthead / `:390` JS-off entrance | keep | only test that sets `emulateMedia({ reducedMotion: 'reduce' })`, reloads at `no-preference` and expects `.delivery-scene` `toHaveCount(0)`; witnesses are no-preference or JS-disabled |
| 4 | `routes/home/weather.e2e.ts:125` a fresh login page purges weather without waiting for the API | `weather.e2e.ts:182` another tab invalidates a pending old-account weather read | different state | candidate holds `**/api/weather/prefs` on `page.goto('/login')` and polls sessionStorage null; witness signals via `BroadcastChannel` + `storage` from a second tab |
| 5 | `routes/home/weather.e2e.ts:140` an expired session removes the cached place without a logout navigation | `weather.e2e.ts:182` another tab invalidates a pending old-account weather read | different state | candidate routes `prefs` to `401 { code: 'session_expired' }` then posts `'expired-session'`; witness never 401s and asserts `Fahrenheit` enabled + `'A little weather with your paper?'` |
| 6 | `routes/home/weather.e2e.ts:235` a switched account cannot reuse the prior account forecast at the same place | `weather.e2e.ts:182` another tab invalidates a pending old-account weather read | different state | candidate switches to `e2e-b` at the *same* `PARIS` prefs and asserts `newForecasts` `toBe(1)` + theme `neutral`→`clear`; witness invalidates a pending old-account GET |
| 7 | `routes/page.svelte.e2e.ts:7` redirects to /login without a session cookie | `routes/login/tabs.e2e.ts:52` sign-in tab swaps the form back on /register | different state | candidate `page.goto('/')` with no cookie → `/login$`; witness is a JS tab click on `/register`, which already has no session |
| 8 | `routes/papers/edition.api.e2e.ts:70` an edition number the paper does not have is a 404 | `routes/home/covers.e2e.ts:171` failed reader navigation does not record a view | **true duplicate** | same route `/papers/00000000-0000-4000-8000-000000000001/editions/<unknown>` (7 vs 999), same fake-api fixture, same `expect(response?.status()).toBe(404)` |
| 9 | `routes/papers/edition.api.e2e.ts:75` a paper that is not the caller's is a 404 | `covers.e2e.ts:171` failed reader navigation | different state | candidate `goto('/papers/11111111-1111-4111-8111-111111111111/editions/1')` — a foreign profile; witness is an unknown edition on the caller's own paper |
| 10 | `routes/papers/edition.api.e2e.ts:116` a malformed edition id is a 404 | `covers.e2e.ts:171` failed reader navigation | different state | candidate `goto('/edition/not-a-uuid')` — the legacy `/edition/` route with a malformed id; witness is `/papers/<uuid>/editions/999` |
| 11 | `routes/papers/edition.e2e.ts:108` the reader wordmark links to home | `routes/home/weather.e2e.ts:878` temperature preference persists through reload and navigation | keep | only test of the wordmark link (`getByRole('link', { name: 'The Daily Tea' }).click()` → `toHaveURL('/home')`); witness's `/home` is a `goBack()` from `/sources` in a weather flow |
| 12 | `routes/papers/edition.e2e.ts:135` redirects to login without a session | `routes/login/tabs.e2e.ts:52` sign-in tab swaps the form back on /register | different state | candidate opens a fresh `browser.newContext()` (no cookie) and visits `/papers/demo/editions/42`; witness is a JS tab swap on `/register` |
| 13 | `routes/papers/edition.e2e.ts:143` an unknown edition is a 404 | `covers.e2e.ts:171` failed reader navigation | different state | candidate uses the sample slug `/papers/demo/editions/999` (`SAMPLE_EDITIONS: '1'`, `lib/server/editions.ts`); witness uses the fake-api UUID `/papers/${PAPER_ID}/editions/999` |
| 14 | `routes/papers/edition.e2e.ts:167` does not scroll sideways on a phone | `tests/reader.e2e.ts:868` first visit opens Single, with a two-row bar and no horizontal overflow | different state | candidate `setViewportSize({ width: 375, height: 812 })` on `/papers/demo/editions/42`; witness is the `narrow screen` describe (`390×844`, `hasTouch`, `isMobile`) on `openReader` (`/papers/contract/editions/1`) |
| 15 | `routes/papers/settings.v5.e2e.ts:139` does not open another paper's settings | `covers.e2e.ts:171` failed reader navigation | different state | candidate `goto('/papers/${OTHER_PROFILE}/settings')` → 404; witness is `/papers/${PAPER_ID}/editions/999` → 404 — different route and different condition |
| 16 | `routes/sources/connect-spotify.e2e.ts:167` one sign-in cannot be completed twice | `connect-spotify.e2e.ts:161` a return with no state at all is refused without asking the API | different state | candidate completes the real callback (`waitForURL(/connected=spotify/)`), then replays the returned callback URL (reused state); witness has no `state` param at all |
| 17 | `routes/sources/settings.e2e.ts:65` closes from the × and from Cancel on a direct-URL card, staying on the paper | `sources/settings.e2e.ts:197` / `:117` / `:41` | different state | candidate closes via `getByRole('link', { name: 'Close source settings' })` and `Cancel` after a `submit()` save; the @smoke witness at `:41` closes with `Escape` on the direct-URL card |
| 18 | `routes/sources/settings.e2e.ts:435` opens on pointerdown before the pointer is released | `sources/settings.e2e.ts:197` home popup preserves the original DOM, scroll, draft and focus | different state | candidate `page.mouse.down()` then `expect(dialog).toBeVisible()` before `mouse.up()` on `/sources`; witness opens by `trigger.click()` on `/sources?job=popup-working` |
| 19 | `routes/sources/settings.e2e.ts:448` opens the card from the keyboard | `sources/settings.e2e.ts:197` home popup preserves the original DOM, scroll, draft and focus | different state | candidate `.focus()` + `keyboard.press('Enter')` on the gear link; witness opens with a mouse click |
| 20 | `routes/sources/setup-card.e2e.ts:65` a valid city creates the source, closes the card and returns to the list | `routes/sources/setup-card.e2e.ts:57` cancel leaves no source and the url | different state | candidate awaits the `POST …/setupSource` response for a valid city and only then sees `/sources`; witness clicks the `Cancel` link — same URL/dialog assertions, different action and outcome |
| 21 | `tests/curated-parity.e2e.ts:260` the composer's own lead plan holds parity | `tests/curated-parity.e2e.ts:234` the drawn line is the composed line | different state | candidate `expectParity(page, 'lead')` (composed fixture `lead.json`, tracked); witness `expectParity(page, 'parity-skeleton')` — same helper text, different fixture |
| 22 | `tests/inside-line.e2e.ts:46` the columns edition draws the same line, with no token | `tests/inside-line.e2e.ts:17` the index row never hides a section entry | different state | candidate `goto('/papers/columns/editions/1')`; witness `goto('/papers/wideline/editions/8')` — same `[data-lead-token]` `toHaveCount(0)`, different fixture edition |
| 23 | `tests/magazine-motion.e2e.ts:171` the cover zoom button returns to the last focused spread | `tests/magazine-motion.e2e.ts:119` a trackpad pinch opens the pointed cover thumbnail | different state | candidate opens cover via `getByRole('button', { name: 'Open the cover' })` and uses `getByRole('button', { name: 'Zoom in' })`; witness ctrl+wheels over a thumbnail `Open B1,` |
| 24 | `tests/notebook/discovery.e2e.ts:359` saved reading discovery rejects a response after an account boundary | `discovery.e2e.ts:199` discards late search / `:236` narrow overlay Escape | different state | candidate swaps the cookie to `${session()}-b`, navigates to `/home`, releases, returns to `/notes`; witness keeps the same session and only delays search/attach |
| 25 | `tests/notebook/discovery.e2e.ts:411` retained query and acknowledgements while kept refresh is delayed | `discovery.e2e.ts:160` retains successful rows across a failed attachment and kept refresh | different state | candidate holds `GET **/api/notes/${note.id}/kept` (`if (route.request().method() === 'GET')`); witness holds the `PUT` attach for `forest-article` and 503s `wetland-article` |
| 26 | `tests/notebook/navigation.e2e.ts:185` pointer-blurred title stays protected until its deferred save completes | `navigation.e2e.ts:106` return waits for a pending note save, then permits a second navigation | different state | candidate fills `Note title` (blur on first `Home` click starts the deferred `PATCH`); witness types into `Markdown note` so the save is already pending on the first click |
| 27 | `tests/notebook/navigation.e2e.ts:207` an untouched focused title does not block departure | `navigation.e2e.ts:106` return waits for a pending note save | keep | only test that `title.focus()` (no edit) then leaves → `/home`; the witness's `toHaveURL(/\/home/)` is the endpoint of a pending-save flow |
| 28 | `tests/notebook/navigation.e2e.ts:214` reload confirmation retains an uncommitted title when dismissed | `navigation.e2e.ts:172` uncommitted title blocks internal departure / `:143` reload asks before leaving an unsaved draft | different state | candidate is reload (`beforeunload`) with an edited `Note title` retained via `toHaveValue('Uncommitted title')`; `:143` reloads with an unsaved *body* draft and `:172` tests internal departure |
| 29 | `tests/notebook/reading.e2e.ts:216` reading suggestion can be dismissed without attaching | `tests/notebook/reading.e2e.ts:228` reading context is explicit, preserves exact-version comments and returns to the article | different state | candidate clicks `getByRole('button', { name: 'Dismiss article suggestion' })`; witness clicks `Attach` — only the candidate asserts the suggestion can be dismissed without a kept source |
| 30 | `tests/notebook/shortcuts.e2e.ts:240` shortcut capture leaves composition and alternate modifiers alone | `tests/notebook/responsive.e2e.ts:35` notebook settings and panes remain usable at ${width}px | different state | candidate dispatches synthetic `KeyboardEvent` with `{ isComposing: true }`, `keyCode: 229`, `altKey`, `altGraphKey`; witness presses `Ctrl+Shift+p` → palette visible, then `Escape` → `toHaveCount(0)` |
| 31 | `tests/notebook/sources.e2e.ts:425` annotation deletion is confirmed, reports failure and updates kept relationships only on success | `sources.e2e.ts:236` / `:352` pending annotation delete / `:459` kept passage | different state | candidate uses `openKeptSource` (single `My reflection` note) and a `DELETE` that 503s immediately; witness `:352` uses `openReferenceNotebook` (four-note fixture) and *holds* the `DELETE` while reopening the source from another tab |
| 32 | `tests/notebook/tabs.e2e.ts:51` arrangement cancel restores the original order during a real drag | `tests/notebook/tabs.e2e.ts:16` arrangement drag moves an inactive tab without switching writing | different state | candidate does `mouse.down()`, `mouse.move(…, { steps: 10 })`, `keyboard.press('Escape')`, `mouse.up()` (order restored to original); witness completes `dragTo` and expects the moved order |
| 33 | `tests/page-geometry.e2e.ts:103` no block leaves its cell, on the contract fixture too | `tests/page-geometry.e2e.ts:40` no block leaves its cell, on any page | different state | candidate `openComposed(page, baseURL, CONTRACT)` → `/papers/contract/editions/1`; witness `openComposed(page, baseURL)` → `EDITION = '/papers/columns/editions/1'` |
| 34 | `tests/reader.e2e.ts:89` a horizontal scroll goes back to the paper, the way it moves to the prior page | `tests/reader.e2e.ts:179` the left arrow backs out to the exact paper view | different state | candidate exits the article with `page.mouse.wheel(-30, 0)` ×4 (trackpad gesture); witness exits with `page.keyboard.press('ArrowLeft')` |
| 35 | `tests/reader.e2e.ts:213` an in-app reader close pops its own history entry | `tests/reader.e2e.ts:160` the browser back button closes the reader, and again leaves the page | different state | candidate closes with `Escape` and asserts `history.state?.article !== true` before `goBack()`; witness closes with `goBack()` and asserts `page.url()).toBe(editionUrl)` |
| 36 | `tests/reader.e2e.ts:413` zooming in from the gallery opens the page under the pointer | `tests/reader.e2e.ts:565` tapping a page in the gallery frames it at fit, not a corner zoom | different state | candidate holds `Control` + `mouse.wheel(0, -120)` over `[data-page="D1"]`; witness `mouse.click(box.x + width*0.2, …)` on the thumbnail corner and asserts `.readout` `'Fit'` |
| 37 | `tests/reader.e2e.ts:532` a horizontal magazine trackpad swipe lifts a leaf and turns just once | `reader.e2e.ts:429` gallery remembers the open spread / `:455` arrows slide / `:599` wheel pans | keep | only magazine `mouse.wheel(48, 0)` swipe test (`expect(.leaf).toHaveCount(1)` and range `A2–B1`); witnesses are newspaper/gallery flows sharing only the `.world` `not.toHaveClass(/smooth/)` settle probe |
| 38 | `tests/reader.e2e.ts:549` a short magazine drag settles its leaf back without moving the book | `reader.e2e.ts:429` / `:455` / `:599` | keep | only test of a 35 px magazine drag settling (`.leaf` `toHaveCount(1)` → `toHaveCount(0)`, range stays `A1`); the sibling retract test uses `pointercancel`, and the witnesses share only the `.world` class probe |
| 39 | `tests/reader.e2e.ts:684` magazine: the gallery is the cover, and it opens onto a page | `tests/reader.e2e.ts:350` magazine: folds back to its cover, and opens on the title leaf | different state | candidate opens via `getByRole('button', { name: 'Open the cover' })` / `'Return to the pages'`; witness opens the cover with `ArrowLeft` and taps `.thumb` first |
| 40 | `tests/reader.e2e.ts:727` magazine: a cover tap opens directly, with no flight, under reduced motion | `reader.e2e.ts:429` / `:455` / `:599` | keep | only test that sets `emulateMedia({ reducedMotion: 'reduce' })` then taps `.thumb` `B1` and expects `.cover-zoom` `toHaveCount(0)`; the non-reduced sibling (`:705`) asserts the snapshot flight instead, and the witnesses never set reduced motion |
| 41 | `tests/reader.e2e.ts:743` the paper remembers the page you were reading | `tests/reader.e2e.ts:429` gallery remembers the open spread and pointer zoom fits the selected newspaper spread | keep | only test that turns a page, `page.reload({ waitUntil: 'networkidle' })` and expects `.range` `toHaveText('B1–C1')`; witness remembers the spread in-session in the gallery, not across reload |

## Summary counts (41 candidates)

- **true duplicate: 1** (#8)
- **different state: 33**
- **keep: 7** (#3, #11, #27, #37, #38, #40, #41)

## True duplicates only (the only rows a deletion could ever be argued for)

1. **`frontend/src/routes/papers/edition.api.e2e.ts:70` — “an edition number the paper
   does not have is a 404”**
   covered by **`frontend/src/routes/home/covers.e2e.ts:171` — “failed reader navigation
   does not record a view”**.
   Both `page.goto` the same reader route on the same fake-api paper
   (`00000000-0000-4000-8000-000000000001`, editions `7` vs `999`, neither in
   `DETAILS`) and both assert only `expect(response?.status()).toBe(404)`. The witness
   additionally asserts `localStorage` has no `tdt-edition-view-v1:` key and that
   `/home` still shows `New today`.

## Notes for whoever reads this next

- The classifier's subset test compares normalised quote text; the 33 `different state` rows
  are exactly that gap (same text, different route/fixture/setup/condition).
- Witness lists with 3 titles come from the classifier's same-file union fallback; for
  #3, #17, #24, #28, #31, #37, #38, #40 no single witness holds the candidate's set, and in
  each case the candidate's own state is distinct from all of them.
- No test was deleted or edited; no Playwright/npx/browser was run. Only reads and
  `scripts/e2e_observation_class.py --json` (static parse of `git ls-files`).
