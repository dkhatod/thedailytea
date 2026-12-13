# The Daily Tea harness

Use [the engineering standard](../AGENTS.md) for decisions. No account,
private history, model or task tracker is needed. From the checkout root:

```sh
uv run harness/bin/harness.py check                         # pending paths, advisory
uv run harness/bin/harness.py check --base origin/main --fail-on-seam
uv run harness/bin/harness.py scrub                         # tracked identifiers
uv run harness/bin/harness.py corpus list                   # regression scenarios
```


## Test visibility (observe)

`harness/bin/observe` records observed runs into a DuckDB lake you can query
(digest, reports, affected-test selection) instead of rerunning suites — see
[../docs/testing-visibility.md](../docs/testing-visibility.md). Two frictions,
different tools: `harness.py friction` (below) is the write-only human inbox;
`observe friction` files per-signature entries from the lake.

## Check the change

Use the actual integration ref, not necessarily `origin/main`. The gate
compares its merge base with HEAD and includes pending work. `--base HEAD`
checks **only pending work**. CI supplies the PR base or previous main commit.
If the base is unavailable, fetch the correct history; don't substitute HEAD.

Matching documentation rules print once each, including for paths without
an automated test. Changed boundaries select executable checks from [harness.toml](harness.toml).
Run only trusted checkouts: the checks and `corpus run` execute repository
commands. Inspect a scenario first with `corpus show <id>`. A passing check
establishes only that contract, not review of the entire change. For example,
import boundaries don't prove one reader cannot query another reader's data.
Check documentation triggers separately; a command cannot approve an ADR.

For documentation alone, `make verify-docs BASE=origin/main` adds `scrub`
and harness tests. Omit `BASE` only for uncommitted changes. Scrub is a
heuristic for current files, not a privacy audit of Git history.

## Checking a product decision

Follow [the topic map](../docs/README.md#start-by-task) to the current
contract. Trace one reader action through the route, service and stored or
rendered result. Separate intended behavior from what ships. Try to make the
claim false: if a setting belongs to a paper, check a second paper using the
same source. If an issue is immutable, reopen it after the correction.

For high-risk documentation changes, start once at the index and once at a
search hit. Can a reader identify what applies, what actually happens and
what remains open? If asking someone else, give the scenario, not the answer.
Before retiring a document, check incoming links, anchors and parsers.

## Report friction without creating work

```sh
uv run harness/bin/harness.py friction 'Two setup paths disagree → lost a test run → link both to the tested command'
```

Anyone can file. Use one concrete observation; no secrets, personal details,
item content, transcripts or raw logs. Arguments may appear in shell history.
A successful submission is silent. Each report is a separate ignored file
under `tea-friction/` in the clone's shared Git directory
(`git rev-parse --git-common-dir`). Linked worktrees deliver to the same
place. Reports survive worktree removal but never travel with a push;
raise urgent risks directly.

**Agents never read the inbox.** There is no listing, recall or promotion
command. This is a workflow boundary, not isolation from processes running
as the same OS user. Only the maintainer reviews reports. Group by obstacle,
not author; reproduce the costly or recurring ones. A single serious defect
can warrant action. Prefer removing a step, fixing its cause, adding a test or
correcting the source doc over adding a rule. Verify the improvement and
retire stale guidance. Publish the fix, not the complaint.
