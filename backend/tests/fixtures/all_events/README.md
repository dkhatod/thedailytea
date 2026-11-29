# AllEvents fixtures

- `listing.html` is the original three-card Blacksburg capture; it keeps the older
  `class="location"` and `img.banner-img` shapes.
- `london-live-minimal.html` holds four whole, unedited London cards from one live render
  (2026-11-28T22:49:04Z). Together they cover `banner-cont[data-src]`, `banner-cont[style*=url]`,
  a stated price, a ` - ` address suffix and an event past the 12 h grace. `PROVENANCE.json`
  records the render SHA-256, fixture SHA-256 (`a70a3794545e…`) and the selection rule;
  no item text was logged.

Refresh both files with one render (~15 s), from the repository root:

```bash
env PYTHONPATH=backend uv run python backend/tests/fixtures/all_events/recapture.py
```

Commit the rewritten fixture and provenance together; a changed SHA-256 is the drift signal.
