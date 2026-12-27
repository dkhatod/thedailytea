# Taizen

Reads one anime's artwork and record from [Taizen](https://taizen.moe), keyed by its AniList id.

- `anilist_id` (readOnly, required): the AniList id; identity, one source per anime.
- `artwork` (setting, default 12): how many gallery artworks to include; 0 leaves the gallery out and keeps the primary clear art and key art.
- `stills` (setting, default 6): how many of the latest episode stills to include; 0 leaves them out.

Taizen's API is open, has no key, is rate limited per IP and requires the footer credit
"Data from Taizen" linking to <https://taizen.moe> on every view that shows the data. The
plugin stores the record's source-stated fields (cover, cover-xl, banner, clear art, key art,
logo, artwork gallery rows and the latest episode stills, default 6) and maps the available
work art to the existing `Picture` contract through the `taizen` facts adapter; `source_name` and every
picture's `credit` carry the exact text. `plugin.toml` declares `[credit]` text `Data from Taizen`
and URL <https://taizen.moe>, so the host's default-ON credit seam renders the safe footer link
on every surface that shows the data; hiding it requires an acknowledged private self-host
opt-out. The manifest declares SDK `>=1.7,<2.0`, `[capabilities] url_extract = false` and
`render = false`, and `materials.json` offers `article` `body` and `picture` only. The primary
`/i/a/{id}/logo` slot stays payload provenance (the source-chrome rule refuses `/logo` addresses);
a gallery `HDTVLOGO` row is offered as a `title_card` illustration. It never fetches image bytes
itself and never generates or fabricates a cutout: clear art is Taizen's supplied transparent PNG.

Check it offline: `make ext ARGS="check plugins/taizen"`. Contract and tests:
`docs/plugins.md`, `docs/third-party-assets.md`, `backend/tests/test_plugin_taizen.py`.
