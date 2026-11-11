# Mutation check — do the tests still catch tonight's bugs?

`python3 scripts/mutation_check.py --dry-run` prints the catalogue and touches nothing.

The catalogue (`mutation_manifest.json`) is a list of **defects that actually happened**, each with
the one edit that recreates it and the tests that must notice. A survivor means the suite would not
have caught a real bug; it is a finding about the tests, not about the harness.

    python3 scripts/mutation_check.py --worktree     # a throwaway checkout at HEAD (safe in a shared tree)
    python3 scripts/mutation_check.py                # in place: refuses a dirty tree, naming the paths

**Never on a dirty tree.** Applying a mutant writes a file, and this tree has had five incidents of
one writer's work sitting in another's path. Without `--worktree` the run refuses and names every
dirty path. With it, a `git worktree` at HEAD is mutated instead and removed afterwards, so nothing
in the shared tree is touched.

**Restore is proved.** Each applied file is hashed before and after; a mismatch aborts the run and
names the file, because a harness that leaves a mutant behind is worse than none.

**Entries marked `todo` are not run.** Their anchor is a signature or a placeholder, so the mutation
changes no answer — counting one as killed would claim the suite caught a bug it was never asked
about. Each `todo` says what the anchor needs, and the file it waits on.

Exit code: `1` if any mutant survived, `2` if the tree is dirty, `0` otherwise.
