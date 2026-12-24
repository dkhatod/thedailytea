# Longform pack

A data-first desk pack: articles of twenty minutes or more print on a Longform feature desk.

- id: longform
- version: 1.0.0
- kind: desk
- owner: Edition/Compiler
- base style: magazine (schema 14)
- rows: desks.json, words.json
- provides: desk:longform
- preview: preview.json (curated fixture pool, Weekend, A4 + phone)

## Use it

    make compose-ext ARGS="list"
    make compose-ext ARGS="check longform"
    make compose-ext ARGS="preview longform"
    make compose-ext ARGS="preview longform --bundle /tmp/longform-station"
    make compose-ext ARGS="preview longform --render /tmp/longform-render"

The front door reads `pack.json`, merges the rows through `backend/app/curated/styles`
and validates them with the same `Style` contract the house paper uses. See
[composition packs](../../../../../docs/composition-packs.md).
