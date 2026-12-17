# STATE — lane repo-context-layers

Building `docs/agent-context/` (the repo tree as a context layer): additive per-directory `CONTEXT.md`
files at eight layer boundaries, one index with the `path = <layer>/<role>` convention, cheap deletes
of the three "Expired." tombstones (queue untouched), and a red-first test
`scripts/tests/test_agent_context_layers.py`. Worktree `/tmp/wt-rcl`; branch `lane/repo-context-layers`;
base `origin/land/final5` = `90565a148`.

## Last thing that worked

Red test committed alone: `uv run pytest scripts/tests/test_agent_context_layers.py -q` -> **3 failed**
(missing index / no CONTEXT.md). This is the red-first proof; the test goes green when the eight
context files, the index and the template stay honest.

## Next command

Write the eight `CONTEXT.md` files + `docs/agent-context/README.md`, run the test green, then delete the
three tombstone docs, run `make verify-changed BASE=90565a148`, `check_sizes --changed`,
`static_delta --base 90565a148`, seam gate, `rederive.py`, `tip-audit --require-tip`, `make log-lint`.
Never land-suite/verify-fast/verify-full; no merge/push.

## Open question

Whether the three "Expired." tombstone docs can be deleted without moving `check_doc_citations` floors
or census/concept pins — checked below at the final commit (`rederive.py`).
