# ADR-0025: A notebook note is identified by its id, never by its title

- **Status:** accepted
- **Date:** 2026-10-27
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0061, ADR-0014 (reader state), ADR-0010 (body blocks),
  `docs/data-model.md` §9, `docs/ARCHITECTURE.md` §1 (principles)

## Context

The reader's marks are built: `item_highlights` stores one reader's mark against
one item version, anchored on a block and a character range, with the quote
stored beside it. A comment is that mark's `note`. ADR-0014 decided that shape
and it holds.

The notebook has no schema. In the development-only study it lives in browser
storage, and the only persistence outside the browser is a SvelteKit route that
writes Markdown files into a vault directory, keeping a hash index so that a file
edited in another app is never overwritten (that work is recorded in
`docs/data-model.md` and the vault writer's tests).

That combination forces a decision now rather than later, because the vault is
an Obsidian-style folder of Markdown files whose links are written `[[Title]]`:

1. **A title is a label a reader changes.** Renaming a note is an ordinary,
   frequent act. If links pointed at titles, every rename would have to rewrite
   every referring note, and a rename performed in another app would silently
   disconnect them.
2. **Titles collide.** Two notes may reasonably want the same words. A link that
   resolves by title has no way to say which one was meant, and the study already
   showed the failure mode: duplicate-title links reconnected to the wrong note.
3. **The file and the row must agree.** A vault file carries a `title:` and a
   body. If identity lives only in the database, a file copied back in, or a
   note created by hand, has no identity to round-trip.
4. **Kept references are relationships, not text.** What a reader keeps for a
   note points at a mark, and a mark's id is a UUID the database mints. A kept
   reference cannot be reconstructed from prose.
5. **A comment must carry words.** A mark with `note IS NULL` is a bare
   highlight; a comment with no text is neither. Letting an empty string in
   would create a third, meaningless state that every surface then has to
   handle.

## Decision

**We will identify every note by a stable id and treat its title as a display
label.**

- `notes.id` is a UUID minted once. `(user_id, title)` is unique, so a duplicate
  title is prevented at write time rather than resolved at read time.
- Wiki links resolve **by id** and render the note's current title. A rename
  changes the rendered text and rewrites the link targets in the vault, never the
  identity.
- The vault file carries the id in its frontmatter (`id:`), so a note survives a
  round trip through the filesystem and a hand-edited file can be recognised as
  the same note or as a conflict. The existing hash index stays the conflict
  authority.
- Kept references are rows, not prose: `note_marks(note_id, highlight_id)` and
  `note_sources(note_id, item_id)`. A note's kept material belongs to the note,
  so removing an attached source hides only that source's unkept browsing
  material.
- Deleting a mark deletes its kept rows in the same transaction, and an undo
  that restores a mark restores the original id, because the pins point at it.
- **A comment is never empty.** At the edge, a blank or whitespace-only `note` is
  refused (422) and a stored note is trimmed. In the interface, Save is
  unavailable while the field is blank, and clearing a comment is not a delete.

## Consequences

### Positive

- Renames are cheap and safe, in this app and in another one.
- Duplicate titles are a display question, not an integrity question.
- A note read from the vault has an identity, so conflicts stay per-note rather
  than per-folder.
- Every surface shares one rule for what a comment is, so the study's private
  "comment" colour sentinel could be deleted rather than ported.

### Negative

- Links in a vault read as `[[Title]]` (Obsidian's own syntax) but must resolve
  by id internally. That is a mapping the app owns, and a file edited elsewhere
  can carry a title that no longer matches the row until the next write.
- A rename has to rewrite referring files, which is a write amplification the
  title-as-identity design would not have. It is bounded and already measured
  for the vault writer.
- Three tables and their scoping rules exist before the notebook is a shipped
  feature.

### Neutral

- `item_highlights` needs no change for this decision. It already anchors on
  version, block and range, and it already stores the quote.
- A colour outside the closed set still has no stylesheet, so the set stays
  closed; "comment" is expressed by `note`, not by a colour.

## Alternatives considered

- **Title as identity.** Rejected: renames break links, duplicates are
  ambiguous, and the study reproduced both failures.
- **File path as identity.** Rejected: files move, and a moved file would read as
  a deleted note plus a new one.
- **Hash of the body as identity.** Rejected: every edit changes it, so a note
  would lose its pins each time it was written.
- **A separate `comments` table beside `item_highlights`.** Rejected: a comment
  is a property of one marked range. Two tables would allow a comment with no
  range, and the reader's margin has no way to draw that.
- **Keeping the study's `colour: 'comment'` sentinel.** Rejected: it is not a
  colour, it fails the `CHECK` constraint, and it duplicates a fact `note`
  already carries.
