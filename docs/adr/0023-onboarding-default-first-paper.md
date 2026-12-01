# ADR-0023: Skipping onboarding creates a default first paper

> Renumbered 2026-10-24 from 0010, which collided with ADR-0010 (full-text
> articles). Dates, not numbers, order the decisions.

- **Status:** accepted
- **Date:** 2026-10-14
- **Deciders:** PG (user); project team
- **Related:** `docs/onboarding.md`, `docs/user-flows.md`, `docs/ARCHITECTURE.md` §5, ADR-0006, ADR-0007, ADR-0009

## Context

A new user must be able to skip choosing preferences and still reach a working paper. The repository's onboarding contract describes guided onboarding over real settings screens, a shared starter catalog, a `front_page` paper, and a first edition with a dismissible introduction. The current onboarding implementation is incomplete, so the skip path needs an end-to-end behavior rather than a link that bypasses setup and leaves the user without an edition.

The starter set is a curated genre mix, not a verified leaderboard ranking. Current Substack leaderboard rankings were not accessible for verification. The user approved the five previously proposed publications and asked to add Maja's Velvet Noise. Its profile is `https://substack.com/@velvetnoise`; its working publication feed is `https://velvetnoise.substack.com/feed`. The current Substack normalizer accepts publication URLs and derives `/feed`, but does not resolve the profile URL.

## Decision

1. **Keep onboarding in guided mode over real settings.** Preference, source, and schedule screens remain the real settings surfaces. Each step can be skipped, and a “Skip to full settings” path remains available. Do not build a separate onboarding wizard that duplicates settings.
2. **Offer a dedicated default-paper path.** A user can choose “Skip setup and create my paper.” Show a confirmation that explains a default paper and starter sources will be created before writing anything.
3. **Create a separate, user-owned paper from the shared starter set.** For the skip path, use the existing `front_page` preset and the default weekday 07:00 schedule in the user's timezone. Every user gets their own paper and source records; do not share account-owned records.
4. **Use a versioned catalog of six RSS/Substack publications:**
   - Platformer — technology — `https://platformer.news/feed`
   - The Ankler — film and entertainment — `https://theankler.substack.com/feed`
   - Switched On Pop — music — `https://switchedonpop.substack.com/feed`
   - Blackbird Spyplane — fashion and culture — `https://www.blackbirdspyplane.com/feed`
   - Doomberg — finance — `https://newsletter.doomberg.com/feed`
   - Velvet Noise by Maja — culture and essays — `https://velvetnoise.substack.com/feed`

   Politics is not included; music is included. The catalog must store Maja's publication URL/handle, not the `substack.com/@velvetnoise` profile URL. These are curated candidates with working feeds, not claims of current Substack rank or popularity order.
5. **Create atomically and enqueue first-edition work.** One authenticated onboarding operation creates the paper, links the selected catalog entries as ordinary sources, stores the schedule, marks the user onboarded, and queues ingestion/first-edition generation. Repeated submissions must not create duplicate first papers or jobs. The API queues work; it does not fetch feeds.
6. **Show progress and recoverable errors.** After confirmation, show a “preparing your first paper” state and poll the job using an existing job/status contract where possible. On success, navigate to the generated edition. On job failure, show a clear recoverable state rather than silently stranding the user.
7. **Keep source failures local.** Slow or failing sources appear as unavailable using the normal edition behavior. They must not prevent the rest of the edition from being generated or read.
8. **Show a dismissible first-edition introduction.** Explain sections, “why is this here?”, “Left out”, where to change schedule and layout, and where Settings lives. Prefer an existing persisted preference mechanism if suitable; otherwise keep dismissal state local to the user/browser.
9. **Use the existing stack and extension boundaries.** Reuse the current RSS source, service, job, SvelteKit, and edition-reading patterns. Keep the browser talking only to SvelteKit. Avoid reserved `backend/app/features/` seams. No new dependency is expected.

## Consequences

### Positive

- New users who skip preferences still get a finite, real first edition.
- All skip-path users receive a consistent starter set while their data remains correctly user-scoped.
- Guided setup and full settings do not drift into duplicate implementations.
- A single source failure degrades only that source's slot.
- The first edition teaches users how to interpret and adjust their paper.

### Negative

- The starter catalog requires ongoing feed validation and maintenance.
- The initial paper may take time to appear while ingestion and composition run; the UI must communicate progress and job failure.
- Public API changes may be needed if no existing onboarding/job contract fits; those changes require generated client updates and verification.
- The introduction's dismissal persistence must be chosen to match existing preference storage, or it may be browser-local.

### Neutral

- The starter set is editorially curated and genre-spanning, but not guaranteed to match each user's interests.
- “Popular” is not represented as an objectively verified ranking; the current list is a best-effort curated selection.
- The newspaper mockup at `docs/mockups/reader/newspaper-2x2-zoom.html` is a visual reference only, not a runtime dependency.

## Alternatives considered

- **Skip directly to an empty settings or paper page:** rejected because the user would not have a working paper or first edition.
- **Create a separate onboarding wizard:** rejected because it duplicates settings and can drift from full settings behavior.
- **Make a single shared paper for all users:** rejected because papers and sources are user-owned resources and all repository reads must be scoped.
- **Fetch feeds in the API during onboarding:** rejected because the API queues work and the worker runs source fetches.
- **Use a politics feed in the starter set:** rejected per the user's direction to replace politics with music.
- **Use Substack's profile URL for Velvet Noise:** rejected because the current normalizer does not resolve profile URLs; the publication feed URL is verified and accepted by the existing input convention.

## References

- `docs/onboarding.md`
- `docs/user-flows.md`
- `docs/ARCHITECTURE.md` §5
- `docs/auth-and-api.md`
- `docs/plugins.md`
- `docs/mockups/reader/newspaper-2x2-zoom.html`
- `backend/app/core/sources/substack.py`
- `https://substack.com/@velvetnoise`
- `https://velvetnoise.substack.com/feed`

## Amendment (2026-10-23): the paper is made when setup opens

Points 2 and 5 above had the skip path create nothing until the user confirmed. The welcome screen now opens on the default paper, already made, with the starter set already followed, so the user can add or remove sources before building the first edition. `GET /v1/onboarding/paper` makes the paper and follows the starters once (a source the user removes stays removed); `POST /v1/onboarding` then builds the first edition. The confirmation step is gone, since nothing is being created at the button. Everything else in this ADR stands.

## Amendment (2026-12-01): three short steps (issue 109)

The welcome screen was the full source manager: six pre-followed Substacks with status chips, Fetch now, settings and Remove, and one build button. New users read it as a technical screen of names they did not recognise, with no sense of what they were making. Setup is now three steps over the same paper, `/onboarding?step=sources|delivery|review`:

1. **Sources.** The starters stay followed, shown as cards that say what each is (platform, topic, a one-line description, the site), with Remove or Add back. **Other sources** opens the Sources page's own "Add a source" panel, now one shared component (`AddSourcePanel`), so every platform is a tile there, Spotify included, and the two pages cannot drift apart. Setup cards and the Spotify sign-in come back to the step. The manager's tools are not shown.
2. **Delivery.** Days and time; the sign-up timezone is shown, not asked again.
3. **Review.** A summary with Change links, then **Make my paper**.

Every step can be skipped ("Skip setup and make my paper"), works as plain forms without JavaScript, and returns to itself rather than to `/sources`. "Skip to full settings" is gone: it left onboarding without setting `onboarded_at`, so the user was sent back on the next login.

Why this shape, from the research for issue 109:

- **No tutorial or tour.** An NN/g study of 70 users found tutorials did not improve task success and made apps feel harder; help is one line, in place.
- **Few labelled steps, honestly numbered** ("Step 2 of 3"): completion falls sharply past three to five steps (vendor tour benchmarks; NN/g on wizards; Baymard on progress indicators).
- **Defaults kept, but made recognisable.** Defaults strongly steer behaviour, and the known failure is unfamiliar names with no context, so each starter says what it is.
- **Account access asked in place, explained first** (Google's OAuth guidance): Connect Spotify sits with the other ways to add sources.
- **Real forms, skippable, no re-entry** (GOV.UK progressive enhancement; WCAG 3.3.7).

Also fixed: opening setup reset the paper's name, layout and schedule every time until the user finished. It now does that only while the paper has never had a source, so a delivery choice survives. Point 8 (a first-edition introduction) is withdrawn: the owner decided onboarding changes nothing in editions. Everything else in this ADR stands.
