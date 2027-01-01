# Evening style pack

A data-first style pack over the house magazine rows.

- id: evening_paper
- version: 1.1.0
- kind: style
- owner: Edition/Compiler
- base style: magazine (schema 16)
- rows: paper.json, tokens.json
- provides: style:evening_paper
- ids: the pack id must not appear in the base style vocabulary; check refuses a colliding id (id_house_vocabulary)
- tokens: partial overrides of existing colour, type and space leaves, plus additive type roles (evening-deck) and a new frame grid row (grid.tabloid)
- paper: adds the tabloid frame row; frames are style rows, never a closed list in code
- preview: preview.json (curated fixture pool, Weekend, A4 + phone + tabloid)

## Use it

    make compose-ext ARGS="check evening_paper"
    make compose-ext ARGS="preview evening_paper"
    make compose-ext ARGS="list"

Edit the tokens and paper rows, not the engine. See docs/composition-packs.md and docs/style-authoring.md.
