# Onboarding

Guided first-paper setup is one welcome screen over the real source manager; the same component is used by paper controls, and sources stay editable in the chosen paper (`/sources` forwards there). The reader can leave to full settings at any point.

## Steps

1. **Account:** username, password, timezone (detected, editable).
2. **Welcome:** `/onboarding` prepares the default paper with an idempotent GET that writes, then shows the shared source manager with 14 pre-checked starter sources: six Substack publications plus eight configured defaults (5 YouTube, 1 Google News, 1 RSS, 1 web recipe). Untick what to drop and press **Create my paper** or **Skip to full settings**. Only **Create my paper** builds the first edition. Adding a platform link opens the setup card over this welcome screen (`/onboarding?setup=<plugin>` with the typed link prefilled) and returns here after **Add source**, so the first-paper flow stays on one screen.

Onboarding has no interests step and no schedule step: there is no interests field, and the schedule is saved as weekdays at 07:00 in the reader's timezone, editable later. The paper is created on the clean baseline with no legacy layout column or layout preset.

## Creation

1. **Prepare** (`GET /v1/onboarding/paper`, called when the welcome screen opens): when the account has no live paper, create the default paper, save the default schedule, and follow the six publication starters plus the eight configured defaults. An existing paper is returned untouched: a restored or cleared paper keeps its sources and schedule, removed sources never return, and no defaults are seeded on top. `GET /v1/onboarding/catalog` supplies Add-field entries.
2. **Build** (`POST /v1/onboarding`, one transaction): unlink only displayed unticked sources from this paper (never archive sources or touch other papers), set `users.onboarded_at`, and reuse an active or successful onboarding compose or queue one whose worker refreshes sources and builds the first edition.

Retries are serialized per user and idempotent; a failed job can be retried. Login sends an account with no live paper to onboarding; once a live paper exists — including a restored or cleared one — login opens Home. Leaving before **Create my paper** builds no edition; the prepared paper remains.

## First edition

The preparing scene is server-rendered from the route's own data: a kettle pours tea while the worker builds the edition. The page polls `GET /v1/jobs/{job_id}`; on success SvelteKit opens the edition at `/papers/{paper_id}/editions/{number}`. A failure shows a retry action; slow or failing sources do not prevent edition creation. Source runs recorded in `source_runs` and read through `GET /v1/papers/{id}/sources` drive the progress count; composing is indeterminate, never a fake percentage.

## Starter catalog

The six publication feeds are repository data (`backend/app/onboarding/catalog.py`, plugin `substack`). `backend/app/onboarding/configured_defaults.py` lists the eight configured YouTube, Google News, RSS and web recipe defaults. The mix is curated, not a ranking; politics is excluded. Admins use the same onboarding. Another paper can be created by name through `POST /v1/papers`; there is no Settings create-paper flow, preset or blank choice, or imported bundle.
