# Onboarding

> Source of truth for: guided onboarding, catalog, first-edition flow.

Onboarding is a **guided pass through the real settings screens** (interests,
source picker, schedule). Each screen runs in "guided mode" and shows a "skip
to full settings" link. There is no separate wizard with its own code, so
onboarding and settings cannot drift apart. Every step can be skipped.

## 1. Steps

1. **Account:** username, password, timezone (detected, editable). Email is
   optional and editable later in settings (ADR-0001).
2. **Interests:** a pick-list of catalog tags.
3. **Sources:** catalog entries matching the interests, pre-checked. The user
   can untick any entry. With no interests chosen, the default starter set is
   shown. The skip path uses the six Substack publications below without
   requiring preference selection.
4. **Schedule:** days and local time. The default is weekdays at 07:00.

The welcome screen offers “Skip setup and create my paper” and “Skip to full
settings.” The first opens a confirmation that previews the starter set; only
confirmation creates data. The full-settings link leaves onboarding for the
paper controls.

## 2. Creation

**Creation is one transaction** (`POST /v1/onboarding`, called by SvelteKit
when the user confirms). `GET /v1/onboarding/catalog` supplies the preview from
the versioned catalog. Creation does the following:

1. Creates or reuses the user's first paper with the `front_page` layout.
2. Links the approved catalog entries as ordinary user-owned RSS sources.
3. Saves the default weekday 07:00 schedule in the user's timezone.
4. Sets `users.onboarded_at`.
5. Queues a compose job that refreshes sources and builds the first edition.

The endpoint serializes retries per user and reuses an active or successful
onboarding job. A failed job can be retried. Until `onboarded_at` is set, login
redirects into onboarding. Abandoning the confirmation creates nothing.

## 3. First edition

After creation, the user sees a "preparing your first paper" page that polls
`GET /v1/jobs/{job_id}`. On success, SvelteKit sends the user to `/home`; the
first edition is still generated and stored, but the edition reader UI is
currently being handled separately. A job failure shows a retry action; it does
not silently strand the user. Slow or failing sources do not prevent the
backend from creating an edition.

## 4. Interests and transparency

Interests only affect which sources are suggested and pre-checked. They never
silently bias ranking or curation.

## 5. The catalog

The default starter set is versioned repository data. It contains these
publication feeds, one shared selection for every skip-path user:

| Publication | Genre | Feed |
|---|---|---|
| Platformer | Technology | `https://platformer.news/feed` |
| The Ankler | Film and entertainment | `https://theankler.substack.com/feed` |
| Switched On Pop | Music | `https://switchedonpop.substack.com/feed` |
| Blackbird Spyplane | Fashion and culture | `https://www.blackbirdspyplane.com/feed` |
| Doomberg | Finance | `https://newsletter.doomberg.com/feed` |
| Velvet Noise by Maja | Culture and essays | `https://velvetnoise.substack.com/feed` |

This is a curated genre mix, not a verified leaderboard ranking. Politics is
not included. The Velvet Noise profile is `https://substack.com/@velvetnoise`,
but source configuration uses its publication feed URL because the Substack
normalizer accepts publication URLs, not profile URLs. Each entry uses the
ordinary RSS plugin and requires no API key. Feed validation and dead-feed
monitoring remain follow-up operational work.

Admins use the same onboarding. Additional papers later are created from
Settings (preset, blank, or imported bundle) through the same creation code.
