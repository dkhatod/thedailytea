# Evening style pack

A data-first style pack generated from the pack contract.

- id: evening_paper
- version: 1.0.0
- kind: style
- owner: Edition/Compiler
- base style: magazine (schema 15)
- rows: tokens.json
- provides: style:evening_paper
- ids: the pack id must not appear in the base style vocabulary; check refuses a colliding id (id_house_vocabulary)
- tokens: partial overrides of existing colour, type and space leaves only
- preview: preview.json (curated fixture pool, Weekend, A4 + phone)

## Use it

    make compose-ext ARGS="check evening_paper"
    make compose-ext ARGS="preview evening_paper"
    make compose-ext ARGS="list"

Edit the tokens row, not the engine. See docs/composition-packs.md and docs/style-authoring.md.
