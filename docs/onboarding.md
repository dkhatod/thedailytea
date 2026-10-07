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
   shown.
4. **Schedule:** days and local time. The default is weekdays at 07:00.

## 2. Creation

**Creation is one transaction** (`POST /onboarding`). It does the following:

1. Creates the first paper from the `front_page` preset.
2. Copies chosen catalog entries into normal `sources` rows with aliases.
3. Saves the schedule.
4. Sets `users.onboarded_at`.
5. Queues ingestion and a first edition (trigger `manual`).

Until `onboarded_at` is set, login redirects into onboarding. Wizard state lives
in the browser, so abandoning it creates nothing.

## 3. First edition

The user lands on a "preparing your first paper" page. The page polls the job.
Then it shows the real edition view, with a dismissible intro panel. The panel
explains what sections are, what "why is this here?" and "Left out" do, where
to change schedule and layout, and where Settings lives. Slow or failing
sources show as "unavailable" with the reason, as everywhere else.

## 4. Interests and transparency

Interests only affect which sources are suggested and pre-checked. They never
silently bias ranking or curation.

## 5. The catalog

The catalog ships as versioned files in the repo. Each entry has an ID, plugin,
config, tags, display name and description. Every shipped entry must work
without an account or API key. CI validates entries against the schema. A
separate scheduled check flags dead feeds. Which feeds go into the default set
is a content decision for planning, to be verified then. A user who skips
everything still gets a working paper.

Admins use the same onboarding. Additional papers later are created from
Settings (preset, blank, or imported bundle) through the same creation code.
