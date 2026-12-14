# Contributing

Thanks for helping with The Daily Tea. Small, reversible fixes need no
permission: branch, change, test, open a PR. For a large or risky change,
align on direction in an issue first — see [AGENTS.md](AGENTS.md) for when a
human decision is actually required.

1. Follow [development setup](docs/development-setup.md), then [find the
   contract for your task](docs/README.md#start-by-task).
2. Make a focused change. Add or update tests for changed behavior, proven
   at the surface a reader or caller uses.
3. [Match checks to the change](AGENTS.md#prove-and-maintain). For example,
   check a corrected link directly; test a behavior change at its consumer.
   Report the outcome, checks and limits in the PR.

A branch large enough that one diff stops being a review is reviewed as
[three stacks](scripts/pr_stack.py): `make pr-stack` classifies every
changed path by the question a reviewer asks — harness, lake, paper — and
prints the plan without writing; `ARGS=--apply` builds `stack/1-harness`,
`stack/2-lake` and `stack/3-art` from the branch's own commits, oldest first,
each keeping its message and trailing `Slice of <sha>.`; `ARGS=--paths` lists
each file's stack. A path no rule in `scripts/stack_rules.json` names exits 3
and is printed rather than dropped, and the last stack's tree is compared with
the tip's before the run is called green.

No task file or work log is required. Keep administrative notes out of this
public repo.

The project is licensed under [AGPL-3.0-only](LICENSE). Contributions must be
compatible with that license. See [AGENTS.md](AGENTS.md) for repository rules.
