# Essays pack

A data-first desk pack: articles of ten minutes or more print on an Essays briefing page.

- id: essays
- version: 1.0.0
- kind: desk
- owner: Edition/Compiler
- base style: magazine (schema 14)
- rows: desks.json, words.json
- provides: desk:essays
- preview: preview.json (curated fixture pool, Weekend, A4 + phone)

## Use it

    make compose-ext ARGS="list"
    make compose-ext ARGS="check essays"
    make compose-ext ARGS="preview essays"

The front door reads `pack.json`, merges the rows through `backend/app/curated/styles`
and validates them with the same `Style` contract the house paper uses. See
[composition packs](../../../../../docs/composition-packs.md).
