# Recipe Desk pack

A data-first desk pack generated from `scripts/compose_ext_recipe/desk`.

- id: recipe_desk
- version: 0.1.0
- kind: desk
- owner: Edition/Compiler
- base style: magazine (schema 14)
- rows: desks.json, words.json
- provides: desk:recipe_desk
- ids: the pack and desk ids must not appear in the base style vocabulary; check refuses a colliding id (id_house_vocabulary)
- preview: preview.json (curated fixture pool, Weekend, A4 + phone)

## Use it

    make compose-ext ARGS="check <pack-folder>"
    make compose-ext ARGS="preview <pack-folder>"
    make compose-ext ARGS="list"

Edit the rows, not the engine. See docs/composition-packs.md.
