# Index Desk pack

A data-first desk pack whose custom format declares its own row and module blocks.

- id: index_desk
- version: 0.1.0
- kind: desk
- owner: Edition/Compiler
- base style: magazine (schema 15)
- rows: desks.json, blocks.json, words.json
- provides: desk:index_desk
- preview: preview.json (curated fixture pool, Weekend, A4 + phone)

## Use it

    make compose-ext ARGS="check <pack-folder>"
    make compose-ext ARGS="preview <pack-folder>"
    make compose-ext ARGS="list"

Edit the rows, not the engine. See docs/composition-packs.md.
