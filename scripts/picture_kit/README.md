# The shared picture probes

Three lanes built the same reader twice: the four measured nights
(`harness-local/corpus/measured/day-*.json`), a case list resolved to the pictures it names, and a
bounded fetch of a picture's bytes. This folder is that reader, once.

- `overlays.py` — `load_pictures()` (every lead and body picture, read through `of(picture)`),
  `resolve(rows, cases)` (`(label, day, url fragment)` → rows), `Ledger` (files + bytes ceiling, bytes
  cached by address hash under `/tmp`).
- `picture_sheet.py` — `sheet(rows, out, tag)` draws N rows as PNGs: the frame with the subject box,
  the mattering lettering and the crop box; then each aspect's own crop pixels with the share of the
  subject it keeps and the law's reason. `tag=before` draws the base law frozen in `legacy_crop`
  (`4eb60090`), `tag=after` draws `facts.picture_crop.crop_of`. `counts(rows)` states keeps vs loses.

    uv run python harness-local/agent-workflow/evidence/_shared/picture_sheet.py \
      --cases harness-local/agent-workflow/evidence/crops/sc1/cases.py --tag after \
      --out harness-local/agent-workflow/evidence/crops/sc1/plates

Every probe reads the network through one `Ledger`, so a run states its ceiling in one place. A case
that matches no picture stops the run: a sheet that silently loses a row states a false count.
