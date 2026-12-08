# ADR-0140: Sources belong to a paper

Status: Accepted (owner approved, 6 Dec)

## Decision
1. A paper's sources are managed on that paper's own page, `/papers/[slug]/sources`. The
   global Sources page is retired; `/sources` redirects to the account's last-opened paper.
2. The paper's main sections are News (the Google News "rooms" are its topics), Anime and
   YouTube, then the rest. This is style data (`desks.json` positions and `parent`).
3. A section with no sources prints nothing and is not named. Settings still lists it
   ("Prints when it has stories"). The News and More quiet-line cases remain to be implemented.
4. A section row offers "Add source", which opens the paper's page for that section's kinds
   and files the new source there.
5. Anime starts empty; no starter AniList source is followed.

## Falsifier
Two papers on one account: a source added to A is absent from B's page and edition.
