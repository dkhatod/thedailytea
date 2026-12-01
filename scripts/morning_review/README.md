# Morning review

One page per 05:30 morning, built from the nightly reel. No dependency beyond the repo's Python
and Playwright (the latter is used only for the lane's 100% proof shot, not by the product).

## Commands

    uv run python scripts/morning_review/build.py --morning 2026-11-29 --reel <nightly reel dir>
    uv run python scripts/morning_review/serve.py --morning 2026-11-29 --port 4181 --open

`build.py` writes to the durable root
`/Users/dkat/Documents/cs/thedailytea/harness-local/evidence/morning-review/`: one interactive
HTML page, one static HTML page (same reading content, no mark controls), one `data/<morning>.json`
for sealed scoring, and native page crops under `pages/<morning>/`. `serve.py` serves that root;
POST `/marks` appends a versioned JSON file and returns the sealed agree/disagree lines.

## The judge's findings

Every page prints the art judge's findings beside its image: the rule's code, its severity
(`styles/magazine/art.json`), its numbers, and the paper's own sentence from `words.json`
(`findings.py` reads the bundle's `kind="art"` findings, which the composer wrote through the
plan — ORDER.md C2). One summary line in the header counts the edition's findings by rule. The
same rows are sealed into `data/<morning>.json` under `judge`, so a later reading can check what
the page said. A finding about the edition (page 0) prints in the header line, never on a page.

## Method notes

- Spread geometry comes from `shoot-manifest.json`: `grid.{columns,width,gap,pad}`. Older reels lack
  `pad`; the reader falls back to 24, the constant the shooter used before the field was added.
- `sips --cropOffset 0 0` means centre-crop, not top-left. Every crop uses a nonzero offset, and
  `build.py` checks the IHDR of each crop before it writes a page.
- Words come only from `backend/app/curated/styles/magazine/words.json`. A reason whose code or
  param value has no word is omitted; no raw code, uuid or dev word reaches the page.
- Each spread's strip states only reasons for items and findings on that spread. Spill-to-More
  reasons appear once, under the More spread; a spread with no reason of its own prints nothing.
- Predictions are never written into the HTML. The engine's own prediction (critic-flagged spread
  = predicted NOT) is computed from `data/<morning>.json` only when marks are submitted.
- The truth line reads `state` from the manager-owned durable `status.json`; a missing file prints
  `state unknown`. The change note comes from the first-parent git subjects between yesterday's
  engine sha (from yesterday's `data/` facts, else today's first parent) and today's sha, at most
  three items; a `note` in `status.json` overrides it. The 8-character sha carries the full value
  in its `title` attribute.
- BEFORE pages come from the prior reel day: for each page in a spread, take that page's section
  and the first unused page with the same section yesterday. A day with no prior reel prints
  `BEFORE unavailable`, never a guessed page.
- The default view fits the whole spread inside the viewport; images keep their native pixels as
  a ceiling and are never upscaled. Each plate links to a generated `*-view.html` file that shows
  the page at exactly 794×1123 device pixels. Phones snap one spread per screen, with marks in a
  sticky bottom rail; no JavaScript is used on any surface.
