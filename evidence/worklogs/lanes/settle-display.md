# Lane `settle-display` — the pointer line, settled by the commit that added it

Next step: replace the ledger row's `state`/`cause` with the settled text (step 2 below) and re-run
`reds.shape` on it plus the ledger's own well-formedness test.

**What the settling command said.** `git show -s --format=%B 57f2e1caf` is the workbench checkpoint
("A checkpoint, not a reviewable change") that added both `pointerHref` and the
`item.display?.summary && item.display?.pointer` gate. Its own docstring for the guard answers the
row's question before the message does — see the worklog entry for the quotes.
