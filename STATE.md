# STATE — lane repo-context-layers-pass2 (closing the review's 3 blockers)

**Lane:** `lane/repo-context-layers-pass2` @ `origin/land/final5` = `772f1ea12`, with
`lane/repo-context-layers` @ `fd9ef3687` merged in (`5ef80c15e`).
**Worktree:** `/tmp/wt-rcl2` · **Branch:** `lane/repo-context-layers-pass2` · **Worklog:**
`evidence/worklogs/lanes/repo-context-layers-pass2.md`.

**Approach (one paragraph, before the edits).** The review's three blockers are prose-truth defects
(one false durable fact in `backend/app/core/CONTEXT.md`, a frontmatter promise the tree does not
keep in `docs/agent-context/README.md` + `docs/CONTEXT.md`, and copies of `AGENTS.md` /
`pyproject.toml` rules in four layer files), plus three cheap followups; the mechanical gate
`scripts/tests/test_agent_context_layers.py` cannot see any of them, so the pass makes the text true
from the tree's own facts and widens the gate where the claim is mechanical (relative shorthand must
resolve or fail; the five root-owned rule sentences are denied in a `CONTEXT.md`). Second user: the
next lane that adds a ninth `CONTEXT.md` and the reviewer re-running
`uv run pytest scripts/tests/test_agent_context_layers.py -q`. The command that would refute it:
`uv run pytest scripts/tests/test_agent_context_layers.py -q` after changing
`backend/app/curated/flow/` to `flw/` (red) and re-adding `append-only` to a `CONTEXT.md` (red);
both measured red, both restored green.

**Where this stands.** Three blockers closed (ONNX truth in `backend/app/core/CONTEXT.md`;
"governing doc named, `governs:`/`verified:` relied on where present, 12 of 56 `docs/*.md` carry
them and `check_doc_freshness` prints 488 unverified" in `docs/agent-context/README.md` +
`docs/CONTEXT.md`; the copies replaced with pointers). Three followups fixed: the phantom "migration
digest", the test's relative-shorthand gap, `flow/` 141 -> 176 tracked files (141 top-level
entries). Followup 3 (115 live prose citations to the three deleted tombstones in 60 files) is left
open and recorded in the worklog. Derived: census/projection §6 re-derived, the sabotage wall
re-read at the tip (47/47 BITE, 134.1 s).

**Next command:** `make tip-audit ARGS=--require-tip` on a clean tree at the committed tip (expected
69/70; the one red is the lander's `evidence/suite_green.json` receipt), then hand to the lander.

**Open question.** Followup 3: the three deleted "Expired." tombstones are still named by 115
tracked lines in 60 files, including live code comments (`backend/app/composition/*.py`,
`backend/app/schemas/editions.py`, `frontend/src/lib/layout/page.ts`). Owner rule says deleted docs
default delete and git is the archive; a later docs sweep may repoint them. Not fixed here.

**Last thing that worked:** `uv run python scripts/rederive.py` at the merged tip — census
unchanged (95), EXPECTED 171, reachable 303/9/1/2, report green, sabotage re-read 47/47 BITE.
