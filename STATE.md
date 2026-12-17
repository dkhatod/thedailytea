# STATE — lane repo-context-layers

Building `docs/agent-context/` (the repo tree as a context layer): additive per-directory `CONTEXT.md`
files at eight layer boundaries, one index with the `path = <layer>/<role>` convention, cheap deletes
of the three "Expired." tombstones (queue untouched), and a red-first test
`scripts/tests/test_agent_context_layers.py`. Worktree `/tmp/wt-rcl`; branch `lane/repo-context-layers`;
base `origin/land/final5` = `90565a148`.

## Last thing that worked

Eight `CONTEXT.md` files (curated, composition, core, services, repositories, scripts, harness, docs)
and the index landed; `uv run pytest scripts/tests/test_agent_context_layers.py -q` -> **3 passed**;
`uv run python scripts/check_doc_citations.py` -> exit 0; `vocab.py` -> 0 reds.

## Next command

Delete `docs/composer-design.md`, `docs/layout-and-rendering.md`, `docs/paper-page-design.md` (checked:
no active `origin/lane/*` branch touches or cites them; only the old 24694bc79 tombstone commit did).
Then run `make verify-changed BASE=90565a148`, `check_sizes --changed`, `static_delta --base`,
seam gate, `rederive.py`, `tip-audit --require-tip`, `make log-lint`, worklog + study.

## Open question

Whether the delete moves any census/concept pin — re-derived with `rederive.py` at the final commit.
