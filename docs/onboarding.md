# Onboarding

> Source of truth for: guided onboarding, catalog, first-edition flow.

Onboarding is a **guided pass over the real paper**: three short steps that
change the paper itself (its sources and its schedule), then the first edition.
There is no separate wizard state; what a step changes is what the Sources page
and the paper settings show afterwards. Every step can be skipped. The design
and the research behind it are in ADR-0023's second amendment (issue 109).

## 1. Steps

Account comes first, on the sign-up card: username, password, timezone
(detected, editable). Email is optional and editable later (ADR-0001). Then
`/onboarding`, one page with three steps, `?step=sources|delivery|review`:

1. **Sources** ("Pick what goes in your paper"). The starter set, already
   followed, shown as cards that say what each one is: name, "Substack
   newsletter", topic, a one-line description, the site address. Each card has
   **Remove** (or **Add back**). Below them, **Other sources** opens the same
   panel as the Sources page's "Add a source" (`AddSourcePanel`, one component
   for both): paste a link, or pick a platform tile (Substack, Local events,
   AniList, Google News, RSS, Spotify, Web recipe, YouTube) and its card. A
   plugin's setup card and the Spotify sign-in come back to this step. None of
   the source manager's tools (status, Fetch now, settings) appear here.
2. **Delivery** ("When should it arrive?"). Days and a time. The timezone is the
   one from sign-up, shown and not asked again. The default is weekdays at 07:00.
3. **Review** ("Ready to make your first paper"). What the paper is made from
   and when it arrives, each with **Change**, then **Make my paper**.

Every step has **Back**, **Continue**, and (except the last) **Skip setup and
make my paper**. Each is a plain form or link, so setup works without
JavaScript, and every action comes back to the step that started it: a pasted
plugin link, a setup card, and the Spotify sign-in all return to the sources
step, never to `/sources`. Interests are not asked (the `users.interests`
column stays unused).

## 2. Creation

Creation has two steps, both idempotent:

1. **Prepare the paper** (`GET /v1/onboarding/paper`, called by SvelteKit when
   the welcome screen opens; a GET that writes, like `GET /v1/profiles/default`).
   It creates or reuses the user's first paper with the `front_page` layout,
   saves the default weekday 07:00 schedule in the user's timezone, and follows
   the approved catalog entries as ordinary user-owned RSS sources. The starter
   set is followed once, when the paper has never had a source: a source the
   user removes stays removed, and opening the screen again adds nothing back.
   An existing paper is brought onto the default name, layout and schedule only
   while it has never had a source, so a schedule chosen in the delivery step
   survives opening setup again (issue 109).
   `GET /v1/onboarding/catalog` supplies the suggestions for the Add field.
2. **Build the first edition** (`POST /v1/onboarding`, one transaction, called
   when the user presses "Make my paper" or "Skip setup"). It prepares the paper if setup did
   not, sets `users.onboarded_at`, and queues a compose job that refreshes
   sources and builds the first edition.

The endpoint serializes retries per user and reuses an active or successful
onboarding job. A failed job can be retried. Until `onboarded_at` is set, login
redirects into onboarding. Leaving before pressing "Make my paper" builds no
edition; the prepared paper and its sources remain.

## 3. First edition

After creation, the reader sees the preparing scene: a kettle pours tea into a
cup on a sheet of paper while the worker builds the edition. The scene is
server-rendered from the onboarding route's own data (`reveal`), so it is the
first paint after "Make my paper" — there is no progress card in front of it.
The page polls `GET /v1/jobs/{job_id}`; SvelteKit opens the first edition in the
reader at `/papers/{profile_id}/editions/{number}` when the job succeeds, as
ADR-0023 requires. A job failure shows a retry action; it does not silently
strand the user. Slow or failing sources do not prevent the backend from
creating an edition.

The pour follows the work, not a timer. Every source the worker fetches writes a
`source_runs` row when it starts and finishes, and the scene reads those rows
through `GET /v1/profiles/{id}/sources`: each finished source lifts the tea a
notch, and the sheet prints the count (`Fetching 3 of 6 sources`). Composing has
no honest fraction, so the rule goes indeterminate rather than inventing a
percentage. Only a finished edition fills the cup.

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
