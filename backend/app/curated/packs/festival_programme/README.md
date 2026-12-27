# Festival Programme

A non-music quiet cut-paper sheet: typed `SectionEvent` rows are projected 1:1 into the shared
ordered-row procedure, with venue/time/credits bound to each session and unknown endings never
invented. It shares every procedure with Release Room and differs by pack data alone.

`make compose-ext ARGS="check festival_programme"` validates the pack offline.
`make compose-ext ARGS="preview festival_programme --bundle <dir>"` writes the station bundle and PagePlan.
`scripts/owned_section_fixtures.py --warm-cache` seeds the reserved `.invalid` poster fixture
in the normal picture cache; `--render` needs the frontend Playwright install.

The poster is an owned synthetic fixture, not third-party artwork. Slice A is one page per frame,
fit-or-refuse; multi-day day bands and paging are parked.
