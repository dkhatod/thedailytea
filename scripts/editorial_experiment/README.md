# Experimental art-directed edition

A workbench-only, browser-measured composer and reader. It is independent of
the production page contract; see `docs/experimental-art-directed-edition-design.md`.
The interruption, visual voice, and treatment choices are authored experiments,
not automatic editorial inference.

```sh
node --test scripts/editorial_experiment/model.test.mjs
uv run python scripts/editorial_experiment/build.py --out /tmp/dailytea-experimental-edition
cd /tmp/dailytea-experimental-edition
python3 -m http.server 8796 --bind 127.0.0.1
# Open http://127.0.0.1:8796/
```

## Image-aware complete edition

```sh
node --test scripts/editorial_experiment/complete/plan.test.mjs
uv run python scripts/editorial_experiment/complete/build.py --out /tmp/dailytea-complete-edition
cd /tmp/dailytea-complete-edition
python3 -m http.server 8800 --bind 127.0.0.1
# Open http://127.0.0.1:8800/
```

A three-page, manually art-directed edition using all twelve fictional source
items. It combines longer reads and briefs in varied arrangements with visibly
different headline scales. The source-block plan keeps subheadings with the
following block. The image switch compares a licensed illustrative photograph
and a portrait graphic drawn from fictional survey facts. The fictional lead
image is substituted in both variants. The full-image dialog shows the complete
comparison asset and its credit or provenance. The survey graphic is manually
sourced, not automatically inferred.

The plans target one fictional corpus. Available bylines and decks are printed,
but images in source metadata are not generally rendered by this study. The
reader has not demonstrated automatic image understanding, general-purpose
pagination, accessibility certification, private input support, or production
fidelity. On narrow screens, pages require horizontal panning. It is a visual
and measurement experiment, not a responsive production reader. See
`docs/complete-edition-experiment-design.md`.

## Three multi-story edition studies

```sh
node --test scripts/editorial_experiment/studies/plan.test.mjs
uv run python scripts/editorial_experiment/studies/build.py --out /tmp/dailytea-three-editions
cd /tmp/dailytea-three-editions
python3 -m http.server 8799 --bind 127.0.0.1
# Open http://127.0.0.1:8799/
```

These compare three manually art-directed four-page sequences using five selected
fictional stories. Each selection has 24 source blocks, and its plan preserves
the order within each story. The plans are not an automatic editorial system.
The source photograph is a CC0 work by Fons Heijnsbroek, from Wikimedia Commons;
it is illustrative and does not depict the fictional events. A manually
extracted survey figure is checked against the fictional lead, not inferred.
Pages are measured in the browser at the fixed experimental page size. On a
phone, scroll horizontally inside each page; this is not a responsive production
reader or a demonstrated accessibility solution.

## Earlier interruption prototype

The supplied scenario is fictional. `--scenario PATH --out DIRECTORY` accepts
another workbench-shaped JSON scenario. Treat private scenarios and generated
output as private: put both under a private local directory, bind the server to
localhost, and never commit or publish the output. The browser does not fetch
source image URLs. A labeled abstract placeholder represents image blocks.

The browser waits for fonts, lays out whole source blocks, measures each page,
and stops on an oversized block. It tests source-block counts and intra-story
order before displaying the edition. The selected second story interrupts the
first only if the first has a continuation; return links are generated from the
resulting page sequence. Adjacent one-block items share a briefs page.

Limitations: the picture is placeholder art, not a sourced image treatment;
paragraphs are indivisible and oversized paragraphs fail rather than split;
there is no automatic visual-identity or editorial decision; resizing the
viewport reloads and recomposes the edition from its first page; the browser
measurements are local experiments, not a production pagination, performance,
persistence, or accessibility guarantee. Comparing old and new reader contracts
and supporting durable reproduction remain future work.
