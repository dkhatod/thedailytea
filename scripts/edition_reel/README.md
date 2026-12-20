# Edition reel — the dailies and the press proof

One command turns every real corpus day into an A4 contact sheet and a phone strip, composes
them with the tree under test, explains changes since the last reel by plan, and puts one
owner verdict per day into the taste ledger. It is the canvas for phase C: a round counts only
if it shows here.

## Two tiers

```sh
make reel REEL_MODE=warm  # explicit network: fill harness-local/cache/edition-reel-pictures
make reel                 # offline: compose/reuse, shoot, diff, index
make reel REEL_MODE=serve # loopback index + verdict taps
make reel-tests           # the falsifiers (also part of make verify-fast)
```

`reel` never fetches. The shooter serves every non-loopback image request from the warmed
cache and aborts anything else; an uncached request fails the run unless
`ARGS="--allow-missing-pictures"` is stated. `page_png.py --fetch-pictures` is the one-page
exception: it fetches each missing plan URL into the same cache with up to 2 attempts (15 s
timeout per attempt; retries on timeout, reset, refused, dns, fetch-failed and HTTP 5xx), a
32 MiB cap, a 600-address ceiling per run, image content type plus PNG/JPEG/WebP/GIF/AVIF
magic+Pillow verify and structurally parsed complete SVG (no DOCTYPE/ENTITY; missing Pillow fails
closed as `invalid-image`), non-ASCII/malformed numeric hosts refused as `invalid-url`,
loopback/private/link-local/metadata/redirect/DNS-rebinding refusal, and atomic write, then
reports every unavailable URL by hash and cause; cached URLs are reused and never refetched. The
warm tier's ceiling is 15 s per item, 600 items and 180 s per run. `warm-manifest.json` records
only hashes and counts.

The corpus is untracked. In a worktree, link it first:

```sh
ln -s /path/to/main/harness-local/corpus harness-local/corpus
```

The reel reads `harness-local/corpus/real/day-*.json` (`reel.py:44`). The four Edition-1 nights are
not there: they are `harness-local/corpus/measured/day-*.json`. `warm` therefore reads
`corpus/measured` by default, and `run` reads `corpus/real`; `--corpus` names either. A corpus
that holds no `day-*.json` fails loudly with the folder it looked in, never "warmed 0 days"
(G41, 2 Dec 2026: `make reel REEL_MODE=warm` exited 0 having fetched nothing). To compose the measured
nights with `run`, still state the flag:
`--corpus harness-local/corpus/measured --measured harness-local/corpus/measured`.

All commands accept `ARGS="--out DIR --previous DIR --days day,day --workers 3 --port 4193"`.
Slot 2 owns `PREVIEW_PORT=4193`; the tool moves up to the next free port if it is taken,
and checks that the server it started serves its own bundle directory. The shooter kills
the whole npm→vite process tree on exit.

## Output — `harness-local/evidence/edition-reel/latest/`

| file | what it is |
|---|---|
| `index.html` | first-reaction box, ten day cards (A4 first, phone second), change chips, timings, verdict controls |
| `<day>-a4.png`, `<day>-phone.png` | one native-scale sheet per frame, no browser chrome |
| `signatures.json` | per-day, per-frame plan signatures: rids, pictures by URL hash, structured reasons, geometry |
| `diff.jsonl` | one row per change; first reel says `baseline_missing`; pixel rows are highlights only |
| `shoot-manifest.json` | pages, pages shot, printed/broken pictures, decoded-pixel hash per sheet |
| `shoot-failures.json` | hashes of uncached image requests (empty on a good run) |
| `provenance.json` | engine SHA, corpus/overlay SHAs, style SHA, bundle SHAs, cold/warm/no-change timings |
| `STATE.json` | input keys and cold compose time; unchanged days are reused |

A sheet is reused only when day, engine SHA, corpus SHA, measured-overlay SHA, style SHA
and the desks-paper flag all match the previous reel. A changed input recomposes; a changed
CSS repaint produces a `pixel_changed` callout without pretending the engine decided it.
Page numbers are addresses, not stories: a repagination alone is not a change.

## Verdict path

Open `make reel REEL_MODE=serve`, press `P`/`N`/`U`, type one line, optionally tap one code, and save.
The loopback server writes a `tdt.taste-ledger.input.v1` draft named for the reel and day,
replaces that day's earlier quoted note line, then calls the ledger's unchanged `capture.py`.
A failed capture is shown on the card; it is never swallowed. A repeat verdict replaces the
same draft. The artifact is the exact A4 PNG the owner judged; member pages are never marked.
The first-reaction text is saved separately and appears before every machine summary.

The ledger lives at `harness-local/agent-workflow/scratch/taste-ledger` by default; pass
`--ledger DIR` for a probe. Point it at a real copy of the ledger directory, not a symlink:
`capture.py` derives its repository root from its own path and reads its canonical input
path from there.

## Evidence boundary

Compose, diff and index make no network call. The offline proof is `shoot-failures.json`
plus `make reel` succeeding with no warmed cache changes. A reused day proves the input key,
not that the engine would still produce the same plan from a different tree. The pixel hash
sees decoded pixels only; it cannot rank how bad a repaint looks.
