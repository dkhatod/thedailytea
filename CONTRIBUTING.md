# Contributing to The Daily Tea

Thank you for helping. Bug fixes, source plugins, performance improvements, reader and UI improvements, and documentation are welcome.

## Issues and pull requests

- Report bugs with steps to reproduce, expected and actual behavior, and your environment: browser and OS, plus the instance version and whether you run Docker for a self-hosted instance.
- Use an issue for questions and feature proposals. Linking the issue from a pull request helps.
- Small, focused fixes need no prior approval. For a large feature or anything hard to undo (product behavior, public contract, data model, dependency, security, paid services), align on direction in an issue first.
- Keep one problem or coherent feature per pull request. Include the settings, API and UI integration it needs; separate unrelated cleanup.
- Fix the underlying cause and reuse existing code paths. Preserve supported behavior and explain any compatibility or performance tradeoff.

## Getting started

Follow [development setup](docs/development-setup.md), then [find the contract for your task](docs/README.md#start-by-task).

## Test your change

- For a bug fix, include a reproduction and a regression test where practical. The test should fail before the fix and pass after it through the affected production code, not a copy of the implementation.
- Match checks to the change with [tooling](docs/tooling.md). Report what you ran, the result, and what remains untested in the pull request. Exit `2` means NOT MEASURED, never a pass.
- UI and reader changes need before and after screenshots of the actual screen in the pull request description. Use a short recording when the change is about interaction. UI pull requests are reviewed once that evidence is attached.
- Performance changes need before and after numbers from the base commit and your change, measured on the same machine, input and settings. State the run count and any case you could not test. Link large logs or experiment scripts instead of committing them.
- Keep work logs, personal notes, benchmark scripts and unrelated formatting out of the diff.

## Size budgets

Every scoped code file at or above 50 lines has a recorded line budget in `scripts/size_budgets.json`; ceilings are 700 lines for Python and 1900 for `frontend/src` Svelte. Split a file when its responsibilities separate, never compress code or raise a ceiling to pass. A justified raise within the ceiling goes through `uv run python scripts/size_pins.py --write --why '<reason>'`, which records the reason in `scripts/size_debt_reasons.json`; never hand-edit the budget table or reasons file. [Tooling](docs/tooling.md#size-budgets-and-justified-raises) owns the workflow.

## Pull request description

Write the description yourself. Open it with one to three sentences on what the change does and why; any language is fine. An AI may translate your summary sentence for sentence, but it must not write or rewrite it or fill it from the diff. A pull request without this summary is not ready for review.

AI-assisted contributions are welcome. You are responsible for the change however it was produced: understand it, explain it in review, and show how you validated it. The code rules in [AGENTS.md](AGENTS.md) apply.

## Docs

Update the owning doc for user-facing or contract changes, and link the owner instead of repeating a fact. Start at [docs](docs/README.md#start-by-task); use canonical terms from [terminology](docs/terminology.md); write plain, active, present-tense prose and use uppercase placeholders such as `YOUR_APP_ID`.

Add a page only when it owns a fact. Move or retire a page by updating its inbound links; keep a historical record under [archive](docs/archive/README.md) only when another record cites it, otherwise Git history is the archive. A proposal is not approval; the owning live docs hold current decisions.

Generated files are owned by one manifest, `scripts/derive_manifest.py` (classes tree, line, codegen, commit, section, hand; owners, writers, conflict rules and fail-closed coverage). `uv run python scripts/rederive.py` refreshes tree, line and commit artifacts including `styleRows.ts` and `curated-fonts.css`; `make docs-openapi` writes `openapi.json` and the generated client; hand-owned paths such as `scripts/view.py` and `backend/vulture_baseline.txt` stay source-owned and never resolve to `--ours`. `docs/schema.md` section 3 is a generated `section` block written by `scripts/gen_schema_doc.py` against a migrated database, while its prose outside the markers stays source-owned. Never edit generated files by hand; commands, exit meanings and the source-only `scripts/wave_materialize.py` receipt live in [tooling](docs/tooling.md).

## Security and license

Report vulnerabilities privately as [SECURITY.md](SECURITY.md) describes, never in a public issue. The project is licensed under [AGPL-3.0-or-later](LICENSE); contributions must be compatible with that license and preserve third-party license notices.
