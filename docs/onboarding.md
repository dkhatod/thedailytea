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

The welcome screen opens on the default paper, already made, with the starter
set already followed. It shows the paper's sources in the same source manager
as the paper controls (add by starter name, handle or link; status; fetch now;
remove), then offers "Create my paper" and "Skip to full settings." Only "Create
my paper" builds the first edition. The full-settings link leaves onboarding for
the paper controls.

## 2. Creation

Creation has two steps, both idempotent:

1. **Prepare the paper** (`GET /v1/onboarding/paper`, called by SvelteKit when
   the welcome screen opens; a GET that writes, like `GET /v1/profiles/default`).
   It creates or reuses the user's first paper with the `front_page` layout,
   saves the default weekday 07:00 schedule in the user's timezone, and follows
   the publication starters if the paper has never had a source. Configured
   defaults are reconciled while onboarding is incomplete, including for older
   starter papers. Removed sources stay removed, and existing links are kept.
   The defaults include configured YouTube, Google News, RSS and web recipe
   sources. The reader can uncheck sources in the scrollable list before
   building the first paper. The create request unlinks only displayed,
   unchecked sources from this paper in the same transaction as the job; it
   does not archive the sources or change other papers. New sources that were
   not displayed remain linked. A retry after onboarding leaves the selection
   unchanged. `GET /v1/onboarding/catalog` supplies entries for the Add field.
2. **Build the first edition** (`POST /v1/onboarding`, one transaction, called
   when the user presses "Create my paper"). It prepares the paper if setup did
   not, sets `users.onboarded_at`, and queues a compose job that refreshes
   sources and builds the first edition.

The endpoint serializes retries per user and reuses an active or successful
onboarding job. A failed job can be retried. Until `onboarded_at` is set, login
redirects into onboarding. Leaving before pressing "Create my paper" builds no
edition; the prepared paper and its sources remain.

## 3. First edition

After creation, the reader sees the preparing scene: a kettle pours tea into a
cup on a sheet of paper while the worker builds the edition. The scene is
server-rendered from the onboarding route's own data (`reveal`), so it is the
first paint after "Create my paper" — there is no progress card in front of it.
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

The default starter set is repository data. In addition to the publication feeds
below, `backend/app/onboarding/configured_defaults.py` lists configured YouTube, Google
News, RSS and web recipe defaults. These are added while onboarding is incomplete,
including to papers prepared before the mixed defaults were introduced. A source
that the reader removed is not restored. They do not require the worker catalog
to be loaded; tests validate their configs against the shipped plugin schemas. The publication feeds
are one shared selection for every skip-path user:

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
